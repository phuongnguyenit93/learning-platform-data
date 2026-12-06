# Reconciling Received, Written, Rejected, and Unknown Counts

## 1. Problem: A Batch Error Does Not Mean Every Record Failed

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java accesses multiple NoSQL models—MongoDB (document), Redis (key-value), Cassandra (wide-column), and Neo4j (graph)—and may also interact with DynamoDB and specialized stores. In the **Batch Operations** chapter, the core challenge is not merely firing many commands at once, but **proving exactly how far each individual record was processed**.

A job loading 10,000 orders:

~~~text
10,000 source records
  -> 9,970 valid, 30 rejected at validation
  -> Send 9,970 records in batches
  -> Part of the batches confirmed written
  -> One batch partially fails
  -> One batch times out after the server may have committed
~~~

A report saying "9,500 succeeded, 500 failed" is untrustworthy if those 500 include unsent records, non-retryable errors, valid duplicates, and **writes that committed before the client lost the ACK**. Unconditional full retries can cause double effects, overwrite newer versions, or skew counts.

This lesson builds a **state ledger keyed by logical record identity**, defining denominators, mutually exclusive states, reconciliation workflows, and result evidence. An API returning `200`, the count of driver-sent commands, or completed batch counts are never sufficient to conclude how many records were written.

### 1.1. Objectives

Learners can:

- Distinguish "received," "accepted," "submitted," "written," "rejected," and "unknown."
- Separate physical delivery, logical record, attempt, and database effect.
- Build count invariants, handle duplicates, and compare expected IDs against actual IDs.
- Classify partial success, ordered/unordered behavior, timeouts, and error taxonomies.
- Persist durable ledgers, perform idempotent retries, and reconcile `UNKNOWN` with proof.
- Compare MongoDB `bulkWrite`, Redis pipelines, Cassandra `BATCH`, Neo4j `UNWIND`, and DynamoDB `BatchWriteItem`.
- Design Java ingestion with state transitions, checkpoints, backoff, observability, and fault injection.
- Produce a batch report complete with denominator, cutoff timestamp, unresolved items, and action owners.

## 2. One Example Showing Why Per-Record Classification Matters

Suppose eight logical records arrive:

~~~text
Input: r1 r2 r3 r4 r5 r6 r7 r8

Validation:
  r1..r7 durably accepted for writing
  r8 fails schema -> REJECTED_PRE

Batch A (ordered): r1,r2,r3,r4
  r1: confirmed applied
  r2: confirmed applied
  r3: duplicate-key business conflict
  r4: never executed because ordered batch stopped

Batch B: r5,r6,r7
  client times out; unclear how far the server committed
~~~

If the driver returns sufficient proof for Batch A, the ledger at a snapshot shows:

| Status | Records | Count |
|---|---|---:|
| `CONFIRMED_APPLIED` | r1, r2 | 2 |
| `REJECTED_PRE` | r8 | 1 |
| `REJECTED_POST` | r3 | 1 |
| `PENDING` | r4 | 1 |
| `UNKNOWN` | r5, r6, r7 | 3 |
| **Total distinct inputs** | r1–r8 | **8** |

This is illustrative; the duplicate key on r3 is treated as a **business conflict** only if the existing payload/ownership fails to match the request. If r3 was actually the result of an earlier attempt, readback can prove `CONFIRMED_ALREADY_APPLIED` instead of rejection.

Common mistakes are logging `batchSuccess=0` and ignoring r1/r2, or assuming Batch A was "a partially successful request" so all of r1–r4 were written.

## 3. Four Distinct Counting Units

| Unit | Identifying key | Meaning |
|---|---|---|
| Physical delivery | broker delivery tag, HTTP/file occurrence | One observation of a payload |
| Logical record | `jobId` + stable `recordId` | One input needing to reach its postcondition |
| Attempt | `jobId` + `recordId` + `attemptNo` | One attempt to execute a command |
| Database effect | insert/update/delete actually committed | Target state mutation |

One record can be received three times yet need to be written only once:

~~~text
Record r17:
  delivery 1 -> attempt 1 -> server commit, response lost
  delivery 2 -> attempt 2 -> condition conflict, matching payload
  delivery 3 -> deduplicated locally, no DB call issued

physicalDeliveries = 3
distinctLogicalRecords = 1
attemptsStarted = 2
canonicalOutcome = one CONFIRMED_* state
~~~

Never add redeliveries, retries, or physical writes to **`distinctInputCount`**. If you want to measure those, track them as separate metrics.

### 3.1. Denominator from the Source

Distinguish:

- `sourceExpectedCount`: records expected per manifest/source snapshot.
- `physicalReceivedCount`: occurrences received, including redeliveries.
- `distinctInputCount`: unique identities registered in the ledger.

If the source expects 10,000 records yet only 9,998 arrive, classifying all 9,998 as succeeded **does not** prove the source was fully ingested. Reconciliation has two layers: *source coverage* and *destination disposition*.

### 3.2. Unparseable Malformed Records

Even an unparseable JSON row needs a durable `rawInputId`, such as `fileId + rowNumber` or `topic+partition+offset`, to remain in the input denominator with a rejection reason. When producers supply a reliable `eventId`, reuse that identity—never generate a fresh UUID on every retry and turn one event into multiple records.

A payload hash is only a fingerprint; it is **not** automatically a valid business identity across all sources. Two independent orders with identical payloads remain two transactions; two retries with differing metadata can yield different hashes.

## 4. "Received" Must Bind to Intake Durability

There are at least five milestones:

1. Server reads bytes from the socket.
2. Parser instantiates a Java object.
3. Validator accepts schema and authorization.
4. Record is durably persisted to an inbox/queue/replayable job ledger.
5. Destination database receives the write request.

An HTTP 202 "accepted" should correspond to the **durability milestone** the service promises. ACKing while data sits only in heap risks losing data on crash.

### 4.1. Terminology Used in This Lesson

~~~text
OBSERVED:
  Input occurrence identified; durable intake not yet confirmed.

ACCEPTED:
  Valid and durably owned for downstream writing.

CONFIRMED_APPLIED:
  Destination postcondition confirmed.

CONFIRMED_ALREADY_APPLIED:
  Postcondition was already satisfied; retry needs no new effect.

UNKNOWN:
  Insufficient proof to confirm or rule out commit.
~~~

"Accepted" **does not** mean "written." A record rejected at validation may retain a raw audit entry if privacy policies allow, yet is excluded from accepted-for-write.

### 4.2. Responsibilities of the Intake API

When accepting a batch file, return `jobId`, `acceptedCount`, `rejectedCount`, source checksum, and a status lookup URL. Never promise "100% inserted" from an HTTP 202. Job completion occurs only when every record reaches a terminal outcome or a completion policy with explicitly published unresolved items is met.

## 5. Logical-Record State Machine

~~~mermaid
flowchart TD
    O["OBSERVED"] --> V{"Validation + durable intake"}
    V -->|Invalid| RP["REJECTED_PRE"]
    V -->|Accepted| P["PENDING"]
    P --> I["IN_FLIGHT"]
    I -->|Applied| W["CONFIRMED_APPLIED"]
    I -->|Already satisfied| D["CONFIRMED_ALREADY_APPLIED"]
    I -->|Terminal error| R["REJECTED_POST"]
    I -->|Outcome ambiguous| X["UNKNOWN"]
    I -->|Proven not applied, retryable| P
    X -->|Readback confirms| W
    X -->|Readback matches previous| D
    X -->|Safe bounded retry| P
    X -->|Definitive permanent rejection| R
~~~

Every logical record occupies **one canonical state in a given ledger snapshot**. Never collapse validation errors, temporary throttling, and unknown outcomes into a generic `FAILED`: they demand completely different actions.

| State | Meaning | Proof |
|---|---|---|
| `OBSERVED` | Input identified | Source position/raw hash |
| `REJECTED_PRE` | Refused before writing | Validation code/schema |
| `PENDING` | Durably accepted, unsent | Durable payload/reference |
| `IN_FLIGHT` | Attempt in progress | `attemptId`, start time, lease |
| `CONFIRMED_APPLIED` | Postcondition verified | ACK/readback/transaction evidence |
| `CONFIRMED_ALREADY_APPLIED` | Target state already matched | Business ID + hash/version |
| `REJECTED_POST` | Permanently rejected post-intake | Conflict/constraint policy |
| `UNKNOWN` | Insufficient proof of commit/failure | Timeout/connection loss/ambiguous response |

### 5.1. `IN_FLIGHT` and Leases

A worker can crash while state is `IN_FLIGHT`. When the lease expires, **never** conclude the database never wrote. Transition to `UNKNOWN` for reconciliation or safe retry if idempotent; never leave records stuck `IN_FLIGHT` forever.

### 5.2. Two Kinds of Success

- **Applied:** proof exists that the operation created/updated the target effect.
- **Already applied:** a record with matching identity/payload/version was already in the right state.

`confirmedSatisfied = applied + alreadyApplied` counts records meeting the postcondition. It **does not** equal new physical inserts. Physical insert/update/delete counts follow each driver's semantics, independent of logical record success.

### 5.3. `UNKNOWN` Is Not Rejected

Post-write timeouts can happen after commit. `UNKNOWN` must have an owner, reconciliation SLA, attempt history, and next action. Never fold it into rejected just to make dashboard numbers add up.

## 6. Two-Tier Reconciliation Formulas

For a snapshot of **distinct registered inputs**:

~~~text
U = distinctInputCount
Rpre = REJECTED_PRE
A = ACCEPTED

Invariant 1:
U = Rpre + A
~~~

With accepted records partitioned into terminal/in-progress states:

~~~text
P = PENDING
I = IN_FLIGHT
W = CONFIRMED_APPLIED
D = CONFIRMED_ALREADY_APPLIED
R = REJECTED_POST
X = UNKNOWN

Invariant 2:
A = P + I + W + D + R + X

Therefore:
U = Rpre + P + I + W + D + R + X

confirmedSatisfied = W + D
terminalRejected = Rpre + R
unresolvedAccepted = P + I + X
~~~

Never add attempt counts, redelivery counts, or duplicate network responses into `U`. The equations require **exactly one state per record** in the same snapshot and zero unclassified `OBSERVED` rows. If `OBSERVED` remains, include it via `U = OBSERVED + Rpre + A` during incomplete intake.

### 6.1. Example with Real Numbers

~~~text
sourceExpectedCount          = 10000
physicalReceivedCount        = 10200
distinctInputCount           = 10000
REJECTED_PRE                 = 30
ACCEPTED                     = 9970

PENDING                      = 80
IN_FLIGHT                    = 20
CONFIRMED_APPLIED            = 9700
CONFIRMED_ALREADY_APPLIED    = 100
REJECTED_POST                = 40
UNKNOWN                      = 30

