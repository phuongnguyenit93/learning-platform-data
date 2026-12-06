# Preparing Degraded Operation or Alternate Procedures During Disruptions

When a critical component is disrupted, a service cannot always continue operating at full capacity. However, part of essential user journeys can often be sustained by switching to read-only mode, serving bounded cached data, shifting traffic to another region, pausing secondary features, or executing an approved manual procedure. Without advance preparation, teams may improvise ad-hoc workarounds, create inconsistent data, process duplicate transactions, or allow degradation to drag on without anyone knowing acceptable bounds.

Within the **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS** module, maintaining service during disruptions is part of readiness and continuity planning. This lesson guides how to identify essential functions, design degraded modes and alternate procedures, choose appropriate fallbacks/failovers, protect data and transactions, set guardrails and time limits, activate and exit degraded mode, coordinate people and communications, exercise the plan, and record evidence for the Operational Readiness Review (ORR). The goal is maintaining service at a safe, acceptable level while the team restores full capability.

## 1. What Is Degraded Operation?

Degraded operation is an intentional state in which partial functionality, performance, data freshness, or serving scope is restricted to sustain higher-priority capabilities while a dependency or resource is unavailable.

Examples:

- Allowing product catalog reads from cache while pausing inventory updates.
- Sustaining login and account lookups while disabling non-essential reporting.
- Accepting orders in a pending state during a payment provider outage, then reconciling before confirming.
- Shifting traffic to a standby region with limited capacity.
- Pausing consumers to protect data when schemas or downstream services fail.
- Using controlled manual procedures when automated workflows are down.

Degraded mode is not a “business as usual” state. It can degrade user experience, increase processing times, or build up backlogs. This state is acceptable only when remaining functions, limits, risks, and retention duration have been defined; authorized owners have accepted them; and users and support teams know how to act.

### 1.1. Distinguishing Key Concepts

| Concept | Meaning | Example |
|---|---|---|
| Degraded mode | Service continues running with partial functionality or bounded quality. | Checkout accepts pending orders without confirming payment yet. |
| Fallback | Alternate mechanism used when the primary processing path fails. | Reading from cache when database read replicas are unavailable. |
| Failover | Shifting role or traffic to a standby system/instance. | Promoting a database standby or shifting traffic to another region. |
| Workaround | Temporary mitigation to reduce impact, either manual or automated. | Support creates processing requests via a controlled backup channel. |
| Manual operation | Humans execute part of a business step in place of automation. | Operators enter requests into a controlled queue. |
| Business continuity | Ability to maintain business operations at a defined level during disruption. | Receiving requests and processing them via alternate workflows. |
| Disaster recovery | Restoring technology, data, and services after a severe event. | Restoring databases and rebuilding services in a standby region. |

A fallback or failover can be part of degraded mode, though not always. Failover can restore full functionality if standby capacity meets demand; manual workarounds may sustain only a fraction of operations.

### 1.2. Degraded Mode Must Have Boundaries

Each mode must specify:

- Which functions remain active and which are disabled.
- Which users, tenants, regions, or transaction types are served.
- How stale data may become and which operations are restricted.
- Maximum throughput/concurrency and maximum duration.
- Risks to integrity, security, compliance, and user experience.
- Who holds authority to activate, extend, and terminate.
- Conditions to escalate to a stricter mode or halt serving entirely.

Do not slap a feature flag on something and call it degraded mode without defining impact, guardrails, and exit criteria.

## 2. Identifying Essential Services and Journeys

You cannot decide what to preserve without understanding how the service delivers value and which functions can pause.

### 2.1. Classifying Functions by Criticality

A practical classification:

| Group | Description | Example |
|---|---|---|
| Critical | Must continue to protect users, data, legal obligations, or core transactions. | Authentication, recording financial transactions, access controls. |
| Essential | Should continue to sustain primary business operations; short-term limits acceptable. | Order status lookups, support ticket creation, priority data updates. |
| Deferrable | Can be delayed and caught up after the service recovers. | Reporting, large exports, analytics, non-urgent notifications. |
| Optional | Can be disabled during disruption without violating core obligations. | Recommendations, personalization, or auxiliary features. |

Classification must derive from business impact analysis and real requirements. A “minor” UI feature may be critical for fraud detection or auditing.

### 2.2. Mapping Essential Journeys

For each journey, record:

- Initiating user or system.
- Desired business outcome.
- Participating services/dependencies.
- Data read/written and system of record.
- SLI/SLOs, deadlines, and tolerable disruption.
- Side effects: payments, emails, webhooks, shipments, or external APIs.
- Which functions can be skipped, deferred, or replaced.
- Which conditions require rejecting requests to protect data.

### 2.3. Checkout Service Example

| Step | Dependency | If Dependency Fails | Alternate Mode to Consider |
|---|---|---|---|
| Read catalog | Catalog DB/cache | Unable to load certain attributes. | Use cache with timestamps and freshness limits. |
| Check inventory | Inventory service | Latest stock quantities unknown. | Do not confirm stock; may accept pending requests if business permits. |
| Payment authorization | Payment provider | Unknown whether transaction charged. | Do not submit a new charge with a different key; record pending and reconcile. |
| Create order | Order DB | Unable to record authoritative state. | Reject or store intent in a durable queue if designed for it. |
| Send email | Notification provider | Users do not receive confirmation yet. | Write to notification outbox and send later. |
| Reporting | Analytics pipeline | Reports delayed. | Defer without affecting checkout. |

