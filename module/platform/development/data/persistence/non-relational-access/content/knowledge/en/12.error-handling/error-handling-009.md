# Handling Partial Failures in Multi-Record Operations

An API importing 1,000 orders returns an error after processing 600. If the Java app resends the entire batch without per-order identification, the 600 already persisted records risk being duplicated, updated again, or emitting duplicate events. Treating the whole batch as failed loses state; returning "success" hides the 400 unprocessed orders. **Partial failure handling** is therefore a problem of atomicity boundaries, outcome confirmation, idempotency, and reconciliation—not merely `try/catch`.

This lesson belongs to the **Error Handling** chapter of the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module. Its scope covers Java applications reading and writing document, key–value, wide-column, and graph NoSQL stores via MongoDB, Redis, Cassandra, and Neo4j. Learners must evaluate **operation types, transactions, indexes/query keys, consistency levels, topology, and retries** to determine which records applied, which were rejected, and which remain unknown.

After this lesson, learners will be able to:

- Distinguish **partial execution**, **partial acknowledgment**, **partial visibility**, and **unknown outcomes**.
- Compare MongoDB `bulkWrite`, Redis pipelines and `MULTI/EXEC`, Cassandra batches, Neo4j transactions, and chunked processing.
- Design identity/idempotency keys, **per-item** outcome reports, retry plans, and post-timeout reconciliation.
- Structure import APIs or background jobs to resume mid-batch without creating duplicate side effects.
- Test failures using realistic data, concurrent writers, failovers, and read-your-writes paths.

## 1. "One Batch" Does Not Automatically Mean "One Transaction"

A batch is a **grouping mechanism** for dispatching, processing, or tracking multiple operations. It does not inherently define atomicity.

Suppose a client sends five items identified `E1` through `E5`:

```text
Request import [E1, E2, E3, E4, E5]
             |
             v
          Database
         /    |     \
 E1 OK    E2 OK     E3 rejected
            E4 ?      E5 not sent
             |
             v
       Client timeout
```

From the client side, "batch failed" only tells you a complete unified outcome is missing. Actual per-item states may include:

| Per-Item Status | Meaning | Appropriate Action |
| --- | --- | --- |
| `APPLIED` | Database confirmed the write under selected write semantics | Record outcome; do not repeat side effects |
| `ALREADY_APPLIED` | Operation already exists with matching idempotency key and **equivalent payload** | Return prior outcome; do not create duplicates |
| `REJECTED` | Confirmed validation, conflict, permission, or business-rule error | Do not retry as-is; fix input or notify user |
| `PENDING` | Not yet sent or waiting in a durable queue | Continue per schedule |
| `RETRYABLE_FAILURE` | Technical error safe to retry **because non-dispatch is proven** or op has strong idempotency | Bounded retry; if write effect is uncertain, use `UNKNOWN` |
| `UNKNOWN` | Command may have reached server/committed without enough client proof | Reconcile by operation ID / business key before retrying |

**Key distinction:** `REJECTED` is a valid outcome for an unmet rule; `UNKNOWN` does not mean "unwritten." Never assume an item is `APPLIED` simply because siblings succeeded, nor `FAILED` simply because the batch threw an exception.

### Four Different Forms of "Partial"

1. **Partial execution:** only a subset of commands executed; others never reached the server or were skipped.
2. **Partial acknowledgment:** the server may have executed many commands, yet the client only learned outcomes for some.
3. **Partial visibility:** updates across records or replicas become visible at different times—not necessarily a partial transaction commit.
4. **Partial propagation:** the authoritative source committed, while caches, search indexes, or read models in other stores haven't synced yet.

A store can provide atomic commits **within one transaction** yet still expose partial acknowledgment to the client when failures hit at the commit boundary. When a batch spans multiple transactions/chunks or multiple storage engines, partial success must be designed in from the start.

## 2. Identify Atomicity Boundaries Before Choosing an API