Check: 80 + 20 + 9700 + 100 + 40 + 30 = 9970
Check: 30 + 9970 = 10000
~~~

| Group | Count | Meaning |
|---|---:|---|
| Distinct input | 10,000 | Denominator |
| Postcondition satisfied | 9,800 | `W+D` |
| Terminal rejected | 70 | `Rpre+R` |
| Unresolved | 130 | `P+I+X` |
| Physical received | 10,200 | Includes 200 redeliveries |
| Source missing | 0 | Assuming full match against manifest and IDs |

**9,800 + 70 + 130 = 10,000.** Never label this figure "9,800 new inserts."

### 6.2. Consistent Snapshots

Never read `ACCEPTED` at 10:00, `APPLIED` at 10:05, and `UNKNOWN` at 09:59 expecting the sums to balance. Ledger queries need a consistent snapshot/`ledgerVersion` or `asOf` and checkpoint. Materialized counters must be cross-checked by querying canonical states.

## 7. Postconditions Define "Written"

| Operation | Postcondition |
|---|---|
| Insert-only Order | Exact `orderId` + accepted payload/`schemaVersion` present |
| Replace document | Existing document holds the accepted revision |
| Upsert read model | Stable key holds matching fingerprint/version |
| Delete by key | Key absent per consistency contract |
| Increment counter | Exactly one logical effect for the operation ID |
| Append event | Event ID written logically once |
| Update graph | Node/relationship matches business identity |
| Cache refresh | Value/version accurate within TTL bounds |

### 7.1. Each Backend's ACK Has Its Own Meaning

MongoDB write concerns, Cassandra consistency levels, Neo4j commits, and DynamoDB acknowledgments give different guarantees regarding replicas/durability/visibility. A Java API returning 200 **does not** prove all stores and read projections synchronized. Define "confirmed" by write concern/consistency and business SLA, never a vague label.

### 7.2. Write Success and Read Visibility Are Not Always Simultaneous

Search indexes, GSIs, and analytics projections have refresh/propagation lag. Readbacks must use appropriate read paths/consistency or respect visibility windows. An eventually consistent query missing an item right after a write does not prove the write failed to commit.

### 7.3. Conditions for Idempotent Success

An insert-only retry hitting a duplicate/conditional conflict can be **already validly present** if stable ID, tenant, normalized payload hash, and domain version all match. If the same ID carries a different payload, report a conflict or apply merge rules; never turn every duplicate key into success.

## 8. Compare Individual Identities, Not Just Counts

~~~text
Expected IDs: [a,b,c,d]
Actual IDs:   [a,b,c,c]

Expected count = 4
Actual count   = 4
~~~

Comparing totals alone tricks the job into thinking everything matched. In reality `d` is missing and `c` is duplicated. Reconciliation requires:

~~~text
missingIds = expectedIds - confirmedIds
unexpectedIds = destinationIds - expectedIds
wrongPayload = sameId, different content hash/version
duplicateEffects = count per identity exceeds contract
~~~

### 8.1. Manifests and Checksums

~~~json
{
  "jobId": "import-2026-11-29-01",
  "sourceId": "orders-export-v3",
  "expectedRows": 10000,
  "schemaVersion": 3,
  "inputChecksum": "sha256:...",
  "createdAt": "2026-11-29T08:00:00Z"
}
~~~

Source checksums catch missing/altered bytes yet do not replace identity-level reconciliation. Inputs containing duplicate IDs may need to retain **source occurrence counts** and valid reject/merge rules.

### 8.2. One Logical Record Produces Multiple Projections

~~~text
Order r17:
  MongoDB authoritative: CONFIRMED_APPLIED
  Redis cache:           PENDING
  Cassandra timeline:    CONFIRMED_APPLIED
  Neo4j graph:           UNKNOWN
~~~

Never sum `1 + 1 + 1 + 1` and report four orders written. A job may consider the Order's postcondition met when authoritative MongoDB confirms, while each projection's convergence carries its **own status and SLA**. A MongoDB transaction does not fold Redis/Cassandra/Neo4j writes into one shared transaction.

## 9. Durable Ledger: A Recoverable State Log

An in-memory counter cannot support reconciliation. Persist **one canonical row/document per logical input**, alongside an independent attempt history. Options include a MongoDB collection with unique index, an SQL table, a key-value store with CAS and suitable durability, or a durable event log; the design must support querying by `jobId` and `state`.

~~~json
{
  "jobId": "job-20261129-01",
  "recordId": "orders.csv:79",
  "businessKey": "TENANT#tenant-a#ORDER#ord-079",
  "payloadHash": "sha256:...",
  "schemaVersion": 3,
  "state": "UNKNOWN",
  "stateVersion": 8,
  "attemptCount": 2,
  "lastAttemptId": "att-079-02",
  "lastErrorCode": "NETWORK_TIMEOUT",
  "leaseUntil": null,
  "nextReconcileAt": "2026-11-29T08:03:00Z",
  "confirmedAt": null
}
~~~

A separate attempt entry:

~~~json
{
  "jobId": "job-20261129-01",
  "recordId": "orders.csv:79",
  "attemptId": "att-079-02",
  "operationId": "import-01:orders.csv:79",
  "startedAt": "2026-11-29T08:02:00Z",
  "finishedAt": "2026-11-29T08:02:05Z",
  "outcome": "ACK_MISSING"
}
~~~

`attemptId` changes per attempt; `operationId`, `businessKey`, and intended postcondition **stay stable** across retries. `stateVersion` enables compare-and-set to stop stale workers from regressing state.

### 9.1. Key Fields

| Field | Reason |
|---|---|
| `jobId`, `recordId` | Unique identity of the logical record |
| `sourcePosition` | Cross-references original line/offset |
| `businessKey` | Postcondition readback at destination |
| `payloadHash`, `schemaVersion` | Verifies correct content |
| `state`, `stateVersion` | Current state and optimistic concurrency |
| `attemptCount`, `lastAttemptId` | Tracks submission history |
| `leaseUntil` | Detects disconnected/crashed workers |
| `lastErrorCode` | Retry/permanent/ambiguous classification |
| `proofReference`, `confirmedAt` | Evidence backing conclusion |
| `nextReconcileAt` | SLA for resolving `UNKNOWN` |
| `updatedAt` | Reports age and stuck states |

A unique constraint on `(jobId,recordId)` prevents duplicate ledger records on redelivery, yet **does not automatically prevent duplicate effects at the destination** if write keys differ or writes are non-idempotent.

### 9.2. State Ledger vs. Materialized Counters

`writtenCount++` counters in callbacks easily double-count on retries or lose updates on crashes. Truth lives in the **canonical ledger**; counters/dashboards are read models recomputable by grouping by state over a snapshot. If the same database supports transactions covering both state and counters, concurrent updates can optimize; periodic reconciliation is still needed.

## 10. State Transitions Must Be Conditional

A worker flow:

~~~text
PENDING --claim(CAS + lease)--> IN_FLIGHT
  -> send remote write with stable businessKey
  -> confirmed ACK -> CONFIRMED_APPLIED
  -> existing matching postcondition -> CONFIRMED_ALREADY_APPLIED
  -> permanent business reject -> REJECTED_POST
  -> ambiguous response -> UNKNOWN
  -> provably no effect, retryable -> PENDING
~~~

### 10.1. Race Between Old and New Workers

~~~text
Worker A claims version 5, sends write, hangs.
Lease expires.
Worker B claims version 6, reconciles and confirms write.
Worker A receives late response and tries to write UNKNOWN.
~~~

If Worker A updates unconditionally, state regresses from `CONFIRMED` to `UNKNOWN`. State transitions must verify expected `stateVersion`, `attemptId`, and allowed-from-state. When CAS fails, re-read the new state; never overwrite blindly.

### 10.2. Expired `IN_FLIGHT` Lease Does Not Mean Write Failed

Upon lease expiry, state should transition to `UNKNOWN` or a reconciliation task before proceeding. The server may have committed while the caller lost the ACK. Never blindly flip to `PENDING` and fire an `INSERT` with a fresh ID. Even when writes are idempotent and policy permits immediate retry, preserve attempt history.

### 10.3. Terminal Status Applies to the Job's Target Version

An Order properly imported in a November job may be updated or deleted by December business operations. The job ledger still records "postcondition met at confirmation time" with `targetVersion`/`asOf`/proof. To verify whether it **remains valid today**, run a fresh reconciliation pass and store its version rather than silently rewriting job history.

## 11. Error Classification: Retry, Reject, and `UNKNOWN`

| Scenario | Evidence | State/action |
|---|---|---|
| Input fails schema pre-send | Validation result | `REJECTED_PRE` |
| Driver rejects locally before I/O | Local validation | `PENDING` or rejection per policy |
| Duplicate key, same payload/version | Authoritative readback | `CONFIRMED_ALREADY_APPLIED` |
| Duplicate key, conflicting payload | Authoritative readback | `REJECTED_POST`/conflict review |
| Business invariant unmet | Confirmed condition failure | `REJECTED_POST` |
| Misconfigured Auth/IAM | Permission error | Job `OPERATIONAL_BLOCKED`, keep records unresolved |
| Throttling with proof unapplied | API/driver semantics | `PENDING`, backoff |
| Network timeout post-send | No reliable ACK | `UNKNOWN` |
| Connection reset while server processing | Commit unclear | `UNKNOWN` |
| Partial bulk response | Per-item evidence | Classify per record; remainder pending/unknown |
| ACK meeting desired write concern | Valid commit evidence | `CONFIRMED_APPLIED` |
| Search index not yet reflecting write | Eventual visibility | Wait/authoritative read; never conclude failed |

**Note:** permission denied is not necessarily an inherent data error; fixing IAM may allow bulk retries. In a minimal state model, keep records `PENDING`/`UNKNOWN` and set a job-level `OPERATIONAL_BLOCKED`. Never force configuration errors into `REJECTED_POST` just to tidy dashboards.

### 11.1. ACK Lost After Server Commit

~~~mermaid
sequenceDiagram
    participant J as Java Worker
    participant DB as Destination
    participant L as Ledger
    J->>L: IN_FLIGHT attempt=1
    J->>DB: Write stable key r17
    DB->>DB: Commit
    DB--xJ: ACK lost
    J->>L: UNKNOWN
    J->>DB: Readback r17
    DB-->>J: Key + version + hash match
    J->>L: CONFIRMED_ALREADY_APPLIED
~~~

If the backend reads eventually (GSI/search projections), an immediate miss does not prove unwritten. Use an authoritative read path/consistency, or retain `UNKNOWN` through a bounded visibility window.

### 11.2. Budgeted Retries

Max attempts, max elapsed time, exponential backoff + jitter, per-backend concurrency, retryable classifiers, stable `operationId`, and `UNKNOWN` SLAs are all required. Never apply unbounded `retry()` to increments/counters or commands that may have committed.

