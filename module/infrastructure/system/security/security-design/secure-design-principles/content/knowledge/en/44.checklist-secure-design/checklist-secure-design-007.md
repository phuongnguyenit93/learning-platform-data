# Resilience, Audit, and Observability Checklist

> **Chapter:** Checklist secure design  
> **Module:** SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES  
> **Focus:** Apply least privilege, secure defaults, defense in depth, and fail-secure error handling; identify trust boundaries, reduce attack surfaces, and evaluate architectural decisions before implementation.

## 1. Why must resilience, audit, and observability be reviewed together?

A system may protect normal access paths well yet lose security when a dependency stops responding, when a message is reprocessed, when a data copy is restored, or when support staff exercise elevated privileges. Sometimes an API returns the right error code while the database already mutated state; other times a system logs massively yet cannot determine **who** granted a permission, **under which policy**, and **whether unauthorized side effects occurred**.

Three closely related yet distinct capabilities:

- **Resilience:** maintaining or recovering essential functions when components fail, load spikes, networks flap, or operations repeat, while **preserving security invariants**.
- **Audit:** providing trustworthy evidence of actions, identities, decisions, permission changes, and outcomes; supporting accountability, investigations, and reconciliation.
- **Observability:** enabling inference of internal state from metrics, logs, traces, events, and active checks; catching errors or anomalies early enough to act.

**Core lesson:** a service “still returning 200” is not necessarily resilient, dense logs are not necessarily useful audits, and pretty dashboards are not necessarily good observability. **Invariants, controls, indicators, bounds, and test evidence** are required.

This lesson is a checklist for **pre-deployment design**, evaluating architectural changes, and post-deployment acceptance; it does not replace independent audits or subsequent Content QA.

### Learning objectives

After this lesson, learners can:

1. Write resilience and security invariants for critical operations.
2. Design timeouts, retries, backoff, idempotency, bulkheads, rate limits, and graceful degradation without introducing bypasses.
3. Define RTO/RPO, backup/restore plans, partial-failure handling, and inter-service dependencies.
4. Build an audit event matrix capturing subject, action, target, outcome, and policy source.
5. Design useful logs/metrics/traces without capturing tokens, secrets, or excess sensitive data.
6. Tie alerts to recovery actions, privilege limits, and accountable owners.
7. Use negative tests, fault injection, and recovery drills to verify designs.
8. Issue grounded `PASS`, `FAIL`, or `NEEDS_EVIDENCE` decisions before release.

## 2. Scope and applicability boundaries

Resilience, audit, and observability must cover **every path reaching critical assets or side effects**, not just synchronous HTTP requests.

| Domain | Examples | Failure modes to examine |
|---|---|---|
| Client → Gateway | Login, course activation, reading docs | Timeouts, retries, invalid tokens, rate limits |
| Gateway → Service | Identity propagation, resource permissions | Service bypasses gateway, PDP unavailable |
| Service → Database | Recording enrollments, updating grades | Deadlocks, exhausted connection pools, commit-unknown |
| Service → Broker | Outbox and payment events | Publish failures, duplicate delivery, reordering |
| Consumer → Side effect | Sending emails, granting entitlements | Retry storms, duplicate events, poison messages |
| Service → Secret/KMS/IdP | Verifying signatures, fetching credentials | Unavailable keys, stale policies, failed rotations |
| Service → Object storage | Exports, signed URLs, backups | Partial uploads, wrong-tenant permissions, lost objects |
| Admin/Support → Control plane | Role edits, break-glass | Missing approvals, skipped audits |
| CI/CD → Runtime | Deploys, migrations, policy updates | Wrong artifacts, incompatible rollbacks |
| Monitoring → Response | Alerts, incident mitigation | Blind spots, alert fatigue, log pipeline down |
| Backup → Restore | Data preservation and recovery | Unreadable backups, lost keys, wrong-tenant restores |

Clearly record **the reviewed scope**: environment, build version, deployment regions, data types, trust boundaries, dependencies, and periodic jobs. Never claim “the entire system is resilient” after testing only one API in staging.

## 3. Distinguishing security invariants, SLOs, RTO, and RPO

These concepts complement one another and cannot substitute for each other.

| Component | Question | Example |
|---|---|---|
| **Security invariant** | What must absolutely never occur under the chosen model? | Never activate paid enrollment without verified payment/valid exception |
| **Availability SLO** | Desired success rate/latency over a measurement window? | Rate of valid requests succeeding per policy |
| **Latency SLO** | What percentage of requests must respond below a threshold? | p95 latency of enrollment queries |
| **RTO** | Maximum tolerable time to restore service after disruption? | Time to restore enrollment capabilities |
| **RPO** | Acceptable data-loss window in time during an incident? | Maximum acceptable data divergence after failover |
| **Recovery integrity** | Post-restore, do data and permissions remain accurate and consistent? | Do not resurrect revoked admin permissions against policy |
| **Audit assurance** | Can we prove who did what, when, and with what outcome? | Grant decisions record actor, approver, policy version |
| **Detection objective** | How long until critical incidents are detected? | Time from authz failure onset to actionable alert |

**RTO/RPO do not automatically describe security.** A backup restored rapidly that skips tenant rules or resurrects revoked credentials still violates invariants. Conversely, denying a sensitive operation while PDP fails may impact availability while preserving safety.

### Criteria-setting checklist

- [ ] Classified features: critical, important, noncritical by business/security impact.
- [ ] Every sensitive feature has specific invariants rather than generic “always secure” phrases.
- [ ] RTO/RPO are stated by **data type** and **function**, not assumed uniform across services.
- [ ] Specific SLIs/SLOs define valid requests, client errors, and server errors.
- [ ] Acceptable data loss and integrity post-failover and backup/restore are defined.
- [ ] Accountable owners approve residual risks and release-stop thresholds.

## 4. Running case study: granting course access after payment

The LearningHub system serves tenants `school-a` and `school-b`. When a payment provider emits a payment confirmation webhook, `payment-adapter` verifies the signature and records an event. `enrollment-consumer` reconciles the order and activates the enrollment in PostgreSQL; `notification-worker` sends a confirmation email.

```mermaid
flowchart LR
  U["Student"] -->|HTTPS| A["Enrollment API"]
  P["Payment provider"] -->|Signed webhook| W["Webhook adapter"]
  W --> Q[("Message broker")]
  Q --> C["Enrollment consumer"]
  C -->|Verified payment state| S["Payment service"]
  C -->|Atomic update| D[("Enrollment DB")]
  D --> O[("Outbox")]
  O --> N["Notification worker"]
  A --> D
  I["IdP / PDP"] -.-> A
  I -.-> C
  M["Secret manager / KMS"] -.-> W
  T["Metrics / traces / audit"] -.-> A
  T -.-> W
  T -.-> C
```

**Cases to verify:**