Not every workaround in this table is automatically safe. For instance, accepting pending orders works only with verified idempotency, durable storage, backlog caps, expiry rules, and reconciliation procedures.

## 3. Analyzing Dependencies and Failure Modes

Degraded modes must stem from plausible failure modes, not just a feature list. A dependency can fail completely, slow down, return bad data, rate-limit, or lose connectivity per region.

### 3.1. Types of Disruptions

- **Unavailable:** dependency cannot be reached or fails continuously.
- **Degraded performance:** high latency, low throughput, or rising timeouts.
- **Partial failure:** a single region, partition, tenant, or operation is affected.
- **Stale data:** data is readable yet insufficiently fresh.
- **Inconsistent state:** replicas or distinct services hold conflicting states.
- **Capacity exhaustion:** quotas, connections, disk, threads, or queues depleted.
- **Control-plane failure:** unable to deploy, scale, grant permissions, or manage infrastructure.
- **Security restriction:** revoked credentials, unavailable keys, or policy blocks.
- **Telemetry failure:** lost metrics/logs/traces preventing reliable state verification.

### 3.2. Dependency Maps and Blast Radius

For each dependency, record owner, criticality, failure modes, timeouts, retry policies, fallbacks, data semantics, and escalation paths. Mark dependencies that are single points of failure and those capable of cascading failures.

An unbounded fallback can widen blast radius. For example, when the database slows down, routing all reads to an unbounded cache can trigger a cache stampede or serve stale data. When a payment provider rate-limits, aggressive retries worsen the situation.

### 3.3. Analyzing by Failure Mode

| Failure Mode | Symptoms | Risk If Continuing Operation | Controls to Consider |
|---|---|---|---|
| Dependency timeouts | Requests hang; threads/connections held. | Exhaustion and retry storms. | Deadlines, circuit breakers, bulkheads, bounded queues. |
| Stale data | Caches/replicas return old values. | Incorrect business decisions. | Freshness limits, read-only mode, stale warnings, rejecting sensitive actions. |
| Provider rate limits | Rising 429/503 responses. | Retries amplify load and duplicates. | Retry budgets, backoff, pending state, and provider status checks. |
| Region outage | A region stops serving. | Failover overload or divergent data. | Capacity checks, routing, consistency, and failback plans. |
| Message broker unavailable | Producers/consumers stall. | Lost messages or unbounded backlogs. | Durable buffers, producer backpressure, and queue bounds. |
| Identity provider unavailable | Principals cannot authenticate. | Bypassing auth creates severe security risk. | Keep fail-closed for sensitive actions; break-glass per policy. |
| KMS/secrets store unavailable | Cannot retrieve secrets/keys. | Unable to process or decrypt data. | Secure key/secret caching if designed; recovery access and key policies. |
| Observability outage | No fresh metrics/logs. | Decisions made on incomplete data. | Synthetic probes, fallback telemetry, and limiting risky operations. |

## 4. Designing Degraded Modes

A degraded mode must be specified as an operating mode with state, entry conditions, behavior, limits, and exit conditions. Design should prioritize protecting data integrity, user safety, and recoverability.

### 4.1. Design Principles

- **Fail safe:** when safety conditions cannot be verified, reject or restrict high-risk operations.
- **Preserve correctness:** never create data or side effects the system cannot reconcile.
- **Bound resource usage:** cap queues, retries, caches, concurrency, and manual workloads.
- **Make state visible:** users and operators know the service is in degraded mode.
- **Keep critical path small:** prioritize critical journeys and disable secondary features.
- **Time-bound:** enforce expirations, review intervals, and escalation if prolonged.
- **Reversible where possible:** provide ways to return to normal mode or switch strategies.
- **Auditable:** every decision, manual action, and exception is recorded.

### 4.2. Feature Matrix in Degraded Mode

| Function | Normal Mode | Degraded Mode | Safety Conditions |
|---|---|---|---|
| Login | Authenticate via identity provider. | May keep existing sessions within policy TTL; do not bypass new authentication. | Sessions/tokens remain valid; revocation and risk checks still operate. |
| Read data | Read from primary/replicas. | Read cache or replicas with freshness indicators. | Data stays within freshness limits and is not used for sensitive decisions. |
| Write transactions | Write and confirm immediately. | Accept intent/pending or reject with notice. | Durable storage, idempotency, expiry, and reconciliation have been tested. |
| Payments | Standard authorization and capture flow. | Never capture offline arbitrarily without contractual authorization. | Provider references, idempotency, and rules for unknown outcomes. |
| Notifications | Send synchronously or via provider. | Store in outbox and send later. | Durable outbox, bounded retries, and duplicate prevention. |
| Reporting | Near real-time data. | Pause or show last updated timestamp. | Never present stale data as current. |
| Admin actions | Execute via approval flow. | May shift to break-glass procedures. | Dual control, auditing, time limits, and post-event review. |

