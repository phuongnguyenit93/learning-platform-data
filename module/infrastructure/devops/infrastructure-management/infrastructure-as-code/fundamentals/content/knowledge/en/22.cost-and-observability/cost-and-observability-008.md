# Linking Code Versions to Infrastructure Changes for Investigation

When a service slows down, cloud costs spike unexpectedly, or a resource disappears, operations teams need to know which change happened, who or which pipeline executed it, which source code produced it, and exactly when the impact began. If application logs, cloud audit logs, Terraform plans, Git history, and cost data cannot be linked together, investigation easily turns into guesswork.

With Infrastructure as Code (IaC), every deployment should carry an end-to-end change identifier. That identifier ties together the repository and commit, module/provider versions, reviewed plan, target environment, pipeline run, execution identity, and apply outcome. Infrastructure, telemetry, and cost data must carry enough metadata to trace back to the relevant deployment.

The goal is not to cram every detail into every log or resource. Instead, select a stable, owned, queryable set of metadata and connect systems via shared IDs and timestamps. This supports incident investigation, configuration provenance, cost allocation, and change impact assessment.

## Why Link Source Code to Infrastructure Changes?

An IaC change can affect multiple layers simultaneously:

- **Source code:** commit, pull request, modules, and provider versions.
- **Plan:** resources created, updated, replaced, or destroyed in the plan.
- **Execution:** pipeline run, identity, environment, account/project, and apply timestamp.
- **Infrastructure:** resource IDs, tags, actual configuration, and cloud API events.
- **Observability:** logs, metrics, traces, deployment markers, and alerts.
- **Cost:** usage levels, billing records, owner, service, environment, and cost center.

For example, a service's compute bill rises after a deployment. If resources carry service, environment, owner, and deployment ID tags; the pipeline stores the commit and plan hash; dashboards display deployment markers; and cloud audit logs record the instance type modification, the team can pinpoint the exact deployment and measure before/after costs. With only a `Name` tag or a "deployment succeeded" log line, tracing the exact origin becomes difficult.

A traceability system should answer: which repository/module manages the resource; which commit or release defined the configuration; which plan was reviewed and who approved it; which pipeline run applied it using which identity; which cloud API changed the resource; which telemetry began deviating; which service or resource drove the cost jump; and whether the resource still matches current source code.

No single system can answer every question alone. Build links across data sources while preserving the provenance and limitations of each piece of evidence.

## Designing Deployment Identifiers

### Distinguishing Identifier Types

| Identifier | Example | Role |
| --- | --- | --- |
| Repository | `acme/platform-infrastructure` | Identifies where IaC source code lives |
| Commit SHA | `7a91d0e4...` | Identifies the exact source code revision |
| Pull request/release | `PR-1842`, `release-2026.12.02.1` | Links review and release decisions |
| Module version/ref | `network-module@2.4.1` | Identifies reusable components |
| Provider lock digest | `sha256:...` | Identifies locked provider selections |
| Plan ID/hash | `plan-prod-00421`, `sha256:...` | Links reviewed plan to executed artifact |
| Deployment ID | `deploy-20261202-00421` | Cross-system identifier for a single deployment |
| Pipeline run ID | `run-88421` | Traces CI/CD jobs and logs |
| Resource ID | ARN, resource ID, or project resource name | Connects changes to specific cloud objects |
| Cloud event/request ID | Event ID or API request ID | Queries control-plane events |

Do not use commit SHA as the sole identifier for everything. One commit can be deployed repeatedly to dev, staging, and production; the same commit can also produce different plans depending on state or variables. Deployment IDs distinguish individual executions, whereas commit SHAs identify the source revision.

### Deployment Manifest

Pipelines can produce a machine-readable manifest for each plan/apply run. Manifests should store metadata—never secrets or full state.