## 12. Reconciliation Algorithm for `UNKNOWN`

~~~mermaid
flowchart TD
    X["UNKNOWN"] --> K["Derive stable business key"]
    K --> R["Read destination with appropriate consistency"]
    R --> M{"Postcondition matches?"}
    M -->|Yes| Y["CONFIRMED_ALREADY_APPLIED"]
    M -->|Different content| C["Conflict / review"]
    M -->|Not found| V{"Negative read reliable?"}
    V -->|No| T["Wait / use authoritative read / recheck"]
    V -->|Yes| I{"Operation idempotent?"}
    I -->|Yes| P["Bounded retry with same key"]
    I -->|No| H["Manual review / compensating workflow"]
~~~

### 12.1. Positive Proof vs. Negative Proof

Finding a record with matching key, tenant, hash, and version on a **reliable read source** proves the postcondition is met. Not finding it is inconclusive when:

- Read replicas/secondary indexes lag.
- Lookup hit the wrong tenant/shard/partition.
- TTL/retention expired the data.
- Read permissions hide the item.
- Concurrent deletes/updates occurred.
- The application altered key encoding after writing.

Never transition `UNKNOWN → REJECTED` just because an eventual read returned empty.

### 12.2. Non-Idempotent Operations Demand an Operation Log

A Redis `INCR balance` may have applied before a timeout. Reading the current balance does not prove whether that specific attempt incremented it when multiple writers edit concurrently. Without stable operation history/deduplication, keep `UNKNOWN` and route to manual workflows rather than blind retries that double effects.

### 12.3. "Written" Truth Needs No Guessed Attempt Attribution

If readback proves the data is accurate, the ledger can record `confirmedBy=READBACK` and "postcondition satisfied" even without knowing whether attempt 1 or 2 produced it. Never fabricate a physical insert count.

### 12.4. SLAs and Owners

For instance, re-read `UNKNOWN` after 1 minute; alert after 10 minutes; escalate to manual review past 1 hour. These are examples, not mandatory policies. Financial flows may forbid completing jobs while `UNKNOWN > 0`; analytics flows may emit partial reports with warnings and follow-ups.

## 13. Deduplicating Identities and Payload Revisions

~~~text
logicalInputKey = jobId + sourceRecordId
businessKey = tenantId + orderId
operationId = stable ID for intended effect
attemptId = unique per remote submission
normalizedPayloadHash = SHA-256 of business content
~~~

Same `recordId`/hash indicates redelivery. Same `recordId` with a different hash indicates a mutated source needing conflict or versioned correction policies. Two input rows sharing a `businessKey` could be duplicates, two revisions, or two distinct event types—never auto-merge solely because Order ID matches.

### 13.1. Dedupe Retention Must Cover Replays

If dedupe IDs expire after 24 hours while import jobs can replay for 30 days, stale events process again as new on day 25. Keep retention sufficiently long or rely on durable idempotent conditional postconditions. TTL is never a standalone correctness mechanism.

### 13.2. Normalization Matters

Two JSON payloads differing only in field order or formatting `10.00` vs. `10.0` may carry identical business content. Compute hashes from canonical encodings/`schemaVersion`, excluding volatile `receivedAt`/tracing fields. For sensitive fields, retain only hashes and policy-compliant audit metadata.

## 14. Progress and Success Rates Must Not Hide `UNKNOWN`

~~~text
intakeCoverage = distinctInputCount / sourceExpectedCount

resolvedRatio = (confirmedSatisfied + terminalRejected)
                / distinctInputCount

successAmongResolved = confirmedSatisfied
                       / (confirmedSatisfied + terminalRejected)

unresolvedRatio = (pending + inFlight + unknown)
                  / distinctInputCount
~~~

Handle zero denominators and sources lacking `expectedCount`. These ratios are naming contract examples.

### 14.1. Two Deceptive Numbers

~~~text
Distinct 10000
Satisfied 8000
Rejected 0
UNKNOWN 2000

Success among resolved = 100%
Overall satisfied = 80%
Unresolved = 20%
~~~

If a dashboard only prints "100% success," users assume the job finished. Always display the denominator, `asOf` timestamp, and pending/in-flight/unknown counts.

### 14.2. Multiple Completion Milestones

- `ingestionComplete`: full source manifest received.
- `submissionComplete`: no remaining work in current submission pass.
- `reconciliationComplete`: all unknowns classified or explicitly handed off as unresolved.
- `businessComplete`: postconditions and reject rates meet policy.
- `projectionComplete`: MongoDB/Redis/Cassandra/Neo4j read models converged within SLA.

A single `done=true` flag cannot express these distinct milestones.

## 15. Source Checkpoints Differ from Destination Write Checkpoints

~~~text
File 10000 rows
  source checkpoint: stored up to row 6000 into durable ledger
  destination status: rows 1..6000 still have PENDING/UNKNOWN
~~~

Never treat "dispatched up to row 6000" as proof the target committed through row 6000. On restart:

1. Resume scanning source by offset/line and verify checksums.
2. Deduplicate redeliveries against the existing ledger.
3. Transition expired `IN_FLIGHT` entries to `UNKNOWN`.
4. Requeue `PENDING` per policy.
5. Resolve `UNKNOWN` via readback/idempotent retry.
6. Never replay terminal records outside corrective jobs.
7. Reconcile coverage and counts against the new snapshot.

### 15.1. Broker ACKs and Durability

One design ACKs Kafka/Redis Streams right after durably appending to an inbox/ledger, projecting asynchronously. Another ACKs only after destinations satisfy postconditions, relying on redelivery/idempotency. Pick intentionally and test crash points; never ACK early while messages reside only in heap.

### 15.2. Immutable Manifests

If source files mutate mid-ingest, expected counts/checksums drift. Use immutable source versions, snapshots, or cutoff offsets. For unbounded streams, bound reconciliation ranges using watermarks/cutoffs to establish a finite denominator.

## 16. Batch Size, Byte Budgets, and Concurrency

~~~text
maxItemsPerBatch = 100
maxBatchBytes = 4 MiB
maxConcurrentBatches = 4
maxAttemptsPerRecord = 3
maxRetryWallTime = 15 min
maxPendingQueue = 2000
reconcileUnknownEvery = 1 min
~~~

These numbers are **examples**, not universal backend quotas. Overly large batches widen timeout ambiguity, memory footprint, and transaction limits. Overly small batches increase RPC overhead. Parallel batches and retries can still overheat a partition/index even with small page/batch sizes.

### 16.1. Batching Does Not Automatically Mean Atomicity

One request carrying 100 mutations does not guarantee "all 100 succeed or none." MongoDB ordered/unordered `bulkWrite`, Redis pipelines, Cassandra `BATCH`, Neo4j transactions, and DynamoDB `BatchWriteItem` carry distinct semantics. Preserve **source record → request operation/index → result evidence** to update per-record ledger states accurately.

### 16.2. Memory Budgets

An approximation:

\[
M \approx C \times B \times S
\]

`C` = in-flight batches, `B` = items/batch, `S` = decoded bytes/item. With 8 batches × 100 records × 16 KiB/record, records alone take ~12.5 MiB before mappings, network buffers, queues, responses, and GC. Measure actual size distributions and cap bytes—not just counts.

### 16.3. Fleet-Wide Load

20 pods each sending up to 8 concurrent batches = up to 160 in-flight batches at the application tier (excluding retries/driver splits). Never assume 160 equals TCP connection count or guaranteed throughput; plan capacity per backend/tenant/partition with bounded backoff.

## 17. MongoDB `bulkWrite`: Ordered, Unordered, and Partial Errors

The MongoDB Java Driver offers `bulkWrite` taking a list of `WriteModel`s such as `InsertOneModel`, `UpdateOneModel`, and `DeleteOneModel`. Two critical execution modes:

- **Ordered:** processes in logical order; upon a write error, the driver/server may stop remaining operations in the ordered bulk.
- **Unordered:** attempts other operations even if some fail; **promises no execution order** and may split into groups/batches at the driver/server layer.

A `MongoBulkWriteException` can report failing operations and partial execution results, yet you must read error types, write concerns, and acknowledgments properly rather than catching the exception and incrementing `failedCount` for the whole batch.

### 17.1. Java Mapping Indices Back to Source Records

~~~java
import com.mongodb.MongoBulkWriteException;
import com.mongodb.bulk.BulkWriteError;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.BulkWriteOptions;
import com.mongodb.client.model.InsertOneModel;
import com.mongodb.client.model.WriteModel;
import org.bson.Document;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

record InputOrder(String recordId, String orderId, String tenantId) {}

void sendBulk(MongoCollection<Document> collection,
              List<InputOrder> sourceRecords) {

    List<WriteModel<Document>> operations = new ArrayList<>();
    for (InputOrder row : sourceRecords) {
        operations.add(new InsertOneModel<>(
            new Document("_id", row.tenantId() + ":" + row.orderId())
                .append("tenantId", row.tenantId())
                .append("orderId", row.orderId())));
    }

    try {
        var result = collection.bulkWrite(
            operations,
            new BulkWriteOptions().ordered(false));

        // ACK per configured write concern; never rely solely on
        // insertedCount to assign status to mixed operations.
        recordSuccessfulBulkResult(sourceRecords, result);

    } catch (MongoBulkWriteException ex) {
        Set<Integer> failedIndexes = new HashSet<>();
        for (BulkWriteError e : ex.getWriteErrors()) {
            int index = e.getIndex();
            failedIndexes.add(index);
            String recordId = sourceRecords.get(index).recordId();
            recordItemWriteError(recordId, e.getCode());
        }

        // Indices NOT in failedIndexes cannot automatically be
        // confirmed across every exception type.
        // Inspect ordered/unordered, write concern, and remote outcomes.
        reconcileUnprovenOperations(
            sourceRecords, failedIndexes, ex);
    }
}
~~~

`recordSuccessfulBulkResult`, `recordItemWriteError`, and `reconcileUnprovenOperations` are **illustrative application helpers**, not MongoDB SDK methods. The snippet omits ledger persistence to highlight mapping `sourceRecords[i]` with `WriteModel[i]` and avoiding blindly assuming all other indices wrote.

### 17.2. Bulk Result Counts Do Not Suffice for Every Postcondition

`insertedCount`, `matchedCount`, `modifiedCount`, and `deletedCount` measure different mutation classes and are **aggregate counters**. Notably:

- Update matched yet `modified=0` may be a valid postcondition-satisfying no-op, not necessarily failure.
- Update `matched=0` may stem from missing items, version filter mismatches, or intended conditions.
- Delete `matched=0` may still satisfy the "item absent" postcondition.
- With `upsert`, distinguish fresh inserts, existing updates, and idempotent no-ops.
- With mixed operations, aggregate counts do not map 1-to-1 to individual logical records.