1. Webhook re-sent after a timeout.
2. Broker delivers the same message twice or out of order.
3. Consumer crashes after DB commit but before ACK.
4. Payment service times out; settled payment cannot yet be verified.
5. PDP is unavailable when an actor requests a transcript export.
6. Database failover drops an in-flight transaction connection.
7. Old secret version is revoked mid-rotation.
8. One tenant floods jobs, congesting the shared worker pool.
9. Slow audit pipeline prevents sensitive workflows from recording trails.
10. Support uses break-glass to fix an enrollment; requires approval, scope, and audit.
11. Backup restored out of sync with external system events/side effects.
12. Upstream logs contain tokens or sensitive payment info.

Sample invariant: **no paid enrollment activates without a verified payment matching order/tenant/student or an approved free exception; a single business command never creates duplicate grants and business events outside contract.**

## 5. Assessment profile template for each critical flow

Before walking the detailed checklist, create a minimum profile:

```yaml
flow_id: enrollment.activate
owner: Enrollment team
data_classification: restricted
entrypoints:
  - signed_payment_webhook
  - authorized_admin_exception
side_effects:
  - enrollment_status_update
  - durable_outbox_event
security_invariants:
  - verified_payment_or_approved_exception
  - tenant_and_resource_authorization
  - no_duplicate_entitlement
dependencies:
  - payment_state
  - policy_decision
  - enrollment_database
  - message_broker
recovery_targets:
  rto: "approved-by-service-owner"
  rpo: "approved-by-data-owner"
audit_events:
  - enrollment_activation_decided
  - entitlement_changed
tests:
  - duplicate_delivery
  - pdp_timeout
  - database_commit_unknown
  - cross_tenant_attempt
status: needs_evidence
```

This is **illustrative sample data**, not deployment config or lesson YAML metadata. Target numbers must be approved by the organization per concrete need; never fabricate RTO/RPO numbers for real systems.

A strong profile traces **risk** → **invariant** → **control** → **test** → **evidence** → **owner**.

## 6. Resilience checklist: controlling dependencies and timeouts

Timeouts bound how long a failing dependency holds resources. However, a timeout does not prove an operation failed: an external service may have committed before the response dropped.

### Design questions

- Does every network call have appropriate connect/read/total timeouts?
- Are timeouts budgeted within an **end-to-end deadline**, or does each hop wait too long on its own?
- After a timeout, does the system distinguish **denied**, **unresponsive**, and **unknown outcome**?
- Do concurrency limits and connection pools prevent exhaustion?
- When dependencies disconnect, can any safe path run from already verified data?
- Do retries overload recovering dependencies?
- Do circular dependencies make services A/B deadlock or amplify errors?

### Acceptance checklist

- [ ] Timeouts and deadlines exist for HTTP/RPC, databases, queues, secrets/KMS, and external I/O.
- [ ] Total deadlines do not exceed UX/infrastructure targets uncontrollably.
- [ ] Timeouts are never interpreted as `ALLOW` or “paid.”
- [ ] Retry budgets and backoff exist; never retry infinitely inside synchronous requests.
- [ ] Pool/concurrency controls prevent stuck threads or connections from blocking all users.
- [ ] Pending states/operation IDs or idempotency exist to handle commit-unknown.
- [ ] Tests cover slow dependencies, dropped connections, and invalid responses.
- [ ] Metrics track timeout counts, latency, retries, queue depth, and downstream errors.

## 7. Retries, backoff, and idempotency checklist

Retries handle transient faults, yet can also cause duplicate side effects or retry storms.

| Retry pattern | Risk | Safe condition |
|---|---|---|
| Read-only GET | Usually easier to retry | Truly side-effect-free, bounded backoff |
| POST creating enrollment | Can create duplicate records/events | Idempotency key and unique business constraint |
| Payment/refund | Can cause repeat financial impact | Provider idempotency contract and reconciliation |
| Message consumer | Can receive events more than once | Dedupe/inbox, transactions, controlled ACK |
| Secret/KMS operation | Can exceed quotas or use wrong key version | Bounded retries, verified identity/key purpose |
| Admin changes | Can repeat privilege escalation | Operation ID, approval/evidence binding, conflict handling |

### Checklist

- [ ] Listed which operations are safe to retry vs strictly require idempotency.
- [ ] Retries apply only to classified transient errors, never blindly on all `4xx`.
- [ ] Use exponential backoff with jitter, bounded attempts, and bounded total duration.
- [ ] Multi-layer retries (client, gateway, service, SDK) do not multiply total attempts uncontrollably.
- [ ] Idempotency keys bind to tenant/principal/operation and request digest per contract.
- [ ] Same key with differing payloads triggers conflict handling rather than creating a new operation.
- [ ] Business invariants hold even if attackers send **different keys** for the same order.
- [ ] Retries after commit-unknown can query prior results or operation statuses.
- [ ] Event retries/DLQs produce no duplicate side effects or notifications against contract.

**API idempotency does not guarantee the entire workflow is idempotent.** A DB update succeeding while downstream email/webhook calls repeat can still cause duplicate consequences. Design per side effect.

## 8. Transactions, outboxes, and partial failure checklist

A multi-system workflow does not become an atomic transaction merely because code sits in one function.

### Anti-pattern

```typescript
// Contraindicated if outcomes must remain consistent:
await db.activateEnrollment(enrollmentId);
await broker.publish("enrollment.activated", { enrollmentId });
return { ok: true };
```

If the DB commits while the broker fails, course access changed while the event vanished. If the client retries after a lost response, the event may fire twice.

### Recommended design

```mermaid
sequenceDiagram
  participant C as Client/Consumer
  participant A as Enrollment Service
  participant D as Database
  participant W as Outbox Worker
  participant Q as Broker
  C->>A: Command + idempotency context
  A->>A: Authenticate + authorize + verify business state
  A->>D: Transaction: state + idempotency + outbox
  D-->>A: Commit OK
  A-->>C: Result / operation ID
  W->>D: Read pending outbox
  W->>Q: Publish
  Q-->>W: ACK
  W->>D: Mark event sent
```

**Do not promise exactly-once delivery on a broker if infrastructure provides no such contract.** Outboxes typically give **at-least-once** delivery; consumers must deduplicate or execute idempotently.

### Checklist

- [ ] Critical side effects enumerated: DB, broker, email, payment, object storage, cache.
- [ ] Changes requiring atomicity live inside a transaction or equivalent consistency boundary.
- [ ] Outbox/inbox state and business state share a durable link.
- [ ] Crashes tested before commit, after commit/before response, and after publish/before ACK.
- [ ] Consumers handle duplicates, out-of-order events, and poison messages per state machine.
- [ ] Retry limits, DLQs, requeue conditions, and owners for failed messages exist.
- [ ] Never delete audits or business state merely to “retry cleanly.”
- [ ] Reconciliation covers DB, external providers, and downstream events.
- [ ] Real data state is inspected post-fault, not just asserting HTTP `500`/`503`.

## 9. Circuit breakers, bulkheads, and backpressure checklist

These controls focus on **limiting fault propagation** and isolating resources. They do not themselves provide authentication or authorization.