```json
{
  "deployment_id": "deploy-20261202-00421",
  "repository": "acme/platform-infrastructure",
  "commit_sha": "7a91d0e4c2b6f83a7c1d5e9f0a2b4c6d8e0f1234",
  "pull_request": "PR-1842",
  "environment": "production",
  "service": "catalog-api",
  "module_refs": ["network-module@2.4.1", "database-module@3.1.0"],
  "terraform_version": "1.9.8",
  "provider_lock_digest": "sha256:<lockfile-digest>",
  "plan_id": "plan-prod-00421",
  "plan_sha256": "<saved-plan-digest>",
  "state_key": "production/catalog/terraform.tfstate",
  "workspace": "default",
  "account_id": "333333333333",
  "region": "ap-southeast-1",
  "pipeline_run_id": "run-88421",
  "started_at": "2026-12-02T09:15:00Z",
  "applied_at": "2026-12-02T09:42:00Z",
  "result": "applied"
}
```

Values are illustrative. Real manifests must be generated automatically from verified pipeline and environment metadata. Account IDs or resource names may be internal details; store them only in repositories/buckets with appropriate access controls. Never put passwords, tokens, private keys, or secret values into manifests.

Compute digests for plans and policy bundles to verify the artifact applied matches the artifact reviewed:

```bash
sha256sum tfplan > tfplan.sha256
sha256sum -c tfplan.sha256
```

Hashes detect tampering but neither authenticate the creator nor conceal contents. Store digests alongside the deployment ID in a protected manifest or approval record. Where stronger provenance is required, use signatures or attestations from the pipeline identity.

## Embedding Metadata into IaC Resources

### Tag Groups for Traceability and Cost Allocation

Tags link resources to services, owning teams, and environments. A common tag set:

| Tag | Example | Purpose |
| --- | --- | --- |
| `service` | `catalog-api` | Group resources by service |
| `environment` | `production` | Distinguish dev/staging/prod |
| `owner` | `team-commerce` | Identify accountable team |
| `cost_center` | `CC-4201` | Internal cost allocation |
| `managed_by` | `terraform` | Identify IaC-managed resources |
| `iac_repository` | `acme/platform-infrastructure` | Point to source repository |
| `iac_module` | `database` | Identify creating module |
| `iac_commit` | `7a91d0e4` | Reference deployed commit |
| `deployment_id` | `deploy-20261202-00421` | Link to specific deployment |

Cost-oriented tags should remain relatively stable, such as `service`, `owner`, `environment`, and `cost_center`. Provenance tags such as `iac_commit` or `deployment_id` may change with deployments. Never use commit SHA as the primary cost allocation dimension because its high churn fragments reporting across a resource's lifespan.

### Using Local Values to Standardize Tags

```hcl
variable "environment" { type = string }
variable "service_name" { type = string }
variable "owner" { type = string }
variable "cost_center" { type = string }
variable "deployment_id" { type = string }
variable "git_commit" { type = string }

locals {
  common_tags = {
    service       = var.service_name
    environment   = var.environment
    owner         = var.owner
    cost_center   = var.cost_center
    managed_by    = "terraform"
    iac_commit    = var.git_commit
    deployment_id = var.deployment_id
  }
}

resource "aws_s3_bucket" "application_data" {
  bucket = var.bucket_name
  tags   = local.common_tags
}
```

This example uses the AWS provider and S3. In real environments, check supported tag keys/values, length limits, and character constraints per service. Some resources do not support tags or only support a subset; supplement traceability with inventories and manifests.

With the AWS provider, `default_tags` can apply shared tags across supported resources:

```hcl
provider "aws" {
  region = var.region

  default_tags {
    tags = {
      service     = var.service_name
      environment = var.environment
      owner       = var.owner
      cost_center = var.cost_center
      managed_by  = "terraform"
    }
  }
}
```

Resource-level tags can add to or override defaults according to provider rules. Read provider version documentation and inspect live resources to confirm tags were applied. Never assume every resource or service receives `default_tags`.

Never place secrets, personal emails, customer data, or credentials in tags. Tags can appear in consoles, APIs, billing exports, inventories, and logs.

### Enforcing Mandatory Tags

Terraform validation can check inputs:

```hcl
variable "environment" {
  type = string
  validation {
    condition     = contains(["dev", "staging", "production"], var.environment)
    error_message = "environment must be dev, staging, or production."
  }
}
```

