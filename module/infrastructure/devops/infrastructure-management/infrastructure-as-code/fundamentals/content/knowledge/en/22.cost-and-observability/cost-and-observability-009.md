# Measuring Execution Duration, Failure Rate, and Manual Change Volume

Infrastructure as Code (IaC) describes and reproduces infrastructure in code, yet operational quality cannot be judged solely by whether pipelines pass. An IaC workflow might deploy accurately yet take too long, fail frequently during apply, or repeatedly require manual post-deployment resource fixes. These signals affect release velocity, reliability, change control, and cloud costs.

To evaluate the workflow, teams should track at least three metric groups: **execution duration**, **failure rate**, and **manual change volume**. Collect these metrics alongside context on module, environment, code revision, initiator, and affected resources. Combined with cost data, audit logs, and drift checks, teams can pinpoint bottlenecks and prioritize improvements based on evidence.

## 1. What Do the Three Metric Groups Reflect?

The three metric groups answer three distinct operational questions:

| Metric Group | Question | Examples |
|---|---|---|
| Execution duration | How long does an IaC change take to validate, plan, and deploy? | Plan/apply duration p50, p95 |
| Failure rate | How many runs fail to complete with the expected outcome? | Plan failure rate, apply failure rate |
| Manual changes | How many changes affect managed resources without going through the IaC pipeline? | Monthly count of out-of-band change events |

Do not collapse the three groups into a single composite score. A pipeline can be very fast yet fail often; a stable pipeline may still experience frequent manual overrides; a team with few manual changes may still suffer overly long incident recovery times.

Analyze metrics by environment and ownership scope. Production, staging, and development enforce different controls; a shared network module should not be compared directly against a small application module without normalizing for scale and workload type.

## 2. Measuring IaC Workflow Duration

Duration is the time an activity or pipeline takes to finish. For IaC, separate queue/wait time from execution time to isolate bottlenecks accurately.

A CI/CD run may include:

1. Waiting for a runner or agent.
2. Checking out code and fetching dependencies.
3. Initializing Terraform and providers.
4. Formatting, validating, and running policy checks.
5. Generating the plan.
6. Waiting for review or approval.
7. Applying changes.
8. Running post-deployment checks and cleanup.

Never rely on one overall total to conclude Terraform is slow. Approval wait time can be long without reflecting Terraform CPU or API time; conversely, apply may run long due to cloud APIs or slow resource provisioning.

### 2.1. Recommended Duration Measurements

| Metric | Definition | Purpose |
|---|---|---|
| Pipeline duration | From job/pipeline start to finish | Evaluate end-to-end workflow duration |
| Queue time | Wait time for a runner before starting | Detect runner shortages or concurrency caps |
| Init duration | Time downloading and initializing providers/modules | Detect slow dependencies or caching |
| Validation duration | Time for format, validate, and policy checks | Assess pre-plan check overhead |
| Plan duration | Time spent refreshing and generating the plan | Track state size, API latency, and dependencies |
| Approval wait | Time from plan readiness until approval | Evaluate review workflows |
| Apply duration | Time spent executing resource changes | Track provisioning speed and cloud APIs |
| Post-deploy duration | Time for smoke tests, health checks, and cleanup | Evaluate post-deployment verification |

Standardize start and end points for every measurement. For example, plan duration starts when `terraform plan` is invoked and ends when the command returns, excluding human review wait time.

### 2.2. Using Percentiles Instead of Averages Alone

Averages can hide very slow runs. Track:

- **p50:** half of all runs finish in this time or less; represents typical experience.
- **p90/p95:** most runs finish within this threshold; surfaces slow tail behavior.
- **p99:** useful when sample volume is high enough to monitor rare, high-impact outliers.

For example, p50 plan duration is 2 minutes while p95 is 18 minutes. This shows most plans are fast, yet a subset of changes or states encounters significant latency. Investigate by module, resource count, provider APIs, refresh behavior, and backend locks.

Never compare p95 from a handful of runs against p95 from thousands of runs as if confidence were identical. Dashboards should display both sample counts and measurement windows.

### 2.3. Normalizing Measurements

