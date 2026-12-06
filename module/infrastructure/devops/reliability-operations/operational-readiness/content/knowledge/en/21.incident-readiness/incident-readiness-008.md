# Verifying Recovery Criteria and Incident Closure

A dashboard turning green or an alert resolving is not enough to declare an incident over. Traffic may still be blocked, queues may hold backlogs, data may remain unreconciled, one region may still be failing, or users may still be unable to finish critical journeys. Closing an incident too early leaves operations without a clear coordinator while impact continues. Conversely, keeping an incident open indefinitely after stability returns blurs accountability and skews operational reporting.

In the **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS** module, verifying recovery is the final stage of incident response and key evidence for service handover. This lesson explains how to define recovery criteria before incidents occur, distinguish mitigation from service recovery and incident closure, verify user journeys, SLIs/SLOs, data, queues, and dependencies, assess residual risks, align closure authority, communicate outcomes, and monitor post-recovery. The goal is ensuring closure decisions rely on technical and business evidence, carry clear accountability, and establish explicit reopen triggers.

## 1. Distinguishing mitigation, recovery, resolution, and closure

These states typically follow one another, yet are not synonymous. Impact can be mitigated before root cause is fixed; a service can recover while reconciliation or follow-up work continues.

| State | Meaning | Example |
|---|---|---|
| **Mitigation** | Reducing or bounding impact to prevent spread. | Disabling a broken feature, shifting traffic, throttling requests, or pausing a consumer. |
| **Service recovery** | Service meets defined operational and business criteria. | Users can check out, errors/latency stabilize, backlogs drain per target. |
| **Technical resolution** | Underlying cause removed or fixed within defined technical scope. | Patch deployed, misconfiguration corrected, and errors no longer recur in checks. |
| **Incident closure** | Incident commander/owner confirms closure criteria met, with evidence and remaining ownership logged. | Impact ended, final status sent, residual risks owned, follow-ups created. |
| **Post-incident follow-up** | Deeper investigation, postmortem, and long-term fixes post-closure. | Root cause analysis, corrective actions, and runbook/alert updates. |

Not every incident requires a complete root cause before closure. Once the service recovers, remaining root-cause work moves to owned, time-bound follow-ups. Conversely, never declare service recovery merely because mitigation was applied if user journeys or data still fall short.

### 1.1. Conditionally acceptable degraded states

Some services can run in controlled degraded modes—disabling secondary features, capping load, or entering read-only mode. This can serve as an interim recovered state if the service owner and incident commander approve it, users are notified, and residual risks have deadlines. The incident record must explicitly state the service is not fully restored, which features remain limited, and which criteria remain unmet.

### 1.2. Defining recovery criteria before incidents

Recovery criteria should live in runbooks or incident playbooks, specifying:

- Which user journeys and functions must work.
- Which SLIs/SLOs, guardrails, and observation windows must pass.
- Which data/invariants must be verified.
- Required states for queues, background jobs, and replication lag.
- Which dependencies and deployment regions must be checked.
- Which security/safety conditions must be restored.
- Who verifies each item and who holds authority to declare recovery.
- When traffic can reopen, workers resume, or maintenance mode ends.
- What conditions trigger reopening the incident.

Never treat illustrative thresholds in generic runbooks as universal defaults. Actual thresholds must match the service's SLOs, RTO/RPO, business deadlines, and risk policy.

## 2. Scoping impact before checking recovery

You cannot verify recovery without knowing everywhere the incident touched. Verification scope must span affected services, regions, tenants, routes, data, and dependencies.

### 2.1. Building an impact map

Record:

- Affected services, components, clusters, regions, or zones.
- Broken user journeys, APIs, jobs, or transactions.
- Affected customer/tenant groups or account types.
- Start, detection, and end timestamps of impact.
- Requests, transactions, messages, or records potentially failed, lost, duplicated, or delayed.
- Upstream/downstream dependencies hit by cascading effects.
- Traffic rerouted, blocked, shed, or throttled during mitigation.
- Features still in degraded mode or toggled off via flags.

