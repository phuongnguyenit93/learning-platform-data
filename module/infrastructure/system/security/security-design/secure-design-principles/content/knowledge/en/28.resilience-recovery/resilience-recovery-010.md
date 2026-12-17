# Safe Rollback Design

In a system actively serving users, a faulty release can spike error rates, corrupt data, or inadvertently widen access permissions. Rollback is the ability to return **system behavior** to a verified state in order to limit impact. However, reverting source code to an older version does not automatically revert databases, configurations, queues, login sessions, or external transactions to their prior states.

Safe rollback design is part of **resilience and recovery**: the system must stop dangerous changes, restore service within allowable time bounds, preserve data, and continue enforcing security policies. It also applies **least privilege**, **secure defaults**, **defense in depth**, **trust boundary delineation**, and **attack surface reduction** prior to deployment.

> Core rule: only roll back to a state **known to be safe, compatible, and verifiable**. An older version may run stably yet still be unsafe if it contains a vulnerability, misreads the current schema, or drops records created after the release.

## 1. Learning Objectives and Scope

After this lesson, learners can:

1. Distinguish rollback of application code, configuration, traffic, data, and business operations; choose the right mechanism for each change type.
2. Identify invariants that must hold across a rollback: data integrity, access control, traceability, referential integrity, and completed business side effects.
3. Design a rollback path before release, including target version, compatibility bounds, trigger signals, approvers, and verification checks.
4. Apply progressive delivery, feature flags, the expand–migrate–contract pattern, idempotency, and compensating actions to bound failure blast radius.
5. Build runbooks with halt conditions, concurrency guards, audit evidence, and criteria for declaring recovery successful.

**Running example scope:** a checkout service processing orders, calling a payment provider, writing to a relational database, emitting events to an inventory service, and reading deployment-managed configuration. The system is assumed to span at least two deployment zones or instance groups, have independent health checks, and maintain releases marked as known-good. All numeric thresholds in examples are illustrative; in operations they must come from actual SLOs, traffic, and risk.

## 2. What Does a Rollback Actually Revert?

### 2.1. Distinguishing State Layers

A single release may modify multiple layers at once, and each layer has a different lifecycle:

| Layer | Example | How Can It Be Reverted? | Risks to Verify |
|---|---|---|---|
| Traffic | Shifting 10% of requests to new release | Route back to verified older group | Sessions, long-lived connections, caches, and in-flight requests |
| Application code | Checkout v42 → v41 | Redeploy artifact v41 by immutable digest | Can v41 read data written by v42? |
| Configuration and feature flags | Enable new pricing rule | Disable flag or apply prior config version | Could the flag accidentally disable security controls? |
| Infrastructure | Change network, IAM, gateway policies | Apply verified prior infra declaration | Are old permissions too broad or were new resources created? |
| Data schema | Add column, alter type, drop table | Prefer backward-compatible schemas; controlled restore when mandatory | Will new data be lost or misread? |
| Business data | Create order, ledger entry, refund | Roll forward or audited compensating operations | Cannot treat external side effects as never having happened |
| Events/queues | Messages already sent and processed | Deduplication, controlled replay, compensation | Double processing, reordering, or malicious replay |
| Keys and sessions | Rotate signing key, rotate secret | Versioned key sets and transition workflows | Stale tokens, key leakage, and revocation validity |

Three concepts must remain distinct:

- **Rollback:** return a component or behavior to a verified prior version.
- **Roll forward:** release a new fix compatible with the current data state; sometimes this is the only safe option.
- **Restore/recovery:** restore data or system capacity from backups, replicas, or logs; may involve data loss within RPO bounds.

A technically successful rollback at one layer can still trigger an incident if it introduces drift or incompatibility at another layer.

### 2.2. RTO, RPO, and Halt Points

**RTO (Recovery Time Objective)** is the target time to restore service capability. **RPO (Recovery Point Objective)** is the acceptable limit of data loss when performing data recovery. They are not the same quantity, and neither implies that a rollback is permitted to lose data.

For example, checkout has an RTO of 15 minutes and an RPO near 0 for confirmed transactions. In this situation, shifting traffic back to a compatible application version may satisfy the goal, whereas restoring the entire database from a 10-minute-old snapshot would drop order records and violate RPO.

The design must specify when to **halt new changes**, when to enter a **safe degraded mode** (for example, allowing order status reads while locking new payment mutations), and when to escalate to incident response instead of automated rollback.

## 3. Threat Model and Trust Boundaries of the Rollback Path

Rollback is a high-privilege operation: it changes running code, configuration, access policies, and sometimes data. Consequently, the rollback path itself can become an attack target.