| Store / Operation Type | What Can Be Bundled | Boundary to Remember | Partial Failure Modes to Test |
| --- | --- | --- | --- |
| MongoDB `bulkWrite(ordered=true)` | Multiple inserts/updates/deletes | Stops on first write error in order, yet earlier items may already be committed; **not a transaction by default** | Earlier items persisted, error item and trailing items unexecuted |
| MongoDB `bulkWrite(ordered=false)` | Multiple writes, potentially out of order | Continues processing remaining items after errors; topology/sharding affects execution order | Mix of succeeded items and duplicate-key/validation errors |
| MongoDB multi-document transaction | Multiple writes in supported transactions | Atomic commit within transaction scope, though commit timeout can yield unknown outcome | Uncertain whether transaction committed after lost response |
| Redis pipeline | Multiple commands pipelined to cut round-trips | **Not atomic as a batch**; other clients' commands can interleave | Some commands executed, others errored or lost replies |
| Redis `MULTI/EXEC` | Command queue inside a Redis transaction | Runs without client interleaving; **no rollback** of successful commands when one fails at runtime | `EXEC` returns mixed successes and errors; lost reply after `EXEC` |
| Redis Lua script | Multiple commands within one script/valid slot | Atomic against external interleaving, **no rollback** of prior writes if script errors mid-run | Script reports error while writes before error persisted |
| Cassandra logged batch | Multiple mutations in a batch | Batch log supports eventual application of mutations; **no general ACID isolation**, especially cross-partition | Clients observe partial state mid-apply; timeouts leave ambiguous outcome |
| Cassandra unlogged batch | Multiple mutations | No cross-partition all-or-nothing guarantee | Some mutations apply while others fail |
| Neo4j single transaction | Multiple node/relationship edits in one database | Atomic commit/rollback within transaction; callbacks may retry | Uncertain commit outcome on lost reply |
| Neo4j multi-transaction / chunked | Job split across multiple commits | Prior chunks committed even if a later chunk fails | Job ends partially applied across chunks |

This table summarizes typical capabilities; **server/driver version, topology, and configuration** govern exact guarantees. Never assume transactions span MongoDB, Redis, Cassandra, and Neo4j together merely because each offers local transaction features.

### Three Questions Before Implementing

- **Do all items truly need to succeed together or none at all?** If yes, pick a real transaction boundary; never pick pipelining solely for speed.
- **Can some items finish ahead of others?** If yes, a chunked batch job with checkpoints and per-item outcomes scales far better than oversized transactions.
- **If a response drops, can we determine which items committed?** If not, add business keys, operation IDs, tracking state, or controlled readbacks before growing batch sizes.

## 3. Designing Identifiers, Versions, and Per-Item Results

Every item should carry an **immutable identifier** independent of its array index. An import payload might look like:

```json
{
  "batchId": "import-2026-11-29-01",
  "tenantId": "T-7",
  "items": [
    {"itemId": "E-101", "payloadHash": "sha256:a1...", "amountMinor": 25000},
    {"itemId": "E-102", "payloadHash": "sha256:b2...", "amountMinor": 31000}
  ]
}
```

The hashes above are illustrative strings, not full valid SHA-256 digests. `tenantId` must bind to server-side authentication context rather than trusting unverified client fields.

**Three keys serving distinct purposes:**

| Key | Purpose | Example |
| --- | --- | --- |
| `batchId` | Tracks the overall request, aggregates progress, and supports status polling | `import-2026-11-29-01` |
| `itemId` / business key | Uniquely identifies the target record in the store | `(tenantId, externalEventId)` |
| `operationId` / idempotency key | Identifies **one retried operation intent** | `(tenantId, batchId, itemId, operationType)` |

Never assume the same `itemId` always carries identical payload data. If a retry reuses a key with altered content, report an **idempotency-key conflict** rather than silently skipping or overwriting. Store a canonicalized `payloadHash` per schema and check both hash and version before returning `ALREADY_APPLIED`.

### Explicit Java Result Types

```java
import java.util.List;
import java.util.Objects;

public enum ItemState {
    APPLIED,
    ALREADY_APPLIED,
    REJECTED,
    PENDING,
    RETRYABLE_FAILURE,
    UNKNOWN
}

public record ItemResult(
        String itemId,
        ItemState state,
        String reasonCode,
        Long version
) {
    public ItemResult {
        Objects.requireNonNull(itemId);
        Objects.requireNonNull(state);
        // reasonCode must be a safe code, never a raw exception message with secrets.
    }
}

public record BatchReport(
        String batchId,
        List<ItemResult> items,
        boolean finalResult
) {
    public BatchReport {
        Objects.requireNonNull(batchId);
        items = List.copyOf(items);
    }
}
```

Set `finalResult=false` whenever `PENDING` or `UNKNOWN` items remain; never mark a batch "completed" simply because the HTTP request ended. Tie results to each `itemId` (and tenant), not just aggregate counters like `successCount=600`, `failureCount=400`.

At minimum, a batch report should track **requested, confirmed applied, rejected, unsent/pending, unknown-outcome counts, and observation time**. Subtotals must reconcile to the input set, without mixing indeterminate cases into business rejections.

## 4. MongoDB: `bulkWrite`, Index-Based Errors, and Write Concern

MongoDB Java Driver supports `bulkWrite` with `WriteModel` items like `InsertOneModel`, `UpdateOneModel`, and `DeleteOneModel`. Ordered by default, it supports `ordered(false)` when item ordering does not matter.

Suppose events use a stable `_id` scoped by tenant and event ID to detect duplicate inserts:

```java
import java.util.List;
import java.util.ArrayList;

import com.mongodb.MongoBulkWriteException;
import com.mongodb.MongoException;
import com.mongodb.MongoSocketException;
import com.mongodb.MongoTimeoutException;
import com.mongodb.bulk.BulkWriteError;
import com.mongodb.bulk.BulkWriteResult;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.BulkWriteOptions;
import com.mongodb.client.model.InsertOneModel;
import com.mongodb.client.model.WriteModel;
import org.bson.Document;

public final class MongoImportBatch {
    public record Input(String eventId, String tenantId, String payloadHash) {}

    public record Attempt(
        boolean fullyAcknowledged,
        long reportedInsertCount,
        List<Integer> reportedErrorIndexes,
        boolean reconciliationRequired
    ) {}

    public Attempt tryInsert(
            MongoCollection<Document> events, List<Input> inputs) {
        List<WriteModel<Document>> writes = new ArrayList<>();
        for (Input item : inputs) {
            writes.add(new InsertOneModel<>(new Document()
                .append("_id", item.tenantId() + ":" + item.eventId())
                .append("tenantId", item.tenantId())
                .append("eventId", item.eventId())
                .append("payloadHash", item.payloadHash())));
        }

        try {
            BulkWriteResult result = events.bulkWrite(
                writes, new BulkWriteOptions().ordered(false));
            return new Attempt(
                true, result.getInsertedCount(), List.of(), false);
        } catch (MongoBulkWriteException ex) {
            List<Integer> indexes = ex.getWriteErrors()
                .stream().map(BulkWriteError::getIndex).toList();
            BulkWriteResult partial = ex.getWriteResult();
            long reported = partial == null
                ? -1 : partial.getInsertedCount();

            // Error indexes prove specific failures, not a complete map of
            // every item committed or uncommitted when write concern errors occur.
            return new Attempt(false, reported, indexes, true);
        } catch (MongoSocketException | MongoTimeoutException ex) {
            // Disconnect/timeout during write leaves applied items uncertain.
            return new Attempt(false, -1, List.of(), true);
        } catch (MongoException ex) {
            // Auth, permissions, config, schema, or other faults need distinct handling;
            // never treat every MongoException as an unknown commit.
            throw ex;
        }
    }
}
```

This illustrates **classifying a single attempt**, not a complete ingestion pipeline. `reportedInsertCount` and `reportedErrorIndexes` reflect what the driver reported from the response; they are **insufficient** to guarantee every other item committed safely—especially on write concern errors or disconnects.

#### Ordered vs. Unordered Behavior

- With `ordered(true)`, one write failure halts subsequent writes. **Earlier succeeded writes do not automatically roll back.**
- With `ordered(false)`, the database may continue executing other writes after an error, with no execution-order guarantee. Multiple write errors can return mapped to request indexes.
- `BulkWriteException.getWriteErrors()` exposes write errors reported by the server/driver; **it does not provide a complete ledger of every committed item**.
- When all-or-nothing atomicity is mandatory, evaluate MongoDB multi-document transactions for your cluster version and batch size. Never mistake `bulkWrite` for a transaction.

For duplicate-key inserts: if `_id` collides with an existing event carrying the exact same payload hash, it **may** be a successful replay. If the hash differs, it is a **data conflict**. Never count duplicate keys as successes without verifying payload, tenant, and identity.

#### Recovering After a Failed `bulkWrite`

1. Persist `batchId` and submitted `itemId`s upfront.
2. For explicitly reported errors, classify by index/constraint and identify the corresponding input item.
3. For items **lacking definitive proof**, re-read by `_id` or query operation markers at the source **using suitable read/write concerns**.
4. Compare content/hash/version before classifying as `ALREADY_APPLIED` vs. `RETRYABLE_FAILURE`.
5. Retry only eligible items with limits; never resend the whole batch blindly as fresh inserts.

Reads right after writes may see stale data if routing hits lagging replicas. Align read paths, consistency levels, deadlines, and explicit `UNKNOWN` states. Even a missing read does not conclusively prove an in-flight write won't still commit; enforce server-side idempotency keys and appropriate reconciliation timing.

## 5. Redis: Pipelines Are Not Transactions; `MULTI/EXEC` Does Not Roll Back Runtime Errors

Redis pipelines reduce network round-trips across many keys, such as writing 1,000 cache entries. **A pipeline is a transport batching mechanism**, not an all-or-nothing guarantee.

```text
Client pipeline:
  SET cache:T-7:E-101 value1
  SET cache:T-7:E-102 value2
  SET cache:T-7:E-103 value3
  SET cache:T-7:E-104 value4

Network reset after server processed some commands:
  Client cannot assume all 4 failed.
```

With Lettuce async/pipelined calls, inspect **every individual future/command outcome**; one failed command does not negate its neighbors. When a connection drops mid-reply, incomplete futures never prove commands didn't execute. Re-read keys by namespace/version/idempotency before resending.

