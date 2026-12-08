# Job Execution Audit

## 1. Objectives and Scope

In the **Background Jobs** chapter, job execution auditing is recording sufficiently reliable evidence to reconstruct how a background job was requested, authorized, executed, and concluded. Audits must establish who initiated it, which worker executed it, on which objects, under what authorization decision, and what business effects occurred.

This lesson belongs to the `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY` module, focusing on protecting business rules from skipped approvals, unauthorized actions, tampered parameters, or duplicate effects. For asynchronous processing, evidence must connect business invariants, state machines, object-level permissions, transactions, and idempotency across multiple processes.

After this lesson, you will be able to:

- Distinguish execution audits from diagnostic logs, metrics, and traces.
- Design identifiers and events linking jobs, execution attempts, operations, and external effects.
- Record audits consistently with business decisions, even across crashes, retries, or lost responses.
- Capture unknown-outcome states instead of falsely concluding success or failure.
- Protect evidence, minimize sensitive data, and design abuse-scenario tests.

## 2. Scenario: Success Logs Exist, Yet Nobody Knows How Many Refunds Ran

A system processes refunds using background jobs. The API creates job J for an order, a worker calls the payment provider, and then updates status.

Operational logs only record:

```text
10:00:00 Received job J
10:00:01 Refund started
10:00:31 Request timeout
10:01:00 Retrying job J
10:01:02 Refund succeeded
```

The customer reports receiving two refunds. Those log lines cannot answer:

- Did both calls share the same business operation or create two distinct operations?
- Did the provider process the first call before the response was lost?
- Did the retry reuse the same idempotency key or generate a new key?
- Which refund was approved, for what amount, and by which requester?
- Did the worker verify total refunded amount and reservations inside a transaction?
- Was the `succeeded` line logged before or after data actually committed?

Good auditing must separate **execution attempts** from **business effects**. One job running twice may create only one valid refund; conversely, one job may create multiple effects if deduplication is broken.

Auditing also does not replace preventive controls. A log line saying "permissions checked" does not protect the system if the backend did not actually enforce authorization. Audit value comes from evidence anchored to decision points and persisted state.

## 3. Audits, Logs, Traces, and Metrics Answer Different Questions

| Data Type | Primary Question | Limitation When Used Alone |
| --- | --- | --- |
| Diagnostic logs | What error occurred in the process, and in which code branch? | May lack business linkage, be sampled, or be lost on process crash |
| Traces | Which services did a request traverse? | Traces may be sampled; span duration does not prove a transaction committed |
| Metrics | What are the error rates, latencies, or anomalous volumes? | Insufficient detail to conclude on individual operations |
| Execution audits | Who did what, on what basis, and how far were effects confirmed? | Requires dedicated consistency, access control, and retention design |

Correlation IDs and trace IDs are very helpful for pivoting from audits to diagnostics, yet should not be the sole identifier for a business decision.

One request may create a job and return; the job may retry in another trace; a provider callback may arrive in a third trace. Durable linkage must rely on jobs, attempts, and operations rather than a trace living only a few seconds.

## 4. Entities and Identifiers to Distinguish

### 4.1. Job, Attempt, Operation, and Effect

| Entity | Meaning | Example |
| --- | --- | --- |
| `job_id` | Work request with locked scope and parameters | Refund orders in an approved list |
| `attempt_id` | One worker claim and execution attempt | Second run after previous worker stopped |
| `run_generation` | Ownership generation of the run | Used to reject writes from stale workers |
| `operation_id` | Stable business decision | Refund 100,000 VND for order O under specific request |
| `effect_id` | Downstream effect or receiver reference | Refund ID issued by provider |
| `event_id` | Identifier of an audit event | Event marking operation acceptance |

One batch job may spawn many operations. One operation may appear across many attempts. A redelivered message may not even create a new attempt if claiming fails.

Never substitute `message_id` for `operation_id`: brokers can emit new messages for the same work or redeliver old messages. Never use `attempt_number` as an external-effect idempotency key when retries still represent the same operation.

### 4.2. Requester Identity vs. Executor Identity

An event should distinguish:

- `requested_by`: user or service initiating the request.
- `acting_subject`: subject whose permissions or delegation are used, if different from the requester.
- `worker_identity`: executing service identity.
- `approver_ref`: approval decision reference when applicable.
- `observed_by`: component receiving callbacks or recording external outcomes.

