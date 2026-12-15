# Message replay protection — Requirements specification for message replay protection

## 1. Security objective

**Replay protection** consists of requirements preventing a previously created or accepted message from being reused to produce side effects exceeding permitted counts, lifetimes, or scope.

For example, `orders-service` sends a message reserving two items for an order. Copies of the message can appear due to retries, broker redeliveries, storage replays, or deliberate duplication of a valid message. If the consumer reserves two more items upon each receipt, one business request can create multiple side effects.

A replayed message can still carry a valid signature. An encrypted channel and an authenticated sender likewise do not by themselves prove that the message's effect has not already been executed.

In the security-requirements specification module, the specification must answer:

> Who may issue the message, within what scope and timeframe is it valid, which unit may be processed only once, where is deduplication state stored, and how is the side effect committed?

After this lesson, readers will be able to:

- Distinguish authenticity, freshness, and effect uniqueness.
- Design envelope contracts, identifiers, and replay-protection scopes.
- Specify deduplication state updates consistent with business data.
- Handle duplicate, out-of-order, expired, and unknown-outcome messages.
- Write test criteria for multiple consumer replicas, partial failures, and controlled replay.

Timeframes and limits in this lesson belong to a hypothetical system. They illustrate how to write measurable requirements, not default configurations for every protocol.

## 2. Guarantees that must not be confused

| Guarantee | Question answered | What remains unproven |
|---|---|---|
| Origin auth and integrity | Did the message come from an accepted source and remain unmodified in protected scope? | That the message has never been received or processed before. |
| Channel security | Is the connection protected per communication profile? | That valid data is not redelivered at the application layer. |
| Freshness | Does the message lie within the accepted time window? | That two copies do not arrive within that same window. |
| Deduplication | Has this identifier already been accepted by the consumer within scope? | That a new identifier does not represent the same business obligation. |
| Business idempotency | Does repeating the same logical operation create extra side effects? | That every message has a valid origin and proper authorization. |
| Ordering | Are messages processed under sequencing rules? | That each effect occurs only once or that messages are unforged. |

Scenarios to include in the threat model:

- Copying a valid message and re-sending it while still unexpired.
- Broker redelivery because an acknowledgement was lost after the consumer committed.
- Two replicas receive copies concurrently and both see no prior processing record.
- Reusing an old `message_id` with different content, or changing `message_id` for the same operation.
- Replaying old messages from a dead-letter queue while bypassing time checks.
- Losing deduplication state after a restart or backup restore.
- Exploiting sequence-number resets or record expirations to generate additional side effects.

Not every duplicate is an attack. The contract must let the system handle legitimate retries while preserving business invariants.

## 3. Envelopes must protect usage context as well

### 3.1. Critical fields

Suppose a message instructs `inventory-service` to reserve stock for an order:

| Logical field | Meaning |
|---|---|
| `protocol_version` | Version of representation and verification rules. |
| `message_type` | Action type, such as `reserve_inventory`. |
| `producer_id` | Originating source identity, reconciled against authentication evidence. |
| `audience` | Service or logical consumer group permitted to receive it. |
| `tenant_id` | Data scope of the operation; must undergo authorization checks. |
| `message_id` | Identifier of a logical message and its redeliveries. |
| `business_operation_id` | Identifier of the business operation, such as the order's stock reservation. |
| `issued_at` and `expires_at` | Issuance and expiration timestamps per time convention. |
| `payload` | Data to process or immutable content reference. |
| Authentication evidence | Mechanism allowing verification of origin and protected fields. |

Fields governing scope, time, identity, and content must be integrity-protected per profile. Signing only the payload while leaving `audience` or `message_id` modifiable is insufficient.

If the payload references external data, bind a version or content fingerprint per business rules. A signed path does not by itself make data at that path immutable forever.

### 3.2. Do not trust self-declared identities

`producer_id` must match the principal verified via the approved mechanism. Even a signed `tenant_id` must lie within the scope the producer is allowed to affect.

Verification key sources and algorithms must be restricted by server policy. Never let unverified content pick an arbitrary URL to fetch keys or downgrade verification.