### 2.2. Separating verified scope from unverified scope

Passing tests in one region do not prove other regions recovered. Synthetic checks on test accounts do not prove all tenants work. State each check's coverage, unverified segments, and reasons explicitly.

### 2.3. Inspecting traffic volume and observation samples

Metrics can look healthy simply because traffic was diverted or blocked. When checking success rates, latency, and error counts, check simultaneously:

- Has request volume returned to expected levels?
- Is traffic distribution across regions/routes/tenants normal?
- Are any routes or user groups excluded from measurement?
- Does synthetic traffic dominate the sample?
- Are high retries masking initial failures by making final attempts succeed?
- Is shed or rate-limited traffic counted properly in impact?

Never declare availability recovered from success percentages if the denominator dropped abnormally.

## 3. Verifying technical service health

Health checks form one layer of evidence, yet each probe type has specific semantics. Inspect actual runtime state and verify all relevant workloads converged on expected targets.

### 3.1. Runtime and deployment state

Check:

- Desired replicas/pods/instances are ready, available, and serving traffic.
- Artifacts/versions/digests match targets post-deploy or rollback.
- No stale old processes, unhealthy replicas, or stray endpoints remain.
- Workers, schedulers, crons, consumers, and background jobs are running properly.
- Restarts/crash loops, OOMs, thread/connection pools, and resource pressure are stable.
- Autoscaling, failover, and service discovery behave as expected.
- Config revisions, secrets/certificates, and feature flags match runtime targets.

### 3.2. Readiness, liveness, and startup probes

- **Startup probes** show the application finished initializing.
- **Readiness probes** show an instance can receive traffic.
- **Liveness probes** show whether a process needs restarting per platform semantics.

Passing probes do not substitute for business smoke tests. Check that health endpoints accurately reflect essential dependencies and are not configured so loosely that they return green even when the service cannot serve requests.

### 3.3. Dependency health

Inspect dependencies on the service map:

- Primary/replica databases, connections, locks, query latency, and replication lag.
- Cache availability, hit rates, evictions, and stale data.
- Message brokers, queue depths, oldest age, consumer lag, and DLQs.
- Identity providers, payments, email, search, object storage, and partner APIs.
- DNS, TLS, certificate chains, load balancers, firewalls, and network routes.
- Secret managers, KMS, configuration services, and telemetry pipelines.

Not every dependency must be flawless for recovery if secondary features sit outside recovery objectives. However, every still-degraded dependency requires documented impact and an owner.

## 4. Verifying user journeys and business outcomes

Service recovery must be proven via representative actions users perform. Health endpoints, deployment statuses, or isolated APIs can miss cross-component failures.

### 4.1. Selecting critical journeys

From the service purpose and SLOs, pick flows to verify, such as:

- Login, authentication, and authorization checks.
- Creating/reading/updating core entities.
- Checkout, payment authorization, and order confirmation.
- Sending/receiving messages or completing async workflows.
- Uploading/saving files and reading object storage.
- Searching or reading updated data.
- Completing batch jobs before deadlines.

### 4.2. Smoke tests and synthetic journeys

Smoke tests need expected results, environments, test data, and accountable runners. Synthetic journeys can exercise user-like entry points to test multiple dependencies together.

During verification:

- Use test/sandbox accounts or controlled transactions.
- Verify responses, persisted storage states, and required side effects.
- Verify authorization and tenant boundaries.
- Confirm retries/timeouts do not produce duplicate transactions.
- Confirm end-to-end journey completion, not just isolated APIs.
- Record timestamps, build/config revisions, and results.

Never run live transactions that charge money, send real notifications, or create legal obligations without explicit approval and compensation mechanisms.

### 4.3. Checking business state against systems of record

For critical data, verify against the system of record:

- Orders/payments: counts, statuses, currency amounts, transaction references, duplicates.
- Inventory: reservations, releases, shipments, quantities.
- Identity: account states, roles/permissions, access audits.
- Files/documents: object counts, checksums, versions, access policies.
- Event workflows: event IDs, sequences, consumer outcomes, completion states.