Never label every action "SYSTEM" simply because it ran inside a worker. That erases request provenance. For jobs running under system policies, store the policy identifier, tenant, and version rather than pretending a human user acted.

Identity fields come from trusted contexts or accepted records. Never let clients self-declare an administrator name and copy that raw value into audits as an authenticated identity.

### 4.3. Time and Ordering

Distinguish:

```text
occurred_at   = time the event occurred at source per the event contract
recorded_at   = time the audit record was persisted at source
ingested_at   = time received by the centralized audit store
```

For a database decision, `occurred_at` may be the timestamp sampled for the decision; the event's durable existence takes effect only when the transaction commits. Never label a sampled timestamp as a commit timestamp if the system lacks that exact information.

For late callbacks, when the provider reports the effect occurred and when the system received the callback are two separate facts. Preserve the source and confidence level of each timestamp.

Never infer global ordering solely from timestamps across multiple machines. Use per-aggregate sequences, operation versions, or `causation_event_id` links to express business order. A sequence assigned under a lock for one operation is not a total-order clock across all tenants.

## 5. Designing Audit Events Around Business Decisions

### 5.1. Events Worth Recording

You do not need to log every line of code. Record the boundaries that alter business capability or outcomes.

| Category | Example Events | Evidence to Retain |
| --- | --- | --- |
| Request intake | `JOB_ACCEPTED`, `JOB_REQUEST_REJECTED` | Actor, scope, normalized parameters, authorization basis |
| Execution | `JOB_ATTEMPT_CLAIMED`, `STALE_WORKER_WRITE_REJECTED` | Worker, attempt, generation, and related state |
| Authorization | `JOB_AUTHORIZATION_DENIED` | Subject, action, safe scope, policy, and reason code |
| Business decision | `REFUND_RESERVED`, `APPROVAL_VERIFIED` | Operation, amount, approval, object version, and relevant invariants |
| External effect | `PROVIDER_DISPATCH_PREPARED`, `PROVIDER_RESULT_OBSERVED` | Operation, reference-form deduplication key, outcome, and evidence source |
| Uncertain outcome | `EXTERNAL_RESULT_UNKNOWN` | What is known, what is unknown, and next reconciliation step |
| Lifecycle | `JOB_CANCEL_REQUESTED`, `JOB_RETRY_REQUESTED`, `JOB_COMPLETED` | Requester, transition conditions, completed portions |
| Result access | `JOB_RESULT_PUBLISHED`, `JOB_RESULT_DOWNLOADED` | Tenant, accessor, result version or scope |

Event names must describe what is actually known. `PROVIDER_DISPATCH_PREPARED` proves the system recorded an intent to send; it does not prove the provider received it. A timeout proves no response arrived within the deadline, not that the effect failed.

### 5.2. Example Event Structure

```json
{
  "event_id": "evt-E42",
  "schema_version": 1,
  "event_type": "REFUND_RESERVED",
  "tenant_id": "tenant-T1",
  "job_id": "job-J1",
  "attempt_id": "attempt-A2",
  "run_generation": 7,
  "operation_id": "refund-R9",
  "aggregate_version": 3,
  "requested_by": "user-U8",
  "worker_identity": "refund-worker",
  "action": "REFUND",
  "resource_ref": "order-O5",
  "authorization_basis_ref": "approval-P6",
  "policy_version": "refund-policy-v12",
  "outcome": "ACCEPTED",
  "reason_code": "APPROVED_REFUND_RESERVED",
  "facts": {
    "amount_minor": 100000,
    "currency": "VND",
    "captured_minor": 500000,
    "refunded_minor": 200000,
    "reserved_before_minor": 0,
    "reserved_after_minor": 100000
  },
  "occurred_at": "2026-11-22T10:00:00Z",
  "recorded_at": "2026-11-22T10:00:00Z",
  "correlation_id": "request-C4"
}
```

This is an illustrative schema. Monetary amounts use currency-defined minor units and appropriate numeric types; never use floating-point numbers for financial invariants. Values in `facts` must come from locked data or authoritative decisions, never raw "before" and "after" numbers sent by clients.

Recording these facts enables checking invariants at acceptance time:

```text
refunded_minor + reserved_after_minor <= captured_minor
200000 + 100000 <= 500000
```

This event proves the system accepted the reservation under the recorded state. It does not yet prove 100,000 VND was returned by the provider. The effect outcome requires separate evidence.

### 5.3. Do Not Turn Audits into Full Request Dumps

Store only the facts needed to explain the decision. Exclude bearer tokens, refresh tokens, passwords, full card details, callback signing secrets, and sensitive content that does not serve auditing.

If storing `parameters_hash`, specify the algorithm, canonicalization rules, and format version. Hashing helps compare contents when corresponding source data remains available; it does not replace all decision facts. Hashes of small-domain or guessable values can also be brute-forced, so never assume every hash is anonymous.

## 6. Recording Audits Consistently with Transactions

### 6.1. Two Common Ordering Bugs

```text
Log success -> business transaction rolls back
Result: evidence claims success for a non-existent mutation.

Business commits -> process crashes -> audit not sent
Result: accepted effect exists without required evidence.
```

For critical decisions within the same database, record business changes, source-side audit, and outbox in a single transaction. Emit notifications about accepted events only after commit.

```mermaid
sequenceDiagram
    participant Worker as Worker
    participant DB as Business Database
    participant Relay as Outbox Relay
    participant Audit as Centralized Audit Store

    Worker->>DB: Begin transaction
    Worker->>DB: Lock, verify permissions and invariants
    Worker->>DB: Write operation + business changes
    Worker->>DB: Write audit_event + outbox
    alt All writes succeed
        Worker->>DB: Commit
        Relay->>DB: Read committed outbox
        Relay->>Audit: Send event with stable event_id
        Audit-->>Relay: Acknowledge accepted or already present
    else Error occurs
        Worker->>DB: Roll back all
    end
```

The centralized audit store may lag behind source data. That differs from having no evidence at all. Specify which store is authoritative for decisions and monitor replication lag.

### 6.2. Java Example: Reserving a Refund and Recording Audit

This snippet illustrates a transactional service in a Java application. Repository, policy, and event classes are hypothetical components, not off-the-shelf libraries. All writes in the example occur within the same database transaction; the provider is not called here.

```java
@Transactional
public RefundOperation reserveRefund(
        JobRunToken run, RefundItem item) {

    Job job = jobs.lockById(run.jobId());
    job.requireRunningGeneration(run.generation());
    job.requireAcceptedItem(item);

    Order order = orders.lockByIdAndTenant(
            item.orderId(), job.tenantId());

    var previous = refunds.findByBusinessRequestKey(
            job.tenantId(), item.businessRequestKey());
    if (previous.isPresent()) {
        previous.get().requireSameBusinessPayload(item);
        // Do not record another REFUND_RESERVED for an existing operation.
        return previous.get();
    }

    // This component must have its own authorization consistency contract.
    var decision = authorization.requireRefundAllowed(job, order, item);
    refundRules.requireReservable(order, item.amountMinor());

    long reservedBefore = order.reservedRefundMinor();
    order.reserveRefund(item.amountMinor());

    Instant decisionAt = databaseTime.wallClockNow();
    RefundOperation operation = refunds.insertAccepted(
            job, item, decision, decisionAt);

    AuditEvent accepted = auditEvents.refundReserved(
            job,
            run,
            operation,
            order,
            reservedBefore,
            order.reservedRefundMinor(),
            decision,
            decisionAt);

    // append must fail on persistence error; never swallow exceptions.
    auditLedger.append(accepted);
    outbox.appendAuditEvent(accepted);
    outbox.appendRefundReady(operation.id());
    orders.save(order);
    return operation;
}
```

Accompanying constraints:

- `requireAcceptedItem` verifies the item belongs to the locked job scope and request version. Clients cannot add orders or change amounts via retry payloads.
- Locking the order and checking refunded-plus-reserved totals protects the concurrency invariant. Authorization checks must still cover tenant, object, approvals, and permitted limits.
- A unique constraint covers the business request key within the defined scope. If two transactions race, the loser must roll back both reservation and audit, then re-read the operation to handle replay or conflict.
- Reading the newly committed operation must respect the database's isolation level and locking behavior; do not assume all isolation levels see data identically.
- The acceptance event's `event_id` is stored durably; a relay replaying the same event must keep the exact ID and content.
- If writing a mandatory audit fails, the transaction must not commit the reservation. If the transaction rolls back, the acceptance event inside that transaction must not remain as a success.
- Returned results may be treated as durably accepted only after the transaction commits successfully. Service call sites must pass through the application's actual transaction boundary.
- A replay may emit its own observation event if policy requires, yet must never masquerade as another reservation decision or new refund.