For fair comparisons, group by:

- Module or root module.
- Environment and cloud account/project.
- Operation type: plan, apply, destroy, refresh-only.
- Change size: count of resources read, created, updated, replaced, or destroyed.
- Provider type and deployment region.
- Pipeline trigger: pull request, release, scheduled run, or incident response.

A plan updating a single tag should not be compared directly against a plan provisioning a database cluster and multiple subnets. Track duration by size tiers or changed resource counts, without assuming duration scales linearly with resource count.

## 3. Measuring Pipeline and Terraform Failure Rates

Failure rate reflects how frequently an activity fails to reach its expected outcome. Clearly define when a run counts as succeeded, failed, cancelled, or skipped.

Basic formula:

\[
\text{Failure Rate} =
\frac{\text{Failed Runs}}
{\text{Total Counted Completed Runs}}
\times 100\%
\]

Example with 200 completed applies in a month, 10 of which failed:

\[
\frac{10}{200}\times100\%=5\%
\]

That 5% rate is only meaningful if the denominator is defined consistently. Jobs cancelled before execution can be excluded, though cancellation counts should be reported separately. Retries should be counted per attempt while also linked to the same deployment/change request to prevent repeated retries from masking failures.

### 3.1. Breaking Down Failure Rates by Stage

An aggregate figure shows trends without pinpointing causes. Categorize by stage:

| Stage | Common Error Categories | Investigation Focus |
|---|---|---|
| Checkout/dependency | Repository unreachable, provider download error | Runners, network, registry, version pins |
| Init/backend | Backend permissions, locks, wrong workspace/key | IAM, backend policies, state locking |
| Validate/test | Syntax, types, validations, or failed assertions | HCL code, input contracts, test fixtures |
| Plan | Provider APIs, quotas, data sources, dependencies | Read permissions, API availability, configuration |
| Approval | Rejected or expired | Review workflow, change scope |
| Apply | Permission denied, quotas, timeouts, resource conflicts | IAM, quotas, cloud APIs, live state |
| Post-deploy | Failed health checks or smoke tests | Application, network, DNS, secrets, dependencies |

Separating plan and apply failure rates distinguishes configuration quality from deployment feasibility. Frequent validate/test failures call for better code quality and earlier feedback. Frequent apply failures despite clean plans point to permissions, quotas, APIs, and target environment conditions.

### 3.2. Classifying Errors by Root Cause

Use a stable root-cause taxonomy for reporting:

- Configuration or validation errors.
- Test or policy failures.
- Missing permissions or wrong identity.
- Backend/state locks or invalid state.
- Cloud APIs, quotas, or service limits.
- Concurrent modification conflicts.
- Dependency, runner, or network failures.
- Application failures during post-deploy checks.
- Approval workflow or pipeline configuration errors.

Do not blame Terraform for every failed apply. Terraform may submit a valid request that the cloud API rejects due to quotas or policies. Accurate categorization routes issues to the right team.

### 3.3. Distinguishing Errors from Plans with Changes

When using `terraform plan -detailed-exitcode`, exit codes mean:

| Exit Code | Meaning |
|---|---|
| `0` | Plan succeeded with no changes |
| `1` | Error generating plan |
| `2` | Plan succeeded with changes |

Exit code `2` is not an error. Pipelines must distinguish plans with reviewable changes from failed commands. Recording exit code `2` as a failed run skews the failure rate.

## 4. Measuring Manual Changes Outside IaC

Manual change volume measures changes affecting IaC-managed resources that bypass the organization's approved IaC pipeline.

Sources of change may include:

- Operators editing resources in the cloud console.
- CLI commands executed directly with personal identities.
- Admin scripts or tools independent of the pipeline.
- Another pipeline altering resources without updating the owning root module's state.
- Automation tools or controllers modifying attributes outside Terraform's management scope.

Distinguish human actions, automated system actions, and cloud-managed service changes. Not every API event represents a manual intervention requiring remediation.

### 4.1. Defining an Out-of-Band Change Event

Cloud audit logs often emit multiple API events for one user action. Editing a security group once can generate several related events. Counting every raw event exaggerates change volume.