Actors to consider include end users, partner services, compromised application processes, operator accounts, CI/CD pipelines, key management systems, deployment controllers, and observability data sources. Alert signals from an application are **inputs**, not trusted commands to mutate production.

~~~mermaid
flowchart LR
    A[Users and partners] --> B[Serving gateway / service]
    B --> C[Database and event bus]
    B --> D[Telemetry]
    D --> E[Signal and policy evaluation]
    O[Authorized operator] --> F[Approval / break-glass]
    E --> G[Release controller]
    F --> G
    H[Immutable verified artifact store] --> G
    G --> I[Configuration / orchestration change]
    I --> B
    G --> J[Tamper-evident audit log]
~~~

Boundaries to define explicitly in design:

1. **Application → telemetry:** failing or compromised processes can emit forged metrics. Combine signals from gateways, external probes, synthetic transactions, databases, and applications; rate-limit triggers to prevent oscillating rollbacks.
2. **Telemetry → decision:** only declared conditions may trigger automated rollback. High-risk actions require approval from an authorized human.
3. **Controller → artifact:** select only versions from an allowlist, verify signatures or provenance, and compare digests; never pull a mutable tag such as `latest` without verification.
4. **Controller → production:** deployment privileges must be separate from reading sensitive data or altering IAM policies. Use least privilege, explicit service scope, and short-lived credentials.
5. **Production → audit:** action records must flow to a sink that deployment accounts cannot arbitrarily delete or modify, carrying correlation IDs and the triggering human/software identity.

**Attack scenarios:** an attacker spoofs alerts to force rollback to a vulnerable version; compromises CI/CD to swap digests; runs two concurrent rollbacks causing configuration flapping; flips a feature flag to disable authorization checks; or abuses data recovery to re-enable revoked tokens. The design must block or mitigate each path rather than assuming recovery actions are inherently trustworthy.

## 4. Invariants to Preserve Before and After Rollback

**Invariants** are conditions that must always hold, even while part of the fleet runs the new release and part runs the old release. This is a higher safety bar than simply "the site is back up."

| Category | Illustrative Invariant | How to Verify |
|---|---|---|
| Authentication/authorization | No request bypasses authentication or permission checks | Negative tests, policy probes, audit inspection |
| Money and orders | One payment command produces at most one valid charge record | Reconcile idempotency keys, gateway, and ledger |
| Integrity | Totals, currencies, and order states remain consistent across services | Reconciliation, DB constraints, cross-checks |
| Availability | Route only to ready, valid instances | Readiness probes, synthetic transactions, error budgets |
| Traceability | Every production change records actor, timestamp, and before/after versions | Immutable audit log, release ID |
| New data | Old version must not delete or misinterpret new data | Compatibility tests with anonymized realistic data |
| Revocability | Revoked accounts, tokens, or keys do not regain validity | Auth regression and revocation list checks |

Distinguish two commonly confused invariants: **"do not write new bad data"** and **"all previously written data is correct."** Rolling back application code may satisfy the first without fixing already-corrupted data. Once the second is broken, a dedicated reconciliation and data-repair step is required.

Define targets for each degradation level: when integrity cannot be verified, the system may close new writes, enter read-only mode, or require manual review. This reflects secure defaults; never auto-enable an unverified processing path just to keep traffic flowing.

## 5. Designing the Rollback Path Before Release

Do not wait until an incident to figure out what the "previous" version was. Every release should carry a **rollback contract** or equivalent metadata in its release manifest.

### 5.1. Minimum Rollback Contract

~~~yaml
release_id: checkout-2026-12-03.42
service: checkout
artifact:
  digest: "sha256:<digest-of-artifact-v42>"
  provenance_verified: true
previous_known_good:
  release_id: checkout-2026-11-27.41
  digest: "sha256:<digest-of-artifact-v41>"
compatibility:
  schema_min: 17
  schema_max: 18
  data_format_min: 2
  event_contracts: ["order-created/v3", "payment-recorded/v2"]
  rollback_to_v41_verified_on_schema: 18
safety:
  security_baseline: "approved-baseline-2026-11"
  critical_revocation_state_preserved: true
  flags_must_remain_enabled: ["payment-authz", "audit-write"]
guardrails:
  max_initial_traffic_percent: 5
  require_validated_health: true
  automatic_actions: ["stop-rollout", "route-traffic-back"]
  manual_approval_for: ["data-restore", "schema-down-migration"]
references:
  runbook: "internal://runbooks/checkout-rollback"
  rehearsal: "drill-checkout-v41-v42"
~~~

This is an **illustrative format example**, not a standard configuration for any specific tool. Digests, versions, contracts, and references must be populated by the release system from verified evidence; never self-assert `verified` merely because a manifest author wants it to pass.