### `MULTI/EXEC`: Atomic Against Interleaving, Zero Rollback on Runtime Failures

Example:

```text
MULTI
SET import:{T-7}:state PROCESSING
INCR import:{T-7}:processed
EXEC
```

Queued commands execute on `EXEC` without other clients' commands interleaving. However, if **a command fails at execution time** (e.g., `INCR` on a non-numeric string), earlier/other commands in the block still take effect. Redis does not roll back successful commands inside `MULTI/EXEC`.

Separate **command-queueing errors** (which can abort `EXEC` entirely) from **runtime command errors during `EXEC`**, inspecting per-command replies per Redis rules. Losing the `EXEC` reply also leaves the client uncertain whether the transaction executed.

### Lua Scripts: Atomic Against External Clients, No Undo Log

A Redis Lua script can pre-validate conditions before writing to reduce mid-script failures:

```lua
-- KEYS[1], KEYS[2]: two Redis hashes in the same hash slot on Cluster
-- ARGV[1], ARGV[2]: payloads validated by the application
for i = 1, 2 do
    local t = redis.call("TYPE", KEYS[i]).ok
    if t ~= "none" and t ~= "hash" then
        return -1  -- structural error; nothing written yet
    end
end

redis.call("HSET", KEYS[1], "payload", ARGV[1])
redis.call("HSET", KEYS[2], "payload", ARGV[2])
return 1
```

Pre-checking types avoids type errors in the subsequent writes while only the script runs. Still, if a runtime error occurs **after an earlier write**, Redis **never rolls back** prior writes. Redis Cluster also restricts multi-key scripts to one hash slot; never treat Lua as a cross-shard distributed transaction.

**Beware `INCR`, `LPUSH`, or event publishing:** retrying after a timeout can duplicate side effects. Fixed-value `SET key value` is more retry-friendly when values are constant without external triggers, yet still requires evaluating TTL, versioning, races, and replication recovery.

### When Redis Is Strictly a Cache

With MongoDB as the authoritative store, failing 27 out of 1,000 cache writes can be handled by **invalidating the affected keys and letting cache misses reload from source**, rather than failing the source transaction. Prevent late writers from repopulating stale values after invalidation using versions or tombstones on async update paths.

## 6. Cassandra: Logged Batches, Unlogged Batches, and Indeterminate Timeouts

Cassandra batches group mutations, yet do not replace multi-row relational transactions with general isolation.

| Type | Purpose | Guarantees to Understand |
| --- | --- | --- |
| **Logged batch** | Helps ensure all batch mutations eventually apply per Cassandra semantics even if coordinator fails | Batch log aids recovery; provides no cross-partition read isolation—intermediate state may be visible |
| **Unlogged batch** | Groups mutations, particularly when intentionally targeting one partition | No cross-partition all-or-nothing atomicity |
| **Counter batch** | Groups supported counter mutations | Counters/retries follow special semantics; not idempotent by default |
| **LWT / conditional mutation** | Condition check and update via consensus | Not every logged/unlogged batch gives per-row CAS |

A logged batch fits tying together a small set of related mutations; **never bundle thousands of partitions into one giant batch solely for throughput**. Independent async writes per partition with bounded concurrency usually suit high-volume ingestion better.

Java Driver 4.x example writing two events to the same partition:

```java
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BatchStatement;
import com.datastax.oss.driver.api.core.cql.DefaultBatchType;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

public final class CassandraEventBatch {
    private final CqlSession session;
    private final PreparedStatement insert;

    public CassandraEventBatch(CqlSession session) {
        this.session = session;
        this.insert = session.prepare(
            "INSERT INTO events_by_order " +
            "(tenant_id, order_id, event_id, event_type) VALUES (?, ?, ?, ?)"
        );
    }

    public void writeTwoEvents(
            String tenant, String orderId, UUID firstId, UUID secondId) {
        BatchStatement batch = BatchStatement.builder(DefaultBatchType.LOGGED)
            .addStatement(insert.bind(tenant, orderId, firstId, "CREATED"))
            .addStatement(insert.bind(tenant, orderId, secondId, "VALIDATED"))
            .build();
        session.execute(batch);
    }
}
```

Assumes `events_by_order` keys two distinct rows by event ID within partition `(tenant_id, order_id)` with compatible column types. Using a logged batch here **is illustrative**, not necessarily optimal for every workload. When all mutations share one partition, evaluate logged vs. unlogged vs. separate statements for your Cassandra version and requirements.

#### Logged-Batch Atomicity Does Not Imply Snapshot Reads

Logged batches avoid leaving mutations permanently half-applied under supported failure conditions, yet while a coordinator applies the batch, concurrent readers across partitions/replicas can see partial progress. Never assume `SELECT` on another partition observes both mutations simultaneously.