### 4.3. Service Mode State Machine

A service can use states such as:

```mermaid
stateDiagram-v2
    [*] --> Normal
    Normal --> Degraded: Trigger confirmed
    Degraded --> Restricted: Degraded guardrails breached
    Restricted --> Recovering: Dependencies/guardrails stabilized
    Degraded --> Recovering: Recovery criteria met
    Recovering --> Normal: Validation and approvals pass
    Recovering --> Degraded: Recovery checks fail
    Restricted --> Incident: Risk exceeds safe limits
    Incident --> Recovering: Approved recovery plan ready
```

This state machine is illustrative. State names, triggers, transitions, and decision authorities must match the service's incident taxonomy and architecture.

### 4.4. Documenting Each Mode with a Contract

Each mode should have a record specifying:

- Mode ID, version, and owner.
- Failure conditions/triggers and signal sources.
- Functions retained, disabled, or replaced.
- Data semantics: freshness, consistency, write behavior, and expiry.
- Capacity limits, rate limits, queue bounds, and maximum duration.
- Security/access policies and audit requirements.
- User-facing behavior/messaging.
- Monitoring/alerts and escalation.
- Exit conditions, validation, and rollback.
- Approvals, review dates, and expiration.

## 5. Common Alternate Strategies

### 5.1. Read-Only Mode

Read-only mode preserves query capabilities while pausing writes. Appropriate when the write path is unsafe yet existing data remains reliable.

Verify:

- All write endpoints, background jobs, and admin actions are properly blocked.
- Caches/replicas have suitable freshness and display last-updated times.
- No hidden write side effects from lazy updates, audits, or event handlers.
- Users see clear notices explaining which actions are paused.
- A plan handles requests submitted right before mode activation.

Do not use read-only mode if readable data could be wrong or stale enough to cause dangerous decisions.

### 5.2. Cache Fallback

Cache fallback sustains read paths when databases or upstreams slow down. Define cache keys, TTLs, freshness objectives, invalidation, and cache-miss behavior.

Guardrails:

- Display timestamps or freshness indicators where appropriate.
- Never use stale caches for authorization, balances, inventory reservations, or decisions needing current data without explicit policy.
- Bound stale windows and request counts.
- Prevent cache stampedes when dependencies recover.
- Never write to cache as though committed to the system of record.
- Monitor hits/misses, age, evictions, and fallback usage.

### 5.3. Queue-and-Process-Later

Requests can be accepted and processed later if business logic tolerates delay. Requires durable queues/outboxes, idempotency, deadlines, capacity limits, and clear pending states.

Minimum requirements:

- Messages are durably persisted before acknowledging acceptance.
- Client retries do not create duplicate intents.
- Queues have quotas/limits and apply backpressure as they fill.
- Ordering or sequence checks exist if required by the business.
- Expired messages are handled per policy.
- Users are not told “completed” when only accepted.
- Reconciliation and notifications run if final outcomes differ from expectations.

If durable acceptance cannot be guaranteed, reject requests or direct users to approved alternate channels.

### 5.4. Manual Workarounds

Manual procedures can sustain partial operations when automation fails. However, manual handling typically has lower throughput and higher error rates.

Design requires:

- Standardized forms or templates with unique references.
- Separation of creator and reviewer for critical operations.
- Verification of permissions, tenants, and input data.
- Idempotency/deduplication to prevent double entry.
- Caps on volume and operating hours.
- Logs recording who did what, when, and based on what evidence.
- Procedures to re-enter/reconcile into primary systems post-recovery.
- Guidance to cancel/compensate expired requests.

Never use personal spreadsheets or free-form chat messages as a system of record for critical transactions without access control, auditing, and reconciliation.

### 5.5. Feature Degradation and Feature Flags

Feature flags can turn off non-essential features to protect the critical path. Flags need owners, safe defaults, scope, expiry, and auditing. Never leave temporary flags permanent or let states diverge uncontrollably across regions.

Before activating:

- Confirm the flag applies without requiring deployment.
- Check altered dependencies and side effects.
- Identify affected user segments/tenants.
- Verify the flag can be safely re-enabled.
- Document user notices and support guidance.

### 5.6. Failover to Another Region or Provider

Failover sustains services when the primary region/provider loses serving capability. Before switching:

- Verify standby capacity at peak/incident traffic.
- Verify data replication lag and consistency models.
- Establish primary/leader authority to avoid split-brain.
- Check DNS, routing, certificates, secrets, and identity.
- Define incremental traffic shifts and stop criteria.
- Verify backup/restore and access permissions in the target region.
- Prepare failback and data reconciliation.

Never fail over solely on one failing health check without confirming target region capability and safe data state. Failover can turn a localized failure into a system-wide outage if standby capacity is insufficient.

### 5.7. Store-and-Forward for Notifications/Integrations

Notifications or webhooks can be queued for redelivery after providers recover. Requires an outbox, retry budgets, idempotency or deduplication, expirations, and dead-letter handling. Do not flush everything in a single burst upon provider recovery if it could trigger rate limits or spam users.

## 6. Protecting Data and Transactions in Degraded Mode