The minimum contract must answer:

- Which exact artifact is the target version, where does it come from, and was it ever recalled for a vulnerability?
- Which schema/data/contract versions can the older version safely read and write?
- Which permissions, security flags, certificates, and keys must stay intact?
- Which signals permit automatic rollout halt or traffic shift-back; which require human approval?
- What evidence permits declaring the system recovered, and who owns data reconciliation?

### 5.2. Version Pinning and Retaining Safe Releases

Store artifacts by immutable digest; retain at least one **known-good** release that has passed compatibility and security scans. Do not equate "previous release" with "safe release": the previous release may be unsupported, violate a newer policy, or depend on a revoked key.

Ensure continued availability of the image/binary, versioned configuration, migration history, valid secret references, and test metadata. Recoverability only exists while the entire dependency chain works, not merely while an old image sits in a registry.

### 5.3. Compatibility Window

Let N be the current release and N−1 be the rollback target. If N writes data that N−1 cannot read, rolling back the application can worsen the outage. Verify at minimum:

| Scenario | Can N−1 Read? | Can N−1 Write Safely? | Appropriate Action |
|---|---|---|---|
| N only adds a nullable column; N−1 ignores it | Yes | Yes | Application rollback feasible |
| N writes a new enum value unknown to N−1 | Uncertain | Uncertain | Block new values or release a compatible patch |
| N dropped a column required by N−1 | No | No | Roll forward or controlled schema recovery |
| N executed an external transaction | Cannot be "undone" by old code | Depends on idempotency | Business compensation and reconciliation |
| N changed token signing/verification | Depends on key rotation | Depends on revocation policy | Pick compatible version or roll forward |

Confirm compatibility only via real tests; two versions merely starting up against a schema does not prove concurrent reads and writes are safe.

## 6. Limiting Blast Radius with Progressive Delivery

Good rollout design reduces how much needs to be rolled back and makes decisions less ambiguous. Reference sequence:

1. Verify artifacts, provenance, signatures, policies, and compatibility; snapshot current release state.
2. Run automated tests in a representative environment, especially negative security tests and rollback scenarios.
3. Deploy a small canary receiving appropriate traffic and data cohorts; observe both security metrics and business correctness.
4. Expand gradually to 10%, 25%, 50%, 100% **only after** sufficient request volume and observation windows; percentages are examples, not fixed recommendations.
5. Keep sufficient known-good capacity warm throughout the rollback window; do not immediately tear down old infrastructure.
6. Contract schemas or remove compatibility paths only after the rollback window closes and evidence confirms no old consumers remain.

**Canary** fits when requests are relatively independent and data tolerates multi-version coexistence. **Blue/green** fits when shifting traffic as an entire cohort, though shared sessions, caches, and databases still require handling. **Feature flags** fit behavior changes decoupled from binary releases; flags need owners, expiration dates, and tests for both states.

Separate **product flags** from **security control flags**. Never allow automated rollback to disable authentication, authorization, auditing, or abuse limits. If a new feature fails with those controls enabled, stop the feature rather than relaxing policy.

### 6.1. Controlled Traffic Shifting Order

Routing must send requests only to instances that have passed readiness and dependency contract checks; simultaneously stop routing new requests to the faulty canary, allow in-flight work to drain within a safe deadline, and then terminate instances. For payment requests, avoid blind retries when provider outcomes are unknown.

Long-lived sessions or requests require drain, retry, and idempotency policies; watching only HTTP 200 rates at the load balancer misses transactions completing asynchronously.

## 7. Database Rollback: Expand–Migrate–Contract

Data schemas usually outlive application processes. Design migrations for **backward-compatible evolution** from the start. Do not expect to safely reverse every DDL statement.

### 7.1. Four Phases

Suppose the orders table currently uses column `status`; the new version wants to use `payment_state` to express payment status more clearly.

**Phase A — Expand:** add the new structure while keeping everything the old version needs.

~~~sql
-- PostgreSQL example; executed via managed migration.
ALTER TABLE orders
  ADD COLUMN IF NOT EXISTS payment_state TEXT NULL;

-- Add system-appropriate constraints after inspecting existing data.
-- Do NOT DROP the status column in this phase.
~~~

**Phase B — Migrate:** backfill in small batches with checkpoints and lock/IO monitoring; ensure concurrent writes are handled properly. You may use new-column reads with fallback or a reconciled dual-write strategy. Dual-write does not automatically guarantee cross-system atomicity.

~~~text
for each bounded_batch of orders missing payment_state:
    compute value from authoritative status using versioned mapping
    update only rows satisfying expected state/version
    record progress and conflicting rows
    reconcile before advancing
~~~

