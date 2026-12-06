# Reducing Repetitive Manual Work While Preserving Auditability

Operations teams often spend significant time on repetitive tasks: checking backups, reconciling dashboards, provisioning requested accounts, rotating certificates, cleaning up expired resources, compiling reports, running health checks, and updating tickets. Automation can cut manual steps and improve response times, yet a misbehaving job can impact hundreds of resources faster than humans. Without clear owners, permissions, logs, and evidence, teams struggle to explain what automation did, why it acted, and how to recover.

In the **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS** module, routine operations must be consistent, observable, and auditable. This lesson guides you through identifying repetitive manual work, standardizing procedures prior to automation, designing automation with preconditions, approvals, least privilege, idempotency, and guardrails, preserving audits/evidence, handling exceptions, and maintaining safe manual fallback paths. The goal is reducing toil while retaining traceability, control, and proof of outcomes across production operations and the Operational Readiness Review (ORR).

## 1. Distinguishing Routine Operations, Toil, and Automation

A routine operation is operational work performed periodically or on known triggers to sustain service health. Tasks may demand expertise and judgment, such as checking capacity, reviewing alerts, verifying backups, or renewing certificates.

Toil is the manual, repetitive, automatable portion of work that yields no lasting value commensurate with continuing to perform it manually. Not every manual action is toil. Investigating a novel incident, assessing change risk, or accepting an exception requires human judgment.

Automation means using scripts, workflows, schedulers, event handlers, or platform capabilities to perform part of a procedure. Automation never equates to removing controls. Well-designed automation makes actions more consistent and results easier to verify.

| Concept | Question to answer | Example |
|---|---|---|
| Routine operation | What work is needed to keep the service healthy? | Daily backup verification. |
| Toil | Which part is repetitive, laborious, and standardizable? | Opening dashboards one by one and copying numbers into reports. |
| Automation | Which steps can be delegated to systems? | Collecting metrics and generating timestamped reports. |
| Control | How do we prevent automation from misfiring? | Read-only access, scope validation, and query limits. |
| Evidence | How do we prove the outcome? | Run ID, input reference, output, status, and audit record. |

### 1.1. Reducing toil is not automating everything

Before writing scripts, ask whether the work can be eliminated, reduced in frequency, simplified, or pushed upstream to the source system. Automating an unnecessary process only makes waste run faster.

A useful sequence of consideration:

1. **Eliminate:** drop unneeded steps or unused reports.
2. **Simplify:** reduce handoffs, duplicate forms, and unnecessary steps.
3. **Standardize:** unify inputs, preconditions, outputs, and success criteria.
4. **Automate:** automate stable, verifiable steps with clear boundaries.
5. **Review:** measure effectiveness, errors, and risks; update as systems evolve.

### 1.2. Preserving judgment-heavy decisions

Decisions such as accepting residual risk, deleting production data, changing security policies, failing over, resolving ambiguous transactions, or closing incidents may require authorized humans. Automation can gather evidence and propose actions, executing autonomously only within policy-delegated boundaries.

## 2. Identifying and Prioritizing Candidates for Automation

Do not start from a wish list of scripts to write. Observe actual work and measure cost, frequency, variability, and failure consequences.

### 2.1. Building a task inventory

For each routine, record:

- Task name and operational objective.
- Trigger: schedule, alert, ticket, event, or user request.
- Frequency and execution volume.
- Average and peak duration.
- Executor, reviewer, and owner.
- Affected systems, environments, and resources.
- Inputs, outputs, data sources, and required permissions.
- Manual decision points and common exceptions.
- Frequent errors, rework, and consequences.
- Current evidence captured and storage location.

### 2.2. Grouping routines

| Category | Examples | Automation potential |
|---|---|---|
| Read-only checks | Health, capacity, certificate expiry, backup status. | High if data sources are stable with clear thresholds. |
| Reporting | Aggregating SLIs/SLOs, incidents, capacity, and maintenance. | High if metric definitions and sources are consistent. |
| Repetitive provisioning | Creating namespaces, projects, roles, or templated resources. | High if approvals and policy guardrails exist. |
| Lifecycle tasks | Rotating certificates, cleaning artifacts, expiring temporary access. | Medium to high; needs timing and dependency control. |
| Remediation | Restarting workloads, scaling services, clearing queues. | Automate only when triggers and impacts are bounded and tested. |
| Destructive changes | Deleting data, revoking identities, dropping resources. | High risk; typically needs human approval or confirmation. |
| Judgment-heavy work | Incident diagnosis, risk acceptance, architectural decisions. | Assist with data; never auto-decide arbitrarily. |

### 2.3. Prioritization scoring