This is the most critical aspect of many degraded modes. If the service does not know whether an operation committed, never trigger a new side effect simply to make progress appear to continue.

### 6.1. Defining Consistency Requirements

For each dataset/operation, document:

- System of record.
- Consistency model and maximum staleness.
- Whether eventual consistency is permitted.
- Whether ordering by entity/sequence is needed.
- Idempotency keys and duplicate policies.
- Deadlines/expiry and business state transitions.
- Reconciliation sources and owners.

### 6.2. Separating Accepted, Pending, and Completed

A request may be accepted into a durable queue without completing business processing. APIs/UIs must distinguish:

- **Rejected:** request was not accepted; user must take different action.
- **Accepted/Pending:** durably recorded, awaiting processing.
- **Processing:** currently executing; outcome not yet final.
- **Completed:** outcome confirmed in the system of record.
- **Failed/Expired:** cannot complete; requires notification or compensation.

Never return completed when only writing to a queue succeeded. If a response times out, clients must query by request reference/idempotency key before retrying.

### 6.3. Protecting Payments and Financial Transactions

If a provider fails to respond, transaction status may be unknown. Never submit a new charge with a different idempotency key. Look up by provider reference/key, retain pending status, reconcile webhooks/statements, and process via the payment state machine.

Required controls:

- Unique business transaction references.
- Stable idempotency keys across retries.
- Provider status queries or reconciliation feeds.
- Dual control for manual adjustments/refunds.
- Audit logs and permission limits.
- Never mark complete before authoritative confirmation.

### 6.4. Backlogs and Bounding Pending Data

Queues can accumulate faster than post-recovery processing capacity. Estimate:

\[
\text{Backlog growth} = \text{Arrival rate} - \text{Processing rate}
\]

If the arrival rate is 120 messages/second and processing rate is 80 messages/second, backlog grows by roughly 40 messages/second. With queue bounds, define when backpressure or rejections trigger to avoid exhausting storage.

Set limits by count, bytes, age, and tenant fairness. Define policies as queues near capacity: throttle new intake, prioritize critical events, reject with clear notices, or shift to approved alternate channels.

### 6.5. Post-Recovery Reconciliation

Before clearing backlogs or reopening writes:

- Reconcile accepted/pending requests against the system of record.
- Identify duplicates, missing events, and unknown outcomes.
- Replay from checkpoints with idempotency.
- Verify sequence/ordering and deadlines.
- Handle expired requests and compensations.
- Check data invariants, balances, and aggregates.
- Record counts of succeeded, failed, pending, and exception items.

## 7. Capacity and Limits of Alternate Modes

A workaround generally has lower capacity than the primary path. Without capacity sizing, a workaround may function for a few minutes before causing a fresh outage.

### 7.1. Capacity Assessment

Estimate:

- Peak arrival rates and bursts.
- Processing throughput in degraded mode.
- Queue/storage headroom and time to exhaustion.
- Manual processing capacity per shift.
- Region/provider failover capacity.
- Database connections, CPU, memory, and networking.
- Catch-up rate needed to drain backlogs post-recovery.

### 7.2. Limits and Admission Control

Degraded mode needs quotas, concurrency limits, rate limits, or admission control. When thresholds are hit, define explicit actions: reject, defer, shed optional traffic, or enter restricted mode.

Never accept unbounded pending requests without storage, retention, owners, and processing windows. Limits must be communicated so users do not mistakenly assume requests completed.

### 7.3. Post-Disruption Catch-Up Capacity

When dependencies recover, systems must serve new traffic while draining backlogs. Giving all capacity to backlogs hurts live users; prioritizing only live traffic may starve old backlogs indefinitely.

Define:

- Capacity split between live traffic and backlogs.
- Priority by age, business criticality, and deadlines.
- Rate limits when calling providers/downstreams.
- Target duration for backlogs to normalize.
- Conditions to pause replay if SLI/SLOs degrade.

## 8. Security, Privacy, and Compliance in Workarounds

Alternate procedures must never become a bypass around security controls. Manual processes or degraded modes often expand temporary permissions and participant counts, requiring strict controls.

### 8.1. Identity and Authorization

- Maintain authentication and authorization for sensitive actions.
- Never use shared accounts or unapproved personal credentials.
- Use break-glass with approvals, time limits, and auditing.
- Preserve tenant isolation and least privilege.
- Revoke temporary privileges when the mode ends.

### 8.2. Data Handling

- Collect only the minimum data necessary.
- Encrypt data at rest/in transit per policy.
- Restrict access to forms, exports, and queues.
- Mask sensitive data in tickets/chats/logs.
- Enforce retention and secure disposal after re-entering data.

### 8.3. Auditing and Separation of Duties

For critical transactions, separate data entry from approval when required by policy. Log actor, timestamp, rationale, reference, before/after values, and approvals. Never permit manual record edits without an audit trail.

## 9. Activating Degraded Mode and Decision Coordination

Degraded mode must activate under clear triggers and authority. Avoid both extremes: activating too early causes unnecessary degradation, while activating too late lets incidents escalate.

### 9.1. Activation Triggers

Examples:

- Critical dependency unavailable or latency exceeding timeout budgets.
- Error budget burn/SLI breach severe enough to require protecting the critical path.
- Queue age/backlog projected to miss deadlines or exceed storage limits.
- Primary region unable to serve and failover verified.
- Data consistency insufficient for write operations.
- Sustained provider rate limiting with retry budgets exhausted.
- Security incident requiring feature shutdown or component isolation.
- Control plane/telemetry failure making normal operations unsafe.

### 9.2. Who Holds Activation Authority?

| Role | Responsibility |
|---|---|
| On-call/operator | Detects, verifies signals, proposes mode, and executes delegated steps. |
| Incident commander | Coordinates incident, evaluates triggers, and decides per authority matrix. |
| Service owner | Accepts degraded service scope and user impact. |
| Data owner | Approves changes to write behavior, replay, or reconciliation. |
| Security owner | Confirms guardrails/security exceptions where applicable. |
| Business owner | Accepts business impact, manual capacity, and customer messaging. |
| Dependency owner | Confirms upstream/downstream status and recovery estimates. |

Emergency procedures may authorize on-call engineers to activate a pre-approved mode without waiting for all parties. Such cases require post-activation notifications, auditing, and timed reviews.

### 9.3. Activation Checklist

- Confirm failure mode and blast radius.
- Select the degraded mode matching the failure mode.
- Verify preconditions, dependencies, and capacity of the alternate mode.
- Check data semantics and side effects.
- Record incident/change ticket and decision-maker.
- Enable feature flags/routing/configs per runbook.
- Verify actual behavior and user-facing messaging.
- Enable dashboards/alerts for degraded mode.
- Notify support/stakeholders per audience.
- Set next review time and expiration.

## 10. Monitoring and Operating in Degraded Mode

Once activated, monitor both remaining service quality and risks introduced by the workaround.

### 10.1. Metrics to Monitor

| Category | Metric/Signal | Operational Question |
|---|---|---|
| Service health | Availability, errors, latency, saturation. | Is the critical path still serving? |
| Degraded usage | Requests per mode, disabled features, fallback counts. | How many users are impacted? |
| Data freshness | Cache age, replica lag, stale read counts. | Is data exceeding freshness limits? |
| Pending work | Queue depth, oldest age, backlog growth. | Is there risk of expiry or storage exhaustion? |
| Manual operation | Requests per operator, processing time, errors/rework. | Are manual processes overloaded or error-prone? |
| Dependencies | Provider status, timeouts, rate limits, retries. | Has the dependency recovered stably? |
| Integrity | Duplicates, unknown outcomes, reconciliation mismatches. | Are transactions needing investigation or compensation? |
| Security | Break-glass usage, access changes, audit events. | Are temporary privileges or unusual access occurring? |

### 10.2. Alerting for Degraded Mode

Alerts must surface:

- Unexpected degraded mode activation or duration exceeding expiry.
- Rapid queue/backlog growth or oldest age exceeding deadlines.
- Cache age exceeding freshness limits.
- Manual queues exceeding per-shift capacity.
- Rising fallback errors or failure rates.
- Failover regions approaching capacity limits.
- Reconciliation mismatches/duplicates exceeding tolerance.
- Break-glass or exceptions nearing expiration.
- Dependencies recovered while mode remains unreviewed.

Each alert needs an owner, runbook, and action. Do not page solely because an approved mode is active; do alert if the mode's guardrails are breached.

### 10.3. Review Intervals and Expiry

Review active modes at intervals matching severity and rate of change. Each review updates:

- Dependency status and recovery estimates.
- Impact/user counts and functional limits.
- Capacity/backlogs/freshness.
- Data integrity and security status.
- Effectiveness of mitigations/workarounds.
- Whether to continue, switch modes, or halt intake.
- Decision-maker and next review time.

Never allow degraded mode to remain active indefinitely. If extending, document rationale, risk acceptance, owner, and new expiry.

## 11. Communicating with Users and Support Teams

Messages must accurately state what still works, what is restricted, and what users should do. Avoid promising recovery ETAs without reliable data.

### 11.1. Audiences and Contents

| Audience | Required Information |
|---|---|
| End users | Restricted functions, whether requests are accepted, pending status, and how to check outcomes. |
| Customer support | Standard responses, how to look up references, and when to escalate. |
| Internal operations | Mode, triggers, guardrails, owners, manual queues, and review intervals. |
| Business owner | Impact, capped throughput, backlogs, risks, and decisions needed. |
| Dependency/provider teams | Symptoms, requests/references, timestamps, and related impact. |
| Security/compliance | Permission changes, data handling, auditing, and exceptions. |

### 11.2. Sample Degraded Mode Notice

```text
Service: <service>
Status: Operating with limitations
Effective from: <timestamp and timezone>

Available:
- <functions that remain available>

Limited or unavailable:
- <functions and affected scope>

Request handling:
- <rejected / accepted-pending / read-only / delayed>
- Reference/status lookup: <approved channel>

User guidance:
- <safe action; avoid retrying if outcome is unknown>

Next update:
- <time/channel>
```

### 11.3. Support Guidance

Support needs to know how to tell whether a request was accepted, how to look it up by reference, when not to retry, how to handle customers with unknown transaction states, and when to escalate. Never ask customers to resend sensitive information over insecure channels.