**Phase C — Switch:** once data is backfilled and new consumers are compatible, gradually shift reads to the new field. During the rollback window, the old version must continue reading cleanly without misinterpreting new data.

**Phase D — Contract:** drop `status` and compatibility paths only after verifying no old versions or consumers remain, the rollback window has expired, and the recovery plan is approved. This is the point where **arbitrary application rollback is no longer possible**.

### 7.2. Where Are Down Migrations Dangerous?

Reversing `ALTER TABLE ADD COLUMN` with `DROP COLUMN` may be valid for an unused column; once it holds critical data, `DROP` destroys data. Renaming columns, altering types, merging tables, re-encrypting, changing enums, and dropping constraints may not be cleanly reversible or may lose semantics.

Therefore:

- Classify each migration as **reversible**, **conditionally reversible**, or **irreversible** with explicit conditions.
- Check DDL for locks, transaction behavior, execution time, and DB engine specifics; never assume all DDL is atomic.
- If backup restore is needed, restore first in an **isolated environment** to inspect and extract records; never overwrite production while valid new transactions exist.
- For logic corruption, prefer rolling forward and reconciling record by record with an audit trail rather than rolling back the entire dataset.

### 7.3. Bidirectional Compatibility Testing

Run a test suite covering at least four cases:

| Case | Question to Prove |
|---|---|
| Old version reads old-written data | Does the current path still work? |
| New version reads old-written data | Can it read un-backfilled rows? |
| Old version reads new-written data | After rollback, are there errors or misinterpretations? |
| Interleaved writes by both versions | Does data remain consistent and migration safe? |

These tests should cover nulls, edge cases, unknown enums, Unicode, large values, timestamps, API versions, and write contention; test data must be sanitized.

## 8. Distributed State and External Side Effects

### 8.1. Code Rollback Cannot Undo a Completed External Transaction

Once checkout v42 sends a charge request to the payment gateway, v41 cannot erase that event from the outside world. Blindly retrying simply because the app missed the response risks double-charging the buyer.

Use a stable **idempotency key** tied to the *business command*, never generating a new key on every retry. The receiver should persist the processed result; when a client resends the same key and payload, return the stored result or known status. Reusing a key with a different payload must be detected and rejected per contract.

~~~text
function requestPayment(order, commandId):
    requireAuthorized(order.customer, order)
    assert(order.amount and order.currency are validated)

    existing = paymentCommandStore.find(commandId)
    if existing exists:
        assert(existing.fingerprint == fingerprint(order))
        return existing.storedOrPendingResult

    reserveCommandIdAtomically(commandId, fingerprint(order))
    enqueuePaymentRequestUsingTransactionalOutbox(commandId, order)
    return PENDING

worker:
    sendToProvider(commandId, order)
    persistConfirmedProviderResult(commandId, providerReference)
    publishPaymentRecordedEventOnceLogically(commandId)
~~~

This is **architectural pseudocode**. Storing idempotency keys only in process memory is insufficient; durable storage, unique constraints, and crash recovery between steps are required. "Publish once logically" means consumers may receive events multiple times but apply business effects once via deduplication; distributed networks do not naturally guarantee end-to-end exactly-once delivery.

### 8.2. Outbox, Inbox, Replay, and Compensation

- **Transactional outbox:** write business data and event-emission intent in the same DB transaction; a worker relays from the outbox with retries and backlog monitoring.
- **Inbox/deduplication:** consumers store processed event IDs and enforce unique constraints or versioned state machines to prevent replay.
- **Ordering:** apply updates only when version or sequence is valid; reject stale events overwriting newer state.
- **Compensation/saga:** when business rules require undoing an already-occurred effect, execute a separate compensating command (e.g., refund request) with its own permissions, limits, and auditing. Compensation does not always restore the exact initial state: refunds may incur fees and require partner confirmation.

Do not purge queues to "clear errors" before assessing whether valid unprocessed business commands remain; instead inventory messages, classify them, quarantine poison messages, replay by identifier, and reconcile.

### 8.3. Caches, Sessions, and Clients

Rolling back an API may encounter new clients holding fields or tokens that the old version does not understand. Version APIs and events, check cache invalidation by key namespace and TTL, and plan session draining. Do not unconditionally wipe all sessions or signing keys on rollback; equally, never allow previously revoked keys to work again.

## 9. Decision Policy: Halt, Roll Back, or Roll Forward?

Not every bad signal calls for the same action. Assess **risk level**, **reversibility**, and **available evidence** before acting on production.

