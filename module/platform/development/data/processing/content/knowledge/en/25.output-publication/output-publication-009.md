# Coordinating Multiple Output Destinations and Detecting Partial Failures

> **Chapter:** Output Publication  
> **Module:** DATA_PROCESSING  
> **Focus:** Publishing one processing result to multiple independent destinations without conflating "sent", "received", "acknowledged", and "all completed"; representing partial failure states, preserving result versions, safely recovering from timeouts/crashes, and reconciling every destination.

## Learning Objectives

After this lesson, you can:

1. Distinguish **logically computed results**, **ready to publish**, **dispatched to a destination**, **committed at a destination**, and **all publication obligations fulfilled for the job**.
2. Build a multi-destination **publication contract**, including **required/optional** roles, output formats, versions, idempotency keys, ACK/readback semantics, and per-destination SLAs.
3. Represent **independent per-destination states** and roll them up into an overall job state without hiding **partial failures**.
4. Handle cases where **destination A commits while B fails**, **sink commits yet ACK is lost**, **ambiguous-outcome timeouts**, **retries/duplicates**, **same-version conflicts**, **coordinator crashes**, and **prolonged destination outages**.
5. Explain when to use **transactional outboxes**, **durable publication journals**, **idempotent upserts**, **Sagas/compensation**, or **distributed commit protocols**; never claim cross-sink atomicity without a backing guarantee.
6. Build a **Java 17 example using Collections and the Stream API**: compute a provenance-tracked, reconciled report, publish to three destinations under controlled partial failures, recover via a journal, and verify via readback.
7. Plan testing and observability for **batch, streaming, and distributed processing**, protecting source progress/checkpoints and backpressure when destinations slow down.

## 1. The Problem: One Report, Multiple Destinations

Suppose a DATA_PROCESSING pipeline normalized, filtered, deduplicated, grouped, and aggregated a revenue batch accurately:

~~~text
runId=sales-2026-11-29
reportVersion=1
sourceSnapshot=orders-snapshot-v4
amountBySku={BOOK:270, PEN:225}
grandTotal=495 VND
~~~

Operational requirements mandate publishing the result to three destinations:

| Destination | Role | Impact If Missing |
| --- | --- | --- |
| **WAREHOUSE** | Queryable reporting store — **required** | Users cannot query the latest results |
| **AUDIT** | Audit log — **required** | Insufficient compliance proof to finalize publication |
| **NOTIFY** | Notification system — **optional** | Report is accurate, yet subscribers are not yet notified |

During one publish attempt:

~~~text
WAREHOUSE: write succeeded
AUDIT    : write timed out
NOTIFY   : not attempted yet, because mandatory obligations are unfinished
~~~

Questions: should the **entire job** be marked `SUCCEEDED`? May we discard progress and forget about AUDIT? Must we resend to WAREHOUSE while retrying AUDIT? If WAREHOUSE committed yet its ACK never returned, how do we tell whether it wrote or not?

If the contract requires **both WAREHOUSE and AUDIT confirmed**, the answer is: **the job has not completed its mandatory obligations**. This is a **partial failure**: some destinations succeeded or may have succeeded, while others failed or remain unconfirmed.

### 1.1. Why This Differs from Computation Bugs

Processing errors and output-publication errors happen at two distinct stages:

~~~mermaid
flowchart LR
    I["Pinned source"] --> P["Normalize / validate / dedup"]
    P --> A["Group / aggregate"]
    A --> V["Reconcile + versioned report"]
    V --> O["Publication coordinator / journal"]
    O --> W["Warehouse"]
    O --> U["Audit"]
    O --> N["Notification"]
~~~

A pipeline can:

- **Compute wrong totals** yet deliver them cleanly to all three destinations: a **data correctness** error.
- **Compute an accurate report** yet reach only two of three destinations: a **partial publication failure**.
- **Compute accurately and reach all destinations** yet lose an ACK from one destination: an **ambiguous confirmation state**.

**Never wrap all three calls in a `try/catch` and return `true` just because at least one succeeded.** Track each output obligation's state separately.

## 2. Distinguishing Logical Result, Attempt, and Commit

A result passes through these milestones:

~~~text
SOURCE_FIXED
    ↓
LOGIC_RESULT_VALIDATED
    ↓
PUBLICATION_PLAN_DURABLE
    ↓
PER_DESTINATION_SEND_ATTEMPT
    ↓
PER_DESTINATION_COMMIT / COMMIT_UNKNOWN
    ↓
REQUIRED_DESTINATIONS_CONFIRMED
    ↓
OPTIONAL_DESTINATIONS_CONFIRMED / PENDING
~~~

| Milestone | Meaning | What Cannot Yet Be Inferred |
| --- | --- | --- |
| `LOGIC_RESULT_VALIDATED` | Aggregates and quality metrics reconciled per contract | Sent to any sink |
| `PUBLICATION_PLAN_DURABLE` | Report, version, target list, and pending deliveries persisted for recovery | Targets have committed |
| `SEND_ATTEMPTED` | Client tried calling the destination | Destination saw the request |
| `ACK_RECEIVED` | Client received a response from destination | Does ACK mean transaction committed or merely queued? |
| `COMMIT_CONFIRMED` | Destination persisted/exposed effect per defined guarantee | Other destinations also succeeded |
| `COMMIT_UNKNOWN` | Timeout/lost ACK prevents knowing whether commit occurred | Definitely not written |
| `REQUIRED_CONFIRMED` | All mandatory destinations verified | Optional destinations finished |
| `ALL_CONFIRMED` | All designed obligations confirmed | Downstream consumers read and correctly interpreted the record, unless in contract |

Crucially, **interpret ACKs according to the specific API**. A queue's "message accepted" ACK rarely means end recipients saw the notification; a database's "transaction committed" carries different semantics.

### 2.1. Agreeing on the Completion Boundary

Define upfront:

> **Mandatory completion:** Report is accurate, source-complete, and verified at WAREHOUSE and AUDIT. NOTIFY may stay pending if the contract permits async notification backed by a durable outbox/journal.

In another contract, all three destinations might be mandatory; then **mandatory completion does not hold** until all three confirm. Never apply one rigid rule across all datasets or organizations.

### 2.2. Separating Durability from Availability

A report saved in object storage as V1 is not yet **published** if the `latest` manifest/alias does not point to V1. Conversely, an HTTP endpoint returning 200 after enqueuing work in RAM has not necessarily saved the report **durably**.

Every destination must therefore answer:

1. When is it considered `COMMITTED`?
2. Is **readback by stable key** supported?
3. Can **the same request be retried** without creating new side effects?
4. Are **version ordering rules** enforced so old versions never overwrite new ones?
5. Do **durability** and **visibility** occur at different milestones?

## 3. Multi-Destination Publication Contract

A **publication plan** is more than `List<URL>`. It is a versioned contract specifying:

~~~yaml
runId: sales-2026-11-29
reportVersion: 1
inputSnapshot: orders-snapshot-v4
rulesVersion: aggregate-v2
logicalResult:
  totals: {BOOK: 270, PEN: 225}
  grandTotalVnd: 495
  received: 8
  accepted: 6
  duplicate: 1
  invalid: 1
targets:
  WAREHOUSE:
    required: true
    mode: VERSIONED_UPSERT
  AUDIT:
    required: true
    mode: IMMUTABLE_IDEMPOTENT_RECORD
  NOTIFY:
    required: false
    mode: IDEMPOTENT_DELIVERY_REQUEST
~~~

This is an **illustrative contract template**, not a framework default. `required` and `mode` settings must be reviewed against business obligations.

### 3.1. Minimum Required Fields

| Field | Role | Consequence If Missing |
| --- | --- | --- |
| `runId` | Identifies one logical execution | Hard to identify retries after restarts |
| `reportVersion` | Distinguishes published versions | Retries risk overwriting or double-counting |
| `inputSnapshot` / source ranges | Pins input scope behind the report | Destinations could receive numbers from different source sets |
| `rulesVersion` / schema | Defines numeric units, interpretations, and transforms | Payloads look alike yet mean different things |
| `payloadDigest` (if used) | Checks payload consistency | Hard to confirm the same version kept identical data |
| `targets` | List of required/optional destinations | Cannot tell when job is complete |
| `idempotencyKey` per target | Prevents duplicate side effects on retry | Lost ACKs can cause duplicates |
| `deliveryState` per target | Tracks partial failures | Cannot tell which destinations need retrying |
| `attempts`, `nextRetryAt`, `lastErrorClass` | Controlled retries | Retry storms or dropped obligations |
| `commitEvidence` | Readback/version/transaction receipt | No proof the destination received data |

### 3.2. Idempotency Keys and Payload Versions

An illustrative convention:

~~~text
publicationId = (runId, reportVersion)
deliveryId    = (runId, reportVersion, destination)
~~~

**`deliveryId` identifies one delivery obligation to one destination**. Resending the same `deliveryId` with identical content must create no additional logical effect. Sending the same `deliveryId` with differing content must trigger a **version/content conflict**, never "last write wins".

Never mint a fresh `UUID` on each retry of the same obligation: the destination will treat it as **a brand-new command**, breaking idempotency.

### 3.3. Can Format Vary Across Destinations?

Yes. The same logical report can be formatted as:

- A queryable table/file for the warehouse.
- An immutable audit record carrying hashes, source coverage, and actors/rules.
- A concise message linking to the committed report.

Include a **per-target transform/version** proving all payloads originate from the **same `publicationId` and source snapshot**. Never let the notifier announce V2 while the warehouse still holds V1 unless the contract explicitly announces new pending versions.

## 4. State Must Be Tracked Per Destination

In a retry-capable design:

~~~text
PENDING
   ↓ attempt
COMMIT_UNKNOWN ──matching readback──> CONFIRMED
   │
   └──absent + safe to retry──> RETRYABLE_FAILURE

PENDING ──pre-commit error──> RETRYABLE_FAILURE
RETRYABLE_FAILURE ──retry succeeds──> CONFIRMED
PENDING / COMMIT_UNKNOWN ──permanent conflict──> BLOCKED
~~~

### 4.1. Meaning of Per-Destination States

| Per-Destination State | Correct Interpretation | Next Action |
| --- | --- | --- |
| `PENDING` | Not yet tried or scheduled | Dispatch per ordering/dependency rules |
| `IN_FLIGHT` | Currently dispatching; coordinator/worker holds lease | Monitor timeout/heartbeat |
| `RETRYABLE_FAILURE` | Error classified as transient | Retry within budget and backoff |
| `COMMIT_UNKNOWN` | Cannot tell if sink committed | Readback/query by delivery ID, or reconciliation workflow |
| `CONFIRMED` | Evidence meets defined commit guarantee | Never resend as a fresh delivery |
| `BLOCKED` | Conflict, incompatibility, bad data, or budget exhausted | Fix/investigate; never silently drop |
| `WAIVED` | Obligation waived by valid decision and audit | Use only if contract permits |

**Never conflate `COMMIT_UNKNOWN` with `RETRYABLE_FAILURE`.** If the destination already persisted the data yet lost the ACK, blindly retrying a non-idempotent sink creates a second side effect.

### 4.2. One Job Has Multiple Observable States

~~~text
WAREHOUSE = CONFIRMED
AUDIT     = RETRYABLE_FAILURE
NOTIFY    = PENDING
overall   = PARTIAL_REQUIRED
~~~

For a job requiring the first two destinations:

- `PARTIAL_REQUIRED`: at least one mandatory destination is still unconfirmed.
- `REQUIRED_CONFIRMED_OPTIONAL_PENDING`: mandatory targets done; optional targets still pending.
- `ALL_CONFIRMED`: every destination confirmed.
- `BLOCKED`: an error needs human/recovery intervention; mandatory obligations cannot complete yet.