To report per record, use identity/version readbacks, per-op results where exposed, and explicit policies. Never slice aggregate `modifiedCount` across input order to assign individual statuses.

### 17.3. Ordered Bulk: Positions Before and After Failure

For ordered batch `[r1,r2,r3,r4]` with a write error at `r3`:

- `r1`/`r2` can be confirmed if result + write concern are reliable.
- `r3` is classified as duplicate/conflict/validation.
- `r4` may be **unattempted**, per ordered execution semantics for confirmed errors.
- If the exception is a network timeout lacking clear per-op progress, never blindly mark `r4` pending; submitted operations may be `UNKNOWN`.

### 17.4. Unordered Bulk: Never Infer from the Last Position

In an unordered batch, `r3` failing does not imply `r4` never ran. Write errors must map by index; other operations need matching proof. Because unordered can reorder execution, conflicting operations sharing a business key inside one bulk yield order-dependent results; normalize/deduplicate by key/version before sending.

### 17.5. Write Concern Errors Differ from Per-Item Write Errors

If the server executed writes yet reports unmet write concern, durability/replication guarantees failed. Never lump write concern errors into "invalid payload" and reject everything. Apply readback/retry policies aligned with desired write concern and SLAs; keep `UNKNOWN` where proof is missing.

### 17.6. MongoDB Transactions Do Not Make Default `bulkWrite` All-or-Nothing

`bulkWrite` outside a transaction permits partial success. Running inside a MongoDB-supported transaction that commits cleanly changes the atomicity boundary, yet still demands handling ambiguous commit timeouts, size/time limits, and concurrency. Never assume multi-collection `bulkWrite` calls gain transactional semantics automatically.

## 18. Redis Pipeline: Saves RTT, Not a Transaction

Redis pipelining streams multiple commands over a connection to cut round trips. **Pipelining creates neither atomicity nor rollback.** One command can succeed while another returns an error. The client must read and correlate **every reply to its command**; if the network drops mid-stream, outcomes for sent commands may be undetermined.

Conceptual command sequence:

~~~text
SET order:r1 payload-r1
SET order:r2 payload-r2
INCR metrics:processed
SET order:r3 payload-r3
~~~

If the connection drops after Redis executes the first three commands yet before the client receives replies, retrying the whole pipeline double-increments `INCR`, even though the two `SET`s may be idempotent with identical keys/values.

### 18.1. Pipeline Outcome Model

| Command | Complete reply received | Classification |
|---|---|---|
| `SET` stable key with proper condition | `OK` | Proof of postcondition |
| `SET NX` returns unexecuted | Nil/false per API | Dedupe vs. conflict requires readback |
| `INCR` returns new count | Effect occurred | Unsafe to blindly retry on lost ACK |
| Command with wrong value type | Error reply | Permanent rejection for that command |
| Connection lost before replies | No reliable per-command evidence | `UNKNOWN` for commands possibly sent |

Never assume "pipeline call finished" means all business records reached valid states; readbacks must verify keys/expected versions/fingerprints when needed.

### 18.2. `MULTI/EXEC` Is Not SQL Rollback

Redis `MULTI/EXEC` provides transaction-style command serialization without rollback for all runtime command errors like ACID SQL. Commands inside `EXEC` can return individual errors while sibling commands run. Inspect **every command's reply** and runtime errors. `WATCH` supports optimistic checks in fitting scenarios; it does not span stores.

### 18.3. Lua Scripts/Functions and Idempotency

Lua/Redis Functions support atomic read-check-write logic inside Redis execution boundaries, such as set-if-version-greater or pre-increment dedup. However, a script runtime error after prior writes **does not automatically roll back earlier writes**. Pre-validate before mutating, use idempotency keys, and test partial/error paths; lost responses may still require reading back operation history.

### 18.4. Redis Streams Do Not Equal Destination Write Outcomes

`XREADGROUP` delivers messages and `XACK` confirms consumer-group handling. Reading/ACKing a stream **does not prove MongoDB/Cassandra committed** without durable ownership/recovery design. If a consumer crashes post-DB-commit before `XACK`, the entry redelivers; idempotent writes are mandatory.

## 19. Cassandra `BATCH`: Never Use as a General Multi-Partition Bulk Insert

Cassandra offers `BEGIN BATCH`/`APPLY BATCH` and driver `BatchStatement`. **Cassandra batches are not JDBC batch clones**; they exist primarily to group mutations needing Cassandra-defined atomicity semantics, not to speed up thousands of unrelated partition writes.

### 19.1. Logged vs. Unlogged `BATCH`

- **Logged batches** use a batch log to aid eventual completion across node failures within supported bounds; they are not isolated RDBMS transactions.
- **Unlogged batches** lack cross-partition batch-log protection; failures can leave partial subsets applied. Same-partition batches follow version/operation-specific semantics that must be verified.
- Conditional/LWT statements have distinct constraints and semantics; never lump them into a "bulk all-or-nothing" assumption without checking CQL/driver contracts.

Never use `BATCH` merely to pack thousands of independent keys for fewer RPCs: it overloads coordinators and triggers batch size warnings/limits.

### 19.2. Java Driver 4.x Statement Construction Example

~~~java
import com.datastax.oss.driver.api.core.cql.BatchStatement;
import com.datastax.oss.driver.api.core.cql.BatchStatementBuilder;
import com.datastax.oss.driver.api.core.cql.BatchType;
import com.datastax.oss.driver.api.core.cql.BoundStatement;

BatchStatementBuilder builder =
    BatchStatement.builder(BatchType.LOGGED);

for (BoundStatement mutation : mutationsForOneBusinessOperation) {
    builder.addStatement(mutation);
}

BatchStatement batch = builder.build();
cqlSession.execute(batch);
~~~

Here `mutationsForOneBusinessOperation` is application-prepared, not a driver API; nor does this recommend `LOGGED` batches for arbitrary multi-partition bulk loads. Pick batch types/consistency from business scope and cluster traits.

### 19.3. CQL Timestamps Are Not Domain Revisions

Cassandra write conflict resolution relies on write timestamps per storage semantics. If business rev 2 arrives after rev 3 with a newer write timestamp, rev 2 can unintentionally overwrite the logical value. Reconcile using **domain versions/payloads**, not assuming write ACKs imply valid ordering. Use conditional updates/LWTs or versioned rows/models when invariants demand it.

### 19.4. Timeouts Do Not Allow Concluding Rollback

Cassandra `WriteTimeout`/`Unavailable` must be classified by stage/consistency and driver semantics, yet generally **never prove all replicas missed the write just because the client timed out**. With `BATCH`, reading back postconditions on target keys helps; never treat an aggregate `batch succeeded=false` as proving all records were rejected.

### 19.5. Logical Event Count Differs from Mutation Count

One Order may write two Cassandra rows (`by_customer`, `by_status`). A batch executing 2 mutations does not mean 2 Orders. The ledger tracks `recordId` and its set of postconditions; if one projection stays pending, never declare the whole business Order durably written when the contract requires both.

## 20. Neo4j `UNWIND`: Multiple Rows in One Cypher Statement

Neo4j lets you pass multiple input rows into Cypher via `UNWIND`. Schema requires fitting unique constraints on business identity, and every input row needs a stable `recordId`:

~~~cypher
UNWIND $rows AS row
MERGE (o:Order {
  tenantId: row.tenantId,
  orderId: row.orderId
})
SET o.status = row.status,
    o.payloadHash = row.payloadHash
RETURN row.recordId AS recordId,
       o.orderId AS orderId
~~~

This is a shape example to clarify mapping, **not** production code enforcing version ordering or idempotent conditional merges. Blind `SET` lets lower-revision data overwrite higher revisions under concurrent writers; add version guards/transaction designs and uniqueness constraints.

### 20.1. Transaction Boundaries Decide Atomicity

If the entire `UNWIND` runs in **one Neo4j transaction** and commits cleanly, you gain commit proof for all mutations inside that transaction per Neo4j semantics. Using multiple transactions or `CALL {...} IN TRANSACTIONS` yields **some subtransactions committing while others do not**. Never collapse them into one job-level boolean.

### 20.2. `RETURN` Before Commit Is Not Durable Proof

Cypher can stream `recordId`s in results, yet the application must still confirm the transaction committed. If the stream breaks mid-way or the commit ACK is lost, never mark rows persisted solely because they appeared in `RETURN`. With managed transaction retries, callbacks can re-run; external side effects outside Neo4j do not roll back.

### 20.3. `MERGE` Does Not Prove Exclusive Business Identity Alone

Without proper unique constraints/transaction guards, concurrent writers can create duplicate nodes/relationships depending on the model. `MERGE` never replaces constraint design and conflict handling; Cypher graph matching can also multiply rows on path fan-outs.

### 20.4. Running Multiple Write Queries in Parallel

If a service splits a job across multiple Neo4j transactions, persist `transactionId`/`recordIds` mappings and postconditions; a timed-out transaction becomes `UNKNOWN` for that transaction's rows. Never retry by minting fresh random node IDs.

## 21. DynamoDB `BatchWriteItem`: `UnprocessedItems` Is Not a Terminal Failure

DynamoDB `BatchWriteItem` supports multiple `PutRequest`/`DeleteRequest` items per API call within service limits such as max **25 operations/request** and request payload caps; items remain bound by DynamoDB item size limits. The API **does not support conditional writes** inside `BatchWriteItem`. A `Put` overwrites existing items sharing the primary key; deleting a missing key is a valid no-op per semantics.

### 21.1. Responses Containing `UnprocessedItems`

When a request processes and succeeds, some writes may apply while others return in `UnprocessedItems` due to capacity/throttling/internal constraints.

~~~text
BatchWriteItem request:
  r1, r2, r3, r4, r5

Response:
  UnprocessedItems = [r4, r5]

Per valid response:
  r1, r2, r3: processed
  r4, r5: not processed in this attempt -> retryable
~~~

Never mark `r4`/`r5` "permanently rejected"; they were **unprocessed in this attempt** and require bounded exponential backoff/jitter. Conversely, if **the whole HTTP call times out** before response arrival, there is no trustworthy `UnprocessedItems` list, so the submitted range may need marking `UNKNOWN`.

### 21.2. Never Automatically Treat Processed Responses as New Inserts

A `PutRequest` **overwrites** existing items; if insert-only semantics are required, `BatchWriteItem` is insufficient. Use conditional `PutItem` with `ConditionExpression`, `TransactWriteItems` within limits/semantics, or an idempotent stable-key model verifiable via readback.

### 21.3. Java AWS SDK v2: Retrying Exact `UnprocessedItems`

~~~java
import software.amazon.awssdk.services.dynamodb.model.BatchWriteItemRequest;
import software.amazon.awssdk.services.dynamodb.model.BatchWriteItemResponse;
import software.amazon.awssdk.services.dynamodb.model.WriteRequest;
import java.util.List;
import java.util.Map;