Policy as Code can require production resources to include `owner`, `service`, and `cost_center`. Alongside source validation, scan live inventories to catch untagged resources or resources created outside Terraform.

## Linking Commits to Pipeline Plans and Applies

### Checking Out Immutable Commits

Branch names can move. Both plan and apply jobs should check out the exact immutable commit SHA rather than merely checking out a branch name like `main`. If source code changes after a plan is generated, generate a new plan and re-review.

### Recording Inputs and Dependencies

Manifests should capture Terraform version, provider lockfile digest, module Registry version or Git ref/commit, non-secret variable files, and policy bundle version. If a sensitive input affects a plan, log only the secret ID/version if permitted—never its value.

### Linking Saved Plans to Deployment IDs

During planning, the pipeline generates a deployment ID and plan ID, recording the saved plan hash and environment metadata. During apply, the pipeline downloads the exact approved artifact, verifies its hash, verifies target account/project, region, backend, and workspace, and writes the outcome to the same deployment record.

```text
Git commit SHA
      |
      v
CI plan job ----> deployment_id + plan_id + plan_hash
      |                              |
      v                              v
Policy scan + review ----------> Approval record
                                     |
                                     v
                                Apply job
                                     |
                                     v
                          Cloud API audit events
                                     |
                                     v
                         Resource ID + deployment ID
```

Not all cloud APIs record custom arbitrary deployment IDs directly. If a service does not accept custom event metadata, correlate via principal/role, session name, request ID, resource ID, and pipeline run time window. Tagging resources with deployment ID is a complementary link, not a substitute for audit logs.

### Session Names and Workload Identity

If the cloud supports session names or session tags, pipelines can embed the deployment ID or run ID into the session identity. When audit logs capture the principal/session, investigators can directly query API calls executed by that deployment.

Never place secrets in session names or claims. Use short, non-sensitive IDs conforming to platform length and character limits. Audit how CI OIDC claims map into trust policies so untrusted pull requests cannot assume production roles.

## Linking with Cloud Audit Logs and Inventory

### What Do Audit Logs Record?

Cloud audit logs typically capture control-plane operations such as resource creation, modification, deletion, acting principal, timestamp, and select request details. Examples:

- AWS CloudTrail records AWS account API activity.
- Azure Activity Log records subscription/resource-level operations.
- Google Cloud Audit Logs record administrative and data-access activity based on enabled log types.

Scope, retention, and log granularity depend on service, event type, audit configuration, and access permissions. Not all application-level data changes appear in control-plane audit logs.

### From Pipeline Run to API Events

To connect an apply run with audit logs, record these fields whenever available: deployment ID and pipeline run ID; principal, role, or workload identity; session name or request ID; account/project/subscription and region; resource ID; job timestamps; apply outcome; and resource address in the plan.

During investigations, query audit events by principal and time window first, then match resource ID, API action, and request ID. One Terraform apply can generate many API calls; a single API call may also be executed asynchronously or retried by the provider. Never assume a 1-to-1 match between a resource block and an audit event.

### Inventory and Actual Configuration

Cloud inventories or configuration services show which resources exist, their current tags, configuration states, and owners. They complement Terraform state.

Terraform state reflects the perspective of one specific state; inventory reveals manually created resources or resources managed by other systems. During investigations, cross-check code, state, and inventory to avoid missing out-of-band resources or directly altered infrastructure.

## Linking with Logs, Metrics, and Traces

### Deployment Metadata in Telemetry

Applications should emit metadata distinguishing the running version, such as `service.name`, `service.version`, `deployment.environment.name`, `deployment.id`, and `service.instance.id`. Attribute names should align with your observability platform's schema. When using OpenTelemetry, prefer semantic conventions supported by your SDK version; custom attributes must follow consistent conventions.

You do not need to inject full commit SHAs into every metric label. High-cardinality values inflate storage and query costs. Place commit SHA or deployment ID in logs, trace resource attributes, deployment events, or dashboard metadata; keep metric labels limited to stable dimensions such as service, environment, and region where appropriate.

### Deployment Markers on Dashboards

