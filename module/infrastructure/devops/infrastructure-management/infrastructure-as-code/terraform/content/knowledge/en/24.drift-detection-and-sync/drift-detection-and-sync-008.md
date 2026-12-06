# Scheduling Drift Checks and Classifying Severity

## 1. What is drift in Terraform?

Drift is the discrepancy between actual infrastructure state and the state Terraform expects or has recorded. Drift typically appears when someone modifies a resource directly in the cloud console/CLI, another automated system updates the resource, a deployment only partially completes, or a resource is deleted outside Terraform.

For example, Terraform manages a security group allowing application access on port 443. Later, an operator opens port 22 directly in the cloud console. Terraform state has not recorded this change, while actual infrastructure now differs from configuration. The next plan can detect the discrepancy and propose returning the security group to its declared configuration.

Drift is not always an incident. A change outside Terraform may have been approved during an incident or represent an intentional handoff step. What matters is detecting it early, identifying the origin, assessing impact, and choosing a controlled response.

## 2. Distinguishing configuration, state, and remote infrastructure

To read drift results accurately, distinguish three states:

| Component | Role | Example |
| --- | --- | --- |
| Configuration | Desired state declared in HCL | Security group allows only HTTPS |
| Terraform state | Snapshot and bindings Terraform currently stores | State records the security group with existing rules |
| Remote infrastructure | Actual resources in cloud/APIs | Security group currently has an extra SSH rule from manual edit |

During planning, Terraform refreshes managed resources by reading information from providers, then compares the observed data against configuration. An actual out-of-band change may appear in a plan as an external change, in-place update, replacement, or destroy depending on attributes and configuration.

Terraform only refreshes resources that have bindings in state. A new resource created outside Terraform without being imported typically does not appear automatically in state and will not necessarily be detected by a root module's plan. To find unmanaged resources, add cloud inventory, CSPM, asset discovery, or suitable inventory tools.

## 3. Two planning approaches for drift detection

Terraform can detect out-of-band changes through a normal plan or a refresh-only plan. The two approaches answer slightly different questions.

**Normal plan:**

```bash
terraform plan
```

Terraform refreshes resource data from providers and compares observed status against configuration. The plan may propose changes to bring infrastructure to the desired state. Output can include both drift and changes from new HCL commits, so reviewers must separate the two causes.

**Refresh-only plan:**

```bash
terraform plan -refresh-only
```

This mode focuses on presenting changes Terraform would record into state based on the remote status read. It helps identify differences between current state and real objects Terraform manages, without proposing modifications to remote objects to match configuration.

`terraform plan -refresh-only` only generates a plan; it does not write state to the backend and does not alter cloud resources. Only `terraform apply -refresh-only` records those observations into state, without editing remote infrastructure. Run refresh-only apply only after verifying the out-of-band change is intentional and approved.

Do not use the legacy `terraform refresh` command in new workflows. Use plan/apply with `-refresh-only` so the plan can be reviewed before syncing state.

## 4. Designing a check schedule based on risk

No single cadence fits every system. Check schedules should be based on environment criticality, rate of change, data sensitivity, compliance requirements, and provider API limits.

Sample starting schedule for teams to tailor:

| Scope | Reference frequency | Rationale |
| --- | --- | --- |
| Production with sensitive data or Internet exposure | Daily; potentially more often for high-risk systems | Early detection of security and data changes |
| Standard application production | Daily | Balance between freshness and operational overhead |
| Staging / pre-production | Daily or several times per week | Catch discrepancies before release cycles |
| Development / sandbox | Weekly or after major change waves | Rapidly changing environment with lower risk |
| Critical foundational resources such as IAM, networking, key management | Dedicated schedule and post-change-event | High impact if altered out-of-process |

These frequencies are starting points, not universal SLAs. One production system might require hourly or event-driven checks; a short-lived sandbox might only need checking before reuse.

Combine periodic schedules with event-triggered checks—for example, after emergency manual edits, after incidents, after migrations, or when cloud audit logs detect sensitive operations. Event-triggered checks shorten drift dwell time without needing overly dense polling plans.