| Scenario | First Response | Possible Next Step |
|---|---|---|
| Canary HTTP errors rise, no new data written | Stop increasing traffic, verify probes | Shift traffic back to known-good, investigate root cause |
| New feature computes wrong result, security controls intact | Disable tested feature flag | Reconcile affected data, then roll forward |
| New release wrote enum unknown to old release | Stop writing the new data variant | Roll forward compatible fix or conditional rollback |
| Vulnerability discovered in running release | Isolate and assess exploitability | Move to patched/known-safe release, revoke credentials if needed |
| Old release has known severe vulnerability | Do not select old release as target | Feature kill switch, roll forward fix, safe degraded mode |
| Data deleted or mis-encrypted | Stop destructive action, preserve evidence | RPO-aware recovery/reconciliation, no auto restore |
| Telemetry missing or contradictory | Freeze rollout | Verify independently; apply predefined protective policy |
| Flapping alerts causing repeated flip-flops | Lock release actions and investigate | Hysteresis/cooldown, fresh canary after verification |

**Priority order:** preserve data and security controls; limit blast radius; restore appropriate service flows; only then optimize recovery time. If rolling back poses greater risk, read-only mode or rolling forward may be safer.

## 10. Rollback Controller as a State Machine

Automation requires explicit state management so two actors cannot perform conflicting mutations. Example state machine:

~~~mermaid
stateDiagram-v2
    [*] --> Ready
    Ready --> Deploying: release approved
    Deploying --> Observing: canary ready
    Observing --> Promoted: evidence sufficient
    Observing --> Paused: threshold breached / missing signal
    Paused --> RollingBack: valid target, authorized
    Paused --> Mitigating: rollback incompatible
    RollingBack --> Verifying: traffic shift complete
    Verifying --> Recovered: invariants and SLIs met
    Verifying --> Mitigating: checks failed
    Mitigating --> Verifying: roll forward or restore
    Promoted --> [*]
    Recovered --> [*]
~~~

Every state transition must record **release ID, generation/fencing token, actor, reason, evidence, timestamp, and outcome**. Releases and rollbacks for the same service need a coordination lock or compare-and-swap condition so a second actor cannot deploy over an active rollback. Multiple rollback requests may arrive, but only one final decision may prevail for a given generation.

~~~text
onIncident(signalBundle, service):
    snapshot = releaseController.readObservedState(service)
    if not policy.isAuthorizedTrigger(signalBundle):
        recordRejectedDecision(reason="untrusted-or-insufficient-signal")
        return HOLD

    lock = acquireFencedLease(service, expectedGeneration=snapshot.generation)
    if lock.failed:
        return RETRY_AFTER_RECONCILIATION

    try:
        freezePromotionAndNewWritesIfRequired(service)
        target = catalog.lookupApprovedKnownGood(service)
        assert verifySignatureAndDigest(target)
        assert target.securityBaselineIsAcceptable
        assert compatible(target, currentSchema, eventContracts, keyState)

        risk = classifyStateAndExternalSideEffects()
        if risk.requiresHumanApproval:
            return PAUSED_FOR_APPROVAL_WITH_SAFE_GUARDS

        routeAwayFromFaultyInstances()
        deployOrSelectTarget(target, fencedLease=lock)
        verifyReadinessAndSecurityInvariants()
        verifyBusinessTransactionsAndDependencies()
        if not allRequiredChecksPass():
            enterPredefinedSafeMode()
            escalateIncident()
            return MITIGATING

        recordRecoveredWithEvidence()
        return RECOVERED
    finally:
        releaseLeaseIfOwner(lock)
~~~

This illustrates the logic. Stopping writes, approval permissions, timeouts, real state checks, and handling interrupted rollbacks must be tailored to the platform. **Never** record `RECOVERED` merely because the image-swap API succeeded; verification evidence is required.

### 10.1. Preventing Rollback Loops

When observed metrics oscillate around a threshold, the system can repeatedly roll out and roll back, causing instability. Use minimum observation windows, sufficient traffic volume, hysteresis, cooldowns, caps on actions per time window, and mandatory investigation before redeploying a failed release.

When a controller loses connectivity or its lease, executing workers should stop new mutations until a reconciling controller confirms desired state, observed state, and fencing tokens. Simply "retrying old commands" can overwrite a newer decision.

## 11. Verification Signals and Criteria

Metrics must reflect both **availability** and **correctness and security**. Never let a single health path decide recovery.

| Group | Concrete Signals | Limitations |
|---|---|---|
| Availability | 5xx error rate, timeouts, p95/p99 latency | Can look normal even while business writes are wrong |
| Business correctness | Order total mismatches, duplicate payments, stuck pending transactions | Often requires asynchronous reconciliation |
| Security | Permission denial rates, cross-tenant probes, policy drift | Must also verify cases that should be denied |
| Data integrity | Constraint violations, sampled checksums, event lag, reconciliation diffs | Not merely record counts |
| Dependency | Payment gateway, DB, cache, queue, secret provider | Distinguish global outage from canary issue |
| Control plane | Audit events, signature verification, generation mismatches | Can detect forged commands or overlapping deploys |

