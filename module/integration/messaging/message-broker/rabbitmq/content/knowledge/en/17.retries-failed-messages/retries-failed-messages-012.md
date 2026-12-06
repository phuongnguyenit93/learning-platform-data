# Controlled Message Replay from Quarantine Queues with Audit Trails

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **a message sitting in a quarantine/parking/DLQ queue**, **a message approved for replay**, **a message confirmed at the destination broker**, and **business processing completed**.
- Build a **controlled redrive/replay workflow**: locating the right messages, classifying root causes, validating contracts, enforcing permissions, rate-limiting, canary testing, safe republishing, reconciliation, and request closure.
- Design a **durable, traceable audit trail** across `eventId`, `replayRequestId`, `attemptId`, source, destination, approver, payload fingerprint, timestamps, and outcomes.
- Use RabbitMQ Java Client or Spring AMQP with **publisher confirms, `mandatory=true` and returns**, and **manual consumer ACK only after destination confirmation**; handle lost ACKs/confirms, duplicates, and unknown outcomes.
- Avoid relying on `x-death.count`, delivery tags, redelivery flags, or queue depth to determine whether a business event succeeded.
- Explain why there is no default atomic transaction spanning **database audit, RabbitMQ republish, and consumer ACK**, and choose transactional outbox/idempotency where high reliability is required.
- Operate replays with batches, deadlines, rate caps, pause/rollback procedures, RBAC, data security, and lab failure testing.

## 1. Why Shouldn't You Just “Select All in DLQ and Requeue”?

Billing Service consumes `order.created.v1` from RabbitMQ. Because a deployed version lacked support for `schemaVersion=2`, 500 messages were rejected without requeue and landed in `billing.parking`. An hour later, engineering deployed a fix.

The hasty move is pulling all 500 messages, republishing them to the main exchange, and ACKing the source DLQ. Yet critical questions remain:

1. Does the new consumer **actually** support schema version 2?
2. Are **permanently broken** messages (invalid `orderId`, missing permissions, conflicting data) mixed into that batch?
3. While debugging, were some orders **compensated manually**, meaning replaying them would double-bill?
4. Do the main exchange and routing key match the old contract, or could messages route into **an unintended queue**?
5. If RabbitMQ accepts the publish yet the worker disconnects before ACKing parking, will the next pass create a **duplicate**?
6. Who approved the replay, for what scope, and where is proof of which messages were actually processed?

**Replay is an operation that re-triggers business side effects, not merely moving bytes between two queues.**

```mermaid
flowchart LR
    P["Producer / Outbox"] --> X{"Main exchange"}
    X --> W[("Work queue")]
    W --> C["Consumer"]
    C -->|"Error → reject without requeue"| W
    W --> DLX{"Dead Letter Exchange"}
    DLX --> Q[("Quarantine / Parking queue")]
    Q --> R["Inspect • approve • filter"]
    R -->|"Controlled replay"| X
    R --> A[("Audit ledger")]
    X --> WC["Patched consumer"]
    WC --> DB[("Business DB")]
```

### 1.1. Terminology

| Term | Meaning | Auto-Consume? |
|---|---|---|
| **Work queue** | Queue receiving normal operational work | Yes, per consumer contract |
| **DLX** | Broker exchange used when dead-lettering messages from a source queue | Not a storage queue |
| **DLQ / parking / quarantine queue** | Queue retaining unresolved failures or items past retry limits | Normally **do not** attach an auto-consumer that merely logs and ACKs |
| **Replay / redrive** | Reintroducing messages into processing under an approved request | Controlled; never blindly replay all messages |
| **Replay request** | Authorization record specifying scope, deadline, quota, and accountable owner | Must persist durably |
| **Replay attempt** | Single republish execution with its own ID and outcome | Repeatable only under reconciliation when uncertain |
| **Business outcome** | Actual state committed in the target DB/application | Must be measured independently of broker ACKs |

Technically, `DLQ` and `parking` are both standard **RabbitMQ queues**. The difference is **operational policy**: bounded automatic retry vs. quarantine requiring human/rule review and approval before proceeding.

### 1.2. Four Success Boundaries Must Be Tracked Separately

```text
1. APPROVED      Reviewer authorizes replay for specific event/version/target
2. PUBLISHED     Broker ACKs the republish; zero mandatory returns
3. SOURCE_SETTLED Client sends ACK for the delivery fetched from parking
4. APPLIED       Consumer runs business logic and commits idempotently
```

Never collapse all four into one vague `status=SUCCESS` column. A **broker confirm ACK** proves publication handling; it **does not prove** Billing issued an invoice.

## 2. How Quarantine Queues Form and Reliable Data Sources

A message enters parking via:

- Consumer `basicReject(tag,false)` or `basicNack(tag,false,false)`.
- Message TTL expiring in a source or retry queue.
- Queue eviction upon exceeding `max-length` per overflow policy.
- A quorum queue hitting `delivery-limit`.
- Application code **explicitly publishing** an error copy to parking (distinct from internal RabbitMQ dead-lettering).

### 2.1. Do Not Treat `x-death` as a Complete Audit Trail

RabbitMQ may populate headers:

```text
x-death:
  queue   = billing.work
  reason  = rejected
  count   = 1
x-first-death-queue = billing.work
x-first-death-reason = rejected
```

However:

- `x-death` is **compacted by queue and reason**, not a log of every callback invocation.
- Application-driven republishes create fresh messages whose headers no longer capture earlier hops automatically.
- Messages can be republished after a publisher confirm timeout **without `redelivered=true`**.
- AMQP header fields/types vary across RabbitMQ versions; never assume standard JSON shapes.
- `x-death` records neither who approved, who executed, payload checksums before/after, target destination, patched deployment, nor final business outcome.

**Conclusion:** persist `x-death` as **diagnostic evidence** in the audit log, never as the source of truth for replay authorization or retry budgets.

### 2.2. A Message in Parking May Already Have Completed Business Work

Example Billing worker sequence:

```text
T1: DB COMMIT invoice#123 succeeds.
T2: ACK to broker fails due to dropped connection.
T3: RabbitMQ redelivers the message.
T4: An older worker evaluates an error and parks the message.
```

Seeing an item in the DLQ **only means a delivery failed to settle cleanly**, not that the invoice was never created. Before replaying, **reconcile business state by `eventId`/`orderId`**.

### 2.3. Quarantine Is Not Automatically Safe Forever

A parking queue can still:

- Expire via TTL/retention or be cleared by `purge`/`delete`.
- Be `ACK`ed by a rogue/auto-logging consumer after printing the body.
- Fill up and hit overflow eviction.
- Lose messages if durability/replication does not match requirements.
- Hold sensitive payloads needing read access restrictions.

Where strict auditing applies, **store minimal evidence in a secured database/object store** with backups and retention; relying on a DLQ alone as an “immutable archive” is unsafe.

## 3. Non-Negotiable Invariants Before Replaying

A safe replay pipeline preserves these invariants:

1. **No unapproved replays.** Approved scope ties to request ID, source, selected event IDs/criteria, destination, expiration, quota, and approver.
2. **Never ACK parking before destination acceptance evidence.** Client republishes need publisher confirm ACK **plus** mandatory return / routing checks.
3. **Never infer business completion from broker confirms.** Downstream consumers must deduplicate and report outcomes separately.
4. **Never lose trace on process crash.** Persist audit/intent durably before risky operations; every `UNKNOWN` outcome goes through reconciliation.
5. **Never alter business IDs just to trick dedupe.** Keep the original `eventId` when replaying **the same business event**; mint separate IDs for **replay attempts**.
6. **Never silently mutate payloads.** If transformation is necessary, record new version/provenance/checksums with explicit approval.
7. **Never create infinite retry loops.** Bound attempts, deadlines, rate, concurrency, and define stop conditions/circuit breakers.
8. **Never run with overprivileged accounts.** Separate viewer, approver, executor, and business-owner roles where warranted.

```mermaid
flowchart TD
    Q[("Quarantine")] --> I["Inspect, fingerprint, classify"]
    I --> V{"Valid + business incomplete?"}
    V -->|"No"| BLOCK["Keep quarantined + log reason"]
    V -->|"Yes"| A{"Approval valid?"}
    A -->|"No"| BLOCK
    A -->|"Yes"| D["Dry-run / canary / rate limit"]
    D --> P["Publish target with confirms + returns"]
    P --> R{"Target ACK, not returned?"}
    R -->|"No / timeout"| U["UNKNOWN / RETRY_LATER + audit"]
    R -->|"Yes"| C["Persist CONFIRMED durably"]
    C --> K["ACK source parking delivery"]
    K --> S["Record ACK_SENT / reconcile"]
    S --> B["Observe business outcome"]
    U --> Q
```

**There is no default atomic AMQP + PostgreSQL transaction**: every arrow spans a failure window. Therefore **at-least-once delivery + idempotency** is the realistic goal, not end-to-end exactly-once promises.

## 4. Finding and Classifying the Right Messages to Replay

### 4.1. Minimum Metadata per Candidate

| Category | Fields | Purpose |
|---|---|---|
| Identity | `eventId`, `orderId`/`aggregateId`, schema version | Identify and assess business context |
| Broker | Vhost, parking queue, source queue, original exchange/routing key | Locate message and trace origin |
| Error | `x-death.reason`/first death, error category, worker version | Classify why it was parked |
| Payload | Body SHA-256, byte length, content type/encoding | Ensure payload hasn't changed unexpectedly |
| Timing | First failed time, parked time, replay deadline | Track TTL/SLO/age |
| Business | DB/order state, duplicate/processed flag | Avoid repeating side effects |
| Policy | Allowed destinations, max attempts, rate/concurrency | Keep replay within approved scope |
| Security | Data classification, owner, reviewers | Enforce access control and safe logging |

Never dump **full bodies** into audit ledgers if they carry PII or tokens; a fingerprint plus authorized reference suffices for many workflows. If legal/ops require raw payloads, encrypt them, bound retention, and enforce strict access controls.

### 4.2. Queues Do Not Support `SELECT WHERE eventId=...` Like SQL

A RabbitMQ work queue is not a secondary-indexed database. `basic.get` pops the **next ready message**; there is no standard AMQP command to “fetch message #127 matching `eventId` while leaving every other message untouched in place.”

An inspector alters delivery state and queue ordering, especially when polling and requeuing. Therefore:

- Use Management API/metrics to inspect **queue depth and age**, not as a safe bulk payload-query engine.
- For selective targeting, prefer building a durable **quarantine index** in your app at parking time, or run a controlled indexer worker.
- Avoid fast `basicGet → NACK(requeue=true)` spin loops just to “hunt for one ID”; that triggers requeue loops without guaranteeing progress to the desired item.
- For large batches, separate **scanning/manifest generation** from **approved replay execution**; never let executors reorder or ACK items arbitrarily.

### 4.3. Pre-Approval Classification

| Parking Message Type | Replay Immediately? | Proper Handling |
|---|---|---|
| Schema v2 now supported by patched consumer | Yes, after schema & business-state checks | Run canary, then ramp batch |
| Corrupt JSON / unrecoverable missing ID | No | Fix producer; correct or cancel with audit |
| Transient DB outage now recovered | Yes | Verify DB health, retry budget, idempotency |
| Auth/permission failure | Not until safely remediated | Fix permissions/contract; never bypass validation |
| Expired TTL item past business usefulness | Usually no | Verify business deadline and cancel with reason |
| `eventId` already applied cleanly | Do not re-trigger side effects | Mark duplicate/resolved and preserve audit |
| Deprecated API version | Only after approved transform | Record schema migration and before/after fingerprints |
| “Cancel” arrived ahead of “created” | Never blindly replay in queue order | Check version/sequence and causal dependencies |

### 4.4. Non-Mutating Dry-Runs

A **dry-run** should only:

1. Validate approver, expiry, and target allowlist.
2. Read manifests/metadata cleanly.
3. Decode/validate schemas in a side-effect-free context.
4. Check business idempotency state.
5. Estimate eligible count, runtime, and downstream load.
6. Emit a report categorizing `ELIGIBLE`, `BLOCKED`, `DUPLICATE`, and `NEEDS_REPAIR`.

**A dry-run never publishes to the main exchange and never ACKs/deletes parking messages.** If tooling invokes `basicGet` during dry-runs, it must carefully manage requeuing and lifecycle—preferring pre-built manifests/snapshots over touching the live queue.

## 5. Identity, Lineage, and Header Handling During Replay

### 5.1. One Event, Multiple Deliveries or Replays

Suppose Order Service emits `orderId=ord-9001`:

```json
{
  "eventId": "evt-order-9001-created",
  "eventType": "order.created.v1",
  "orderId": "ord-9001",
  "aggregateSequence": 1,
  "schemaVersion": 1
}
```

When replaying the same event, **`eventId` and `orderId` must remain unchanged**. Separate replay control identifiers are issued independently:

| ID | Assigned By | Changes on Replay? | Purpose |
|---|---|---|---|
| `eventId` | Producer business contract | **No** if same business event | Idempotency, tracing, deduplication |
| `aggregateSequence` | Authoritative state source | **No** | Prevent out-of-order state mutations |
| `replayRequestId` | Replay governance system | One ID per request | Authorization, quota, audit |
| `attemptId` | Executor per publish attempt | **Yes**, per attempt | Correlate confirms/timeouts |
| `deliveryTag` | Broker per channel | Can change | ACK/NACK current delivery |
| Publisher confirm sequence number | Publisher channel | Can change | Match broker confirms per publish |

**Never use `deliveryTag` or `x-death.count` as a unique key for business events.** When channels reopen, delivery tags restart from 1.

### 5.2. Never Blindly Copy All AMQP Headers on Replay

Messages in a DLQ commonly carry:

- `x-death`, `x-first-death-*`, `x-last-death-*`: broker-managed history.
- Original `expiration`/TTL (possibly modified or cleared on dead-lettering).
- Stale routing metadata, `CC`/`BCC`, custom headers, `replyTo`, `priority`.
- `contentType`, `contentEncoding`, `messageId`, `correlationId`.

Never copy all headers/properties verbatim from parking to main because:

1. `x-death` is not an application retry counter and clients should not “reconstruct” it.
2. Stale `expiration` can immediately re-expire the message upon re-entering the work queue.
3. `CC`/`BCC` headers can unexpectedly route messages beyond the approved scope.
4. Old `replyTo`/trace/authorization headers may be stale or leak credentials.
5. High priority may let replays jump ahead of fresh SLA-bound traffic.

**Best practice:** construct fresh **`AMQP.BasicProperties` from an allowlist**, preserving business message/correlation IDs, accurate `contentType`, `deliveryMode=2` for persistent workloads, and adding only minimal new headers:

```json
{
  "app-replay-request-id": "9439c28b-4d5e-4300-9f82-38888b35505e",
  "app-replay-attempt": 1,
  "app-original-queue": "lab.replay.parking"
}
```

Save the **original `x-death` snapshot** in the audit DB instead of relying on forwarding it in the republished message.

### 5.3. When to Transform Payloads

If failure stemmed from an older consumer rejecting `schemaVersion=2`, once the consumer supports v2 you **do not touch the body**. Conversely, if the payload itself is corrupted, replaying it verbatim merely recreates the poison message.

An **approved payload transform** must record:

- Original body SHA-256.
- Transform script/version and approver.
- Modified body SHA-256.
- Updated `schemaVersion`.
- Event ID and policy classifying **same event** vs. **new compensating event**.
- Test verification / business-state check prior to publish.

Never mutate `eventId` merely to bypass a consumer's idempotency filter. If edits **alter business meaning**, emit a new compensating/corrective event under an explicit contract referencing the original event rather than disguising it as a replay of the old event.

### 5.4. SHA-256 Is a Fingerprint, Not Proof of Authorization

`SHA-256(body)` detects payload tampering relative to what was approved. However, a hash:

- Does not prove who approved it.
- Does not replace signatures or DB access controls.
- Does not explain JSON semantics.
- Could match two distinct events sharing identical bodies—pair it with `eventId` and source queue.

Pair hashes with **approvals, authentication, append-only audits, and event identity**.

## 6. Replay Approval and Scope

### 6.1. A Replay Request Must Be Specific

Sample request:

```json
{
  "replayRequestId": "9439c28b-4d5e-4300-9f82-38888b35505e",
  "reason": "Billing consumer now supports schemaVersion=2",
  "sourceVhost": "rabbitmq_lab",
  "sourceQueue": "lab.replay.parking",
  "eventIds": ["evt-order-9001-created"],
  "targetExchange": "lab.replay.main",
  "targetRoutingKey": "order.created",
  "expectedPayloadSha256": "<64-char hex digest of verified body>",
  "maxMessages": 1,
  "maxAttempts": 2,
  "ratePerSecond": 1,
  "expiresAt": "2026-12-01T12:00:00Z",
  "approvedBy": "billing-oncall-reviewer",
  "businessOwner": "billing-service"
}
```

`expectedPayloadSha256` here is a **schema placeholder**, not a real digest. In the SQL/Java lab below, compute the concrete SHA-256 fingerprint from the message body and populate the request before replaying.

### 6.2. Separation of Roles

| Role | Permitted | Must NOT Do by Default |
|---|---|---|
| **Viewer / Analyst** | View metadata, error categories, aggregate stats | Read raw PII without authorization |
| **Business owner** | Decide whether events still require application | Override security controls unilaterally |
| **Approver** | Approve IDs, destination, quotas, deadlines | Alter audit logs to hide outcomes |
| **Executor** | Run replay within approved boundaries | Widen destinations or raise quotas arbitrarily |
| **SRE / Security** | Monitor broker, ACLs, policies, incidents | Grant `administrator` access to routine consumers |
| **Reconciliation worker** | Reconcile UNKNOWN states against business DB | Re-publish autonomously without approval on timeout |

For financial/sensitive data, separate **requester** and **approver**. Lower-risk domains may streamline steps while still retaining an authoritative approver and traceable audit trail.

### 6.3. Replay Stop Conditions

Automatically halt/pause if:

- Approval window expires, or message/attempt budgets run out.
- Downstream consumers fail again or re-parking rate exceeds threshold.
- Downstream DB/APIs overload or p95 latency spikes.
- Consecutive publisher confirm NACKs/timeouts or `basic.return` spikes occur.
- DLX/main bindings drift from the approved manifest.
- An event ID or payload hash mismatch appears.
- Executor credentials lose privileges, approval is revoked, or policy shifts.

**Never treat “clicking Start” as blanket authority to replay until the queue hits zero.**

## 7. Durable Audit Ledger

`System.out.println("replayed")` is inadequate: processes crash, log files rotate/delete, and console output proves no approval chain. A minimal schema uses **three tables**: requests, attempts, and append-only audit events.

### 7.1. PostgreSQL DDL for Requests

```sql
CREATE TABLE replay_requests (
    request_id UUID PRIMARY KEY,
    source_vhost TEXT NOT NULL,
    source_queue TEXT NOT NULL,
    event_id TEXT NOT NULL,
    expected_sha256 CHAR(64) NOT NULL,
    target_exchange TEXT NOT NULL,
    target_routing_key TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN (
        'DRAFT', 'APPROVED', 'IN_PROGRESS', 'TARGET_CONFIRMED',
        'ACK_SENT', 'UNKNOWN', 'NEEDS_REVIEW', 'RECONCILED', 'CANCELLED'
    )),
    requested_by TEXT NOT NULL,
    approved_by TEXT,
    approved_at TIMESTAMPTZ,
    expires_at TIMESTAMPTZ NOT NULL,
    max_attempts INTEGER NOT NULL CHECK (max_attempts BETWEEN 1 AND 10),
    attempts_used INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (attempts_used >= 0 AND attempts_used <= max_attempts),
    CHECK (status <> 'APPROVED' OR approved_by IS NOT NULL)
);

CREATE INDEX replay_requests_active
    ON replay_requests (status, expires_at);
```

A single `replayRequestId` can scope **one event** in this minimal design. For batches, introduce `replay_request_items(request_id,event_id,hash,state)` to approve an explicit per-message manifest rather than matching broad regexes over arbitrary bodies.

### 7.2. Attempts Table

```sql
CREATE TABLE replay_attempts (
    attempt_id UUID PRIMARY KEY,
    request_id UUID NOT NULL REFERENCES replay_requests(request_id),
    attempt_number INTEGER NOT NULL CHECK (attempt_number > 0),
    event_id TEXT NOT NULL,
    started_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    target_confirmed_at TIMESTAMPTZ,
    source_ack_sent_at TIMESTAMPTZ,
    finished_at TIMESTAMPTZ,
    outcome TEXT NOT NULL CHECK (outcome IN (
        'STARTED', 'BLOCKED', 'RETURNED', 'NACKED', 'CONFIRMED',
        'ACK_SENT', 'UNKNOWN', 'FAILED'
    )),
    error_category TEXT,
    error_detail TEXT,
    UNIQUE (request_id, attempt_number)
);

CREATE INDEX replay_attempts_request
    ON replay_attempts(request_id, started_at);
```

`outcome=ACK_SENT` records **that the application issued source ACK**, not a RabbitMQ consumer-ACK receipt: AMQP has no confirmation packet saying the broker processed `basic.ack`. If that ACK is lost, the original parking message may redeliver.

### 7.3. Append-Only Audit Events

```sql
CREATE TABLE replay_audit_events (
    audit_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    request_id UUID NOT NULL REFERENCES replay_requests(request_id),
    attempt_id UUID REFERENCES replay_attempts(attempt_id),
    event_id TEXT NOT NULL,
    actor TEXT NOT NULL,
    action TEXT NOT NULL,
    payload_sha256 CHAR(64) NOT NULL,
    event_time TIMESTAMPTZ NOT NULL DEFAULT now(),
    details JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX replay_audit_event_lookup
    ON replay_audit_events (event_id, event_time);
```

Actions should cover `REQUESTED`, `VALIDATED`, `APPROVED`, `CLAIMED`, `PUBLISH_SENT`, `TARGET_RETURNED`, `TARGET_CONFIRMED`, `SOURCE_ACK_SENT`, `PUBLISH_UNKNOWN`, `BUSINESS_APPLIED`, `CANCELLED`, and `RECONCILED`. When events are cancelled or marked do-not-replay, **record the reason and actor too**.

For genuine immutability, grant the executor DB role only **`INSERT`/`SELECT`** without `UPDATE`/`DELETE` on the audit table, separating retention, backups, and DBA administration. Calling a table “append-only” guarantees nothing if every application role can delete rows.

### 7.4. Auditing Does Not Mean Copying Raw Bodies

Sample `details` JSON:

```json
{
  "sourceQueue": "lab.replay.parking",
  "targetExchange": "lab.replay.main",
  "targetRoutingKey": "order.created",
  "originalDeathReason": "rejected",
  "consumerVersion": "billing-2.4.1",
  "approvalRef": "CHANGE-1234",
  "confirmLatencyMs": 89,
  "bodyBytes": 122
}
```

Never store passwords, JWTs, PII, or raw payloads casually in `details`. If forensic bodies must be kept, retain an **encrypted, access-controlled object reference with retention policies** instead of duplicating raw payloads across audit rows.

## 8. Replay Request State Machine

A request must never transition to `DONE` immediately upon calling `basicPublish`.

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> APPROVED: reviewer approves
    DRAFT --> CANCELLED: ineligible
    APPROVED --> IN_PROGRESS: atomic claim
    IN_PROGRESS --> TARGET_CONFIRMED: confirm ACK + not returned
    IN_PROGRESS --> UNKNOWN: timeout / connection lost
    IN_PROGRESS --> NEEDS_REVIEW: payload/routing/approval mismatch
    TARGET_CONFIRMED --> ACK_SENT: client sends parking ACK
    TARGET_CONFIRMED --> UNKNOWN: unsure whether parking ACK succeeded
    ACK_SENT --> RECONCILED: queue + business state verified
    UNKNOWN --> NEEDS_REVIEW: reconciliation required
    NEEDS_REVIEW --> APPROVED: reviewer authorizes retry
    APPROVED --> CANCELLED: expired / revoked
    RECONCILED --> [*]
    CANCELLED --> [*]
```

### 8.1. Meaning of Each State

| Status | What Is Known | Next Step |
|---|---|---|
| `DRAFT` | Not yet authorized | Review, validate, approve, or cancel |
| `APPROVED` | Authorized within bounds | Assign executor, dry-run/canary |
| `IN_PROGRESS` | Claimed by a worker; attempt open | Block concurrent claims by other workers |
| `TARGET_CONFIRMED` | Broker confirm ACK received with zero mandatory return for this attempt | Persist audit durably before ACKing parking |
| `ACK_SENT` | Client transmitted parking ACK | Reconcile; ACK can still be lost, not final proof |
| `UNKNOWN` | Uncertain whether destination received or parking ACKed | Stop auto-retry; enter reconciliation |
| `NEEDS_REVIEW` | Validation failure, conflict, or human decision needed | Keep message quarantined cleanly |
| `CANCELLED` | Replay authorization void | Do not publish further |
| `RECONCILED` | Post-verification evidence obtained for source/target/business | Close request with actor and reason |

For batches, request-level `RECONCILED` must aggregate **every item**; never mark a batch done merely because 99/100 publishes confirmed.

### 8.2. Claims Must Be Durable and Race-Free

PostgreSQL transaction example:

```sql
BEGIN;

SELECT request_id, status, expires_at, max_attempts, attempts_used
FROM replay_requests
WHERE request_id = :request_id
FOR UPDATE;

-- Application checks:
-- status = 'APPROVED', expires_at > now(),
-- attempts_used < max_attempts, valid approver.

UPDATE replay_requests
SET status = 'IN_PROGRESS',
    attempts_used = attempts_used + 1,
    updated_at = now()
WHERE request_id = :request_id
  AND status = 'APPROVED'
  AND expires_at > now()
  AND attempts_used < max_attempts;