## 5. Selecting execution scope for each check

Each check must clearly specify the root module, backend, state, workspace, and environment. Do not run a command from an umbrella directory holding multiple root modules without knowing which state is being checked.

Minimum metadata for a drift job:

- Module/root directory and repository.
- Environment, cloud account/project/subscription, and region involved.
- Backend/state identity and workspace.
- Commit SHA and configuration branch used.
- Terraform CLI version and provider lock file.
- Cloud identity used by the job.
- Start/end timestamps and pipeline run ID.

A CLI workspace only selects a state within the backend. It does not independently prove the target cloud account. The job must verify the actual account/project/subscription via appropriate identity and policies before treating results as valid.

For production environments, use isolated root module, backend, or state permissions to limit blast radius. Each job should inspect only its assigned state.

## 6. Running drift checks safely in CI/CD

Periodic jobs typically only need to read providers and state to generate a plan. Use an identity with the minimum read permissions required for refresh; do not grant apply or destroy permissions to drift-detection-only jobs.

A reference workflow:

```bash
terraform init -lockfile=readonly
terraform workspace select production
terraform plan -refresh-only -detailed-exitcode -out=drift.tfplan
```

The example above assumes the root module and workspace are configured properly. In production pipelines, select workspaces explicitly and verify cloud identity/account independently.

If you need a readable output for reviewers:

```bash
terraform show -no-color drift.tfplan > drift-plan.txt
```

Saved plans and plan text can contain sensitive information. Store artifacts in an access-controlled location, set retention periods, and do not print full plan JSON to public logs.

Plans normally do not write state to the backend or modify resources. However, they can read data through providers, call data sources, and execute external data sources per configuration. Therefore, runners must still be secured, data sources/external programs reviewed, and credentials kept least-privilege.

## 7. Understanding exit codes with -detailed-exitcode

When running `terraform plan -detailed-exitcode`, Terraform returns three codes:

| Code | Meaning | Action in drift job |
| ---: | --- | --- |
| `0` | Plan succeeded, no changes | Record clean check |
| `1` | Plan encountered an error | Report check failure; do not conclude environment is clean |
| `2` | Plan succeeded, changes present | Save output and send to drift classification step |

Code `2` does not indicate how severe the drift is. Nor does it prove all changes in the plan are drift; in normal plans, changes may stem from HCL commits. With refresh-only, changes indicate data Terraform would sync into state for managed resources.

Bash example handling exit codes without mistaking code `2` for an error:

```bash
if terraform plan -refresh-only -detailed-exitcode -out=drift.tfplan; then
  plan_exit_code=0
else
  plan_exit_code=$?
fi

case "$plan_exit_code" in
  0)
    echo "No drift detected for managed resources."
    ;;
  1)
    echo "Drift check failed; investigate the plan error."
    exit 1
    ;;
  2)
    echo "Changes detected; classify the drift before taking action."
    ;;
  *)
    echo "Unexpected Terraform exit code: $plan_exit_code"
    exit 1
    ;;
esac
```

In pipelines, represent `clean`, `changes_detected`, and `check_error` as distinct statuses. Do not use logic saying "non-zero means critical drift" because authentication, provider, or backend errors also return `1`.

## 8. Coordinating schedules and avoiding competing runs

Two jobs touching the same state can contend for locks or interfere during investigation. Backend locking must be enabled and pipelines should limit concurrency per state identity.

Coordination principles:

- Assign each backend/state its own concurrency group.
- Have drift jobs wait or perform bounded retries when state is locked by a legitimate apply.
- Do not run `-lock=false` to bypass lock contention.
- Use `-lock-timeout` suited to typical deployment durations.
- Avoid running drift checks concurrently with state migrations/recoveries on the same state.
- Log which job holds the lock when a check has to wait.

Example command waiting up to five minutes for a lock:

```bash
terraform plan -refresh-only -lock-timeout=5m
```

