# AWS Idle Resource & Cost Auditor (`boto3`)

A Python automation script designed to run locally or inside **AWS Lambda** to audit **unattached EBS volumes** and **stopped EC2 instances**, summarize storage footprint, and optionally publish a JSON report to **Amazon SNS**.

## Highlights
* **Pagination (`get_paginator`):** Iterates cleanly through paginated EC2 volume and instance responses.
* **Safe Execution (`DRY_RUN`):** Defaults to `true` so you can inspect findings without sending alerts until `DRY_RUN=false` and `SNS_TOPIC_ARN` are configured.
* **Dual Entrypoints:** Runs directly as a CLI script (`python cost_auditor.py`) or as an AWS Lambda handler (`lambda_handler`).
