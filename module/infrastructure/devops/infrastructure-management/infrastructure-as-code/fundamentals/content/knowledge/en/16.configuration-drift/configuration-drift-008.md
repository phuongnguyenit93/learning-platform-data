# Monitoring Drift Periodically and Reducing Meaningless Repeat Alerts

Infrastructure managed by Infrastructure as Code (IaC) can still change outside code. An engineer may edit a security group in the cloud console, an autoscaler may adjust machine counts, a platform service may add tags, or another pipeline may update configuration. If these changes are not reflected in the authoritative configuration source, actual state can drift from desired state.

**Periodic configuration drift monitoring is running scheduled checks to compare IaC code, state, and actual infrastructure, recording differences that require investigation, and sending alerts based on impact level.** A good monitoring system must distinguish unexpected changes from approved ones, group alerts sharing the same cause, and avoid sending the same notification repeatedly on every scan.

In the `DEVOPS_IAC_FUNDAMENTALS` module, the goal is to describe desired infrastructure state, manage state, and handle configuration drift so environments remain reproducible. Periodic drift monitoring helps teams know when infrastructure has diverged from code definitions. Workflow quality depends on consistency of code and inputs, provider state-reading capabilities, runner permissions, and how alerts are handled after detection.

## Configuration Drift and Why Periodic Monitoring Matters

Configuration drift is the discrepancy between actual infrastructure state and the state described or managed in IaC code. Drift can arise from:

- Manual operations via console, CLI, or API.
- Another pipeline or automation tool modifying the same resource.
- Autoscalers, controllers, or managed services adjusting attributes at runtime.
- Emergency changes to restore service not yet updated in Git.
- Providers or APIs returning different values after the service normalizes configuration.
- Resources created outside IaC or modified after being imported into state.

Not every difference is an incident. Some changes are designed behavior, such as an autoscaler increasing node count under load. Others are approved changes not yet updated in code. Conversely, a small change like opening an administrative port to the Internet can create major risk even though it affects only one attribute.

Periodic monitoring helps:

- Detect out-of-band changes before they persist too long.
- Identify affected resources, environments, and attributes.
- Distinguish expected changes from changes needing investigation.
- Update code or restore standard state in a controlled manner.
- Measure drift lifetime and evaluate IaC workflow effectiveness.
- Identify resource groups frequently edited manually or lacking clear ownership.

A plan showing no changes does not prove the entire system has no drift. The tool can only check resources within state scope and attributes readable by the provider/API. Systems not managed by IaC need separate inventory or monitoring mechanisms.

## Three Data Sources to Cross-Check

When looking for drift, understand the three data sources the IaC tool uses:

| Source | Contents | Question to Answer |
|---|---|---|
| IaC code and inputs | Desired state, variables, module/provider versions | Which configuration version is the source of truth for this environment? |
| State | Mapping of resource addresses to managed resources and recorded attributes | Which backend holds state, and is it current and consistent? |
| Actual infrastructure | Attributes read by provider/API from the platform | Did any changes occur outside code or outside the latest apply? |

Terraform can refresh information from the provider during planning and then compare actual state against configuration. Thus, a scheduled plan can detect differences even when there are no new commits. However, if the pipeline checks out the wrong branch, variables, or module version, results may reflect undeployed code changes rather than out-of-band drift.

To isolate drift, run checks from the exact latest deployed commit and the exact same set of variables, workspace, backend, account, project, and region. If source code changed without being applied yet, that is a desired change pending deployment; distinguish it from direct changes on infrastructure.

## Using Terraform Plan to Detect Drift

There are two related checks serving different purposes: normal plan and refresh-only plan.

### Normal Plan

```bash
terraform init -lockfile=readonly
terraform plan -detailed-exitcode -no-color
```

A normal plan refreshes state from the provider by default, then compares results against desired configuration. Output may propose creating, updating, replacing, or deleting resources. If IaC code reflects the deployed version, unexpected actions may signal drift needing investigation.