| Control | Purpose | Common mistake |
|---|---|---|
| Circuit breaker | Stop calling failing dependencies per threshold, probe recovery safely | Opening circuit and skipping permission verification |
| Bulkhead | Separate pools/concurrency by task group/tenant | Sharing downstream pools so congestion still spreads |
| Rate limit | Cap request rates per caller/tenant | Limiting only one ingress while batches/queues remain unbounded |
| Backpressure | Stop accepting work when downstreams fall behind | Pushing work into unbounded queues |
| Load shedding | Drop low-priority tasks to protect the system | Dropping security checks or mandatory audit tasks |
| Queue quotas | Bound message counts/sizes per producer/tenant | Poison/retry storms filling DLQs or worker pools |

### Checklist

- [ ] CPU, memory, connection, and worker concurrency budgets exist for critical paths.
- [ ] Untrusted load sources have per-actor/tenant quotas where feasible.
- [ ] Circuit breakers define states, thresholds, open durations, and recovery probes.
- [ ] When circuits open, sensitive operations receive temporary errors—**never auto-`ALLOW`**.
- [ ] Backpressure returns proper retry hints without creating infinite queues.
- [ ] Heavy workloads do not starve other tenants past isolation targets.
- [ ] Tested bounded load spikes measuring p95/p99, error rates, and queue lag.
- [ ] SLOs, error budgets, and priority policies do not conflict with security invariants.

## 10. Graceful degradation and fail securely checklist

**Graceful degradation** is valid only when remaining active features are **still authorized to operate** using existing evidence.

| Dependency failure | Must not do | Threat-model-compliant approach |
|---|---|---|
| IdP or verifier | Accept arbitrary tokens | Reject unverified identities; use trusted unexpired keys/claims per policy |
| PDP/authorization | `catch { return true }` | Create no new `ALLOW`s; may use valid cached decisions with exact context/TTL |
| Payment service | Treat timeout as paid | Keep pending/retry/reconcile; grant no entitlement |
| KMS/signature verifier | Skip webhook verification | Reject or quarantine unverified messages |
| Database | Fall back to admin credentials | Reject or retry using the same approved privilege |
| Audit pipeline | Skip mandatory audit logging | Persist durably via transaction/outbox or halt per policy |
| Cache | Return stale private data without permission checks | Serve only verified unexpired data within scope |
| Rate limiter | Switch to unlimited | Bounded fallback or temporarily narrow risky actions |
| Reporting | Export all data when filter service fails | Reject/hold pending; never drop tenant scope |

### Checklist

- [ ] Each dependency defines a failure table: `TIMEOUT`, `UNAVAILABLE`, `INVALID`, `STALE`, `DENY`.
- [ ] Distinguish **`DENY`** from **unable to decide**; never turn unknown into `ALLOW`.
- [ ] Defined which public/non-sensitive parts may serve from caches.
- [ ] Cached `ALLOW` decisions bind principal, action, resource, tenant, policy version, and TTL.
- [ ] Permission/key revocations reflect within defined time bounds.
- [ ] Degraded mode never drops tenant isolation, signature validation, or approvals.
- [ ] UI returns helpful error codes and recovery paths without exposing secrets/PII.
- [ ] Fault injection proves zero unauthorized side effects.

## 11. Backup, restore, and disaster recovery checklist

Backups and failovers are part of security design because data copies and recovery privileges can become new access paths.

### Key questions

- Which data must recover per RPO: transactions, entitlement state, policies, audits, outboxes?
- Are backups stored in a separate region/failure domain?
- Can anyone with backup read access read all tenants?
- Are backup decryption keys issued and preserved independently enough to restore?
- Can backups **actually restore**, or do jobs merely report success?
- Post-restore, can payments, idempotency, outboxes, and permission states reconcile?
- If old snapshots hold revoked users/credentials/roles, what are the permission recovery rules?
- How are events already sent to external systems handled when the DB restores to an earlier state?

### Checklist

- [ ] RTO/RPO defined by data type and scenarios: region loss, DB loss, logical corruption.
- [ ] Backups encrypted properly, with separate read/restore rights, audit, and retention.
- [ ] Backup roles differ from runtime roles; runtimes cannot delete backups.
- [ ] Periodic restore tests run in isolated environments, not merely checking file existence.
- [ ] Decryption keys, key rotations, and trust roots are included in DR plans.
- [ ] Restores never reopen revoked secrets or corrupt tenant permissions.
- [ ] Reconciliation plans exist with payment providers, event brokers, and external services.
- [ ] Verified cross-region/cross-environment restore guards preventing prod/staging mixups.
- [ ] Malicious-risk plans handle tampered backups or old snapshots holding bugs/invalid data.
- [ ] Exercise coordinators and empirical recovery time/scope evidence exist.

**A successful backup does not prove a successful restore.** Run real drills against RTO/RPO, verifying integrity and post-restore access permissions.

## 12. Audit checklist: which events are mandatory?

Audits answer **who executed or requested a security/business-significant action, on what decision, and with what outcome**. Not every debug log is an audit event.

### Sample audit event matrix

| Event | When to record | Required fields |
|---|---|---|
| Login success/failure | Identity verifier concludes | Principal/session ref, result, timestamp |
| MFA or recovery changes | Before/after sensitive action | Actor, target, proof/approval ref, outcome |
| Role grant/revocation | Every permission change | Actor, target, role, tenant, policy version, outcome |
| Sensitive data access | Per audit/data-classification policy | Actor, resource class, action, decision |
| Secret read/write or KMS op | Per secret manager audit scope | Workload identity, key ref, operation, result |
| Enrollment activation | On decision and on commit | Actor/producer, tenant, order ref, operation ID |
| Refund or payment status edit | Per approved workflow | Initiator, approver, operation, result |
| Admin break-glass | Before/after elevation and on expiry | Reason, scope, approver, TTL, revocation |
| Policy/IAM/config change | Every security-condition update | Who, what, before/after ref, version |
| Deploy and DB migration | Every deployment | Artifact digest, pipeline identity, approval, environment |
| Export or backup/restore | Before/after sensitive data jobs | Actor, data class, scope, result location ref |
| Failed/replayed message | When investigatively meaningful | Producer, event ID, consumer, decision, operation ID |

Audit event scopes must reflect risk, regulatory rules, and investigative needs rather than blindly recording every request. Repeated `DENY` events may warrant aggregation/alerting while preserving critical evidence per policy.

### Checklist

- [ ] Required event catalog exists with owners, criticality, and retention periods.
- [ ] Authn/authz decisions, role edits, secret access, and policy changes are covered.
- [ ] Worker, batch, webhook, admin, and direct data-export paths are not missed.
- [ ] High-risk **denied** actions emit events too, not only successful actions.
- [ ] Audits distinguish **accepted** requests from **committed** side effects.
- [ ] Audit reliability/durability levels defined for critical operations.
- [ ] Evidence retrieval, viewing permissions, and integrity verification procedures exist.
- [ ] Events omit live credentials, plaintext secrets, or excess private data.