Store both levels:

- **Raw audit events:** underlying API events for investigation and traceability.
- **Change episodes:** logical changes grouped by resource, actor, time window, and change request.

For example, five API events by the same actor editing one security group within minutes can be grouped into one change episode if they belong to the same action. Grouping rules must be defined and applied consistently.

Useful metrics:

\[
\text{Manual Change Count} =
\text{Confirmed Out-of-Pipeline Change Episodes}
\]

\[
\text{Manual Change Rate} =
\frac{\text{Out-of-IaC Change Episodes}}
{\text{Managed IaC Resources}}
\times 100
\]

Express results as out-of-IaC changes per 100 managed resources per month. When comparing teams of different sizes, show both absolute counts and normalized rates.

### 4.2. Identifying Change Sources

Cloud provider audit logs supply identity, API action, resource, timestamp, and caller details. Examples:

| Platform | Common Audit Source |
|---|---|
| AWS | AWS CloudTrail |
| Azure | Azure Activity Log and related logs |
| Google Cloud | Cloud Audit Logs |

To classify, cross-reference:

- Acting principal or identity.
- Assumed role/session and session origin.
- API action and resource ID.
- Timestamp and source address if available.
- User agent or calling service details.
- Related pipeline run ID or change request.
- List of IaC-managed resources at the event time.

Audit logs do not always confirm definitively whether an action came from console or CLI; both may use the same role. Combine identity, session context, pipeline metadata, and change management records rather than relying on a single user-agent field.

### 4.3. Avoiding Misclassifying Automated Changes

Some resources adjust automatically. For example, autoscaling changes instance counts, cloud services update metadata, or controllers tune properties they own.

Before counting an event toward manual change rate, determine:

- Is the resource within IaC management scope?
- Does Terraform own the modified attribute?
- Is the actor a human, pipeline, controller, or cloud service?
- Is the change permitted by policy or design?
- Does the change require updating code or resolving drift?

Maintain separate buckets: unapproved manual changes, approved emergency changes, designed automated changes, and cloud service changes. This breakdown ensures dashboards reflect actual risk.

## 5. Combining Audit Logs with Terraform Plans and Drift Detection

Audit logs show API events occurred; Terraform plans reveal whether observed state diverges from desired configuration. Both sources complement each other.

A reconciliation workflow:

1. List resource addresses and resource IDs managed by each root module.
2. Collect audit events for those resources.
3. Filter out or classify known IaC pipeline events.
4. Group remaining events into change episodes per rules.
5. Run scheduled plans against the exact commit, backend, workspace, and environment.
6. Reconcile plan diffs against events and change requests.
7. Assign an owner and resolution status to each episode.

Standard `terraform plan` refreshes provider data and detects drift. `terraform plan -refresh-only` focuses on reviewing updates needed to sync state. Refresh-only does not revert resources back to code configuration; reconciling live infrastructure requires generating a standard plan and reviewing actions.

A plan showing changes does not automatically mean a human made manual edits. It may reflect unapplied new code, provider read differences, or valid automated adjustments. Always combine commit history, pipeline runs, and audit events to confirm causes.

## 6. Tracking Costs Tied to IaC Operations

Cost is part of operational observability. IaC provisions resources rapidly and consistently, yet a misconfiguration or aborted apply can leave billable resources behind.

Track at least three dimensions:

- **Resource costs:** deployed compute, databases, storage, network, logs, and services.
- **Pipeline operating costs:** runners, build minutes, artifact storage, log retention, and scanning tools.
- **Unplanned change costs:** uncleaned test resources, unexpected resource replacements, or overdue temporary environments.

Do not attribute an entire cloud bill to a single pipeline run just because the pipeline created the resources. Costs accrue over usage duration, consumption, and billing cycles. Link resources to service, environment, owner, and cost center for proper allocation.

### 6.1. Tagging Resources for Cost Allocation

A consistent tag/label set can include:

| Tag/Label | Example | Purpose |
|---|---|---|
| `Service` | `orders-api` | Identify service |
| `Environment` | `prod` | Distinguish environments |
| `Owner` | `platform-team` | Identify accountable team |
| `ManagedBy` | `terraform` | Identify IaC-managed resources |
| `CostCenter` | `CC-042` | Cost allocation |
| `Lifecycle` | `temporary` | Identify time-bounded resources |
| `ExpiresAt` | `2026-12-31` | Support temporary resource cleanup |

Tags are not a security boundary and can be edited if permissions allow. Use policies or audits to ensure critical resources carry required labels.

### 6.2. Useful Cost Metrics

| Metric | Usage |
|---|---|
| Cost by service/environment | Spot services or environments driving cost increases |
| Cost by resource type | Catch abnormal compute, storage, or network charges |
| Unowned resource cost | Locate resources lacking clear accountability |
| Overdue temporary resource cost | Identify uncleaned test environments |
| Log and artifact cost | Control retention and storage volume |
| Cost per deployment or workload unit | Compare trends under stable allocation rules |

Cost per deployment is only an indicative metric. One deployment can create resources lasting months; never divide a monthly bill by deployment count without stating the allocation basis. For workloads with business units, track cost per request, transaction, or tenant where measurement data is reliable.

## 7. Building Actionable Dashboards

Dashboards should answer what is slow, what is failing, which changes bypassed the process, and where costs are rising.

A baseline dashboard can divide into four areas:

| Area | Metrics | How to Read |
|---|---|---|
| Speed | p50/p95 pipeline, plan, apply, queue time | Pinpoint slow stages |
| Reliability | Failure rate by stage, retry rate, rollback/recovery count | Identify causes and blast radius |
| Change governance | Manual change episodes, drift findings, resolution time | Assess process compliance |
| Cost | Cost by service/environment, unowned resources, overdue temporary resources | Identify cost drivers |

Include filters for time range, module, environment, owner, and provider. Dashboards should also show sample counts, data freshness timestamps, and telemetry collection health. Delayed or missing audit data must be flagged visibly to avoid creating the false impression of zero changes.

Never place secrets, raw Terraform state, or full plan JSON inside dashboards. Store only necessary metrics and metadata, such as resource address, commit SHA, run ID, actor category, and outcome.

## 8. Setting Operational Targets and Alert Thresholds

Metrics become useful when teams know when to act. Internal SLIs/SLOs can be defined for IaC workflows:

| SLI | Illustrative SLO Example | Alert When |
|---|---|---|
| Plan duration p95 | Under 10 minutes for standard root modules | Exceeded consistently across multiple windows |
| Apply failure rate | Under 3% over 30 days | Sudden spike or threshold breach |
| Manual change episodes | Zero unapproved out-of-process production changes | Any new unconfirmed episode |
| Drift remediation time | Resolve production drift within policy SLA | Overdue episode |
| Untagged resource cost | Below approved budget threshold | Unowned costs climb |
| Temporary resource expiry | Temporary resources cleaned within deadline | Overdue or missing owner |

Thresholds are illustrative. Establish targets using real baselines, service requirements, and risk tolerance. A slow p95 plan alert should trigger investigation into state size, API latency, or backend contention; never blindly raise timeouts without finding the root cause.

For production manual changes, alerting on individual unapproved episodes is usually more effective than waiting for a monthly percentage breach. For duration and failure rates, use sufficiently wide windows to avoid noisy alerts on low run volumes.

## 9. Collecting Data and Standardizing Events

To link metrics, each IaC run should emit consistent metadata. An event record might include:

```json
{
  "run_id": "run-2026-1202-0042",
  "commit_sha": "abc123...",
  "root_module": "environments/prod/orders",
  "environment": "prod",
  "owner": "orders-team",
  "trigger": "pull_request",
  "stage": "apply",
  "started_at": "2026-12-02T10:00:00Z",
  "finished_at": "2026-12-02T10:04:35Z",
  "duration_seconds": 275,
  "outcome": "success",
  "resource_create": 1,
  "resource_update": 2,
  "resource_replace": 0,
  "resource_destroy": 0,
  "failure_category": null
}
```

This is an illustrative schema, not a format mandated by any CI vendor. Never put tokens, passwords, secret values, state snapshots, or raw plans into events. When recording actors, store internal identifiers or policy categories rather than copying credentials.