### 6.3. Auditing Denials and Rollbacks

A failed permission check may roll back a business transaction. If the denial audit also lived inside that transaction, the record would be lost.

Choose one of these approaches with an explicit contract:

1. Make no business mutations; record the denial decision and commit that path.
2. After the failed transaction rolls back, write the attempt result in a separate transaction or an independent durable audit path.
3. Use an independent security-event writer with durable persistence guarantees matching requirements.

Never record success in a separate transaction before the business transaction commits. When commit status is unknown due to disconnect, query the operation and ledger rather than concluding from a client exception.

Denial audits should avoid leaking objects. For a cross-tenant access request, record internal reason codes and safe references without returning actual order names or owners to the caller.

## 7. External Effects: Record the Exact Level of Certainty

### 7.1. No Default Shared Transaction

The application database and the payment provider are two independent domains. Writing `REFUND_RESERVED` does not make the provider call atomic with that transaction.

A sound flow is typically:

```text
Operation accepted and reserved
  -> durably record dispatch intent
  -> call provider with operation's idempotency key
  -> receive evidence of success, confirmed failure, or unknown outcome
  -> update operation, amounts, and audit in local transaction
```

The provider may have executed while the response was lost. Writing `FAILED` immediately upon timeout and retrying with a new key can cause duplicate refunds.

### 7.2. State Machine Including Unknown Outcomes

```mermaid
stateDiagram-v2
    [*] --> RESERVED
    RESERVED --> DISPATCH_PENDING: Dispatch intent recorded
    DISPATCH_PENDING --> SUCCEEDED: Verified provider refunded
    DISPATCH_PENDING --> REJECTED: Verified provider rejected, no effect
    DISPATCH_PENDING --> UNKNOWN: Timeout or crash, outcome unknown
    UNKNOWN --> RECONCILING: Reconciliation started
    RECONCILING --> SUCCEEDED: Valid effect found
    RECONCILING --> REJECTED: Evidence of non-execution
    RECONCILING --> UNKNOWN: Insufficient evidence
    RESERVED --> CANCELLED: Cancelled before point of no return
    SUCCEEDED --> [*]
    REJECTED --> [*]
    CANCELLED --> [*]
```

If the process crashes before writing `UNKNOWN`, the operation may stay in `DISPATCH_PENDING` too long. Recovery jobs must detect lingering pending states and route them to reconciliation; never rely solely on exception handlers running.

Never release reserved funds while outcomes remain unknown if doing so lets a new request reuse the same funds. Reservation and reconciliation policies must preserve the total-refund invariant throughout the ambiguity window.

### 7.3. Distinguish Intent, Call, and Observed Outcome

| Evidence | Can Conclude | Cannot Yet Conclude |
| --- | --- | --- |
| Dispatch intent recorded | System prepared to execute operation | Provider received or processed it |
| Call started | Process reached call step per local observation | Effect definitely succeeded or failed |
| Timeout | No response received within deadline | Provider did not refund |
| Authenticated callback matching operation | Provider reported outcome per protocol | Callbacks are unique or always arrive in order |
| Reconciliation finds valid effect ID | Additional evidence of concrete effect | Another operation did not collide on the effect if constraints are missing |

Callbacks must check protocol authentication, operation linkage, tenant, and business data. Deduplicate callbacks and control stale late transitions. Audits should save evidence references and verification results, not the secrets used for verification.

## 8. Retries, Deduplication, and Event Ordering

### 8.1. Two Layers of Idempotency

**Business idempotency** stops the same request from creating multiple operations or effects. **Audit ingestion idempotency** stops the same event from duplicating in the audit store when a relay resends.

```text
Multiple message deliveries
  -> possibly multiple observations or attempts
  -> one accepted business decision per request key
  -> one acceptance event with stable event_id

Multiple audit event resends
  -> one canonical event in the centralized store
```