These are **illustrative state names**, not a mandatory standard. What matters is **never discarding the per-target status vector** once you derive an aggregate status.

### 4.3. Not All Errors Are Alike

A classification:

| Error Group | Example | Auto-Retry? |
| --- | --- | --- |
| Transient pre-write failure | Connection refused before sending request | Yes, with backoff/quotas |
| Timeout with uncertain commit | Response timeout after request reached sink | **Inconclusive**; prefer readback/idempotent retry |
| Service accepts yet returns 429 | Rate limit/quota | Per retry policy and `Retry-After` header |
| Schema validation error | 400 validation failure | Do not retry identical payload |
| Version exists with different payload | Version conflict | Stop and investigate |
| Expired credentials | Authentication/authorization | Fix configuration/permissions; no infinite retries |
| Non-idempotent sink | Email/API side effect lacking delivery keys | Accept weaker guarantees or add controlled outbox/proxy |
| Incomplete source input | Missing manifest/partition | Do not publish report as final |

An HTTP 5xx does not automatically prove **no commit occurred**. The server may have persisted data and then crashed while serializing the response.

## 5. A Partial Failure Is Not "Everything Failed"

Suppose warehouse committed V1 while audit did not:

~~~mermaid
sequenceDiagram
    participant C as Publication coordinator
    participant W as Warehouse
    participant A as Audit
    participant N as Notify
    C->>W: PUT report V1, deliveryId=W/V1
    W-->>C: ACK committed
    C->>A: PUT audit V1, deliveryId=A/V1
    A--xC: Timeout
    Note over C: Warehouse=CONFIRMED, Audit=COMMIT_UNKNOWN
    Note over C: Overall=PARTIAL_REQUIRED
    C-->>N: Hold dispatch if policy waits for mandatory
~~~

This is a partial failure:

- Do not **delete** WAREHOUSE's committed result solely because AUDIT failed, unless an approved rollback/compensation protocol applies.
- Do not mark `SUCCEEDED` if AUDIT is mandatory.
- Do not mint an incompatible V2 report just to "work around" a V1 delivery failure.
- Do not re-call all APIs with new delivery IDs, which risks duplicates.
- Retain the **publication journal** and all three targets' states to resume cleanly.

### 5.1. Partial Completion Evidence

Track per target:

~~~text
target=WAREHOUSE
publicationId=sales-2026-11-29/v1
deliveryId=sales-2026-11-29/v1/WAREHOUSE
status=CONFIRMED
commitEvidence=report row version v1 read back

target=AUDIT
deliveryId=sales-2026-11-29/v1/AUDIT
status=COMMIT_UNKNOWN
lastError=timeout after request sent
nextAction=readback by deliveryId
~~~

You cannot substitute `COUNT(successfulCalls)` for the record above: a single destination might receive duplicate attempts while business requires **one confirmed result version**.

### 5.2. When Can Mandatory Completion Be Declared?

If `WAREHOUSE` and `AUDIT` are confirmed while optional `NOTIFY` is pending, the system may report:

~~~text
overall=REQUIRED_CONFIRMED_OPTIONAL_PENDING
businessReportReady=true
notificationDelivered=false
~~~

This is **valid only** if the contract allows asynchronous notification. Keep the NOTIFY obligation in a **durable outbox**, never deleting pending tasks when closing the batch. If NOTIFY is actually legally mandatory, reconfigure `required=true` rather than casually waiving it.

## 6. Synchronous Sequencing Does Not Make an Atomic Transaction

Common anti-pattern:

~~~java
warehouse.publish(report);
audit.publish(report);
notify.publish(report);
job.markSucceeded();
~~~

This sequence gives zero cross-system atomicity:

- After the first call, warehouse may have committed while audit has not.
- If audit times out, warehouse committed and audit may have committed with a lost response or never committed.
- If the worker crashes between calls, restarts must know which obligations remain.
- If notify already sent an email, "rolling back an email" is impossible unlike a DB row rollback.

**No `try/catch/finally` turns three independent network calls into an atomic transaction.**

### 6.1. Why One `boolean allSent` Is Insufficient

Suppose:

~~~java
boolean sent = warehouse.publish(report);
sent = audit.publish(report); // Overwrites prior outcome
sent = notify.publish(report);
~~~

The final variable reflects only the last call, erasing earlier results. Even `sent &= publish(...)` calls all three yet provides **no per-target states, ambiguous ACKs, idempotency, retry budgets, or provenance**.

Model **a distinct list of obligations with per-target states**, then derive overall status from each target's required/optional role.

## 7. Durable Outbox and Publication Journal

A multi-target coordinator must remember **what it committed to deliver**, even across process crashes. Use a **publication journal/outbox**:

~~~text
Publication:
  runId, reportVersion, inputSnapshot, rulesVersion
  payloadHash / immutable report reference
  targets=[WAREHOUSE(required), AUDIT(required), NOTIFY(optional)]

Deliveries:
  (runId, version, WAREHOUSE): CONFIRMED
  (runId, version, AUDIT)    : RETRYABLE_FAILURE
  (runId, version, NOTIFY)   : PENDING
~~~

### 7.1. Why Persist Delivery Intent Before ACKing the Source?

Suppose the source is ACKed and the worker finishes in RAM, then crashes before writing the outbox record:

~~~text
Source ACK                 = advanced
Result in RAM              = 495 VND
Publication journal        = no obligations recorded
Warehouse / Audit / Notify = nothing received
CRASH
~~~

If the source can no longer replay those inputs, **results can vanish completely** even though computation succeeded.

Safe designs ensure **state/report + publication obligations** remain recoverable whenever source progress is marked safe. Depending on architecture:

- Write a **transactional outbox** in the same transaction as business state and source progress in a supporting store.
- Include **publication state** inside a stream engine's consistent checkpoint and coordinate sink commits via engine protocol.
- Persist versioned report snapshots and **manifests/outboxes** durably before marking the job ACKable/done.
- Absent a shared atomic transaction, combine **source replay + idempotency** and reconciliation to close gaps.

Never call `saveReport()` then `saveOutbox()` against two separate stores and assume both are atomic.

### 7.2. The Outbox Pattern

A typical transactional outbox:

~~~mermaid
sequenceDiagram
    participant Src as Input / source
    participant DB as Transactional state store
    participant Pub as Outbox dispatcher
    participant S1 as Warehouse
    participant S2 as Audit
    Src->>DB: Process input at source position
    Note over DB: Transaction: state + outbox tasks
    DB-->>Src: Commit progress per recovery contract
    Pub->>DB: Read pending outbox
    Pub->>S1: Upsert report V1
    S1-->>Pub: Commit receipt
    Pub->>DB: WAREHOUSE=CONFIRMED
    Pub->>S2: Commit audit V1
    S2-->>Pub: Commit receipt
    Pub->>DB: AUDIT=CONFIRMED
~~~

Outbox dispatchers typically provide **at-least-once** delivery: they may resend tasks after crashes. Hence **destinations or their proxies still need idempotency**; an outbox does not turn email or HTTP APIs into exactly-once effects by itself.

### 7.3. What Should the Journal Store?

A journal record can store:

| Attribute | Why Needed |
| --- | --- |
| `publicationId`, `deliveryId` | Reuse the exact same identity across all retries |
| `target`, `required`, `deliveryMode` | Completion rules and dispatch mode |
| `payloadRef`, `payloadHash`, `schemaVersion` | Prevent sending different payloads under the same key |
| `status`, `attemptCount` | Know where recovery resumes |
| `nextAttemptAt`, `retryBudget`, `leaseUntil` | Backoff and worker coordination |
| `lastErrorClass`, `lastErrorTime` | Partial-failure diagnostics |
| `commitReceipt`, `readbackVersion`, `verifiedAt` | Confirmation evidence |
| `ownerEpoch`, `updatedAt` | Fence stale workers from regressing state |

**The journal must not be merely an in-RAM `HashMap` in the coordinator** if obligations must survive restarts. Lessons can model it in RAM while explicitly noting that boundary.

### 7.4. Contention Among Dispatchers

Two dispatchers can spot the same `PENDING` task. Preventing duplicate business effects while dispatching concurrently requires:

- **Claims/leases/epochs/fencing** on tasks to curb redundant work.
- **Destination-side idempotency** for when leases expire and tasks get re-sent.
- **Compare-and-set/versioning** on journal updates so stale workers cannot flip `CONFIRMED` back to `PENDING`.

Locks/leases curb duplicate attempts; they **do not replace** end-to-end idempotency when ACKs drop.

## 8. Commit Unknown: Harder Than a Clear Error

A destination can accept and commit a request whose response never returns:

~~~mermaid
sequenceDiagram
    participant C as Coordinator
    participant T as Target
    C->>T: PUT publication V1 / delivery ID X
    T->>T: Commit succeeds
    T--xC: ACK lost / timeout
    Note over C: COMMIT_UNKNOWN
    C->>T: GET delivery ID X
    T-->>C: Found V1, matching payload
    Note over C: Mark CONFIRMED; do not send new delta
~~~

### 8.1. Safe Workflow for `COMMIT_UNKNOWN`

1. Keep `deliveryId` and payload/version **immutable**.
2. If the destination supports **readback/lookup**, query that exact key.
3. If readback matches payload/version and commit evidence, mark `CONFIRMED`.
4. If readback returns a **different** payload, mark `BLOCKED/CONFLICT` and investigate.
5. If absent, retry **only if** the API is idempotent or proven uncommitted.
6. If neither readback nor idempotency exists, state may need **manual reconciliation**—never pretend the request definitely failed.

In **eventually consistent** stores, a readback returning "not found" immediately after timeout **does not prove** no commit occurred. Understand consistency windows, transaction IDs, and API contracts; retries must stay safe even if the record materializes late.

### 8.2. When Is `retry` Safe?

| Write Pattern | Retry Same Request | Caveats |
| --- | --- | --- |
| `PUT report/{id}/version/{v}` with content equality | Usually safe if API guarantees idempotency | Same version with differing payload must conflict |
| `INSERT ... ON CONFLICT` checking payload | Safe inside DB transaction | Unique key must cover the right namespace |
| `POST append delta +100` without token | **Unsafe** | Retries can double revenue |
| `POST email` without idempotency ID | **Cannot guarantee zero duplicates** | Needs provider support or accepting duplicate risk |
| Queue with producer dedup ID | Depends on scope/horizon | Expiring dedup retention re-enables duplicates |
| Object storage temp file + atomic manifest pointer | Achieves versioned publish | Requires pointer swap rules and orphan cleanup |

**Idempotency has scope and expiration.** An API honoring `Idempotency-Key` for 24 hours does not suppress replays 7 days later.

## 9. Choosing a Multi-Destination Consistency Strategy

No single implementation fits all systems. Choose by **required atomicity level** and each destination's capabilities.

| Strategy | Core Idea | Best Fit | Limits |
| --- | --- | --- | --- |
| **Best-effort fan-out** | Dispatch in parallel, report per-target success | Low-stakes telemetry where loss is tolerated | Partial failure by default; no all-or-nothing claim |
| **Retries + idempotent sinks** | Persist tasks, retry each target to confirmed | Reports, audits, caches, keyed webhooks | Windows exist where targets show differing versions |
| **Transactional outbox** | Save state + delivery obligations in one transaction | DB/broker apps needing reliable delivery | Dispatcher still handles duplicates |
| **Checkpoint-aware sink commit** | Prepare output per checkpoint, commit on barrier | Supporting stream engines and sinks | Protocol/scope bound to engine and sink |
| **Two-phase commit (2PC)** | Participants prepare then commit via coordinator | Resources supporting the protocol | Coordinator, blocking, recovery, operational complexity |
| **Saga/compensation** | Sequence of steps with compensating undo on failure | Distributed workflows where business undo is valid | Compensation is not atomic rollback; undo can fail |
| **Versioned snapshot + atomic pointer** | Write immutable artifacts first, flip alias manifest when ready | File/object reports read via manifests | Cannot atomically update unrelated external systems outside pointer |