-- Require affected rows = 1; in same transaction:
-- INSERT replay_attempts(STARTED)
-- INSERT replay_audit_events(CLAIMED)
COMMIT;
```

This is **SQL transaction pseudocode** using placeholder `:request_id`; `BEGIN`/`COMMIT` are managed by service/JDBC code. Never hold a PostgreSQL row lock open across RabbitMQ publish timeouts; claim atomically, release the DB transaction, and then publish.

**Critical:** if a worker crashes while a request sits in `IN_PROGRESS`, **never automatically flip it back to `APPROVED` and re-publish on lease timeout**. Lease expiry signals **reconciliation needed**: the prior attempt may already have reached the target before the crash prevented recording the receipt.

### 8.3. Chronological Event Audit

Typical attempt timeline:

```text
2026-11-28T10:00:00Z  APPROVED            req=R by=reviewer
2026-11-28T10:02:01Z  CLAIMED             req=R attempt=A1
2026-11-28T10:02:01Z  PAYLOAD_VALIDATED   event=E hash=...
2026-11-28T10:02:02Z  PUBLISH_SENT        target=lab.replay.main
2026-11-28T10:02:02Z  TARGET_CONFIRMED    ack=true returned=false
2026-11-28T10:02:02Z  SOURCE_ACK_SENT     parking=lab.replay.parking
2026-11-28T10:02:06Z  BUSINESS_APPLIED    downstream confirms DB commit
2026-11-28T10:02:10Z  RECONCILED          owner closes request
```

This is an **illustrative timeline**, not live logs. In practice, `SOURCE_ACK_SENT` can happen while `BUSINESS_APPLIED` hasn't, or `TARGET_CONFIRMED` can persist while the client crashes before ACKing parking.

## 9. Safe Republishing: Confirms, Returns, ACKs, and Failure Gaps

### 9.1. Minimum Protocol Rules

When a worker manually consumes from parking:

1. Receive delivery with `autoAck=false` on the **source channel**.
2. Validate event ID, hash, schema, approval, and target allowlist.
3. Persist `CLAIMED`/`PUBLISH_INTENT` durably.
4. Publish **new message** to target exchange on a **separate publisher channel** with `confirmSelect()` and `mandatory=true`.
5. Monitor `basic.return` for **unroutable publishes**; wait for confirm ACK/NACK/timeout.
6. On target confirm ACK with zero returns, **persist `TARGET_CONFIRMED` durably**.
7. Send `basicAck` for the exact tag on the **source channel**.
8. Record `SOURCE_ACK_SENT` and later reconcile against business outcomes.

```mermaid
sequenceDiagram
    participant DB as Audit DB
    participant S as Parking source channel
    participant R as Replay worker
    participant P as Publisher channel
    participant X as Target exchange
    participant W as Work queue
    R->>DB: Claim APPROVED + audit STARTED
    S-->>R: basic.get / delivery, autoAck=false
    R->>R: Validate eventId/hash/schema/route
    R->>P: basic.publish(mandatory=true)
    P->>X: Fresh publish
    X-->>W: Route
    W-->>P: Broker confirms (via channel)
    P-->>R: ACK + no return
    R->>DB: Audit TARGET_CONFIRMED (commit)
    R->>S: basic.ack(originalTag,false)
    R->>DB: Audit SOURCE_ACK_SENT
```

**Note:** arrows from the work queue back to the publisher channel conceptually illustrate broker confirmation flow rather than exact wire-level AMQP frames.

### 9.2. `mandatory=true` and Publisher Confirms Answer Different Questions

- **`mandatory=true` + `basic.return`:** detects publishes that route to **zero queues** per broker rules.
- **Publisher confirm:** tells whether the broker ACKed/NACKed the publish on the channel.

**Confirm ACK does not guarantee routing reached every expected queue.** For instance, if a topic exchange binds Analytics yet lacks Billing's binding, the message still routes to Analytics with zero `basic.return`. Approved destinations therefore still need **topology/binding checks and consumer-group verification**.

### 9.3. Why Never ACK Parking Before Publishing?

```text
Wrong:
  basicAck(parkingTag)
  basicPublish(mainExchange, event)
  ... publisher channel drops connection
```

The message already vanished from parking while the new publish may never have arrived at the target—an **application-created at-most-once replay bug**.

### 9.4. Why Publish-Then-ACK Still Does Not Create Exactly-Once

```text
Publish to main succeeds, broker confirms ACK
    ↓
Worker crashes before ACKing parking
    ↓
Original parking delivery requeues / redelivers
    ↓
Next worker retries publishing the same event
    ↓
Main work queue can receive two copies of the same eventId
```

Because RabbitMQ publisher confirms and consumer ACKs **do not share an atomic transaction with PostgreSQL audits**, replay requires **idempotent downstream consumers**. Never work around this by generating a new `eventId` on the second attempt, which tricks consumers into treating it as a brand-new business event.

### 9.5. Crash Timing and Safe Actions

| Crash / Failure Point | Possible State | Safe Action |
|---|---|---|
| Before DB claim | No attempt started | Request remains eligible if valid |
| After claim, before fetching parking | Request `IN_PROGRESS`; item still in parking | Reconcile / verify unpublished before re-authorizing |
| After fetching parking, before publish | Unpublished; delivery requeues on channel close | Mark `UNKNOWN` unless state proven |
| After `basicPublish`, before confirm | Target **may already hold message** | Never ACK source; record `UNKNOWN` and reconcile |
| Confirm NACK | Broker did not confirm acceptance | Never ACK source; investigate then retry per policy |
| Mandatory return | Routed to zero queues | Never ACK source; fix binding/target |
| Confirm ACK, yet DB fails writing `TARGET_CONFIRMED` | Target likely received it; audit lacks receipt | Never ACK source; prioritize reconciliation (duplicates possible on retry) |
| After DB `TARGET_CONFIRMED`, before parking ACK | Target confirmed; parking copy remains | Do not call `DONE`; retrying can duplicate |
| After sending parking ACK, before writing `ACK_SENT` | Broker may have applied ACK | Post-verify; never forge `ACK_SENT` retroactively |
| After parking ACK, downstream fails | Message may DLX again off work queue | Track business outcome/DLQ; publish != applied |
| Business DB commits, work consumer ACK lost | Redelivery possible | Unique keys / idempotency block duplicate effects |

**`UNKNOWN` must be treated as a first-class state.** Whenever an AMQP outcome cannot be verified, **never guess `FAILED` or `SUCCESS`** just to auto-retry immediately.

### 9.6. Do Not Confuse the Different ACKs

| ACK | Where It Originates | What It Confirms |
|---|---|---|
| Replay publisher confirm | Broker → replay worker's publisher channel | New publish handled by broker per confirm semantics |
| Parking consumer `basicAck` | Replay worker → source channel | Original parking delivery marked complete |
| Work consumer `basicAck` | Business consumer → work channel | Business consumer settled delivery on target queue |
| Quorum DLX internal ACK | Internal broker transfer from quorum source | Dead-letter hop confirmed, **distinct from client replay** |

**Client-driven manual replay does not inherit quorum native at-least-once dead-lettering.** It acts as a fresh application publisher with its own failure boundaries.

## 10. Throttling, Canaries, Ordering, and Stop Policies

### 10.1. Canary Before Full Batch

A 10,000-message replay must never loop over all 10,000 immediately upon approval. Staged rollout example:

```text
Phase 0 — Dry-run:
  validate entire manifest (zero side effects)

Phase 1 — Canary 5 events:
  1 msg/s, concurrency=1, verify business outcomes

Phase 2 — Small batch 100:
  5 msg/s, concurrency=2, monitor returns/acks/latency/DLQ

Phase 3 — Remaining eligible items:
  ramp gradually within approved capacity and quotas

Phase 4 — Reconcile:
  verify every event, resolve UNKNOWNs, close request
```

These numbers are **illustrative**, not universal RabbitMQ/DB recommendations. Payment workflows may demand one-by-one execution with per-`orderId` checks.

### 10.2. Replay Adds Real Production Load

If the main queue receives 500 events/s normally and consumers top out at 550 events/s, replaying 100 extra events/s drives queue growth:

\[
\Delta backlog \approx 500 + 100 - 550 = 50\ \text{events/sec}
\]

Pace replay publish rates against **remaining downstream headroom** (consumers, DB, APIs)—not merely RabbitMQ ingestion speed. Monitor Ready/Unacked counts, DB p95 latency, connection pools, retries, disk/memory alarms, and re-park rates.

### 10.3. Parking Queue Order Is Not Automatically Business Order

Messages in parking can arrive out of original main-queue order due to concurrency, retries, TTLs, and requeues:

```text
Order ord-1:
  seq=3 entered parking first
  seq=2 entered parking later

Replaying in parking queue order:
  seq=3 → seq=2 (breaks causality)
```

For dependent events:

- Carry authoritative `aggregateId` and `sequence`/`version`.
- Group by business key, sort in causal order, or buffer gaps.
- Never replay `seq=3` ahead of `seq=2` if the contract forbids gaps.
- Versioned idempotent upserts work for snapshots, never for non-commutative deltas.

**Single Active Consumer or `prefetch=1` cannot fix order already scrambled inside parking prior to replay.**

### 10.4. When to Auto-Pause

Sample stop thresholds:

- Target `basic.return` > 0 during canary.
- Consecutive publisher confirm timeouts.
- Business consumer error rate > 2% over 5 minutes.
- DB p95 latency triples baseline.
- Newly replayed events bounce right back into parking.
- `UNKNOWN` items exceed operator reconciliation capacity.

Thresholds must reflect domain SLOs. Pausing must never delete audits or prematurely ACK remaining parking items.

## 11. Topology Design for Controlled Replay

To practice safely, separate failure storage from normal processing:

```mermaid
flowchart LR
    P["Lab publisher"] --> X{"lab.replay.main<br/>direct"}
    X --> W[("lab.replay.work")]
    W --> C["Business consumer"]
    C -->|"Permanent error: reject(false)"| W
    W --> D{"lab.replay.dlx<br/>direct"}
    D --> Q[("lab.replay.parking")]
    Q --> I["Review / approval"]
    I --> R["Replay executor<br/>manual ACK"]
    R -->|"Confirm + return check"| X
    R --> A[("Audit DB")]
    X --> C
```

### 11.1. Separate DLX/Parking from Automatic Retry Queues

Larger systems often separate tiers:

```text
Main exchange → Work queue
                    │
                    ├─ transient failure → Retry delay queues / scheduler
                    │                           │
                    │                           └─ returns to Work (bounded)
                    │
                    └─ permanent / exhausted → Parking DLQ
                                                  │
                                                  └─ manual approved replay
```

If TTL retries loop `Work → Retry → Work`, bound `maxAttempts`/deadlines to stop infinite loops. **Parking** requires human or audited policy approval—never auto-expiry back to work.

### 11.2. Broker Dead-Letter Transfer Guarantees

Messages move from Work to Parking via **internal RabbitMQ DLX**. On classic sources, that transfer is **at-most-once**, risking loss if the DLX/target fails. On **quorum sources**, you can enable **at-least-once dead-lettering** when prerequisites hold (`dead-letter-strategy=at-least-once`, `overflow=reject-publish`, version support).

However, **replaying from Parking back to Work via Java/Spring code is a fresh application publish**—not covered by internal DLX mechanics. It demands **publisher confirms, returns, manual source ACK, and idempotency** per section 9.

### 11.3. Target Must Be Clear per Business Consumer Group

If the main exchange fans out to multiple queues:

```text
Main exchange
  ├─ work.billing
  ├─ work.analytics
  └─ work.notification
```

Replaying old events to the main exchange delivers them again to **all three consumer groups**, even if only Billing failed—a major side-effect risk.

Depending on your contract:

1. Publish to a **dedicated replay exchange** bound solely to Billing's work queue.
2. Use a dedicated authorized replay routing key/binding targeting only the affected group.
3. If broadcasting is unavoidable, obtain **sign-off from all affected owners** and verify every consumer group is idempotent.

Never publish directly to the **default exchange** simply because you know a queue name unless operations approved that topology—bypassing service exchanges can violate routing contracts.

## 12. Java Client Lab — Creating a Cleanly Tracked Quarantined Message

Lab uses **Java 17+**, dependencies:

```xml
<dependencies>
    <dependency>
        <groupId>com.rabbitmq</groupId>
        <artifactId>amqp-client</artifactId>
        <version>5.26.0</version>
    </dependency>
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
        <version>2.18.3</version>
    </dependency>
    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <version>42.7.5</version>
    </dependency>