Illustrative guardrail: once the canary accumulates sufficient transactions, if payment failure rate exceeds baseline by a defined margin and synthetic payment probes confirm failure, the controller stops ramping traffic. Shifting traffic back to the older release executes only if the target's compatibility and security gates pass. Thresholds and signal fusion must be calibrated against real SLOs to avoid false triggers on small samples.

Maintain three independent verification stages:

1. **Before rollback:** target version and schema are compatible; sufficient serving capacity exists; auditing and control permissions are ready; in-flight transaction handling is defined.
2. **During rollback:** no new requests reach isolated instances; queues and retries are monitored; no data or policy drift occurs; controllers do not overlap generations.
3. **After rollback:** synthetic transactions and negative authorization tests pass; recovery metrics stay stable across an observation window; transactions created during the transition are reconciled; audit trails are complete.

While checks remain incomplete, status must be **mitigating/monitoring**, never declared fully recovered.

## 12. Incident Execution Runbook

Runbooks need owners, scope, safe entry points, and halt conditions. A structure applicable to checkout:

### Step 0 — Detect and Classify

Record incident ID, release ID, onset timestamp, affected services, error rates, data correctness, and multi-source evidence. Separate release defects from downstream dependency outages. Preserve necessary logs and traces while respecting sensitive data policies.

### Step 1 — Contain and Freeze

Halt promotions, lock the current release generation, cap canary traffic, and pause write paths at risk of causing further corruption. Keep authz, audit, rate limiting, and anti-fraud controls active. Confirm the incident owner and rollback operator.

### Step 2 — Evaluate Rollback Conditions

Read the rollback contract, checking schema, event contracts, key rotation, and security baseline. Verify the target artifact by digest and signature; check known revocations/advisories. Actions involving irreversible data or infrastructure changes require risk-appropriate approval.

### Step 3 — Execute the Smallest Safe Change

Prefer toggling a feature flag or draining traffic off the canary if that mitigates risk sufficiently. When swapping artifacts, deploy the exact verified version and configuration; avoid ad-hoc changes to IAM, keys, or databases. Drain and handle in-flight requests per policy.

### Step 4 — Multi-Layer Verification

Verify health, synthetic transactions, failure/authorization-denial paths, backlogs, payment states, and data reconciliation. Monitor over a long enough window to catch delayed errors or asynchronous consumers.

### Step 5 — Conditional Incident Closure

Transition to `RECOVERED` only when declared criteria pass. If orders still await reconciliation, state explicitly: **service stabilized while data remediation continues**. Retain complete audit trails and actual deployed versions for investigation.

### Step 6 — Learn from the Incident

Conduct a post-incident review documenting time to detect, time to decide, total recovery duration, data impact, root cause, test gaps, and updates required for release contracts or runbooks. Practice through periodic drills.

**Recommended functional separation:** the controller may pause promotion and shift traffic per policy; on-call may roll back approved application releases; large-scale data, IAM, and recovery changes require specialized roles and appropriate approvals. Break-glass mechanisms require expiration, justification, separate auditing, and post-use review.

## 13. Configuration, Infrastructure, and Secrets During Rollback

Rollback can fail when older code conflicts with current configuration—for instance, v41 calling a retired API endpoint or requiring a rotated credential. Configuration therefore needs versioning or contracts tested alongside releases.

### 13.1. Infrastructure as Code

Infrastructure changes can provision resources or mutate state outside declarative management. Reverting an IaC commit does not mean cloud state automatically returns to match: remote state, drift, data on volumes, newly created resources, and cross-system grants persist.

Before applying older infrastructure definitions, inspect the plan/diff, data deletion impacts, security groups/firewalls, IAM bindings, DNS TTLs, and irreversible changes. Never approve a plan that deletes stateful resources merely to return code to an earlier commit.

### 13.2. Secrets and Cryptographic Keys

Distinguish rolling back to an **authorized active key reference** from reactivating a **revoked key**. For tokens signed by key ID, verify acceptance windows for prior signatures, key stores, and revocation lists. Never copy plaintext secrets into manifests, logs, or runbooks. If the incident involves possible key compromise, follow incident response and rotation procedures rather than reverting to the compromised key.

### 13.3. Security Policy Changes

A new policy may falsely block valid requests; rolling back a policy is allowed only within an approved security baseline. If the older policy allowed cross-tenant access or bypassed authentication, fix the policy forward while preserving protection rather than restoring the vulnerability.

## 14. End-to-End Example: Rolling Back Checkout v42