Dashboards should display deployment timestamps as annotations or events on charts. When latency or error rates climb after a deploy, investigators can align timelines directly against deployment markers.

Markers can carry service/environment, deployment ID and short commit, pipeline run link, start/end timestamps, deployment result, and links to protected plan summaries or change records. Never put raw plans or secrets in annotations.

### Correlation IDs in Logs and Traces

Logs and traces should carry service, environment, version, and trace/span IDs. When a user request fails, trace the request to the service, inspect the service version and nearby deployment markers, and locate the matching pipeline run and commit.

Never substitute deployment ID for trace ID. Trace IDs identify a single request execution path; deployment IDs identify an infrastructure/application change rollout. The two IDs link via metadata but have entirely different lifecycles and cardinalities.

### Avoiding High Cardinality in Metrics

Avoid adding commit SHA, request ID, user ID, or unique resource IDs as labels on every metric unless your metrics backend is engineered for that cardinality. Time-series counts can explode, increasing cost and degrading query performance.

| Metadata | Typical Appropriate Placement | Reason |
| --- | --- | --- |
| Service, environment, region | Metric labels and dashboard filters | Relatively stable set of values |
| Service version | Deployment markers, logs, traces; metrics if active version count is bounded | Supports version comparisons |
| Commit SHA | Logs, trace metadata, deployment records | Changes frequently, valuable for traceability |
| Deployment ID | Logs, traces, events, and deployment store | Identifies a single deployment |
| Request/trace ID | Logs and traces | High cardinality, used to trace individual requests |
| Resource ID | Inventory, cloud audits, and logs as needed | Can exist in large quantities |

## Linking with Cost Data

### Cost Allocation Requires Stable Tags

Billing data is typically aggregated by account, cloud service, SKU, region, usage type, resource ID, or provider-supported tags. To allocate spend across teams and services, standardize tags such as `service`, `environment`, `owner`/`team`, `cost_center`, `application`, and `managed_by`.

Cost allocation tags require controlled dictionaries and validation workflows. If the same team alternates between `team-commerce` and `commerce-team`, reports fragment. Some platforms require activating tags as cost allocation dimensions before they appear in reports. Latency can also occur between tagging and billing aggregation.

### Distinguishing Cost Tags from Change Metadata

Tags like `cost_center` or `service` group costs across multiple deployments. Tags like `iac_commit` or `deployment_id` trace change provenance and fluctuate frequently. Using high-churn tags as primary cost allocation dimensions fragments reports by deployment.

Keep cost dimensions stable and store the mapping between deployment ID, commit, and resource ID inside a deployment inventory. When analyzing a post-deployment cost spike, join resource-level cost records with change history rather than expecting billing exports to contain commit SHAs.

### Shared Resources and Indirect Costs

Load balancers, NAT gateways, clusters, log platforms, shared databases, or network egress may serve multiple services. Providers cannot always attribute charges directly to individual requests or teams.

Use internal allocation rules based on usage, capacity, requests, workload counts, or agreed ratios. Reports should distinguish directly measured costs from estimated allocated costs. Document the methodology and rule version so readers understand how figures are split.

### Detecting Post-Deploy Cost Changes

When costs rise, investigate across dimensions: service/environment/owner/cost center; resource ID, cloud service, SKU, region, and usage type; onset time compared against deployment markers; commits, plans, and resource changes; changes to instance sizes, replica counts, storage, retention, logging, or egress; and before/after usage and traffic.

Do not conclude a commit caused a cost spike merely because timestamps coincide. Check usage, service price changes, traffic, organic data growth, autoscaling, other workloads, and shared costs.

## Storing Relationships and Querying for Investigations

A deployment inventory can store metadata for each deployment alongside affected resources. This can live in a database, log index, or structured artifact store; consistency of IDs and schemas is what matters.

| Conceptual Table | Key | Links |
| --- | --- | --- |
| `deployments` | `deployment_id` | commit, pipeline run, environment, target, timestamps |
| `plans` | `plan_id` | deployment ID, plan hash, policy result, approval |
| `resources` | `resource_id` | service, owner, environment, cost center, IaC address |
| `resource_changes` | `change_id` | deployment ID, resource ID, action, before/after summary |
| `audit_events` | `event_id` | principal, request ID, resource ID, event time |
| `telemetry_events` | `event_id` or trace ID | service, version, deployment marker, timestamp |
| `cost_records` | source billing key | resource/service/SKU, period, amount, allocation dimensions |