## 13. Audit schema and trusted identity checklist

An audit event is useful when fields are consistently defined, synchronized with real events, and reject caller-asserted values.

```json
{
  "eventId": "evt_test_001",
  "eventType": "entitlement.activated",
  "occurredAt": "2026-01-01T10:00:00Z",
  "recordedAt": "2026-01-01T10:00:01Z",
  "actor": {
    "type": "workload",
    "id": "enrollment-consumer-prod"
  },
  "onBehalfOf": {
    "type": "user",
    "id": "student-a-test"
  },
  "tenantId": "school-a-test",
  "action": "enrollment.activate",
  "resource": {
    "type": "enrollment",
    "id": "enroll-a-test-42"
  },
  "decision": "ALLOW",
  "decisionSource": "policy-v17",
  "outcome": "COMMITTED",
  "operationId": "op_test_42",
  "correlationId": "req_test_42",
  "reasonCode": "VERIFIED_PAYMENT",
  "schemaVersion": 1
}
```

All IDs above are **synthetic data**. Production designs must specify standardization of actors, delegation, timestamps, data classifications, outcome variants, and audited targets. Never attach `onBehalfOf` to every workload by default: autonomous system jobs do not necessarily act on a user’s behalf.

### Mandatory distinctions

- **Actor:** verified principal actually invoking/acting.
- **Subject/target:** person/resource acted upon, not necessarily the actor.
- **Workload identity** differs from **end-user identity** and **approved delegation**.
- **Decision:** `ALLOW`, `DENY`, `UNAVAILABLE`, `NOT_APPLICABLE` per policy.
- **Outcome:** `ATTEMPTED`, `REJECTED`, `COMMITTED`, `FAILED`, `UNKNOWN`; semantics must be clear.
- **Event time** vs **recording time**: can differ under network or queue delays.
- **Correlation ID:** links event chains; never a token proving permission.
- **Policy version:** explains why a decision was made at that point in time.
- **Reason code:** stable for querying/alerting, not raw exception strings.

### Checklist

- [ ] Event IDs/operation IDs prevent duplicate logging and support reconciliation.
- [ ] Principal/tenant come from trusted authentication contexts, never client-set headers.
- [ ] Audits distinguish requester, approver, executing workload, and affected target.
- [ ] Timestamps carry explicit timezones, synchronized clocks, and clock-skew handling.
- [ ] Schema versioning and reader compatibility exist when deploying new versions.
- [ ] Events record real outcomes/commits; never equate `200` with business success.
- [ ] Encryption/sanitization conventions and PII field limits exist.
- [ ] Log/audit consumers do not treat arrival order as absolute order if brokers give no guarantee.

## 14. Audit integrity, durability, and tamper resistance checklist

Audit events can be lost or altered if stored in tables where app owners hold `DELETE`, or sent “fire-and-forget” without failure handling.

### Combinable approaches

- **Transactional audit/outbox** for mandatory business mutations so state and audit commit together.
- **Append-only semantics** at the write layer, with minimal principals able to edit/delete.
- **Trust-domain separation** of the audit system from monitored workloads.
- **Retention/WORM/immutable storage** per approved policy levels.
- **Hash chaining or signatures/MACs** to detect tampering when the threat model demands; manage keys and checkpoints outside the monitored domain.
- **Reconciliation** across business state, audit events, outboxes, and external sources.
- **Access reviews and dual control** for retention deletion/modification operations.

Never claim “logs cannot be altered” merely because an append-only API is used. Storage/cloud admins may still hold edit/delete rights; explicitly model attackers, trust domains, and detection capabilities.

### Checklist

- [ ] Defined which event types require durable audits prior to/simultaneous with side effects.
- [ ] Audit write rights separated from read and retention-admin rights.
- [ ] Runtime accounts cannot delete or alter committed audits outside policy.
- [ ] Failing/slow log pipelines do not silently drop critical events.
- [ ] Detect event ID gaps, missing batches, sequence gaps, or reconciliation mismatches.
- [ ] Tamper-detection mechanisms, if used, have managed trust roots/keys and tests.
- [ ] Retention and deletion policies balance data obligations and authorized retrieval.
- [ ] Tested simulated attackers holding runtime service privileges but not audit admin rights.

## 15. Privacy and data minimization in logs checklist

Audits and observability are not excuses to store all user data. Log data is frequently replicated to analytics platforms and viewed by more operators than source databases.

### Must not be logged

- `Authorization`, bearer tokens, refresh tokens, session cookies, passwords, OTPs.
- Private keys, KMS plaintexts, webhook HMAC secrets, database passwords.
- Raw request/response bodies containing student profiles, grades, courseware content, or payment info.
- URLs holding signed tokens and sensitive query strings; connection strings containing credentials.
- Stack traces or error objects containing configurations/secrets.
- Headers/metadata replayable to bypass authn or infer out-of-scope tenant data.

### Safe practices

- Pick an **allowlist of required fields** rather than logging whole requests hoping redaction catches everything.
- Use internal/opaque reference IDs or pseudonymization where useful, with governed lookup rules.
- Restrict log viewing access and retention periods by data classification.
- Support retention/deletion requests properly while still meeting audit obligations per policy.
- Inspect logs/traces emitted by third-party SDKs, APMs, crash reporters, and edge proxies.
- For metric labels, avoid user IDs, emails, raw URLs, or high-cardinality/sensitive values.
- Define rules for sharing logs in tickets, chats, or with partners to avoid secondary leaks.

### Checklist

- [ ] Data classification applied to audits/logs/traces and their stores.
- [ ] Redaction tested using **synthetic canaries**, never production secrets.
- [ ] Error responses never reflect raw exceptions or internal stack traces.
- [ ] Out-of-scope tenant data never enters logs readable by another tenant.
- [ ] Retention policies and role-based access controls exist.
- [ ] No debug modes auto-dumping full bodies/headers during incidents.
- [ ] Mitigations reduce leakage in source maps, support attachments, and exported reports.

## 16. Observability checklist: what do metrics, logs, and traces answer?

The core signals play different roles:

| Signal | Answers well | Limitations |
|---|---|---|
| **Metrics** | Frequency, error rates, latency, resources, and trends | Lacks per-transaction context |
| **Logs** | Specific events, causes, and states | Can drop, duplicate, be altered, or hold sensitive data |
| **Distributed traces** | Which hops a request/event crossed, where latency sat | Does not prove authorization or committed side effects |
| **Audit events** | Who/what actually decided and mutated permissions/data | Requires trust, durability, and semantics binding |
| **Synthetic checks** | Do chosen `ALLOW`/`DENY` paths work in monitored environments? | Covers only probed paths |
| **Reconciliation jobs** | Is business state consistent across systems? | Detects late; does not replace pre-commit controls |

A trace showing `POST /activate` traversing an API does not prove valid payment; attach verified decisions and committed outcomes. An `ALLOW` audit event does not prove the DB updated; distinguish decisions from side effects.

### Checklist