### 9.1. When Requirements Demand "All See V1 Together or None See It"

If business demands **atomic visibility** across WAREHOUSE, AUDIT, and NOTIFY, per-target retries **are insufficient**, because each target exposes V1 at different times.

Options to evaluate:

- Can all participating resources join one distributed commit/transaction?
- Can architecture switch to **one authoritative atomic publication store** while others replicate/read by version?
- Can **consumers read strictly via a shared commit manifest/epoch**, preventing partial-version visibility?
- Can the business accept **eventual consistency** with measurable and alerted version skew?

With three independent APIs where one is an unrecallable email, **all-or-nothing atomicity cannot be achieved** merely through sequential calls or retries.

### 9.2. 2PC and Operational Risks

2PC can provide atomic commits when participants support prepare/commit, recovery logs, and a reliable transaction coordinator. However:

- Not all sinks support prepare/commit.
- Lock/resource holding and coordinator-loss blocking introduce operational fragility.
- Timeouts/partitions must follow recovery protocols rather than guessing commit or abort.
- The protocol protects only **participating resources**, excluding external emails/APIs.

Never blindly advise 2PC whenever requirements say "results must reach everywhere"; **idempotent versioned publication + outbox** is far more practical in most systems.

### 9.3. Sagas Cannot Erase Every Side Effect

If a workflow:

~~~text
1. Warehouse: write report V1
2. Audit: write V1 proof
3. Notify: send email
~~~

fails at step 3, you should neither automatically **delete audit logs** nor post negative amounts to "roll back a report". A sent email cannot be pulled back from someone's inbox. Sagas fit only when **meaningful business compensations** exist with proper permissions, idempotency, and handling if compensation itself fails.

### 9.4. Single Source of Truth and Derived Copies

A helpful pattern:

~~~text
Canonical immutable report V1 + commit manifest
        │
        ├── Warehouse materialization V1
        ├── Audit trace V1
        └── Notification with link to V1
~~~

When downstream uses **versions and manifests** to expose only verified data, consistency is far easier to verify than letting each sink guess "latest" from wall clocks. Still, if downstream reads staging directly, partial outputs leak.

## 10. Verify Data Accuracy Before Fan-Out

No publication protocol rescues broken business math. Before creating a publication plan, ensure:

1. **Source coverage:** snapshot/range/partition manifests are complete.
2. **Quality classification:** accepted, filtered, invalid, duplicate, conflict, pending per contract.
3. **Deterministic business transform:** same inputs/rules yield identical logical output.
4. **Units/schema:** currency, timezone, windows, and aggregation semantics clear.
5. **Output version:** immutable report V1 and payload digest if used.
6. **Correctness gate:** per-key/per-window totals and all counters reconciled.
7. **Publication policy:** target list, ordering/dependencies, and mandatory obligations.

### 10.1. Sample Dataset for the Java Example

Using two partitions of a finite batch:

| Partition | Offset | `eventId` | SKU | Amount VND | Classification |
| --- | ---: | --- | --- | ---: | --- |
| P0 | 0 | E-101 | PEN | 120 | ACCEPTED |
| P0 | 1 | E-102 | BOOK | 200 | ACCEPTED |
| P0 | 2 | E-103 | PEN | 30 | ACCEPTED |
| P0 | 3 | E-104 | BOOK | 70 | ACCEPTED |
| P1 | 0 | E-105 | PEN | 50 | ACCEPTED |
| P1 | 1 | E-101 | PEN | 120 | Cross-partition DUPLICATE |
| P1 | 2 | E-106 | BOOK | −5 | INVALID |
| P1 | 3 | E-107 | PEN | 25 | ACCEPTED |

Contiguous offsets `0..3` per partition are an **assumption of this simulated source**—do not blindly assume contiguous integers on brokers with compaction, holes, or resume tokens.

Results:

\[
8_{\mathrm{received}}=
6_{\mathrm{accepted}}+
1_{\mathrm{duplicate}}+
1_{\mathrm{invalid}}
\]

\[
PEN=120+30+50+25=225\text{ VND}
\]

\[
BOOK=200+70=270\text{ VND}
\]

\[
GrandTotal=225+270=495\text{ VND}
\]

If WAREHOUSE shows PEN=225 while AUDIT shows PEN=230, even if both APIs returned 200 OK, **the two destinations do not hold the same verified content**. Compare `publicationId`, `rulesVersion`, `sourceCoverage`, and payload/digest before confirming.

### 10.2. Why Does `P1` Also Contain E-101?

This is a replay/duplicate delivery across **two different partitions**. Deduplicating by `eventId` is **job-wide**. If each partition kept its own isolated `HashSet`, E-101 in P1 would add another 120, inflating PEN to **345 VND** and grandTotal to **615 VND**.

That is a data-processing error **prior to publication**; never confuse it with **re-sending the same V1 report** to a sink. Two layers need two distinct idempotency contracts:

- **Input dedup key:** `eventId` within source/snapshot scope.
- **Output delivery key:** `(runId,reportVersion,destination)` within delivery obligation scope.

### 10.3. Never Fan Out Partial Aggregates as Final

Suppose P0 finishes while P1 has not:

~~~text
P0: PEN=150, BOOK=270
P1: PEN=75, BOOK=0 (after dedup/quality)
~~~

Sending P0 to warehouse as `reportVersion=1` and later overwriting with P0+P1 under the same version triggers **content conflicts or wrong provisional reads**. If incremental updates are allowed, enforce **explicit revisions, monotonic ordering, and upsert/retraction semantics**—never name partials final.

## 11. Practice Scenario: Three Destinations, Three Processing Rounds

The Java 17 example uses an **immutable report**, three in-RAM destinations, and a coordinator tracking per-target delivery state.

### 11.1. Destination Policies

| Destination | Required? | Simulated Initial Behavior | Observable States |
| --- | --- | --- | --- |
| `WAREHOUSE` | Yes | **Commit succeeds yet ACK lost** | `COMMIT_UNKNOWN`, then readback -> `CONFIRMED` |
| `AUDIT` | Yes | **Transient pre-write failure** | `RETRYABLE_FAILURE`, retry succeeds |
| `NOTIFY` | No | Attempted only after both mandatory targets finish; **first try hits transient error** | `PENDING` → `RETRYABLE_FAILURE` → `CONFIRMED` |

Nothing in the example automatically **rolls back WAREHOUSE** when AUDIT fails; this models idempotent **eventual completion**. If business demands all-or-nothing visibility, choose a different architecture per Section 9.

### 11.2. Expected States

Round 1 — partial failure of mandatory targets:

~~~text
WAREHOUSE=COMMIT_UNKNOWN
AUDIT=RETRYABLE_FAILURE
NOTIFY=PENDING
overall=PARTIAL_REQUIRED
~~~

Round 2: readback confirms WAREHOUSE; AUDIT retry succeeds; NOTIFY attempts for the first time and fails transiently:

~~~text
WAREHOUSE=CONFIRMED
AUDIT=CONFIRMED
NOTIFY=RETRYABLE_FAILURE
overall=REQUIRED_CONFIRMED_OPTIONAL_PENDING
~~~

Round 3:

~~~text
WAREHOUSE=CONFIRMED
AUDIT=CONFIRMED
NOTIFY=CONFIRMED
overall=ALL_CONFIRMED
~~~

Round 4 dispatches nothing further. The program also verifies **only one report is stored per destination**, replaying the same payload creates no extra copy, and **same key/version with differing content is rejected**.

## 12. Java 17: Simulating Multi-Sink Coordination and Partial-Failure Recovery

The self-contained code below uses:

- `record` for events/reports that are **immutable at field level with copied maps**.
- `TreeMap`, `HashMap`, `EnumMap`, `Set`, and `List` for data and state.
- Stream API and `Math.addExact` for arithmetic reconciliation.
- Separate `DeliveryTask` per `Target`, never a single shared success boolean.
- `COMMIT_UNKNOWN` + `readback` before retrying.
- Identical `deliveryId` across all retries of an obligation.
- Creating a fresh coordinator over the same stored sinks to illustrate **idempotent sinks keeping one report even when the local journal starts empty**.

**Crucial limitation:** Coordinator journal and sinks live in **process RAM**, simulating neither power-loss durability nor real transactions. Creating a new coordinator object **is not a real JVM restart**. This teaches **state logic and error handling**, not a production publishing library.

### 12.1. Complete Code: `MultiSinkPublicationDemo.java`

~~~java
import java.util.*;

public class MultiSinkPublicationDemo {
    enum Target {
        WAREHOUSE(true),
        AUDIT(true),
        NOTIFY(false);

        private final boolean required;
        Target(boolean required) {
            this.required = required;
        }
        boolean required() {
            return required;
        }
    }

    enum DeliveryStatus {
        PENDING,
        COMMIT_UNKNOWN,
        RETRYABLE_FAILURE,
        CONFIRMED,
        BLOCKED
    }

    enum OverallStatus {
        PARTIAL_REQUIRED,
        REQUIRED_CONFIRMED_OPTIONAL_PENDING,
        ALL_CONFIRMED,
        BLOCKED
    }

    enum SinkAck { STORED, REPLAY_IGNORED }

    record Event(String eventId, String sku, long amountVnd) {}
    record SourceRow(String partition, int offset, Event event) {}

    record Report(
        String runId,
        int reportVersion,
        String inputSnapshot,
        String rulesVersion,
        Map<String, Integer> nextOffsets,
        Map<String, Long> amountBySku,
        long received,
        long accepted,
        long duplicate,
        long invalid,
        long grandTotal
    ) {
        Report {
            nextOffsets = Map.copyOf(nextOffsets);
            amountBySku = Map.copyOf(amountBySku);
        }
    }

    static final class RetryableDeliveryException
            extends RuntimeException {
        final boolean commitUnknown;
        RetryableDeliveryException(
            String reason, boolean commitUnknown
        ) {
            super(reason);
            this.commitUnknown = commitUnknown;
        }
    }

    static final class DeliveryConflictException
            extends RuntimeException {
        DeliveryConflictException(String reason) {
            super(reason);
        }
    }

    static final class InMemoryTarget {
        private final Map<String, Report> stored =
            new HashMap<>();
        private boolean failBeforeWriteOnce;
        private boolean loseAckAfterWriteOnce;

        InMemoryTarget(
            boolean failBeforeWriteOnce,
            boolean loseAckAfterWriteOnce
        ) {
            this.failBeforeWriteOnce = failBeforeWriteOnce;
            this.loseAckAfterWriteOnce = loseAckAfterWriteOnce;
        }

        SinkAck put(String deliveryId, Report report) {
            if (failBeforeWriteOnce) {
                failBeforeWriteOnce = false;
                throw new RetryableDeliveryException(
                    "TEMPORARY_BEFORE_WRITE", false);
            }
            Report old = stored.putIfAbsent(
                deliveryId, report);
            if (old != null && !old.equals(report)) {
                throw new DeliveryConflictException(
                    "VERSION_CONTENT_CONFLICT");
            }
            if (loseAckAfterWriteOnce) {
                // Write succeeded, yet coordinator
                // never received confirmation.
                loseAckAfterWriteOnce = false;
                throw new RetryableDeliveryException(
                    "ACK_LOST_AFTER_COMMIT", true);
            }
            return old == null
                ? SinkAck.STORED
                : SinkAck.REPLAY_IGNORED;
        }