This is a conceptual model, not a prescribed physical schema. Record data source, ingestion time, timezone, and confidence level to separate raw events from inferred metadata.

### Investigating by Resource

1. Query inventory for tags, owner, service, and IaC address.
2. Query deployment inventory for the latest commit and deployment ID affecting the resource.
3. Inspect the plan summary for planned actions and approvals.
4. Query cloud audit logs by resource ID, principal, and time window.
5. Inspect service metrics/logs/traces following the change.
6. Query billing records by resource ID, usage type, and billing period.

### Investigating by Commit

1. Locate pipeline runs and environments that deployed the commit.
2. List deployment IDs, plan IDs/hashes, and apply statuses.
3. List modified resource addresses and resource IDs.
4. Cross-reference audit events to confirm actual API operations.
5. Inspect deployment markers, error rates, latency, and usage around deployment time.
6. Compare service/resource costs before and after the change.

One commit can have multiple deployments. Filter by deployment ID, environment, and state key to avoid conflating staging with production.

## Workflow for Investigating an Incident-Causing Change

Suppose latency and compute costs increase after a deployment. Investigation workflow:

1. **Define time window and scope:** record service, environment, region, anomaly onset, and relevant resources. Normalize timestamps to UTC across systems.
2. **Locate deployment marker:** find deployment ID, commit SHA, pipeline run ID, and environment near the latency increase.
3. **Inspect plan and resource changes:** review created/updated/replaced/destroyed resources, instance sizes, autoscaling, routes, database parameters, logging, retention, and replica counts.
4. **Verify audit logs:** search cloud API events by principal, resource ID, region, and time; note manual operations or other pipelines.
5. **Cross-check telemetry:** compare latency, error rate, CPU, memory, request volume, queue depth, and database connections; inspect traces for bottlenecks.
6. **Cross-check cost:** query cost records by service, resource ID, SKU, region, and usage type; separate config-driven increases from traffic or pricing changes.
7. **Establish causality:** synthesize evidence on changes, timing, and impact. Choose rollback, roll-forward, or configuration fixes based on actual state.
8. **Document findings:** record root cause, resources, commit/deployment ID, audit events, dashboards, cost records, and remediation.

Never infer causality from temporal correlation alone. A deployment can coincide with traffic spikes, provider pricing updates, autoscaling, or out-of-band changes.

## Example Linking Metadata in Terraform and CI/CD

### Declaring Provenance Variables

```hcl
variable "service_name" { type = string }
variable "environment" { type = string }
variable "owner" { type = string }
variable "cost_center" { type = string }
variable "git_commit" { type = string }
variable "deployment_id" { type = string }

locals {
  resource_tags = {
    service       = var.service_name
    environment   = var.environment
    owner         = var.owner
    cost_center   = var.cost_center
    managed_by    = "terraform"
    iac_commit    = var.git_commit
    deployment_id = var.deployment_id
  }
}

resource "aws_s3_bucket" "application" {
  bucket = var.bucket_name
  tags   = local.resource_tags
}
```

Pipelines should pass `git_commit` from the checked-out commit SHA and generate `deployment_id` for the run. Never accept these values from untrusted pull request inputs if the job holds production permissions. Validate format, length, and ID origin.

### Generating a Manifest in the Pipeline