## 12. Exiting Degraded Mode and Returning to Normal Operations

A dependency returning a single success response does not mean it is ready for full traffic or backlogs. Exiting requires technical and business criteria alongside phased transitions.

### 12.1. Exit Criteria

- Primary dependency stable throughout an appropriate observation window.
- Capacity sufficient for live traffic and backlog catch-up.
- SLI/SLOs and error budget burn within recovery thresholds.
- Data freshness/consistency meet requirements.
- Pending transactions processed or backed by a reconciliation plan.
- Queues/jobs have clear checkpoints, retries, and DLQs.
- Security controls, credentials, and permissions returned to approved states.
- Manual workarounds stopped accepting new requests with remaining items entered/reconciled.
- Feature flags/routing/configs safely reversible to normal mode.
- Mandatory owners confirm and decision-makers approve exit.

### 12.2. Phased Exit

1. Verify dependencies and recovery state.
2. Keep degraded mode active while testing synthetic/functional journeys.
3. Open a portion of traffic or a subset of tenants/regions.
4. Observe SLIs, capacity, queues, and data integrity.
5. Ramp traffic in waves as guardrails pass.
6. Resume consumers/batches with rate limits and checkpoints.
7. Enter/reconcile manual records and close alternate channels per plan.
8. Remove feature flags/mitigations post-verification.
9. Maintain heightened monitoring and define reopen criteria.

### 12.3. Failback After Failover

Failing back to a primary region/provider can be more complex than failing over. Verify replication direction, data divergence, write authority, DNS TTLs, session affinity, and capacity. Never re-enable the old primary if split-brain risk or uncontrolled dual writes exist.

### 12.4. Closing Mode and Follow-Up

Record end time, backlog status, volume of manually handled transactions, remaining exceptions, revoked temporary permissions, and action item owners. Retain audit trails and review the mode's effectiveness post-incident.

## 13. Manual Operations: End-to-End Controls

Manual workarounds can sustain business operations, yet they also create a parallel system that can easily slip out of control. Design clear, bounded workflows.

### 13.1. Intake and Validation

- Every request carries a unique reference.
- Verify identity, permissions, and tenant.
- Validate mandatory fields and business preconditions.
- Check for duplicate requests using idempotency keys or business references.
- Record timestamp, intake operator, and request source.

### 13.2. Approval and Execution

- Define which actions require dual approval.
- Assign permissions under least privilege.
- Use audited forms/queues instead of scattered notes.
- Enforce limits on amounts, volumes, or transaction types.
- Record before/after values, actor, approver, and evidence.
- Separate creator and approver for critical operations when policy requires.

### 13.3. Reconciliation and Closure

- Update final outcomes in the system of record.
- Link manual references to official transaction IDs.
- Resolve duplicate, expired, or rejected requests.
- Confirm users received final status.
- Retain records per retention policies.
- Destroy temporary files or access rights once no longer needed.

### 13.4. Manual Capacity Limits

Estimate safe requests handled per operator per hour, breaks/shift handovers, error/rework rates, and queued requests. When approaching capacity, throttle intake, prioritize by business criticality, or reject with guidance. Never raise quotas merely because backlogs grow without additional staffing and controls.

## 14. Rehearsing and Testing Degraded Modes

An untested mode can fail due to unapplied flags, stale caches, full queues, understaffed manual teams, or broken exit paths.

### 14.1. Rehearsal Formats

- Tabletops to test triggers, decision authority, communications, and escalation.
- Functional tests in staging for flags, read-only modes, queues, and fallbacks.
- Failover exercises to verify routing, capacity, and consistency.
- Manual workflow rehearsals to measure throughput and data-entry errors.
- Recovery/failback rehearsals to verify mode exit and reconciliation.
- Bounded game days/fault injections within approved scope to test end-to-end.

### 14.2. Scenarios to Test

| Scenario | Behavior to Verify |
|---|---|
| Slow database read path | Cache fallback, freshness limits, and read-only behavior. |
| Write database unavailable | Reject/pending policy, durable acceptance, and user messaging. |
| Payment provider rate limiting | Circuit breakers, idempotency, pending states, and reconciliation. |
| Message broker unavailable | Backpressure, durable outbox, and queue capacity. |
| Region failover | Capacity, routing, data authority, and failback. |
| Manual process overload | Admission control, prioritization, shift handovers, and auditing. |
| Identity provider unavailable | Fail-closed behavior and break-glass controls. |
| Telemetry unavailable | Fallback signals, uncertainty handling, and stop criteria. |
| Dependency recovers with large backlog | Catch-up capacity, rate limits, and SLO protection. |
| Degraded mode overdue | Escalation, risk review, and extend/halt decisions. |

### 14.3. Rehearsal Pass Criteria

- Triggers detected and mode activated under proper authority.
- Functions retained/disabled per contract.
- No data/security invariants violated.
- Capacity/queue/manual workloads stay within bounds.
- Users and support receive accurate information.
- Monitoring alerts when guardrails are breached.
- Exit/failback completes and reconciliation passes.
- Gaps have owners, due dates, and retests.