        Report read(String deliveryId) {
            return stored.get(deliveryId);
        }

        int storedCount() {
            return stored.size();
        }
    }

    static final class DeliveryTask {
        DeliveryStatus status = DeliveryStatus.PENDING;
        int sendAttempts = 0;
        String lastError = "";
    }

    static final class Coordinator {
        final Report report;
        final EnumMap<Target, InMemoryTarget> sinks =
            new EnumMap<>(Target.class);
        final EnumMap<Target, DeliveryTask> journal =
            new EnumMap<>(Target.class);

        Coordinator(
            Report report,
            Map<Target, InMemoryTarget> targets
        ) {
            this.report = report;
            for (Target target : Target.values()) {
                InMemoryTarget sink = targets.get(target);
                if (sink == null) {
                    throw new IllegalArgumentException(
                        "TARGET_MISSING_" + target);
                }
                sinks.put(target, sink);
                journal.put(target, new DeliveryTask());
            }
        }

        String deliveryId(Target target) {
            return report.runId() + "/v"
                + report.reportVersion() + "/"
                + target.name();
        }

        void deliver(Target target) {
            DeliveryTask task = journal.get(target);
            if (task.status == DeliveryStatus.CONFIRMED
                || task.status == DeliveryStatus.BLOCKED) {
                return;
            }

            InMemoryTarget sink = sinks.get(target);
            String id = deliveryId(target);

            if (task.status == DeliveryStatus.COMMIT_UNKNOWN) {
                // Readback if prior ACK was lost.
                Report existing = sink.read(id);
                if (existing != null) {
                    if (!existing.equals(report)) {
                        task.status = DeliveryStatus.BLOCKED;
                        task.lastError = "READBACK_CONFLICT";
                        return;
                    }
                    task.status = DeliveryStatus.CONFIRMED;
                    task.lastError = "";
                    return;
                }
                // Retrying only because this target has an
                // idempotent put() contract in simulation.
            }

            task.sendAttempts =
                Math.addExact(task.sendAttempts, 1);
            try {
                sink.put(id, report);
                task.status = DeliveryStatus.CONFIRMED;
                task.lastError = "";
            } catch (RetryableDeliveryException ex) {
                task.status = ex.commitUnknown
                    ? DeliveryStatus.COMMIT_UNKNOWN
                    : DeliveryStatus.RETRYABLE_FAILURE;
                task.lastError = ex.getMessage();
            } catch (DeliveryConflictException ex) {
                task.status = DeliveryStatus.BLOCKED;
                task.lastError = ex.getMessage();
            }
        }

        boolean requiredConfirmed() {
            for (Target target : Target.values()) {
                if (target.required()
                    && journal.get(target).status
                        != DeliveryStatus.CONFIRMED) {
                    return false;
                }
            }
            return true;
        }

        void runOneCycle() {
            // Mandatory targets can be tried independently.
            for (Target target : Target.values()) {
                if (target.required()) {
                    deliver(target);
                }
            }
            // Illustrative policy: NOTIFY only after
            // both WAREHOUSE and AUDIT are confirmed.
            if (requiredConfirmed()) {
                for (Target target : Target.values()) {
                    if (!target.required()) {
                        deliver(target);
                    }
                }
            }
        }

        OverallStatus overall() {
            for (Target target : Target.values()) {
                if (target.required()
                    && journal.get(target).status
                        == DeliveryStatus.BLOCKED) {
                    return OverallStatus.BLOCKED;
                }
            }
            if (!requiredConfirmed()) {
                return OverallStatus.PARTIAL_REQUIRED;
            }
            for (Target target : Target.values()) {
                if (!target.required()
                    && journal.get(target).status
                        != DeliveryStatus.CONFIRMED) {
                    return OverallStatus
                        .REQUIRED_CONFIRMED_OPTIONAL_PENDING;
                }
            }
            return OverallStatus.ALL_CONFIRMED;
        }

        String targetStatuses() {
            StringJoiner labels =
                new StringJoiner(", ", "{", "}");
            for (Target target : Target.values()) {
                labels.add(target + "="
                    + journal.get(target).status);
            }
            return labels.toString();
        }
    }

    static SourceRow row(
        String partition, int offset,
        String id, String sku, long amount
    ) {
        return new SourceRow(
            partition, offset,
            new Event(id, sku, amount));
    }

    static Report buildReport(List<SourceRow> input) {
        Map<String, Integer> nextOffsets =
            new TreeMap<>(Map.of("P0", 0, "P1", 0));
        Map<String, Long> amountBySku = new TreeMap<>();
        Map<String, Event> seenIds = new HashMap<>();
        long received = 0L;
        long accepted = 0L;
        long duplicate = 0L;
        long invalid = 0L;

        for (SourceRow row : input) {
            Integer expected = nextOffsets.get(
                row.partition());
            if (expected == null
                || row.offset() != expected) {
                throw new IllegalStateException(
                    "SOURCE_COVERAGE_MISMATCH");
            }
            int next = Math.addExact(expected, 1);
            received = Math.addExact(received, 1L);

            Event e = row.event();
            if (e == null
                || e.eventId() == null
                || e.eventId().isBlank()
                || e.sku() == null
                || !Set.of("BOOK", "PEN")
                    .contains(e.sku())
                || e.amountVnd() <= 0L) {
                invalid = Math.addExact(invalid, 1L);
            } else {
                Event prior = seenIds.get(e.eventId());
                if (prior != null) {
                    if (!prior.equals(e)) {
                        throw new IllegalStateException(
                            "EVENT_ID_PAYLOAD_CONFLICT");
                    }
                    duplicate = Math.addExact(
                        duplicate, 1L);
                } else {
                    long nextTotal = Math.addExact(
                        amountBySku.getOrDefault(
                            e.sku(), 0L),
                        e.amountVnd());
                    amountBySku.put(e.sku(), nextTotal);
                    seenIds.put(e.eventId(), e);
                    accepted = Math.addExact(
                        accepted, 1L);
                }
            }
            nextOffsets.put(row.partition(), next);
        }

        long classified = Math.addExact(
            Math.addExact(accepted, duplicate), invalid);
        long grandTotal = amountBySku.values().stream()
            .mapToLong(Long::longValue)
            .reduce(0L, Math::addExact);
        if (classified != received
            || !nextOffsets.equals(
                Map.of("P0", 4, "P1", 4))
            || !amountBySku.equals(
                Map.of("BOOK", 270L, "PEN", 225L))
            || received != 8L || accepted != 6L
            || duplicate != 1L || invalid != 1L
            || seenIds.size() != 6
            || grandTotal != 495L) {
            throw new IllegalStateException(
                "REPORT_RECONCILIATION_FAILED");
        }

        return new Report(
            "sales-2026-11-29", 1,
            "orders-snapshot-v4", "aggregate-v2",
            nextOffsets, amountBySku,
            received, accepted, duplicate,
            invalid, grandTotal);
    }

    static void require(boolean ok, String reason) {
        if (!ok) throw new IllegalStateException(reason);
    }

    public static void main(String[] args) {
        List<SourceRow> input = List.of(
            row("P0", 0, "E-101", "PEN", 120),
            row("P1", 0, "E-105", "PEN", 50),
            row("P0", 1, "E-102", "BOOK", 200),
            row("P1", 1, "E-101", "PEN", 120),
            row("P0", 2, "E-103", "PEN", 30),
            row("P1", 2, "E-106", "BOOK", -5),
            row("P0", 3, "E-104", "BOOK", 70),
            row("P1", 3, "E-107", "PEN", 25)
        );
        Report report = buildReport(input);

        EnumMap<Target, InMemoryTarget> targets =
            new EnumMap<>(Target.class);
        // Warehouse COMMIT succeeds, yet first ACK is lost.
        targets.put(
            Target.WAREHOUSE,
            new InMemoryTarget(false, true));
        // Audit fails transiently before write on first try.
        targets.put(
            Target.AUDIT,
            new InMemoryTarget(true, false));
        // Notify also fails transiently on ITS first try.
        targets.put(
            Target.NOTIFY,
            new InMemoryTarget(true, false));

        Coordinator coordinator =
            new Coordinator(report, targets);

        coordinator.runOneCycle();
        require(coordinator.overall()
                == OverallStatus.PARTIAL_REQUIRED,
            "PHASE1_STATUS_FAILED");
        require(coordinator.journal.get(Target.WAREHOUSE)
                .status == DeliveryStatus.COMMIT_UNKNOWN
            && coordinator.journal.get(Target.AUDIT)
                .status == DeliveryStatus.RETRYABLE_FAILURE
            && coordinator.journal.get(Target.NOTIFY)
                .status == DeliveryStatus.PENDING,
            "PHASE1_DELIVERY_STATES_FAILED");
        System.out.println(
            "phase1 " + coordinator.targetStatuses()
                + " overall=" + coordinator.overall());

        coordinator.runOneCycle();
        require(coordinator.overall()
            == OverallStatus
                .REQUIRED_CONFIRMED_OPTIONAL_PENDING,
            "PHASE2_STATUS_FAILED");
        require(coordinator.journal.get(Target.WAREHOUSE)
                .status == DeliveryStatus.CONFIRMED
            && coordinator.journal.get(Target.AUDIT)
                .status == DeliveryStatus.CONFIRMED
            && coordinator.journal.get(Target.NOTIFY)
                .status == DeliveryStatus.RETRYABLE_FAILURE,
            "PHASE2_DELIVERY_STATES_FAILED");
        System.out.println(
            "phase2 " + coordinator.targetStatuses()
                + " overall=" + coordinator.overall());

        coordinator.runOneCycle();
        require(coordinator.overall()
            == OverallStatus.ALL_CONFIRMED,
            "PHASE3_STATUS_FAILED");
        System.out.println(
            "phase3 " + coordinator.targetStatuses()
                + " overall=" + coordinator.overall());

        // Fourth cycle emits no new attempts.
        coordinator.runOneCycle();
        require(
            coordinator.journal.get(Target.WAREHOUSE)
                .sendAttempts == 1
            && coordinator.journal.get(Target.AUDIT)
                .sendAttempts == 2
            && coordinator.journal.get(Target.NOTIFY)
                .sendAttempts == 2,
            "UNNECESSARY_RETRY_AFTER_CONFIRMATION");

        // Fresh coordinator journal over the SAME sinks:
        // sinks must be idempotent when receiving V1 again.
        Coordinator restarted =
            new Coordinator(report, targets);
        restarted.runOneCycle();
        require(restarted.overall()
            == OverallStatus.ALL_CONFIRMED,
            "RESTART_REPLAY_FAILED");

        for (Target target : Target.values()) {
            InMemoryTarget sink = targets.get(target);
            require(sink.storedCount() == 1
                && report.equals(
                    sink.read(coordinator.deliveryId(target))),
                "TARGET_READBACK_FAILED_" + target);
        }

        // Test same deliveryId with DIFFERENT payload:
        // must be rejected without overwriting canonical report.
        Report altered = new Report(
            report.runId(), report.reportVersion(),
            report.inputSnapshot(), report.rulesVersion(),
            report.nextOffsets(),
            Map.of("BOOK", 271L, "PEN", 225L),
            report.received(), report.accepted(),
            report.duplicate(), report.invalid(), 496L);
        boolean conflictRejected = false;
        try {
            targets.get(Target.WAREHOUSE).put(
                coordinator.deliveryId(Target.WAREHOUSE),
                altered);
        } catch (DeliveryConflictException ex) {
            conflictRejected =
                "VERSION_CONTENT_CONFLICT"
                    .equals(ex.getMessage());
        }
        require(conflictRejected
            && report.equals(
                targets.get(Target.WAREHOUSE).read(
                    coordinator.deliveryId(
                        Target.WAREHOUSE))),
            "CONTENT_CONFLICT_NOT_BLOCKED");

        System.out.printf(Locale.ROOT,
            "received=%d accepted=%d duplicate=%d"
              + " invalid=%d grandTotal=%d%n",
            report.received(), report.accepted(),
            report.duplicate(), report.invalid(),
            report.grandTotal());
        System.out.println("amountBySku="
            + new TreeMap<>(report.amountBySku()));
        System.out.println("nextOffsets="
            + new TreeMap<>(report.nextOffsets()));
        System.out.println("eachTargetStoredReports=1");
        System.out.println("freshCoordinatorReplay=PASS");
        System.out.println("sameVersionConflictRejected=true");
        System.out.println("publicationReconciliation=PASS");
    }
}
~~~