If `session.execute(batch)` throws a timeout, the client **cannot tell from the exception alone** whether the coordinator persisted the batch log or which replicas applied which mutations. Query back by event ID under appropriate consistency, bearing in mind batch log replay may still be running.

#### Designing Safe Replays

- Give every event a stable `eventId` and queryable table key.
- Replaying fixed-value upserts is safer than increments, though timestamps, TTLs, and differing-payload checks still matter.
- Never place `UPDATE counter = counter + 1` in a retried batch without duplicate protection.
- LWT `IF NOT EXISTS` carries consensus cost and special semantics; reserve it for real invariants rather than every insert.
- For accurate aggregates, recompute from deduplicated source events or verified dedup state—never infer counts from "batch succeeded."

## 7. Neo4j: One Transaction Is Atomic; Multiple Chunks Are Partial

Neo4j supports multi-node and multi-relationship transactions within one database. When **an entire list runs inside one transaction** and rolls back on failure, none of its edits commit. However:

- Commits can succeed while the client loses the response; verify outcomes.
- Huge transactions hold excessive locks, consume memory, and risk timeouts.
- Splitting a job into smaller transactions commits **earlier chunks** even when a later chunk fails.
- Neo4j transactions never encompass Redis, MongoDB, Cassandra, or external emails/payments.

Java Driver example persisting one chunk per transaction using `eventId` as business key:

```java
import java.util.List;
import java.util.Map;

import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import static org.neo4j.driver.Values.parameters;

public final class Neo4jImportChunks {
    private final Driver driver;
    private final String database;

    public Neo4jImportChunks(Driver driver, String database) {
        this.driver = driver;
        this.database = database;
    }

    public void importChunk(List<Map<String, Object>> rows) {
        try (Session session =
                 driver.session(SessionConfig.forDatabase(database))) {
            session.executeWrite(tx -> {
                tx.run(
                    "UNWIND $rows AS row " +
                    "MERGE (e:ImportEvent {tenantId:row.tenantId, eventId:row.eventId}) " +
                    "ON CREATE SET e.payloadHash=row.payloadHash " +
                    "RETURN count(e) AS touched",
                    parameters("rows", rows)
                ).consume();
                return null;
            });
        }
    }
}
```

Each chunk runs as one transaction; the caller iterates chunks and saves checkpoints across the whole job. **Enforce a uniqueness constraint** on `(tenantId, eventId)` to prevent duplicate nodes under concurrent writers. `MERGE` matching an existing node does not prove identical content; compare `payloadHash` and raise conflict if keys match with different payloads. `count(e) AS touched` is not the count of newly created nodes.

Some Neo4j imports use `CALL { ... } IN TRANSACTIONS OF ... ROWS` to commit batches in smaller inner transactions. When an inner transaction fails, earlier committed inner transactions remain; inspect error-handling semantics for your exact Cypher/Neo4j version, and never assume chunked Cypher is all-or-nothing.

### Retried Callbacks and Side Effects

`session.executeWrite(...)` may re-run the transaction function on transient faults. Never send emails, publish to Kafka, or invoke payment gateways **inside the callback** expecting once-only execution. Emit external events through a replayable/idempotent mechanism.

Distinguish chunk errors into:

- **Business:** event already exists with different payload, invalid relationship, missing authorization.
- **Technical:** syntax error, database unavailable, deadlock/transient contention, timeout.
- **Unknown commit:** lost result at commit phase; look up item keys and job state.

## 8. Designing a Resumable Batch Job

Reliable batch jobs persist **durable per-item status**, rather than relying on in-memory process state.

```mermaid
flowchart TD
    A[Receive batchId and item IDs] --> B[Validate, authorize, canonicalize payload]
    B --> C[Persist job and PENDING items in durable store]
    C --> D[Select bounded chunk]
    D --> E[Execute per engine and consistency contract]
    E --> F{Definitive outcome?}
    F -->|Applied| G[Record APPLIED or ALREADY_APPLIED]
    F -->|Rejected| H[Record REJECTED with reason code]
    F -->|Indeterminate| I[Record UNKNOWN and reconcile]
    I --> J{Source state verified?}
    J -->|Yes| G
    J -->|No| K[Bounded retry or escalate for investigation]
    G --> L{More items?}
    H --> L
    K --> L
    L -->|Yes| D
    L -->|No| M[Publish final report and checkpoint]
```

### Job States and Invariants

Model job states such as `RECEIVED → VALIDATED → RUNNING → PARTIAL → COMPLETED` or `NEEDS_ATTENTION`. If unresolved `UNKNOWN` items remain, never report `COMPLETED` merely because the loop finished. `COMPLETED_WITH_REJECTIONS` can be a valid terminal status when some items suffered explicit business rejections.

Preserve these invariants:

1. Each `(tenantId, batchId, itemId)` has at most one job-tracking entry in the tracking store.
2. Retrying the same operation ID never triggers a fresh independent side effect.
3. `APPLIED` is recorded only with valid proof matching the promised consistency level.
4. `UNKNOWN` transitions to `APPLIED`/`REJECTED` only with evidence; never auto-mark failed after a timeout.
5. Terminal items are never re-processed as fresh work when leases/checkpoints expire.
6. Business-rejected items are never retried continuously like network errors.

### Structuring Checkpoints

Workers can claim `N` `PENDING` items under a timed lease, execute them, and update statuses. If a worker crashes mid-chunk, lease expiry lets another worker pick up remaining work; **because execution is at-least-once, idempotency is mandatory**. Leases alone never ensure exactly-once.

When job status and target data live in the **same supported transaction/aggregate**, updating them together simplifies reconciliation. Across separate stores, pair outboxes/events, checkpoints, and reconciliation—never treat a tracking record saying `APPLIED` as sufficient proof before the target store confirms.

## 9. Retries, Backoff, Idempotency, and Recovery Bounds

### "Retry the Failed Part" Works Only When You Know What Failed

A tempting yet dangerous loop:

```text
for every item in request:
    try write(item)
    catch:
        retry(item)
```

If `write(item)` applied and lost its response, `retry(item)` risks duplicates. Instead:

```text
for item in remainingOrUnknown:
    if item.status == UNKNOWN:
        outcome = reconcile(item.id, operationId, payloadHash)
        if outcome is confirmed:
            persistResult(outcome)
            continue
    if retryAllowed(item) and withinDeadlineAndBudget:
        writeUsingStableIdempotencyKey(item)
    else:
        keepPendingOrNeedsAttention(item)
```

This pseudocode expresses responsibilities; `reconcile` must read the authoritative source for the right tenant, version, and consistency policy. Not finding a record while an earlier write is still in flight **does not always permit** inserting another safely; server-side unique keys or operation markers must guard against duplicates.

### Retry Policy by Failure Category

| Scenario | Retry Whole Batch? | Better Handling |
| --- | --- | --- |
| Input fails schema validation | No | Reject specific item, report invalid field |
| Duplicate key with matching payload, confirmed | Unnecessary | Return `ALREADY_APPLIED` |
| Duplicate key with differing payload | No | `REJECTED/CONFLICT`, require data fix |
| Conditional write mismatch | No blind retry | Re-read condition/version and recompute decision |
| Post-write driver timeout | No | `UNKNOWN`, look up operation ID, idempotent retry |
| Throttling/overload proven unsent | Bounded | Backoff + jitter, reduce concurrency |
| Auth/TLS/config mismatch | No continuous retries | Fix configuration, secrets, or permissions |
| Replica/leader failover | Possible post-recovery | Check prior outcome, deadlines, and consistency |
| Read model / cache lagging | Retry/rebuild separately | Preserve source outcome; never re-run business side effects |

**Deadlines and load:** batch size, concurrent chunks, timeouts, attempt caps, and backoff must share one resource budget. Under store overload, immediately retrying thousands of items creates a **retry storm**. Enforce in-flight caps, circuit breakers, jitter, and durable queues for deferred items.

### Idempotent vs. Non-Idempotent Writes

- `INSERT` with stable ID + uniqueness constraint + payload verification approximates per-item "apply once" semantics.
- `SET key constantValue` can be state-idempotent if it won't clobber newer updates; pair with version/CAS under concurrency.
- `INCR`, `LPUSH`, counter updates, fresh UUIDs per retry, or payment gateway calls are **not idempotent by default**.
- `UPDATE ... WHERE version = expectedVersion` guards concurrency, yet post-timeout retries see "version mismatch" even when the first attempt won. Recognize the **same operation ID**.
- Retrying transaction functions is safe only when callbacks contain zero external side effects or guard them independently.

## 10. APIs: Never Return a Single Boolean for 1,000 Outcomes

An import HTTP endpoint can use **asynchronous processing**:

```text
POST /imports
  -> 202 Accepted
     Location: /imports/import-2026-11-29-01
     { "batchId": "...", "state": "RUNNING" }

GET /imports/{batchId}
  -> 200 OK
     {
       "state": "PARTIAL",
       "requested": 1000,
       "applied": 600,
       "alreadyApplied": 20,
       "rejected": 10,
       "pending": 350,
       "unknown": 20
     }

GET /imports/{batchId}/items?state=REJECTED
  -> paginated item IDs and reason codes
```

`202 Accepted` is valid **only once the job is durably persisted and trackable/recoverable**. Never return `202` if work lives solely in one JVM's memory where a crash wipes the batch.

Synchronous batches can return `200` with per-item results and overall status per contract. `207 Multi-Status` is optional if your API adopts WebDAV-style multi-status semantics, though not required for general REST. **Never** return `204 No Content` for a partially failing batch when the client needs item details.