Score candidates along these dimensions:

| Factor | High score when |
|---|---|
| Frequency | Task occurs often. |
| Effort | Consumes significant operator minutes/hours. |
| Error rate | Prone to copy/paste mistakes, skipped steps, or drift. |
| Standardization | Inputs and steps are relatively stable. |
| Observability | Preconditions, outcomes, and states are measurable. |
| Risk | Mistake impact is low and boundable. |
| Reversibility | Safe to retry/roll back. |
| Business value | Clearly cuts response time or improves reliability. |

Prioritize high-frequency, stable, verifiable routines with controllable risk. High-effort work with frequent exceptions and destructive impact may need standardization or splitting before automating.

### 2.4. Estimating value

A simple monthly time-savings estimate:

\[
SavedHours = \frac{RunsPerMonth \times (ManualMinutes - AutomatedMinutes)}{60}
\]

For example, a report running 40 times/month taking 18 minutes manually and 3 minutes to verify post-automation saves roughly 10 hours/month. Subtract automation maintenance, failure handling, and result review time for realistic figures.

## 3. Standardizing Procedures Before Automating

Automation can only execute a documented procedure reliably. If every operator performs steps differently, a script merely hardcodes one variant without fixing underlying inconsistency.

### 3.1. Documenting current runbooks

Record every step, purpose, input, output, owner, and stop condition. Distinguish:

- Mandatory vs. conditional steps.
- Read-only checks vs. state-changing actions.
- Approval-gated vs. pre-authorized steps.
- Successful outcomes vs. unknown states.
- Retryable errors vs. errors requiring stop and escalation.

### 3.2. Defining input/output contracts

Every workflow needs typed, constrained inputs. Avoid passing raw free-form strings from chat or tickets straight into shell commands.

Example input contract:

```yaml
request:
  service: catalog-api
  environment: staging
  operation: certificate_expiry_check
  target_scope:
    - ingress/catalog
  requested_by: platform-operator
  change_reference: CHG-2041
  dry_run: true
```

Workflows must validate service, environment, operation, scope, requester, and change reference. Production runs must also check approvals and matching permissions.

Outputs should include:

- Run ID and correlation ID.
- Normalized inputs or input references.
- Start/end timestamps and time zone.
- Workflow/script version.
- Steps executed and per-step outcomes.
- Affected resources/records.
- Warnings, errors, and exceptions.
- Evidence links or artifact references.
- Final status: succeeded, partially_succeeded, failed, skipped, or requires_review.

### 3.3. Defining preconditions and postconditions

Preconditions state what must be true before running. Postconditions state the target state required after running.

Backup verification routine example:

- Precondition: right environment, valid read permissions on backup catalog, defined data timeframe, and retention policy.
- Action: fetch job status, backup ID, timestamp, and restore test records.
- Postcondition: every database in scope has a classified status; missing or overdue backups are clearly flagged.

Do not conclude “backups are good” solely from job success status. If proving recoverability is the goal, restore/integrity evidence per policy is required.

### 3.4. Handling exceptions before coding

List missing data, deleted resources, API timeouts, permission denials, unknown states, and partial results. Each exception needs a decision: retry, skip, pause, manual review, or escalate. Never let scripts pick destructive defaults when encountering unexpected states.

## 4. Designing Auditable Automation

Operational automation needs clear boundaries from trigger to evidence. Structure it into layers: trigger, validation, authorization, execution, verification, and record.

```mermaid
flowchart TD
    A[Schedule / Event / Request] --> B[Normalize input]
    B --> C[Validate scope and preconditions]
    C --> D{Authorized and approved?}
    D -->|No| E[Stop and request review]
    D -->|Yes| F[Execute bounded action]
    F --> G[Verify postconditions]
    G --> H{Expected state?}
    H -->|Yes| I[Store evidence and report]
    H -->|No| J[Stop, record partial state, escalate]
```

### 4.1. Triggers

Triggers may be:

- Schedule: cron, calendar, or workflow scheduler.
- Event: alerts, messages, webhooks, or resource state changes.
- Request: tickets, self-service portals, or approved API calls.
- Threshold: capacity, expiry, queue age, or SLO conditions.

Triggers must prevent duplicate runs and define policies for late, missing, or repeated events. Periodic jobs need owners, time zones, schedules, concurrency policies, and handling when a prior run is still active.

### 4.2. Validation

Before executing, check:

- Inputs are complete, typed, and allowlisted.
- Environment and resource scope are valid.
- Target resources exist in appropriate states.
- No change freeze or maintenance conflict exists.
- Required dependencies are healthy.
- Run ID/request ID has not already succeeded.
- Backup/recovery prerequisites pass for risky actions.
- Approvals are valid and cover the exact scope.