Do not deduplicate all data by `job_id`: one job validly produces many events. Also do not delete failed attempts just because the job eventually succeeded; they may explain abuse attempts or deduplication bugs.

### 8.2. Duplicate Ingestion Must Check Content Too

The audit store may enforce a unique constraint on `(source_id, event_id)`. When receiving an existing ID:

- Matching normalized content: treat as a resend of the same event.
- Differing content: report an integrity conflict and quarantine per policy; never silently overwrite.

Never use a new `ingested_at` timestamp to turn a resend into a new business event. Redelivery counts may be tracked in separate operational metadata.

### 8.3. Arrival Order Is Not Decision Order

A completion event may reach the centralized store before the acceptance event due to different transport paths. Investigation UIs must show business relationships, versions, and source timestamps while indicating when data is still arriving late.

Per-aggregate increasing sequences help detect gaps if the source commits every sequence number in the chain has an event. Do not use database sequences that skip numbers on rollback and conclude every gap represents lost audit data.

If continuous per-operation chains are needed, assign numbers within the operation's transaction and lock under a matching retention contract. Investigate gaps based on the source's actual semantics.

### 8.4. Stale Workers Must Not Create Fake Success Evidence

Once a job is reclaimed under a new generation, the old worker may still be running. Every transaction accepting effects or results must check generation or equivalent ownership.

Do not merely block updating job status while still letting the old worker append `JOB_COMPLETED` as a success. Audits for blocked writes must explicitly mean "stale worker attempted write and was rejected," tied to the old generation, rather than becoming the job's new official state.

## 9. When the Audit System Encounters Failures

Separate two scenarios:

| Failure | Handling Under Transaction and Outbox Design |
| --- | --- |
| Mandatory source-side audit write fails | Do not commit new business decisions requiring that evidence; return or record appropriate error |
| Centralized store or transport temporarily down | Keep source ledger and outbox durable, retry with bounds, and alert on lag |

Never call an in-memory queue or unpersisted temp file "guaranteed auditing." If using a dedicated spool mechanism, define its durability, deduplication, capacity, and recovery behavior.

Outboxes cannot grow without bound. Enforce capacity thresholds and backpressure to prevent losing evidence if disks fill up. When nearing limits, policy may stop accepting new operations requiring strict audits while preserving the ability to reconcile already-accepted operations.

Centralized store downtime does not necessarily halt all jobs if the source can persist evidence per contract. Conversely, "we will log it later" is unacceptable when current decision facts could be permanently lost.

## 10. Protecting Integrity and Audit Access Controls

### 10.1. Identify Who Could Alter Evidence

A table named `audit_log` is not inherently trustworthy. Consider who might interfere:

- Clients sending spoofed data or strings misleading when rendered.
- Compromised or buggy workers acting within their credentials.
- Operators permitted to edit jobs or source data.
- Administrators of the audit store, database, or backup systems.
- Transport components replaying, delaying, or dropping events.

Designs should restrict modification privileges and establish independent evidence suited to the risk level. Never promise that a ledger in the same database cannot be altered by any administrator.

### 10.2. Practical Protection Layers

| Layer | Purpose | Limitation to Understand |
| --- | --- | --- |
| Append-only privileges for app | Restricts editing or deleting old events via app account | Does not stop all admin accounts or misconfigurations |
| Centralized store with separate admin domain | Reduces ability for a worker to alter both data and all evidence copies | Still requires controls on store admin accounts |
| Platform immutable storage | Restricts overwrites or deletes for configured retention periods | Depends on actual storage configuration, permissions, and features |
| Signatures or hash chaining | Detects certain content edits or broken links | Requires key management, full verification, and trusted anchors |
| Backups, reconciliation, and restore testing | Detects data loss and supports recovery | Backups do not replace verifying event completeness |

A hash chain alone does not prove the entire history is authentic. If an attacker can alter data and recompute the chain, an internal chain can still look valid. Better detection requires checkpoints or anchors stored outside the simultaneously mutable domain, alongside verification processes.

Signatures also have meaning only within a specific trust model. A compromised worker holding a valid signing key can still sign false facts within its permitted scope. Restrict event-emitting subjects, verify linkage to business data, and protect key lifecycles.

### 10.3. Correct Mistakes via Appended Events