Do not trust application "success" logs alone without verifying commits in the authoritative data store.

## 5. Verifying SLIs/SLOs and stability windows

A service may bounce back for a few minutes and fail again as load returns. Recovery criteria require an observation window long enough to demonstrate stability.

### 5.1. Selecting SLIs to watch

| SLI/metric group | What to verify |
|---|---|
| Availability/success rate | Eligible requests succeed per SLI definition. |
| Latency | Percentiles and timeouts meet journey targets. |
| Traffic | Volume and distribution return to expected bands without unintended blocking. |
| Error rate | Application and dependency errors drop to acceptable levels. |
| Saturation | CPU, memory, connections, disk, and thread pools retain headroom. |
| Queue/freshness | Oldest age, consumer lag, and processing deadlines meet targets. |
| Data integrity | Invariants, reconciliation, and replication consistency hold. |
| Business outcomes | Transactions, orders, payments, or workflows complete accurately. |

### 5.2. Defining the recovery observation window

The window must reflect:

- Peak/off-peak traffic cycles and relevant seasonality.
- Time needed for queues to drain or batches to finish.
- Metric lag and alert evaluation intervals.
- Timeframes in which dependency faults could recur.
- SLO windows and incident severity.
- Sufficient traffic/sample volume to support conclusions.

Never enforce one fixed duration across all services. A high-traffic continuous API may require several consecutive windows; a batch service must wait out a batch cycle; a seasonal workload may require extended post-closure monitoring.

### 5.3. Comparing against baselines and SLOs

Compare current metrics with pre-incident baselines, SLO targets, and guardrails. Baselines are not always healthy; if the service had pre-existing degradation, compare against approved targets.

Check:

- SLIs sit within SLOs or defined recovery thresholds.
- Error budget burn no longer triggers incident response.
- Latency and throughput remain steady as traffic returns.
- No creeping saturation or retry storms.
- No critical alerts firing or unexpectedly silenced.
- Metrics are neither missing nor skewed by broken telemetry pipelines.

### 5.4. Avoiding false conclusions from aggregate metrics

Aggregate metrics can hide a broken route, region, or tenant. Slice by meaningful dimensions and check previously impacted segments. Avoid unbounded cardinality by sticking to controlled route templates, regions, service tiers, or tenant classes.

## 6. Verifying data, queues, and in-flight work

After an incident, technical dashboards may look green while data stays inconsistent or async work lags behind. Always inspect both live traffic and backlog accumulated during the outage.

### 6.1. Data integrity and reconciliation

Verify by domain:

- Constraints, unique keys, foreign keys, and orphan records.
- Valid state transitions, sequences/versions, and duplicate checks.
- Row counts/aggregates by partition or time window.
- Checksums/hashes where applicable.
- Currency totals, payment states, and provider references.
- Replication lag, transaction logs, and data freshness.
- Records committed where clients received timeouts or unknown outcomes.

Compare against baselines and systems of record. Explain valid deltas from ongoing transactions rather than expecting counts to freeze at pre-incident snapshots.

### 6.2. Queues, events, and consumers

Verify:

- Oldest message age and queue depth are shrinking or within targets.
- Consumer lag, retry rates, and DLQs are not spiking abnormally.
- Event schemas are compatible with running consumers.
- Offsets/sequences and checkpoints did not rewind or skip.
- Replays/redrives preserved idempotency keys without duplicate side effects.
- Expired or poison messages have explicit outcomes/owners.

Never declare recovery merely because consumer processes are up. Prove backlogs cleared or remaining work has an owned plan with deadlines.

### 6.3. Background jobs and workflows

Inspect stalled jobs, schedulers, locks/leases, retry queues, workflow timeouts, and catch-up policies. Determine which jobs need resuming, cancelling, rerunning, or compensating. Never rerun entire batches blindly without knowing which records already committed.