### 4.3. Authorization

Automation should run under a dedicated workload identity with least privilege per operation. Never embed static credentials in source code, scripts, or logs. Fetch secrets from a secret manager via approved, audited mechanisms.

### 4.4. Execution

Execute in small increments bounded by resource count, time, and concurrency. For multi-target changes, prefer small batches/canaries and halt if postconditions fail.

### 4.5. Verification

Verify real state from an independent authoritative source, not solely script exit codes. For example, after rotating a certificate, verify the endpoint presents the new certificate and client handshakes succeed.

### 4.6. Evidence and reporting

Store results in accessible systems with appropriate retention. Reports must distinguish success, partial success, skipped, and failed. Never collapse all outcomes into a single green status.

## 5. Core Safety Principles

### 5.1. Least privilege and workload identities

- Give each automation its own identity; never use personal accounts.
- Grant permissions only on needed resources/scopes.
- Separate read, write, approve, and delete permissions.
- Use short-lived credentials or managed identities where possible.
- Audit permission grants, usage, and revocation.
- Never let temporary permissions outlive the workflow.

### 5.2. Separation of duties

The automation author, approver, and outcome reviewer may be separate roles. For high-risk operations, prevent the same identity from requesting, approving, and deleting evidence.

### 5.3. Scope restriction

Disallow arbitrary broad wildcards. Enforce service/environment/resource label allowlists. Production destructive operations need concrete scopes, count limits, and dedicated approvals.

### 5.4. Dry-run and preview

Dry-runs must show exactly what will change, not merely print “would execute.” Previews should list resource identifiers, operations, before/after summaries, and selection reasons.

Dry-runs do not substitute for environment testing. Some APIs generate side effects even under preview flags; verify tool semantics.

### 5.5. Rate limits, batch sizes, and circuit breakers

Enforce limits on:

- Resources processed per batch.
- Concurrent operations.
- API/provider request rates.
- Total workflow runtime.
- Retry counts and retry budgets.
- Consecutive errors before pausing.

If providers return 429/5xx or dependencies degrade, throttle down or stop per policy. Never raise retries infinitely.

### 5.6. Stop switches and kill paths

Operators need ways to stop running workflows without worsening state. Design for safe pausing, cancellation, trigger disabling, and blocking next runs. For mid-transaction/mid-batch operations, define how to inspect what already committed.

### 5.7. Keeping secrets out of logs

Logs should store only needed metadata: secret references, versions, identities, result codes, and correlation IDs. Mask tokens, passwords, private keys, personal data, and sensitive payloads. Inspect exception stack traces and debug output as well.

## 6. Idempotency, Retries, and Concurrency

Routine automation is often rerun on timeouts, scheduler retries, or operator clicks. Non-idempotent workflows can duplicate resources, spam notifications, or double-execute transactions.

### 6.1. Idempotency

An idempotent operation can be called repeatedly with the same inputs without unintended state duplication.

Common techniques:

- Stable request IDs or idempotency keys.
- Upsert instead of unconditional create.
- Checking desired state prior to mutating.
- Storing execution records per operation/resource.
- Conditional updates/version checks.
- Marking complete only after postconditions pass.

Do not assume vendor APIs are idempotent unless documentation confirms it. If an operation cannot be made idempotent, query state before retrying or require manual review.

### 6.2. Controlled retries

Retries fit transient faults like timeouts or throttling, not every error. Classify:

- Transient: retry with exponential backoff and jitter.
- Permanent: bad input, permission denied, or missing resource; stop and report.
- Ambiguous: timeout after sending a mutation without knowing if the server committed; query state before retrying.
- Security/policy: never retry to bypass policy or denied permissions.

### 6.3. Concurrency and locking

Overlapping runs can edit the same resource concurrently. Use scheduler concurrency policies, distributed locks, leases, or optimistic concurrency. Locks need TTLs/lease renewal and handling for dead workers. Avoid permanent locks or local file locks when multiple runners exist.

### 6.4. Exactly-once is not a default assumption

In distributed systems, events may arrive multiple times or responses may drop after server commit. Practical designs rely on at-least-once delivery combined with idempotent processing, deduplication, and reconciliation. If exactly-once semantics are required, define the exact storage/broker/transaction boundaries guaranteeing it.

## 7. Preserving Audit Trails and Evidence

Auditability hinges on answering who ran what, on which scope, with which workflow version, under which approval, and with what actual result.

### 7.1. Minimum audit fields