- [ ] Each critical flow has SLIs for latency, errors, availability, queue lag, and business outcomes.
- [ ] Each failure mode has signals distinguishing config, permission, dependency, data integrity, and overload errors.
- [ ] Correlation IDs/tracing span HTTP, RPC, queues, and workers using trusted context.
- [ ] Traces/logs contain no tokens, raw PII, signed URLs, or secrets.
- [ ] Independent audit events cover permission edits, exports, break-glass, and sensitive operations.
- [ ] Dashboards reflect **actual outcomes**, not just HTTP statuses.
- [ ] Synthetic checks cover critical functions and negative authz paths.
- [ ] Signals have owners and are reproducible/investigatable when alerts fire.

## 17. SLIs and user-journey metrics checklist

Measure at both infrastructure and business layers so healthy servers do not mask users unable to finish tasks.

| Metric group | Examples | Investigative action |
|---|---|---|
| Request availability | Share of valid requests completing per contract | Separate server faults from policy-correct `4xx` |
| Latency | p50/p95/p99 by normalized route | Inspect slow downstreams, contention, retries |
| Error rate | `5xx`, timeouts, open circuit breakers | Triage dependency vs code defects |
| Dependency health | DB pools, PDP latency, KMS errors | Engage owners and recovery bounds |
| Queue health | Oldest message age, backlog, DLQ | Inspect poison messages, starvation |
| Business correctness | Entitlements activated with verified payments | Spot invariant-violating grants |
| Idempotency | Duplicate events, conflict keys, dedupe outcomes | Catch retry-induced double writes |
| Authorization | `DENY` by reason category, policy unavailable | Distinguish attacks from broken integrations |
| Tenant fairness | Latency/errors by appropriate tenant tier | Catch noisy neighbors |
| Audit pipeline | Ingestion lag, missing event windows, storage errors | Evidence loss or collector incidents |
| Secret lifecycle | Expiry/rotation failures, invalid credential attempts | Prevent deploy outages and stale credentials |
| DR readiness | Last verified restore, backup health | Assess real recoverability |

**Beware metric cardinality:** avoid stuffing user IDs, tokens, full ID-bearing paths, or raw tenant IDs into every label. Use tenant tiers, route templates, and aggregates; authorized drill-down queries handle granular investigation.

### Checklist

- [ ] Metrics define numerator/denominator and measurement windows.
- [ ] Policy-correct `403`s are not mechanically counted as server availability errors.
- [ ] SLOs tie to business journeys, not just status codes.
- [ ] Tiered targets match risk rather than applying one threshold across the entire API.
- [ ] Metrics are collected at points able to prove critical outcomes and latencies.
- [ ] Cardinality, retention, data governance, and costs are controlled.
- [ ] Alerts include runbooks, owners, and empirically tested thresholds.

## 18. Distributed tracing across boundaries checklist

A chain `Gateway → API → Broker → Consumer → DB` must remain traceable while blocking context spoofing.

### Useful trace fields

- Trace ID / Span ID (non-guessable per role, yet **never used as tokens**).
- Service name, normalized operation, environment, and version.
- Status and duration of dependency calls.
- Selected **verified** security context attributes permitted for storage.
- Operation ID, event ID, and idempotency outcome.
- Policy decision category/version as safe metadata.
- Never dump raw headers/claims or request bodies automatically.

### Context-propagation risks

Clients can send trace headers. Ingress should normalize or verify per policy; client-sent trace IDs never prove identity, tenant, or permissions. Trace propagation is a **diagnostic correlation capability**, not an authorization mechanism.

### Checklist

- [ ] Traces link synchronous requests to messages/events via governed correlation.
- [ ] Handles retries, fan-out, fan-in, and multiple message deliveries.
- [ ] Distinguishes spans calling upstream from spans committing side effects.
- [ ] Records dependency latencies/causes without exposing stacks or secrets publicly.
- [ ] Sampling rates do not drop all traces of mandatory security-critical audited events.
- [ ] Process exists to locate audit events by operation ID when traces are sampled out.
- [ ] Tracing data has permissions/retention matching its actual sensitivity.

## 19. Alerting and incident response checklist

Metrics do not drive recovery without owners, meaningful thresholds, escalation paths, and safe mitigations.

### Key alerts

| Alert | Why critical | First action |
|---|---|---|
| Rapid spike in `PDP unavailable` | Risk of authorization bypass or outage | Confirm fail-secure; restrict permission edits |
| Secret rotation nearing expiry/failing | Apps may disconnect or use stale keys | Check scopes/expiries; canary new credentials |
| Growing DLQ/backlog | Side effects delayed or messages failing repeatedly | Check poison messages, retry budgets |
| Audit ingestion lag/missing window | Loses investigative ability and change proof | Check event durability and loss scope |
| Unexpected role grants | Privilege escalation/drift | Diff against approved policy; consider revocation |
| Cross-tenant access anomaly | Possible BOLA or mapping bug | Isolate, reconcile data, preserve evidence |
| DB failover and high lag | Commit-unknown/RPO risk | Inspect transactions and reconcile state |
| RTO/RPO rehearsal failure | Recoverability falls short of design | Fix runbooks, storage/key permissions |
| Error budget burn | Critical service degrading | Halt rollouts if needed; recover safely |
| Off-hours/out-of-scope admin break-glass | Privilege abuse risk | Verify approvals, monitor, and revoke |

### Checklist

- [ ] Alerts map to specific invariants/SLOs rather than arbitrary `CPU > threshold`.
- [ ] Owners/on-call, priorities, alert channels, and escalations exist.
- [ ] Runbooks explicitly state **what not to do** when mitigating, such as `allowAll`.
- [ ] Alert deduplication/rate limiting prevents alert storms.
- [ ] Alert delivery and escalation tested in controlled drills.
- [ ] Ability to isolate services/tenants or shed load without breaking authz.
- [ ] Incident evidence preserved safely without spreading credentials in chats/tickets.
- [ ] Post-incident postmortems assign action items, owners, and fix verification.

## 20. Protecting the observability and audit system itself checklist

Monitoring itself is a trust boundary: agents/collectors can read logs, env vars, and process metadata, shipping data to central platforms.

### Risks

- Agents holding broad host permissions, mounting whole filesystems, reading unneeded secrets.
- Staff from multiple teams reading all other tenants’ logs.
- Public telemetry endpoints letting attackers inject fake events, poisoning investigations.
- Failing collectors causing apps to retry infinitely or block event loops.
- Dashboard queries containing tokens or PII shared publicly.
- Overly long retention preserving previously leaked credentials.
- Alert webhook tokens/URLs committed or exposed in configurations.

### Checklist

- [ ] Agents/collectors use least privilege, bounded egress, and purpose-matched TLS.
- [ ] Telemetry ingestion enforces authentication/integrity when required by the threat model.
- [ ] Metric/log/trace/audit read rights separate by team, tenant, environment, and data classification.
- [ ] Alert targets and integration secrets follow proper lifecycles.
- [ ] Telemetry pipelines enforce buffering/quotas so target failures never crash applications.
- [ ] Untrusted callers cannot self-assert `actorId` inside trusted audit events.
- [ ] Reading/editing/deleting critical audit data is itself audited.
- [ ] Ability to detect and explain missing/sampled telemetry data.
- [ ] Deletion/retention policies handle accidentally logged sensitive data.