However, a normal plan can also display changes caused by code or variable edits made after the latest apply. To use it as a drift check, pin the commit and inputs to the deployed release, or clearly separate pending-apply code changes.

### Refresh-Only Plan

```bash
terraform plan -refresh-only -detailed-exitcode -no-color
```

A refresh-only plan focuses on differences between state and actual objects read by the provider. It displays changes that would be recorded into state and outputs if applied. This mode does not plan modifications to actual infrastructure to bring it back to desired configuration.

This is useful when the team wants to spot out-of-band changes or evaluate accepting an approved change. If refresh-only is applied, Terraform updates state with the actual values read. Afterwards, a normal plan may still propose returning infrastructure to code if the new values are not reflected in configuration.

Do not auto-apply refresh-only just to make alerts disappear. First determine whether the change is approved and decide whether to update code or restore infrastructure.

### Understanding Exit Codes with `-detailed-exitcode`

With Terraform, `-detailed-exitcode` helps pipelines distinguish plan statuses:

| Exit Code | Meaning | Monitoring Action |
|---|---|---|
| `0` | Plan succeeded with no proposed changes | Record a clean scan |
| `1` | Error running plan | Trigger a check-failure alert; do not classify as drift |
| `2` | Plan succeeded with proposed changes | Parse plan contents, classify drift or pending-apply change |

Pipelines must handle exit code `2` as a changes-present outcome, not a command error. If using a shell configured to exit on non-zero codes, handle exit codes explicitly before ending the job.

Bash example:

```bash
set +e
terraform plan -refresh-only -detailed-exitcode -no-color
plan_rc=$?
set -e

case "$plan_rc" in
  0)
    echo "No remote changes detected"
    ;;
  1)
    echo "Terraform plan failed"
    exit 1
    ;;
  2)
    echo "Remote changes detected; classify and notify"
    ;;
  *)
    echo "Unexpected Terraform exit code: $plan_rc"
    exit 1
    ;;
esac
```

This is an example of exit-code handling. In real pipelines, route results through structured analysis and alerting rather than just printing messages to logs. Do not dump full plans that may contain sensitive data into public logs.

## Designing a Drift Scan Schedule

No single frequency fits all resource types. The scan schedule must balance detection latency, API cost, runtime, state locking behavior, and resource criticality.

A reference grouping:

| Resource Group | Reference Frequency | Reason |
|---|---|---|
| IAM, security groups, firewalls, public endpoints, and encryption config | Multiple times per day or combined with event-driven checks | Changes can directly impact security |
| Core networking, routes, DNS, load balancers, and cross-region links | Daily or more frequently by criticality | Drift can cause outages or misrouting |
| Databases, storage, backups, and retention policies | Daily or per data control requirements | Changes can affect integrity and recoverability |
| Compute, node pools, and stable application resources | Daily or a few times per week | Need to detect changes while accounting for controlled operational variance |
| Short-lived experimental resources | Lifecycle-based or upon major changes | Scanning too often adds load and low-value alerts |

The intervals above are only starting points for design. Adjust them based on detection requirements, API limits, runtime, and actual change cadence. High-risk resources may need event-based checks alongside scheduled scans.

### Scheduling Without Creating Conflicts

Drift jobs should be coordinated by backend, state, or workspace. Do not run multiple plans concurrently on the same state if that causes lock contention or reads inconsistent state alongside an active apply.

Measures:

- Use concurrency groups or distributed locks per state key.
- Avoid running drift scans while an apply pipeline on the same state is active.
- Set reasonable timeouts and record timed-out jobs as check errors, not drift.
- Use jitter or staggered schedules to avoid many workspaces calling APIs simultaneously.
- Define bounded retries for transient network or API errors.
- Record commit, timestamp, backend, workspace, account, and region for each scan.

State backends may require permissions to read, write lock metadata, and release locks even when a job only plans. The job identity should have provider read permissions at the needed scope and minimal backend permissions to execute the plan workflow. Do not grant resource apply permissions if the job is solely for drift detection.