</dependencies>
```

These dependency versions are **sample pins**, not claims of latest releases or universal stack compatibility. Production projects follow tested BOMs and security patches.

Broker prerequisites:

- RabbitMQ AMQP 0-9-1 on `localhost:5672`.
- Vhost `rabbitmq_lab`, user `lab_student` granted least-privilege permissions for `lab.replay.*`.
- Environment variable `RABBITMQ_PASSWORD`.
- **Classic queue** for the source work queue so lab topology stays easy to observe.
- Dedicated PostgreSQL database for audits when running the executor next.

**Never run labs in production or delete/purge queues holding real data.** If an existing queue has differing arguments, redeclaring returns `PRECONDITION_FAILED`; pick a new lab name/vhost rather than deleting existing data.

### 12.1. Class for Topology Setup, Seeding, Parking, and Preview

Four modes:

```text
ReplayTopologyLab setup
ReplayTopologyLab seed
ReplayTopologyLab park
ReplayTopologyLab preview
```

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.HexFormat;
import java.util.Map;
import java.util.concurrent.atomic.AtomicBoolean;

public class ReplayTopologyLab {
    static final String MAIN = "lab.replay.main";
    static final String DLX = "lab.replay.dlx";
    static final String WORK = "lab.replay.work";
    static final String PARKING = "lab.replay.parking";
    static final String EVENT_ID = "evt-order-lab-9001";
    static final ObjectMapper MAPPER = new ObjectMapper();

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: setup|seed|park|preview");
        }
        ConnectionFactory factory = connectionFactory();
        try (Connection conn = factory.newConnection();
             Channel ch = conn.createChannel()) {
            switch (args[0]) {
                case "setup" -> setup(ch);
                case "seed" -> seed(ch);
                case "park" -> park(ch);
                case "preview" -> preview(ch);
                default -> throw new IllegalArgumentException(args[0]);
            }
        }
    }

    static ConnectionFactory connectionFactory() {
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (password == null || password.isBlank()) {
            throw new IllegalStateException("Missing RABBITMQ_PASSWORD");
        }
        ConnectionFactory f = new ConnectionFactory();
        f.setHost("localhost");
        f.setPort(5672);
        f.setVirtualHost("rabbitmq_lab");
        f.setUsername("lab_student");
        f.setPassword(password);
        f.setRequestedHeartbeat(20);
        return f;
    }

    static void setup(Channel ch) throws Exception {
        ch.exchangeDeclare(MAIN, BuiltinExchangeType.DIRECT, true);
        ch.exchangeDeclare(DLX, BuiltinExchangeType.DIRECT, true);

        // Work queue has DLX; parking has no TTL auto-replay.
        ch.queueDeclare(WORK, true, false, false,
                Map.of(
                    "x-queue-type", "classic",
                    "x-dead-letter-exchange", DLX,
                    "x-dead-letter-routing-key", "dead.order"
                ));
        ch.queueDeclare(PARKING, true, false, false, null);

        ch.queueBind(WORK, MAIN, "order.created");
        ch.queueBind(PARKING, DLX, "dead.order");
        System.out.println("Replay lab topology declared");
    }

    static void seed(Channel ch) throws Exception {
        AtomicBoolean returned = new AtomicBoolean(false);
        ch.addReturnListener((code, reason, exchange, key, props, body) -> {
            returned.set(true);
            System.err.println("RETURNED main publish: " + reason);
        });
        ch.confirmSelect();

        String body = """
                {"eventId":"evt-order-lab-9001",
                 "orderId":"ord-lab-9001",
                 "schemaVersion":1,
                 "eventType":"order.created.v1"}
                """;
        byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
        AMQP.BasicProperties props =
                new AMQP.BasicProperties.Builder()
                        .messageId(EVENT_ID)
                        .contentType("application/json")
                        .contentEncoding("utf-8")
                        .deliveryMode(2)
                        .build();

        ch.basicPublish(MAIN, "order.created", true, props, bytes);
        ch.waitForConfirmsOrDie(10_000);
        if (returned.get()) {
            throw new IllegalStateException("Seed was not routed");
        }
        System.out.println("Seed event=" + EVENT_ID);
        System.out.println("Expected SHA256=" + sha256(bytes));
    }

    static void park(Channel ch) throws Exception {
        GetResponse delivery = ch.basicGet(WORK, false);
        if (delivery == null) {
            System.out.println("No ready work message");
            return;
        }
        long tag = delivery.getEnvelope().getDeliveryTag();
        String id = delivery.getProps().getMessageId();
        if (!EVENT_ID.equals(id)) {
            ch.basicNack(tag, false, true);
            throw new IllegalStateException(
                    "Unexpected event on work queue: " + id);
        }

        // Simulate older consumer unable to handle schema;
        // broker dead-letters message to parking queue.
        ch.basicReject(tag, false);
        System.out.println("Parked event=" + id);
    }

    static void preview(Channel ch) throws Exception {
        GetResponse delivery = ch.basicGet(PARKING, false);
        if (delivery == null) {
            System.out.println("Parking queue empty");
            return;
        }
        long tag = delivery.getEnvelope().getDeliveryTag();
        try {
            byte[] body = delivery.getBody();
            JsonNode json = MAPPER.readTree(body);
            System.out.println(
                    "eventId=" + delivery.getProps().getMessageId());
            System.out.println(
                    "bodySha256=" + sha256(body));
            System.out.println(
                    "schemaVersion=" + json.path("schemaVersion"));
            Map<String, Object> headers =
                    delivery.getProps().getHeaders();
            System.out.println("x-death=" +
                    (headers == null ? null : headers.get("x-death")));
        } finally {
            // Lab: keep item in parking; note NACK/requeue is still
            // a delivery mutation—never use it to scan continuously.
            ch.basicNack(tag, false, true);
        }
    }

    static String sha256(byte[] body) throws Exception {
        return HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(body));
    }
}
```

### 12.2. Running the Lab in Sequence

1. `ReplayTopologyLab setup` — declare DLX, source work queue, parking queue, and bindings.
2. `ReplayTopologyLab seed` — publish **one** event with a stable ID and print its SHA-256.
3. `ReplayTopologyLab park` — consumer simulates failure and rejects with `requeue=false`.
4. `ReplayTopologyLab preview` — inspect event ID, hash, schema, and `x-death`, then return to parking.
5. Verify business DB/environment fix, then create an **approved request** using that exact event ID and SHA-256.
6. Only with valid approval, run the **executor** from section 13.

**Never run `seed` repeatedly without draining older items.** If queues hold leftover items, `park`/`preview` pop whichever item is next—there is no SQL `SELECT` by message ID.

### 12.3. Inspecting Topology via RabbitMQ CLI

For a broker container named `rabbitmq-lab`:

```powershell
docker exec rabbitmq-lab rabbitmqctl list_exchanges -p rabbitmq_lab name type durable
docker exec rabbitmq-lab rabbitmqctl list_bindings -p rabbitmq_lab source_name destination_name routing_key
docker exec rabbitmq-lab rabbitmqctl list_queues -p rabbitmq_lab name type consumers messages_ready messages_unacknowledged
```

This checks broker state, **not business audits**. Never treat `messages_ready=0` alone as proof a replay request is resolved.

## 13. Java Client — Replaying One Approved Message with PostgreSQL Audit

This section implements a **single-message / single-request executor** to keep blast radius small:

- Does not scan arbitrary parking messages automatically.
- Accepts no `--force` override flag.
- Allows zero executor-chosen exchanges/routing keys outside **DB request + allowlist**.
- Tracks state, attempt count, actor, and SHA-256 per request.
- ACKs the original delivery **only after confirm ACK + zero returns + DB recorded `TARGET_CONFIRMED`**.
- On timeout/unknown outcome, **never blindly auto-republishes immediately**.

### 13.1. Preparing an Approved Request

After running `ReplayTopologyLab preview`, an authorized reviewer inserts a corresponding request into the lab database. Below is **parameterized template SQL** (never run verbatim without supplying the real hash):

```sql
-- Execute via a SQL tool supporting named parameters,
-- or substitute :hash_tu_preview with the real SHA-256 digest.
INSERT INTO replay_requests (
    request_id, source_vhost, source_queue, event_id,
    expected_sha256, target_exchange, target_routing_key,
    status, requested_by, approved_by, approved_at,
    expires_at, max_attempts
) VALUES (
    '9439c28b-4d5e-4300-9f82-38888b35505e',
    'rabbitmq_lab', 'lab.replay.parking',
    'evt-order-lab-9001',
    :hash_tu_preview,
    'lab.replay.main', 'order.created',
    'APPROVED',
    'billing-operator',
    'billing-reviewer',
    now(),
    now() + interval '1 hour',
    2
);
```

In production, `approved_by` must be populated by an **authenticated approval service**, never filled in by an executor itself; maintain separation of duties and emit an `APPROVED` audit event. This SQL simply seeds manually reviewed test data.

**Preconditions before running:** `lab.replay.work` has a patched consumer (or can safely queue the item); prior lab queues contain only the test event; no other worker is simultaneously replaying the same request.

### 13.2. Executor with Permission Checks and Auditing

Environment variables: `RABBITMQ_PASSWORD`, `REPLAY_DB_URL` (e.g., `jdbc:postgresql://localhost:5432/replay_lab`), `REPLAY_DB_USER`, `REPLAY_DB_PASSWORD`. Uses the PostgreSQL JDBC driver and Jackson listed in section 12.

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicBoolean;

public class ReplayApprovedOnce {
    private static final ObjectMapper MAPPER = new ObjectMapper();
    private static final String ALLOWED_SOURCE = "lab.replay.parking";
    private static final String ALLOWED_EXCHANGE = "lab.replay.main";
    private static final String ALLOWED_KEY = "order.created";