If an audit event is found to contain an incorrect field, never silently update historical records and destroy old evidence. Append a correction event referencing the original event, stating the fields to amend, reason, and approver per workflow.

A correction event must not directly mutate business state. Fixing a refund or job result requires a separately authorized operation. Audits describe and link changes; they should never become a shortcut API controlling money or data.

### 10.4. Audit Reads Also Require Object-Level Authorization

Enforce tenant and permission checks on search APIs, audit exports, detail views, and operational tools. Someone permitted to see job status may not be permitted to see monetary amounts, approver identities, or detailed audit data.

Access to sensitive audits and changes to retention settings should be recorded in an appropriate monitoring path. Avoid infinite loops by not auditing every internal system read performed for transport; distinguish human access from trusted background processing.

Any text field can contain untrusted data. Use typed schemas, length limits, and proper encoding when displaying or exporting. Never concatenate user-supplied job names directly into multi-line log strings where investigators might mistake them for system-generated events.

## 11. Sensitive Data, Retention, and Deletion

Audits typically outlive queues or temporary output files. Collecting excessive data therefore expands blast radius if the audit store is accessed improperly.

Retention policies should distinguish:

- Retention for business-decision ledgers.
- Retention for diagnostic logs and traces.
- Retention for successfully delivered outbox rows.
- Retention for deduplication records and external effect references.
- Retention for separately protected payloads or detailed evidence.

Do not delete audits when a job transitions to `SUCCEEDED`, nor retain everything indefinitely by default. Choose periods matching investigation, reconciliation, business, and applicable system requirements.

When minimizing identifying details, use identifier references or separate sensitive mapping tables with restricted access. References remain sensitive data when linkable back to individuals; do not label data anonymous merely because real names are absent.

Policy-based expiration and deletion also need controls, execution evidence, and legal/retention hold handling where applicable. Never backdate events or break parts of a linked chain and continue claiming a complete history. Partitioning, manifests, or checkpoints must accurately reflect the remaining retained range.

## 12. Reconstructing a Concrete Execution

### 12.1. An Explainable Timeline

| Time | Event | Interpretation |
| --- | --- | --- |
| 10:00:00 | J accepted | Requester, tenant, scope, and parameters locked |
| 10:00:01 | Attempt A1 claimed, generation 8 | A worker starts a valid run attempt |
| 10:00:02 | R reserved and committed | Refund decision R accepted; does not yet conclude provider paid |
| 10:00:03 | Dispatch intent recorded for R | Ready to call with R's stable idempotency key |
| 10:00:33 | No response, outcome unknown | Retain operation for reconciliation; do not create arbitrary R2 |
| 10:01:00 | Attempt A2, generation 9 | New attempt continues handling same R |
| 10:01:05 | Reconciliation confirms effect E | Update R succeeded, convert reserved to refunded in transaction |
| 10:02:00 | Duplicate callback for effect E | Record or count repeat observation per policy; do not credit refund again |

Such an audit trail explains two attempts yet only one effect. If R is ever linked to two independent effects, investigate potential duplicate effects or data-linkage bugs.

### 12.2. Investigative Questions That Should Be Answerable

1. **Origin:** who requested it, via which channel, for which tenant?
2. **Scope:** which parameters were accepted, and were any altered during retries?
3. **Authority and approval:** which decision permitted the action, under which policy?
4. **Execution:** which attempt and worker made each decision, and was the generation still valid?
5. **Invariants:** what were the amounts, state, and limits at acceptance time?
6. **Effect:** what evidence from the provider or target system confirms the outcome?
7. **Deduplication:** did retries reuse the same operation and deduplication key?
8. **Completeness:** how synced are source data and the centralized store?

Never conclude an actor acted maliciously solely from a denied request: it could be a UI holding stale permissions or a delayed queue. Audits supply technical evidence; interpreting intent requires broader context.

### 12.3. Query Checking for a Duplicate-Effect Signal

Suppose a normalized audit store has a `provider_effect_ref` column uniquely identifying provider, provider account, and effect. In a model where each operation may produce at most one independent refund, anomalies can be found via:

```sql
SELECT tenant_id,
       operation_id,
       COUNT(DISTINCT provider_effect_ref) AS distinct_effects
FROM audit_event
WHERE event_type = 'PROVIDER_RESULT_OBSERVED'
  AND outcome = 'SUCCEEDED'
  AND operation_id IS NOT NULL
GROUP BY tenant_id, operation_id
HAVING COUNT(DISTINCT provider_effect_ref) > 1;
```

This is an illustrative query over a normalized schema, not a literal statement for every raw JSON event layout. `NULL` is excluded from counts; missing effect references require a separate data-quality check. Multiple observations of the same effect are not counted as multiple effects thanks to `DISTINCT`.

Results serve as a signal for reconciliation, not standalone proof a customer received money twice. Verify provider records, mapping errors, and the business model. If a single valid operation legitimately has multiple sub-effects, check at the sub-effect level instead of assuming one effect.

## 13. Monitoring Audit Completeness and Quality

### 13.1. Do Not Monitor Only Events Per Second

| Metric or Check | What to Detect |
| --- | --- |
| Committed operations missing mandatory source audits | Business write paths bypassing audit boundaries |
| Age of oldest unacknowledged outbox event | Transport or centralized store lag |
| Duplicate event IDs with identical content | Transport retries or lost acknowledgements |
| Duplicate event IDs with differing content | Integrity conflicts or producer bugs |
| Operations stuck in unknown outcome too long | Risk of unreconciled external effects |
| Writes blocked from stale generations | Hung workers, reclaims, or coordination bugs |
| Completed jobs with non-terminal operations | State-aggregation bugs or masked partial processing |
| Events missing mandatory tenant, actor, or auth basis | Data insufficient for traceability |
| Clock skew and late-arriving events | Risk of misinterpreting timelines |

Lower event counts do not prove data loss if business traffic dropped too. Compare against authoritative decision sources and define mandatory event sets per state transition.

### 13.2. Reconciling Source and Centralized Store

Within source transactions, verify operations link properly to acceptance and completion events. Along transport paths, monitor committed events, acknowledged events, and pending events.

Do not alert on "lost audit" merely because the centralized store has not received a brand-new event within a few milliseconds. Account for allowable latency, outbox status, and ingestion acknowledgements. Still, never let events sit unacknowledged indefinitely without alerting.

If streams or partitions use watermarks, interpret them per source guarantees. Never assign a global timestamp and assume all earlier events definitely arrived unless the system provides that guarantee.

### 13.3. Job Completion Must Reflect Business Outcomes

`JOB_COMPLETED` should not merely mean the worker loop finished iterating. The event must report the outcome: fully succeeded, denied, cancelled, failed, or partially completed.

Success counts must come from committed operations or checkpoints, not from in-memory counters incremented before rollbacks. For batches, retain enough references to identify what succeeded and what remains uncertain without stuffing full sensitive datasets into one giant event.

## 14. Attack and Failure Testing Matrix

| Scenario | How to Reproduce | Result to Prove |
| --- | --- | --- |
| Client spoofs actor | Send admin `requested_by` | Audit still uses authenticated identity or trusted record |
| Swap tenant or object | Modify job or retry payload | Rejected; no success recorded for out-of-scope effects |
| Bypass approval | Omit or alter approval reference | Operation not accepted; appropriate denial evidence recorded |
| Rollback after creating event | Trigger constraint failure before commit | No durable acceptance event remains for rolled-back mutation |
| Mandatory audit write fails | Force ledger write rejection | Business mutation does not commit alone |
| Crash after commit before publish | Stop worker immediately after commit | Source audit remains intact; relay replays from outbox |
| Centralized store down | Block ingestion path | Events buffer within durable bounds with alerts and backpressure |
| Relay resends same event | Drop ingestion acknowledgement | One canonical event; business decision not duplicated |
| Same ID, different content | Alter amount field on resend | Conflict detected; history not overwritten |
| Events arrive out of order | Deliver result before acceptance event | Does not misinterpret by ingest order; preserves relationships and late arrivals |
| Stale worker writes completion | Claim new generation, then let old worker resume | Old result rejected; audit distinguishes blocked attempt |
| Provider timeout | Provider processes, response lost | Outcome stays unknown; neither marked failed nor creates new effect |
| Duplicate callback | Send identical callback multiple times | Does not credit again or spawn another effect |
| Late callback | Send stale outcome after successful reconciliation | Does not downgrade state; preserves evidence provenance |
| Invalid callback | Invalid signature or operation mismatch | Does not update business state; safely records security event |
| Crash before recording UNKNOWN | Stop after call that may have reached provider | Stuck operation detected and routed to reconciliation |
| Retry with altered parameters | Same business key, different amount | Conflict; no second acceptance event |
| Denial triggering rollback | Make auth check throw exception | Denial audit still persists via designed path |
| Log injection | Job name containing newlines or markup | Rendered cleanly as data, never forged as system events |
| Credential leak | Pass tokens and secrets in test requests | Absent from audits, error logs, exported outboxes, or ops UIs |
| Read another tenant's audit | Use account restricted to T1 | Inaccessible via ID, search, or export |
| Edit or delete old events | Attempt using app privileges | Blocked per design; authorized amendments controlled and detected |
| Skewed clocks | Give nodes differing system times | Global ordering never inferred solely from timestamps |
| Full outbox or disk | Constrain storage capacity | Never silently drops audits; applies backpressure and alerts |