| Field | Purpose |
|---|---|
| Run ID | Uniquely identifies a single run. |
| Workflow/script version | Identifies which logic executed. |
| Trigger/source | Schedule, event, ticket, or requester. |
| Actor/workload identity | Person or identity executing. |
| Approver | Who approved if required by operation. |
| Scope | Affected environment, service, resources, and tenants. |
| Input reference | Normalized request/parameters or safe reference. |
| Start/end time | Timeline and time zone. |
| Step results | Outcomes, retries, skips, and exceptions per step. |
| Before/after state | Pre/post state as needed. |
| Evidence links | Logs, reports, metrics, changes, and ticket references. |
| Final status | Success, partial, failed, cancelled, or requires review. |

### 7.2. Logs, metrics, and traces

- Logs capture events and decisions in structured fields.
- Metrics measure runs, duration, failures, retries, skips, and backlogs.
- Traces/correlation IDs link workflows with downstream APIs/providers or services.
- Audit records retain actor, approvals, and resource changes per retention policy.

Do not rely on application logs as the audit trail if the executing identity can alter those logs. For sensitive actions, store audits in a permission-separated system with controlled retention.

### 7.3. Sufficient evidence without excess data

Evidence should prove results without copying full sensitive datasets. Use resource IDs, checksums, counts, timestamps, statuses, and references rather than full payloads when unnecessary.

### 7.4. Retention and access

Set retention per audit, security, compliance, and operational policies. Restrict who can view, export, or delete evidence. Test backups and retrieval for incident investigations.

## 8. Result Classification and Error Handling

Workflows can succeed partially. Reports must represent outcomes accurately rather than turning green while some resources went unhandled.

| Status | Meaning | Action |
|---|---|---|
| Succeeded | All steps and postconditions passed. | Store evidence and close run. |
| Partially succeeded | Some targets passed while others skipped/failed. | Record each target, owner, and follow-up. |
| Skipped | Did not run due to unmet preconditions/eligibility. | Log reason; do not count as success. |
| Failed | Operation failed or postconditions failed. | Stop, classify error, and escalate. |
| Requires review | Unknown state or needs human judgment. | Do not retry mutation; route to authorized person. |
| Cancelled | Halted by operator/policy. | Record checkpoint and processed resource states. |

### 8.1. Failing closed on unknown states

If automation cannot tell whether a resource changed, do not proceed on assumptions. Query actual state, inspect audits, or escalate for manual review. For data mutations, payments, identities, and deletions, treat ambiguous states with extra caution.

### 8.2. Retry, rollback, or compensation

- Retry when errors are transient and operations are safely repeatable.
- Roll back when targets are known and actions are reversible.
- Compensate when side effects occurred and require offsetting transactions.
- Manual review when states are ambiguous or need business decisions.
- Stop/escalate when scope, permissions, or guardrails are breached.

Do not auto-roll back an entire workflow simply because a late step failed if rolling back could corrupt earlier committed steps. Tailor checkpoints and recovery plans per operation type.

## 9. Designing Manual Fallback Paths and Exceptions

Automation can fail due to schedulers, credentials, APIs, networks, or bugs. Services still need a controlled manual operating path when workflows go down.

### 9.1. Manual fallback

Manual runbooks must state:

- When switching to manual mode is permitted.
- Who approves and who executes.
- Read-only steps to inspect current state.
- Inputs, scope, preconditions, and approved commands/tools.
- Dual control for critical actions.
- How to log request/run IDs to avoid duplicates.
- How to verify results and capture evidence.
- How to resynchronize state when automation recovers.

Never use shared accounts or skip audits just because automation is down.

### 9.2. Exception management

Exceptions must document:

- Reason the standard workflow cannot run.
- Affected resources/services/environments.
- Risks and compensating controls.
- Approver and owner.
- Start time, expiry, and review date.
- Manual procedure or alternative workflow.
- Closure conditions and evidence.

Exceptions must not renew automatically. Upon expiration, workflows should alert or refuse to continue per policy.

### 9.3. Post-manual-fallback reconciliation

When automation comes back online, reconcile completed manual actions so automated jobs do not repeat them. Use stable references, execution ledgers, or state markers. Record which actions finished, which remain pending, and which need compensation.

## 10. Examples of Automatable Routines

### 10.1. Certificate expiry check

Objective: detect expiring certificates and open owned work items.

Proposed flow:

1. Schedule collects certificate metadata from allowlisted inventory/endpoints.
2. Checks hostnames, issuers, notBefore/notAfter, and chain statuses.
3. Classifies by days remaining and criticality.
4. Skips out-of-scope endpoints, logging reasons.
5. Idempotently creates or updates tickets keyed by certificate/resource.
6. Saves timestamp, certificate fingerprint, expiry, and evidence link.
7. Alerts owner on threshold breaches or collector failures.