Run on Java 17 or newer:

~~~bash
javac MultiSinkPublicationDemo.java
java MultiSinkPublicationDemo
~~~

### 12.2. Expected Output

~~~text
phase1 {WAREHOUSE=COMMIT_UNKNOWN, AUDIT=RETRYABLE_FAILURE, NOTIFY=PENDING} overall=PARTIAL_REQUIRED
phase2 {WAREHOUSE=CONFIRMED, AUDIT=CONFIRMED, NOTIFY=RETRYABLE_FAILURE} overall=REQUIRED_CONFIRMED_OPTIONAL_PENDING
phase3 {WAREHOUSE=CONFIRMED, AUDIT=CONFIRMED, NOTIFY=CONFIRMED} overall=ALL_CONFIRMED
received=8 accepted=6 duplicate=1 invalid=1 grandTotal=495
amountBySku={BOOK=270, PEN=225}
nextOffsets={P0=4, P1=4}
eachTargetStoredReports=1
freshCoordinatorReplay=PASS
sameVersionConflictRejected=true
publicationReconciliation=PASS
~~~

### 12.3. What Is Verified?

| Check | Verified in Demo | Not Proven |
| --- | --- | --- |
| `received=8` and counts | Every delivery classified into one branch | Real source always provides complete data |
| `BOOK=270,PEN=225` | Logical report matches fixed dataset | Arbitrary business rules or FX conversions |
| Phase 1 `PARTIAL_REQUIRED` | Does not treat one likely commit as job complete | Coordinator recovery state durability |
| Phase 2 `REQUIRED_CONFIRMED_OPTIONAL_PENDING` | Separates mandatory vs. optional obligations | Optional outbox surviving power loss |
| Phase 3 `ALL_CONFIRMED` | Destinations confirmed via demo API | Real email reaching user's inbox |
| `freshCoordinatorReplay=PASS` | Resending same report does not multiply stored copies | Durability across real sink process restarts |
| `sameVersionConflictRejected=true` | Same delivery ID with differing content does not overwrite | Cross-node/cross-transaction conflict handling |
| `eachTargetStoredReports=1` | Each simulated sink stores one V1 copy | System-wide exactly-once |

### 12.4. Why Doesn't the Coordinator Try NOTIFY Immediately?

That is an **illustrative ordering policy**, not a technical constraint of multi-destination delivery. Requiring notifications only after report and audit commit avoids alerting users to a report not yet eligible.

A different contract could allow **concurrent fan-out** to all destinations and track per-target status. In that case:

- Do not assume sink commit order matches API call order.
- Each task still carries its own delivery ID.
- Never treat NOTIFY success as proof WAREHOUSE committed.
- Handle users receiving notifications before the report becomes queryable.

### 12.5. Distinguishing `COMMIT_UNKNOWN` and `RETRYABLE_FAILURE` in Code

In phase 1:

- WAREHOUSE persisted the report yet lost the ACK. Coordinator records `COMMIT_UNKNOWN`.
- AUDIT wrote nothing and simulated a pre-write error. Coordinator records `RETRYABLE_FAILURE`.

In phase 2:

- WAREHOUSE is **read back** from storage; matching content marks `CONFIRMED` **with zero extra writes**.
- AUDIT retries the same delivery ID and succeeds.
- NOTIFY hits its first transient error, without undoing the two confirmed targets.

The two failure branches recover differently because **commit certainty differs**.

### 12.6. Demo Limitations to Understand Before Applying

1. `InMemoryTarget` and `Coordinator.journal` are RAM `Map`s. A real JVM restart **wipes both**; idempotency logic is illustrated only by instantiating a new coordinator against the same sink objects.
2. There is no **durable source ACK/checkpoint/outbox transaction**. Real deployments must persist the publication plan before source progress is treated as safe.
3. `Map` and `DeliveryTask` lack multi-thread synchronization. Parallel dispatchers require leases/fencing/CAS and real idempotency.
4. Each target holds the **entire `Report`**; in reality warehouse/audit/notify may use distinct payloads yet bind to the same publication ID and version.
5. `read()` in the demo is always synchronous and strongly consistent; distributed systems face **replica lag**, permission errors, or unsupported readback.
6. There are no retry clocks, exponential backoff, jitter, circuit breakers, retry budgets, or DLQs; all `runOneCycle()` calls are driven explicitly by `main`.
7. NOTIFY's failure is simulated **before sending**, not an email provider finishing send while losing the ACK. With real email, duplicate prevention depends on provider support or alternative designs.
8. Multiple concurrent report versions, corrections, retractions, or supersede policies are not modeled. Production must decide whether V2 can dispatch while V1 stays partial.
9. The model lacks multi-target **atomic visibility** or compensation. It models **eventual confirmation** with observable partial failures.
10. Verifies data and state over one tiny batch; **not a concurrency/throughput benchmark**, and does not prove end-to-end exactly-once.

## 13. Source Offsets, Checkpoints, and Publication State

When consuming from a broker/log, **computed** does not mean **published**. Define when a source position can be ACKed safely.

### 13.1. The Most Dangerous Failure Window

~~~text
1. Worker reads and aggregates P0/P1 into report V1
2. Worker ACKs source offsets up to P0=4,P1=4
3. Worker prepares to dispatch to WAREHOUSE/AUDIT/NOTIFY
4. CRASH before any durable publication plan exists
~~~

If the source can no longer replay ACKed records and the report sat only in RAM, **all outputs can vanish**. Multi-destination coordination works only when the **source of truth** for publish obligations survives crashes.

### 13.2. Three Ways to Protect Pending Obligations

| Pattern | What It Protects | What Must Be Verified |
| --- | --- | --- |
| **Transactional state + outbox** | One transaction creates result and delivery tasks | Source progress/recovery never skips an un-replayable transaction |
| **Checkpoint with publication state** | State, positions, and output intents form one consistent cut | Checkpoint confirmed; sink commit/retries follow protocol |
| **Source replay + idempotent report sink** | Crash recomputes from safe source position | Source retains input, rules/snapshots match, sinks deduplicate |

Never store only `lastProcessedOffset` and treat it as **proof that destinations received output**.

### 13.3. Source Progress Differs from Outbox Progress

~~~text
safeSourceNextOffsets = {P0:4, P1:4}
publication V1         = DURABLE_PLAN
warehouse delivery     = CONFIRMED
audit delivery         = RETRYABLE_FAILURE
notify delivery        = PENDING
~~~

This state **can be valid** if publication V1 is durably persisted and will continue delivering independently after source ACK. Conversely, if tasks live only in RAM, advancing source ACKs turns a transient publish glitch into **permanent output loss**.

Separate two questions:

- **How far is the input prefix safe?** Determined by source positions + checkpoints/state.
- **How far is each output obligation?** Determined by outbox/journal + per-target commit receipts.

### 13.4. Checkpoint Completed Yet Sinks Uncommitted

A checkpoint may contain complete report V1 and pending tasks so recovery can resume dispatching. Yet **checkpoint completed** does not mean **publication completed**. Specifically:

- Output snapshots need stable versions.
- `COMMIT_UNKNOWN` must keep reconciling.
- Already-confirmed tasks must not trigger fresh effects on replay.
- Terminal job status writes only after mandatory publication criteria pass.

If a sink commits **before** the checkpoint/cursor writes, restarts may resend the old report—which is why destination idempotency matters.

## 14. Batch, Micro-Batch, and Streaming: How Multi-Destination Publication Differs

| Dimension | Finite Batch | Micro-Batch | Continuous Streaming |
| --- | --- | --- | --- |
| **Result scope** | Final manifest report | Per-epoch result | Per-key/window updates or snapshots |
| **When published** | After completion barrier and quality gate | After epoch output is prepared | At event/window/transaction boundaries |
| **Version** | `(jobId,runId,reportVersion)` | `(jobId,epoch,outputVersion)` | `(key,window,revision)` or transaction ID |
| **Multi-target state** | Report delivery tasks | Per-epoch tasks | Continuously growing and cleaned-up outbox/state |
| **Partial failure** | Warehouse done, audit missing | Sink A commits epoch 41, sink B does not | Consumer X sees rev 3 while Y stays at rev 2 |
| **Recovery** | Retry from immutable report | Retry epoch from checkpoint | Replay keyed/window state + idempotent updates |
| **Completion** | Job terminal per mandatory obligations | Per-epoch terminal | Per window/offset/commit; never global EOF |

### 14.1. Batch: Publish Only After Logical Tasks Complete

Suppose four partitions ran six task attempts due to retries:

~~~text
logical partitions = P0, P1, P2, P3
task attempts       = P0a,P1a,P1b,P2a,P3a,P3b
~~~

If fan-in sums both P1a and P1b before sending to three sinks, totals double **before multi-sink publication**. Deduplicate or pick **one valid result per logical partition** per attempt/epoch policy before the completion barrier.

Create publication V1 only after:

- Complete manifests/partitions.
- Quality and per-branch count/amount checks pass.
- No pending/gaps exist unless permitted by contract.
- Immutable output is sealed.
- Destinations receive the exact same `publicationId`/version.

### 14.2. Micro-Batch: One Epoch Can Be Partial

~~~text
epoch 41:
  warehouse=CONFIRMED
  audit=CONFIRMED
  notify=PENDING

epoch 42:
  warehouse=CONFIRMED
  audit=COMMIT_UNKNOWN
  notify=PENDING
~~~

If downstream demands **epoch ordering**, never let epoch 43 jump ahead of 42 in a way that lets older reports overwrite newer ones. Specify policies for:

- **Per-target epoch ordering** and monotonic versions.
- How far ahead one target may advance independently.
- Whether late retries/ACKs of old epochs still apply.
- When a newer snapshot supersedes an older epoch instead of requiring every revision delivered.

No single rule fits all: an immutable audit log may require **every epoch**, while a materialized cache may need only the **latest snapshot** if supported by contract and source proof.

### 14.3. Streaming: Revisions and Window Outputs

Window `[10:00,10:05)` may emit:

~~~text
W0 revision 1 ON_TIME at watermark 10:05
W0 revision 2 LATE_UPSERT at watermark 10:06
W0 revision 3 FINAL at watermark 10:07
~~~

If warehouse receives revision 3 while notification still holds revision 1:

- Never send "report is final" notifications based on revision 1.
- For snapshot/upsert sinks, enforce **monotonic revisions** rejecting older versions.
- For delta/retraction sinks, apply all changes in order/idempotently.
- Retaining outbox tasks for every revision swells queues; enforce cleanup/supersede policies.

Sending notifications only at `FINAL` is a **product/business decision**, not an automatic side effect of watermarks.

### 14.4. Distributed: Stale Owners and Late Commits