### 14.1. Context

- v41 is known-good, security-tested, uses the `status` column, and supports schema 18.
- v42 adds a new discount calculation and writes `payment_state`, having passed schema expansion; schema 18 still retains `status`.
- Feature flag `new-discount-rule` is enabled for 5% of traffic; the payment gateway supports idempotency keys and stores provider references.
- The release requires no changes to authentication, authorization, auditing, or payment amount validation.

After 12 minutes of canary, signals from the gateway and reconciliation reveal a cohort of orders receiving a different discounted total than the amount sent to the payment provider. HTTP error rates look normal—watching HTTP 200 alone would miss the incident.

### 14.2. Decisions and Actions

| Milestone | Action | Purpose and Evidence |
|---|---|---|
| T0 | Declare incident, freeze promotion | Prevent blast radius expansion |
| T1 | Disable `new-discount-rule` via tested flag | Stop generating new incorrect totals while keeping authz/audit intact |
| T2 | Query affected order IDs and payment references | Bound reconciliation scope without unnecessary sensitive queries |
| T3 | Verify v41 compatibility with schema 18 and active event formats | Confirm application rollback path is safe |
| T4 | Shift the 5% traffic back to v41, drain v42 requests | Restore known-good behavior |
| T5 | Run synthetic checkout and negative authz tests | Verify both availability and security |
| T6 | Reconcile order amounts with provider capture amounts | Identify records needing compensation |
| T7 | Approve refunds/adjustments via business workflow | Remediate occurred impact with audit trail |
| T8 | Monitor SLIs, event lag, and stable reconciliation | Only then declare serving capability recovered |

### 14.3. Why Not Restore the Database to Pre-Canary?

During those 12 canary minutes, requests on v41 continued creating legitimate orders. Restoring the entire database to a prior snapshot would erase valid orders from both cohorts. It also would not reverse charges already captured at the payment gateway, risking orphaned transactions.

The safe path is halting the faulty logic, rolling back to the compatible application, preserving newly created data, isolating discrepancies via reconciliation queries, and applying compensation. If data were truly destroyed, restore a copy into an isolated environment to extract specific missing records with approval and external reconciliation.

### 14.4. Completion Criteria

Post-incident reporting should separate: **(a) safe traffic**, **(b) accurate new writes**, and **(c) all historical data discrepancies resolved**. Items (a) and (b) may close before (c) if reconciliation takes longer, provided pending counts and owners for each cohort are explicitly tracked.

## 15. Common Pitfalls and How to Prevent Them

| Design Mistake | Consequence | Mitigation |
|---|---|---|
| Rolling back to mutable tags or `latest` | Runs unexpected or tampered binary | Pin digests, verify provenance/signatures |
| "Previous version is always safe" | Reintroduces patched vulnerabilities | Security baselines and artifact allowlists |
| Deploy old code then drop new column | Loses data or breaks other consumers | Expand–migrate–contract, verify compatibility |
| Restore shared DB for one feature bug | Loses valid new transactions, breaks RPO | Flag/traffic rollback, selective data repair |
| Auto-rollback from an easily spoofed alert | Attacker induces service oscillation | Multi-signal correlation, policy, cooldown, authz |
| Disable audit/authz to "recover fast" | Drops critical controls during incident | Fail-safe design, separate feature flags from security policies |
| Two controllers write desired state | Race conditions, indeterminate state | Leases/fencing generations and reconciliation |
| Check liveness only | Misses logic errors and permission breaches | Synthetic flows, negative tests, reconciliation |
| Retry payment with a new key | Double charges or double shipments | Durable idempotency, dedup, outbox |
| Purge queue to clear backlog | Loses orders and business audit trail | Quarantine, controlled replay |
| Skip runbooks and drills | Improvised actions, RTO breached | Game days, measured timings and gaps |
| Mark recovered on image swap alone | Unowned discrepancies persist | Multi-layer recovery gates and follow-up tracking |

## 16. Testing and Rehearsing Rollback Before Production

A rollback plan is trustworthy only after being exercised in a representative, controlled environment. Include at least these verification layers:

### 16.1. Contract Testing

Test N and N−1 against actual release schemas, missing/newly populated fields, API and event versions, and key rotations. Any incompatible schema change must fail rollback tests early or require an updated recovery strategy.

### 16.2. Failure Injection During Cutover

Simulate an instance dying mid-drain, the controller losing connectivity between steps, write timeouts occurring after the provider processed a transaction, queue backlogs spiking, health signals dropping, or two versions handling the same order. Confirm retries and reconciliation handle them without duplicate business effects.

### 16.3. Security Testing