## 21. End-to-end testing: one allowed request, one denied request

Checklists must verify both **`ALLOW`** and **`DENY`**, including side effects.

### Test ALLOW

Student `student-a` with a valid payment under `school-a` gets enrollment activated exactly once.

Expectations:

- Verified payment matches tenant, order, amount, and state per contract.
- Consumer processes the event; DB commits entitlement and accurate outbox.
- API/worker need no broad credentials outside their mission.
- Audit records actor/producer, policy version, resource, and committed outcome.
- Traces/metrics show latency and real entitlement issuance.
- Zero tokens, secrets, or sensitive PII in logs.

### Test DENY

Tenant A user attempts modifying tenant B enrollment; or unauthorized producer emits forged events.

Expectations:

- Denied at the appropriate enforcement point.
- Zero unauthorized DB updates, outbox events, or download artifacts.
- Zero resource metadata or secrets leaked in responses.
- Security-relevant denial recorded in audits/metrics per policy.
- Traces identify entry path and denial control without storing sensitive details.

### Checklist

- [ ] Tests traverse real ingresses/workers rather than mocking `authorize()` alone.
- [ ] Denials tested for missing authn, missing authz, wrong tenant, and missing policy.
- [ ] Valid authn/authz tests still complete business operations.
- [ ] After error requests, reconcile database, broker, storage, and audit.
- [ ] Same operation ID traces across hops without leaking tokens.
- [ ] Security invariants checked even when a request returns `200` with a wrong outcome.

## 22. Fault-injection matrix for resilient security design

Execute in authorized test environments using synthetic data and identities, with load caps, stop conditions, and recovery mechanisms.

| Fault injection | Boundary | Resilience assertion | Security/audit assertion |
|---|---|---|---|
| PDP timeout | API → Authz | Returns reasonable transient error | No new `ALLOW` or unauthorized side effects |
| IdP/JWKS unavailable | API → Identity | Valid public services may continue per policy | Rejects unverified tokens |
| KMS timeout | Webhook → KMS | Quarantine/bounded retries | Never skips signature verification |
| Payment provider timeout | Consumer → Payment | Pending/reconciliation | Grants no unverified entitlement |
| DB deadlock | Service → DB | Bounded retries or clean error | No partial writes/duplicate grants |
| DB commit-unknown | Service → DB | Operation status/idempotency | Retries create no new side effects |
| Broker publish fail | DB/outbox → Broker | Visible outbox retry/lag | No lost or rule-violating events |
| Consumer crash post-commit | Broker → Consumer | Redelivery handled safely | Dedupe, accurate business state/audit |
| Duplicate/out-of-order events | Broker → Consumer | Stable state machine | No duplicate entitlements/refunds |
| Audit collector down | App → Audit | Buffer/outbox/halt per policy | No silent loss of mandatory audits |
| Stale cache | Cache → API | Revalidate/invalidate | Never returns revoked data past policy |
| Rate limiter down | Gateway → Redis | Load-limiting fallback | Never opens endpoint unlimited |
| Secret rotation failure | Runtime → Secret Store | Controlled recovery | Never falls back to admin credentials |
| Network partition | Service ↔ DB/Broker | Deadlines/circuit breakers | Never treats unknown as `ALLOW` |
| Backup restore from old snapshot | DR → Data plane | Meets RTO/RPO criteria | Reconciles revoked permissions/keys and side effects |
| One tenant spikes traffic | Tenant → Shared workers | Other tenants’ SLOs stay in bounds | Never drops quotas/authz under overload |

### Collecting results

For each test, save: test ID, build/policy version, fault point, timing, expected/actual outcome, before/after DB state, event counts, trace/audit references, limits, and owner. Never attach secrets or real data copies from other tenants.

**One passing run does not prove all failure modes.** Retest when dependency versions, IAM, queue semantics, or failover mechanisms change.

## 23. Pseudocode: fail-secure authz and audit outcomes

This example separates **permission decisions**, **indeterminate states**, and **committed side effects**. It is TypeScript pseudocode, not a complete production implementation.

```typescript
type Principal = { id: string; tenantId: string };
type Decision =
  | { kind: "ALLOW"; policyVersion: string }
  | { kind: "DENY"; policyVersion: string }
  | { kind: "UNAVAILABLE" };

async function activateEnrollment(
  actor: Principal,
  enrollmentId: string,
  operationId: string,
): Promise<{ operationId: string }> {
  const decision: Decision = await policy.canActivate(
    actor.id,
    actor.tenantId,
    enrollmentId,
  );

  if (decision.kind === "UNAVAILABLE") {
    await recordOperationalSignal({
      operationId, causeCode: "PDP_UNAVAILABLE",
    });
    throw new TemporaryUnavailable();
  }

  if (decision.kind === "DENY") {
    await recordDeniedAttempt({
      operationId,
      actorId: actor.id,
      action: "enrollment.activate",
      policyVersion: decision.policyVersion,
    });
    throw new Forbidden();
  }

  return db.transaction(async (tx) => {
    const resource = await tx.lockEnrollmentForTenant(
      enrollmentId, actor.tenantId
    );
    if (!resource) throw new NotFound();

    const settled = await tx.hasVerifiedPayment({
      orderId: resource.orderId,
      tenantId: resource.tenantId,
      studentId: resource.studentId,
    });
    if (!settled) throw new Conflict();

    // atomicIdempotentActivate must check request digest and
    // business invariants, even across different operationIds.
    const result = await tx.atomicIdempotentActivate({
      resource, actor, operationId,
    });

    await tx.insertAuditOutbox({
      eventType: "entitlement.activation.result",
      operationId,
      actorId: actor.id,
      tenantId: actor.tenantId,
      resourceId: resource.id,
      policyVersion: decision.policyVersion,
      outcome: result.outcome, // COMMITTED or ALREADY_COMPLETED
    });
    return { operationId: result.operationId };
  });
}
```

### Mandatory requirements when turning into production code

- `Principal` must be constructed from verified identity, never client headers/input.
- `recordDeniedAttempt` needs reliability/durability matching audit requirements; never log raw tokens.
- Failures writing mandatory audits must follow policy; never silently drop critical events to continue.
- Checking payment inside the transaction is valid only if reconciled payment data is trustworthy; direct RPCs with timeouts must handle indeterminate states.
- Policies can be revoked between decision and commit; define consistency models and verify at appropriate checkpoints.
- If the transaction rolls back, never record `COMMITTED` in audits; if DB commits and responses drop, use operation IDs to reconcile.
- `atomicIdempotentActivate` is an assumed contract: requires unique constraints, locking/versioning, and concurrency verification.

## 24. Pseudocode: auditing independent of raw logs