Worker W1 owned `publication V2`; after failover, W2 took a new epoch:

~~~text
W1 epoch 7: write request for V2 in flight
W2 epoch 8: authorized retry or V3 write succeeds
W1 epoch 7: late request/commit arrives
~~~

If the sink accepts "last request to arrive", V2 overwrites V3. Enforce **version guards at the sink** alongside coordinator leases/epochs/fencing on task ownership.

**Idempotency by delivery ID stops duplicating one version, yet does not stop an old version from overwriting a newer version** unless the sink enforces version ordering.

## 15. Concurrent Fan-Out and Ordering Issues

Dispatching to all targets concurrently cuts total wait time, yet does not fuse them into a single commit.

### 15.1. Futures Pattern

Suppose:

~~~text
futureWarehouse = send(W, report V1)
futureAudit     = send(A, report V1)
futureNotify    = send(N, report V1)
~~~

If `futureWarehouse` succeeds, `futureAudit` fails, and `futureNotify` is still running:

- Never return `SUCCEEDED` after the first future finishes.
- Never drop remaining futures or swallow exceptions.
- Never assume **canceling the local Future** undoes warehouse's committed write.
- Record each outcome in the journal with timeout/lease policies.
- Distinguish client-side `future` completion from sink-side transaction commit.

### 15.2. `CompletableFuture.allOf()` Is Not a Distributed Transaction

`allOf()` waits on a group of futures inside a JVM; it **does not roll back** side effects at other services when one future fails. Moreover, if a task times out while the remote service keeps running, canceling the future **does not cancel the remote work**.

Concurrent coordination must retain:

1. Task list and idempotency keys.
2. Outcomes/exceptions **per individual task**.
3. Leases/fencing for post-crash retries.
4. Per-target completion semantics.
5. Rollup conditions for required/optional targets.

Never cite concurrent worker execution as proof of atomic all-target publication.

### 15.3. Fan-In: One Logical Result, Multiple Delivery Obligations

~~~mermaid
flowchart TD
    P["Reconciled Result V1"] --> O["Durable publication plan"]
    O --> W["Delivery WAREHOUSE/V1"]
    O --> A["Delivery AUDIT/V1"]
    O --> N["Delivery NOTIFY/V1"]
    W --> JW["Receipt/status W"]
    A --> JA["Receipt/status A"]
    N --> JN["Receipt/status N"]
    JW --> G{"Both REQUIRED confirmed?"}
    JA --> G
    G -->|Yes| R["Required result ready"]
    G -->|No| X["PARTIAL_REQUIRED / retry"]
    JN --> Z["Separate optional delivery state"]
~~~

**Ready** status comes from evaluating obligations, not **summing receipt counts**. If audit is mandatory and you hold 2 warehouse receipts and 0 audit receipts, `successfulReceipts=2` **fails the condition**.

## 16. Specific Guarantees for Audit and Notification

These two destinations often get mishandled because they behave differently from a warehouse.

### 16.1. Audit Logs Are Not Overwritable Reports

An audit log may require **immutable records** holding:

~~~text
publicationId
sourceSnapshot
rulesVersion
contentDigest
outputCommitVersion
actor/processingRun
createdAt
~~~

If an `auditRecordId` already exists with differing content, that is a **data conflict**, not an overwrite opportunity. Compliance often mandates append-only storage with duplicate-key suppression, logging approved amendments as **separate correction events** rather than silently editing history.

If AUDIT is mandatory, marking `REQUIRED_CONFIRMED` before audit commits violates the publication contract itself.

### 16.2. Notifications Are Hard-to-Recall Side Effects

Suppose an email sends cleanly yet the provider times out. A fixed email request ID **can** prevent duplicates **only if the provider guarantees idempotency within that scope**. Otherwise, the system must:

- Record `COMMIT_UNKNOWN` or `DELIVERY_UNKNOWN`.
- Reconcile via provider APIs if available.
- Accept and document guarantee limits (possible duplicates or manual review).
- Consider sending a **link to the canonical report** instead of embedding unsettled numbers.
- Avoid minting a new notification version while V1 stays unverified.

**Never claim "exactly-once email delivery" merely because the outbox dispatcher picked up the task once in RAM.**

### 16.3. Optional Does Not Mean Forgettable

If NOTIFY is optional for **business readiness** yet carries a 15-minute delivery SLA, the system needs:

- Durable task persistence after WAREHOUSE/AUDIT confirm.
- Alerts when pending exceeds SLA.
- Retry/backoff rules and budget exhaustion handling.
- A distinct state like `OPTIONAL_DELIVERY_FAILED` if uncompletable.
- Audit records for any waived/skipped notification (if permitted).

Never delete pending tasks when marking a job `REQUIRED_CONFIRMED_OPTIONAL_PENDING`.

## 17. Partial-Failure Matrix and Handling

Treat each destination as a participant with its own lifecycle. At disconnection or crash time, the coordinator must **preserve what is known for sure vs. what remains uncertain**.

| Failure Window | Possible Remaining State | Safe Handling |
| --- | --- | --- |
| Before creating publication plan | Report computed yet no outbox | Do not ACK source unless replayable; persist plan durably |
| Plan saved, not yet dispatched | All targets `PENDING` | Dispatcher reads pending and starts sending |
| WAREHOUSE commits, AUDIT not tried | W confirmed, A pending | Proceed to audit; do not mark all complete |
| WAREHOUSE commits, ACK lost | W `COMMIT_UNKNOWN` | Readback or idempotent retry under same key |
| AUDIT fails pre-write | A `RETRYABLE_FAILURE` | Backoff retry; no need to roll back W |
| AUDIT times out post-request | A `COMMIT_UNKNOWN` | Never conclude uncommitted |
| NOTIFY fails after both required done | `REQUIRED_CONFIRMED_OPTIONAL_PENDING` | Keep optional task durable, monitor SLA |
| Same delivery ID, different payload | `BLOCKED/CONFLICT` | Halt and reconcile canonical payload |
| Coordinator crashes after W confirms before journal write | Journal still marks W pending | Resume with same key; sink deduplicates or readback confirms |
| Two dispatchers grab same task | Duplicate attempts | Leases/fencing + target idempotency |
| V2 dispatched while V1 still pending | Interleaved versions | Enforce version/retraction/supersede policy |
| Sink commits stale V1 after V2 | Overwrites newer version | Sink enforces monotonic version/epoch |
| Sink rejects due to schema | Permanent error | Do not retry identical payload; fix/migrate |
| Source retention expires before outbox durable | Potential result loss | BLOCK/restore from canonical snapshot; never fake success |
| Journal corrupted or missing a delivery task | Missing obligation | Recover from publication manifest + durable ledger, reconcile |
| NOTIFY may have sent email without readback | `DELIVERY_UNKNOWN` | Manual/provider-specific workflow; never claim exactly-once |

### 17.1. Prolonged Destination Outage

If AUDIT is mandatory and unreachable for 30 minutes:

- Never flip `required=false` automatically to force reports "complete".
- Never buffer unbounded requests in an in-RAM `ArrayList`.
- Use bounded outboxes, backpressure/quotas, or durable task queues.
- Track **oldest pending age** and SLA headroom.
- Stop source progress from advancing too far if recovery lacks durable outbox guarantees.
- If eligible, let warehouse queries read the committed report while flagging **partial publication** clearly where required.

Whether a report is **queryable at one destination** and whether the **job completed all obligations** can differ.

### 17.2. Non-Retryable Errors

An audit payload missing a required field is a **schema error**—retrying a million times will not turn invalid data valid.

Proper workflow:

1. Preserve an immutable copy of the failing payload and `deliveryId`.
2. Mark `BLOCKED/PERMANENT_FAILURE`.
3. Record category, target, and schema/rules versions.
4. Route to an approved data/mapping remediation workflow.
5. If producing output V2 as a fix, mint a new version and handle V1 across all targets.
6. Never silently alter V1's payload while reusing V1's `deliveryId`; that breaks idempotency.

### 17.3. When Sources Have Corrections

Suppose V1 reported BOOK=270, PEN=225. Reconciliation later catches an error requiring adjustment:

~~~text
V1: BOOK=270, PEN=225, total=495
V2: BOOK=260, PEN=225, total=485
~~~

Publishing V2 must be a **new versioned event** carrying provenance and correction reason. Determine:

- Does the warehouse take V2 via **snapshot replacement** or a -10 delta?
- Does audit append a correction record rather than editing V1 (usually never mutate immutable history)?
- Does V1's notification require a follow-up correction notice?
- If V1 is still partial, must **V1 finish delivering** before V2, or does V2 supersede V1?
- How do you stop late V1 requests from overwriting V2?

A single generic `retry()` cannot decide this across all targets.

## 18. Backpressure and Throttling in the Publication Coordinator

When downstream slows down, each target has different capacity and limits. A single shared queue without per-target isolation lets one stalled sink block every other sink.

### 18.1. Per-Target Queues vs. One Shared Queue

| Design | Pros | Risks |
| --- | --- | --- |
| Single shared queue | Easy to build, serialized order | Slow target causes head-of-line blocking |
| Per-target queues/workers | Isolates capacity, retries, quotas | Must still maintain global publication plan and dependencies |
| Partitioned by `publicationId` | Preserves single-report ordering | Hot publications; cannot isolate per-target throughput |
| Partitioned by `(target,reportKey)` | Optimizes per-target ordering and scale | Needs fan-in to compute final ledger status |

For independent destinations, prefer **per-destination retries/backpressure**, while enforcing dependencies like `NOTIFY` waiting on mandatory targets via a state machine rather than hoping queue delays keep them in order.

### 18.2. Bounded In-Flight and Backoff

Throttling limits might look like:

~~~text
WAREHOUSE maxInflight=16, retryBudget=5
AUDIT     maxInflight=4,  retryBudget=8
NOTIFY    maxInflight=2,  retryBudget=3
~~~

These are **illustrative numbers**, not recommended defaults. Tune real values from rate limits, payload sizes, commit latency, SLOs, and backend capacity.

Transient errors can use exponential backoff with jitter and respect `Retry-After` if supported:

\[
delay_n\approx \min(
delay_{\max},\; base\times2^n
)+jitter
\]

Never let thousands of workers retry on the exact same fixed interval when a destination recovers; that causes **retry storms**.

### 18.3. Do Not "Drop to Keep Latency Pretty"

If optional NOTIFY still carries a 15-minute SLA, dropping tasks when queues fill **does not shrink committed work**—it merely erases proof of unfulfilled obligations. Instead:

- Enforce transparent admission quotas/overflow policies.
- Use durable storage or TTL-governed retry scheduling per contract.
- Alert when approaching capacity.
- Apply backpressure upstream if the publication ledger cannot accept safely.
- Transition to `BLOCKED/EXPIRED/WAIVED` with decision evidence if SLAs cannot be met.

**You cannot optimize throughput by dropping unconfirmed delivery tasks.**

## 19. Observing Publication State and Partial Failures

Dashboards must answer **which target**, **which version**, **which cause**, and **how many obligations are committed**—not merely one aggregate success rate.