Metrics can be named consistently, for example:

- `iac_pipeline_duration_seconds`
- `iac_terraform_plan_duration_seconds`
- `iac_terraform_apply_duration_seconds`
- `iac_pipeline_runs_total`
- `iac_pipeline_failures_total`
- `iac_manual_change_episodes_total`
- `iac_drift_findings_total`
- `iac_drift_remediation_duration_seconds`
- `iac_managed_resource_count`
- `iac_cloud_cost_amount`

Keep names and labels consistent. Avoid high-cardinality metric labels like commit SHA, resource ID, or run ID; those fit logs/events or traces better. Metrics should stick to bounded labels such as module, environment, stage, outcome, and owner group.

## 10. Example: Evaluating One Month of Operations

Suppose the platform team tracks a production root module over 30 days:

| Metric | Result |
|---|---:|
| Completed pipeline runs | 120 |
| Failed pipeline runs | 6 |
| Plan duration p50 | 2.5 minutes |
| Plan duration p95 | 11 minutes |
| Apply duration p50 | 4 minutes |
| Apply duration p95 | 19 minutes |
| Confirmed out-of-IaC change episodes | 4 |
| Managed IaC resources | 80 |
| Open drift findings at period end | 2 |

Pipeline failure rate:

\[
\frac{6}{120}\times100\%=5\%
\]

Out-of-IaC change episode rate per 100 resources:

\[
\frac{4}{80}\times100=5
\]

How to interpret the results:

- The 5% failure rate exceeds the illustrative 3% target; classify the six failures by stage and cause.
- Plan p95 is 11 minutes compared to 2.5 minutes p50; inspect the slow runs for state size, refresh overhead, API latency, and lock contention.
- Four out-of-IaC change episodes occurred; determine which were approved, which were exceptions, and whether drift resulted.
- Two open drift findings indicate incomplete reconciliation or code updates.
- Reconcile resource costs following changes to catch leftover temporary or replacement resources.

Never jump to conclusions from numbers alone. Open the corresponding run records, audit events, plan summaries, and change requests before deciding on actions.

## 11. Investigating Increasing Execution Duration

When plan or apply slows unusually, trace from stage data to root cause:

1. Compare queue time vs. execution time to separate runner bottlenecks from Terraform commands.
2. Check init duration, provider downloads, and module sources.
3. Compare plan duration against resource counts and refreshed data source types.
4. Check backend lock waits and concurrent runs.
5. Inspect provider API latency, throttling, and quotas.
6. Check for resources with inherently slow creation or replacement times.
7. Compare against recent Terraform/provider upgrades or module refactors.

Improvements may include safe dependency caching, splitting states by ownership and lifecycle, trimming unneeded data sources, tuning concurrency, or handling API throttling. Never split state solely to speed up plans if doing so creates excessive cross-state dependencies and orchestration complexity.

## 12. Investigating Increasing Failure Rates

When failure rates climb, first categorize failures by stage and cause. Examples:

- Rising validate/test failures after a module change: inspect input contracts and consumers.
- Rising init failures: check registry, provider versions, network, and caches.
- Rising plan failures: check read permissions, API availability, state, and data sources.
- Rising apply failures: check quotas, IAM, resource conflicts, eventual consistency, and replacement actions.
- Rising post-deploy failures: check applications, DNS, secrets, network paths, and health checks.

Track retry rates and time from initial failure to eventual success. A successful retry does not erase the initial failure; it only shows recovery after one or more attempts.

For production failures, link runs to incident IDs, coordinators, and remediation actions. Never use repeated retries to mask failure rates.

## 13. Investigating Increasing Manual Changes

If out-of-IaC change episodes increase, assess whether this signals cumbersome workflows, missing self-service capabilities, automation gaps, or control issues.

Analyze by:

- Actor category and owning team.
- Resource type and environment.
- Type of attributes modified.
- Presence of linked change requests or incidents.
- Time from change to detection.
- Time from detection to reconciliation.
- Frequency of repeated manual edits on the same resource.