Audit events should be constructed from **verified fields**, rather than serializing entire requests or exceptions.

```typescript
type AuditOutcome =
  | "ATTEMPTED"
  | "REJECTED"
  | "COMMITTED"
  | "FAILED"
  | "UNKNOWN";

type AuditEvent = {
  eventId: string;
  eventType: string;
  occurredAt: string;
  actorId: string;
  tenantId: string;
  action: string;
  resourceType: string;
  resourceRef: string;
  policyVersion: string | null;
  outcome: AuditOutcome;
  operationId: string;
  reasonCode: string;
};

function buildAuditEvent(
  trusted: {
    actorId: string;
    tenantId: string;
    operationId: string;
    resourceId: string;
    policyVersion: string | null;
    outcome: AuditOutcome;
    reasonCode: string;
  },
): AuditEvent {
  return {
    eventId: newSafeEventId(),
    eventType: "enrollment.activation",
    occurredAt: new Date().toISOString(),
    actorId: trusted.actorId,
    tenantId: trusted.tenantId,
    action: "enrollment.activate",
    resourceType: "enrollment",
    resourceRef: trusted.resourceId,
    policyVersion: trusted.policyVersion,
    outcome: trusted.outcome,
    operationId: trusted.operationId,
    reasonCode: trusted.reasonCode,
  };
}
```

This sample function does not guarantee `trusted` came from a reliable source; callers must pass data from authentication/authorization services, not request bodies. `newSafeEventId` represents a generator with adequate collision resistance; schemas and PII levels must follow actual policy.

**Never use audit events as “permission grants” for other parties** unless separate authenticity/integrity controls are designed. Audits provide evidence; business commands need trusted channels and independent verification.

## 25. Designing a runbook for a critical alert

A useful alert must guide concrete actions without breaking security invariants.

### Example: sudden spike in `PDP_UNAVAILABLE`

1. **Verify symptoms:** timeout rates, deployed versions, impacted critical paths, status codes, and policy cache behavior.
2. **Security check:** confirm no `allowAll` branch or expired `ALLOW` cache is being used.
3. **Containment:** pause new rollouts if caused by a recent change; restrict sensitive operations per policy.
4. **Recovery:** restore the policy service, check network/TLS/trust roots and dependency budgets.
5. **Reconciliation:** inspect commands issued during the incident, DB states, outboxes, and audits.
6. **Re-verify:** run positive/negative authz tests and fault tests at the risky boundary.
7. **Document:** timeline, root cause, residual risks, owner, and preventive measures.

**Forbidden actions:** never let all requests pass just because users report errors; never copy tokens/sensitive configs into tickets; never grant admin credentials to runtimes as a “quick fix.”

### Runbook checklist

- [ ] Specific triggers and severity levels exist.
- [ ] Criteria exist to verify impact scope and investigative evidence.
- [ ] Approved, rollback-safe mitigation paths exist.
- [ ] Contact paths exist for IdP/PDP/DB/secret manager owners.
- [ ] Post-recovery checks and side-effect reconciliation steps exist.
- [ ] Post-incident follow-ups add regression tests and audit checks.

## 26. Anti-“security theatre” observability checklist

These signs indicate monitoring is disconnected from security decisions:

1. Dashboards show only CPU/RAM with no count of wrongly activated entitlements.
2. Logs record `userId` from request bodies rather than verified principals.
3. Every request carries a `traceId` yet cannot link to outboxes/events and DB outcomes.
4. Reports claim “full audit” while collectors routinely drop data without alerting.
5. Audit events say `ALLOW` without showing whether side effects committed.
6. Rising `403` metrics trigger availability incidents without checking if attacks are being blocked.
7. KMS errors log verbosely while webhook verifiers skip signatures.
8. All tenants share one quota; one noisy tenant starves everyone else.
9. Backups run daily yet are never restore-tested or reconciled.
10. Alerts fire continuously with no authorized responders or recovery runbooks.
11. Tokens/secrets print to logs because “only internal operators view them.”
12. `PASS` conclusions rely solely on config files without verifying runtime IAM/NetworkPolicies.

### How to fix

Start from **dangerous actions to prevent**, design signals/evidence capable of distinguishing states, require negative tests, and assign owners. For every chart, ask: “When this metric moves, what will we do and how do we avoid breaking invariants?”

## 27. Acceptance criteria in design reviews

A checklist works only when conclusion rules are clear.

### PASS

Only when:

- Critical invariants and trust boundaries are enumerated.
- Each critical control has an owner, failure mode, and tests.
- Positive tests prove legitimate functions work within target scopes.
- Negative/fault tests prove no permissions or side effects occur against policy.
- RTO/RPO, backup/restore, and partial-failure handling have evidence within chosen scope.
- Critical audit events have integrity/durability and retrieval paths per design.
- Observability/alerts have meaningful metrics, data protection, responders, and runbooks.
- Residual risks are clearly documented and approved by proper authority.

### NEEDS_EVIDENCE

When the design is sound yet tests are missing or runtime enforcement is unconfirmed: e.g., NetworkPolicy exists but CNI enforcement is unchecked; backups exist without restore drills; logs exist without proving secrets/PII are absent; idempotency keys exist without race tests.

### FAIL

When critical invariants can break: PDP timeouts become `ALLOW`, broker duplicates grant duplicate rights, mandatory audits drop silently, runtimes use admin fallbacks, restores resurrect revoked keys, or low-privilege users read another tenant’s data.

**Never use average checklist scores to mask a severe `FAIL`.** Instead, state the finding, impact, remediation criteria, and required retests.

## 28. Sample finding when gaps are uncovered

> **Finding:** SD-RAO-007-01 — Enrollment Consumer processed `payment.settled` twice during a redelivery simulation. Two entitlement emails were sent and two audit events recorded `COMMITTED`, even though only one entitlement row existed.  
> **Boundary:** Broker → Consumer → DB/Notification.  
> **Invariant:** Each valid activation produces one state and event/notification semantics per the idempotency contract.  
> **Risk:** duplicate side effects, hard reconciliation, inaccurate audit states.  
> **Control to fix:** transactional reservation/idempotency, event ID dedup, and distinguishing `ALREADY_COMPLETED` from `COMMITTED`; outbox/notifications aligned to approved semantics.  
> **Evidence to close:** run duplicate events, crash post-commit/pre-ACK, and retry after timeout; verify DB/notifications/outbox/audits match expected states.

A strong finding does not just say “add logs”; it ties the bug to an invariant and demands verification tests.

## 29. Summary checklist table for pre-release use

This condensed table is meant for design reviews. Earlier sections explain how to evaluate each item in detail.