| Metric/Attribute | Type | Meaning |
| --- | --- | --- |
| `publication_plans_created_total` | Counter | Plans created |
| `publication_plans_durable_total` | Counter | Recoverable plans |
| `publication_required_pending` | Gauge | Unconfirmed mandatory obligations |
| `publication_optional_pending` | Gauge | Unconfirmed optional obligations |
| `publication_partial_required_total` | Counter | Reports entering partial-required state |
| `delivery_attempts_total{target,result}` | Counter | Attempts per target by outcome |
| `delivery_commit_unknown` | Gauge | Obligations with unknown remote commit |
| `delivery_retryable_failures` | Gauge | Obligations awaiting transient retry |
| `delivery_blocked_total{target,reason}` | Counter | Permanent/conflict errors |
| `delivery_idempotent_replay_total` | Counter | Duplicate sends ignored by sinks |
| `delivery_readback_verified_total` | Counter | Successful remote commit verifications |
| `delivery_oldest_pending_age_seconds` | Gauge | Age of oldest pending obligation |
| `delivery_commit_latency_seconds` | Histogram | Commit/receipt latency per target |
| `delivery_end_to_end_age_seconds` | Histogram | Time from report ready to target confirmed |
| `outbox_queue_depth`, `outbox_queue_bytes` | Gauge | Backlog and memory/storage pressure |
| `outbox_dead_letter_pending` | Gauge | Obligations needing manual intervention |
| `publication_version_skew` | Gauge/summary | Committed version lag between destinations |
| `source_to_publication_lag_seconds` | Histogram | Data freshness for recipients |
| `publication_reconciliation_mismatch_total` | Counter | Data/payload mismatches against canonical |

### 19.1. Do Not Average Away Partial Failures

Suppose 100 reports:

~~~text
Warehouse confirmed: 100/100
Audit confirmed    :  96/100
Notify confirmed   :  90/100
~~~

Never say "the system is 95.3% successful" and imply 95.3 reports completed. If both WAREHOUSE and AUDIT are mandatory, eligible reports are at most **96** (if all 96 audit-confirmed reports also confirmed in warehouse); if sets differ, count **per `publicationId`**.

Even with `WAREHOUSE=100/100`, `AUDIT=96/100`, `NOTIFY=90/100`, NOTIFY's rate does not gate mandatory readiness when optional, yet can still breach notification SLAs.

### 19.2. Do Not Confuse ACK Counts with Confirmed Deliveries

A destination returning "accepted into email queue" has not delivered to the inbox. `delivery_attempts_total{result="2xx"}` is not necessarily `delivery_confirmed_total` under the recipient contract.

For every metric, document:

- ACK from **which API layer**?
- Which durability guarantees does the destination provide?
- What does readback verify?
- Are `COMMIT_UNKNOWN` items counted as success? (**No**, lacking evidence.)

### 19.3. Bound Metric Labels

Never attach `eventId`, recipient email, account numbers, or unbounded `publicationId` as metric labels. Keep labels bounded (`target`, `stage`, `status`, `errorClass`) and store per-publication details in an access-controlled **journal/audit**.

### 19.4. Useful Alerts

- **Any** mandatory report exceeding deadline while still partial.
- `COMMIT_UNKNOWN` lingering past the readback window.
- Sustained `AUDIT` 5xx/timeouts growing backlog.
- Large version skew between warehouse and audit.
- Non-zero `content conflict` rate.
- Full outbox or rising `oldest_pending_age` while dispatchers make zero progress.
- Missing publication plan after source checkpoint/ACK.
- Growing `REQUIRED_CONFIRMED_OPTIONAL_PENDING` counts breaching NOTIFY SLAs.

Alerts must tell operators **which action and which destination** need attention, not merely a cluster-wide retry total.

## 20. Partial-Failure Test Matrix

One clean run against three healthy sinks **does not prove** fan-out logic works. Test the exact moments when two targets succeed while the third fails or becomes uncertain.

| Test Case | Injected Fault | Required Outcome |
| --- | --- | --- |
| Three targets healthy | All commits/readbacks succeed | `ALL_CONFIRMED`, each target holds one versioned copy |
| WAREHOUSE done, AUDIT timeout | Partial required | Not `SUCCEEDED`; AUDIT task remains retryable |
| WAREHOUSE commits, ACK lost | `COMMIT_UNKNOWN` | Readback by same key; no new delta sent |
| AUDIT fails pre-write | `RETRYABLE_FAILURE` | Retry AUDIT without touching warehouse |
| NOTIFY fails after required targets done | Optional pending | Can report required ready **if contract permits**, NOTIFY task stays durable |
| NOTIFY sent yet ACK lost | Delivery uncertain | Do not blindly resend if provider lacks idempotency |
| Two dispatchers grab same task | Duplicate attempts | Sink deduplicates; state journal uses CAS/fencing |
| Restart after W commit before journal ACK | Journal stale | Idempotent retry or readback promotes W to confirmed |
| Same delivery ID, different payload | Conflict | `BLOCKED`, canonical copy not overwritten |
| Report V2 before V1 finishes | Version skew | Apply supersede/ordering policy; V1 must not overwrite V2 |
| Source offset ACKed before durable plan | Crash | Test must catch **lost output obligation** and fail design |
| Source missing partition | Partial input | Do not create final report for fan-out |
| Too-fast retries after 429 | Throttle storm | Backoff/jitter/quotas; no unbounded load spike |
| Sink down past SLA | Pending age grows | Alert/escalation; never silently waive mandatory |
| Journal loses optional task after job ready | Restart | Detect missing task and restore from durable plan |
| Sink ACKs accepted yet non-durable | Data lost on sink restart | Test receipt/readback semantics |
| Worker rebalance with stale request on wire | Stale attempt commits late | Epoch/version guards block overwrite |

### 20.1. Differential Tests Before and After Fan-Out

Before calling sinks:

~~~text
oracle:
  source={P0:4,P1:4}
  accepted=6,duplicate=1,invalid=1
  amountBySku={BOOK:270,PEN:225}
  grandTotal=495
~~~

After destinations confirm, verify:

- WAREHOUSE report V1 has matching source snapshot, rules version, and totals.
- AUDIT record V1 holds matching canonical report digest/metadata.
- NOTIFY (if confirmed) references exact report V1, not a draft.
- Each target recorded **one logical delivery** for V1's `deliveryId`.
- Any `COMMIT_UNKNOWN` target is **excluded from confirmed** during reconciliation.

Never compare only `grandTotal=495`. `BOOK=275,PEN=220` also sums to 495 yet **is wrong per SKU**.

### 20.2. Metamorphic Tests

Given an immutable report:

1. **Permute order of trying independent destinations:** eventual final content per target stays identical when ordering is unconstrained.
2. **Resend same `deliveryId`/payload:** each target retains one logical effect.
3. **Drop post-commit ACK:** readback/idempotent retry eventually confirms without raising effect count.
4. **Inject transient pre-commit failures:** raises attempts/latency yet final content stays invariant with valid retries.
5. **Restart dispatcher:** pending obligations remain discoverable in durable outbox.
6. **Change worker count/partition owners:** final versions/provenance and target receipts stay identical.
7. **Reuse key with differing payload:** must raise conflict rather than picking "newer wins".

These transformations uncover bugs that happy-path tests miss.

### 20.3. Mandatory Negative Tests

~~~text
sameId / samePayload -> IDEMPOTENT_SUCCESS
sameId / differentPayload -> CONFLICT
unknownCommit + readbackMatches -> CONFIRMED
unknownCommit + readbackDifferent -> BLOCKED
requiredPending -> NOT_FULLY_SUCCEEDED
optionalPending -> REQUIRED_READY + PENDING_OBLIGATION
sourceIncomplete -> DO_NOT_PUBLISH_FINAL
outboxMissingAfterAck -> RECOVERY_CONTRACT_VIOLATION
~~~

Depending on the provider, `readback` may fail or be eventual-consistent; test **readback initially absent then appearing late** rather than treating "not immediately visible" as proof of non-commit.

### 20.4. Where to Inject Failures?

Inject crashes:

1. After aggregate completes, **before publication plan is durable**.
2. After durable plan, **before first dispatch**.
3. After WAREHOUSE commit, **before ACK**.
4. After WAREHOUSE confirmed, before AUDIT request.
5. After AUDIT commit, before journal writes `CONFIRMED`.
6. After mandatory ready, before NOTIFY dispatches.
7. When NOTIFY fails and job records required-ready state.
8. When dispatcher lease expires while old request still executes.
9. When sink already received V2 and a stale V1 retry arrives.
10. After all targets confirm, **before terminal status persists**.

At every point:

\[
EffectsAfterRecovery\quad
\text{must match}\quad
PublicationContract
\]

Never check only attempt counts: verify the **actual stored report at each target** and version history.

## 21. Runbook When Only Some Destinations Received Results

### 21.1. Step A — Establish Scope and Canonical Output

1. Locate `runId/reportVersion` in the canonical publication plan.
2. Verify input snapshot, source positions, rules version, report hash/totals, and quality gate.
3. Read **required/optional destination list** from the pinned plan; never edit it to whitewash current state.
4. Confirm logical results are genuinely accurate. If wrong, initiate a **new correction/version** rather than retrying bad data.

### 21.2. Step B — Build a Per-Destination Status Table

Example:

| Target | Status | Evidence | Next Action |
| --- | --- | --- | --- |
| WAREHOUSE | `CONFIRMED` | Report V1 query matches digest | Do not resend as fresh command |
| AUDIT | `COMMIT_UNKNOWN` | Request timed out, no receipt | Readback by delivery ID |
| NOTIFY | `PENDING` | Not yet dispatched | Wait for mandatory confirmed |

**Never treat AUDIT's timeout as "definitely failed pre-write".** Check remote-commit verification first.

### 21.3. Step C — Classify Failures and Decide Retries

1. Pre-commit `RETRYABLE_FAILURE`: backoff and retry with the **same delivery ID**.
2. `COMMIT_UNKNOWN`: read target state; if retrying, ensure suitable idempotency/transactions.
3. `VERSION_CONTENT_CONFLICT`: stop and inspect canonical data, versions, and serialization.
4. Schema/permission errors: fix contract or configuration; stop infinite retries.
5. No readback/dedup capability: flag uncertainty and escalate to manual reconciliation for irreversible side effects.

### 21.4. Step D — Controlled Resumption

1. Verify current dispatcher's lease/epoch.
2. Re-read durable journal before each new decision.
3. Dispatch only unconfirmed obligations per contract.
4. Bound per-target concurrency and rates.
5. Persist outcomes and receipts; if a worker crashes between commit and journal, retries must stay idempotent.
6. Reconcile **all required targets**, not solely the recovered target.

### 21.5. Step E — Verify and Publish Overall Status

1. If any required target is pending/unknown/blocked: **do not report mandatory completion**.
2. If required confirmed while optional pending: use **required ready, optional pending** if contract permits; optional task must remain persisted.
3. Once all confirm: report `ALL_CONFIRMED` with per-target receipts and versions.
4. Persist terminal status durably; if terminal ACK drops, re-read before minting a new state.
5. Save incident timeline, retries, delays, and corrections for audit/SLA reporting.

### 21.6. When to BLOCK and Escalate to Humans

- Canonical report/version cannot be found.
- `payloadDigest` differs across required targets.
- Same delivery ID yet remote already holds a different payload.
- Source coverage or quality gate failed.
- Outbox and source progress can no longer be reconstructed.
- No safe retry guarantee for an irreversible side effect.
- Sink idempotency/retention window expired.
- Mandatory audit proof cannot be collected.
- Stale owner could overwrite newer versions and fencing is missing.

**Halting with an explanation and preserved evidence beats falsely reporting success when verification is impossible.**