Data must be parsed within size and structural bounds before performing expensive work. In the example profile, total message size must not exceed 64 KiB.

### 3.3. Representation and fingerprints

Signer and verifier must agree on protected bytes or canonical representation. Never assume two JSON payloads are interpreted identically by different components unless canonicalization rules are defined.

To detect the same `message_id` with differing content, store a fingerprint of verified semantic fields. The fingerprint must cover source identity, audience, tenant, type, business identifier, timestamps, and payload per profile.

Transport metadata such as broker delivery tags or retry counts must not alter the logical message identity. Signatures themselves may vary across encodings in some schemes; rules for recognizing identical content must be explicitly defined rather than arbitrarily comparing whole transport frames.

## 4. Timestamps, nonces, and sequence numbers

### 4.1. Timestamps bound age; they do not stop in-window duplicates

The illustrative profile specifies:

- `expires_at` must be strictly greater than `issued_at`.
- Declared validity span is at most ten minutes.
- Allowed clock skew is at most 30 seconds per verification rules.
- A previously unaccepted message may be accepted for new work only while inside the valid window.

Illustrative timing rule at admission decision:

~~~text
issued_at - 30 seconds <= server_time <= expires_at + 30 seconds

0 < expires_at - issued_at <= 10 minutes
~~~

Timestamps must belong to the protected portion. If a replayer can change the timestamp without invalidating evidence, freshness bounds lose meaning.

Define the durable admission point in design; do not treat the moment a request passes through a proxy as proof the consumer accepted it. The deadline for completing business execution is a separate requirement. A message admitted on time is not implicitly permitted to execute forever.

Two copies arriving within the same ten-minute window can both pass time checks. Deduplication state or an equivalent mechanism is also required.

### 4.2. Nonces or `message_id` values must be verified and remembered

An application nonce or collision-resistant identifier helps distinguish messages. However, generating random values at the producer does not prevent the consumer from accepting the exact same value again.

The recipient must bind the identifier to origin, scope, and content, then record acceptance atomically. Never check only process memory and proceed if absent.

Application-level replay nonces have different semantics from encryption nonces or IVs. Never reuse one field for both purposes without an explicit cryptographic profile.

### 4.3. Sequence numbers need out-of-order and reset policies

Some protocols use sequence numbers. Specify:

- Which stream and source the sequence belongs to.
- Whether out-of-order delivery is permitted.
- How sliding windows or used-number sets are stored.
- When a new stream generation begins and who may establish it.
- How state survives restarts, failovers, and restores.

Accepting only numbers strictly greater than the highest seen can wrongly drop valid late arrivals. If an out-of-order window is used, marking a number used must still be atomic with the corresponding effect.

Never let a producer reset counters to zero and treat all messages as new without verifying stream generation. This lesson's example profile uses `message_id`, a time window, and an inbox; it does not require sequence numbers for every message type.

## 5. Deduplication scope and atomic admission

### 5.1. Choose the right logical key

A deduplication key may take the form:

~~~text
environment
+ verified producer identity
+ tenant
+ logical consumer or receive scope
+ message_id
~~~

Replicas of the same `inventory-consumer` must share a single deduplication decision domain. Per-replica local memory fails when a duplicate routes to another replica.

Two distinct logical consumers may both need to process the same event. Do not use a system-wide deduplication record that inadvertently blocks the second consumer from performing its job. Audience and fan-out scope must be specified.

Broker-assigned `message_id` values may change when moving queues or replaying. Unless it is the protected application message identifier, do not use it as the sole replay-protection key.

### 5.2. "Check then insert" has a race condition

The following approach is insufficient:

~~~text
replica A: message_id not found in cache
replica B: message_id not found in cache
replica A: executes business logic
replica B: executes business logic
~~~

Atomic admission or an equivalent mechanism is required: only one party may commit a new effect for the same logical key.

Unique constraints or conditional operations determine which worker wins execution authority. This must pair with recording the effect; marking done before executing and then crashing loses work.

### 5.3. Same key, same content, and conflicting content