If many manual changes are emergency exceptions, runbooks or pipelines may fail to meet operational needs. If unapproved changes cluster around sensitive resources, review IAM, audit alerts, and break-glass workflows.

The goal is not to eliminate all manual changes by banning every emergency action. The goal is ensuring changes have an owner, justification, audit trail, and are either reflected back into code or reverted within a defined deadline.

## 14. Tying Metrics to Improvement Actions

Metrics should drive verifiable actions:

| Observation | Investigation Question | Potential Action |
|---|---|---|
| Plan p95 rising | Large state, lock wait, or slow APIs? | Break down stages, optimize dependencies, or adjust partitioning |
| Apply failures rising | Quota, IAM, or resource conflicts? | Fix policies, request quotas, or adjust deployment order |
| High retry rate | Why do first attempts frequently fail? | Fix root cause instead of increasing retries indefinitely |
| Manual changes rising | Which teams and resources get edited most? | Improve self-service, pipelines, or permissions |
| Long-lived drift | Missing owner, approval, or reconciliation workflow? | Assign owners, deadlines, and overdue alerts |
| Post-deployment cost spike | Which resources rose and was it expected? | Review sizing, autoscaling, tags, and cleanup |
| Overdue temporary resources | Missing cleanup jobs or expiry metadata? | Add TTL/`ExpiresAt` and verify cleanup |

After implementing improvements, keep measuring with the same definitions and time windows to verify impact. Never alter calculation formulas mid-period simply to make metrics look better.

## 15. Common Mistakes When Building IaC Observability

- **Measuring only total pipeline time:** hides whether delays sit in queue, plan, approval, or apply.
- **Using averages only:** misses slow outliers in p95/p99.
- **Counting plan exit code 2 as an error:** confuses plans with changes against failed commands.
- **Not defining the failure rate denominator:** teams calculate rates inconsistently.
- **Counting every audit API event as a manual change:** inflates logical change counts.
- **Assuming every out-of-Terraform API event is human-driven:** overlooks controllers, autoscaling, and cloud services.
- **Relying solely on Terraform plans to spot manual changes:** lacks an audit trail of actor and timestamp.
- **Mixing approved changes with unauthorized changes:** distorts governance metrics.
- **Omitting tags/owners:** hinders cost allocation and accountability.
- **Adding resource IDs or commit SHAs to metric labels:** creates high cardinality and hurts metric system performance.
- **Putting plans, state, or secrets into dashboards:** creates additional sensitive data exposure.
- **Setting arbitrary alert thresholds:** causes noisy alerts or misses real issues.
- **Collecting data without an owner:** metrics exist without driving action.

## 16. Setup Checklist for Monitoring

Before putting dashboards and alerts into production, confirm:

- [ ] Start/end boundaries defined for pipeline, plan, apply, and approval.
- [ ] Queue time separated from execution time.
- [ ] p50/p95 and sample counts tracked by module, environment, and stage.
- [ ] Failure rate has an explicit denominator and clear retry/cancel rules.
- [ ] Failures classified by stage and root cause.
- [ ] `terraform plan -detailed-exitcode` codes 0/1/2 interpreted accurately.
- [ ] Audit logs enabled and capturing actor, resource, action, and timestamp.
- [ ] Out-of-IaC changes grouped into change episodes under consistent rules.
- [ ] Controller and cloud service changes classified separately.
- [ ] Drift findings assigned owners, statuses, and resolution deadlines.
- [ ] Resources carry tags/labels for service, environment, owner, and cost center.
- [ ] Dashboards exclude secrets, state, and raw plans.
- [ ] Metric label cardinality is bounded.
- [ ] Alert thresholds reflect baselines and risk levels.
- [ ] Every alert has an owner and investigation guide.

## Conclusion

Measuring execution duration, failure rate, and manual change volume lets teams evaluate IaC operational quality with verifiable data. Break durations down by stage and track percentiles; define failure rates with clear denominators and root-cause categories; combine audit logs, inventories, and Terraform plans to surface out-of-process changes. By tying metrics to owners, cost tags, drift remediation, and improvement actions, teams can shorten deployment times, cut recurring failures, strengthen change control, and curb unmanaged resource costs.