Map<String, List<WriteRequest>> requestItems =
    preparedRequestsByTable;

BatchWriteItemRequest req = BatchWriteItemRequest.builder()
    .requestItems(requestItems)
    .build();

BatchWriteItemResponse response =
    dynamoDbClient.batchWriteItem(req);

Map<String, List<WriteRequest>> unprocessed =
    response.unprocessedItems();

// Retry only the unprocessed subset with bounded backoff.
// Never resend already-processed items just because unprocessed items remain.
// Keep WriteRequest -> input record mapping from batch construction time.
~~~

`preparedRequestsByTable` and `dynamoDbClient` are injected externally. Even when SDK helpers/paginators assist retries, enforce retry budgets and business correctness. Never use `WriteRequest` object identity as a permanent identifier; map business key/operation index to `recordId`.

### 21.4. `UnprocessedItems` and Duplicate Keys

`BatchWriteItem` enforces restrictions including forbidding conflicting operations on the same item in one request. Deduplicate/prevalidate request items, check item sizes, and validate table names before submission. Request-wide validation errors may leave zero items processed, yet always follow the exact response/error contract rather than guessing from the word "Batch."

### 21.5. `BatchGetItem`: `UnprocessedKeys`

For batched readbacks, `BatchGetItem` returns `UnprocessedKeys`. Missing keys due to being unprocessed **are not** proof the items do not exist. Retry unprocessed keys within budget before classifying actually read keys.

## 22. Search, Time-Series, and Analytics: Ingest Accepted Does Not Mean Query Visible

Elasticsearch/OpenSearch, ClickHouse, InfluxDB/TimescaleDB, and search/time-series read models have their own batch ingestion, refresh, compaction, and retention mechanics.

| Store | Reconciliation risk |
|---|---|
| Elasticsearch/OpenSearch bulk index | Bulk response can contain per-item errors; HTTP 200 does not guarantee all items succeeded |
| ClickHouse async insert | Queue acceptance/ACK per config differs from visible/durable outcomes; check mode |
| InfluxDB time-series | Matching measurement/tags/timestamp can merge/overwrite points depending on engine/version |
| TimescaleDB/PostgreSQL | Transactions can be DB-atomic, yet hypertable uniqueness/time partitions impose constraints |
| Search projection via outbox | Index lag causes temporary missing readbacks |
| Object storage batch export | Multipart uploads/versioning/manifest finalization require checksums |

### 22.1. Search Bulk: Parse Every Item

A search bulk response carries per-operation status/errors. Map `_id` or request position → logical record; classify version conflicts, mapping errors, transient unavailability, and post-timeout ambiguity. An HTTP-level success whose body holds item errors never justifies marking the whole batch `CONFIRMED_APPLIED`.

### 22.2. TSDB Duplicate Timestamps Can Skew Counts

If two distinct logical events share an event timestamp and TSDB point identity keys on measurement/tag/time, one overwrites the other while the server ACKs both writes. If postconditions require retaining **both events**, include a stable event identity, raw history, or adjusted schema; accepted write counts do not guarantee stored event counts.

### 22.3. Refresh Lag and Verified Reads

Search/analytics indexing can lag. Not seeing an item via search right after insert cannot prove unwritten. Use proper refresh/consistency/read paths, versioned expected states, and bounded lag SLAs.

## 23. Semantics Summary: Same Word "Batch," Different Proof

| System | Operation scope | Partial outcome | Verification approach |
|---|---|---|---|
| MongoDB `bulkWrite` | Ordered/unordered write models | Write errors, write concern, and result counts | Per-index errors + postcondition/readback |
| Redis pipeline | Multiple commands on one connection | Commands succeed individually; ACKs can drop | Per-command replies + keys/versions |
| Redis `MULTI/EXEC` | Commands in Redis transaction-style scope | Runtime errors do not roll back all commands | Per-command results/readback |
| Cassandra `BATCH` | Logged/unlogged per CQL semantics | Timeouts/partial visibility and consistency | Per-key postconditions, LWT/versions |
| Neo4j `UNWIND` in transaction | Multiple rows in one transaction | Commit boundary; split transactions partial | Commit ACK + identity readback |
| DynamoDB `BatchWriteItem` | Max 25 puts/deletes | `UnprocessedItems` explicitly returned on success | Retry unprocessed, verify constraints |
| Search bulk API | Multiple index operations | Per-item status/error in response | Parse each item + refresh/readback |
| Time-series ingest | Batch points per engine | Point identity/collision/late policies | Verify canonical events, not just response |

**Never infer transaction semantics from an API name**, and never conflate request status with logical record status. Each driver needs a **result adapter** translating request/operation proof into accurate ledger states, keeping unproven cases as `UNKNOWN`.

## 24. Batch Result Adapter: Unified Contract at the Application Layer

A practical abstraction across backends:

~~~java
public enum ItemOutcome {
    CONFIRMED_APPLIED,
    CONFIRMED_ALREADY_APPLIED,
    REJECTED_PERMANENT,
    NOT_PROCESSED_RETRYABLE,
    UNKNOWN
}

public record ItemResult(
        String recordId,
        String attemptId,
        ItemOutcome outcome,
        String code,
        String proofReference
) {}
~~~

`NOT_PROCESSED_RETRYABLE` is an **attempt** result rather than a terminal canonical ledger state; it typically moves the record back to `PENDING` with backoff. Keep `UNKNOWN` separate. An adapter must never convert aggregate mutation counts into per-item successes when the driver provides no proof.

### 24.1. One Request-Level Response Yields Multiple `ItemResult`s

~~~text
Request:
  r1,r2,r3,r4

Results:
  r1 -> CONFIRMED_APPLIED
  r2 -> CONFIRMED_ALREADY_APPLIED
  r3 -> REJECTED_PERMANENT
  r4 -> NOT_PROCESSED_RETRYABLE
~~~

If the request times out without reliable per-item proof:

~~~text
r1,r2,r3,r4 -> UNKNOWN (if all four may have been sent)
~~~

Items excluded from the request by bounded queues or ordered stops stay `PENDING`. Track the exact **submitted set** rather than marking an entire 10,000-record file `UNKNOWN` when only 100 were sent.

### 24.2. Scope Unknowns to the Narrowest Proven Boundary

If the driver already confirmed `r1`/`r2` yet lost responses for the remainder, **never** downgrade `r1`/`r2` to `UNKNOWN`. Conversely, if the entire request response was lost before parsing, never retain "success" from unreliable debug logs. Proof requires source, version, `operationId`, and consistency context.

## 25. Java: `RecordState`, Outcomes, and Ledger Model

A Java 17 contract decoupling source ingestion from drivers:

~~~java
public enum RecordState {
    OBSERVED,
    REJECTED_PRE,
    PENDING,
    IN_FLIGHT,
    CONFIRMED_APPLIED,
    CONFIRMED_ALREADY_APPLIED,
    REJECTED_POST,
    UNKNOWN
}

public record LedgerRecord(
        String jobId,
        String recordId,
        String businessKey,
        String payloadHash,
        RecordState state,
        long stateVersion,
        String lastAttemptId
) {}

public record OperationIntent(
        String jobId,
        String recordId,
        String operationId,
        String businessKey,
        String payloadHash,
        int attemptNumber
) {}
~~~

Place public types in matching Java files when implementing. `OperationIntent` intentionally holds a **stable `operationId`** separate from `attemptNumber`; business keys/hashes never change when retrying the same operation.

### 25.1. Repository Interface

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Optional;

interface JobLedgerRepository {
    void registerObserved(
            String jobId, String recordId,
            String businessKey, String payloadHash);

    // CAS: transition succeeds only if the row's state/version
    // still matches what the caller observed.
    boolean changeState(
            String jobId,
            String recordId,
            long expectedVersion,
            RecordState expectedState,
            RecordState nextState,
            String attemptId,
            String proofReference);

    Optional<LedgerRecord> find(
            String jobId, String recordId);

    List<LedgerRecord> snapshot(String jobId);

    List<LedgerRecord> claimDueUnknown(
            String workerId, Instant now, int limit);
}
~~~

`claimDueUnknown` needs leases/fencing or CAS so two reconcilers do not claim the same record unaware of each other. The interface does not impose a transaction across ledger and remote NoSQL stores; the application chooses authoritative stores and recovery policies.

### 25.2. Optimistic-Concurrency State Transitions

If the ledger uses MongoDB, filter by `_id`, `state`, and `stateVersion`, updating atomically on a single document with `$set`/`$inc`:

~~~java
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;

var match = Filters.and(
    Filters.eq("_id", stableLedgerId),
    Filters.eq("state", expectedState.name()),
    Filters.eq("stateVersion", expectedVersion)
);

var change = Updates.combine(
    Updates.set("state", nextState.name()),
    Updates.set("lastAttemptId", attemptId),
    Updates.inc("stateVersion", 1L)
);

// Use updateOne or findOneAndUpdate on the injected collection.
// Check matchedCount/returned document; 0 means CAS lost.
// Never blindly retry transitions with a stale expectedVersion.
~~~

`stableLedgerId`, `expectedState`, `nextState`, etc., come from the application. This pattern shows only conditional filtering; production requires state-transition validation, auth scoping, proof metadata, and write concern handling. `matchedCount=0` can indicate a stale version or missing ledger ID—read back to disambiguate.

### 25.3. Forbid Regressing Terminal States Down to `UNKNOWN`

A policy:

~~~text
Allowed:
  OBSERVED -> REJECTED_PRE / PENDING
  PENDING -> IN_FLIGHT
  IN_FLIGHT -> PENDING / UNKNOWN / CONFIRMED_* / REJECTED_POST
  UNKNOWN -> PENDING / CONFIRMED_* / REJECTED_POST

Denied without corrective job:
  CONFIRMED_APPLIED -> PENDING
  CONFIRMED_ALREADY_APPLIED -> UNKNOWN
  REJECTED_PRE -> IN_FLIGHT
  REJECTED_POST -> CONFIRMED_APPLIED
~~~

Correction jobs should carry a `newJobId` or `revision`/audit chain rather than silently "rewriting history" and breaking counters.

## 26. Java: Computing Reports from Snapshots, Not Callbacks

Counting from `LedgerRecord` rows avoids inflating counters per attempt:

~~~java
import java.util.Collection;
import java.util.EnumMap;
import java.util.Map;

public record BatchReport(
        long distinct,
        long observed,
        long accepted,
        long satisfied,
        long rejected,
        long unresolved,
        long applied,
        long alreadyApplied,
        long pending,
        long inFlight,
        long unknown
) {}