## 15. End-to-End Example: Checkout Operating During a Payment Provider Disruption

Assume the primary Payment Provider begins returning timeouts and 429s. The Checkout Service can still read the catalog, check non-sensitive details, and create pending intents, yet cannot confirm payments.

### 15.1. Activating Mode

On-call confirms provider degradation via error rates, latency, and status channels. The incident commander activates `payment-pending` mode per the approved playbook. Checkout preserves idempotency keys, durably writes intents, and returns pending status; it never submits new charges with different keys.

### 15.2. Operating Limits

- Disable unbounded auto-retries.
- Cap pending intent counts and maximum age.
- Keep catalog read paths with freshness indicators.
- Never confirm orders as paid prior to provider confirmation.
- Guide support to look up by order/payment reference.
- Alert when queues near capacity or pending age breaches deadlines.

### 15.3. Monitoring and Reconciliation

Payment operations queries provider references and webhooks. Unknown-state transactions are reconciled prior to retry. Queues process outcomes by idempotency key; expired requests move to support handling or compensation per business policy.

### 15.4. Exiting Mode

Once the provider stabilizes through the observation window, the team runs sandbox/synthetic flows, confirms quotas and capacity, then ramps traffic in waves. Pending transactions process under rate limits, support receives exception lists, and the incident commander confirms exit. Full automated flows re-enable only after reconciliation passes.

## 16. Mode Profiles and Runbooks

Each degraded mode should have dedicated documentation easily discoverable from the alert catalog and service overview. Runbooks must state triggers, preconditions, steps, guardrails, verification, and exit criteria.

### 16.1. Sample Degraded Mode Specification

```yaml
degraded_mode:
  id: checkout-payment-pending-v1
  service: checkout
  owner: checkout-service-owner
  purpose: preserve_order_intake_during_payment_provider_outage
  trigger:
    signals:
      - payment_provider_timeout_rate
      - payment_provider_429_rate
    activation_policy: incident_commander_approval
  behavior:
    available:
      - catalog_read
      - cart_read
      - order_intent_acceptance
    limited:
      - payment_confirmation
    disabled:
      - unbounded_payment_retry
  data_policy:
    pending_state_required: true
    idempotency_key_required: true
    max_pending_age: "2h"
    reconcile_before_completion: true
  guardrails:
    max_pending_count: 5000
    max_intake_per_second: 40
    stop_on_storage_headroom_below: "20%"
  communications:
    user_status: payment_pending
    support_runbook: runbooks/checkout-payment-pending
  exit:
    provider_stable_window: "30m"
    reconciliation_required: true
    approval: service_owner_and_incident_commander
  review:
    interval: "15m"
    expiry: "4h"
```

This is a structural template, not a recommended configuration. Triggers, pending ages, counts, rates, storage headroom, and review intervals must align with SLOs, capacity, provider contracts, and business policy.

### 16.2. Sample Degraded Mode Runbook

```text
Mode ID / version:
Service / environment:
Owner / approver:

Activation:
- Trigger and evidence:
- Preconditions:
- Decision authority:
- Change/incident reference:

Behavior:
- Available functions:
- Limited/disabled functions:
- Data freshness/consistency:
- Queue/manual process limits:
- User/support message:

Operations:
- Dashboard and alerts:
- Review interval:
- Escalation contacts:
- Stop conditions:

Exit:
- Dependency recovery criteria:
- Data reconciliation:
- Traffic/worker resume sequence:
- Approval:
- Reopen criteria:

Evidence:
- Activation record:
- Review log:
- Exit validation:
- Residual risk/action owner:
```

## 17. Evidence Required in the ORR Dossier

| Group | Evidence | Reviewer Must Verify |
|---|---|---|
| Business criticality | Critical journeys, function tiers, and impact analysis. | Knows what must continue and what can be deferred. |
| Dependencies | Dependency map, owners, and failure modes. | Fallbacks map to realistic risks. |
| Degraded mode contract | Mode specification, state machine, limits, and expiry. | Behavior in mode is clearly defined. |
| Data safety | Consistency/freshness, idempotency, queue, and reconciliation policies. | No lost, duplicated, or corrupted transactions. |
| Capacity | Queue/storage/manual/failover/catch-up capacity. | Workarounds do not create new overloads. |
| Security | Access, approvals, auditing, privacy, and break-glass. | Alternate modes do not bypass controls. |
| Activation/exit | Triggers, authority, stop, exit, and failback criteria. | Clear when to enter/exit mode and who decides. |
| Monitoring | Dashboards, degraded metrics, alerts, and review cadence. | Mode is observable while active. |
| Communications | User/support/business templates and escalation. | Users accurately understand status and actions. |
| Rehearsal | Tabletop, functional, failover, manual, and recovery tests. | Plans have been exercised. |
| Ownership | Service/data/security/business owners and backups. | Accountable owners exist throughout the mode. |
| Exit evidence | Reconciliation, SLI/SLOs, cleanup, and residual risk. | Safe return to normal mode is proven. |

Evidence must specify environment, mode version, service, timestamp/timezone, executors, reviewers, test scope, and limits. Never place secrets, credentials, or personal data in runbooks/ORR; use access-controlled references.