## Standardizing Inputs to Avoid False Alerts

A scan is meaningful only when using the exact right set of inputs. If variables, providers, modules, or identities vary between runs, results can differ even when infrastructure was never edited directly.

Before planning, pin or record:

- The IaC commit or revision considered the deployed version.
- Terraform/OpenTofu CLI version and provider lock file.
- Module versions, module sources, and Git revisions.
- Variable files or environment variables used for the workspace.
- Backend, state key, workspace, account/project, region, and provider aliases.
- Execution identity and API read permissions.
- Network, proxy, CA, and API endpoint configurations.

Do not use `latest` images, modules from constantly changing Git branches, or unconstrained providers in a job requiring deterministic results. If a scan uses different inputs than the apply, the plan may propose changes due to configuration differences rather than drift.

## Classifying Results Before Sending Alerts

Do not send the same notification for every plan with changes. Classify the cause and impact level before selecting an alert channel.

A reference classification model:

| Result Type | Signs | Handling |
|---|---|---|
| Unexpected drift | Actual resources differ from deployed code with no matching change record | Open an alert for the owner and investigate |
| Approved change | Ticket, change window, or valid emergency action exists | Link evidence; update code or state per workflow |
| Desired change pending apply | New commit or variables not yet deployed | Transition to pending deployment status; do not alert as out-of-band drift |
| Controller-driven change | Autoscaler, Kubernetes controller, or managed service self-adjusting | Verify attribute and ownership; monitor safety bounds |
| Provider/API difference | Normalized value, computed field, or eventually consistent data | Check provider, schema, and next read |
| Check failure | API timeout, expired credentials, backend error, or provider load failure | Trigger a separate monitoring-failure alert |

Classification must rely on evidence such as deployed commits, change schedules, audit logs, resource owners, and plan/apply history. Do not automatically assume every change is unauthorized.

## Reducing Repeat Alerts with Deduplication

If the same drift persists across ten scans, the system should not send ten identical new alerts. Deduplication recognizes events belonging to the same issue and updates one open incident or alert.

An alert fingerprint can combine:

- Module ID, environment, workspace, or state key.
- Terraform resource address.
- Changed attribute or attribute group.
- Proposed action type such as update, replace, or destroy.
- Normalized root-cause identifier or change signature.

Do not put secret values or full plans into fingerprints. For sensitive attributes, store only the attribute name and a safely processed identifier, never raw values.

An alert record should track these fields:

| Field | Meaning |
|---|---|
| `first_seen` | Timestamp when drift was first detected |
| `last_seen` | Latest timestamp drift was still present |
| `occurrences` | Number of consecutive scans or total detections |
| `fingerprint` | Issue identifier key to group duplicate events |
| `severity` | Classified impact level |
| `owner` | Team or person accountable for handling |
| `status` | Open, acknowledged, investigating, suppressed, or resolved |
| `change_reference` | Related ticket or change request if any |
| `resolved_at` | Timestamp when drift was no longer detected or was resolved |

When a subsequent scan detects the same fingerprint, update `last_seen` and `occurrences` instead of creating a new incident. When drift disappears, mark it resolved and store resolution time so drift lifetime can be measured.

### Grouping by Root Cause

A single network change can cause many resources to appear in a plan: routes, subnets, firewall rules, and load balancers. Sending separate alerts for each can flood the on-call engineer with dozens of notifications for one root cause.

Group by:

- Same pull request or change ticket.
- Same module or platform stack.
- Same API call or action from one identity.
- Same detection window and dependency graph.
- Same resource group affected by one root change.

Grouping must not discard necessary details. The aggregated incident should link to the resource list and protected plan artifact while highlighting the highest impact.

## Reducing Noisy Alerts Without Hiding Risk

Some differences appear frequently without needing new incidents. However, disabling alerts indefinitely or broadly ignoring critical attributes can conceal dangerous drift.