```yaml
jobs:
  plan:
    steps:
      - checkout:
          commit: $DEPLOY_COMMIT_SHA
      - generate-deployment-id:
          output: DEPLOYMENT_ID
      - run: terraform init -input=false -lockfile=readonly
      - run: terraform plan -out=tfplan
      - run: sha256sum tfplan > tfplan.sha256
      - create-manifest:
          repository: $GIT_REPOSITORY
          commit: $DEPLOY_COMMIT_SHA
          deployment_id: $DEPLOYMENT_ID
          environment: $DEPLOY_ENVIRONMENT
          plan_hash_file: tfplan.sha256
      - publish-private-artifact:
          files: [tfplan, tfplan.sha256, deployment-manifest.json]

  apply:
    needs: plan
    steps:
      - download-approved-artifact: deployment-manifest
      - verify-plan-hash: tfplan.sha256
      - verify-target: account-region-backend-workspace
      - run: terraform apply -input=false tfplan
      - publish-deployment-event:
          deployment_id: $DEPLOYMENT_ID
          commit: $DEPLOY_COMMIT_SHA
          result: applied
```

This is pseudocode, not a ready-to-run workflow. Ensure plan job outputs pass immutably to apply, manifests are protected, IDs cannot be substituted, and the apply job verifies the exact approved artifact. Saved plans can contain sensitive data and must reside in private artifact stores.

## Common Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Tagging only `Name` | Missing owner, service, environment, or cost center | Standardize minimal tag set |
| Using commit SHA as primary cost allocation dimension | Costs fragment per deployment | Use stable tags for cost; track commits in deployment inventory |
| Recording only branch name | Cannot pinpoint exact source code | Record commit SHA and module/provider versions |
| Saving only pipeline logs | Hard to link logs to resources and cloud API events | Use deployment ID, plan hash, resource ID, and principal |
| Assuming every resource accepts tags | Some services lack support or tag propagation | Check inventory and use supplementary mappings |
| Putting commit SHA on every metric label | High cardinality inflates observability costs | Put commits in logs/traces/deployment events; use stable metric labels |
| Attributing cost increases solely to deploy coincidence | Overlooks traffic, price changes, usage, and shared costs | Reconcile billing, usage, telemetry, and resource changes |
| Treating Terraform state as complete inventory | Misses manual or externally managed resources | Reconcile state with cloud inventory and audits |
| Putting secrets in tags or manifests | Leaks through consoles, billing exports, or logs | Store non-sensitive metadata only |
| Omitting timestamps and timezones | Hard to correlate events across systems | Standardize UTC timestamps and synchronize clocks |

## Traceability Design Checklist

- Does every deployment have a unique deployment ID?
- Are repository, commit SHA, PR/release, module refs, and provider lock digest recorded?
- Are plan IDs/hashes linked to approvals and applies?
- Does the manifest specify environment, account/project, region, backend, and workspace?
- Can pipeline identities or session names be linked to cloud audit events?
- Do resources carry service, owner, environment, cost center, and `managed_by` tags?
- Is change provenance metadata stored safely without placing secrets in tags?
- Are untaggable resources tracked via inventory or mappings?
- Do dashboards display deployment markers and service versions?
- Do logs/traces carry metadata linking service, environment, and deployment?
- Do metrics avoid unnecessary high-cardinality dimensions?
- Are cost allocation tags enabled and standardized in billing exports?
- Do shared costs have allocation rules separating directly measured vs. estimated shares?
- Can audit logs, manifests, plans, and cost records be queried by resource or deployment ID?
- Are retention, access controls, and sensitive data protections enforced across evidence sources?

## Checklist for Investigating Changes and Costs

- Identified service, environment, region, resource ID, and time window?
- Checked for deployment markers or pipeline runs near the anomaly?
- Identified deployed commit SHA and module/provider versions?
- Reviewed the approved plan and modified resource addresses?
- Verified API actions and principals in cloud audit events?
- Checked for manual actions or other pipelines in the same window?
- Evaluated changes in latency, error rate, CPU, memory, request volume, or egress?
- Identified which resource, SKU, region, or usage type drove cost growth?
- Confirmed tag and cost allocation dimension completeness and consistency?
- Separated temporal correlation from actual causality?
- Saved linked root cause, evidence, decisions, and remediation?

Linking code versions to infrastructure changes transforms deployment history into investigable data. When commits, plans, deployment IDs, resources, cloud audits, telemetry, and cost records connect through consistent identifiers and timestamps, operations teams can trace anomalies back to relevant changes, verify actual impact, and explain cost shifts with evidence instead of guesswork.