static BatchReport computeReport(
        Collection<LedgerRecord> rows) {

    Map<RecordState, Long> counts =
        new EnumMap<>(RecordState.class);

    for (RecordState s : RecordState.values()) {
        counts.put(s, 0L);
    }

    // Caller must supply one row/identity from a single snapshot.
    for (LedgerRecord row : rows) {
        counts.merge(row.state(), 1L, Long::sum);
    }

    long observed = counts.get(RecordState.OBSERVED);
    long rejectedPre = counts.get(RecordState.REJECTED_PRE);
    long applied = counts.get(RecordState.CONFIRMED_APPLIED);
    long already = counts.get(
        RecordState.CONFIRMED_ALREADY_APPLIED);
    long rejectedPost = counts.get(RecordState.REJECTED_POST);
    long pending = counts.get(RecordState.PENDING);
    long inFlight = counts.get(RecordState.IN_FLIGHT);
    long unknown = counts.get(RecordState.UNKNOWN);

    long distinct = rows.size();
    long accepted = pending + inFlight
        + applied + already + rejectedPost + unknown;

    if (distinct != observed + rejectedPre + accepted) {
        throw new IllegalStateException(
            "Batch count invariant failed");
    }

    return new BatchReport(
        distinct,
        observed,
        accepted,
        applied + already,
        rejectedPre + rejectedPost,
        observed + pending + inFlight + unknown,
        applied,
        already,
        pending,
        inFlight,
        unknown
    );
}
~~~

Here `unresolved` includes `OBSERVED` because pre-intake rows are not yet classified; if a dashboard tracks **accepted unresolved** only, use `pending+inFlight+unknown` and display `OBSERVED` separately. Reporting from `snapshot()` requires no duplicate `(jobId,recordId)` rows; enforce via DB `GROUP BY` or unique indexes, plus Java assertions when combining sources.

### 26.1. Never Pull Rows from Skewed Snapshots

Paging a live ledger while states change can read the same record twice or drop one depending on cursor/consistency. For final reports, read a transactionally consistent snapshot where supported, or pause job writes at a cutoff and reconcile stable versions. When reading eventually materialized views, display `asOf`, `isProvisional=true`, and recompute at completion.

### 26.2. Verify Source Expected IDs

A snapshot with 100 ledger rows does not prove the manifest has the exact same 100 IDs. Compare:

~~~text
manifest IDs:
  set expected

ledger IDs:
  set observed

missingLedgerIds = expected - observed
unexpectedLedgerIds = observed - expected
duplicateLedgerEntries = countPerId > 1
~~~

If a manifest contains only expected count without IDs, reconcile via source positions/checksums; missing identities cannot be spotted from totals alone.

### 26.3. Relationship to Audit Metrics

Increment `batch_attempts_total` per attempt; expose `batch_records_state` as a gauge from canonical ledger states; track `batch_unknown_age_seconds` as a histogram/gauge per policy. Never increment `batch_written_total` inside every ACK callback because retries/resubscriptions repeat callbacks. Emit on **unique state transitions** or periodic recomputation.

## 27. Java: Batch Orchestration, Index Mapping, and Backoff

A vendor-neutral structure:

~~~java
import java.util.List;
import java.util.Map;

public record PlannedBatch(
        String batchId,
        List<OperationIntent> operations
) {}

public record BatchAttemptResult(
        String batchId,
        List<ItemResult> knownItems,
        List<String> ambiguousRecordIds
) {}

interface BatchTransport {
    BatchAttemptResult submit(PlannedBatch batch);
}

interface BatchReconciler {
    ItemResult resolveUnknown(OperationIntent intent);
}
~~~

Backend adapters must:

1. Preserve input order/identity mappings before sending.
2. Separate operations unsent due to local validation/budgets.
3. On successful responses, interpret backend-specific per-item semantics.
4. On exceptions with partial evidence, preserve every bit of proof.
5. On network timeouts, mark `UNKNOWN` only for **submitted/possibly submitted** records.
6. Never infer "no item error" = success when write concern/responses are ambiguous.
7. Schedule retries for exact subsets with stable keys.
8. Persist ledger states/proof via CAS.

### 27.1. Never Treat List Index as Durable Identity

In MongoDB `bulkWrite`, errors report an operation index into the built model list. That index maps back to `recordId` **within that attempt**. When retrying only failing subsets, indices shift. Audits must record `recordId`/`attemptId`, never treating `bulkIndex=3` as a permanent key.

### 27.2. Jittered Backoff

~~~text
Attempt 1 -> transient error
Delay ≈ 100ms (+jitter)
Attempt 2 -> transient error
Delay ≈ 200ms (+jitter)
Attempt 3 -> UNKNOWN or stop per budget
~~~

Values are illustrative. Enforce job/batch-wide deadlines and per-backend quotas rather than letting workers synchronize into thundering herds. For DynamoDB `UnprocessedItems`, retry only unprocessed items; for Redis pipeline timeouts lacking reliable subsets, reconcile first.

### 27.3. Retry State and Schedulers

A durable work queue can reference ledger rows; schedulers claim rows only when `PENDING` and `nextAttemptAt` is due. Track in-flight timeouts/leases. Never store retry timers purely in JVM memory for jobs needing crash recovery.

## 28. Atomicity Boundaries: Ledger, Destination, and Outbox

A typical pipeline:

~~~mermaid
flowchart TD
    A["Immutable source manifest"] --> B["Durable inbox + ledger"]
    B --> C["Batch planner"]
    C --> D["NoSQL destination"]
    D --> E["Response adapter"]
    E --> F["CAS ledger transition"]
    F --> G["Job report"]
    H["Reconciler UNKNOWN"] --> D
    H --> F
    I["Backoff scheduler"] --> C
~~~

### 28.1. Crash Between Destination Commit and Ledger Update

~~~text
T0 Ledger r7=IN_FLIGHT.
T1 Worker sends Put/Insert.
T2 Destination commits.
T3 Process crashes before ledger becomes CONFIRMED_APPLIED.
T4 Lease expires -> r7 UNKNOWN.
T5 Readback r7 by stable businessKey and version.
T6 Match confirmed -> CONFIRMED_ALREADY_APPLIED.
~~~

Never treat `r7` as lost or failed, and never increment business counts twice. Sharing a transaction between ledger and destination shrinks this window; yet cross-store writes never become atomic just by sharing one Java method.

### 28.2. Crash Between Ledger Accepted and Dispatch

~~~text
T0 Durable inbox + ledger=PENDING.
T1 Process crashes before sending batch.
T2 Worker restarts, claims PENDING.
T3 Sends same businessKey/operationId.
~~~

This is why intake ACKs happen only after durable ledger commits. There is no need to replay the whole file from the start if ledger + payload/ref suffice; even if replayed, stable `recordId`s deduplicate cleanly.

### 28.3. Transactional Outbox

When MongoDB/SQL is the source of truth, write the business mutation and outbox event in **a transaction supported at that source**. Projectors apply updates to Cassandra/Redis/Neo4j idempotently while maintaining projection ledgers. An outbox prevents "committed source without emitting event," yet does not turn destination updates into one shared ACID transaction.

### 28.4. Sagas and Compensations

When a multi-store business operation tolerates no partial state, use sagas/compensating actions. Compensations themselves can time out/`UNKNOWN` and require their own IDs/ledgers—never simply call MongoDB `rollback()` assuming Redis/Neo4j reverted.

## 29. Security and Access Control in Batch Reconciliation

- Tenant/source identity must come from authenticated context or verified manifests.
- Namespace `recordId` and `businessKey` to prevent cross-tenant collisions.
- Reconciliation queries need dedicated IAM/DB permissions; never let users pass cursors/record IDs to read across tenants.
- Raw rejected payloads may hold PII; apply retention, encryption, redaction, and restricted auditing.
- Never log credentials, full access tokens, or payloads containing cards/secrets.
- Exporting batch reports requires role checks; duplicate-key errors can leak existence of another tenant's data.
- Caller-supplied idempotency keys must bind to principal, operation type, and payload fingerprint; block reusing an old key with a new payload.
- Retry controllers and workers need service-to-service auth, restricting unverified terminal-state writes.
- Audit logs record which actor/worker altered `stateVersion` and `proofRef`, preventing unauthenticated forging of "written" states.

### 29.1. When Readback Visibility Is Restricted

Not every worker may read full payloads to verify hashes. Expose server-side fingerprint/version fields or a least-privilege readback service returning audited boolean proofs. Never grant admin permissions to every batch worker solely for reconciliation.

### 29.2. Hiding Information in Error Codes

Returning "Order ID already exists in another tenant" leaks data. Public errors should give callers actionable codes while protected backend logs hold audit details. Never dump raw DB exception messages into per-record API responses.

## 30. Observability and SLOs: `UNKNOWN` Is a Critical Production Metric

| Metric | Purpose | Action when anomalous |
|---|---|---|
| `sourceExpected` vs `distinctInput` | Detects missing inputs | Inspect manifest/offsets |
| `physicalReceived` vs `distinct` | Shows redeliveries/duplicates | Investigate broker/retries |
| `accepted`, `rejectedPre` | Schema/source quality | Validate schema contracts |
| `applied`, `alreadyApplied` | Records meeting postcondition | Report success against denominator |
| `rejectedPost` by reason | Business/data conflicts | Review policies/source |
| `pending`/`inFlight`/`UNKNOWN` | Backlog and ambiguity | Dispatch/sweeper/reconcile |
| `UNKNOWN` age p95/p99 | Prolonged unresolved items | Escalate |
| attempts per record | Retry amplification | Throttle/backoff |
| lease expired count | Crashed/stuck workers | Recover |
| driver partial errors | Backend item failures | Analyze write errors |
| destination throttle/latency | Backend capacity | Lower concurrency/tune keys |
| reconciliation mismatches | Ledger vs. destination drift | Backfill/rebuild |
| source checksum mismatch | Input drift | Freeze/re-issue job |
| projection lag | Outbox/read model staleness | Restart/fix projector |
| DLQ size/age | Records needing intervention | Manual remediation |
| wrong-tenant rejection | Access control violations | Security incident review |

### 30.1. Counter Drift Is an Alert

If a job's materialized `successCount=9,700` while a ledger query shows `9,699` confirmed applied records, never "fix" it by adding 1 without evidence. Fire a mismatch alert, compare snapshots/versions, and fix the transition/counter bug. Rebuild metrics from the ledger if needed.

### 30.2. Avoid Metric Cardinality Explosions

`recordId`, `orderId`, full payload hashes, and cursor tokens must never become unbounded labels in Prometheus-style metrics. Label by backend/operation/outcome/error class/tenant tier; per-item details belong in the job ledger and restricted audits.

### 30.3. SLA-Driven Completion Views

A dashboard should show:

~~~text
Job import-2026-11-29-01
Source expected:       10,000
Distinct received:     10,000
Confirmed satisfied:    9,800
Terminal rejected:         70
Unresolved:               130
  Pending:                 80
  In-flight:               20
  Unknown:                 30