If the job cannot acquire the lock, record it as `check_deferred` or `check_error` per policy. Do not treat it as a clean result, and never break locks just to keep the drift schedule running.

## 9. Classifying drift by severity of impact

Not all discrepancies require the same urgency. Classification should be based on actual impact, not merely the count of changed resources.

| Severity | Example signs | Recommended response |
| --- | --- | --- |
| Critical | Unintended public exposure, broad admin privileges, encryption disabled, unauthorized production data changes, or signs of compromise | Open an incident immediately, notify security/on-call, contain impact, and preserve evidence |
| High | Changes to networking/routes, IAM, databases, backups, or production resources risking outage or data loss | Assign owner for urgent handling, evaluate rollback/restore, and require approval |
| Medium | Limited-scope production configuration changes or staging drift affecting an upcoming release | Create a ticket with SLA deadline, identify origin, and schedule sync |
| Low | Tags, descriptions, or metadata with no significant runtime, security, or cost impact | Batch into backlog or next standardization cycle |
| Informational / expected | Pre-approved changes, autoscaling adjustments, or pre-designed dynamic attributes | Link evidence, confirm policy, and close alert if legitimate |

Specific severity definitions and SLAs must be defined by the organization. A tag change might be Low in dev, yet Medium if that tag governs billing, policies, or mandatory ownership.

If the impact scope of an IAM, network, or data change is unclear, do not self-downgrade to low. Escalate temporarily to the domain owner or on-call to assess under incident procedures.

## 10. Criteria for severity evaluation

For consistent classification, score across these dimensions:

- **Security exposure:** does it open public access, broaden IAM, alter trust policies, or disable encryption/logging?
- **Data impact:** does it affect databases, object storage, backups, retention, or key management?
- **Availability:** does it change load balancers, routes, DNS, capacity, autoscaling, or failover?
- **Scope:** is one resource, one service, or multiple accounts/regions/environments affected?
- **Reversibility:** can it be restored in-place or does it require replacement, data restore, or downtime?
- **Authorization:** is the change linked to a valid ticket, PR, approval, and actor?
- **Duration:** how long has the drift existed, and does risk compound over time?

Do not rely solely on `Plan: 1 to add, 1 to change, 0 to destroy` to judge severity. A single IAM policy edit can be far riskier than many tag edits; a destroy operation can be safe if the resource was properly decommissioned.

## 11. Distinguishing real drift from approved changes

When a difference is detected, first cross-check change history:

1. Did a PR/commit recently change configuration?
2. Did an apply run execute on this state around when drift appeared?
3. Is there an approved emergency ticket or change request?
4. Do cloud audit logs show which principal modified the resource?
5. Is an automated system like autoscaling, certificate rotation, or a platform controller permitted to update this attribute?
6. Did a provider change how attributes are read/normalized or return different computed values?

If the change was approved, link the alert to the ticket/PR and confirm Terraform configuration was updated or there is a valid reason not to manage that attribute. If the change lacks a clear origin, keep the alert open and escalate to the owner for investigation.

Do not use `ignore_changes` to bulk-close alerts. Attributes should only be ignored when the module intentionally delegates control to another system and the README explains that boundary.

## 12. Choosing synchronization after classification

Once the cause is understood, pick one of the handling paths:

| Conclusion | Handling direction |
| --- | --- |
| Unintended change, HCL remains standard | Generate normal plan to bring remote object to declared config; review and apply |
| Out-of-band change approved and kept long term | Update HCL to reflect desired state, then generate a new plan |
| Accepted change needing only state sync | Review `terraform plan -refresh-only`, then apply refresh-only per approval |
| New resource needing Terraform management | Use `import` block or `terraform import`, then write config and check plan |
| Resource needing handoff out of Terraform | Use `removed` with `destroy = false` or `terraform state rm` per state migration workflow |
| Unidentified origin or signs of intrusion | Open incident, preserve logs, and do not auto-sync/overwrite |

`terraform apply -refresh-only` accepts observed remote values into state; it does not bring remote objects back to HCL and does not remove unintended changes. Use it only when the right decision is updating the state snapshot to reflect actual state.

