import json
import os
from datetime import datetime, timezone
import boto3
from botocore.exceptions import ClientError

EC2_CLIENT = boto3.client("ec2")
SNS_CLIENT = boto3.client("sns")

SNS_TOPIC_ARN = os.environ.get("SNS_TOPIC_ARN", "")
DRY_RUN = os.environ.get("DRY_RUN", "true").lower() == "true"


def find_unattached_ebs_volumes(ec2_client):
    """Return EBS volumes in 'available' (unattached) state using pagination."""
    unattached = []
    paginator = ec2_client.get_paginator("describe_volumes")

    for page in paginator.paginate(
        Filters=[{"Name": "status", "Values": ["available"]}]
    ):
        for vol in page.get("Volumes", []):
            unattached.append({
                "volume_id": vol["VolumeId"],
                "size_gb": vol.get("Size", 0),
                "volume_type": vol.get("VolumeType", "unknown"),
                "availability_zone": vol.get("AvailabilityZone", "unknown"),
            })
    return unattached


def find_stopped_ec2_instances(ec2_client):
    """Return EC2 instances currently in 'stopped' state."""
    stopped = []
    paginator = ec2_client.get_paginator("describe_instances")

    for page in paginator.paginate(
        Filters=[{"Name": "instance-state-name", "Values": ["stopped"]}]
    ):
        for reservation in page.get("Reservations", []):
            for inst in reservation.get("Instances", []):
                stopped.append({
                    "instance_id": inst["InstanceId"],
                    "instance_type": inst.get("InstanceType", "unknown"),
                    "launch_time": inst["LaunchTime"].isoformat()
                    if inst.get("LaunchTime")
                    else None,
                })
    return stopped


def publish_report(report, sns_client, topic_arn, dry_run):
    """Publish audit report to SNS unless dry_run is enabled."""
    message = json.dumps(report, indent=2)
    if dry_run or not topic_arn:
        print("DRY_RUN enabled or SNS_TOPIC_ARN unset; skipping SNS publish.")
        return False

    sns_client.publish(
        TopicArn=topic_arn,
        Subject="AWS Idle Resource Audit Report",
        Message=message,
    )
    return True


def run_audit(ec2_client=EC2_CLIENT, sns_client=SNS_CLIENT):
    unattached_volumes = find_unattached_ebs_volumes(ec2_client)
    stopped_instances = find_stopped_ec2_instances(ec2_client)
    total_unattached_gb = sum(v["size_gb"] for v in unattached_volumes)

    report = {
        "audited_at": datetime.now(timezone.utc).isoformat(),
        "dry_run": DRY_RUN,
        "summary": {
            "unattached_ebs_count": len(unattached_volumes),
            "total_unattached_ebs_gb": total_unattached_gb,
            "stopped_ec2_count": len(stopped_instances),
        },
        "unattached_volumes": unattached_volumes,
        "stopped_instances": stopped_instances,
    }
    return report


def lambda_handler(event, context):
    try:
        report = run_audit()
        notified = publish_report(report, SNS_CLIENT, SNS_TOPIC_ARN, DRY_RUN)
        print(json.dumps({"status": "ok", "notified": notified, "summary": report["summary"]}))
        return {
            "statusCode": 200,
            "body": json.dumps(report),
        }
    except ClientError as err:
        error_code = err.response.get("Error", {}).get("Code", "UnknownError")
        error_msg = err.response.get("Error", {}).get("Message", str(err))
        print(f"AWS ClientError [{error_code}]: {error_msg}")
        raise


if __name__ == "__main__":
    audit_output = run_audit()
    print(json.dumps(audit_output, indent=2))