As of: 2026-11-29T08:10:00Z
Next reconciliation: 08:11
Status: PARTIAL / RECONCILING
~~~

If business rules permit finishing with rejections, enforce thresholds and explicit approval; if 100% postcondition satisfaction is required, `businessComplete` waits until rejections/unresolved items clear per policy. Never mark `COMPLETED` to hide `UNKNOWN`.

## 31. Controlling Recovery: Rehearsals and Job Sign-Off

A job sign-off procedure:

1. Verify manifest/cutoff, checksums, and source expected IDs.
2. Close intake or record an explicit snapshot version.
3. Wait for active leases to finish/expire; never close a job with unchecked tasks.
4. Reconcile `UNKNOWN` via authoritative reads, idempotent retries, or manual review.
5. Classify conflicts and DLQs with owners/reasons/next actions.
6. Recompute ledger state counts from one consistent snapshot.
7. Cross-check IDs/hashes/versions against destinations and the source manifest.
8. Verify downstream projection lag if required by job contracts.
9. Emit the final report with `asOf`, evidence refs, unresolved exceptions, and approvals.
10. Freeze the final job state immutably; subsequent corrections use a new job revision/report version.

### 31.1. Technical Completion Differs from Business Completion

There may be "zero retryable work left" while 30 `UNKNOWN`s await manual review. That is not 100% success. `COMPLETE_WITH_EXCEPTIONS` applies only when business accepts and reports unresolved details explicitly—never fold them into rejections.

### 31.2. Periodic Reconciliation Reviews

Even when the ledger reports all records applied, nightly reconciliations can catch accidental destination deletes, TTL expirations, data corruption, or diverged projections. Treat that as a fresh **current-state data quality check**, never corrupting historical ingest job audits.

### 31.3. When Source Retention Expires

If the source/broker no longer holds raw payloads for replay while the ledger still has `UNKNOWN`, full verification/recovery may be impossible. Retain manifests, raw payloads/refs, and idempotency metadata longer than the reconciliation horizon, alerting well before retention cuts off recovery.

## 32. Anti-Patterns and Fixes

| Anti-pattern | Why dangerous | Fix |
|---|---|---|
| Counting HTTP 200 as inserted count | One response carries many ops and per-item errors | Inspect per-item evidence |
| Treating exception as whole-batch failed | Partial writes may have committed | Per-index error mapping and `UNKNOWN` |
| Treating timeout as "unwritten" | Response may drop post-commit | Readback/idempotent retries |
| Folding `UNKNOWN` into `REJECTED` | Hides ambiguity, loses data | Dedicated state + SLA |
| Treating all duplicate keys as errors | Prior attempt may have satisfied postcondition | Compare business ID/hash/version |
| Treating all duplicate keys as successes | Same key may carry wrong payload | Conflict detection |
| Counting every attempt as a record | Retries inflate the denominator | Stable record identity |
| Counting physical deliveries as distinct inputs | Broker redeliveries skew coverage | Dedupe by source ID |
| Dropping unparseable raw row IDs | Breaks source manifest reconciliation | Durable rejected ledger |
| ACKing intake while payload sits in heap | Crash drops accepted work | Durable inbox before ACK |
| Storing only counters, no per-item ledger | Cannot pinpoint missing/duplicate IDs | Canonical per-record state |
| Incrementing `writtenCount` in callbacks | Callbacks can re-run | Single state transition + recompute |
| Unconditional ledger state updates | Stale worker overwrites newer state | CAS `stateVersion`/fencing |
| Expired `IN_FLIGHT` lease -> `PENDING` unchecked | Server may have committed | `UNKNOWN`/readback |
| Retrying with fresh UUIDs | Duplicates logical effects | Stable `operationId`/`businessKey` |
| Dedupe TTL shorter than replay window | Old events re-apply | Adequate retention/conditional postconditions |
| Comparing source count = destination count | Missing and duplicates cancel out | Compare IDs/hashes/versions |
| Mixing counters from different timestamps | Sums fail to balance | Consistent snapshot/`asOf` |
| Using aggregate `modifiedCount` as per-item ACK | Hides which items modified | Per-op evidence/readback |
| Mongo ordered error means whole batch rolled back | Prior writes may stay committed | Parse partial result |
| Mongo unordered error means post-error items skipped | Unordered continues other operations | Per-index classification |
| Redis pipeline = ACID transaction | Commands succeed individually | Per-command results/dedupe |
| Redis `MULTI` rolls back like SQL | Runtime errors leave earlier writes intact | Read replies, design idempotently |
| Cassandra `BATCH` to speed up all partitions | Coordinator/batchlog overhead | Keyed async statements, bounded concurrency |
| Cassandra write timestamp as business revision | Stale events can win | Domain versions/CAS |
| Neo4j `UNWIND` returned rows so committed | Commit can still fail/be ambiguous | Verify transaction commit |
| DynamoDB `BatchWriteItem` as insert-only | `Put` overwrites | Conditional `PutItem`/transaction |
| Ignoring `UnprocessedItems` | Unwritten data silently lost | Retry exact subset within budget |
| Rerunning entire `BatchWriteItem` on `UnprocessedItems` | Unnecessarily repeats processed writes | Retry only unprocessed |
| Ignoring GSI/search index lag | False readback misses | Authoritative/strong reads when needed |
| One job success for four projections | Cross-store partial state | Per-projection ledger |
| Infinite retries | Overloads hot backends further | Backoff/jitter/attempt cap |
| Hiding rejected/conflicts from reports | Inflates apparent success | Reason counts and manual review |
| Closing jobs with unlogged `UNKNOWN` | No accountability | Exceptions report + owner |
| Metric labels with per-`recordId` | Cardinality/privacy issues | Aggregated metrics, protected audits |

### 32.1. Three Questions Every Code Review Must Answer

1. **If a write commits yet the response is lost:** what state does the record enter, and what proof drives recovery?
2. **If a 100-op batch hits 3 errors:** can the system tell exactly which ops succeeded, went unattempted, and are `UNKNOWN`?
3. **If source and destination both report 10,000:** did you compare identities/hashes/versions or only total counts?

If the code only does `successCount++` and `failureCount++` without answering all three, reporting cannot be reconciled reliably.

## 33. Case Study: Importing Orders Across MongoDB and Three Read Models

A service imports daily Orders from files. MongoDB holds the source of truth, Redis caches order details, Cassandra stores timelines, and Neo4j holds customer–order relationships.

~~~mermaid
flowchart TD
    A["Signed CSV manifest"] --> B["Durable job inbox"]
    B --> C["Validate + ledger"]
    C --> D["MongoDB order write"]
    D --> E["MongoDB outbox"]
    E --> F["Projector workers"]
    F --> G["Redis cache"]
    F --> H["Cassandra timeline"]
    F --> I["Neo4j graph"]
    J["Independent reconciler"] --> C
    J --> D
    J --> G
    J --> H
    J --> I
~~~

### 33.1. Concrete Inputs

Suppose a manifest contains 12 logical records `o01..o12`, while physical deliveries total 14 occurrences because `o04` and `o09` delivered twice.

~~~text
Manifest expected distinct IDs: 12
Physical received occurrences: 14
Distinct registered inputs:    12

Validation:
  o11: invalid currency code -> REJECTED_PRE
  o12: missing tenant source -> REJECTED_PRE

Accepted: o01..o10 (10 records)
~~~

Batch A (ordered MongoDB) contains `o01,o02,o03,o04,o05`:

~~~text
o01 -> confirmed insert
o02 -> confirmed insert
o03 -> duplicate business key, payload conflict
o04 -> not attempted after ordered error
o05 -> not attempted after ordered error
~~~

Batch B (unordered) contains `o06,o07,o08,o09,o10`:

~~~text
o06 -> confirmed insert
o07 -> confirmed insert
o08 -> readback shows identical existing Order (retry)
o09 -> timeout, cannot prove outcome
o10 -> timeout, cannot prove outcome
~~~

This assumes **per-item evidence existed** in this case study; if the entire Batch B hit a network timeout lacking partial responses, never classify `o06–o08` as above without ACKs/authoritative readbacks recorded before the timeout.

### 33.2. Initial Report Snapshot

| State | IDs | Count |
|---|---|---:|
| `CONFIRMED_APPLIED` | o01, o02, o06, o07 | 4 |
| `CONFIRMED_ALREADY_APPLIED` | o08 | 1 |
| `REJECTED_POST` | o03 | 1 |
| `PENDING` | o04, o05 | 2 |
| `UNKNOWN` | o09, o10 | 2 |
| `REJECTED_PRE` | o11, o12 | 2 |
| `IN_FLIGHT` | — | 0 |
| **Total distinct** | o01–o12 | **12** |

Check:

~~~text
accepted = 10
accepted states = 4 + 1 + 1 + 2 + 2 = 10

satisfied = 4 + 1 = 5
rejected = 1 + 2 = 3
unresolved = 2 + 2 = 4

satisfied + rejected + unresolved = 5 + 3 + 4 = 12
~~~

Reporting "8 successes" from physical deliveries/ACKed requests is wrong. Reporting "8 failures" from exception counts is equally wrong.

### 33.3. Reconciliation After Restart

- `o04` and `o05` are claimed from `PENDING`, sent with stable keys, and confirmed written.
- `o09` authoritative MongoDB readback matches `orderId`, `tenantId`, and hash/version → `CONFIRMED_ALREADY_APPLIED`.
- `o10` is absent on reliable authoritative reads and is an idempotent insert-only operation → retried with same ID and confirmed written.
- `o03` collides with an existing ID yet different payload; stays `REJECTED_POST` awaiting business resolution.

New snapshot:

~~~text
CONFIRMED_APPLIED         = 7 (o01,o02,o04,o05,o06,o07,o10)
CONFIRMED_ALREADY_APPLIED = 2 (o08,o09)
REJECTED_POST             = 1 (o03)
REJECTED_PRE              = 2 (o11,o12)
PENDING                   = 0
IN_FLIGHT                 = 0
UNKNOWN                   = 0

satisfied = 9
rejected = 3
unresolved = 0
distinct = 12
~~~

Total `9+3=12`. Whether marking the job `COMPLETED_WITH_REJECTIONS` is valid depends on business acceptance policy; if 12/12 valid Orders are required, fix source data and launch a corrective job.

### 33.4. Projections Do Not Share the MongoDB Transaction

Once authoritative MongoDB confirms `o09`, we might see:

~~~text
o09:
  MongoDB:  CONFIRMED_ALREADY_APPLIED
  Redis:    CONFIRMED_APPLIED
  Cassandra: UNKNOWN
  Neo4j:    PENDING
~~~

Never report all read models converged; separate projection-level `sourceRecordId + projectionName` keys, retry idempotently, and measure lag. If Neo4j is down, the Order ingest job can still reach authoritative postcondition while the projection job tracks its own state.

### 33.5. Appropriate Dashboard