Do not auto-rotate certificates without verifying private keys, trust chains, client compatibility, and rollback/overlap plans.

### 10.2. Backup and restore evidence check

Objective: catch missing backups or missing restore proofs.

Steps:

- Read database inventory and backup policies.
- Gather backup IDs, timestamps, types, retention, and job results.
- Confirm asset scope coverage.
- Cross-check latest restore rehearsals and integrity results.
- Classify as missing, stale, failed, or restore-unverified.
- Create findings with owners and due dates.

Read-only workflows must never report restore success without restore test evidence.

### 10.3. Templated provisioning

Objective: create namespaces/projects/resources per approved requests.

Controls:

- Request specifies service owner, cost center, environment, and expiry.
- Policy checks verify quotas, naming, networking, and security baselines.
- Approvals match roles and scope.
- Workflow creates resources using idempotency keys.
- Postconditions verify labels, RBAC, quotas, network policies, and audits.
- Evidence captures resource ID, manifest/version, and approver.
- Auto-cleanup runs only when expired and free of holds/exceptions.

### 10.4. Periodic operational reporting

Objective: summarize SLIs/SLOs, incidents, capacity, backups, and overdue actions.

Beyond copying numbers, reports must state:

- Timeframe, time zone, and data sources.
- Metric definitions and query/versions.
- Missing data and sampling limits.
- Actual figures versus targets.
- Links to dashboards and incident/action records.
- Reviewer and publication timestamp.

If a metric pipeline lacks data, report “incomplete” instead of substituting zeros.

### 10.5. Expired resource cleanup

This carries higher risk than read-only checks. Prior to deletion:

- Verify owner, expiry, environment, and resource identity.
- Check holds, legal retention, backups, and dependencies.
- Generate a resource and impact preview.
- Require approval per policy.
- Bound batches and include stop switches.
- Use soft-delete/quarantine if supported by the platform.
- Verify resources are no longer used and save audit/evidence.

Never auto-delete based solely on tags or timestamps if metadata may be missing or stale.

## 11. Automation Development and Operationalization Lifecycle

Automation is production software. It must be reviewed, versioned, tested, deployed, monitored, and retired like other components.

### 11.1. Discovery and design

- Observe current procedures and identify toil.
- Define before/after outcomes and metrics.
- Classify risk and reversibility.
- Partition automatable steps from approval-gated steps.
- Identify owner, operator, reviewer, and support.
- Design inputs/outputs, pre/postconditions, and exceptions.

### 11.2. Build and review

- Store source in version-controlled repositories.
- Peer-review code and configs.
- Scan dependencies and secrets.
- Test happy paths, boundaries, permissions, and failure modes.
- Implement dry-run/preview where appropriate.
- Track versions and release notes.
- Never hard-code environment-specific secrets or resource IDs.

### 11.3. Testing and staged rollout

1. Unit/logic tests with valid and invalid inputs.
2. Integration tests against a sandbox or test tenant.
3. Read-only dry-runs on inventory.
4. Canary execution on a small approved scope.
5. Compare outputs against manual baselines.
6. Expand in waves after postconditions pass.
7. Monitor errors, duration, resource impact, and evidence quality.

### 11.4. Production readiness

Before enabling production schedules or event triggers, confirm:

- Owner and backup owner.
- Permissions/workload identity and secret rotation.
- Schedule, time zone, concurrency, and timeout.
- Approval/exception paths.
- Rate limits, batch sizes, and stop switches.
- Monitoring, alert routing, and runbooks.
- Evidence store and retention.
- Manual fallback and recovery.
- Versioning, deployment/rollback, and dependency support.

### 11.5. Change, update, and retirement

Every change to logic or permissions can alter blast radius. Use proper change control, update tests/evidence, and notify owners. When retiring automation, disable triggers first, confirm zero active runs, revoke permissions/secrets, and archive per retention.

## 12. Operating Schedulers and Workflow Engines

Recurring jobs can double-run, lag, or get skipped when schedulers fail. Monitor the scheduler and schedules themselves, not only job results.

### 12.1. Schedule semantics

Specify:

- Time zone and daylight saving rules if applicable.
- Expected start window and maximum delay.
- Timeout and maximum runtime.
- Missed-run policy: skip, catch-up, or manual review.
- Concurrency policy: forbid, replace, or allow bounded parallelism.
- Retry policy and backoff.
- Holiday/maintenance calendars.

### 12.2. Catch-up must not cause bursts