### Per-Item Response Sample

```json
{
  "batchId": "import-2026-11-29-01",
  "final": false,
  "items": [
    {"itemId": "E-101", "state": "APPLIED", "version": 1},
    {"itemId": "E-102", "state": "REJECTED", "reasonCode": "INVALID_CURRENCY"},
    {"itemId": "E-103", "state": "UNKNOWN", "reasonCode": "WRITE_TIMEOUT"}
  ]
}
```

Never leak raw exceptions, queries, URIs, passwords, or sensitive payloads in responses. In multi-tenant systems, batch-status endpoints must enforce authorization on `batchId` and individual items.

### Matching Atomicity to the API Contract

| API Contract | Implementation Approach |
| --- | --- |
| "All items apply or none do" | Real engine-supported transaction covering all writes with rollback; cap batch size |
| "Items are independent; partial success allowed" | Per-item/chunk execution, explicit item report, idempotent retries |
| "Accept job and process progressively" | Durable job state, `202` + status endpoint + checkpoints |
| "Source committed; secondary stores update asynchronously" | Outbox/CDC, idempotent consumers, documented replication lag |
| "Exactness mandatory for finance/inventory" | Stronger transaction/invariant boundary; reconcile every ambiguous result |

## 11. Deletes, Multi-Store Writes, and Non-Rollbackable Side Effects

A realistic flow:

```text
Import order batch
     |
     v
MongoDB source: persist orders and outbox
     |
     +----------> Redis: cache
     +----------> Cassandra: history/feed
     +----------> Neo4j: relationship projection
     |
     v
Payment / notifications (if applicable)
```

Once MongoDB confirms persisted orders, Redis might fail 12 keys, Cassandra might record 8/12 history events, and Neo4j might abort one chunk. **Never "roll back" by deleting already-committed orders without business evaluation.** Cross-store pipelines rely on event IDs, source versions, independent consumer retries, and reconciliation.

### Outbox and Source State

Common pattern:

1. Within an appropriately guaranteed source transaction, write business records and outbox events in the same commit boundary.
2. Publisher delivers outbox events **at least once**; lost ACKs can cause redeliveries.
3. Redis/Cassandra/Neo4j consumers apply events by key/version using processed markers or idempotent updates.
4. When a consumer fails, never replay payments or source commands; retry only that projection step.
5. Monitor error queues, dead letters, replays, and watermark reconciliation.

### Compensation Differs from Rollback

If a batch creates bookings and sends confirmation emails before discovering the last item is invalid, "rolling back" by deleting bookings won't unsend the emails. Design explicit **compensating actions** (cancelling bookings, issuing refunds, sending correction notices) and states like `COMPENSATING/COMPENSATED/NEEDS_MANUAL_REVIEW` when the domain demands them.

Note that soft deletes, TTLs, and purges carry their own retention and replica mechanics; a partially failed bulk delete must verify read models, caches, tombstones, and replica consistency rather than merely counting remaining documents.

## 12. Testing Partial Failures and Post-Recovery State

Reliable tests inject **faults at exact boundaries**, rather than merely asserting an exception occurred:

| Scenario | Fault Injection or Test Data | Oracle to Verify |
| --- | --- | --- |
| MongoDB ordered bulk hits duplicate key at item 3 | Five inserts with duplicate ID at index 3 | Earlier items may persist; trailing items must not be assumed applied |
| MongoDB unordered bulk hits multiple errors | Duplicate keys plus validation errors | Capture error indexes, reconcile every ID, never trust aggregate counts alone |
| Bulk write loses response | Proxy drops response post-request | `UNKNOWN`; retries never duplicate records or events |
| Redis pipeline drops connection mid-stream | Cut network after several commands | Never treat pipeline as an atomic transaction |
| Redis `MULTI/EXEC` hits runtime error | One valid command + one wrong-type command | Valid command may still persist; inspect each reply |
| Redis Lua errors after writing | Script intentionally calls `HSET` then errors on next key | Script never rolls back writes prior to error |
| Cassandra logged batch times out | Drop coordinator/response in test | Never assume all applied or none; reconcile per key |
| Cassandra multi-partition unlogged batch | Inject error mid-mutations | Demonstrates absence of default cross-partition atomicity |
| Cassandra counter retried | Drop response then resend | Exposes counter drift; fix via source/dedup |
| Neo4j single transaction hits constraint | One item violates uniqueness | Rolled-back transaction commits zero items |
| Neo4j multi-chunk job | Chunk 1 commits, chunk 2 errors | Chunk 1 remains committed; resume creates zero duplicates |
| Two workers claim same item | Force lease timeout / concurrent execution | Uniqueness / operation ID preserves invariant |
| Consumer reads out-of-order events | Deliver version 7 after version 8 | Read model/cache never overwrites backward |
| Tenant isolation in batches | Same item ID across two tenants | Zero cross-tenant reads, writes, or leaked results |