### Identifying Intentionally Volatile Attributes

Common examples:

- Machine or replica counts adjusted by an autoscaler.
- Tags added by an asset management system.
- Platform-generated timestamps or metadata.
- Computed fields normalized by the API.
- Runtime values maintained by dedicated controllers.

For each attribute, identify the owner and which system is responsible for enforcing bounds. If Terraform should not converge an attribute after creation, consider `lifecycle.ignore_changes` for that exact attribute. Do not use `ignore_changes = all` just to make alerts vanish.

`ignore_changes` affects update planning for specified attributes; it is not an alerting system. Separately check how refresh-only plans, providers, and external monitoring tools represent that attribute. Attributes related to IAM, public access, encryption, backups, or networking should not be excluded from observation merely because they change frequently.

### Using Time Thresholds and Impact Levels

Not every drift needs immediate alerting. Thresholds can be applied based on resource type and risk level:

- Alert immediately when changes open public access, expand IAM privileges, disable encryption, or delete data-protection policies.
- Batch non-sensitive tag changes or known metadata updates.
- Wait for a second confirmation scan for differences likely caused by eventual consistency or transient API responses.
- Escalate severity when drift persists past allowed duration or recurs after closure.

Do not use the same wait window for all resource types. A firewall rule widening access may require immediate alerting; a missing reporting tag can be batched into a daily digest.

### Suppression and Maintenance Windows

Suppression may be necessary during maintenance windows or while an approved change is in progress. Each suppression should have:

- Owner and reason.
- Specific resource scope or fingerprint.
- Ticket/change reference.
- Start timestamp and expiration timestamp.
- Approver if required by policy.

Upon expiration, the system re-checks automatically and alerts if drift remains. Avoid indefinite suppressions or muting an entire workspace over one minor change. Even when an alert is suppressed, the event must still be logged for auditing and trend analysis.

## Designing Severity Levels and Alert Routing

Severity should reflect actual impact, not merely the number of changed resources.

| Level | Example | Reference Response |
|---|---|---|
| Critical | Unexpected public access, broad admin permissions, disabled encryption, or deleted critical backups | Notify on-call/security immediately; urgent investigation |
| High | Route, firewall, database configuration changes, or potentially disruptive resource replacement | Send to owner promptly; require acknowledgment and remediation plan |
| Medium | Application or resource misconfiguration with bounded impact | Create ticket and handle per team SLA |
| Low/Info | Non-sensitive metadata or tags, known differences | Log, summarize in reports, and monitor trends |

Routing by ownership sends alerts to the right team: network, security, platform, database, or application. If ownership cannot be identified, maintain a shared triage queue and an assignment SLA. Unowned alerts quickly turn into persistent noise.

A useful alert should answer:

1. Which resources and environments are affected?
2. Which attributes or actions differ from desired state?
3. When was it first seen and last seen?
4. Is there a related change request or deployment?
5. What is the impact level and who is the owner?
6. What should the recipient do next and where is the evidence?

## Combining Scheduled Scans with Change Events

Scheduled plans provide comprehensive periodic checks, but they do not always detect changes the moment they happen. Cloud audit logs, event buses, or configuration monitoring systems can emit events whenever an API modifies a resource.

Combined model:

```mermaid
flowchart TD
    A[Cloud audit events and change logs] --> C[Normalize events]
    B[Scheduled Terraform drift scan] --> C
    C --> D[Cross-check commit, state, and change records]
    D --> E[Classify and calculate severity]
    E --> F[Deduplicate and group by cause]
    F --> G{Alert needed?}
    G -- Yes --> H[Incident or notification to owner]
    G -- No --> I[Record or time-bound suppression]
    H --> J[Investigate and choose handling path]
    I --> K[Track on next scan]
    J --> K
    K --> L[Resolved or continue monitoring]
```