If a scheduler stops for a day and immediately replays every missed run, workflows can spike load. Define which jobs coalesce, which run sequentially, which expire, and which require approval.

### 12.3. Workflow dependencies

For multi-step workflows, define dependencies and checkpoints. If step 4 fails after steps 1–3 committed, know where to resume, which steps can repeat, and which data must reconcile. Never rerun an entire workflow containing non-idempotent side effects.

### 12.4. Monitoring schedulers

Track:

- Last successful run and next scheduled run.
- Job start delay, duration, and timeouts.
- Missed/duplicate runs.
- Retry counts and failure streaks.
- Queue depth and worker availability.
- Credential expiries and permission errors.
- Workflow versions and deployment statuses.

## 13. Measuring Automation Effectiveness and Quality

The goal is not merely cutting operator minutes. Automation must lower toil without raising incidents, silent faults, or maintenance overhead.

### 13.1. Operational metrics

| Metric | Meaning |
|---|---|
| Manual effort hours | Human time spent on routines before/after. |
| Automation coverage | Share of eligible runs handled automatically. |
| Success rate | Share of workflows completing with passing postconditions. |
| Partial/failure rate | Share of partial or failed runs. |
| Retry/duplicate rate | Frequency of retries and duplicate operations. |
| Mean time to complete | Time from trigger to verified outcome. |
| Exception rate | Share routed to manual review or exceptions. |
| Evidence completeness | Share of runs containing mandatory audits/evidence. |
| Change failure/incident rate | Incidents triggered by automation or its changes. |
| Maintenance cost | Time spent updating, supporting, and fixing automation. |

### 13.2. Measuring quality instead of script counts

Never use script counts or lines of code as success metrics. A workflow can save hours yet introduce hard-to-detect errors. Measure benefits alongside failures, risks, and maintenance effort.

### 13.3. Periodic reviews

Evaluate:

- Is the automation still used and owned?
- Does logic still match current architecture, APIs, and policies?
- Can permissions be narrowed further?
- Are any steps redundant or lacking evidence?
- Are failures/exceptions trending up?
- Can it move to a safer managed capability?
- Does the workflow need retirement or rewriting?

## 14. Governance and Ownership

Automation needs lifecycle ownership. Unowned scripts can keep running long after authors leave or services evolve.

| Role | Responsibilities |
|---|---|
| Automation owner | Accountable for logic, versions, backlog, and lifecycle. |
| Service owner | Accepts service impact and sets readiness criteria. |
| Operator/on-call | Monitors runs, handles exceptions, and invokes manual fallbacks. |
| Approver | Approves operations per risk/authority matrix. |
| Security/IAM owner | Reviews identities, privileges, secrets, and audits. |
| Platform owner | Maintains schedulers, runners, workflow engines, and execution environments. |
| Evidence reviewer | Verifies outcomes and completeness per policy. |

### 14.1. Automation catalog

The catalog should record:

- Workflow ID, name, and description.
- Business/service owner and technical owner.
- Source repository and version.
- Triggers/schedules and environments.
- Permissions/identities and secret references.
- Operation risk, scope, and approval requirements.
- Runbooks, dashboards, alerts, and evidence locations.
- Manual fallback and recovery plans.
- Last review, expiry, and retirement status.

### 14.2. Reviewing access and secrets

Periodically audit unused identities, excess permissions, expiring secrets, departed owners, and unmaintained workflows. Upon retirement, disable triggers before revoking permissions to prevent jobs from failing mid-flight in unknown states.

## 15. Example Controlled Workflow: Certificate Expiry Report

The example below shows a read-only routine that generates reports and tickets when certificates near expiry. Thresholds are illustrative and must adapt to policy.

```yaml
automation:
  id: certificate-expiry-monitor
  version: "2.3.0"
  owner: platform-operations
  trigger:
    type: schedule
    expression: "0 7 * * 1-5"
    timezone: "Asia/Ho_Chi_Minh"
    concurrency: forbid
  identity:
    type: workload_identity
    permissions:
      - certificate_inventory.read
      - ticket.create_or_update
  input:
    environment_allowlist: [production, staging]
    resource_scope: approved_certificate_inventory
  controls:
    dry_run_supported: true
    max_resources: 500
    timeout_minutes: 10
    retry_transient_only: true
    never_log_private_key: true
  rules:
    warning_days: 30
    critical_days: 7
  execution:
    validate_inventory: true
    collect_certificate_metadata: true
    calculate_expiry: true
    upsert_ticket_by_resource_fingerprint: true
  verification:
    ticket_has_owner: true
    evidence_has_fingerprint_and_timestamp: true
  output:
    status: succeeded_or_partial
    evidence_store: operations-evidence/certificate-expiry
```