| Group | ID | Pre-release question to answer | Evidence |
|---|---|---|---|
| Resilience | R-01 | Do critical flows have invariants, RTO/RPO/SLOs, and owners? | Flow profiles, SLO/DR targets |
| Resilience | R-02 | Do timeouts/deadlines exist and control retry amplification? | Configs + fault tests |
| Resilience | R-03 | Do critical POSTs/events enforce idempotency and business constraints? | Duplicate/race tests |
| Resilience | R-04 | Do DB/outbox/consumers handle partial failures and commit-unknown? | Crash/rollback/replay tests |
| Resilience | R-05 | Are circuit breakers/bulkheads/backpressure bounded? | Load tests, latency/queue metrics |
| Resilience | R-06 | Do dependency errors preserve fail-secure and tenant boundaries? | PDP/KMS/DB fault injection |
| Resilience | R-07 | Are backup restores tested and data reconciled? | DR rehearsals |
| Audit | A-01 | Are events defined for authn/authz, permission changes, secrets, admin, deploys? | Audit event matrix |
| Audit | A-02 | Do actor/target/delegation/policy versions come from trusted sources? | Event schemas + tests |
| Audit | A-03 | Are `ATTEMPTED`/`REJECTED`/`COMMITTED`/`UNKNOWN` distinguished? | Transaction/outbox evidence |
| Audit | A-04 | Are critical audit events durable and losses detectable? | Ingestion/reconciliation tests |
| Audit | A-05 | Are runtime roles blocked from editing/deleting audits outside policy? | Effective-privilege negative tests |
| Audit | A-06 | Do retention, retrieval, integrity, and privacy protections exist? | IAM/data governance reviews |
| Observability | O-01 | Do critical flows have useful latency/error/queue/business SLIs? | Dashboard definitions |
| Observability | O-02 | Can correlation trace across HTTP, broker, DB, and outcomes? | Trace/event tests |
| Observability | O-03 | Are tokens/secrets/PII kept out of logs, traces, and alerts? | Canary/redaction tests |
| Observability | O-04 | Do alerts have owners, runbooks, escalations, and delivery tests? | Alert drills |
| Observability | O-05 | Is security drift detected: IAM, grants, policies, keys, CI? | Drift-detection evidence |
| Observability | O-06 | Is the telemetry pipeline secure, durable enough, and non-blocking to apps? | Failure/backpressure tests |
| Cross-cutting | X-01 | Do positive/negative/fault tests assert side effects too? | E2E test reports |
| Cross-cutting | X-02 | Are residual risks, test limits, and release decisions documented? | ADRs/findings, approvals |

### Marking rules

Use one of three statuses: **`PASS`** (verified), **`FAIL`** (violation or broken control), and **`NEEDS_EVIDENCE`** (insufficient proof). If inapplicable, use **`NOT_APPLICABLE`** with rationale and approver. Never mark `PASS` solely from documentation descriptions.

## 30. Final practice exercise: a cascading incident

### Scenario

During peak traffic, `payment-adapter` receives multiple webhooks for the same transaction. The payment service responds slowly, the broker redelivers events, the database switches primary, and the audit collector lags. Simultaneously, tenant A’s Reporting Worker generates heavy load, raising latency for tenant B’s consumers. An operator proposes:

1. Temporarily skip webhook verification because the provider is timing out.
2. Retry all events immediately without limits.
3. Use DB admin credentials if runtime accounts lack permissions post-failover.
4. Disable auditing for 30 minutes to boost throughput.
5. Give tenant A unlimited worker quotas and clean up later.

### Learner tasks

1. Identify at least five **invariants** at risk of violation.
2. Classify which proposals are **unacceptable** and explain why.
3. Identify which boundaries and controls need immediate action: webhook, broker, DB, audit, quota, IAM.
4. Design behavior when payment state is **unknown** after receiving the request.
5. Solve redelivery after DB failover using idempotency and reconciliation.
6. Design audit outcomes for accepted requests with uncertain commits.
7. Propose circuit breakers, retry budgets, backpressure, and per-tenant prioritization.
8. Name at least six metrics/alerts required to evaluate recovery.
9. Write eight `ALLOW`/`DENY`/fault test cases with expected DB/outbox/audit states.
10. Define PASS/FAIL criteria and risks requiring owner approval.

### Reference guidance

- Never drop webhook signatures: keep unverified events rejected/quarantined with bounded retries.
- Never treat payment service timeouts as settled payments; require verified status sources or wait for reconciliation.
- Bind idempotency keys to order/event/tenant and DB constraints; zero duplicate side effects post-redelivery.
- Keep runtime DB roles restricted; permission gaps must be fixed via reviewed IAM/DB grants rather than switching to admin credentials.
- For mandatory audits, use designed durable outboxes/buffers or pause sensitive operations; never disable auditing silently.
- Apply bulkheads, quotas, fair scheduling, and backpressure per workload/tenant; never let one tenant exhaust shared resources.
- Track `payment_verification_unknown`, `consumer_redelivery`, `idempotency_conflict`, `db_commit_unknown`, `outbox_lag`, `audit_ingestion_lag`, `tenant_latency_p95`, `pdp_unavailable`, and real system indicators.
- Post-recovery, reconcile enrollments, payments, outboxes, and events/notifications; audit outcomes must separate `PENDING`, `UNKNOWN`, `COMMITTED`.
- Never close the incident merely because HTTP errors dropped; require evidence of zero cross-tenant/unpaid grants and confirm valid clients can finish tasks.

## 31. Self-review quality checklist for the exercise

- [ ] Flow diagram and trust boundaries cover failing components.
- [ ] Security invariants and distinct availability/recovery goals exist.
- [ ] Failures categorized pre/post-commit and unknown-outcome.
- [ ] Redelivery, duplicates, and out-of-order events are addressed.
- [ ] No fail-open branches when identity/policy/payment/signatures are missing.
- [ ] Data isolation and resource isolation exist between tenants.
- [ ] Critical actions are audited, recording initiator, decision, and actual outcome.
- [ ] Plans limit sensitive data in logs/traces/alerts.
- [ ] Metrics reflect business correctness, not just CPU and status codes.
- [ ] Runbooks and owners exist when dependencies are unavailable.
- [ ] Backup/restore and reconciliation cover systems outside transactions.
- [ ] Negative tests inspect DB, broker, storage, and audits post-fault.
- [ ] Rollout-stop conditions, safe rollbacks, and residual-risk approvals exist.
- [ ] Empirical evidence separates `PASS` from `NEEDS_EVIDENCE`.

## 32. Key takeaways

The **Resilience, Audit, and Observability Checklist** forces designers to answer three linked questions: **under faults, which invariants hold; post-event, can we prove who did what and what actually happened; right now, can we observe degradation signals to recover safely?**

Resilience must never be bought by dropping authentication, over-granting permissions, or turning unknown states into success. Audits are not mere logs; they require trusted identity sources, outcome semantics, durability, access limits, and privacy protection. Observability is not mere dashboards; it requires signals bound to critical flows, actionable alerts with owners, end-to-end traceability, and testing for blind spots.

A review-ready design connects **threat → invariant → control → failure behavior → audit/telemetry → test → evidence → owner**. Conclusions hold only within the verified scope: authorized users complete business operations, unauthorized actions produce zero side effects, and during component failures or recoveries, the system never surrenders its trust boundaries.