| Lookup result | Behavior |
|---|---|
| Absent, message still valid | May accept as new after required checks and atomic coordination. |
| Completed, fingerprint matches | Create no new effect; acknowledge or return receipt per contract and read rights. |
| In progress, fingerprint matches | Track the same job; do not start a second independent job. |
| Same key, different fingerprint | Reject conflict and record evidence; do not overwrite the prior record. |
| Absent and message expired | Create no new effect; reject or quarantine per contract. |

A completed duplicate may be acknowledged without re-execution even after the new-work window has elapsed, provided the system still verifies origin, content, and permissions under policy.

If evidence is insufficient to verify a duplicate, never wave it through merely to reduce errors. What matters is creating no extra effect and returning no unauthorized data.

## 6. Inbox, business transactions, and delivery acknowledgement

In the example, the effect is recording a stock reservation in the same database as the deduplication inbox.

~~~text
verify envelope, origin, audience, and permissions
compute fingerprint per profile

within a transaction unit preserving invariants:
  check inbox record by logical key

  if completed and content matches:
    return stored receipt without reserving additional stock
  if absent:
    check freshness at the specified admission milestone
    claim execution authority via race-safe mechanism
    verify business_operation_id and business conditions
    record stock reservation if no corresponding effect exists
    persist inbox outcome and mandatory audit
    write outbox if downstream events are needed

after transaction commits:
  acknowledge delivery per broker contract
~~~

This is semantic pseudocode, not a product API. Design must clarify transaction boundaries and contention handling.

If an error occurs before commit, local data must remain consistent and retries follow contract. If commit succeeds yet the broker ACK is lost, redelivery must locate the stored outcome and create no new effect.

Never ACK the broker early before recording the effect if the contract guarantees zero lost work. Nor assume broker acknowledgement and database transactions are inherently one atomic transaction.

The inbox records the message, while `business_operation_id` protects the business operation. A new message with a new ID requesting the same reservation must not silently create a second reservation out of contract.

## 7. Long-running work and external side effects

### 7.1. In-progress state is not a completed outcome

If work cannot finish in one short transaction, the inbox may use states such as `ACCEPTED`, `PROCESSING`, `COMPLETED`, or `RECONCILING`.

Design must specify who owns the work, how work is reclaimed if a worker dies, and what evidence permits state transitions. Never delete a `PROCESSING` record merely because it is old and let a duplicate spin up new work without knowing what the previous worker did.

An expired lease likewise does not prove the old worker stopped. Commit authority of the stale worker must be fenced at the write boundary, such as via a checked ownership version or equivalent mechanism.

Input deduplication does not solve all concurrency issues of background jobs. Intermediate steps and final results must still uphold invariants.

### 7.2. An outbox does not automatically make external effects occur once

An event stored in an outbox may be dispatched multiple times. Downstream consumers must check logical message or business operation identifiers accordingly.

When calling an external system:

- Persist an `execution_id` before sending within the designed commit unit.
- Reuse that same identifier on retries if the external contract supports it.
- Distinguish errors proving non-execution from errors indicating unknown outcome.
- Query or reconcile before creating a new intent when the outcome is unclear.
- Handle duplicate, out-of-order, and mismatched callbacks against stored intent.

When the external system succeeded yet the response was lost, deleting the inbox and re-running can create duplicate side effects. Use a `RECONCILING` state and resolution workflow rather than treating timeouts as proof of non-execution.

### 7.3. Uniqueness must be stated in terms of effects

"Each message arrives only once" is not an application guarantee that is always verifiable. Requirements should state which effect must not be repeated, within what scope and conditions.

For example: for one reservation `business_operation_id`, only one logical reservation exists; every message referencing that operation returns or links to the same outcome, unless a separate business-authorized adjustment action occurs.

If an external boundary lacks sufficient deduplication or lookup support to verify, document the limitation and supplement the design before declaring once-only effect compliance.

## 8. Retention, dead-letter replay, and recovery

### 8.1. Derive retention from real windows

In the illustrative profile:

| Period | Policy |
|---|---|
| Validity for new admission | Up to ten minutes, applying 30-second clock skew per rules. |
| Automatic broker redelivery | Within 24 hours from initial publication for this flow. |
| Inbox receipt retention | Minimum 24 hours from first durable acceptance. |
| Business operation constraint | Retained across business lifecycle to prevent unauthorized re-creation of the same effect. |
| Expired copy without verified outcome | Create no new effect. |

Never set inbox retention equal only to the timestamp window while ignoring retries, delayed deliveries, recovery, and other replay paths.

When inbox retention expires, the original message's new-admission window has already expired too. It must never be treated as new work merely because the deduplication record aged out.

A producer authorized to emit a fresh message with a fresh timestamp still must not use a new `message_id` to bypass the `business_operation_id` constraint. That is a distinct protection layer from verbatim-duplicate detection.

### 8.2. Dead-letter queues and controlled replay

Moving a message to a dead-letter queue does not refresh validity or change business obligations. If reusing the original message, preserve protected application fields including `message_id` and timestamps.

Expired messages must not pass through a "skip replay check" flag. If late business processing is needed, use an authoritative workflow:

1. Inspect failure cause and existing or unknown outcomes.
2. Verify business rules still permit execution.
3. Decide whether to resume accepted work or issue an appropriate new business request.
4. If emitting a new envelope, fully protect context and preserve lineage to the origin.
5. Re-apply `business_operation_id`, permission, and state guards.
6. Record the approver or executing service alongside evidence.

A genuinely new compensating or adjustment action needs its own identifier and permissions. Never assign a random new ID merely to bypass the history of the old action.

### 8.3. Restarts and backup recovery

In-memory caches can vanish on process restart. If that is the sole record of processed messages, old effects can be re-created.

Inbox and business data must be stored, backed up, and restored consistently. If restoring to a point before an external effect already occurred, reconcile before reopening processing capable of creating effects.

Do not check only inbox row counts after restore. Verify links to receipts, `business_operation_id`, outboxes, and external outcomes.

### 8.4. Deduplication store unavailability

When the system cannot determine whether a message was already processed, never assume it was not.

For protected operations, return a transient error, delay, or transition state per contract without creating new effects. Retries need bounds and backoff to avoid redelivery loops causing overload.

Unauthenticated inputs must not occupy deduplication records like valid messages. Also enforce per-producer quotas and storage capacity so a faulty valid source cannot exhaust the state store. Hitting storage limits must never silently disable deduplication.

## 9. Sample replay protection requirement set

### SR-RP-001 — Authenticated envelopes bound to exact context

Every message must verify origin and integrity per versioned profile. `protocol_version`, `message_type`, `producer_id`, `audience`, `tenant_id`, `message_id`, `business_operation_id`, timestamps, and payload must fall within protected scope.

Producers must be authorized to emit that action type for the corresponding tenant and audience. Messages for other environments or recipients must be rejected; never map identities solely from self-declared fields.

Messages are capped at 64 KiB in this profile. Acceptance evidence must cover tampering with each security-relevant field, unauthorized sources, and wrong audiences.

### SR-RP-002 — Freshness for new admission

First durable acceptance must obey the specified time window: validity span at most ten minutes and clock skew at most 30 seconds.

Expired messages lacking a verified outcome must not create new work or effects. Completed duplicates with matching content and sufficient policy evidence may be acknowledged without re-execution.

If time cannot be verified within allowed skew, never disable checks to admit traffic. Business completion deadlines, if any, must be enforced separately.

### SR-RP-003 — Atomic deduplication across all replicas

Replicas sharing a logical consumer must share one deduplication decision domain keyed by environment, verified producer, tenant, logical consumer, and `message_id`.

Claiming authority to create a new effect must ensure only one party wins among competing copies. Same key and same fingerprint must not spawn a second independent job; same key with different fingerprint is rejected as a conflict.

Evidence must send at least 20 concurrent copies across multiple replicas, checking effects and durable state—not merely caches or 2xx response counts.

### SR-RP-004 — Consistent commit of inbox and effect

For local stock reservation, inbox result, business change, required audit, and outbox (if any) must commit within one transaction unit or proven equivalent mechanism.