### 6.4. External system side effects

Payments, emails, SMS, webhooks, fulfillment, and partner APIs do not auto-revert when your service recovers. Query status using provider references or idempotency keys to separate completed, failed, and unknown operations. Trigger business compensations per workflow and log follow-up cases.

## 7. Verifying security and safety post-incident

If an incident involved security, credentials, access, or data, recovery must also prove a safe state was restored.

Check as applicable:

- Affected principals, sessions, API keys, or certificates were properly revoked/rotated.
- Temporary privileges and break-glass access were revoked or carry expiries/owners.
- Network rules, WAF policies, and security controls returned to approved states.
- No compromised workloads or artifacts remain serving traffic.
- Logs/audits/evidence were preserved per incident procedure.
- Unauthorized data access/modification was assessed and notified per policy.
- Monitoring for indicators of compromise or anomalies remains active.

Never wipe logs, snapshots, or suspected compromised artifacts to "clean up" before the security owner confirms evidence is preserved. If safety cannot yet be proven, document limitations and do not mark a security incident fully resolved.

## 8. Deciding when to reopen traffic and lift mitigations

Mitigations like rate limits, disabled features, maintenance mode, traffic shifts, or paused consumers may need to stay active during validation. Lift them only when recovery criteria pass and relevant owners agree.

### 8.1. Reopening traffic in waves

Where architecture allows:

1. Open partial traffic or a canary slice.
2. Check health, SLIs, dependencies, and business outcomes.
3. Ramp traffic in progressive waves.
4. Watch errors, latency, saturation, retries, and queue age.
5. Halt ramping if any guardrail breaches.
6. Open fully once evidence suffices and the decision owner signs off.

### 8.2. Lifting mitigations systematically

For each mitigation, document:

- Why it was applied and what risk it mitigated.
- Preconditions required before removal.
- Approver and executor.
- Impact if lifted too early.
- Verification steps after removal.
- Re-enablement plan if metrics degrade.

Avoid removing multiple mitigations simultaneously if doing so obscures which change triggered a relapse. For certain security measures, keep mitigations active until patches or compensating controls are verified.

### 8.3. Post-resumption verification

After reopening traffic or resuming workers, monitor metrics across the defined observation window. Rising load can expose connection pool, capacity, or dependency bottlenecks missed by low-load smoke tests.

## 9. Incident closure criteria

Closure criteria must live in the incident process and scale by severity, incident class, and business requirements. Close an incident when required conditions are verified or residual risks are formally accepted by authorized roles.

### 9.1. Closure condition groups

| Group | Condition to verify |
|---|---|
| Impact | Ongoing impact has ended, or remaining limits are captured under an approved degraded mode. |
| Service health | Workloads and essential dependencies remain stable over the observation window. |
| User journeys | Critical journeys succeed via smoke/synthetic or appropriate live checks. |
| SLIs/SLOs | SLIs meet recovery thresholds with meaningful traffic and denominators. |
| Data | Invariants, reconciliation, and unknown transactions are resolved or have owners/deadlines. |
| Async work | Queues/jobs/backlogs drained per targets or have approved plans. |
| Security | Controls and credentials restored; residual security risks handled per policy. |
| Mitigations | Mitigations safely removed, or retained with owners, rationale, and expiries. |
| Communication | Stakeholders and support received final status updates. |
| Ownership | Follow-ups, residual risks, and remaining tasks have owners and deadlines. |
| Evidence | Timeline, decisions, validations, and approvers are recorded in the incident record. |

### 9.2. Work that does not have to finish before closure

Certain tasks can proceed post-closure once the service recovers and residual risk is managed:

- Extended root cause analysis.
- Refactoring or long-term architectural improvements.
- Capacity tuning not affecting current recovery criteria.
- Updating documentation and automation once owned action items exist.
- Vendor/contract reviews or historical data analysis.

Never use this list to defer critical recovery conditions. If unaddressed data integrity issues, security exposures, or uncontrolled user impact remain, keep the incident open or open a linked incident with proper approvals.