This workflow does not auto-rotate certificates. It only gathers metadata, classifies, and creates work items. Rotation requires a separate process checking chains, private key handling, client compatibility, approvals, and post-change verification.

## 16. Example Routine for Handling Expired Resources

Cleanup automation lowers costs, yet deleting resources can cause data loss or break dependencies.

### 16.1. Safe flow

1. Gather resources with expiry metadata from an authoritative inventory.
2. Exclude critical production resources or those with legal/retention holds.
3. Verify owner and confirm expiry has passed grace periods.
4. Confirm resources have no dependencies/traffic/active leases.
5. Generate a preview and before-state report.
6. Request approval for the identified scope.
7. Quarantine/disable first if supported by the platform.
8. Observe during a policy-defined waiting period.
9. Delete in small batches while preconditions still hold.
10. Verify resource states and store audits/evidence.

### 16.2. Stop conditions

- Unknown owner or conflicting metadata.
- Resource is actively used or receiving traffic.
- Retention/legal/security hold exists.
- Preview diverges from approved scope.
- Approval expired or environment mismatches.
- API returns an unknown state after mutation.
- Batch failures exceed threshold.

When a stop condition triggers, the workflow transitions to `requires_review`, preserves evidence, and halts deleting subsequent resources within the same risk scope.

## 17. Incident Response for Faulty Automation

Automation itself can become an incident source if it loops, targets wrong scopes, leaks secrets, or generates excessive load.

### 17.1. Initial response

- Pause schedulers/event triggers to block new runs.
- Identify run ID, workflow version, identity, and resource scope.
- Determine which individual operations committed.
- Preserve audits/logs/evidence.
- Assess impact on services, data, security, and downstream systems.
- Engage service/security/data owners by impact type.
- Run rollback/compensation only with a recovery plan and appropriate approvals.

### 17.2. Do not erase evidence to clean up errors

Retain logs, run records, and before/after states per incident policy. If automation exposed a secret, rotate/revoke per procedure and avoid copying raw secret values into incident channels.

### 17.3. Restoring automation

Before re-enabling:

- Identify root cause and fix workflow/version/config.
- Check scope and permissions.
- Reconcile partially completed operations.
- Test idempotency and retries.
- Run dry-runs and canaries.
- Verify monitoring, alerts, and stop switches.
- Obtain owner approval per policy.

## 18. Evidence Required for ORR

| Group | Evidence | Reviewers must verify |
|---|---|---|
| Toil inventory | Routine list, frequencies, effort, and error/rework. | Automation solves a genuine operational need. |
| Process/runbook | Standardized procedure, inputs/outputs, and exceptions. | Workflow reflects approved processes. |
| Ownership | Owner, operator, approver, reviewer, and backup. | Lifecycle accountability exists. |
| Source/version | Repository, reviews, versions, and release records. | Logic is traceable and change-controlled. |
| Identity/access | Workload identity, permissions, secret references, and audits. | Least privilege and zero hard-coded credentials. |
| Guardrails | Scope allowlists, batch/rate/time limits, dry-runs, and stop switches. | Blast radius is bounded. |
| Reliability | Idempotency, retries, concurrency, and checkpoints. | Reruns cause no unintended side effects. |
| Verification | Pre/postconditions and test results. | Results are independently verified. |
| Audit/evidence | Run ID, actor, approvals, timestamps, and output references. | Actions are reconstructible. |
| Monitoring | Success/failure, duration, retries, exceptions, and alerts. | Automation faults are detected. |
| Manual fallback | Runbooks, approvals, evidence, and reconciliation. | Operations continue when automation fails. |
| Metrics | Effort saved, coverage, failures, exceptions, and maintenance cost. | Benefits are measured alongside risk. |
| Lifecycle | Review dates, access reviews, and retirement plans. | Automation is never abandoned. |

Evidence must document workflow version, environment, scope, timestamps/time zones, actor, approver, reviewer, and limitations. Never place secrets or sensitive payloads in evidence. If automation covers only part of a procedure, clearly state which steps still require humans.

## 19. Acceptance Criteria for Routine Automation