### Three Test Verdicts

- **PASS:** sufficient evidence proves every item's state satisfies invariants and consistency contracts.
- **FAIL:** violation proven, e.g., same `operationId` charged twice or a `REJECTED` item persisted in source.
- **INCONCLUSIVE:** outcome unverifiable due to lost response and missing operation IDs, logs, or reliable read paths. Never mark `INCONCLUSIVE` as `PASS` just because no new exception appeared.

Use authorized test databases/clusters with deterministic seed data and clean tenant namespacing. Failovers, partitions, and response drops require realistic topologies; single-node Testcontainers verify driver/mapping logic yet cannot prove leader elections or multi-node replication.

### Metrics and Runbooks

Track `batch_items_requested_total`, `batch_items_applied_total`, `batch_items_rejected_total{reason}`, `batch_items_unknown_total`, retry counts, `PENDING/UNKNOWN` age, reconciliation lag, dead-letter queue size, throughput, P95/P99 latency, pool wait, and failed transactions. Never put `itemId`, `batchId`, or personal data into high-cardinality metric labels; keep them in access-controlled logs/traces.

Minimal runbook:

1. Stop raising concurrency/retries during spreading infrastructure errors.
2. Identify engine, batch mode (`ordered`/`unordered`), transaction boundaries, and active consistency settings.
3. Collect request/item IDs, per-item errors, dispatch/ACK timestamps, source versions, and logs/traces.
4. Reconcile `UNKNOWN` items via reliable source reads; never assume total failure.
5. Separate business rejections from technical faults and plan budgeted retries.
6. Audit read models, caches, and external side effects; repair via controlled replay or compensation.
7. Finalize reports, capture evidence, and monitor drift to catch recurring bugs.

## 13. Case Study: Importing 20,000 Transactions in Java

A Java system must import `20,000` partner transactions. MongoDB is the authoritative source, Redis caches daily summary counters, Cassandra stores event history, and Neo4j tracks customer/product relationships. Each transaction carries `tenantId`, `transactionId`, `amountMinor`, `currency`, and `payloadHash`; partners may resend the entire file if they lose a response.

On the first run:

- MongoDB `bulkWrite(ordered=false)` sends 20 chunks of 1,000 items. One chunk hits duplicate-key errors at several indexes; another times out.
- The Redis consumer incremented counters for several transactions before losing responses; a worker considers retrying `INCR`.
- Cassandra writes history via logged batches for small event groups; one batch times out after dispatch.
- Neo4j commits three chunks, then fails the next chunk on a constraint violation.
- The import API lacks a per-item status endpoint.

**Tasks:**

1. Design `batchId`, `transactionId`, `operationId`, and rules for identical-payload duplicates vs. same-key differing payloads.
2. Explain why neither `MongoBulkWriteException` nor a timeout implies "all 20,000 failed"; write a key-by-key reconciliation procedure.
3. Compare Redis pipelines, `MULTI/EXEC`, and Lua scripts; highlight `INCR` retry hazards.
4. Explain Cassandra logged-batch recovery vs. isolation limits, and outline handling an `UNKNOWN` event.
5. Choose a Neo4j transaction/chunking strategy, uniqueness constraints, and recovery when chunk 4 fails after chunks 1–3 committed.
6. Sketch `POST /imports` and `GET /imports/{batchId}`, defining `202`, per-item results, `UNKNOWN`, and job status.
7. Write at least six test cases covering dropped responses, same-key different-hash duplicates, dual workers, failovers, consumer replays, and post-committed-chunk errors.

**Comparison hints:** Persist durable job state and lock/scope transactions by tenant before processing. Record explicit MongoDB error indexes while re-reading ambiguous items at the source by business key/hash under suitable read consistency. Never retry Redis `INCR` purely on timeout; derive counters from source or process events using idempotency keys/processed sets and reconciliation. Cassandra logged batches provide batch-log recovery without global snapshot isolation; track events by `eventId` and source state. Neo4j chunk transactions roll back failing chunks without undoing committed chunks; resume via `transactionId`/constraints and payload checks. Report `APPLIED`, `ALREADY_APPLIED`, `REJECTED`, `PENDING`, and `UNKNOWN`, keeping technical failures separate from business outcomes and never firing external payment calls inside retryable callbacks.

**Key takeaway:** Partial failures are normal, expected outcomes in multi-record operations—not rare edge cases. Before retrying, know **the transaction boundary, per-item application evidence, and duplicate-write risks**. A batch HTTP call can end long before final item outcomes are settled; combining idempotency, checkpoints, reconciliation, and per-item reporting makes Java NoSQL batch processing safe and operable.