Acknowledge delivery only after reaching the contract's durability milestone. Lost ACK after commit must cause redelivery to find the prior outcome without reserving extra stock.

If work spans multiple steps or external effects, enforce appropriate state, ownership, and reconciliation. Never treat recording a message as proof an external effect finished.

### SR-RP-005 — New IDs do not re-create the same business effect

One reservation `business_operation_id` may create only one logical reservation in the example model. Multiple `message_id` values or deliveries for the same obligation must resolve to the appropriate business outcome.

Business identifiers must bind to authoritative order, tenant, and action type. Clients or producers must not alter references to bypass business constraints.

Evidence includes two valid messages with two distinct IDs referencing the same reservation. Effects must not duplicate, even when messages arrive concurrently.

### SR-RP-006 — Retention and replay never reopen execution rights

Inbox receipts are retained for at least 24 hours from first durable acceptance. Inbox expiration neither refreshes message validity nor erases operation-level deduplication constraints across the business lifecycle.

Replaying from dead-letter queues must preserve the original envelope if reusing the original message. Late handling via a new envelope requires authorization, business justification, and lineage links, still subject to current guards.

After data recovery, do not reopen effect-creating paths until consistency with past outcomes is evaluated and reconciliation scopes are resolved.

### SR-RP-007 — State-store failures forbid unverified execution

In the illustrative configuration, a deduplication-store access waits at most 500 ms and is subject to the overall job deadline. When deduplication state cannot be determined, create no new effects.

Transient errors retry under a finite policy; in the illustrative profile, after at most five transient processing failures, route to the dead-letter queue. Retrying must neither refresh timestamps nor bypass guards.

Audits must record logical consumer, replica, verified producer, tenant, `message_id`, `business_operation_id`, fingerprint, decision, and commit milestones. Never log credentials or full sensitive payloads.

## 10. Test and evidence matrix

| Scenario | Test condition | Outcome that must be proved |
|---|---|---|
| First valid message | Correct origin, audience, time, and business rights. | Exact effect, inbox, and receipt committed consistently. |
| In-window duplicate | Resend identical envelope before expiration. | No second effect created. |
| Concurrent copies | 20 copies across multiple replicas of same logical consumer. | Only one logical effect committed. |
| Same ID, differing content | Alter payload or protected field in a message test-re-signed by source. | Conflict detected; old trail not overwritten. |
| Two IDs, same business op | Two valid messages for the same stock reservation. | Business guard prevents duplicate reservation. |
| Expired, never accepted | Old message lacking verified outcome. | Creates no new work even if deduplication store has no record. |
| Expired but already completed | Duplicate matching stored outcome evidence. | Acknowledged per contract without re-execution. |
| Failure before commit | Fault injected between inbox write and business data in test transaction. | No rule-violating partial state remains. |
| Lost ACK after commit | Effect written; broker misses ACK and redelivers. | Finds old result and reserves no extra stock. |
| State-store failure | Timeout or inability to read deduplication decision domain. | Not treated as new message; finite retries. |
| Stale worker still running | Job ownership transfers while prior worker continues. | No two parties commit effects violating invariants. |
| External succeeded, response lost | Unknown outcome later confirmed late. | Timeout creates no new intent; reconciled accurately. |
| Dead-letter replay | Redeliver past validity window or after inbox cleanup. | Checks not bypassed; requires authoritative workflow for late processing. |
| Backup restore | Restored inbox or data misses external outcome. | Reconciles before reopening processing; no duplicate effects. |
| Out-of-order or sequence reset | For sequence-based profiles, late delivery or stream-generation swap. | Obeys window and reset authority; never treats all numbers as new. |

Example lost-ACK acceptance test:

~~~gherkin
Feature: Message redelivery creates no extra stock reservation

  Scenario: Consumer committed yet broker missed acknowledgement
    Given a valid message requesting reservation of two items for one business_operation_id
    When the consumer commits the reservation together with the inbox outcome
    And the delivery acknowledgement is dropped in the test environment
    And the broker redelivers the same message to another replica
    Then still only one logical reservation exists for that operation
    And the replica locates the receipt with a matching fingerprint
    And no extra outbox or duplicate business work is created out of contract
    And audits link both deliveries to the same outcome