| ID | Acceptance criteria | Evidence |
|---|---|---|
| AUTO-TOIL-01 | Routine is documented with baseline effort/errors. | Toil inventory and process map. |
| AUTO-STD-02 | Procedure, inputs/outputs, and exceptions are standardized. | Runbook/workflow contract. |
| AUTO-OWN-03 | Owner, operator, approver, and reviewer are assigned. | Ownership/RACI record. |
| AUTO-IAM-04 | Workload identity and least privilege are verified. | IAM review and access test. |
| AUTO-SCOPE-05 | Scope allowlists and guardrails bound blast radius. | Configuration and negative tests. |
| AUTO-DRY-06 | Dry-run/preview displays expected changes where suitable. | Preview output and review. |
| AUTO-IDEM-07 | Retries/reruns do not duplicate side effects. | Idempotency/concurrency tests. |
| AUTO-STOP-08 | Timeouts, rate/batch limits, and stop mechanisms exist. | Failure/stop exercises. |
| AUTO-VERIFY-09 | Preconditions/postconditions are verified. | Test results and verification records. |
| AUTO-AUDIT-10 | Run ID, actor, approvals, scope, and results are stored. | Audit samples and evidence links. |
| AUTO-OBS-11 | Successes, failures, retries, and exceptions have monitoring/alerts. | Dashboards and alert tests. |
| AUTO-MANUAL-12 | Manual fallback and reconciliation are documented. | Runbooks and rehearsals. |
| AUTO-METRIC-13 | Benefits, failures, and maintenance costs are reviewed. | Automation KPIs/reports. |
| AUTO-LIFE-14 | Versioning, access reviews, and retirement owners are sustained. | Catalog and periodic reviews. |

Automation is ready for production only when standard procedures, permissions, scope, guardrails, verification, and evidence are all verified. Destructive or high-business-impact operations require appropriate approvals and recovery paths; when state is unclear, workflows must stop for review.

## 20. Common Mistakes

**Automating an unstandardized procedure.** Scripts encode arbitrary steps and handle exceptions poorly. Standardize inputs, decisions, and postconditions first.

**Using personal accounts or broad admin rights.** Hard to audit with huge blast radius. Use dedicated workload identities and least privilege.

**Omitting dry-runs or previews.** Operators cannot see which resources will be affected. Show scope and before/after prior to approval.

**Blindly retrying mutations after timeouts.** Servers may have already committed. Query state and use idempotency keys.

**Marking success solely from exit codes.** APIs may return success before resources converge. Verify postconditions from authoritative sources.

**Not capping batches/concurrency.** A single logic bug can impact the entire inventory. Use canaries, quotas, and stop switches.

**Logging excessive data.** Secrets or personal data can leak. Mask payloads and store minimal references.

**Omitting workflow versions and actors.** Runs cannot be reconstructed. Log run IDs, identities, versions, and approvals.

**Collapsing partial successes into success.** Skipped or failed resources get overlooked. Classify status per target.

**Lacking manual fallbacks.** Scheduler/API outages halt routines completely. Maintain runbooks and reconciliation.

**Missing owners or review dates.** Scripts keep running after services change. Place automation in the catalog and lifecycle reviews.

**Measuring only hours saved.** Gains can be wiped out by incidents and maintenance costs. Measure reliability, risk, and maintenance effort together.

## 21. Pre-Production Automation Checklist

- [ ] Routine has a clear objective and is confirmed as work worth maintaining.
- [ ] Baseline frequency, manual effort, errors, and rework are documented.
- [ ] Current procedure is standardized and reviewed.
- [ ] Input/output contracts and resource scope are defined.
- [ ] Preconditions, postconditions, and exception paths are documented.
- [ ] Owner, operator, approver, reviewer, and backup are assigned.
- [ ] Source code/configs are under version control with peer review.
- [ ] Workload identity enforces least privilege; secrets are not hard-coded.
- [ ] Scope allowlists, environment guards, and approvals are verified.
- [ ] Dry-run/preview displays expected impacts where applicable.
- [ ] Idempotency, retries, concurrency, and ambiguous states are tested.
- [ ] Batch sizes, rate limits, timeouts, and stop switches are configured.
- [ ] Postconditions are verified from appropriate data sources.
- [ ] Run IDs, actors, versions, approvals, timestamps, and evidence are stored.
- [ ] Logs exclude secrets and unnecessary sensitive data.
- [ ] Dashboards/alerts catch missed runs, failures, retries, and partial successes.
- [ ] Manual fallback and reconciliation are rehearsed.
- [ ] Canary/staged rollout and recovery plans are approved.
- [ ] KPIs track effort saved alongside failures, exceptions, and maintenance cost.
- [ ] Automation catalog tracks owners, review dates, and retirement plans.

Reducing repetitive manual work while preserving auditability demands standardizing first, automating within bounds, and verifying after every run. Every workflow needs appropriate identity and permissions, restricted scope, safe retries, clear stop paths, traceable audit trails, and manual fallbacks when automation fails. When benefits and risks are measured together, automation makes routine operations more consistent while safeguarding production control and providing evidence for ORR.