### 9.3. Degraded service closure

If the service only partially recovered, the incident record must capture:

- Restricted functions, regions, or tenants.
- Unmet SLIs/SLOs and expected impact.
- Mitigations still active.
- Who accepted the risk and until when.
- Full restoration plan and next update milestone.
- Conditions requiring reopening the incident if degradation worsens.

Never label a degraded mode "fully recovered." Use statuses aligned with organizational incident taxonomy.

## 10. Closure authority and roles

The engineer running technical fixes is not automatically the sole decision maker for closure. Closure requires sign-off from owners accountable for the affected domains.

| Role | Responsibility during verification/closure |
|---|---|
| Incident commander | Coordinate checklist, synthesize evidence, propose closure per policy. |
| Service owner | Confirm service health, user journeys, residual risks, handover state. |
| Technical lead/SME | Confirm artifacts, dependencies, runtime, and technical restoration. |
| Data owner | Confirm integrity, reconciliation, replays, and unknown transactions. |
| Security owner | Confirm containment, credential/control restoration, evidence when security-impacted. |
| Business owner | Confirm business outcomes and major customer impacts. |
| Communications lead/support | Send final notice and active support guidance. |
| Problem/change owner | Accept follow-ups, root cause work, and post-closure corrective actions. |

The incident commander can declare closure per workflow, after collecting mandatory sign-offs. Major incidents, security/data events, or legal impacts may require management or risk-authority approval.

## 11. Communicating recovery and closure

Recovery notices must stay accurate and never overstate verified scope. Clearly state timestamps, service, whether impact ended or limitations remain, user actions needed, and where to report recurring issues.

### 11.1. Communication milestones

- **Mitigated:** impact reduced; limitations may still apply.
- **Recovering:** reopening traffic or draining backlogs; monitoring continues.
- **Recovered:** recovery criteria satisfied across verified scope.
- **Closed:** incident record closed per process; follow-ups may continue.

Do not collapse these distinct stages into a single "resolved" announcement when actual status differs.

### 11.2. Final notification contents

A closing update typically covers:

- Incident ID and affected service.
- Impact window and verified scope.
- Mitigation and recovery timestamps.
- Restored functions and any remaining limitations.
- Data/transaction impacts if any, plus user instructions.
- Current status and how to report recurring issues.
- Support channels or next update time if follow-ups remain open.

### 11.3. Notification template

```text
Incident: INC-XXXX
Service: <service>
Status: Recovered / Recovered with limitations

Impact window: <start> to <end> (timezone)
Affected scope: <routes, regions, tenants or user journeys>

Recovery:
- Mitigation applied:
- Recovery verified at:
- Checks completed: <SLI, synthetic journey, data/queue checks>
- Remaining limitations or risk:

User action:
- <none / retry safely / contact support / other approved instruction>

Follow-up:
- Incident record / support channel:
- Next update (if applicable):
```

Populate only verified and approved facts. Never publish speculative causes or sensitive security details without proper review.

## 12. Post-recovery monitoring and incident reopen criteria

Closing an incident does not end observation. A period of heightened monitoring or hypercare catches relapses as traffic climbs, backlogs finish draining, or mitigations are lifted.

### 12.1. Defining heightened monitoring duration

Duration depends on:

- Incident severity and impact scale.
- Recurrence likelihood of the cause.
- Traffic, batch, or settlement cycles.
- Queue drain and workflow completion times.
- Confidence in the mitigation or patch.
- RTO/SLO and business requirements.

Assign an accountable monitor, dashboards, metrics, alert thresholds, and end timestamp for heightened monitoring. Never leave it open-ended without criteria; if persistent risk remains, transition to an owned operational watch.

### 12.2. Reopen criteria

Reopen the incident or create a linked incident when:

- The same symptoms recur within the monitoring window.
- SLIs/SLOs breach recovery guardrails again.
- Data reconciliation reveals new discrepancies or unhandled transactions.
- Queue age, retries, DLQs, or job failures spike again.
- Security monitoring detects ongoing compromise indicators.
- Lifting a mitigation causes regression or dependencies fail again.
- Actual impact scope proves wider than initially assessed.
- Degraded mode breaches accepted boundaries.

Link records, preserve timelines, and state why it reopened. If it represents a distinct new event, open a new linked incident so reporting does not distort impact durations.

### 12.3. Tracking post-closure action items

Follow-ups need owners, priorities, due dates, statuses, and verification criteria. Critical actions may block exiting degraded mode or block subsequent releases even after closure. Service owners review overdue items and escalate if residual risk rises.

## 13. Recovery verification and incident closure workflow

### Step 1: Confirm active mitigations and scope

Document active mitigations, current impact, verified components/regions/tenants, and unknowns. Determine whether recovery checks can begin or containment must hold.

### Step 2: Check runtime and dependencies

Verify deployments, artifacts, configs, replicas, health probes, databases, networks, and dependencies. Confirm no unexpected failing workloads remain.

### Step 3: Run user journeys and smoke tests

Execute critical journeys with appropriate test accounts/data. Record expected results, actual results, timestamps, and scope.

### Step 4: Verify SLIs/SLOs

Check success, latency, traffic, errors, saturation, and observation windows. Segment metrics by route/region/tenant class when needed; verify complete telemetry.

### Step 5: Reconcile data and async work

Check data invariants, unknown transactions, queues, offsets, backlogs, DLQs, batches, and external side effects. Log remaining items with owners/deadlines.

### Step 6: Verify security and safety

If security-impacted, confirm credentials, access, controls, evidence, and containment. Review temporary permissions and remaining mitigations.

### Step 7: Reopen traffic and lift mitigations under control

Proceed only when preconditions pass. Ramp in waves where applicable, monitor guardrails, and stay ready to halt or revert mitigations.

### Step 8: Assess residual risks and degraded mode

Document unrecovered functions, accepted risks, decision owners, expiries, and reopen triggers. If uncontrolled impact persists, continue incident response.

### Step 9: Collect sign-offs and communicate

Gather confirmations from service/data/security/business owners per scope. Send accurate final notices to stakeholders and archive copies.

### Step 10: Close incident and hand off follow-ups

The incident commander confirms closure per policy, verifies complete timelines/evidence/owners, creates problem/action records, and activates heightened monitoring/reopen criteria.

## 14. End-to-end example: Checkout Service recovery after Payment Provider errors

Suppose Checkout Service suffered an incident due to Payment Provider rate limits. The team enabled circuit breakers, cut retries, and routed some transactions to pending state. After mitigation, errors dropped, yet the incident cannot close immediately.

### 14.1. Verifying service and traffic

The team confirms all replicas run the target artifact, readiness is stable, payment routes recovered, and traffic ramps back in waves. Success rates are evaluated alongside request volume to ensure clean numbers are not an artifact of blocked traffic.

### 14.2. Verifying business state

Orders are cross-checked against provider transaction references. Timed-out requests are queried via idempotency keys to determine whether payments were charged. Unknown transactions enter a reconciliation queue; no fresh charges are sent under new keys.

### 14.3. Verifying queues and SLOs

Consumers clear pending results, oldest message age drops within target, and DLQs stay flat. p95 latency, error ratio, retry rate, and DB connection pools hold steady across the observation window. Synthetic checkouts using the payment sandbox pass end-to-end.

### 14.4. Closure decision

The service owner confirms checkout journeys recovered. The data/payment owner confirms key transactions reconciled or logged on an exception list with an owner/deadline. The incident commander records which circuit breakers/mitigations were lifted, remaining residual risks, and heightened monitoring duration. The incident closes per policy while reconciliation tasks and post-incident review track separately.

## 15. Evidence required in incident records and ORR