## 22. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "At least one sink wrote, so the job succeeded." | Must fulfill **all mandatory obligations** per plan. |
| "Three HTTP 200s mean an atomic commit." | Each API has its own commit boundary; no shared transaction. |
| "Warehouse succeeded, audit failed, so just delete warehouse." | Rollback/compensate only under safe contracts—never delete ad hoc. |
| "Timeout means the sink definitely didn't write." | It may have committed with a lost ACK -> `COMMIT_UNKNOWN`. |
| "Retry with a fresh UUID for easier debugging." | Changing identity makes the sink treat it as a new effect. |
| "Outbox gives automatic exactly-once." | Outbox dispatchers usually run at-least-once; sinks still need idempotency. |
| "`ConcurrentHashMap` is a multi-sink transaction." | In-JVM thread safety does not span remote commits. |
| "`CompletableFuture.allOf()` rolls back succeeded tasks." | It never rolls back external side effects. |
| "`cancel()` on a remote request means nothing wrote." | Local cancellation does not prove remote cancellation. |
| "NOTIFY is optional so dropping its task is fine." | Optional for readiness can still carry delivery SLAs and obligations. |
| "Audit records can be fixed by overwriting old ones." | Many audit contracts mandate immutable records / separate corrections. |
| "Two targets having the same grand total match." | Compare by key/window/version and provenance. |
| "Using 2PC makes every system exactly-once." | Covers only participating resources and in-protocol effects. |
| "Sagas can undo every side effect." | Compensation is not atomic rollback; emails cannot be unsent. |
| "V2 arriving before V1 doesn't matter." | Sinks need monotonic ordering/fencing and correction policies. |
| "Sink ACK means the end recipient read it." | ACK semantics vary by layer; accepted differs from delivered/read. |
| "Source can ACK before saving the output plan." | Crashes can lose all obligations permanently. |
| "Destination A is slow, so add unlimited workers." | Causes retry storms, rate limits, and worse failures. |
| "Report V1 was partial, so just mutate V1's payload." | Same version differing payload must conflict; create correction V2. |
| "One count of successfulCalls is enough." | Need status/receipt vectors per target and publication ID. |
| "Once confirmed, receipts don't need saving." | Recovery/auditing needs evidence, retention, and provenance. |

## 23. Practice Scenarios

### Scenario A — Audit Failed, Warehouse Already Has the Report

~~~text
runId=R01, version=1
warehouse: CONFIRMED
audit    : RETRYABLE_FAILURE
notify   : PENDING
~~~

**Prompt:** May we mark `SUCCEEDED`? What comes next?

**Hint:** If AUDIT is mandatory, **no**. Hold `PARTIAL_REQUIRED`, retry AUDIT with the same delivery ID and backoff, verify commit, preserve WAREHOUSE V1, and send NOTIFY only after mandatory targets confirm per policy.

### Scenario B — Warehouse ACK Lost

~~~text
Warehouse committed V1
Client timed out
Journal status=COMMIT_UNKNOWN
~~~

**Prompt:** Should we mint `reportVersion=2` to resend?

**Hint:** No—this is still the **same V1 obligation**. Read back using the delivery key; if content matches, mark confirmed. Never change versions for a transport error.

### Scenario C — Notification Optional Yet SLA-Bound

~~~text
WAREHOUSE=CONFIRMED, AUDIT=CONFIRMED
NOTIFY=RETRYABLE_FAILURE
~~~

**Prompt:** Can the report serve queries? Can we delete the notification task?

**Hint:** It can serve queries **if the contract permits** once both mandatory targets are verified. Keep the NOTIFY task persisted to retry and track SLAs; never delete silently.

### Scenario D — Old Version Arrives Late

~~~text
Warehouse already wrote V3
A network retry delivers stale V2 later
~~~

**Prompt:** What should the sink do?

**Hint:** Reject downgrades or keep immutable V2 isolated; **never** let V2 replace materialized V3. Version/epoch contracts decide exact behavior.

### Scenario E — Outbox Lost After Source ACK

~~~text
Source safeNext=P0:4,P1:4
Report V1 exists only in RAM
Outbox not yet saved
CRASH
~~~

**Prompt:** Which guarantee broke? How do you fix the architecture?

**Hint:** Reports and delivery obligations can be lost permanently since the source will not replay. Persist report/outbox alongside state/checkpoints, or guarantee replay/idempotency before ACKing source prefixes.

### Scenario F — Audit Holds Different Record for Same Version

~~~text
AUDIT key=(R01,V1), amount=496
CANONICAL report (R01,V1), amount=495
~~~

**Prompt:** Can we overwrite AUDIT with 495 and move on?

**Hint:** Not automatically; this is a **content/version conflict**. Preserve evidence, reconcile source/rules, and apply corrections per policy. Immutable audits may require a separate correction record.

## 24. Self-Check

### Questions

1. Distinguish **logically correct results** from **published results** across all mandatory destinations.
2. Under mandatory WAREHOUSE/AUDIT and optional NOTIFY, if WAREHOUSE confirms yet AUDIT times out, what is overall status?
3. How does `COMMIT_UNKNOWN` differ from pre-write `RETRYABLE_FAILURE`?
4. Why is a lost network ACK insufficient to conclude a sink did not commit?
5. What components should an illustrative delivery idempotency key contain?
6. How must resending the same key with identical content vs. differing content be handled?
7. Why not generate a new UUID for every retry?
8. What gap between source ACK and output dispatch does a durable outbox close?
9. Does a transactional outbox automatically ensure an email sends strictly once?
10. When two dispatchers claim the same task, what mechanisms are needed?
11. With three independent targets, does `CompletableFuture.allOf()` give atomic multi-sink commits?
12. Is Saga compensation equivalent to a database transaction rollback?
13. When are 2PC or a shared commit manifest needed?
14. Why can you not average successful ACKs to determine mandatory report completion?
15. On the eight-delivery dataset, calculate accepted, duplicate, invalid, BOOK, PEN, and grand total.
16. E-101 appears in P0 and P1; if deduplicating per partition only, what error occurs?
17. Distinguish **input dedup key** from **output delivery idempotency key**.
18. Describe the three overall statuses across three rounds in the Java example.
19. Why wasn't NOTIFY tried in round 1 of the example?
20. If NOTIFY fails after WAREHOUSE/AUDIT confirm, may we delete the NOTIFY task and close the journal?
21. If report V1 confirmed at warehouse yet missed audit, should you mint report V2 to solve V1's delivery failure?
22. If sink V2 already committed and a V1 request returns late, what rule is required?
23. How does `ACK accepted to queue` differ from `recipient delivered`?
24. When source offsets ACK while the publication plan lives only in RAM, what crash risk arises?
25. In streaming, when a window emits ON_TIME, LATE_UPSERT, and FINAL revisions, how must sinks handle them?
26. Why must optional targets still monitor `oldestPendingAge`?
27. Name five fault-injection points during multi-destination publication.
28. For a report to be `ALL_CONFIRMED`, what data/evidence must be verified at each target?
29. Why can adding workers worsen an already overloaded AUDIT sink?
30. If a system lacks idempotency or readback for an irreversible side effect, may it claim exactly-once guarantees?

### Answer Hints

1. Logically correct means state/aggregates reconciled; properly published also requires sink obligations committed/verified per publication contract.
2. **`PARTIAL_REQUIRED`**, because mandatory AUDIT is unverified.
3. `COMMIT_UNKNOWN` means remote commit status is uncertain; proven pre-write errors can safely retry with backoff. Never lump both into "not written".
4. The request may have processed/committed while only the response dropped or timed out client-side.
5. E.g., `(runId,reportVersion,destination)` with explicit scope and retention.
6. Same content -> idempotent success/ignored replay; differing content -> **version/content conflict**, no overwrite.
7. A fresh UUID makes the sink see a brand-new obligation, defeating deduplication on the original key.
8. Ensures the report and every delivery obligation survive crashes once source progress is deemed safe.
9. **No.** Outbox dispatchers can send at-least-once; providers must support idempotency or document limits.
10. Claims/leases/epochs/fencing, CAS-guarded journal updates, and destination-side idempotency.
11. **No.** Waiting on JVM futures cannot undo remote commits that already happened.
12. **No.** Compensation is a business undo step that can itself fail and cannot unsend emails.
13. When strict all-or-nothing / atomic visibility is truly required and supported by participants/protocols; or force all consumers through a single committed manifest.
14. ACKs can repeat for the same target/report; check by `publicationId` across the **full required target set**, never summing ACKs blindly.
15. **8 = 6 accepted + 1 duplicate + 1 invalid**; BOOK=**270**, PEN=**225**, total=**495 VND**.
16. E-101 gets double-counted (+120); PEN becomes **345**, total becomes **615 VND**.
17. Input keys identify logical source events; output keys identify an obligation to deliver one report/version to one target.
18. `PARTIAL_REQUIRED` -> `REQUIRED_CONFIRMED_OPTIONAL_PENDING` -> `ALL_CONFIRMED`.
19. Because the example contract held notifications until both mandatory targets confirmed; other contracts permit parallel dispatch.
20. **No**, if NOTIFY still carries delivery/SLA obligations; persist the task with retries/escalation.
21. **No.** V1 delivery failures retry under V1's delivery ID. V2 is strictly for valid new report versions/corrections.
22. Sinks must check monotonic versions/epochs or keep immutable snapshots; never let V1 overwrite V2.
23. Accepted only proves the API layer queued the request; delivered tracks the actual side effect/recipient if confirmed by the provider.
24. You can lose both the report and all unsent obligations if the source cannot replay the ACKed prefix.
25. Use monotonic versions/revisions and idempotent upserts/deltas/retractions per sink; mark final only when watermarks/lateness/commit policies allow.
26. Optional for business readiness can still carry delivery deadlines, retries, and monitoring SLAs.
27. E.g.: before outbox durable; after warehouse commit before ACK; after audit commit before journal; while notify pending; stale V1 retry after V2.
28. Matching canonical publication/version/rules/source coverage, payload or digest, per-target receipts/readbacks matching guarantees, and zero pending required tasks.
29. Higher concurrency floods an already rate-limited sink with retries and timeouts, triggering backpressure and retry storms.
30. **No.** Document guarantee limits and manage `DELIVERY_UNKNOWN` via reconciliation/business workflows.

## Key Takeaways

- **An accurate report can still suffer partial publication failure**: some sinks committed while others did not or remain uncertain. Maintain **per-destination state**, never a single `boolean sent`.
- **The publication contract defines completion**: required/optional targets, commit semantics, output versions, idempotency keys, deadlines, and recovery actions.
- **`COMMIT_UNKNOWN` is not a guaranteed failure**. Lost ACKs happen post-commit; favor readback or safe same-key retries.
- **Calling independent APIs sequentially, via `allOf()`, or inside `try/catch` does not provide cross-API atomicity.** 2PC, Sagas, outboxes, and versioned manifests solve different problems with distinct limits.
- **Durable publication journals/outboxes must survive crashes**, and source ACKs/checkpoints must preserve recovery of both reports and unfinished delivery tasks.
- **Input dedup and output idempotency are separate layers**: one stops double-counting source events; the other stops re-sending reports as new effects.
- **Versions and provenance must stay consistent**: source snapshots, rules versions, report hashes/totals, and publication IDs let destinations verify they received the same logical result.
- **Required confirmed does not mean optional is finished**. Even when business readiness allows NOTIFY pending, keep, monitor, and resolve notification obligations per SLA.
- **Batch, micro-batch, streaming, and distributed setups** additionally demand completion barriers, epoch ordering, window revisions, late-event policies, fencing, and version-skew checks.
- **Reconciliation per destination** must accompany retries/backpressure/observability; never declare success before commit evidence satisfies the contract.

In **DATA_PROCESSING**, normalizing, filtering, transforming, joining, grouping, and aggregating only deliver real value when published accurately, versioned properly, and recoverable after faults. **Multi-destination coordination** is not "fire three calls and hope all three succeed"—it means managing **multiple obligations advancing independently**, preserving sources of truth, enforcing retries/idempotency, exposing **partial failures**, and reporting strictly the completion level backed by hard evidence.