~~~text
Job: import-orders-2026-11-29
Expected input: 12
Physical deliveries: 14
Distinct input: 12
Accepted: 10
Rejected pre-validation: 2
Confirmed postcondition: 9
Rejected after intake: 1
Unknown: 0
Pending/inflight: 0
As-of: 2026-11-29T08:30:00Z
Job result: COMPLETED_WITH_REJECTIONS
Projection convergence: PARTIAL (tracked separately)
~~~

A complete report lets operators explain *o03 was a conflict*, *o11/o12 were invalid*, and *o09 committed before losing its ACK*—without guessing from totals.

## 34. Lab Exercise: Building a Batch Reconciliation Service

**Goal:** build a Java service/CLI ingesting a manifest, creating a durable ledger, writing batches to a NoSQL store, classifying partial errors, and regenerating accurate reports after crashes/retries.

### Part A — Data Preparation

Generate 1,000 logical records with stable IDs:

~~~json
{
  "jobId": "demo-import-001",
  "recordId": "row-0001",
  "tenantId": "tenant-a",
  "businessKey": "tenant-a:order-0001",
  "schemaVersion": 1,
  "payloadHash": "sha256:...",
  "amountCents": 129900
}
~~~

Attach `sourcePosition` per record and build a manifest with `expectedIds`/`expectedCount`/checksum. Add 100 physical redeliveries keeping the same IDs, 20 validation errors, 10 business conflicts, and 20 potential timeout cases. Counts describe generated test data, **not expected terminal reports** until each timeout's actual effect is determined.

### Part B — State Machine and Schema

Design a ledger with unique `(jobId,recordId)`, `stateVersion`, attempt history, `businessKey`/hash, lease, and `proofRef`. Implement:

~~~java
interface ReconciliationService {
    void registerSourceManifest(String jobId, SourceManifest manifest);
    void ingestRecord(InputEnvelope input);
    void submitPending(String jobId, int maxItems);
    void reconcileUnknown(String jobId, int maxItems);
    BatchReport report(String jobId);
}
~~~

`SourceManifest` and `InputEnvelope` are learner-defined application types. Enforce the rule: even missing `sourceId`/`recordId` must retain raw input position so `REJECTED_PRE` gets counted.

### Part C — Mock Backend with Partial Errors

A fake `BatchTransport` receives 10 operations and returns:

~~~text
r1,r2,r3 -> success with valid proof
r4       -> terminal conflict
r5,r6    -> not processed
r7,r8    -> unknown (lost ACK)
r9,r10   -> confirmed already-applied
~~~

Prove:

- Never mark all 10 records as succeeded.
- Retry only `r5`/`r6` if the backend confirmed unprocessed.
- Reconcile `r7`/`r8` via stable `businessKey`/expected hash.
- `r4` is never retried endlessly.
- `r9`/`r10` count toward satisfied yet not toward new inserts.
- Each logical record holds exactly one state per snapshot.

### Part D — MongoDB Integration Test

Use a MongoDB test container/replica set when testing transaction semantics. Test ordered and unordered `bulkWrite`:

1. Insert the first two Orders.
2. Trigger duplicate-key on the third item.
3. Inspect operation indices/write errors/partial results.
4. Verify the fourth ordered item remained unattempted while the fourth unordered item may have executed.
5. Retry using the same stable `_id`.
6. Submit the same `_id` with a different hash to trigger conflict.
7. Simulate timeout/crash after destination commit before ledger update.
8. Read back and confirm `UNKNOWN` classifies properly.

Relying solely on mocked exceptions fails to prove real driver result semantics.

### Part E — Add a Second Backend

Choose one:

| Backend | Key verification |
|---|---|
| DynamoDB | Exact `UnprocessedItems` subset, `Put` lacks conditions |
| Redis | Pipeline partial replies, non-idempotent `INCR` retry |
| Cassandra | Logged/unlogged `BATCH` semantics and `WriteTimeout` uncertainty |
| Neo4j | `UNWIND` transaction commit/rollback boundary, version conflicts |
| Search | Bulk HTTP 200 response with per-item errors |
| Time-series | Same-timestamp logical collision and readback |

Each adapter must return `ItemResult(recordId,attemptId,outcome,...)` or a justified `UNKNOWN` scope. Never build a common adapter that hides critical backend semantics.

### Part F — Fault Injection

| Fault | Expected |
|---|---|
| Crash before intake commit | No durable intake ACK; may redeliver |
| Crash after ledger `PENDING` before submit | Resumes and submits one logical record |
| Crash after DB commit before ledger ACK | `UNKNOWN` → readback → satisfied |
| Two workers claim same `PENDING` | CAS picks one winner |
| Old worker receives ACK after lease expired | Does not overwrite newer state |
| Whole-batch response timeout | Only submitted scope becomes `UNKNOWN` |
| 10x duplicate redeliveries | Distinct count stays unchanged |
| Dedupe TTL expires | Stable backend identity still protects |
| Cursor/readback eventual lag | Does not conclude rejected too early |
| Retry throttle storm | Backoff+concurrency budgets apply |
| Source checksum mismatch | Blocks finalization/investigates |
| Partial projection writes | Source vs. projection ledgers remain separate |

### Part G — Assert Invariants

For every snapshot:

~~~text
U = OBSERVED + REJECTED_PRE + ACCEPTED
ACCEPTED = PENDING + IN_FLIGHT + APPLIED
         + ALREADY_APPLIED + REJECTED_POST + UNKNOWN

SATISFIED = APPLIED + ALREADY_APPLIED
REJECTED = REJECTED_PRE + REJECTED_POST
UNRESOLVED = OBSERVED + PENDING + IN_FLIGHT + UNKNOWN

U = SATISFIED + REJECTED + UNRESOLVED
~~~

Compare distinct source identities, ledger identities, destination business keys, and hashes/versions. Never assert counters alone; verify every `recordId` holds its expected state and reason.

### Part H — Acceptance Report

| Criterion | Evidence |
|---|---|
| Source coverage | Manifest checksum, expected/received IDs |
| Logical identity | Stable `recordId`, deduplicated redeliveries |
| Intake durability | Crashes/restarts drop no accepted inputs |
| State correctness | CAS transitions, mutually exclusive states |
| Batch result mapping | Per-operation index/ID → outcome |
| Partial writes | Ordered/unordered behavior handled |
| `UNKNOWN` handling | Readback, bounded retry, owner/SLA |
| Idempotency | Retries create zero double effects |
| Security | Tenant-bound IDs/cursors, audit redaction |
| Multi-store | Separate projection statuses |
| Metrics | Unknown age, attempts, mismatches |
| Final report | As-of, counts, equations, approval policy |

**Passing criteria:** source coverage matches manifest, every distinct logical record holds exactly one state and reason, state totals balance on the same snapshot, `UNKNOWN` is never swallowed or faked into rejections, and crash/retry reruns produce zero duplicate business effects.

## 35. Self-Assessment Questions

1. Why does one failing batch request not mean every item failed?
2. How does a physical delivery differ from a logical record?
3. Can one logical record have multiple attempts?
4. Does physical insert count always equal records meeting their postcondition?
5. How does `sourceExpectedCount` differ from distinct received count?
6. If a source has 10,000 records yet the ledger holds 9,998, why can it not be marked complete?
7. Should unparseable records vanish from the denominator?
8. Why is a durable inbox needed before HTTP 202 or broker ACKs per policy?
9. Does "accepted" equal committed in the database?
10. Which states should be mutually exclusive in the canonical ledger?
11. How does `UNKNOWN` differ from `REJECTED_POST`?
12. Why does an expired `IN_FLIGHT` lease not prove the write never applied?
13. Is `CONFIRMED_ALREADY_APPLIED` a new insert?
14. When is a duplicate-key conflict an idempotent success?
15. When must a colliding business key be treated as a business conflict?
16. What are the two main equations for distinct and accepted counts?
17. Why must materialized counters be reconciled against the ledger?
18. Why does summing states across different timestamps break balance?
19. Can a job have 100% resolved success yet still have many `UNKNOWN`s?
20. How do you distinguish `intakeComplete` from `businessComplete`?
21. Why does comparing `expectedCount` against `actualCount` miss simultaneous missing + duplicate items?
22. What does a manifest checksum protect against, and what can it not replace?
23. How does an insert-only postcondition differ from a counter increment?
24. Why can a post-write remote timeout create an unknown outcome?
25. How do positive and negative readback proofs differ in reliability?
26. Why does missing an item on an eventual index read not prove unwritten?
27. For a Redis `INCR` timeout, what happens on a blind retry?
28. Which worker races does CAS `stateVersion` protect against?
29. How does a stable `operationId` differ from `attemptId`?
30. How must dedupe TTL relate to the replay window?
31. How do MongoDB ordered and unordered `bulkWrite` differ?
32. How must `MongoBulkWriteException` map errors?
33. Why is aggregate `modifiedCount` insufficient for per-record outcomes?
34. Does a write concern error equal a validation rejection?
35. Does a Redis pipeline guarantee whole-batch command rollback?
36. Does `MULTI/EXEC` roll back all runtime errors like an SQL transaction?
37. Is Cassandra `BATCH` a speed-up for all multi-partition writes?
38. Does a Cassandra write timestamp share the same meaning as a business revision?
39. Does Neo4j `UNWIND RETURN` prove the transaction committed?
40. When splitting Neo4j writes across transactions, can a job partially commit?
41. What is the typical per-request operation limit for DynamoDB `BatchWriteItem`?
42. How must DynamoDB `UnprocessedItems` be handled?
43. Does `BatchWriteItem` support conditional Puts like `PutItem`?
44. Does a search bulk HTTP 200 guarantee every item indexed?
45. How can same-timestamp point collisions in a TSDB skew reconciliation?
46. Why is a per-projection ledger needed across MongoDB/Redis/Cassandra/Neo4j?
47. Which metrics detect accumulating `UNKNOWN`s?
48. Why should `recordId` not be an unbounded metric label?
49. If a job has `UNKNOWN=0` yet `rejected>0`, is it always considered successful?
50. What proof must a report carry for operators to trust **zero misses, zero duplicates, and zero hidden unknown states**?

**Conclusion:** trustworthy batch reconciliation starts from **denominators and logical identities**, not HTTP request counts or exceptions. "Received" is a durable intake commitment; "written" is a proven postcondition; "rejected" is a reasoned terminal outcome; "unknown" is a dedicated state requiring readback/reconciliation. MongoDB, Redis, Cassandra, Neo4j, DynamoDB, and specialized stores have distinct partial-result/atomicity/visibility contracts, so Java must maintain a per-item ledger, operation–record mapping, stable idempotency keys, CAS transitions, bounded retries, and audits. A job is reconciled only when **state totals balance on one consistent snapshot, individual IDs are verified, and unresolved exceptions have clear owners**.