~~~

Concurrency tests must control or observe the point between state read and commit. Sending copies sequentially does not prove safety against two replicas processing concurrently.

Verify business data, inbox, outbox, and external state where present rather than merely counting delivery acknowledgements. Every failure point must have evidence showing whether the decision committed.

## 11. Logging, metrics, and investigation

Distinguish decisions such as `accepted_new`, `duplicate_completed`, `duplicate_in_progress`, `fingerprint_conflict`, `expired_new`, `invalid_source`, and `dedup_unavailable`.

An illustrative event:

~~~json
{
  "event": "message_replay_decision",
  "consumer": "inventory-reservation",
  "producer": "orders-service-prod",
  "message_id": "example-message",
  "business_operation_id": "example-order-reservation",
  "decision": "duplicate_completed",
  "new_business_effect": false,
  "correlation_id": "example-correlation"
}
~~~

This is illustrative data, not a product interface. Live systems must link tenant, profile version, and appropriate commit milestones.

Unverified message claims must be kept separate from verified identities in logs. Never let a self-declared `producer_id` appear as a confirmed principal.

Metrics should track duplicate rates, fingerprint conflicts, expired messages, deduplication-store errors, overly long in-progress jobs, and manual replays. Never use unbounded identifiers as labels on every metric.

A spike in duplicates may reflect broker or client faults rather than proving an attack. Conversely, high delivery success rates do not prove effects were not duplicated. Reconcile by `business_operation_id` and invariants.

## 12. Phrasings that easily cause misunderstandings

| Insufficient phrasing | What is missing | How to clarify |
|---|---|---|
| "Messages are signed, so they cannot be replayed." | Verbatim copies still carry valid signatures. | Add freshness, scope, and deduplication state. |
| "Having a timestamp is enough." | Multiple copies can fall in the same valid window. | Atomically claim IDs and retain outcomes. |
| "Random nonces mean consumers don't need storage." | Replayer reuses the exact observed nonce. | Record acceptance or use proven equivalent mechanisms. |
| "Each replica has a deduplication cache." | Copies can hit other replicas or caches vanish on restart. | Use a shared decision domain and durable retention. |
| "Mark processed first, then execute." | Worker crash can lose business work. | Commit inbox and effect consistently, or use explicit job lifecycle states. |
| "ACK broker early to prevent redelivery." | Work can be lost before durable state exists. | Define exact commit milestone for ACK and recovery. |
| "A new ID means a new operation." | Multiple IDs can represent the same obligation. | Guard by business operation identifier. |
| "Once TTL expires, it can be processed again." | TTL is storage policy, not permission to create new effects. | Check time windows and business history. |
| "Requeue refreshes the message." | May bypass deadlines and lose origin. | Keep envelope or emit a new request via authoritative workflow. |
| "Higher sequence number is always valid." | Can drop late messages or accept unauthorized resets. | Specify stream, generation, and ordering windows. |

## 13. Maintaining requirements across the development lifecycle

During business analysis, identify which effects may execute only once and which adjustments constitute genuinely new work. Distinguish logical messages from transport deliveries.

During threat modeling, include valid-message copying, multi-replica races, identifier swapping, lost ACKs, deduplication-store outages, and privileged replays.

During design, map SR-RP requirements to envelope verification points, deduplication decision domains, transaction boundaries, business guards, and reconciliation procedures. Across multiple consumers or systems, state guarantees at every boundary.

During development and acceptance, test valid duplicates, content conflicts, and partial failures. In operations, monitor unresolved jobs and replay rights; changes to TTLs, brokers, audiences, replica counts, or inbox storage require re-evaluation.

Practice exercise: a service processes order loyalty-point events and has a dead-letter replay tool. Specify the protected envelope, deduplication key scope, time window, retention duration, per-order guards, and late-handling workflow. List test cases for lost ACK after awarding points, two replicas receiving copies simultaneously, and a message replayed after inbox retention expired.