If Terraform needs to fix infrastructure to match configuration, use a normal plan and review provider operations. Never auto-apply a drift plan solely because a job runs on a schedule.

## 13. Triage workflow from alert to ticket closure

A handling workflow can include:

1. Receive alert with environment, state identity, workspace, run ID, and plan artifact.
2. Confirm the job inspected the right account/project/subscription and right commit.
3. Check whether any apply, migration, or other operation is running on the state.
4. Inspect the plan to identify resource address and changed attributes.
5. Cross-check PRs, tickets, approvals, and cloud audit logs to find the actor/cause.
6. Evaluate security, data, availability, scope, and recoverability.
7. Assign severity, owner, and remediation deadline per policy.
8. Select action: revert to HCL, update HCL, refresh-only apply, import, or handoff.
9. Require review/approval before operations modifying cloud or state.
10. Re-run `plan` post-remediation and verify the alert is resolved.
11. Store evidence, update the ticket, and document the root cause.

If Critical/High drift risks active exploitation or data loss, transition to the organization's incident response process. Do not wait for the next scheduled drift run and never apply hastily before understanding impact.

## 14. Managing noise and false positives

Some differences appear due to providers or services returning dynamic values, eventual consistency, or externally managed attributes. Examples:

- Computed attributes normalized by the cloud after creation.
- Timestamp, status, or metadata fields updated by platform operations.
- Autoscaling adjusting instance counts under load.
- Other controllers updating tags or annotations per policy.
- APIs returning temporarily inconsistent data right after an apply.
- Newer providers changing value normalization or schemas.

Do not automatically ignore every frequently changing attribute. First determine which system is the source of truth and who is responsible for controlling that attribute.

If an attribute is intentionally managed by another system, consider `lifecycle.ignore_changes` on the exact resource/attribute. Documentation must state the rationale, owner, and how that attribute is checked outside Terraform. `ignore_changes` makes Terraform skip the specified difference during updates; it does not stop external systems from changing resources and is not a security control.

Track the rate of alerts confirmed as true drift, recurring alerts, and time to resolution. If a false positive pattern repeats often, fix configuration, provider, or policy at the source rather than closing tickets manually.

## 15. Limitations of drift detection

Drift checks are not a tool that detects every change across the entire cloud:

- Terraform only refreshes resources present in the active root module's state.
- New unimported resources may not be detected by that state's plan.
- Data sources read data without managing the lifecycle of queried resources.
- Providers may not expose all attributes or necessary APIs.
- Insufficient read permissions can cause refresh failures or incomplete data.
- `-refresh=false` skips refresh and is unsuitable for drift checks.
- A clean plan does not prove there are no unmanaged resources outside state scope.
- A drift-free plan does not replace cloud audit logs, CSPM, vulnerability scans, or asset inventory.

Therefore, drift detection should be one layer in an infrastructure governance system. Combine `terraform plan` with cloud inventory, audit events, policy scanning, and monitoring for broader observability.

## 16. Protecting state, artifacts, and drift job identities

Periodic jobs need enough permissions to read state and query resources, but should not have apply permissions if their sole purpose is detection. Required controls:

- Separate workload identity per environment, preferring short-lived credentials.
- Backend permissions restricted to the assigned state.
- State encryption, locking, and backup/versioning per backend capabilities.
- Restricted viewing permissions for plans, plan JSON, and logs since they may contain sensitive data.
- Retention policies for artifacts and logs.
- Audit logs recording actor, pipeline run, timestamp, backend/workspace, and outcome.
- Concurrency controls to avoid conflicting with applies/migrations.

Do not store long-lived access keys in repositories or committed tfvars files. Do not share credentials between dev and production. `sensitive = true` only masks certain values in UI/CLI output; it does not encrypt state or saved plans.

## 17. Reporting and operational metrics

A useful drift report should show:

| Field | Purpose |
| --- | --- |
| Environment / state identity | Identify inspection scope |
| Last successful check | Know when the latest check actually completed |
| Exit code / job status | Distinguish clean, changes present, and check error |
| Resource address | Identify affected object |
| Changed attributes | Understand drift content |
| Severity / confidence | Prioritize handling and certainty level |
| Suspected actor/source | Link to cloud audit logs or tickets |
| Owner / due date | Assign accountability and deadline |
| Resolution | Record revert, HCL update, refresh-only, import, or handoff |
| Evidence links | Plan, PR, approval, apply run, logs, and tests |

Trackable metrics:

- Percentage of states with drift out of total states checked.
- Open Critical/High drift count.
- Median time from detection to classification and remediation.
- False positive alert rate.
- Check failure rate due to credentials, backend, provider, or lock contention.
- Recurring drift rate from the same root cause.
- Percentage of states overdue for scheduled checks.

Do not count a failed job as a clean check. Dashboards must distinguish `clean`, `changes_detected`, `check_error`, `check_deferred`, and `not_scheduled`.

## 18. Example drift schedule and processing flow

Reference schedule example:

```text
Production:  daily at 01:00 UTC
Staging:     daily at 02:00 UTC
Development: every Monday at 03:00 UTC
```

The schedule above is illustrative. Pick an explicit timezone, avoid overlapping backups or maintenance windows, and tune for API load, state count, and risk requirements. Add event-triggered checks after manual operations or incidents.

Processing flow:

```mermaid
flowchart TD
  A[Scheduler starts drift job] --> B[Verify backend, workspace and cloud identity]
  B --> C[Run terraform plan -refresh-only]
  C --> D{Exit code}
  D -->|0| E[Record clean check]
  D -->|1| F[Record check error and alert operator]
  D -->|2| G[Save plan evidence and classify changes]
  G --> H{Severity}
  H -->|Critical / High| I[Incident or urgent ticket]
  H -->|Medium / Low| J[Assign owner and due date]
  I --> K[Investigate source and approve resolution]
  J --> K
  K --> L[Apply approved remediation or refresh-only sync]
  L --> M[Run plan again and verify]
```

The scheduler only generates evidence and alerts. Remediation or refresh-only apply steps require an authoritative decision and a plan reviewed per policy.

## 19. Drift detection design checklist

- [ ] Every root module/state has a clear schedule and owner.
- [ ] Cadence is risk-based and documented with timezone.
- [ ] Jobs verify the correct backend, workspace, account/project/subscription.
- [ ] Terraform/provider versions are locked and reproducible.
- [ ] Jobs use a read-only identity suitable for refresh.
- [ ] Backend locking and concurrency controls are enabled.
- [ ] `-refresh=false` and `-lock=false` are not used for routine drift checks.
- [ ] Outcomes distinguish clean, changes, error, and deferred.
- [ ] Plan artifacts/logs are protected with retention limits.
- [ ] Drift is classified by security, data, availability, scope, and reversibility.
- [ ] Critical/High findings have owners/on-call and incident procedures.
- [ ] PRs, tickets, approvals, and cloud audit logs are cross-checked.
- [ ] Applies or refresh-only applies are never triggered automatically just by schedule.
- [ ] Procedures exist for HCL updates, restores, imports, or handoffs.
- [ ] Post-remediation verification and recurring-drift tracking are in place.

## 20. Conclusion

Scheduling drift checks surfaces discrepancies between configuration, Terraform state, and real infrastructure before they escalate into incidents. Normal `terraform plan` shows what Terraform wants to do to match configuration; `terraform plan -refresh-only` focuses on how state would change to reflect managed objects. Exit codes `0`, `1`, and `2` must be distinguished as clean, check error, and changes present.

Choose frequency based on risk, verify the exact backend/workspace/account, use a least-privilege read identity, and avoid competing jobs on the same state. When drift is detected, verify its origin and classify by security, data, availability, scope, and recoverability. Only after obtaining owner input and approval should you bring infrastructure back to HCL, update HCL, apply refresh-only sync, import, or hand off. Drift detection adds value when every alert leads to an accountable decision with evidence preserved until verification completes.