| Category | Evidence | Reviewer checks |
|---|---|---|
| Impact scope | Timeline, routes/regions/tenants, user journeys, affected transactions. | Affected scope clearly defined. |
| Mitigation | Actions, owners, timestamps, outcomes. | Clear what reduced impact and what limits remain. |
| Runtime | Artifacts/configs, replica inventory, health, dependency status. | Workloads stable and on target versions. |
| Functional recovery | Smoke/synthetic journeys and expected/actual outputs. | Users can complete core functions. |
| SLIs/SLOs | Dashboards/queries, traffic volume, error/latency, observation window. | Metrics reflect valid samples and scope. |
| Data integrity | Reconciliation, invariants, transaction states, exception lists. | No dropped or duplicated transactions. |
| Async processing | Queue age, lag, DLQs, job/checkpoint states, replay records. | Backlogs and remaining jobs have clear states. |
| Security | Credential/control checks, audit/evidence preservation. | Containment and safe state confirmed. |
| Mitigation removal | Approvals, rollout steps, post-change validation. | Lifting measures caused no relapse. |
| Closure decision | Incident commander/service owner sign-offs and closure timestamp. | Proper decision authority followed. |
| Communication | Internal/customer/support status updates. | Accurate and properly scoped messaging. |
| Follow-up | Residual risks, action items, owners, due dates, reopen criteria. | Remaining tasks not dropped post-closure. |

Evidence should note sources, timestamps/timezones, environments, incident IDs, service/release/config revisions, collectors, reviewers, and caveats. Never store secrets, tokens, private keys, or unnecessary personal data in incident records.

### 15.1. Sample recovery verification record

```yaml
recovery_verification:
  incident_id: INC-2026-1201-07
  service: checkout
  environment: production
  impact:
    started_at: "2026-12-01T08:15:00Z"
    mitigated_at: "2026-12-01T08:42:00Z"
    recovered_at: "2026-12-01T09:20:00Z"
    affected_regions: [region-a]
  runtime:
    target_release_verified: true
    ready_replicas: 12
    unexpected_old_replicas: 0
  functional_checks:
    checkout_smoke: passed
    payment_sandbox: passed
  service_levels:
    error_rate_within_recovery_threshold: true
    latency_within_slo: true
    traffic_sample_sufficient: true
    observation_window: "30m"
  data:
    payment_reconciliation: passed_with_exceptions
    unresolved_transactions: 3
    exception_owner: payment-operations
    due_at: "2026-12-01T12:00:00Z"
  async:
    oldest_message_age_within_target: true
    dlq_reviewed: true
  security:
    controls_verified: true
  residual_risk:
    degraded_mode: false
    items:
      - pending_payment_reconciliation
  decision:
    service_owner: approved
    incident_commander: closed
    closed_at: "2026-12-01T09:35:00Z"
  heightened_monitoring_until: "2026-12-01T13:35:00Z"
```

This is an illustrative example. Timestamps, observation windows, replica counts, thresholds, and approvals must come from real incidents. When unreconciled transactions remain, explain why closure is permitted under policy and who owns resolution.

## 16. Acceptance criteria for recovery and closure

| ID | Acceptance criterion | Evidence |
|---|---|---|
| IRV-IMP-01 | Impact scope, duration, and affected journeys are identified. | Incident timeline and impact map. |
| IRV-RUN-02 | Runtime, artifacts/configs, and essential dependencies are stable. | Runtime inventory, health, and dependency checks. |
| IRV-FUNC-03 | Critical user journeys meet expected results. | Smoke/synthetic tests and business outcomes. |
| IRV-SLO-04 | SLIs meet recovery thresholds across a sampled observation window. | Dashboards/queries, traffic, and SLO comparisons. |
| IRV-DATA-05 | Data invariants and reconciliation pass, or exceptions have owners/approvals. | Data validations and unresolved transaction register. |
| IRV-ASYNC-06 | Queues, jobs, replays, and side effects have clear states. | Queue/offset/DLQ/checkpoint and external references. |
| IRV-SEC-07 | Security controls, credentials, and containment verified where relevant. | Security owner sign-off and audit evidence. |
| IRV-MIT-08 | Mitigations safely removed or retained with rationale/expiry. | Changes/approvals and post-removal validation. |
| IRV-OWN-09 | Mandatory owners sign off and incident commander holds closure authority. | Approval/decision log. |
| IRV-COM-10 | Stakeholders receive accurate status communications. | Communication records. |
| IRV-FUP-11 | Residual risks, action items, owners, and reopen criteria are logged. | Follow-up register and monitoring plan. |
| IRV-EVD-12 | Evidence suffices to audit recovery/closure decisions. | Complete incident record. |