Tests must assert both the presence and the **proper absence** of events. For example, a rolled-back transaction must leave no `REFUND_RESERVED` claiming a committed decision; a duplicate callback must not increase confirmed effect counts.

Unit tests fit event mapping and sensitive-field stripping. Integration tests must verify transactions, unique constraints, outboxes, and rollback paths against a real data store. Fault-injection tests should reproduce crashes at commit boundaries, network sends, and result writes.

For worker or callback races, use barriers, latches, or controlled fault-injection points. Never rely on long `sleep` delays hoping races occur.

## 15. Procedure for Investigating a Suspect Job

1. **Lock investigation scope.** Record tenant, job, operation, time window, and required data access permissions.
2. **Preserve evidence.** Protect source ledgers, operation states, outboxes, and provider evidence per procedure; avoid direct edits to "clean up" states.
3. **Verify completeness.** Check which events reached the centralized store, which are pending, and whether ingest errors or ID conflicts occurred.
4. **Reconstruct relationships.** Link requester, approval, job, attempts, generations, operations, and effects via stable IDs.
5. **Audit decisions.** Compare scope, policy, state, and invariant facts at acceptance time; cross-check source records when uncertain.
6. **Reconcile effects.** Rely on target-system evidence rather than just worker logs or timeouts.
7. **Classify findings.** Separate confirmed facts, refuted hypotheses, and insufficiently evidenced items; explicitly note missing data scope.
8. **Remediate via authorized workflows.** If compensation is needed, issue a new operation linked to the incident; never alter old audits to hide discrepancies.

If only the centralized store lags while the source ledger is complete, investigation can proceed from the source under appropriate permissions. If source evidence is missing too, treat that as both a limitation on conclusions and a design or operational defect to fix.

## 16. Practical Exercise

Design auditing for a batch refund job. Use a simulated provider capable of succeeding, rejecting, timing out after processing, and sending duplicate callbacks.

Requirements:

1. Separate identifiers for job, attempt, generation, operation, effect, and event.
2. Lock mandatory events along with minimal facts explaining authorization and financial invariants.
3. Persist acceptance decisions, reservations, source audits, and outbox entries in the same transaction.
4. Provide a denial-recording path not lost on rollback and not leaking other tenants' data.
5. Retries of the same operation use a stable deduplication key; resent events preserve their ID and content.
6. Provider timeouts trigger or route into an unknown-outcome reconciliation workflow; reservations are never released arbitrarily.
7. Centralized store outages do not lose source events; enforce capacity thresholds and policies when mandatory audits fail to persist.
8. Audit access, retention configuration edits, and evidence corrections have dedicated permissions and cannot be used as backdoors to alter business state.

Self-evaluate with these questions:

- If the last log line says "timeout," what evidence tells you whether funds were refunded?
- If a job ran three times yet refunded once, which IDs and events represent that cleanly?
- If audits report success yet the transaction rolled back, what design flaw exists and which test catches it?
- If an event arrives twice with the same ID yet different amounts, what must the audit store do?
- If an administrator can edit both the ledger and the hash chain, what independent evidence detects tampering?

A successful design must pinpoint evidence sources, transaction boundaries, and certainty levels for each conclusion. Having lots of logs does not mean execution is actually auditable.