Test insufficient deployment permissions, tampered artifacts, invalid signatures, revoked targets, expired operator identities, spoofed alerts, and flags attempting to disable authz checks. Expect the system to reject unauthorized actions, record audits, and remain in a safe state.

### 16.4. Data Recovery Drills

Practice backup/PITR restores in an isolated environment, verify recovery points and data loss bounds, replay logs, and reconcile against events/partners. Record **measured** RTO/RPO rather than relying on estimated documentation.

### 16.5. Drill Pass/Fail Criteria

A drill passes when evidence demonstrates:

- Rollback decision follows clear policy and authorized identities/permissions.
- Target version is immutable and valid; rollback does not bypass mandatory security changes.
- Data created before, during, and after transition is neither lost nor corrupted; edge cases have defined compensating workflows.
- Recovered traffic, synthetic flows, and negative security tests pass within target bounds.
- Audit trails are complete; post-drill reconciliation accounts for every affected transaction.

If any step requires manual operator input, the runbook must define preconditions, success signals, halt points, required evidence, and escalation paths. Never equate "command executed" with passing criteria.

## 17. Architecture Review Checklist

### 17.1. Before Approving a Release

- [ ] Define security/business invariants, SLOs, RTO, RPO, and safe degraded states.
- [ ] Pin release target by digest with verified provenance and security patch level.
- [ ] Maintain a compatibility matrix across application, schema, events, APIs, caches, secrets/keys, and clients.
- [ ] Split migrations into phases; explicitly identify irreversible steps.
- [ ] Canary/feature flags have owners, traffic caps, and state-transition rules.
- [ ] Controller operates with least privilege, policy verification, version locking, and auditing.
- [ ] Multi-signal guardrails, halt conditions, and cooldowns prevent rollback loops.
- [ ] Strategies exist for in-flight requests, payment idempotency, outbox, and replay.
- [ ] Runbook covers cases where automated rollback is unsafe.
- [ ] Drills have been executed with measured RTO/RPO and negative authorization checks.

### 17.2. During or After an Incident

- [ ] Scoped the release, customer impact, affected transactions, and trigger conditions.
- [ ] Verified evidence of artifact/schema/secret compatibility before rolling back.
- [ ] Monitored data integrity and access controls across the transition.
- [ ] Classified transactions needing reconciliation or compensation with owners and audit trails.
- [ ] Completed recovery per verified criteria, not deployment status alone.
- [ ] Post-incident review updated tests, policies, and runbooks.

## 18. Review Questions and Scenario Exercises

**Scenario A — "Rollback succeeded" but orders doubled.** A shipping service rolls back to v12 after v13 times out. Pre-timeout requests were already processed by the carrier, but v12 retries with new IDs. Identify the broken invariant and design a fix.

**Hint:** the invariant that one business request creates at most one shipping effect was violated. Use durable command IDs/idempotency keys, query carrier status before retrying, persist outcomes, deduplicate events, and reconcile already-dispatched orders.

**Scenario B — Schema already contracted.** Version N dropped a column that N−1 must read. Error alerts spike; on-call wants to undo the deployment immediately.

**Hint:** artifact N−1 is incompatible with the current schema. Freeze rollout, mitigate impact via feature flag or safe degraded mode, then roll forward a compatible fix or restore schema per a tested plan. Never automatically run a data-destructive down migration.

**Scenario C — Manipulated telemetry.** A service token with metric-write permission leaks. An attacker emits error metrics to trigger rollback to a version with an older vulnerability.

**Hint:** separate signal-writing permissions from deployment control; require multiple independent measurement sources; verify known-good security baselines, artifact provenance, cooldowns, and approvals for high-risk actions. Revoke the leaked token and review telemetry integrity.

**Scenario D — Impact of key rotation.** The new version rotated keys because an old key leaked. Rolling back to the previous version requires the old key to process tokens.

**Hint:** never reuse a compromised key. Pick a version compatible with the new token verification mechanism, roll forward a patch, or require re-authentication per policy. Preserve revocation state and log revocation events.

**Discussion question:** If RTO is very tight but rollback requires irreversible data mutations, should it be automated? Why or why not? Propose a temporary serving mode that still respects integrity and access control.

## 19. Conclusion

Safe rollback design begins **before release**: maintaining immutable target versions, understanding which state layers can revert, guaranteeing compatibility, documenting invariants, and preparing authorized operational paths. During an incident, rollback must bound impact, avoid reopening vulnerabilities, avoid dropping new transactions, and verify service recovery with evidence. When data or business side effects cannot be reversed, the system must **roll forward, reconcile, and compensate** through audited workflows.

A system with strong recovery capability does not merely revert quickly; it knows **when not to revert**, provides safe states in which to pause, and gathers sufficient evidence to resume operations reliably.