Event logs help detect actions quickly and identify who made the change. Drift scans confirm current resource state against code and state. The two sources complement each other: an event may no longer reflect final state if the change was reverted; a scan can detect a difference without revealing exactly who made it.

Do not treat event logs as a complete replacement for drift scans. Events can be missed, expire past retention, or fail to cover all change types. Conversely, scheduled scans have latency between runs. Combining both reduces observability gaps.

## Runner Permissions and Monitoring Data Protection

A drift detection job typically needs to read state and query providers to fetch actual attributes. It should not have resource apply permissions if its sole job is monitoring.

Best practices:

- Dedicated identity for drift scans, separate from deployment identities.
- Primarily read-only provider permissions for monitored resources.
- Backend permissions sufficient to read state and perform necessary locking operations; do not grant state write permissions if the job does not need to update state.
- Scope limits by account, project, region, and workspace.
- Short-lived credentials or workload identity whenever possible.
- Protect logs, plans, and state data because they may contain internal identifiers or sensitive values.
- Never post raw plans or secret values into chat channels, emails, or public tickets.
- Retain an audit trail of who ran scans, which commit was used, and where results were sent.

Some backends require lock metadata write permissions even when the job does not apply. This differs from permission to modify cloud resources. Grant exact backend permissions required by the locking protocol while keeping the provider identity read-only.

## Workflow for Handling a Drift Alert

When an alert is generated, responders should not immediately run apply just to clear the diff. First verify whether the change is valid.

1. **Confirm the alert:** check fingerprint, environment, resource, first detection time, and latest scan.
2. **Find the cause:** cross-check audit logs, commits, pull requests, deployment records, and change tickets.
3. **Assess impact:** evaluate effects on security, data, connectivity, cost, and availability.
4. **Choose a direction:** if approved, update code to reflect the new state; if unauthorized, restore desired state via IaC or recovery procedures.
5. **Review the plan:** generate a new plan from current code and state, reviewing actions before applying.
6. **Verify:** inspect resources and services after the change, re-run the scan, and confirm drift is resolved.
7. **Close the alert:** record handler, decision, evidence, and resolution time; update suppression if needed with a clear expiration.
8. **Prevent recurrence:** adjust permissions, processes, or tools if drift stems from repeated edits outside Git.

If a change is approved but code is not updated yet, do not just apply refresh-only and consider the issue finished. Update the source of truth and review the change so future runs continue reflecting true intent.

## Example: Daily Drift Scan for Production

Suppose a team manages production networking, servers, and IAM using a Terraform root module. Each day, a dedicated runner checks out the deployed commit, initializes the right backend and providers, and runs a refresh-only plan to look for out-of-band changes.

Reference flow:

1. Scheduler triggers the job during low-load hours.
2. Job fetches the commit from the latest deployment record and the exact production variable files.
3. Runner initializes Terraform using the committed lock file and production backend.
4. Job uses a resource read identity and minimal backend permissions to acquire state/lock.
5. Terraform generates a refresh-only plan with `-detailed-exitcode`.
6. If exit code is `0`, the job records a clean scan.
7. If exit code is `2`, the parser extracts modified resources and attributes; the system cross-checks change tickets and audit logs.
8. Drift sharing the same root cause is grouped into one incident; changes involving public access or IAM privileges are routed at critical/high severity.
9. If exit code is `1`, the job triggers a monitoring-failure alert and does not claim infrastructure drifted.
10. The owner investigates, updates code or restores configuration, then runs a verification plan.

This job does not apply plans. Modifying infrastructure still goes through pull requests, plan reviews, and deployment approvals. If the team decides to accept an out-of-code change, they update the source configuration and execute the appropriate state-sync workflow.

## Metrics for Evaluating Drift Monitoring Quality

Do not merely count alerts. A good system measures detection and remediation capability:

| Metric | Meaning |
|---|---|
| Detection coverage | Percentage of critical resources or states covered by scan schedules |
| Scan success rate | Percentage of jobs completing successfully, separated from API/backend errors |
| Mean time to detect (MTTD) | Average time from when drift occurs to when it is detected |
| Mean time to acknowledge | Time from alert to owner acknowledgment |
| Mean time to remediate (MTTR) | Time from detection until drift is handled and verified |
| Recurrence rate | Rate at which drift reappears after closure |
| Duplicate alert rate | Rate of repeated alerts for the same fingerprint or root cause |
| Suppression age | Duration suppressions remain active and count of overdue suppressions |
| Unowned drift | Number of issues lacking an accountable team |

If alerts drop sharply while coverage also drops or many resources are excluded from scans, that is not real improvement. If duplicate alert rate is high, fix fingerprinting or grouping rules. If the same drift keeps recurring, fix the root cause rather than merely extending suppressions.

## Common Mistakes

- **Scanning with the latest code instead of deployed code:** plans can report pending-apply desired changes as drift. Tie scans to deployment record commits.
- **Treating exit code `2` as a command error:** with `-detailed-exitcode`, code `2` means the plan succeeded with changes. Handle it as an outcome needing analysis.
- **Confusing refresh-only plans with remediation plans:** refresh-only proposes updating state, not fixing infrastructure. Use a normal plan to see actions converging back to code.
- **Auto-applying to clear alerts:** can persist unauthorized changes or cause outages. Investigate before choosing a remediation path.
- **Sending a new alert on every scan:** causes alert fatigue. Use fingerprints, incident state, and `last_seen` updates.
- **Collapsing all drift into one generic alert:** loses owner and impact context. Group by cause while retaining the resource list.
- **Suppressions without expiration:** dangerous drift can stay hidden indefinitely. Require owner, reason, scope, and expiration time.
- **Ignoring sensitive attributes to cut noise:** can hide IAM, firewall, or encryption changes. Only ignore attributes with separate owners and dedicated monitoring.
- **Running multiple scans against the same state:** causes lock contention or inconsistent results. Coordinate concurrency by state key.
- **Granting apply permissions to monitoring-only jobs:** expands blast radius if runners or workflows are compromised. Separate identities and permissions.
- **Failing to separate check errors from drift:** API timeouts or expired credentials do not prove configuration drifted. Create a distinct monitoring-failure status.
- **Closing alerts on a temporarily clean plan:** verify the root cause was addressed and drift does not unexpectedly reappear.

## Checklist for Designing a Drift Monitoring System

Before putting drift monitoring into production, verify:

- The list of critical states, workspaces, environments, and resources is defined.
- Scan schedules match risk levels and API rate limits.
- Scans use the exact deployed commit, variables, providers, modules, and backend.
- Jobs do not run concurrently with applies on the same state.
- Exit codes `0`, `1`, and `2` are handled distinctly.
- Normal plans and refresh-only plans are used for their proper purposes.
- Scan identities have provider read permissions and minimal backend permissions.
- Plans, state, logs, and sensitive values are protected.
- Alert fingerprints can deduplicate the same drift across multiple scans.
- Grouping rules exist by cause, severity, and ownership.
- Suppressions have a reason, owner, and expiration deadline.
- Workflows exist for investigating, updating code or restoring infrastructure, verifying, and closing alerts.
- Metrics exist for coverage, scan success, MTTD, MTTR, and duplicate rate.

## Conclusion

Periodic drift monitoring helps teams detect out-of-code changes before they become prolonged risks. A normal Terraform plan shows proposed actions to bring infrastructure back to configuration; a refresh-only plan shows differences that would be recorded into state. Use the right mode, exact deployed commits, and matching inputs to avoid mistaking pending-apply changes for drift.

To make alerts meaningful, the system must classify causes, evaluate impact, deduplicate by fingerprint, group by cause, and enforce time-bound suppressions. Monitoring jobs should use least privilege, never auto-apply, and store evidence safely. When every alert has an owner, remediation path, and verification criteria, drift monitoring becomes a valuable part of IaC operations rather than a source of continuous noise.