    record Approval(
            UUID requestId, String sourceQueue, String eventId,
            String sha256, String exchange, String routingKey,
            int attemptNo) {}

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: ReplayApprovedOnce <approved-request-uuid>");
        }
        UUID requestId = UUID.fromString(args[0]);
        UUID attemptId = UUID.randomUUID();

        String url = required("REPLAY_DB_URL");
        String user = required("REPLAY_DB_USER");
        String pass = required("REPLAY_DB_PASSWORD");

        try (java.sql.Connection db =
                     DriverManager.getConnection(url, user, pass)) {
            Approval approval = claim(db, requestId, attemptId);

            ConnectionFactory factory =
                    ReplayTopologyLab.connectionFactory();
            try (com.rabbitmq.client.Connection mq =
                         factory.newConnection();
                 Channel source = mq.createChannel();
                 Channel publisher = mq.createChannel()) {
                execute(db, approval, attemptId, source, publisher);
            }
        }
    }

    static String required(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing " + key);
        }
        return value;
    }

    static Approval claim(
            java.sql.Connection db, UUID id, UUID attemptId)
            throws Exception {
        db.setAutoCommit(false);
        try {
            String sql = """
                SELECT source_vhost, source_queue, event_id,
                       expected_sha256, target_exchange, target_routing_key,
                       status, expires_at, attempts_used, max_attempts,
                       approved_by
                FROM replay_requests WHERE request_id = ? FOR UPDATE
                """;
            try (PreparedStatement ps = db.prepareStatement(sql)) {
                ps.setObject(1, id);
                try (ResultSet rs = ps.executeQuery()) {
                    if (!rs.next()) {
                        throw new IllegalStateException(
                                "Unknown replay request");
                    }
                    String status = rs.getString("status");
                    Timestamp expiry = rs.getTimestamp("expires_at");
                    int used = rs.getInt("attempts_used");
                    int max = rs.getInt("max_attempts");

                    if (!"APPROVED".equals(status)
                            || expiry == null
                            || !expiry.toInstant().isAfter(Instant.now())
                            || used >= max
                            || rs.getString("approved_by") == null) {
                        throw new IllegalStateException(
                                "Request not currently approved");
                    }

                    String vhost = rs.getString("source_vhost");
                    String queue = rs.getString("source_queue");
                    String exchange = rs.getString("target_exchange");
                    String key = rs.getString("target_routing_key");
                    if (!"rabbitmq_lab".equals(vhost)
                            || !ALLOWED_SOURCE.equals(queue)
                            || !ALLOWED_EXCHANGE.equals(exchange)
                            || !ALLOWED_KEY.equals(key)) {
                        throw new IllegalStateException(
                                "Destination/source outside allowlist");
                    }

                    Approval approved = new Approval(
                            id, queue, rs.getString("event_id"),
                            rs.getString("expected_sha256"),
                            exchange, key, used + 1);

                    try (PreparedStatement up = db.prepareStatement("""
                        UPDATE replay_requests
                        SET status='IN_PROGRESS',
                            attempts_used=attempts_used+1,
                            updated_at=now()
                        WHERE request_id=?
                        """)) {
                        up.setObject(1, id);
                        up.executeUpdate();
                    }
                    try (PreparedStatement ins = db.prepareStatement("""
                        INSERT INTO replay_attempts(
                            attempt_id,request_id,attempt_number,event_id,outcome)
                        VALUES (?,?,?,?,'STARTED')
                        """)) {
                        ins.setObject(1, attemptId);
                        ins.setObject(2, id);
                        ins.setInt(3, approved.attemptNo());
                        ins.setString(4, approved.eventId());
                        ins.executeUpdate();
                    }
                    appendAudit(db, approved, attemptId, "CLAIMED");
                    db.commit();
                    return approved;
                }
            }
        } catch (Exception error) {
            db.rollback();
            throw error;
        } finally {
            db.setAutoCommit(true);
        }
    }

    static void execute(
            java.sql.Connection db, Approval approval, UUID attemptId,
            Channel source, Channel publisher) throws Exception {
        GetResponse original =
                source.basicGet(approval.sourceQueue(), false);
        if (original == null) {
            updateOutcome(db, approval, attemptId,
                    "NEEDS_REVIEW", "BLOCKED", "PARKING_EMPTY");
            return;
        }

        long tag = original.getEnvelope().getDeliveryTag();
        boolean ackAttempted = false;
        boolean nackAttempted = false;
        boolean targetConfirmedDurably = false;
        try {
            try {
                validate(approval, original);
            } catch (Exception invalidPayload) {
                updateOutcome(db, approval, attemptId,
                        "NEEDS_REVIEW", "BLOCKED", "VALIDATION_FAILED");
                nackAttempted = true;
                source.basicNack(tag, false, true);
                return;
            }
            AtomicBoolean returned = new AtomicBoolean(false);
            publisher.addReturnListener(
                    (code, reason, exchange, routingKey, props, body) -> {
                        returned.set(true);
                        System.err.println(
                                "TARGET_RETURNED key=" + routingKey);
                    });
            publisher.confirmSelect();

            Map<String, Object> headers = new HashMap<>();
            headers.put(
                    "app-replay-request-id",
                    approval.requestId().toString());
            headers.put("app-replay-attempt", approval.attemptNo());
            headers.put("app-original-queue", approval.sourceQueue());

            AMQP.BasicProperties safeProps =
                    new AMQP.BasicProperties.Builder()
                            .messageId(approval.eventId())
                            .contentType("application/json")
                            .contentEncoding("utf-8")
                            .deliveryMode(2)
                            .headers(headers)
                            .build();

            appendAuditCommitted(
                    db, approval, attemptId, "PUBLISH_SENT");
            publisher.basicPublish(
                    approval.exchange(),
                    approval.routingKey(),
                    true, safeProps, original.getBody());

            publisher.waitForConfirmsOrDie(10_000);
            if (returned.get()) {
                updateOutcome(db, approval, attemptId,
                        "NEEDS_REVIEW", "RETURNED", "TARGET_RETURNED");
                // Do NOT ACK original; keep in parking.
                nackAttempted = true;
                source.basicNack(tag, false, true);
                return;
            }

            // Important: DURABLY RECORD target confirmed BEFORE
            // sending parking ACK; if DB fails, never ACK.
            updateOutcome(db, approval, attemptId,
                    "TARGET_CONFIRMED", "CONFIRMED", "TARGET_CONFIRMED");
            targetConfirmedDurably = true;

            ackAttempted = true;
            source.basicAck(tag, false);
            updateOutcome(db, approval, attemptId,
                    "ACK_SENT", "ACK_SENT", "SOURCE_ACK_SENT");
            System.out.println(
                    "Replay sent and audited; reconciliation still required");
        } catch (Exception error) {
            if (!ackAttempted && !nackAttempted && source.isOpen()) {
                try {
                    source.basicNack(tag, false, true);
                } catch (Exception nackFailure) {
                    error.addSuppressed(nackFailure);
                }
            }
            // Timeout/connection loss can occur after target acceptance.
            // Preserve CONFIRMED audit history if written; only mark
            // current status UNKNOWN so an operator reconciles.
            try {
                updateOutcome(db, approval, attemptId,
                        "UNKNOWN", "UNKNOWN",
                        targetConfirmedDurably
                            ? "SOURCE_ACK_OUTCOME_UNKNOWN"
                            : "PUBLISH_OUTCOME_UNKNOWN");
            } catch (Exception auditFailure) {
                error.addSuppressed(auditFailure);
            }
            throw error;
        }
    }

    static void validate(Approval approval, GetResponse source)
            throws Exception {
        byte[] body = source.getBody();
        if (body.length == 0 || body.length > 64 * 1024) {
            throw new IllegalArgumentException("Body size not approved");
        }
        if (!"application/json".equals(
                source.getProps().getContentType())) {
            throw new IllegalArgumentException("Content type mismatch");
        }
        if (!approval.eventId().equals(
                source.getProps().getMessageId())) {
            throw new IllegalArgumentException("Unexpected event ID");
        }

        String actualSha = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(body));
        if (!actualSha.equalsIgnoreCase(approval.sha256())) {
            throw new IllegalArgumentException("Payload SHA-256 mismatch");
        }

        JsonNode json = MAPPER.readTree(body);
        if (json == null || !json.isObject()
                || !json.path("eventId").isTextual()
                || !approval.eventId().equals(
                        json.path("eventId").asText())
                || !json.path("orderId").isTextual()
                || json.path("orderId").asText().isBlank()
                || !json.path("schemaVersion").isIntegralNumber()
                || !json.path("schemaVersion").canConvertToInt()
                || json.path("schemaVersion").intValue() != 1) {
            throw new IllegalArgumentException("Invalid event contract");
        }
    }

    static void appendAudit(
            java.sql.Connection db, Approval a, UUID attemptId, String action)
            throws Exception {
        try (PreparedStatement ps = db.prepareStatement("""
            INSERT INTO replay_audit_events(
                request_id,attempt_id,event_id,actor,action,payload_sha256)
            VALUES (?,?,?,'replay-executor',?,?)
            """)) {
            ps.setObject(1, a.requestId());
            ps.setObject(2, attemptId);
            ps.setString(3, a.eventId());
            ps.setString(4, action);
            ps.setString(5, a.sha256());
            ps.executeUpdate();
        }
    }

    static void appendAuditCommitted(
            java.sql.Connection db, Approval a, UUID attemptId, String action)
            throws Exception {
        appendAudit(db, a, attemptId, action);
        // JDBC autocommit=true after claim; INSERT persists durably
        // prior to basicPublish.
    }

    static void updateOutcome(
            java.sql.Connection db, Approval a, UUID attemptId,
            String requestState, String attemptState, String action)
            throws Exception {
        db.setAutoCommit(false);
        try {
            try (PreparedStatement ps = db.prepareStatement("""
                UPDATE replay_requests
                SET status=?, updated_at=now()
                WHERE request_id=?
                """)) {
                ps.setString(1, requestState);
                ps.setObject(2, a.requestId());
                ps.executeUpdate();
            }
            try (PreparedStatement ps = db.prepareStatement("""
                UPDATE replay_attempts
                SET outcome=?,
                    target_confirmed_at =
                      CASE WHEN ? = 'CONFIRMED'
                        THEN now() ELSE target_confirmed_at END,
                    source_ack_sent_at =
                      CASE WHEN ? = 'ACK_SENT'
                        THEN now() ELSE source_ack_sent_at END,
                    finished_at =
                      CASE WHEN ? IN ('ACK_SENT','UNKNOWN','BLOCKED','RETURNED')
                        THEN now() ELSE finished_at END
                WHERE attempt_id=?
                """)) {
                ps.setString(1, attemptState);
                ps.setString(2, attemptState);
                ps.setString(3, attemptState);
                ps.setString(4, attemptState);
                ps.setObject(5, attemptId);
                ps.executeUpdate();
            }
            appendAudit(db, a, attemptId, action);
            db.commit();
        } catch (Exception error) {
            db.rollback();
            throw error;
        } finally {
            db.setAutoCommit(true);
        }
    }
}
```

### 13.3. What Problem Does This Program Solve?

1. Processes **only one approved request** stored in the DB, never “consume the entire DLQ.”
2. Uses `SELECT ... FOR UPDATE` transitioning `APPROVED → IN_PROGRESS` atomically to block **two executors from claiming the same request**.
3. Validates source vhost/queue, `eventId`, SHA-256, content type, schema, and destination allowlist.
4. Constructs fresh AMQP properties preserving the original event ID and adding only allowlisted replay headers.
5. Publishes on a **separate publisher channel** with confirm mode and a mandatory return listener.
6. Persists `TARGET_CONFIRMED` durably **before ACKing parking**, preserving audit history when ACK outcomes turn ambiguous.
7. Stops auto-retrying on `UNKNOWN`; an operator reconciles and issues a fresh approval if warranted.

### 13.4. Limits to Understand Before Production Use

This is **reference code for one event/attempt**, not a production-hardened replay service:

- Does not pick arbitrary items out of a busy parking queue; `basicGet` reads the next ready item. If `eventId` differs, it NACK/requeues and **halts** rather than spinning in a scan loop.
- Omits reviewer UI authentication/authorization, approval signature verification, and RBAC DB enforcement.
- Omits distributed leases, supervisor sweeps reconciling `IN_PROGRESS` after worker crashes, and batch manifests.
- Return callbacks assume **one publish at a time on a dedicated publisher channel**; thousands of concurrent publishes need publish-sequence/request correlation and race testing.
- If the broker sends confirm ACK yet it drops in transit, timeout remains `UNKNOWN`—never coerce that into failure.
- If `basicAck` was sent yet writing the post-ACK audit fails, **`TARGET_CONFIRMED`** remains recorded and operators reconcile.
- Error categorization collapses non-return exceptions into `UNKNOWN`; production should distinguish `BLOCKED_VALIDATION`, `BROKER_NACK`, `DB_ERROR`, `CONNECTION_LOSS`, and `TIMEOUT` without losing evidence.
- If TTL/overflow/policies drop messages from parking while awaiting approval, the executor cannot recover them—maintain backups / quarantine indexes.
- Add connection pooling and structured logs/metrics after locking down safety semantics; **never optimize throughput before correctness**.

## 14. Spring AMQP — Proving Business Consumption of Replays and Deduplication

The Spring consumer below does **not** replace the approved executor in section 13. It plays the role of the **patched Billing Service**, receiving replayed messages from `lab.replay.work`, validating business state, committing to the DB, and ACKing each delivery.

Attaching `@RabbitListener` directly to the parking queue just to log payloads can cause an `AUTO` listener to **ACK/delete quarantined messages** when the method returns. **Never attach such an auto-consumer to parking in this lab.**

### 14.1. Spring Boot Dependencies and Configuration

A Spring Boot project needs `spring-boot-starter-amqp`, `spring-boot-starter-jdbc`, PostgreSQL JDBC driver, and Jackson (Spring Boot auto-configures `ObjectMapper` with the relevant starters).

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: rabbitmq_lab
    username: lab_student
    password: ${RABBITMQ_PASSWORD}
    listener:
      simple:
        prefetch: 4
        concurrency: 1
        max-concurrency: 1
  datasource:
    url: ${REPLAY_DB_URL}
    username: ${REPLAY_DB_USER}
    password: ${REPLAY_DB_PASSWORD}
```

**Distinction:** `prefetch=4` only caps unacked deliveries per consumer under standard RabbitMQ semantics. It is **not a replay rate limit**; the executor must throttle publishing independently.

### 14.2. Explicit MANUAL Listener Container

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ReplayBusinessConsumerConfig {
    @Bean
    SimpleRabbitListenerContainerFactory businessManualFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setPrefetchCount(4);
        factory.setConcurrentConsumers(1);
        factory.setMaxConcurrentConsumers(1);
        return factory;
    }
}
```

Spring `AcknowledgeMode.MANUAL` delegates ACK/NACK calls to listener code. Spring `AcknowledgeMode.AUTO` instructs the container to ACK after listener success per policy—**different** from AMQP `autoAck=true`.

### 14.3. Unique Constraints for Billing Business Logic

```sql
CREATE TABLE IF NOT EXISTS billing_processed_events (
    consumer_group TEXT NOT NULL,
    event_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_group, event_id)
);