SLI/SLO thresholds, observation durations, and residual risk tolerances must align with service policy, severity, and business impact—never treat article examples as default SLAs. If a critical criterion remains unmet, keep the incident open or transition to an approved degraded state per process.

## 17. Common mistakes

**Closing as soon as alerts resolve.** Alerts reflect single rules; user journeys or data may still be broken. Run the recovery checklist.

**Checking only health endpoints.** Green probes do not verify multi-dependency workflows. Run smoke/synthetic journeys.

**Ignoring traffic volume.** Error rates drop when traffic is blocked. Cross-check volume, distribution, and user scope.

**Observing too briefly.** Faults relapse when traffic or batches surge. Match observation windows to service dynamics.

**Overlooking queues and in-flight jobs.** APIs look healthy while backlogs breach deadlines. Inspect oldest age, lag, DLQs, and job states.

**Failing to reconcile timed-out transactions.** Payments may have committed at the provider. Query by idempotency key/reference before retrying.

**Lifting all mitigations at once.** Obscures which removal caused a relapse. Remove incrementally and verify each step.

**Equating degraded mode with fully recovered.** Users still face limits. Document degraded state and residual risks clearly.

**Waiting for full root cause before closing.** Prolongs incidents even after full restoration. Split owned post-incident follow-ups when policy permits.

**Closing with unowned data/security risks.** Risks get forgotten once channels close. Require authorized acceptance and follow-up tracking.

**No reopen criteria.** Relapses fail to connect to prior incidents. Define triggers and link records.

**Announcing "fully resolved" prematurely.** Misleads stakeholders. Distinguish mitigated, recovering, recovered, and closed.

## 18. Pre-closure checklist

- [ ] Impact scope, affected journeys, regions/tenants, and timestamps are identified.
- [ ] Active mitigations and remaining degraded states are explicitly documented.
- [ ] Runtime, artifacts/configs, replicas, and essential dependencies are verified.
- [ ] Health/readiness checks and critical smoke/synthetic journeys pass.
- [ ] Traffic volume and distribution suffice for evaluation without unintended blocks or missing samples.
- [ ] SLIs/SLOs and guardrails hold steady over an appropriate observation window.
- [ ] Data invariants, unknown transactions, and reconciliation are verified.
- [ ] Queues, backlogs, consumer lag, DLQs, batches, and background jobs have clear states.
- [ ] External side effects are queried/compensated per policy.
- [ ] Security controls, credentials, access, and evidence are verified if relevant.
- [ ] Mitigations are safely removed or have owners, rationales, and expiries.
- [ ] Residual risks/degraded modes are accepted by authorized owners.
- [ ] Service owner, data/security/business owners signed off per scope.
- [ ] Incident commander recorded closure decision and timestamp.
- [ ] Stakeholders/support received accurate notices of status and limits.
- [ ] Follow-ups have owners, due dates, and verification methods.
- [ ] Heightened monitoring specifies dashboards, duration, and accountable owners.
- [ ] Reopen criteria and incident-linking rules are defined.
- [ ] Incident record holds timeline, evidence, decisions, and communication history.

An incident should close only when recovery criteria pass across the right scope, supported by evidence spanning user journeys, SLIs/SLOs, data, and async work; residual risks have authorized acceptors and monitors; required owners confirm; and final status is clearly communicated. Post-recovery monitoring and reopen criteria catch relapses without losing decision history or accountability.