## 18. Acceptance Criteria for Degraded Operation

| ID | Acceptance Criterion | Evidence |
|---|---|---|
| CONT-CRIT-01 | Critical journeys and deferrable functions are classified. | Business impact/function map. |
| CONT-DEP-02 | Dependency failure modes and owners are identified. | Dependency map and failure analysis. |
| CONT-MODE-03 | Degraded mode has contract, states, behavior, limits, and expiry. | Mode specification and runbook. |
| CONT-DATA-04 | Data consistency, freshness, idempotency, and reconciliation are protected. | Data policies, tests, and reconciliation evidence. |
| CONT-CAP-05 | Queue, storage, failover, and manual capacity are bounded. | Capacity tests and guardrail configs. |
| CONT-SEC-06 | Authorization, auditing, privacy, and break-glass remain controlled. | Access/security reviews and exercise records. |
| CONT-ACT-07 | Triggers, approvals, stop criteria, and escalation function. | Tabletop/activation tests. |
| CONT-OBS-08 | Degraded mode has dashboards, alerts, and review intervals. | Monitoring/notification tests. |
| CONT-COM-09 | User/support communications and manual guidance are ready. | Message templates and support rehearsals. |
| CONT-EXIT-10 | Exit/failback includes dependency, data, and traffic validation. | Recovery rehearsals and reconciliation results. |
| CONT-OWN-11 | Owners, backups, and decision authority are defined. | RACI/contact matrix and approval records. |
| CONT-ORR-12 | Evidence and residual risks are recorded. | ORR evidence register and sign-offs. |

Limits on duration, freshness, queue size, throughput, and degraded service levels must derive from SLOs, RTO/RPO, business impact, and policies. Do not copy illustrative figures from this guide as generic configuration. If data safety, security, or capacity remains unproven, do not activate the corresponding workaround in production.

## 19. Common Mistakes

**Calling every fallback a degraded mode.** Lacking limits or exit criteria causes temporary states to linger. Write explicit mode contracts.

**Continuing writes when the system of record is unavailable.** Creates inconsistent data. Accept pending only with verified durable storage, idempotency, and reconciliation.

**Using stale caches for sensitive decisions.** Inventory, balances, or authorization may be wrong. Enforce freshness limits and fail-safe defaults.

**Unbounded retries when providers fail.** Retry storms amplify load and duplicates. Use budgets, backoff, jitter, and pending states.

**Failing over without checking capacity/data authority.** Standby region overloads or split-brains. Verify capacity, replication, and write authority.

**Using personal spreadsheets for manual operations.** Lacks auditing, access control, and deduplication. Use workflows with references, approvals, and reconciliation.

**Failing to bound queues/backlogs.** Storage exhausts before dependencies recover. Use admission control and alerts on age/bytes/count.

**Not distinguishing accepted from completed requests.** Users resubmit and create duplicates. Separate accepted/pending/completed and supply references.

**Skipping security when switching to manual.** Alternate workflows can introduce shared accounts or broad permissions. Preserve least privilege, dual control, and auditing.

**Having no review interval/expiry.** Degraded mode is forgotten after incident channels close. Set owners, expirations, and escalation.

**Removing mitigations the moment dependencies revive.** Dependencies may remain unstable or backlogs undrained. Use observation windows and staged exits.

**Never rehearsing failback/manual processes.** Plans exist only on paper. Rehearse and measure real capacity.

## 20. Pre-ORR Checklist

- [ ] Critical journeys and deferrable functions are classified.
- [ ] Dependency map includes owners, failure modes, and blast radius.
- [ ] Each degraded mode has triggers, states, behavior, limits, expiry, and exit criteria.
- [ ] Read-only/cache/queue/manual/failover strategies align with data semantics.
- [ ] Accepted/pending/completed/rejected requests are clearly separated.
- [ ] Idempotency, duplicate handling, deadlines, and reconciliation have been tested.
- [ ] Cache freshness, queues/backlogs, and manual capacity are bounded.
- [ ] Admission control/backpressure has stop/reject behavior.
- [ ] Security, tenant isolation, auditing, and break-glass remain operational.
- [ ] User/support/business communications are prepared.
- [ ] Dashboards/alerts monitor degraded usage, data age, backlogs, and expiry.
- [ ] Owners, backups, approvals, and review cadences exist.
- [ ] Failover/failback include capacity, consistency, and routing validation.
- [ ] Manual workflows have references, dual control, auditing, and reconciliation.
- [ ] Exit sequence includes traffic waves, backlog catch-up, and verification.
- [ ] Activation, degraded operation, and exit have been rehearsed in appropriate environments.
- [ ] Residual risks and untested limits are documented.
- [ ] ORR evidence contains mode versions, timestamps, owners, and verification results.

A degraded operation plan is ready when the team knows precisely which functions are sustained, how data and transactions are protected, which capacity limits must not be exceeded, who holds activation authority, and what conditions permit returning to normal. Workarounds must be rehearsed from activation through reconciliation and mode exit; if data safety, security, or capacity cannot be proven, operations must be restricted or rejected. These criteria help sustain essential services during disruptions without introducing hard-to-recover risks.