CREATE TABLE IF NOT EXISTS billing_order_receipts (
    order_id TEXT PRIMARY KEY,
    created_from_event_id TEXT NOT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Both unique constraints serve distinct goals:

- `(consumer_group,event_id)` stops reprocessing **the same event** after lost ACKs or replay duplicates.
- `order_id` stops two distinct events from generating **two receipts** for one order when business rules allow only one.

If an order validly supports multiple invoices, key uniqueness by `invoiceId`/business entity rather than a singular unique `order_id`.

### 14.4. Transactional Service

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

record OrderCreatedEvent(String eventId, String orderId, int schemaVersion) {}

@Service
class BillingReplayService {
    private final JdbcTemplate jdbc;

    BillingReplayService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public String process(OrderCreatedEvent event) {
        int inserted = jdbc.update(
                """
                INSERT INTO billing_processed_events
                    (consumer_group, event_id, order_id)
                VALUES ('billing', ?, ?)
                ON CONFLICT (consumer_group, event_id) DO NOTHING
                """,
                event.eventId(), event.orderId());

        if (inserted == 0) {
            return "DUPLICATE";
        }

        jdbc.update(
                """
                INSERT INTO billing_order_receipts
                    (order_id, created_from_event_id)
                VALUES (?, ?)
                """, event.orderId(), event.eventId());

        // Processed marker and receipt share one DB transaction.
        // If receipt INSERT fails, the whole transaction rolls back.
        return "APPLIED";
    }
}
```

If real business logic invokes external payment APIs or sends emails outside the DB, PostgreSQL `@Transactional` **does not wrap** external side effects. Use provider idempotency keys, transactional outboxes, or saga/compensation patterns.

### 14.5. Listener Receiving and Processing Replayed Messages

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.dao.DataAccessException;
import org.springframework.stereotype.Component;

@Component
class BillingReplayListener {
    private final ObjectMapper mapper;
    private final BillingReplayService service;

    BillingReplayListener(
            ObjectMapper mapper, BillingReplayService service) {
        this.mapper = mapper;
        this.service = service;
    }

    @RabbitListener(
            queues = "lab.replay.work",
            containerFactory = "businessManualFactory")
    public void consume(Message message, Channel channel) throws Exception {
        long deliveryTag =
                message.getMessageProperties().getDeliveryTag();
        OrderCreatedEvent event;
        try {
            event = parseAndValidate(message);
        } catch (IllegalArgumentException invalid) {
            // Fixed contract error: work queue has DLX -> parking.
            channel.basicReject(deliveryTag, false);
            return;
        }

        try {
            String outcome = service.process(event);
            // Audits/reconciliation cross-check business DB,
            // never trusting replay headers alone as completion proof.
            System.out.printf(
                    "Billing %s event=%s order=%s%n",
                    outcome, event.eventId(), event.orderId());
        } catch (DataAccessException dbFailure) {
            // Demo: park for investigation on DB errors.
            // Production: bounded delayed retry/backoff if transient.
            channel.basicReject(deliveryTag, false);
            return;
        }

        // Transaction committed or duplicate already handled:
        channel.basicAck(deliveryTag, false);
    }

    private OrderCreatedEvent parseAndValidate(Message message) {
        if (!"application/json".equals(
                message.getMessageProperties().getContentType())) {
            throw new IllegalArgumentException("Expected JSON");
        }
        byte[] body = message.getBody();
        if (body.length == 0 || body.length > 64 * 1024) {
            throw new IllegalArgumentException("Invalid body size");
        }

        JsonNode root;
        try {
            root = mapper.readTree(body);
        } catch (JsonProcessingException parseError) {
            throw new IllegalArgumentException(
                    "Malformed JSON", parseError);
        }
        if (root == null || !root.isObject()
                || !root.path("eventId").isTextual()
                || root.path("eventId").asText().isBlank()
                || !root.path("orderId").isTextual()
                || root.path("orderId").asText().isBlank()
                || !root.path("schemaVersion").isIntegralNumber()
                || !root.path("schemaVersion").canConvertToInt()
                || root.path("schemaVersion").intValue() != 1) {
            throw new IllegalArgumentException("Invalid event schema");
        }

        String eventId = root.path("eventId").asText();
        String messageId =
                message.getMessageProperties().getMessageId();
        if (!eventId.equals(messageId)) {
            throw new IllegalArgumentException(
                    "Message ID/body event ID mismatch");
        }

        return new OrderCreatedEvent(
                eventId,
                root.path("orderId").asText(),
                root.path("schemaVersion").intValue());
    }
}
```

**Code significance:**

1. Initial processing returns `APPLIED` and commits the receipt.
2. Any duplicate replay sharing `eventId` returns `DUPLICATE` and ACKs without creating another receipt.
3. If a different `eventId` attempts a second receipt for the same `orderId`, the unique `order_id` constraint throws a conflict for operators to investigate.
4. Invalid schemas still route back to parking; if post-canary re-parking rises, the replay runner must **pause** rather than spinning infinitely.
5. Header `app-replay-request-id` is tracing metadata, **never a license to bypass Billing validation**.

### 14.6. Reconciling Outcomes Against the DB

Once a request reaches `TARGET_CONFIRMED`, verify:

```sql
SELECT event_id, order_id, processed_at
FROM billing_processed_events
WHERE consumer_group = 'billing'
  AND event_id = 'evt-order-lab-9001';

SELECT order_id, created_from_event_id, created_at
FROM billing_order_receipts
WHERE order_id = 'ord-lab-9001';
```

If both rows exist and satisfy business contracts, operators hold direct evidence **the consumer committed in DB**. If absent, the event may be queued/in-flight, DLXed back, or failed downstream—check logs, work/parking queues, and trace IDs.

**Never treat `messages_ready=0` on the work queue as sole proof of business success.**

## 15. Reconciliation: Handling `UNKNOWN` States Without Triggering a Retry Storm

### 15.1. Evidence Sources to Cross-Check

1. Request/attempt `CLAIMED`/`PUBLISH_SENT` audit rows.
2. Recorded publisher confirms/returns correlated by `attemptId`.
3. Does parking still hold the event, or was it ACKed?
4. Does main/work queue contain a message matching `eventId`/body hash? (Remember RabbitMQ queues offer no `SELECT` by ID.)
5. Does the business DB already contain a processed `eventId` row or business record?
6. Did a downstream DLQ re-catch the event, and with what `x-death` reason?
7. Did any other publisher/job emit the same ID in the same window?

### 15.2. Example: Investigating a Publish Timeout

```text
Audit:
  CLAIMED R/A1
  PUBLISH_SENT R/A1
  No TARGET_CONFIRMED

RabbitMQ:
  Parking still holds event E

Billing DB:
  processed_event E already exists
```

This signals the event **likely reached Billing and completed**, even though the executor timed out waiting for confirm. **Never republish E again** before reconciling and confirming idempotent safety. Mark the request `RECONCILED` with action “no further replay needed; business already succeeded,” backed by evidence and reviewer approval.

### 15.3. Example: Post-Confirm Yet Parking Still Holds the Message

```text
Audit: TARGET_CONFIRMED + SOURCE_ACK_OUTCOME_UNKNOWN
Parking: event E still present
Business DB: E already processed
```

The source ACK likely failed to reach the broker. On follow-up, **do not republish just to clean parking**. After verifying exact event ID/hash and business completion, operators run an **approved targeted cleanup/ACK procedure**, logging `RESOLVED_WITHOUT_REPUBLISH` while preserving audit evidence.

Cleanup tooling must verify the **exact target message**; never run `purge` across a whole queue just to clear one event.

### 15.4. If Business Has Not Run Yet, Can You Auto-Replay?

Never automatically. Verify:

- Reason for prior attempt failure (return, NACK, timeout, or target confirm).
- Remaining approval validity, attempt budget, route, schema, and payload hash.
- Whether the message might currently be sitting in the work queue awaiting consumption.
- Re-approve the request/attempt from `UNKNOWN` and log the decision rationale.
- Ensure downstream idempotency tolerates possible duplicates.

**Reconciliation is an audited business/operational step**, not a `while(!success) basicPublish(...)` loop.

### 15.5. Limits of Source-ACK Evidence

When the client calls `source.basicAck(tag,false)`, RabbitMQ sends no separate confirm packet for consumer ACKs. Thus `SOURCE_ACK_SENT` only proves **the client issued the ACK frame**. If the connection drops right then, broker state may differ.

To close the request:

1. Observe whether the source queue keeps redelivering the same event.
2. Verify business processed state.
3. Inspect downstream DLQs/parking for re-parked copies.
4. Record `RECONCILED` with verifier identity, timestamp, and evidence.

No single step creates exactly-once guarantees across all systems.

## 16. Operational Runbook for Replaying from Quarantine Queues

Recommended workflow for incidents involving critical messages—adapt per organizational permissions, environment, blast radius, and SLOs.

### 16.1. Before Authorization

- [ ] Identify **business owner** and event criticality.
- [ ] Verify exact producer, target exchange, bindings, queue, vhost, and consumer group.
- [ ] Collect manifest: event IDs, body fingerprints, schema versions, error reasons, parked timestamps, business keys, counts.
- [ ] Reconcile events **already processed** or manually compensated.
- [ ] Confirm root cause is fixed: schema compatibility, DB/API health, credentials, timeouts, or business data.
- [ ] Confirm no old deployment instances remain running that still reject the event.
- [ ] Classify items needing **transform**, **manual repair**, or **no replay**.
- [ ] Assess **per-aggregate ordering** constraints and side effects on other consumer groups.
- [ ] Obtain reviewer approval of scope, target allowlist, expiration, max attempts, and batch size.
- [ ] Execute side-effect-free dry-run; save controlled manifest/report output.

### 16.2. During Execution

- [ ] Run a **small canary** before opening full batches.
- [ ] Execute using least-privilege principal and approved request ID.
- [ ] Cap publish rate, concurrency, and in-flight messages.
- [ ] Log `CLAIMED` and `attemptId` per item prior to publish.
- [ ] Never copy raw `x-death`/TTL/headers blindly from quarantined items.
- [ ] Publish strictly through **approved target exchange/routing key**.
- [ ] Await confirms; check `mandatory` returns and target binding assumptions.
- [ ] Persist `TARGET_CONFIRMED` before ACKing original parking delivery.
- [ ] ACK exact delivery tag on source channel; never use `multiple=true` carelessly.
- [ ] Log `SOURCE_ACK_SENT` and correlate to business outcomes.
- [ ] Pause immediately if returns, unknowns, schema mismatches, error rates, or downstream overload cross thresholds.

### 16.3. After Execution

- [ ] Cross-check `eventId` across audit ledger, business DB, and live queue states.
- [ ] Audit duplicates/compensations and count any events that bounced back to parking.
- [ ] Handle `UNKNOWN` items via review workflow; never mass-republish automatically.
- [ ] Record per-item outcomes: `APPLIED`, `DUPLICATE_RESOLVED`, `BLOCKED`, or `NEEDS_REVIEW`.
- [ ] Close request as `RECONCILED` with owner/approval and evidence.
- [ ] Feed upstream schema/validation/retry bugs back as engineering follow-ups to curb future DLQ growth.
- [ ] Retain audits/manifests per policy; purge sensitive data per compliance schedules.

### 16.4. Pause Plans Differ from Rollbacks

**Pause** stops new publishes. It **does not undo** broker-confirmed messages and does not roll back committed DB transactions. If replay causes bad side effects:

1. Halt further publishing.
2. Identify the exact events and operations applied.
3. Run contract-defined **compensation** (e.g., issuing a new cancellation event) if business permits.
4. Never pretend a transaction was revoked by “deleting messages from the main queue.”
5. Log incident/change/audit details and compensation approvers.

For payments/invoices, compensation may require separate accounting workflows; **never reverse charges unilaterally by firing an unapproved event**.

### 16.5. Never Rely on `purge` to Clean Parking

`purge` deletes **every ready message** in a queue without filtering by ID and destroys investigative evidence. Even when most of a replay batch succeeds, parking may still hold:

- Unapproved items.
- `UNKNOWN` items.
- Items needing manual repair.
- Processed items awaiting reconciliation.

“Only a few messages remain in parking” is never a safe excuse to purge. Every cleanup must target **verified IDs with matching audit status**.

## 17. Access Control, Data Safety, and Replay Abuse Prevention

### 17.1. Least-Privilege Permissions on RabbitMQ

In production:

- Viewers/analysts should not automatically hold AMQP consume permissions over every DLQ body.
- Replay executors need **read** on quarantine and **write** on **approved exchanges**—not write across all exchanges/vhosts.
- Infrastructure teams own queue configuration, bindings, DLX policies, and admin roles; executors never alter routing rules.
- Target consumer groups read only their own queues; deny executors access to business DBs beyond reconciliation needs.

Configure RabbitMQ regex/vhost configure/write/read permissions alongside authentication, TLS, secret rotation, and logging. Never hardcode real credentials in source code or audit logs.

### 17.2. Access Control on PostgreSQL

Separate DB roles:

| Role | Suggested Privileges |
|---|---|
| `replay_viewer` | `SELECT` filtered metadata without arbitrary raw PII access |
| `replay_approver` | Create/update approvals via authenticated service |
| `replay_executor` | Claim approved requests, append attempts/audits, update outcomes |
| `audit_reader` | Read immutable audit history for compliance |
| `audit_admin` | Manage retention/backups under separate governance |

If the executor is allowed to `UPDATE replay_requests`, restrict it so it **cannot alter `approved_by`, `target_exchange`, or `expected_sha256`**. Production systems enforce this via authorized APIs, stored procedures/column privileges, and approval signatures rather than granting full table `UPDATE` and trusting client Java logic.

### 17.3. Quarantined Payloads May Contain Malicious Data

Messages in parking are **no more trustworthy** than external inputs. Replaying can reintroduce payloads carrying:

- Oversized or deeply nested JSON causing resource exhaustion.
- Broken schemas or mismatched binary content types.
- URLs triggering SSRF in business consumers.
- Reserved/spoofed tracing headers.
- Expired customer identifiers prohibited from further processing.

Enforce body size/depth caps, schema validation, source authentication, and header allowlists—**never turn replay into a bypass around validators or security controls**.

### 17.4. Tamper-Resistant Audit Trails

An append-only table is only step one. Strengthen with:

- Separated write/read roles prohibiting executors from deleting audits.
- Streaming audits to an **independent log sink** or WORM/object storage.
- Checksums/hashes and correlation IDs rather than one bare “OK” line.
- Time synchronization and identity-provider actor IDs.
- Legal retention and PII-deletion workflows.
- Periodic reconciliation across claims, publishes, confirms, ACKs, and business outcomes.

Never claim audits are “tamper-proof” if a DBA can delete rows silently without detection.

## 18. Monitoring Replay Runs

### 18.1. Minimum Recommended Metrics

| Metric | Purpose |
|---|---|
| `parking_messages_ready` and oldest event age | Track unresolved backlog needing intervention |
| `replay_requests{status}` | Monitor approved/in-progress/unknown/reconciled counts |
| `replay_attempts_total{outcome}` | Track confirmed/returned/nacked/unknown ratios |
| `replay_publish_rate` | Enforce main-pipeline ingress cap |
| `replay_confirm_latency` | Detect broker/target slowdown |
| `replay_returns_total` | Catch unroutable destinations |
| `work_messages_ready/unacked` | Watch backlog and consumer backpressure |
| `business_applied_total` | Measure genuine post-commit outcomes |
| `business_duplicates_suppressed_total` | Observe duplicate redeliveries/replays |
| `reparked_events_total` | Detect replayed items falling right back into parking |
| `replay_gap_age_seconds` | Track events waiting on out-of-order predecessors |
| `downstream_db_p95_ms` | Protect downstream DB during fast replays |

**Metric names are instrumentation suggestions**, not built-in RabbitMQ exporter series. Implement them in application telemetry with bounded-cardinality labels; **never put `eventId` in Prometheus labels**.

### 18.2. Sample Structured Audit Log

```json
{
  "service": "replay-executor",
  "action": "TARGET_CONFIRMED",
  "eventId": "evt-order-lab-9001",
  "replayRequestId": "9439c28b-4d5e-4300-9f82-38888b35505e",
  "attemptId": "b109f1cf-e0a9-4a96-8c4e-99354d53e79e",
  "sourceQueue": "lab.replay.parking",
  "targetExchange": "lab.replay.main",
  "targetRoutingKey": "order.created",
  "brokerConfirmed": true,
  "returned": false,
  "actor": "replay-executor",
  "at": "2026-11-28T10:02:02Z"
}
```

Never log `businessApplied=true` here: broker publish confirmation is **not** business commit.

### 18.3. Useful Alerts

- Any request lingering in `UNKNOWN` beyond the reconciliation SLA.
- `IN_PROGRESS` past lease window with no receipt.
- Any mandatory return during production replay.
- Canary re-parking rate breaching approved limits.
- Work queue backlog or DB latency passing safe caps.
- Critical payment events stuck in DLQ past deadline, even **a single message**.
- `TARGET_CONFIRMED` items lacking business outcomes past contract window.
- Any principal attempting to replay to non-allowlisted exchanges/keys.

Never rely solely on “DLQ depth > 1,000”; one quarantined high-value financial event can demand immediate action.

### 18.4. Reconcile Counts Without Mistaking Sums for Exact Proof

Example summary:

```text
100 approved items
  95 target confirmed
   3 blocked validation
   2 unknown

Among the 95 confirmed:
  90 business applied
   4 duplicate already processed
   1 still pending downstream
```

Never report “100% replay success” just because 95 publishes ACKed and 5 left parking. Surface **every distinct state** plus explicit ownership for the 1 pending and 2 unknown items.

## 19. Common Failure Table and Remediation

| Symptom | Likely Cause | Action |
|---|---|---|
| Replay confirms ACK yet Billing never receives event | Binding routes elsewhere or consumer not running | Check per-consumer-group topology and business status |
| RabbitMQ emits `basic.return` | Exchange exists with no matching queue binding | Never ACK parking; fix binding/key |
| `basicPublish` returns cleanly | Proves neither broker acceptance nor durability | Enable confirm mode and mandatory returns |
| Confirm wait times out | Broker may still have accepted publish | Record `UNKNOWN`; reconcile before retry |
| Same `eventId` reappears in parking after confirmed replay | Lost parking ACK or Billing rejected again | Reconcile DB/source/audit; never mint new event ID |
| Spring listener on parking logs once then item vanishes | Container AUTO ACK | Never auto-consume parking without audit/approval |
| Attempt 2 body differs from Attempt 1 | Unapproved transform or payload mutation | Verify SHA-256 and approval; block/review |
| `x-death.count=2` despite 5 app attempts | `x-death` tracks broker deaths, not all app retries | Maintain separate durable `replay_attempts` ledger |
| Replayed items loop back into DLQ | Root cause unfixed or old schema/consumer still live | Pause, classify, prevent cycle |
| Same `orderId` events apply out of order | Parking queue order diverges from causal order | Partition, buffer gaps, check sequences |
| Republishing to main makes Notification send duplicate emails | Main exchange broadcasts to multiple groups | Use targeted replay route or enforce global idempotency |
| Head of parking doesn't match approved event | Queues lack `SELECT` by ID | Halt, build manifest/index; never spin-requeue |
| `IN_PROGRESS` stays open too long | Worker crashed after claim | Flag for reconciliation; never auto-reset `APPROVED` |
| `TARGET_CONFIRMED` present, `ACK_SENT` missing | Crashed between DB commit and source ACK | Reconcile source; do not auto-republish |
| Target work queue full | Insufficient capacity/throttling; overflow rejected | Back off, pause replay, monitor producer confirms |
| DLQ TTL deleted items before review | Retention too short | Adjust retention/cold archive and early alerts |
| Old event passed business validity | Deadline expired | Cancel with reason; do not replay |
| Source parking lost quorum | Target/source quorum unavailable | Restore quorum; never purge |
| Replay runner ACKs wrong tag | Wrong channel or `multiple=true` | ACK exact channel/tag per delivery (`multiple=false`) |
| Single replayed event processed twice | Lost ACK/confirm or duplicate publish | Unique business keys / idempotent transactions |

**Accurate diagnosis begins at the failing boundary:** approval, routing, publisher confirmation, source ACK, or business outcome—not just the queue name.

## 20. Quarantine Replay Test Matrix

This matrix uses synthetic events on an isolated lab vhost/DB. **Never intentionally delete bindings, break quorum, mis-ACK, or purge production data to test.**

| ID | Scenario | Expected Behavior / Verification |
|---|---|---|
| T1 | Rejected without requeue on work queue with valid DLX | Message lands in parking with `x-death.reason=rejected` |
| T2 | Parking has failed message with no approval | Executor refuses publish; item and audit preserved |
| T3 | Approval expired | Refuses claim/publish; denial logged |
| T4 | Target exchange outside allowlist | Refuses publish even if requested in DB |
| T5 | Head parking message differs from approved `eventId` | Does not ACK; retains item; marks `NEEDS_REVIEW` |
| T6 | Body SHA-256 mismatches approved digest | Refuses replay; logs validation failure |
| T7 | Wrong `ContentType` or `schemaVersion` | Refuses replay; validators never bypassed |
| T8 | Dry-run over manifest | Zero side effects; source untouched |
| T9 | Unauthorized reviewer/actor | Cannot issue valid approval; denied attempt audited |
| T10 | Concurrent claim by two workers | Only one moves `APPROVED → IN_PROGRESS` |
| T11 | Worker crashes after claim, before publish | Reconcile `IN_PROGRESS`; never auto-retry on lease timeout |
| T12 | Publish to nonexistent exchange | Protocol/channel error; original unacked |
| T13 | Exchange exists, no matching binding | `mandatory`/`basic.return`; original stays in parking |
| T14 | Main exchange binds Analytics but lacks Billing | Confirm may ACK with no return; check approved group topology |
| T15 | Confirm ACK and zero returns | Persist `TARGET_CONFIRMED` before parking ACK |
| T16 | Broker confirm NACK | Do not ACK parking; log failure/`UNKNOWN` properly |
| T17 | Confirm timeout or disconnect right after publish | `UNKNOWN`; item may stay in parking and target may have copy |
| T18 | Confirm ACK arrives, yet audit DB unreachable | Do not ACK original; reconcile before retry |
| T19 | Crash after `TARGET_CONFIRMED`, before parking ACK | Original redelivers; downstream dedupes |
| T20 | Parking ACK sent, `ACK_SENT` audit fails | `TARGET_CONFIRMED` remains; reconcile required |
| T21 | Original parking ACKed, target consumer not run yet | Replay lacks business outcome; never mark complete |
| T22 | Billing commits transaction, work ACK lost | Redelivery suppressed by unique event ID |
| T23 | Replay same `eventId` twice | Processed table applies effect once |
| T24 | Mutating `eventId` to dodge dedupe | Blocked by contract; business event ID stays constant |
| T25 | Original message carries `x-death` | Archive in audit DB; never copy blindly into republish |
| T26 | Original message has stale expiration | Never copy stale TTL; pick approved replay TTL |
| T27 | Message carries `CC`/`BCC` targeting extra queues | Strip non-allowlisted routing headers |
| T28 | Two same-aggregate events replayed out of sequence | Version/gap guard prevents corrupt state |
| T29 | Canary re-parks immediately | Auto-pause and inspect consumer/schema |
| T30 | Replay rate > downstream capacity | Backlog grows; throttle/circuit-breaker engages |
| T31 | Approval revoked mid-batch | Stop claiming new items cleanly |
| T32 | Quorum DLQ loses majority | Restore availability; never purge/delete |
| T33 | Parking TTL expires prior to review | Flag retention gap; never claim replayed |
| T34 | Batch of 100 has 2 `UNKNOWN` items | Never mark batch `SUCCESS`; reconcile per item |
| T35 | Business DB already processed event pre-replay | Mark duplicate/resolved with zero repeat side effect |
| T36 | Main exchange broadcasts to multiple consumer groups | Require multi-owner sign-off or targeted replay exchange |
| T37 | Operator runs `purge` after one replay | Rejected: loses unreviewed/unreconciled items |
| T38 | Runner immediately retries on confirm timeout | Rejected until reconciled; duplicate risk |
| T39 | Body transformed while approval still holds old hash | Fails validation; require transform approval |
| T40 | Replayed message hits DB outage on work consumer | Retry/park per policy; no infinite tight loop |
| T41 | Event is an absolute snapshot | Versioned upsert allowed per contract; still audited |
| T42 | Event is a money/inventory delta | Never skip predecessors; enforce order/reconciliation |
| T43 | Old and new workers consume work concurrently | Canary may still fail; verify deployment rollout |
| T44 | Actor modifies target after approval sign-off | Signatures/immutable manifests/column ACLs catch tampering |
| T45 | Logs expose sensitive payload bodies | Fails security review; log safe metadata only |

### 20.1. Testing Recoverable Faults Without Destroying Data

Two tests safer than breaking broker nodes:

**Test A — Missing binding in lab vhost:** create a dedicated test exchange with no queue bound and attempt a `mandatory=true` replay publish. Observe `basic.return`, confirm, and confirm **the parking item stays unacked**. Fix the binding and run a **newly approved attempt** rather than infinite auto-retries.

**Test B — Simulating timeout/`UNKNOWN`:** in an isolated integration test, use a controlled stub/proxy to block confirm delivery back to the executor after send. Verify `UNKNOWN` is persisted, parking stays unacked, and reconciliation intervenes—never assuming “missing ACK” means the broker rejected the message.

### 20.2. Verifying Against the Business Database

Run `ReplayTopologyLab seed/park`, insert an approval, run `ReplayApprovedOnce`, and run the Spring consumer. If the same `eventId` replays again under a controlled drill:

```sql
SELECT event_id, COUNT(*)
FROM billing_processed_events
WHERE consumer_group = 'billing'
GROUP BY event_id;

SELECT order_id, COUNT(*)
FROM billing_order_receipts
GROUP BY order_id;
```

Thanks to primary/unique constraints, the same event yields one processed row and the order yields one receipt in this model. **That still does not prove end-to-end exactly-once** if external APIs/emails exist; test external side effects separately.

### 20.3. Reporting Expectations vs. Live Runs

Record for each testcase:

```text
test_id
rabbitmq_version / queue_type
request_id / attempt_id / event_id
initial_source_state / target_binding
fault_injected
expected_publish_confirm / return
expected_source_ack_behavior
observed_source_target_counts
observed_business_outcome
audit_assertions
result PASS/FAIL
```

“Expected” outcomes here reflect design expectations, **not live runs executed on a student cluster**. Record actual observations, timestamps, and environment metadata during practice to avoid misreading leftover items from prior runs.

## 21. Practice Exercises with Answers

### Exercise 1 — Preserve or Mint New Message ID?

An event with `eventId=E100` landed in parking due to schema incompatibility. After patching the consumer, an operator replays it with `messageId=E200` so the consumer “won't treat it as a duplicate.”

**Answer:** Wrong. For the same business event, preserve `E100` and assign distinct `replayRequestId`/`attemptId`. Minting a new business ID can trigger duplicate business side effects.

### Exercise 2 — Publisher Confirms vs. Routing

A replay worker calls `basicPublish` without throwing an exception, yet the main work queue remains empty.

**Question:** Can you declare the publish successful?

**Answer:** No. Enable confirms plus `mandatory=true`/returns, verify routing keys, exchanges, and **bindings for the exact consumer group**; no local exception proves only that the client enqueued the frame locally.

### Exercise 3 — Confirm ACK Accompanied by Return

The target exchange exists with zero bindings; the broker sends `basic.return` and then confirm ACK.

**Answer:** Do not ACK parking. Confirm ACK and return do not contradict each other: the broker processed the publish, yet it **routed to zero queues**. Fix topology/approval and retry cleanly.

### Exercise 4 — Crash Between Confirm and Source ACK

The broker confirmed the replay publish, and the worker crashed before ACKing parking.

**Question:** What can the next worker encounter?

**Answer:** Parking can redeliver the original while the target work queue already holds the replay. Republishing creates duplicates—reconcile `eventId` and enforce idempotency.

### Exercise 5 — Publish Timeout

`waitForConfirmsOrDie(10_000)` times out. An operator immediately declares `FAILED` and retries 10 times.

**Answer:** Wrong. The broker may have persisted the publish while the confirm got lost. Record `UNKNOWN`, keep original unacked, reconcile, and authorize a fresh attempt only if justified.

### Exercise 6 — Using `x-death.count` as Attempt Budget

A message shows `x-death.count=1` even though the executor republished it three times.

**Answer:** Expected. `x-death` tracks broker dead-letter events per queue/reason and **never counts application-level publishes**. Track attempts in durable `replay_attempts`.

### Exercise 7 — Replay with Modified Body

In parking, body SHA-256 is `H1`; the executor transforms the JSON to body `H2` for a newer consumer.

**Question:** Can you reuse the old approval signed for `H1`?

**Answer:** No. Transforms require version/provenance and explicit approval for `H2`, retaining both hashes and justification; if semantics change, consider a distinct compensating event.

### Exercise 8 — Unintended Broadcast

The main exchange routes `order.created` to Billing, Notification, and Analytics. Only Billing failed and needs replay.

**Answer:** Republishing to main replays to Notification and Analytics as well. Route through an approved targeted replay exchange/key or confirm all other consumers are idempotent with their owners' approval.

### Exercise 9 — Queues Lack `SELECT` by ID

Parking holds 1,000 messages. You must replay `E500`, yet `basicGet` returns `E001`.

**Answer:** Do not spin in a hot `basicGet` → `NACK(requeue=true)` loop hunting for `E500`. Use a quarantine index/manifest with controlled draining/classification, or partitioned parking queues/storage.

### Exercise 10 — ACKing Before Auditing

Executor confirms publish, ACKs parking, and then tries writing the audit DB—which turns out unreachable.

**Answer:** Operational history is lost once the original leaves parking. Persist `TARGET_CONFIRMED` in the durable ledger before ACKing, then write `SOURCE_ACK_SENT`. Without 2PC, reconciliation remains necessary.

### Exercise 11 — Does `ACK_SENT` Guarantee Removal from Parking?

Executor writes `SOURCE_ACK_SENT`, yet the connection drops while transmitting `basicAck`.

**Answer:** Not guaranteed. RabbitMQ provides no consumer-ACK confirmation; the original can redeliver. `ACK_SENT` means “client requested ACK,” requiring reconciliation.

### Exercise 12 — Replaying an Out-of-Order Delta

Quarantine holds `stock.decrement(seq=5)` while projections sit at `seq=3` and `seq=4` is still missing.

**Answer:** Never apply `seq=5` blindly. Recover `seq=4`, hold `seq=5` in a durable gap buffer, or follow the state-machine causal contract.

### Exercise 13 — Canary Overloads DB

A replay runner adds 200 msg/s while normal consumers run near capacity. Ready depth and DB p95 triple.

**Answer:** Pause/throttle immediately, lower concurrency/rate, and protect normal traffic and downstream SLOs. Never crank prefetch up blindly to force throughput.

### Exercise 14 — Outdated/Resolved Payment Message

The DLQ contains an invoice-creation event already resolved manually by an operator.

**Question:** Should you replay it just to “clean up the DLQ”?

**Answer:** Never without reconciliation. Once business completion is verified, mark it resolved/duplicate with evidence and clean up specifically by event ID—never republish or purge the whole queue.

### Exercise 15 — Cancelling a Partially Sent Batch

Out of 500 messages, 80 confirmed before discovering the new consumer has a bug.

**Answer:** Pausing cannot undo the 80 confirmed publishes. Reconcile those 80 events, compensate per business policy if permitted, preserve attempt audits, and halt the remaining 420 items by revoking approval.

### Exercise 16 — Permission Design

A replay executor only needs to read parking and publish to one exchange, yet the team considers granting `administrator` for convenience.

**Answer:** Never do that. Grant read strictly on parking, write on the approved target exchange, and DB privileges limited to claiming/appending audits. Keep approval and security roles separate so the executor cannot tamper with targets or hashes.

## 22. Quick Review Questions

**Q1.** Is “replay from DLQ” a status flip on a message or a fresh publish?

**A:** In application workflows, a worker **consumes the quarantined message and publishes a new message** to the approved target exchange/queue, then ACKs the original once sufficient evidence exists. There is no atomic AMQP “move.”

**Q2.** Should you attach an `AUTO` `@RabbitListener` to parking simply to log every message?

**A:** No. The container can ACK and erase items from parking when the listener returns, destroying unreviewed evidence.

**Q3.** Why is approval mandatory before replaying?

**A:** Replays re-trigger business side effects, impact peer consumer groups, and touch sensitive payloads—requiring accountable owners, scope, targets, deadlines, quotas, and audits.

**Q4.** Are `eventId` and `attemptId` the same?

**A:** No. `eventId` remains stable for the business event; `attemptId` is minted fresh per publish attempt to correlate confirms.

**Q5.** Why store the body's SHA-256?

**A:** To prove the replayed payload matches what was approved; it replaces neither schema validation nor reviewer authorization.

**Q6.** Should stale `x-death` and `expiration` headers be copied onto the new publish?

**A:** Never blindly. `x-death` belongs to earlier broker history, and stale TTL can instantly expire the replayed item. Build properties from an allowlist.

**Q7.** Does a publisher confirm ACK prove Billing created the invoice?

**A:** No. It verifies broker publish handling; business consumer DB commit/outcome must be verified separately.

**Q8.** What do `mandatory=true` and returns solve?

**A:** Catching messages routed to zero queues. You still must verify routing targets the **intended consumer group** on multi-binding exchanges.

**Q9.** If a confirm times out, can we treat the publish as failed?

**A:** No. The outcome is indeterminate; record `UNKNOWN` and reconcile before authorizing retries.

**Q10.** Why must original ACK follow `TARGET_CONFIRMED`?

**A:** ACKing before publish confirmation risks dropping the message if the target never received it. Persisting confirmed state first also preserves audit proof across crashes.

**Q11.** Does ACKing parking receive its own confirm packet?

**A:** No consumer-ACK confirmation equivalent to publisher confirms exists. Sending `basicAck` does not prove broker receipt across connection failures.

**Q12.** How can one event appear twice in the work queue after replay?

**A:** Target accepted the replay yet parking ACK got lost, or a publisher retried after confirm timeout—requiring consumer idempotency.

**Q13.** Does `x-death.count` report total replay attempts?

**A:** No. It records broker dead-letter events per queue/reason, missing manual republishes and failure windows.

**Q14.** Can you fetch an arbitrary `eventId` from a DLQ using `basicGet`?

**A:** No random query by message ID exists. `basicGet` pops the next ready message; rely on manifests/indexes or controlled drain workflows.

**Q15.** If Billing already processed an event cleanly, should you mint a new ID to replay it?

**A:** No. Mark resolved/duplicate after verifying business state; a new ID risks duplicate side effects.

**Q16.** Can a dry-run publish or ACK messages?

**A:** No. It validates metadata, schemas, routing, approvals, and projections with zero side effects.

**Q17.** What happens if replay adds 100 msg/s when consumers only have 50 msg/s headroom?

**A:** Backlog grows; throttle/canary carefully and watch DB/work queues rather than just broker ingress speed.

**Q18.** Why shouldn't you blindly replay messages in parking-queue order?

**A:** Retries and dead-lettering scramble causal order; aggregate streams require sequence/version validation and gap buffering.

**Q19.** After hitting Pause, can you roll back 100 already-confirmed publishes?

**A:** No. Pausing stops future publishes; applied events require contract-level reconciliation or compensation.

**Q20.** Which keys belong in the audit ledger?

**A:** At minimum `eventId`, `requestId`, `attemptId`, actor, approval, source/target, payload hash, status, timestamps, confirm/return/ACK outcomes, and business outcome reference.

**Q21.** If the audit DB goes down right after target confirm, should you ACK parking anyway to keep it clean?

**A:** No, when auditing before ACK is mandatory. Retain the original, flag for reconciliation, and tolerate duplicates if retried later.

**Q22.** Should you use `multiple=true` to batch-ACK multiple confirmed parking messages?

**A:** Not casually. Cumulative `basicAck(tag,true)` can settle items that weren't eligible. Settle per delivery (`multiple=false`) or engineer very strict coordinators.

**Q23.** An exchange binds two queues, and only one accepts the message. Does `basic.return` detect the missing queue?

**A:** Not reliably. Returns fire when routing matches **zero queues**; if one queue matches, verify intended targets independently.

**Q24.** If a request stays `IN_PROGRESS` too long, should another worker reset it to `APPROVED` automatically?

**A:** No. The prior worker may have published cleanly before crashing; reconcile first before approving any retry.

## 23. References

Guarantees across RabbitMQ, Java Client, and Spring AMQP depend on broker/client versions and queue types; cross-check official documentation:

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK/NACK, delivery tags, publisher confirms, unknown outcomes, cumulative `multiple` semantics.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): `mandatory`, `basic.return`, unroutable messages, publisher reliability.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): DLX/DLQ, `x-death`, routing, dead-letter causes, policies, and forwarding safety.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): quorum at-least-once DLX, delivery limits, retries, quorum constraints.
- [RabbitMQ — Time-To-Live and Expiration](https://www.rabbitmq.com/docs/ttl): message TTL, queue TTL, caveats when used for retry delays.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): bounding outstanding deliveries under manual ACK.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): failure windows, retransmission, network partitions, and duplicates.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): `basicGet`, `basicConsume`, confirms/returns, connection/channel lifecycles.
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams): Stream Protocol retention/offsets/replay; never confuse work-queue redrive with stream offset replay.
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): manual/AUTO/NONE ACK modes, concurrency, prefetch, error handling.
- [Spring AMQP — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): listener error handling, reject without requeue, schema failures.
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): confirms, returns, `CorrelationData`, and publish reliability.
- [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): transactions/locking and concurrent access for audits/claims.
- [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html): `SELECT ... FOR UPDATE` and row locks.

### 23.1. What to Verify When Upgrading Versions

| Component | What to Verify |
|---|---|
| RabbitMQ broker | DLX source queue type/strategy, routing/permissions, confirms/returns, resource alarms |
| Java Client | API and callback ordering, reconnect/recovery, channel sharing/thread safety |
| Spring AMQP | Active listener container factory, MANUAL/AUTO ACK, error handlers, publisher confirms |
| PostgreSQL | Transaction manager, row locks, unique constraints, audit role privileges |
| Event contract | Stable `eventId`, schema versions, causal sequence, transform policy |
| Operations | Approval workflow, canary thresholds, replay batching/leases/reconciliation, retention |

**This lesson was authored as a study guide, not as output from a live compiled/executed run.** Test sample code against your actual Java/RabbitMQ/Spring/PostgreSQL versions—especially across failure windows—before replaying critical business messages.

## 24. Summary

**Replaying messages from quarantine is a governed workflow backed by permissions, state transitions, and evidence—never “drain the DLQ and throw everything back to main.”** Always confirm **root causes are fixed, business state checked, schema valid, `eventId` preserved, payload fingerprints matched, causal order respected, and target allowlisted**. A replay request carries an owner, approver, deadline, quota, canary, and stop rules; every attempt carries an ID and **durable audit trail**.

With RabbitMQ Java Client or Spring AMQP, safe replay requires **manual consume/ACK**, **publisher confirms + mandatory returns**, **persisting `TARGET_CONFIRMED` before ACKing parking**, and **reconciling `SOURCE_ACK_SENT` against broker and business state**. Because no default atomic transaction binds PostgreSQL, republishing, and consumer ACKs, systems must accept **UNKNOWNs, duplicates, bounded retries, and idempotent downstream consumers**—never claiming end-to-end exactly-once processing.

Keep the **business `eventId`** intact, track separate `replayRequestId`/`attemptId` values, avoid blindly copying `x-death`/TTL/headers, and never use `purge` to hide unresolved items. A complete operational cycle ends only when **you know what the broker confirmed, what actually executed in business state, and what still awaits accountable human reconciliation**—never simply when quarantine hits zero.
