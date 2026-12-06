# Measuring Errors by Operation Type and Distinguishing Technical Failures from Business Conditions

## 1. Why a Single Aggregate Error Rate Is Insufficient for Operating NoSQL

In the **Operational Observability** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java accesses document, key-value, wide-column, and graph NoSQL models via MongoDB, Redis, Cassandra, and Neo4j. Each datastore has its own access patterns, consistency guarantees, transactions, retry mechanics, and failure semantics. Consequently, a chart showing **"database error rate = 8%"** is not enough to conclude the system is broken.

Suppose an e-commerce application produces these counts in five minutes:

```text
1,000 Redis cache GETs -> 300 key-not-found responses.
200 MongoDB INSERTs -> 10 duplicate keys from replaying the same operation ID.
100 Cassandra LWTs -> 15 [applied]=false because state already changed.
80 Neo4j reads -> 3 timeouts due to connection pool exhaustion.
40 MongoDB transactions -> 2 unknown commit results.
```

If you sum `cache miss`, idempotently handled duplicates, false LWT preconditions, timeouts, and unknown commits and divide by total operations, the metric **mixes fundamentally different phenomena**:

- A **cache miss** can be normal behavior of a caching layer.
- An **idempotent duplicate** may mean the request was already processed successfully earlier.
- **LWT not applied** can be a business conflict, not a Cassandra outage.
- A **connection timeout** is a technical failure that reduces availability.
- An **unknown commit** is an **indeterminate** outcome; you cannot assume success or failure.

Conversely, counting only exceptions can make you miss an abnormal spike in business conditions: 80% of payments declined, 60% of inventory reservations out of stock, or all optimistic-lock updates failing. Those situations are **not necessarily a datastore outage**, yet they may indicate a product incident or application logic bug.

**Core lesson:** Observability must classify **operation type, observed outcome, business meaning, technical failure, retryability, and certainty of persisted state**. Never use a single `success/failure` label across the entire NoSQL stack.

### 1.1. Learning Objectives

After this lesson, learners can:

1. Define an operation taxonomy (`read`/`write`/`delete`/`query`/`transaction`/`cache`/`stream`/`batch`) and non-overlapping outcomes.
2. Distinguish **normal outcomes, rejected business conditions, concurrency conflicts, transient/permanent technical errors, timeouts, and unknown outcomes**.
3. Design **cardinality-controlled metric dimensions** for MongoDB, Redis, Cassandra, and Neo4j.
4. Compute **per-operation error rates**, separating logical commands from driver attempts; understand denominators, time units, and retry amplification.
5. Map driver exception codes/metadata into an **application error taxonomy** without losing diagnostic detail.
6. Use **Micrometer in Java** to record counters, timers/histograms, and track request lifecycles; combine with redacted OpenTelemetry tracing.
7. Design dashboards, PromQL queries, SLIs/SLOs, alerts, and runbooks for failures affecting availability or data correctness.
8. Test MongoDB duplicate/transaction retries, Redis misses/timeouts, Cassandra LWT/consistency, and Neo4j graph conflicts.

### 1.2. Technical Scope and Definitions

Examples target **Java 17+, Spring Boot 3.x/Micrometer 1.x, MongoDB Java Driver, Lettuce/Spring Data Redis, Cassandra Java Driver 4.x, and Neo4j Java Driver 5.x** in compatible version sets. Method names/codes and semantics depend on server/driver versions; verify code samples against your actual BOM before production use.

In this lesson:

- **Logical operation**: a business intent, e.g., "create Order `o-42` with operation ID `op-9`".
- **Attempt**: one call or transaction attempt toward the datastore serving that intent.
- **Outcome**: the final observed/reconciled result at a defined scope, not merely an HTTP status.
- **Business condition**: a domain state such as `NOT_FOUND`, `ALREADY_EXISTS`, `INSUFFICIENT_STOCK`, `VERSION_CONFLICT`.
- **Technical failure**: inability to execute or confirm an action due to infrastructure, driver, timeout, config, resource exhaustion, or execution errors.
- **Unknown outcome**: the Java-side request failed to confirm commit, yet the server may have applied the write.

## 2. A Request Traverses Multiple Outcome Layers

### 2.1. Distinguishing Outcomes at Each Layer

```mermaid
flowchart TD
    A[HTTP request / broker event] --> B[Validate + authorize]
    B --> C[Logical business operation]
    C --> D[Driver attempt 1]
    D --> E{Driver result}
    E -->|Transient error| F[Retry policy]
    F --> G[Driver attempt 2]
    G --> H[Store state / acknowledgement]
    E -->|Valid response| H
    H --> I[Domain interpretation]
    I --> J[Optional reconciliation]
    J --> K[Final logical outcome]
    I --> K
    K --> L[HTTP response / command receipt]
```

A MongoDB `MongoWriteException` or Neo4j `TransientException` occurs at the **driver layer**. A domain result like "Order was already created earlier with the same operation ID" occurs at the **business layer**. HTTP 409 is only **the representation for one specific API**, not a universal rule deciding whether a metric is a technical error or a business rejection.

### 2.2. Observed Outcome Differs from True Database State

```text
T1  Java sends INSERT/UPDATE.
T2  Database applies mutation and may commit.
T3  Network drops the response.
T4  Client raises TimeoutException.
T5  User retries with the same operation ID.
```

At T4, the client knows **no response was received**, but cannot be sure **the mutation did not occur**. If the system records:

```text
operation_outcome="failed_not_applied"
```

then both metrics and business state are guessing wrongly. Record:

```text
attempt_outcome="timeout"
logical_outcome="unknown"
resolution_state="pending"
```

then reconcile via a receipt or conditional read. Do not count `UNKNOWN` as success; nor equate it with a rolled-back write.

### 2.3. Example: One Logical Operation and Three Attempts

```text
operationId=op-42 (logical create Order)
  attempt 1: MongoDB connection error
  attempt 2: retryable transaction conflict
  attempt 3: transaction committed
logical outcome: SUCCESS
```

Appropriate metrics:

```text
logical operations = 1, logical technical failures = 0
driver attempts = 3, driver technical errors = 2
retry attempts after first = 2
logical latency = total elapsed time across all retries
```

Looking only at `attempt error rate = 2/3` falsely concludes 67% of user requests failed. Looking only at `logical success = 100%` misses signals that MongoDB is unstable and latency rose due to retries. **Both perspectives are needed.**

## 3. Outcome Taxonomy: Never Mix Error Types and Business States

### 3.1. A Standardized Application Taxonomy

| Outcome | Meaning | Counts Toward Technical Availability Failure? | Typical Operations |
|---|---|---|---|
| `SUCCESS` | Request fulfilled per contract | No | Read found, insert committed |
| `EXPECTED_ABSENT` | Absence of data is a normal outcome | No | Cache miss, optional lookup |
| `BUSINESS_REJECTED` | Precondition/business rule not met | Not by default | Out of stock, disallowed state |
| `BUSINESS_NOT_FOUND` | Target entity does not exist | Contract-dependent, usually domain result | Order ID does not exist |
| `VERSION_CONFLICT` | CAS/optimistic lock/LWT condition did not match | Not by default | Stale revision, conditional write |
| `IDEMPOTENT_DUPLICATE` | Command already applied earlier; replay validly recognized | No | Duplicate operation ID |
| `TECHNICAL_TRANSIENT` | Technical issue potentially recoverable with safe retry | Yes if it is the final logical outcome | Network, pool wait, leader election |
| `TECHNICAL_PERMANENT` | Technical error not safe to retry with same payload/config | Yes | Invalid schema, permission, unsupported op |
| `UNKNOWN_OUTCOME` | Unknown whether write/commit applied | Tracked in separate SLI; never counted as success | Lost ACK after commit |
| `CANCELLED` | Subscriber/caller canceled before deterministic outcome | Per cancellation source and contract | HTTP disconnect, downstream timeout |

A **business condition** can still be a severe incident. For example, a sudden spike in `VERSION_CONFLICT` can indicate a hot key or broken concurrent writer logic; a surge in `BUSINESS_REJECTED` can result from a buggy validation rule rollout. These **need separate dashboards/alerts**, rather than being forced into the technical error rate.

### 3.2. Business Rejection Is Not Automatically Product "Success"

For instance, "insufficient balance" may be **handled correctly by the system**, yet it does not mean the user's checkout succeeded. Track two distinct SLIs:

- **Technical request availability**: Did the system process the request and return a meaningful contract-compliant result?
- **Business completion rate**: How many checkouts actually reached `PAID`?

Do not swap criteria: a high `INSUFFICIENT_STOCK` rate should not page `"Cassandra unavailable"`, yet it warrants a business alert on inventory or data quality.

### 3.3. Technical Failures Have Subcategories Too

Proposed `failure_kind` from a stable set:

```text
CONNECTIVITY
TIMEOUT
POOL_EXHAUSTED
UNAVAILABLE
THROTTLED
TRANSIENT_TRANSACTION
AUTHENTICATION
AUTHORIZATION_CONFIG
SCHEMA_MAPPING
SERIALIZATION
INVALID_QUERY
RESOURCE_LIMIT
PROTOCOL
UNKNOWN_COMMIT
OTHER
```

Never dump raw exception messages into labels. These labels need **formal definitions, versioning, and mapping rules** so metric dashboards do not shift meanings across teams.

### 3.4. Do Not Classify Solely by Exception Class

A MongoDB "duplicate key" error can carry three meanings:

1. A user tries to create a new User with an email that already exists → **BUSINESS_REJECTED** with reason `EMAIL_ALREADY_EXISTS`.
2. A retried request sends the same operation ID/payload and the matching record already exists → **IDEMPOTENT_DUPLICATE**, able to return the existing success receipt.
3. Two workers unexpectedly generate the same internal ID → **BUG/DATA_INTEGRITY_INCIDENT** requiring an alert.

**Same database error code, different domain semantics.** The classifier must know operation intent, unique constraints, operation ID, payload hash, authoritative state, and verified status; never write `if (code == 11000) return SUCCESS` for every use case.

### 3.5. Basic Decision Flowchart

```mermaid
flowchart TD
    A[Driver completed or returned error] --> B{Response known?}
    B -->|No, write could have committed| C[UNKNOWN_OUTCOME]
    C --> D[Resolve via receipt/business key]
    B -->|Yes| E{Technical execution error?}
    E -->|Yes| F{Retryable and safe?}
    F -->|Yes| G[Bounded retry]
    F -->|No| H[TECHNICAL_*]
    E -->|No| I{Business precondition satisfied?}
    I -->|Yes| J[SUCCESS / EXPECTED_ABSENT]
    I -->|No| K[BUSINESS_REJECTED / CONFLICT]
    G --> A
```

**Key point:** Retryability has two independent factors: **the error appears transient** and **the operation can be replayed safely**. A Redis `INCR` can fail due to a technical timeout, yet blind retry still multiplies side effects.

## 4. Measuring by Operation Type: Defining a Stable Vocabulary

### 4.1. Why Must You Know the Operation Type?

A Redis `GET` typically has a high cache miss rate and very short latency. A MongoDB `withTransaction` has higher latency and harder-to-classify commit errors. A Neo4j variable-length traversal can be far heavier than a point lookup. Mixing them all into one histogram strips percentiles and error rates of meaning.

### 4.2. Suggested Operation Taxonomy

| `operation` | Intent | MongoDB/Redis/Cassandra/Neo4j Examples |
|---|---|---|
| `point_read` | Read by explicit key | MongoDB `findOne`, Redis `GET`, CQL select by PK, Neo4j indexed `MATCH` |
| `range_read` | Read range/page | MongoDB range cursor, Cassandra clustering range |
| `search_query` | Complex filter/sort/traversal | MongoDB aggregation, Neo4j graph traversal |
| `insert_create` | Create only if absent | Insert, Redis `SET NX`, CQL `INSERT IF NOT EXISTS`, Cypher `CREATE`/`MERGE` per contract |
| `upsert_replace` | Write snapshot with stable ID | MongoDB `replaceOne`, Redis `SET`, CQL UPSERT semantics |
| `partial_update` | Modify subset of fields | MongoDB `$set`, CQL `UPDATE`, Cypher `SET` |
| `conditional_write` | Write only if version/precondition matches | MongoDB CAS, Redis script, Cassandra LWT, Neo4j revision guard |
| `delete` | Delete entity/key/relationship | `deleteOne`, Redis `DEL`, CQL `DELETE`, Cypher `DELETE` |
| `batch_write` | Multiple items/commands in one request | MongoDB `bulkWrite`, Cassandra batch, Redis pipeline |
| `transaction` | Unit of work with commit/rollback | MongoDB transaction, Neo4j transaction |
| `cache_lookup` | Cache read that may miss | Redis `GET`/`MGET` |
| `cache_invalidate` | Delete/invalidate cached entry | Redis `DEL`/`UNLINK` |
| `stream_consume` | Read events/cursor | MongoDB Change Streams, Redis Streams, CDC consumer |
| `checkpoint_ack` | Acknowledge progress | Redis `XACK`, Kafka offset, CDC resume token store |

Do not label an atomic single-document MongoDB `insertOne` as `transaction` and assume multi-document transaction lifecycles. Likewise, do not treat a Redis pipeline or Cassandra batch as an ACID transaction equivalent to MongoDB/Neo4j.

### 4.3. Operation Names Must Be Code-Defined

Separate:

- **operation**: finite vocabulary, e.g., `point_read`.
- **template**: stable query/business path, e.g., `ORDER_BY_ID_V2`.
- **store**: `mongodb`, `redis`, `cassandra`, `neo4j`.
- **component**: `orders-api`, `outbox-projector`.

Never set `operation="GET /orders/o-42"`, `operation="MATCH (u:User {id:'u-42'})..."`, or `operation="redisKey:user:u-42"`: every ID or query would spawn a new time series.

### 4.4. Reading Zero Records: Expected or Abnormal?

| Context | DB Result | Reasonable Outcome |
|---|---|---|
| Redis cache lookup | Null/empty | `EXPECTED_ABSENT`, increment cache miss |
| Optional Customer lookup | Empty | `EXPECTED_ABSENT` |
| GET Order by ID in API | Empty | `BUSINESS_NOT_FOUND`, possibly HTTP 404 |
| Update Order that must exist | Matched=0 | `BUSINESS_NOT_FOUND` or `VERSION_CONFLICT` after verification |
| Cassandra SELECT by PK | Row absent | Domain result, not a database error by default |
| Neo4j finding relationship to delete | No relationship | Idempotent success or not-found per contract |

**Never use `rowsReturned=0` alone as the condition to count technical failures.** Zero can be valid and should be represented separately to monitor data/read-model quality.

## 5. Metric Model: Logical Operations and Driver Attempts

### 5.1. Distinct Metric Groups

| Proposed Metric | Unit | When Recorded | Purpose |
|---|---|---|---|
| `nosql.logical.operations` | logical commands | Once when a command/subscription completes or gets terminal classification | User-visible/error-budget view |
| `nosql.driver.attempts` | attempts | Each driver call or transaction attempt | Retry amplification and infrastructure |
| `nosql.logical.duration` | seconds | From start of logical command to terminal outcome | Latency including retries/backoff |
| `nosql.driver.duration` | seconds | Duration of a single driver attempt | Infrastructure/store latency |
| `nosql.retries` | retries | Once per retry after initial attempt when actually retried | Retry amplification |
| `nosql.unknown.pending` | operations | Gauge of unreconciled operations | Data correctness risk |
| `nosql.inflight` | operations | Gauge of active commands/attempts by type | Capacity |
| `nosql.batch.items` | items | Each succeeded/failed item inside a batch | Avoid hiding partial failures |
| `nosql.cache.events` | lookups | Hits/misses/invalidations | Cache efficiency |
| `nosql.business.conditions` | conditions | When domain preconditions are not met | Business/domain diagnosis |

Metric names are **illustrative conventions**, not built-in metrics provided by every library. SDKs/auto-instrumentation may already export similar metrics under different names; inventory them before creating duplicates.

### 5.2. Define the Denominator Before Building Dashboards

Technical failure rate over **logical operations**:

\[
R_{\mathrm{logical,tech}} =
\frac{N_{\mathrm{technical\_terminal}}}{
N_{\mathrm{eligible\_logical\_operations}}}.
\]

Technical error rate over **driver attempts**:

\[
R_{\mathrm{attempt,tech}} =
\frac{N_{\mathrm{failed\_driver\_attempts}}}{
N_{\mathrm{driver\_attempts}}}.
\]

These two quantities answer different questions and **must not be summed or compared directly** when denominators differ. The denominator must specify which classes are included: are caller-initiated cancellations excluded? Are pre-DB validation rejections included? Are unknown commits counted as separate failures? Document this in the metric contract so all dashboards compute consistently.

### 5.3. Worked Calculation Example

In 5 minutes, an API has:

```text
Logical operations: 1,000
  900 SUCCESS
   60 BUSINESS_REJECTED
   20 BUSINESS_NOT_FOUND (per API contract)
   10 TECHNICAL_TRANSIENT terminal
    5 TECHNICAL_PERMANENT terminal
    5 UNKNOWN_OUTCOME

Driver attempts: 1,180
  1,090 successful responses (including business conflicts)
     90 technical failed attempts
```

If the availability denominator is **1,000 logical commands** and technical failures comprise the 15 terminal technical failures:

\[
R_{\mathrm{logical,tech}}=15/1000=1.5\%.
\]

Separate unknown-outcome rate:

\[
R_{\mathrm{unknown}}=5/1000=0.5\%.
\]

Attempt error rate:

\[
R_{\mathrm{attempt,tech}}=90/1180\approx7.63\%.
\]

Users still receive many valid responses as retries mask infrastructure errors. Yet **never report 98.5% availability while hiding 0.5% unknown outcomes**: an unconfirmed write must be treated as a distinct risk or bad event in the SLO when the contract demands deterministic results.

### 5.4. Do Not Count Every Row as One Logical Operation

A batch writing 1,000 rows with 999 successes and one mapping error should record:

```text
1 batch logical request (partial failure)
1,000 item outcomes
999 item successes
1 item failure
```

Relying solely on request-level exceptions can miss item failures. Conversely, counting 1,000 items as 1,000 user requests distorts user-visible availability. Measure **batch-level and item-level** separately; for Cassandra batches, Redis pipelining, and Mongo bulk operations, differing semantics and atomicity must be reflected.

### 5.5. Cancellation Is a Separate Outcome

A client closing an HTTP connection before the database responds can deliver `CANCEL` to Reactor. Recording `SUCCESS` immediately simply because the database later executed the write hides unknown user-visible outcomes. Recording every cancellation as a technical failure triggers false alarms when users intentionally cancel streams or reports. Distinguish:

- Caller-initiated cancellation.
- Application timeout/cancellation from a deadline.
- Driver/network cancellation/error.
- Confirmed vs. unconfirmed commit after cancellation.

Not every system can distinguish cancellation causes with certainty; when information is missing, keep `CANCELLED`/`UNKNOWN` and track separately without guessing.

## 6. MongoDB: Duplicate Keys, Matching Counts, and Transaction Errors

### 6.1. One Error API, Three Different Meanings

In MongoDB, the Java Driver can return:

- Exceptions when network, cluster, server, permissions, or schema issues occur.
- `UpdateResult` with `getMatchedCount()==0`.
- `DeleteResult` with `getDeletedCount()==0`.
- Successful `InsertOneResult`, or a duplicate key error when a unique index is violated.
- Change Stream cursor closed/errored or invalidated resume token.
- Error labels on certain transaction/retryable-write errors.

Do not collapse all of these into `mongo_error_total`.

| Operation | Driver/Result | Possible Business Interpretation | Suggested Metric |
|---|---|---|---|
| Find by ID | `null` | Not-found often valid | `BUSINESS_NOT_FOUND` or `EXPECTED_ABSENT` |
| Insert unique Order ID | Error code 11000 | Duplicate operation, uniqueness conflict, or bug | Classify after comparing receipt |
| Conditional update | `matchedCount=0` | Not-found or revision conflict | `VERSION_CONFLICT` after verification |
| Delete | `deletedCount=0` | Already absent or wrong ID | Per idempotency contract |
| Transaction commit | Unknown commit result label | May have committed | `UNKNOWN_OUTCOME` + resolution |
| Transaction callback | Transient transaction error label | May safely retry transaction per contract | Attempt error, retry budget |
| Unauthorized operation | Auth/permission failure | Misconfiguration or security policy | `TECHNICAL_PERMANENT`/security |
| MongoDB unavailable | Selection timeout/network | Infrastructure unavailable | `TECHNICAL_TRANSIENT` |

### 6.2. Duplicate Key Code 11000 Does Not Automatically Mean HTTP 409

Suppose `orders` has a unique index `(tenantId, operationId)`. When `insertOne` hits a duplicate key:

1. Read the receipt/Order with the same business key.
2. Compare the request payload hash or required fields.
3. If the same logical command already committed → `IDEMPOTENT_DUPLICATE`, return stable receipt.
4. If the same key carries a different payload → `BUSINESS_REJECTED` with `IDEMPOTENCY_KEY_REUSED`.
5. If the duplicate hits a different unique index like `emailNormalized` → classify separately.
6. If state cannot be read because the database is unavailable → do not guess the outcome; record `UNKNOWN_OUTCOME` or technical failure per evidence.

MongoDB error codes and exception details help identify which constraint fired, yet **do not carry the full business intent**.

### 6.3. Conditional Update: `matchedCount=0` Is a Signal, Not Yet a Conclusion

Example:

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

UpdateResult updateOrderStatus(
        MongoCollection<Document> orders,
        String tenantId,
        String orderId,
        long expectedRevision,
        String newStatus) {
    return orders.updateOne(
        Filters.and(
            Filters.eq("tenantId", tenantId),
            Filters.eq("orderId", orderId),
            Filters.eq("revision", expectedRevision)),
        Updates.combine(
            Updates.set("status", newStatus),
            Updates.inc("revision", 1)));
}
```

When `matchedCount=0`:

- The Order may not exist yet.
- The Order may have been deleted.
- The Order may exist with a newer revision.
- The request may use an unauthorized tenant.

Therefore, do not increment a `mongodb_unavailable_total` counter. If distinguishing is needed, perform a lookup/receipt check under proper authorization and consistency policy, noting that an extra lookup can also race; the business API should return a consistent conflict/not-found per contract.

### 6.4. Modified Count Differs from Matched Count

For an update setting a field to **its existing value**, MongoDB may return `matchedCount=1`, `modifiedCount=0`. That can be a valid idempotent no-op, not a write failure. If incrementing a revision counter via `$inc`, behavior differs. Metrics need **operation intent**, rather than merely checking `modifiedCount==0`.

### 6.5. Transaction Retry Labels and Unknown Commits

MongoDB transaction errors can carry labels such as:

- `TransientTransactionError`: allows the application/driver to consider retrying the **transaction body** per contract.
- `UnknownTransactionCommitResult`: commit outcome is uncertain; handle commit retry/resolution per driver guidance, **without blindly re-running all business side effects**.

Labels apply only per relevant error/API/version; never use a label check to bypass validation or uniqueness errors. A retried transaction callback can run multiple times; never let the callback send emails, call payment gateways, or increment Redis counters without idempotency.

Metrics should distinguish:

```text
mongo_transaction_attempt_total{outcome="transient_error"}
mongo_transaction_attempt_total{outcome="commit_unknown"}
mongo_transaction_logical_total{outcome="success"}
mongo_transaction_resolution_total{result="confirmed_committed"}
mongo_transaction_resolution_total{result="still_unknown"}
```

These are illustrative names, **not driver-emitted labels**. Count `commit_unknown` even if resolution later confirms commit, so operational quality remains visible.

### 6.6. Cursors and Change Streams Have Distinct Outcomes

A MongoDB `watch()` subscription can run for hours. Do not wrap its entire lifetime in a standard logical request timer and report infinite p99s. Measure:

- Per-event processing duration.
- Cursor uptime and reconnect counts.
- Resume errors/invalid tokens.
- Source-to-sink lag, oldest token age.
- Progress/checkpoint failures.

A Change Stream receiving no events for a minute **is not an error** if the source had no writes. Distinguish a healthy idle source from a stuck feed (source has commits while checkpoints stop advancing).

### 6.7. Do Not Treat Write Concern/Consistency as Arbitrary Labels

MongoDB write concern, read concern, transaction options, and topology shape the meaning of ACKs and visibility. If a `consistency_policy` dimension is needed, pick a small code-configured enum like `standard`/`strong_write`/`analytics`, rather than raw connection strings or free-form options as metric tags.

## 7. Redis: Cache Misses, TTL, Conditional Commands, and Infrastructure Errors

### 7.1. Redis `GET` Null Is a Cache Miss, Not a Redis Error

Suppose Java reads:

```java
String value = redis.get("cache:product:t-7:p-42");
```

If the result is `null`, it could be because:

- The key was never cached.
- The TTL expired.
- The key was invalidated.
- The cache evicted it under policy.
- The key is missing due to a bug or tenant mismatch.

At the Redis command layer, **`GET` returning nil is a valid response**, not an exception. At the business layer, a high miss rate can signal an ineffective cache, cache stampede, or incident; therefore keep a **separate cache hit/miss SLI** instead of folding misses into technical errors.

### 7.2. Cache Misses and Redis Unavailability Need Different Fallbacks

```text
Cache MISS:
  Redis GET -> nil
  -> load MongoDB source
  -> optionally SET Redis
  -> return Product

Redis unavailable:
  Redis GET -> timeout / connection refused
  -> classify TECHNICAL_TRANSIENT for Redis attempt
  -> use source fallback if contract permits
  -> track degraded mode, not a normal MISS
```

If fallback to MongoDB succeeds, the logical Product read can be `SUCCESS`, while the Redis attempt records a technical error. Both metrics are needed; reporting only HTTP success renders Redis outages invisible until MongoDB collapses under load.

### 7.3. `SET NX` Returning False Is a Conditional Outcome

```java
Boolean acquired = redis.setnx("lease:order:o-42", "worker-1");
```

`false` means the key already exists per command semantics. It can indicate:

- Another worker holds the lease (normal contention).
- Duplicate work was already processed.
- Business concurrency conflict.

Do not mark `TECHNICAL_PERMANENT` just because a `Boolean` is `false`. For actual leases, use atomic `SET NX EX/PX` (via the appropriate API) to bind TTL atomically, and remember leases **are not distributed fencing**. A timeout after `SET NX` can still leave an unknown outcome.

### 7.4. Is `DEL 0` an Idempotent No-Op or Not-Found?

`DEL key` returns the count of removed keys. When `0`:

| Use Case | Contract |
|---|---|
| Best-effort cache invalidation | Idempotent success even if key was already absent |
| Mandatory release of an owner-token lease | `DEL` is insufficient; use a compare-and-delete script |
| Deleting a session that must exist | May be a business not-found worth evaluating |
| System-wide privacy deletion | Redis `DEL 0` does not prove other stores deleted data |

Similarly, `HGET` missing a field can be a cache miss or data contract violation. Primitive command results do not carry domain intent.

### 7.5. Redis-Specific Errors

| Group | Examples | Suggested Classification |
|---|---|---|
| Connectivity | Connection refused/reset, TLS failure | Technical transient/config depending on root cause |
| Timeout | Command unacknowledged | Technical attempt timeout; writes may be unknown |
| Pool/queue | Client command queue/pool saturated | Resource/throttling |
| ACL | `NOPERM` / `NOAUTH` equivalents | Security/config technical failure |
| Wrong data type | `WRONGTYPE` | Schema/application contract violation |
| Script execution | Lua runtime/unknown command/unsupported feature | Technical permanent or bug |
| Cluster routing | Redirect/failover/topology config | Transient/config per driver behavior |
| Cache nil/empty | Valid Redis response | `EXPECTED_ABSENT` |
| Lock/guard false | Conditional non-applied | Business/contended outcome |

**Never retry every `RedisCommandExecutionException` infinitely.** An invalid command, ACL denial, or script bug will not heal after backoff; retry storms only worsen incidents.

### 7.6. Redis Streams Require Item/Consumer-Group Metrics

With `XREADGROUP` and `XACK`:

- An empty batch can mean **no new events**, not a failure.
- An event applied but unacknowledged via `XACK` can be reclaimed and redelivered.
- Rising `XPENDING` signals consumer lag/stuck processing, not driver error count.
- Successful `XAUTOCLAIM` can reflect normal failover recovery, yet should still be counted.
- `XACK=0` can mean the entry is not in the pending group, was already acked, or indicates a workflow bug; do not lump into network errors.

Metrics should include `pending_count`, `oldest_pending_age`, `apply_error_total`, `redelivery_count`, `checkpoint/ack_error_total`, and **source-to-sink lag**. Stream trimming that drops unconsumed payloads is a **continuity gap**, distinct from a transient error.

### 7.7. Separating Cache Hit Ratio from Availability

\[
\mathrm{cacheHitRatio} =
\frac{\mathrm{hits}}{\mathrm{hits}+\mathrm{misses}}.
\]

Exclude Redis command errors from `misses`; otherwise a Redis outage makes cache efficiency look poor on a dashboard without firing an availability alert. Also track `cache lookup attempts`, `transport errors`, `fallback reads`, and `source load amplification`.

## 8. Cassandra: Consistency, Timeouts, LWT, and Batch Outcomes

### 8.1. Cassandra `SELECT` Returning Zero Rows Is a Domain Result

`CqlSession.execute(boundStatement)` may return an empty `ResultSet`. For a primary-key lookup, that normally means "entity absent", not Cassandra unavailable.

However, when the application requires reading **immediately after writing**, inspect consistency level, topology, clocks, replica availability, and the read contract. "Row not visible yet" may stem from read-model/consistency policy rather than the source document not existing.

### 8.2. LWT `[applied]=false` Is Not a Server Failure

Cassandra Lightweight Transactions support conditional writes, e.g.:

```cql
INSERT INTO order_receipts (
    tenant_id, operation_id, order_id, status
) VALUES (?, ?, ?, ?)
IF NOT EXISTS;
```

Java Driver 4.x usage:

```java
import com.datastax.oss.driver.api.core.cql.ResultSet;

ResultSet rs = session.execute(prepared.bind(
    tenantId, operationId, orderId, "CREATED"));

boolean applied = rs.wasApplied();
if (!applied) {
    // Read/reconcile receipt and business intent;
    // do not assume database unavailable.
}
```

`wasApplied()==false` may mean the record already exists or the precondition failed. For the same event ID/payload, the application can classify it as an idempotent replay; for a different payload, it is a conflict. **Driver success does not mean the business condition applied**, yet **a business conflict is not a technical outage**.

### 8.3. ReadTimeout, WriteTimeout, and Unavailable Differ

| Situation | Operational Meaning | Action |
|---|---|---|
| Read timeout | Not enough responses met requirements within timeout | Retry per request/consistency, inspect coordinator/replicas |
| Write timeout | Required write acknowledgment not confirmed | Outcome may have applied on some replicas; require idempotency/reconciliation |
| Unavailable/insufficient replicas | Cannot meet CL/availability | Alert availability/topology, evaluate degradation policy |
| Driver client timeout | Client received no result within deadline | Verify whether request was sent; may be unknown |
| LWT not applied | Conditional state mismatch | Business conflict/replay |
| Invalid CQL/schema error | Invalid query/DDL/config | Technical permanent/deployment issue |
| Hot partition/resource throttling | Latency/timeouts/throttling climb | Investigate key distribution/limits |

Exception class names and metadata vary by driver/version. Assign `failure_kind` from **typed exceptions, server error codes, statement metadata, and idempotency**, never by regexes on exception messages.

### 8.4. Consistency Level Is Part of the SLI Contract

A `LOCAL_QUORUM` operation and a `ONE` operation have different availability, latency, and visibility guarantees; do not merge them into one workload if the SLI requires strict consistency. You can group by **service policy** such as `critical_write` or `analytics_read` instead of tagging raw per-request consistency values that might vary.

Never "fix" write timeout rates by lowering consistency level without analyzing data invariants and SLAs; a greener dashboard can hide stale reads and broken business guarantees.

### 8.5. Cassandra Batches Need Their Own Metric Space

A CQL batch does not share multi-row transaction semantics with MongoDB. For logged/unlogged batches, partition layout, write behavior, and failures follow Cassandra's contract. Never assume a batch ACK means projections across all four stores committed.

Measure:

- Batch requests, rows/mutations per batch.
- Batch sizes (bytes), p95/p99, timeouts.
- LWT contention, coordinator/partition hot spots.
- Unknown write outcomes and reconciliation.
- Retry attempts, idempotency classification, and DLQs where needed.

### 8.6. Do Not Lumps Cassandra CDC and Paging Errors Together

`CqlSession` is long-lived; async page fetches can fail on page 3 after the caller already processed pages 1–2. Counting logical stream/page operations requires tracking progress and partial consumption rather than defaulting the whole query to `"0 records applied"`. CDC pipelines also carry `cdc_raw` disk pressure, connector lag, schema incompatibility, and history loss: those are **continuity correctness metrics**, not just CQL request errors.

## 9. Neo4j: Graph Absence, Constraint Conflicts, and Transaction Retries

### 9.1. Missing Node/Relationship Is Usually Not a Technical Error

A Cypher query:

```cypher
MATCH (o:Order {tenantId:$tenantId, orderId:$orderId})
RETURN o
```

returns 0 records if no matching node exists. The application may treat that as domain not-found. However, if the query reads a graph projection fed from MongoDB, "edge missing yet" may simply be **projection lag**, not that the authoritative Order does not exist.

Measure separately:

- Graph query technical failures.
- Graph lookup not-found rate.
- Source-to-graph revision lag.
- Missing/orphan relationships in reconciliation.

### 9.2. `MERGE` Succeeds Without Creating Anything New

```cypher
MATCH (u:User {tenantId:$tenant,uid:$userId})
MATCH (o:Order {tenantId:$tenant,orderId:$orderId})
MERGE (u)-[:PLACED]->(o)
```

If the pattern already exists, `MERGE` matches rather than creating. That can be an **idempotent success**. If either anchor node is missing, the query creates no relationship and throws no technical exception; the service must verify the business outcome per contract.

Never infer from summary counter `relationshipsCreated=0` that the operation failed. The edge may already exist or the anchor may be missing; verify with domain checks/receipts.

### 9.3. Constraint Violations Have Multiple Meanings

Neo4j uniqueness/key constraints raise client/constraint errors on duplicates. Distinguish:

- Idempotent replay with the same business key.
- Two distinct entities contending on the same unique value.
- An application bug producing an inconsistent graph.

Do not treat every constraint exception as a transient technical failure; retrying the exact same query unchanged will fail permanently.

### 9.4. Transient Database Errors and Managed Transaction Retries

The Neo4j Java Driver classifies transient vs. client errors, and managed transaction APIs can retry appropriately per contract. Issues like leader failover, connection loss, or lock contention require observing:

- Attempt counts and retry reasons.
- Transaction duration including retries.
- Concurrent managed transaction counts.
- Pool wait times, server query latency.
- Unknown commit outcomes after network failures.

If the transaction callback has side effects outside Neo4j (Redis `INCR`, sending emails), retries can duplicate them. **Never let post-retry success metrics hide duplicated business effects.**

### 9.5. Graph Traversals Can Fail SLOs Without Throwing Exceptions

A traversal from a supernode can return valid data yet run too slowly or return too many records. Track `visited/result counts` where appropriate metadata exists, p95/p99, page sizes, query timeouts, graph fan-out, and active sessions. A "zero exception" dashboard does not prove queries are healthy.

### 9.6. Sessions/Transactions and Read-After-Write

The Neo4j Driver provides transaction/bookmark/session semantics to manage causal consistency under supported conditions. Do not turn a stale/empty read from a read replica into `"Order not found"` if the application promises read-your-writes. Likewise, never promote an async graph projection to authoritative source of truth for strict payment/authorization decisions.

## 10. Multi-Store Synchronization: When the Source Succeeds but Projections Lag

### 10.1. One Logical Business Command Spawns Multiple Technical Attempts

Example:

```text
Client -> OrderService
   -> MongoDB transaction: Order + Outbox committed
   -> Outbox relay
        -> Redis cache invalidation
        -> Cassandra audit append
        -> Neo4j User-Order edge
        -> Search index upsert
```

The MongoDB commit is the authoritative checkpoint, while Redis/Cassandra/Neo4j/search are read models or audit consumers updated asynchronously per contract. If Neo4j suffers a 15-second outage:

- `CreateOrder` can still be **SUCCESS** at the source.
- Neo4j sink attempts record **TECHNICAL_TRANSIENT** and backlog grows.
- The graph projection is **STALE/NOT_YET_APPLIED**—not `"Order rolled back"`.
- If a business API needs the graph immediately for authorization, use an authoritative read/revalidation strategy or synchronous workflow where appropriate.

Do not merge a MongoDB success and a temporary Neo4j failure into a single `"Order creation failed"` exception once the source already committed.

### 10.2. Measuring Lag by Revision and by Time

Measures:

- **Source revision**: latest version of the aggregate in the authoritative store.
- **Applied revision**: version committed by the sink.
- **Revision lag**: gap between the two versions when revisions increase monotonically for the same aggregate.
- **Event age/processing lag**: time from source commit to sink apply.
- **Backlog age/count**: events received but still pending.
- **Continuity gap**: event/source position no longer replayable due to log retention/trimming.

Never assume *revision lag 3* always equals 3 seconds. Never treat a client-supplied *event timestamp* as the exact server clock; control clock skew and timestamp semantics.

### 10.3. Data Divergence Does Not Always Throw Exceptions

A Java projector:

```java
// ANTI-PATTERN: a stale snapshot can overwrite a newer revision.
searchClient.index(staleDocument);
```

can receive HTTP 200/driver ACK while corrupting the projection. Thus **technical success** does not automatically mean **data correctness success**. Reconciliation is needed:

```text
source Order revision 22
Redis cached revision 21
Neo4j projected revision 20
Cassandra audit has event IDs 20, 21, 22
```

These states expose lag/wrong projections even when every client call succeeds.

### 10.4. Additional Correctness Indicators

| Metric | Definition | Alert When |
|---|---|---|
| `projection_lag_seconds` | Time from source event to sink apply | Exceeds SLO across multiple windows |
| `projection_stale_entities` | Sampled/checked entities whose target revision is stale | Rises above verified threshold |
| `projection_missing_entities` | Present in source yet missing in sink past lag window | Reconciliation mismatch exceeds bound |
| `projection_tombstone_conflicts` | Late event attempting to resurrect a deleted entity | Sudden spike |
| `outbox_oldest_unpublished_age` | Age of oldest unrelayed outbox event | Exceeds recovery budget |
| `cdc_continuity_gap_total` | Unable to resume due to missing history | Any occurrence on critical production paths |
| `dlq_pending_age` | Age of oldest event awaiting manual/automated repair | Exceeds SLA |

**Metric cardinality reminder:** never export every `aggregateId` as a Prometheus label. Measure counts/ages by bounded component/store/queue; keep specific event IDs in sampled/redacted logs/traces or durable records.

### 10.5. Workflows with Multiple Authoritative Sources

If payments live in a payment provider and inventory lives in Cassandra, no single MongoDB transaction protects the whole workflow. Use a saga/state machine/compensation where each step tracks outcomes:

```text
ORDER_CREATED
STOCK_RESERVED | STOCK_REJECTED | STOCK_UNKNOWN
PAYMENT_CAPTURED | PAYMENT_REJECTED | PAYMENT_UNKNOWN
ORDER_CONFIRMED | ORDER_COMPENSATING | ORDER_RECONCILING
```

These states track **workflow/domain progress**, not just `nosql_operation_error_total`. Measure stuck sagas, average age, attempts per step, compensation failures, and incidents requiring manual intervention.

## 11. Designing Metric Dimensions: Rich Enough to Diagnose Without Blowing Up Cardinality

### 11.1. Proposed Metric Schema

A bounded tag set:

```text
store       = mongodb | redis | cassandra | neo4j
component   = orders_api | order_projector | audit_writer
operation   = point_read | insert_create | conditional_write |
              delete | cache_lookup | transaction | stream_consume
template    = ORDER_BY_ID_V2 | ORDER_CREATE_V1 | ...
outcome     = success | expected_absent | business_rejected |
              business_not_found | version_conflict |
              idempotent_duplicate | technical_transient |
              technical_permanent | unknown_outcome | cancelled
failure_kind= none | timeout | connectivity | unavailable |
              throttled | pool_exhausted | schema_mapping |
              invalid_query | unknown_commit | other
```

Not every metric needs every label. More dimensions multiply series by the **Cartesian product** of label cardinalities: `4 stores × 15 operations × 10 outcomes × 12 failure kinds × 30 templates × 5 components` can create tens of thousands of series, including meaningless combinations.

### 11.2. Forbidden Unbounded-Cardinality Tags

Never use:

```text
tenantId
userId
orderId
sessionId
operationId
requestId
redisKey
rawCypher
rawCql
mongodbFilterJson
exceptionMessage
connectionUriWithPassword
free-form query text
```

in metric labels. Each unique value spawns a new time series, driving RAM/storage/query costs and risking PII/secret exposure. **Trace IDs or operation IDs** belong in quota-limited, redacted tracing/logging, not Prometheus labelsets.

### 11.3. The "Label Registry" Principle

Every team should maintain a registry:

| Dimension | Owner | Value Set |
|---|---|---|
| `store` | Platform | 4 fixed types/groups |
| `operation` | Persistence layer | Fixed enum |
| `template` | Repository owner | Reviewed query template names |
| `outcome` | Domain+platform | Versioned enum and definitions |
| `failure_kind` | SRE/platform | Enum mapped from driver metadata |
| `component` | Deployment | Stable service/module name |

If a template is renamed, migrate/dual-query dashboards or version it; do not rename labels on every refactor or graphs lose historical continuity.

### 11.4. Use Exemplars/Tracing Instead of Per-ID Metrics

When timeouts spike, you need to see which requests were affected. Combine:

- Aggregate metrics by operation/template.
- Trace sampling/exemplars where supported by the backend.
- Structured logs with correlation IDs and appropriate hashing/redaction.
- Durable incident records for unknown operations requiring reconciliation.

Never inflate cardinality just to "click from chart to request"; use proper observability backends and separate access controls.

### 11.5. Separating Counters, Gauges, and Histograms

| Type | Use For | Pitfall |
|---|---|---|
| **Counter** | Total operations, attempts, retries, failures, condition events | Resets on process restart; use `rate`/`increase` |
| **Gauge** | In-flight, pool pending, DLQ size, unknown pending | State lost on instance death; aggregate carefully |
| **Timer/Histogram** | Operation/attempt latencies, batch sizes, event ages | Percentiles cannot be summed/averaged across instances |
| **DistributionSummary** | Count/bytes per batch, result sizes | Bucket/label cost; never put raw values in tags |

In Prometheus, use histogram buckets aligned with latency SLOs when aggregating p95/p99 across instances. **Client-side local percentiles cannot be combined** by averaging Pod p95s.

## 12. Micrometer in Java: Recording One Logical Outcome Exactly Once

### 12.1. Design Interfaces Before Writing Metrics

Java 17+ example:

```java
enum StoreKind {
    MONGODB, REDIS, CASSANDRA, NEO4J
}

enum OperationKind {
    POINT_READ, CONDITIONAL_WRITE, INSERT_CREATE,
    DELETE, CACHE_LOOKUP, TRANSACTION, STREAM_CONSUME
}

enum OperationOutcome {
    SUCCESS,
    EXPECTED_ABSENT,
    BUSINESS_REJECTED,
    BUSINESS_NOT_FOUND,
    VERSION_CONFLICT,
    IDEMPOTENT_DUPLICATE,
    TECHNICAL_TRANSIENT,
    TECHNICAL_PERMANENT,
    UNKNOWN_OUTCOME,
    CANCELLED
}

enum FailureKind {
    NONE, TIMEOUT, CONNECTIVITY, UNAVAILABLE,
    THROTTLED, POOL_EXHAUSTED, SCHEMA_MAPPING,
    INVALID_QUERY, AUTHENTICATION, AUTHORIZATION_CONFIG,
    TRANSIENT_TRANSACTION, UNKNOWN_COMMIT, OTHER
}
```

These enums illustrate an **application-owned** taxonomy. Across multi-service architectures, share the schema/contract so different services do not redefine `"failure"` incompatibly.

### 12.2. Separating Outcomes from Exceptions

```java
record OperationAssessment(
    OperationOutcome outcome,
    FailureKind failureKind
) {
    static OperationAssessment success() {
        return new OperationAssessment(
            OperationOutcome.SUCCESS, FailureKind.NONE);
    }

    static OperationAssessment notFound() {
        return new OperationAssessment(
            OperationOutcome.BUSINESS_NOT_FOUND,
            FailureKind.NONE);
    }

    static OperationAssessment timeout() {
        return new OperationAssessment(
            OperationOutcome.TECHNICAL_TRANSIENT,
            FailureKind.TIMEOUT);
    }
}
```

A `BusinessResult` can return cleanly from the driver yet be assessed as `BUSINESS_REJECTED`; a connectivity exception produces `TECHNICAL_TRANSIENT`. **Business results must be explicit**, rather than forcing every non-success outcome into an exception.

### 12.3. Simple Synchronous Instrumenter

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.function.Supplier;

final class NoSqlOperationMetrics {
    private final MeterRegistry registry;

    NoSqlOperationMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    void record(
            StoreKind store,
            OperationKind operation,
            String queryTemplate,
            OperationAssessment assessment,
            long elapsedNanos) {

        String storeTag = store.name().toLowerCase(java.util.Locale.ROOT);
        String opTag = operation.name().toLowerCase(java.util.Locale.ROOT);
        String outcomeTag = assessment.outcome().name()
            .toLowerCase(java.util.Locale.ROOT);
        String failureTag = assessment.failureKind().name()
            .toLowerCase(java.util.Locale.ROOT);

        Counter.builder("nosql.logical.operations")
            .tag("store", storeTag)
            .tag("operation", opTag)
            .tag("template", queryTemplate)
            .tag("outcome", outcomeTag)
            .tag("failure_kind", failureTag)
            .register(registry)
            .increment();

        Timer.builder("nosql.logical.duration")
            .tag("store", storeTag)
            .tag("operation", opTag)
            .tag("template", queryTemplate)
            .tag("outcome", outcomeTag)
            .register(registry)
            .record(elapsedNanos, java.util.concurrent.TimeUnit.NANOSECONDS);
    }
}
```

**Safety condition:** `queryTemplate` must be an **ID from an allowlist/config/code**, never a dynamic query string. `MeterRegistry` caches meters by name/tags; never pass unbounded tag values. In production, you can optimize meter lookups, apply common tags/filters, and standardize histogram buckets; this snippet prioritizes clarity.

### 12.4. Measuring at the Logical Command Boundary, Not Only Inside the Repository

```java
record FindOrderResult(boolean found, String orderId) {}

FindOrderResult findOrderInstrumented(
        String tenantId, String orderId) {
    long started = System.nanoTime();
    OperationAssessment assessment = null;

    try {
        FindOrderResult result = doReadOrder(tenantId, orderId);
        assessment = result.found()
            ? OperationAssessment.success()
            : OperationAssessment.notFound();
        return result;
    } catch (Exception failure) {
        assessment = classifyTechnicalOrUnknown(failure);
        throw failure;
    } finally {
        if (assessment != null) {
            metrics.record(
                StoreKind.MONGODB,
                OperationKind.POINT_READ,
                "ORDER_BY_ID_V2",
                assessment,
                System.nanoTime() - started);
        }
    }
}
```

`doReadOrder`, `classifyTechnicalOrUnknown`, and the `metrics` field are application-provided abstractions. This highlights: **record the classified logical outcome once**, including when returning not-found; always rethrow exceptions so callers never have errors swallowed. A real classifier must account for operation semantics and exception/context; read and write timeouts cannot all be classified identically.

### 12.5. Use a Monotonic Clock for Durations

`System.nanoTime()` is suited for elapsed durations rather than `System.currentTimeMillis()`, since wall clocks can jump under NTP adjustments. To compute event lag from timestamps across two systems, manage clock skew and reliable time sources; never compare `nanoTime` values across two separate processes directly.

### 12.6. Never Count Logical Success Before Transaction Commit

In a MongoDB/Neo4j transaction, an `insert` may emit an early result before the overall transaction commits. Placing an instrumenter beneath `repository.save()` can record `SUCCESS` even if commit later fails. Place logical outcome metrics at **the confirmed commit/rollback/resolution boundary**, using separate driver-attempt metrics for individual subqueries.

### 12.7. When a Business Condition Is Not an Exception

For example, `tryReserveStock()` returns:

```java
sealed interface ReserveStockResult {
    record Reserved(String reservationId)
        implements ReserveStockResult {}
    record InsufficientStock(long available)
        implements ReserveStockResult {}
    record RevisionConflict(long observedRevision)
        implements ReserveStockResult {}
}
```

The service layer maps:

```text
Reserved             -> SUCCESS
InsufficientStock    -> BUSINESS_REJECTED (reason=INSUFFICIENT_STOCK)
RevisionConflict     -> VERSION_CONFLICT
```

Do not use exceptions for routine expected conditions. Likewise, never attach `available` or `observedRevision` as metric tags—they have huge cardinality.

## 13. Error Classification Layer: From Driver Metadata to Actionable Meaning

### 13.1. A Single Classifier Should Not Handle Every Store via String Matching

Anti-pattern:

```java
// ANTI-PATTERN: message text varies by locale/driver/version.
if (error.getMessage().contains("timeout")) {
    return OperationOutcome.TECHNICAL_TRANSIENT;
}
if (error.getMessage().contains("duplicate")) {
    return OperationOutcome.SUCCESS;
}
```

Messages change, wrap inside other exceptions, or embed user data/secrets. Instead:

- Inspect **typed exceptions** and driver/server error codes.
- For MongoDB, check error labels and duplicate key codes alongside operation/constraint context.
- For Redis, separate connectivity/timeouts, command execution/ACL/`WRONGTYPE`.
- For Cassandra, check timeouts/unavailable/conditional results, consistency policy, and statement idempotence.
- For Neo4j, check error classifications/codes and transaction state.
- Combine with **operation intent** and domain receipts, not exceptions alone.

### 13.2. Classifier Inputs Need Context

```java
record OperationContext(
    StoreKind store,
    OperationKind operation,
    String templateId,
    boolean mutationMayHaveBeenSent,
    boolean idempotentCommand
) {}

interface OperationErrorClassifier {
    OperationAssessment classify(
        OperationContext context, Throwable failure);
}
```

Keep business/tenant IDs out of metric tags, yet the classifier may need them **in memory for reconciliation**. `mutationMayHaveBeenSent` is not always known with certainty; lacking proof, never default it to `false`. On a write timeout, the outcome may be unknown even when an idempotent command permits safe retries.

### 13.3. Low-Level MongoDB Mapper Example

```java
import com.mongodb.MongoException;

OperationAssessment classifyMongoLowLevel(
        OperationContext ctx, Throwable failure) {
    Throwable root = unwrap(failure);
    if (root instanceof MongoException mongo) {
        if (mongo.hasErrorLabel("UnknownTransactionCommitResult")) {
            return new OperationAssessment(
                OperationOutcome.UNKNOWN_OUTCOME,
                FailureKind.UNKNOWN_COMMIT);
        }
        if (mongo.hasErrorLabel("TransientTransactionError")) {
            return new OperationAssessment(
                OperationOutcome.TECHNICAL_TRANSIENT,
                FailureKind.TRANSIENT_TRANSACTION);
        }
        if (mongo.getCode() == 11000) {
            // NOT YET known whether this is a valid replay or violation!
            // Leave final classification to the domain-level resolver.
            return new OperationAssessment(
                OperationOutcome.BUSINESS_REJECTED,
                FailureKind.NONE);
        }
    }
    return genericTechnicalAssessment(ctx, root);
}
```

`unwrap` and `genericTechnicalAssessment` are application-implemented helpers. The aim is to use typed metadata when present, while **not hardcoding every duplicate to business rejected** here; the snippet returns a *provisional assessment*, and the domain layer must inspect the unique constraint/receipt to classify definitively as `IDEMPOTENT_DUPLICATE`, `BUSINESS_REJECTED`, or a data integrity incident.

A stronger production mapping returns `LowLevelErrorCategory.DUPLICATE_KEY` and lets the domain resolver determine the final outcome. If resolution fails because the database is unavailable, the logical outcome must not default to business failure.

### 13.4. Classifying Nested/Wrapped Errors

Spring data-access abstractions wrap driver exceptions in `DataAccessException`, Reactor errors, or `CompletionStage` wrappers; do not blindly unwrap to "the deepest root cause" if intermediate wrappers carry key metadata (transaction labels, SQL/CQL state, retry-after headers). Build a per-adapter extractor that:

1. Recognizes direct typed exceptions.
2. Inspects Spring/driver wrappers.
3. Preserves metadata helpful for debugging.
4. Guards against infinite cause cycles.
5. Falls back to `OTHER` when uncertain, **without fabricating a business classification**.

### 13.5. Unknown Outcomes Must Have a Resolution State Machine

```text
UNKNOWN
  -> RESOLVING
      -> CONFIRMED_COMMITTED
      -> CONFIRMED_NOT_APPLIED
      -> CONFLICTED / NEEDS_MANUAL_RECONCILIATION
      -> STILL_UNKNOWN
```

The application can query the idempotency receipt by operation ID, unique business key, and payload hash. This is **not simply reading a cache or potentially stale read replica**. If a receipt is absent on one read, it does not prove the write never occurred under replication lag or an in-flight transaction. Enforce deadlines, retry policies, and authoritative reads.

Metrics:

```text
unknown_detected_total
unknown_resolution_total{result="confirmed_committed|..."}
unknown_pending
unknown_oldest_age_seconds
```

Do not merely log a warning and move on: unconfirmed payments or orders may require an operational recovery workflow.

### 13.6. Classifications Can Update After Reconciliation

A logical operation initially recorded as `UNKNOWN_OUTCOME` may later be confirmed committed. Never **decrement an already-incremented counter** to rewrite history; counters are monotonic. Use:

- Counter `initial_outcome_unknown_total` upon detection.
- Counter `resolution_total{result=confirmed_committed}` upon resolution.
- Gauge `unknown_pending` for the active backlog.
- A durable receipt/state machine as the source of truth for final state.

Incrementing a `"logical outcome success"` metric a second time can **double-count the same logical operation**. If reporting final business outcomes, use a receipt ledger or dedicated transition metrics with clear update semantics and window attribution.

## 14. Reactor Instrumentation: Do Not Record Success Before the Stream Completes

### 14.1. Cold Publishers Can Be Subscribed Multiple Times

In Reactor:

```java
Mono<OrderReceipt> write = orderService.create(command);
```

is typically **a Publisher**, not an already-executed operation. If two callers call `subscribe()` on the same cold Publisher, it can trigger two attempts or two logical invocations depending on structure. Define metric scopes cleanly:

- One subscription corresponds to **one observed invocation** at the service boundary.
- A logical business command should carry a stable **operation ID** across retries/replays.
- Internal retries must not increment logical operation metrics per attempt.

If you need to count **unique logical commands by operation ID** across process restarts, in-memory Pod Prometheus counters are insufficient; use a durable receipt/ledger for deduplication and export aggregate counts from an appropriate source.

### 14.2. Illustrative Reactor Observer

```java
import java.util.function.Function;
import java.util.function.Supplier;
import java.util.concurrent.atomic.AtomicReference;
import reactor.core.publisher.Mono;

final class ReactiveMetricsObserver {
    private final NoSqlOperationMetrics metrics;

    ReactiveMetricsObserver(NoSqlOperationMetrics metrics) {
        this.metrics = metrics;
    }

    <T> Mono<T> observe(
            StoreKind store,
            OperationKind operation,
            String template,
            Supplier<Mono<T>> source,
            Function<T, OperationAssessment> classifyValue,
            Function<Throwable, OperationAssessment> classifyError,
            OperationAssessment emptyOutcome) {

        return Mono.defer(() -> {
            final long started = System.nanoTime();
            AtomicReference<OperationAssessment> assessment =
                new AtomicReference<>(new OperationAssessment(
                    OperationOutcome.UNKNOWN_OUTCOME,
                    FailureKind.OTHER));

            return source.get()
                .doOnSuccess(value -> assessment.set(
                    value == null
                        ? emptyOutcome
                        : classifyValue.apply(value)))
                .doOnError(error -> assessment.set(
                    classifyError.apply(error)))
                .doOnCancel(() -> assessment.set(
                    new OperationAssessment(
                        OperationOutcome.CANCELLED,
                        FailureKind.NONE)))
                .doFinally(signal -> metrics.record(
                    store, operation, template,
                    assessment.get(),
                    System.nanoTime() - started));
        });
    }
}
```

**Pattern limitations:**

- This observer targets a single **`Mono` terminal result**; long-lived `Flux` streams need different semantics.
- `Mono<Void>` completes with `null`, so callers must pass `emptyOutcome=SUCCESS` when empty completion means success; optional lookups can pass `EXPECTED_ABSENT`.
- `doOnError` classification must not throw exceptions; guard at real boundaries with try-catch fallbacks.
- `doOnCancel` records **client-observed cancellation**, not proof that a write rolled back; reconcile if a mutation may have been dispatched.
- Metrics are side effects that will not execute on `SIGKILL`; durable receipts remain the source of truth for exactly-once business outcomes.
- `doFinally` runs once per subscription at this operator, yet retry/`flatMap` placement governs how many subscriptions are observed. Test to rule out double counting.

### 14.3. Place Retries Inside the Logical Observer

```java
Mono<OrderReceipt> logical =
    Mono.defer(() -> mongoWriter.oneAttempt(command))
        .retryWhen(safeRetryPolicy);

return observer.observe(
    StoreKind.MONGODB,
    OperationKind.TRANSACTION,
    "CREATE_ORDER_V1",
    () -> logical,
    receipt -> OperationAssessment.success(),
    error -> classifier.classify(ctx, error),
    new OperationAssessment(
        OperationOutcome.UNKNOWN_OUTCOME,
        FailureKind.OTHER));
```

`mongoWriter`, `safeRetryPolicy`, and `classifier` are app-defined dependencies; the snippet shows layering. `safeRetryPolicy` **must retry only cases where the whole transaction/command is replay-safe**; if `oneAttempt` committed and lost only the ACK, reconcile before retrying the entire transaction. A `retryWhen` operator does not automatically resolve `UnknownTransactionCommitResult`.

### 14.4. Record Attempt Metrics at a Lower Layer

```text
Logical observer wraps:
  [ Retry policy wraps:
      [ Driver attempt observer wraps:
          MongoClient/Redis/CqlSession/Neo4j Driver operation ]]]
```

When retries occur:

- The attempt observer records error/success per call.
- The retry counter increments upon retry decisions.
- The logical observer records **one terminal outcome**.

If framework auto-instrumentation already tracks driver attempts, do not wrap every operation again under the same metric name and double-count. Compare exact scopes: SQL/NoSQL client spans and application logical command spans serve different roles.

### 14.5. Never Use `doOnNext` as a Commit Signal

For reactive MongoDB/Neo4j transactions:

```java
return repository.save(order)
    .doOnNext(saved -> recordLogicalSuccess()) // ANTI-PATTERN.
    .as(transactionalOperator::transactional);
```

`saved` can emit before the transaction commit completes. Place the logical observer **outside** the transactional publisher, which completes only after the transaction boundary resolves per contract; still reconcile unknown commit results. Never treat an emitted item as `"business effect durable"` if commit can still fail.

### 14.6. Avoid Hiding Errors with `onErrorResume(Mono.empty())`

```java
return redis.opsForValue().get(key)
    .onErrorResume(error -> Mono.empty());
```

This turns a Redis timeout into a **cache miss** unless separate metrics and policies exist. Deliberate fallback is fine, provided you:

1. Record the Redis attempt technical failure.
2. Distinguish fallback from natural cache misses.
3. Call the authoritative source if required.
4. Record the logical read outcome after reading the source.
5. Alert on Redis outages when fallback volume climbs.

Placing `onErrorResume` ahead of Redis instrumentation hides errors completely from dashboards.

### 14.7. Stream Consumers Differ from Request/Response APIs

For Change Streams, Redis Streams, or Kafka CDC, measure:

- One **event apply attempt** per event.
- One **event final effect** after idempotency/revision guards.
- ACK/checkpoint successes and failures.
- Current pending/in-flight/lag.

Do not use `"stream Flux completed"` as a success metric: an infinite tailing stream may never complete until shutdown. `take(10)` or consumer cancellation does not mean 10 events were checkpointed.

## 15. Tracing/OpenTelemetry: Finding Root Causes Without Data Leaks

### 15.1. A Trace from Request to NoSQL

```mermaid
flowchart TD
    A[HTTP POST /orders] --> B[OrderService.create]
    B --> C[MongoDB transaction span]
    C --> D[MongoDB insert Order]
    C --> E[MongoDB insert Outbox]
    B --> F[Business outcome / receipt]
    E --> G[Outbox event]
    G --> H[CDC / broker consumer]
    H --> I[Neo4j apply span]
    H --> J[Redis invalidate span]
    H --> K[Cassandra audit span]
```

Traces diagnose **which request was slow, which call retried, and which connection pool congested**, whereas aggregate metrics detect trends and SLOs. Do not expect a single HTTP request span to stay open across hours of CDC delivery; for background workers, use **trace links or correlation event IDs** per framework capabilities and sampling policies.

### 15.2. Tracing Attributes Should Be Bounded

Suggested attributes:

```text
db.system.name = mongodb
db.operation.name = update
app.query_template = ORDER_UPDATE_CAS_V2
app.outcome = version_conflict
app.failure_kind = none
app.retry_attempt = 2
app.component = orders_api
```

OpenTelemetry semantic convention names evolve across versions; use official attributes matching your instrumentation alongside standardized internal app attributes. **Never record raw queries with bound PII, Redis keys, Mongo documents, user emails, credentials, or arbitrary operation IDs** into spans; any event/correlation identifiers must pass redaction, sampling, and access controls.

### 15.3. Metrics, Logs, and Traces Answer Different Questions

| Tool | Primary Question | Example |
|---|---|---|
| Metrics | How many errors, since when, is an SLO breached? | 3% timeouts on MongoDB transactions |
| Trace | Which call where made the request slow or fail? | Attempt 2 waited 800 ms on Neo4j pool |
| Structured logs | Specific error and classification decision? | Operation `op-42` is unknown and awaiting resolution |
| Durable business ledger | Did the effect actually commit? | Receipt by operation ID and revision |

Metrics and traces do not replace a **durable source of truth**. When investigating suspected duplicate payments/orders, inspect authoritative records and idempotency receipts rather than relying solely on a `"request completed"` log line.

### 15.4. Sampling Can Miss Rare Errors

Tracing may sample 1% of requests to save cost; a rare unknown commit error might **have no full trace**. Therefore, counters and ledgers must record every critical outcome per contract (independent of trace sampling). For severe errors, consider tail-based sampling or event-driven diagnostics while guarding PII and capacity.

### 15.5. Linking Retry Attempts in a Trace

A trace should show:

```text
logical_command CREATE_ORDER
  attempt=1: transient connection error
  backoff=100ms
  attempt=2: write committed, ACK lost
  resolution: receipt found
  logical outcome: confirmed success
```

A single flat span `"CREATE_ORDER success 900ms"` hides retry amplification. Conversely, turning every attempt into an isolated root trace loses the link to the logical command. Instrumentation needs **parent/child structure or properly correlated links**, without attaching `operationId` as a metric label.

## 16. Prometheus/Grafana Dashboards: Operations, Outcomes, and Latency

### 16.1. A Minimal Dashboard Cannot Show Only HTTP Status

For each `store + operation + template`:

1. Logical operation throughput (ops/s).
2. Logical technical failure rate.
3. Business reject/not-found/conflict rates.
4. Unknown outcome counts and pending age.
5. Driver attempt error rate and retry amplification.
6. Logical latency p50/p95/p99.
7. Driver latency p95/p99 and pool active/pending.
8. Consumer backlogs/lag/reconciliation.
9. Resource saturation (CPU, disk, memory, connections).
10. Annotations for recent deployments and configuration changes.

For MongoDB transactions, add commits/aborts, write conflicts, and oplog/replica health. For Redis, add hits/misses, pools/queues, and evictions. For Cassandra, add per-CL timeouts/unavailable, hot partitions, and LWT contention. For Neo4j, add pool wait, active transactions, and graph query fan-out.

### 16.2. Verify Prometheus Naming Generated by Micrometer

A Micrometer `Counter` named `nosql.logical.operations` typically exports to Prometheus as:

```text
nosql_logical_operations_total{
  store="mongodb",
  operation="transaction",
  template="CREATE_ORDER_V1",
  outcome="technical_transient",
  failure_kind="timeout"
}
```

Timer `nosql.logical.duration` typically exports `_seconds_count`, `_seconds_sum`, and—**when histogram buckets are enabled**—`_seconds_bucket`. Exact naming and export behavior vary across Micrometer Registry versions and exporters; **inspect `/actuator/prometheus` directly** rather than copying queries blindly.

Histograms can be enabled via Spring Boot metrics distribution settings or `Timer.builder(...).publishPercentileHistogram()`. Pick buckets aligned with latency SLOs while keeping series costs bounded.

### 16.3. Calculating Terminal Technical Failure Rate

Illustrative PromQL grouped by store and operation:

```promql
sum by (store, operation) (
  rate(nosql_logical_operations_total{
    outcome=~"technical_transient|technical_permanent"
  }[5m])
)
/
clamp_min(
  sum by (store, operation) (
    rate(nosql_logical_operations_total[5m])
  ),
  1e-9
)
```

This represents **logical terminal technical failure rate** when each logical subscription is counted once. `UNKNOWN_OUTCOME` should be displayed separately and may count as a bad event per the application's SLO. If the counter also captures pre-DB validation steps, adjust the metric/denominator accordingly.

### 16.4. Business Conflict Rate

```promql
sum by (store, operation) (
  rate(nosql_logical_operations_total{
    outcome="version_conflict"
  }[5m])
)
/
clamp_min(
  sum by (store, operation) (
    rate(nosql_logical_operations_total[5m])
  ),
  1e-9
)
```

Do not merge this into availability failures; display it in a side-by-side panel against baselines and seasonality. A spike in optimistic-locking conflicts after a rollout can reveal a hotspot or race condition even when technical errors stay low.

### 16.5. Unknown Outcomes

```promql
sum by (store, operation) (
  increase(nosql_logical_operations_total{
    outcome="unknown_outcome"
  }[10m])
)
```

This panel shows **newly detected unknowns over ten minutes**, not currently unresolved pending items. Add a gauge like `nosql_unknown_pending` backed by the durable resolution queue; for errors affecting money or inventory, pending age can matter more than total count.

### 16.6. p95 Latency Using Histograms

When Prometheus has histogram buckets:

```promql
histogram_quantile(
  0.95,
  sum by (le, store, operation) (
    rate(nosql_logical_duration_seconds_bucket[5m])
  )
)
```

Aggregate histograms sharing matching bucket schemas and units before estimating quantiles. Never average per-instance p95 values. For templates with vastly different latencies, query by `template` or split panels; mixing point reads and graph traversals into one p95 makes the chart meaningless.

### 16.7. Retry Amplification Ratio

When `nosql_driver_attempts_total` and `nosql_logical_operations_total` cover the same workload:

```promql
sum by (store, operation) (
  rate(nosql_driver_attempts_total[5m])
)
/
clamp_min(
  sum by (store, operation) (
    rate(nosql_logical_operations_total[5m])
  ),
  1e-9
)
```

A ratio near `1.0` suggests one driver attempt per logical command; `1.4` can indicate retry amplification. **Interpret it this way only when one logical operation normally maps to one driver attempt of that type.** A legitimate transaction executing three CQL/Mongo calls yields a ratio above 1 even with zero retries. For multi-subcommand workflows, instrument **attempts per retryable unit** or measure `retries per command` separately.

### 16.8. Cache Hit Ratio

```promql
sum(rate(nosql_cache_events_total{result="hit"}[5m]))
/
clamp_min(
  sum(rate(nosql_cache_events_total{result=~"hit|miss"}[5m])),
  1e-9
)
```

Exclude technical error responses from the hit/miss denominator, while plotting **Redis command failure rate and fallback reads** next to it. If caching was intentionally disabled, a 0 hit ratio is not automatically an outage.

### 16.9. Low-Traffic Distortion

At three requests per minute, a single error yields a 33% error rate; alerting immediately on `>1%` creates noise. Robust alerts add:

- Minimum event counts within the window.
- Multi-window error budget burn rates.
- Sustained duration (`for`) clauses and severity tiers.
- Operation criticality rather than one threshold for every service.

However, **unknown payment commits** can justify immediate alerting even on a single event; never apply a minimum traffic gate that hides severe data-correctness failures.

## 17. SLIs, SLOs, and Alerting: Setting Targets by Contract

### 17.1. Every SLI Must Specify Exact Numerator and Denominator

Example for `CREATE_ORDER`:

```text
Eligible logical requests:
  Valid authenticated commands accepted for processing.

Good outcomes:
  Confirmed committed, or verified idempotent replay.

Bad outcomes:
  Terminal technical errors, unknown commits exceeding resolution deadline.

Excluded/separate:
  Valid rule-based business rejections, invalid requests,
  policy-compliant user-initiated cancellations.
```

Never drop user pain points out of an SLO just to make charts look prettier. If the API SLO promises a deterministic result within three seconds, an unknown commit still unresolved past that deadline **is not a good event**, even if the database later confirms it committed.

### 17.2. Availability and Correctness Are Not Synonymous

| SLO | Example Good Event | Example Bad Event |
|---|---|---|
| Read technical availability | Returns found/not-found per contract within deadline | Database unavailable/timeout without fallback |
| Write acknowledged availability | Confirmed outcome within deadline | Unresolved timeout/unknown |
| Data correctness | Projection revision accurate, no deleted entity resurrection | Stale overwrite, missing events |
| Cache service health | Cache hits/misses handled normally | Redis outage when cache is a critical dependency |
| Business fulfillment | Order confirmed/fulfilled on deadline | Stuck saga, policy-rejected payment |
| CDC continuity | No missing events within replay window | Expired token/trimmed stream losing history |

A system with 99.99% HTTP 200 yet 0.5% duplicate Orders is still a major incident; maintain dedicated correctness/idempotency SLOs.

### 17.3. Severity Tiers Based on Impact

| Signal | Suggested Severity | Action |
|---|---|---|
| Single cache miss | Do not alert | Hit/miss metric |
| Cache miss ratio jumps after deploy | Warning/troubleshooting | Inspect TTL/evictions/key format |
| Technical error rate rises on critical write | Page if breaching SLO burn policy | Inspect DB health/retries |
| Backlogged unknown payment/order commits | Page or ticket per criticality | Reconcile receipts/ledger |
| Neo4j projection lags a few seconds inside SLA | Do not page | Dashboard |
| CDC continuity gap drops events | Page / data correctness incident | Stop/rebuild/reconcile |
| Cassandra LWT conflict rate spikes | Warning or page per business impact | Investigate hot partition/logic |
| High p99 MongoDB/Neo4j pool wait | Warning/page when impacting SLO | Admission control/scale/queries |
| Schema mapping errors after release | Page for critical paths | Roll back/fix migration/DLQ |
| Redis ACL denied on new service | Security/config alert | Fix least-privilege permissions, never blindly grant admin |

Severity is not derived from error class alone; weigh business criticality, traffic volume, baseline, blast radius, retry recovery, and deadlines.

### 17.4. Multi-Window Burn Rates

A 99.9% SLO permits an error budget of roughly 0.1% over the compliance window. **Burn rate** measures how fast the error budget is being consumed relative to the sustainable pace. Alerting across dual short/long windows cuts noise—such as 5m + 1h for rapid burn and 30m + 6h for sustained burn—with thresholds calculated from real SLOs, business constraints, and traffic.

Never copy-paste a "standard SRE number" onto every NoSQL operation. A best-effort cache differs fundamentally from a payment commit or security revocation.

### 17.5. Alerts Must Be Actionable

An effective alert includes:

```text
Title: High logical technical failure on CREATE_ORDER
Store: mongodb
Operation: transaction
Template: CREATE_ORDER_V1
Window: 5m (and sustained window)
Observed: 3.2% terminal technical failures
Expected: below 0.5% (example policy)
Related: attempts, retry rate, pool, topology
Runbook: /runbooks/order-mongodb-transaction
```

The runbook URL here is **illustrative**, not an existing file. Never fire an alert containing only an exception message or a raw MongoDB query holding customer data.

### 17.6. Preventing "Metrics Masking"

Patterns that accidentally turn dashboards falsely green:

```text
Redis GET timeout -> onErrorResume(Mono.empty()) -> counted as cache miss.
Mongo transaction commit uncertain -> classified as success immediately.
Neo4j write conflict -> catch Exception -> ignored.
Cassandra LWT [applied]=false -> counted as write success.
CDC mapping error -> ack event without DLQ.
```

Defenses:

- Always instrument driver attempts **before fallbacks**.
- Verify logical terminal outcomes against business receipts.
- Never swallow mandatory exceptions.
- Track fallbacks, degraded modes, and unknowns explicitly.
- Run fault-injection tests proving metrics do not misclassify when operators are rearranged.

## 18. Combining Timeouts, Retries, and Saturation to Find Root Causes

### 18.1. A Timeout Is Not a Root Cause

Timeouts can result from:

- Long pool connection waits.
- Server CPU/disk saturation.
- Hot keys/partitions/supernodes.
- Query plans missing indexes.
- Network retransmissions/TLS/DNS.
- Retry storms creating secondary load.
- Transactions holding locks too long.
- Blocked application event loops.

Finding root causes requires **correlating multiple metrics**, not merely bumping timeouts from 2 seconds to 20 seconds. Raising timeouts temporarily hides errors while growing in-flight counts and draining pools faster.

### 18.2. Positive Feedback Loop Causing Outages

```mermaid
flowchart TD
    A[Database latency rises] --> B[Client timeouts]
    B --> C[Retries increase]
    C --> D[In-flight ops / pool pending rise]
    D --> E[Server contention increases]
    E --> A
```

Plot timeout rates, retry rates, pool pending counts, p99 DB latency, and queue age together to spot this loop. Counteract with **bounded retries, exponential backoff + jitter, circuit breakers/bulkheads, admission control, and capacity planning**.

### 18.3. Retry Budgets: Distinguishing "Tried" from "Allowed to Retry"

A retry policy should emit:

```text
attempts_started
attempts_failed_by_kind
retry_decisions_allowed
retry_decisions_denied_by_reason
retry_delay_ms
deadline_exceeded
operation_resolution_outcome
```

A "transient error" is necessary but **not sufficient** to retry. If a `Redis INCR`, Cassandra counter, or Neo4j `CREATE` may have committed before timing out, resolve/ensure idempotency before replaying.

### 18.4. Distinguishing Saturation from Bad Queries

| Pattern | Likely Issue | Check |
|---|---|---|
| High p99, high DB CPU, same template slow | Missing index/large scan | `explain`/`PROFILE` and data distribution |
| High p99, high pool pending, low DB CPU | Client pool/leaked resources | Active/idle/pending, cursor/session lifetimes |
| Only one tenant/partition slow | Hot partition/key/supernode | Key distribution, query plan, limits |
| Errors jump after deploy | Schema/client compatibility | Versions, query templates, mappings |
| Retries climb before user errors | Recoverable transient incident | Attempt metrics, topology/network |
| Business conflicts rise, technical errors low | Concurrency/domain issue | Version guards, lock contention |
| Unknown outcomes climb after network flap | Lost ACK/commit confirmation | Receipt resolution and state machine |

Never add tenant IDs as Prometheus labels just to hunt hot tenants. Use aggregated tenant tiers, sampled traces, or access-controlled internal diagnostics.

### 18.5. Fail-Fast Mechanisms Do Not Replace Proper Error Reporting

Circuit breakers reject requests when the database is overloaded. Those rejections belong under **technical service availability/degraded behavior**, not business `INSUFFICIENT_STOCK`. Use taxonomy outcomes/failure kinds like `TECHNICAL_TRANSIENT`/`THROTTLED` or `CIRCUIT_OPEN`, and count successful fallbacks. If fallback serves stale data, document **staleness** and authorization boundaries clearly.

### 18.6. Never Treat Cache Hit Ratio as an Absolute Goal

A 95% hit ratio sounds great, yet a 10-minute stale price cache during checkout may be unacceptable. A 20% hit ratio may be completely reasonable for a long-tail workload with short TTLs. Balance **data freshness, source load, latency, and correctness SLOs**; never inflate TTLs purely to make one chart look good.

## 19. Structured Logging and Audits: Evidence Without Raw Payloads

### 19.1. An Error Event Should Have Stable Fields

```json
{
  "time": "2026-11-29T10:30:00Z",
  "service": "orders-api",
  "operation": "transaction",
  "template": "CREATE_ORDER_V1",
  "store": "mongodb",
  "layer": "driver_attempt",
  "outcome": "technical_transient",
  "failureKind": "connectivity",
  "retryAttempt": 2,
  "durationMs": 410,
  "traceId": "trace-reference",
  "operationReference": "redacted-reference"
}
```

This is an **illustrative log format**. `traceId` and operation references can be written to tracing/logging systems with proper access controls, retention, and sampling; never use them as metric labels. `operationReference` can be an opaque internal reference/hash rather than a raw order ID or tenant ID.

### 19.2. Never Log Connection Strings or Bind Values Arbitrarily

Fields likely to carry secrets or PII:

```text
mongodb://username:password@host/db
redis://:password@host
cassandra contact points with credentials
neo4j bolt URI/user/password
MongoDB filter containing customer email/address
Cypher/CQL query parameters containing personal data
Redis key with raw tenant/user ID
raw exception message including query fragments
```

Apply redaction, query template IDs, and server-side structured fields. When viewing raw statements is essential during an approved incident investigation, enforce restricted access, sampling, retention, and auditing; never leave driver `DEBUG` logging enabled indefinitely in production.

### 19.3. Log by Signal Without Excessive Duplication

One driver attempt timeout can emit:

- Logs in the driver pool/network layer.
- Logs in the repository wrapper.
- Logs in the service retry layer.
- Logs in the HTTP exception handler.

If every layer calls `log.error(fullStackTrace)`, an incident causes a log storm and spikes costs. Instead:

- Driver/attempt layer: increment full metrics; sample debug/attempt logs.
- Logical terminal failure: structured log with correlation and error class.
- Unknown outcome: durable incident/receipt record and clear alert.
- Security/PII: redacted logs, never full payloads.

**Never swallow exceptions or skip metrics to cut log volume.** Log volume and outcome correctness are separate concerns.

### 19.4. Multiple Retries of One Logical Command

An easy-to-follow log sequence:

```text
operation=CREATE_ORDER logical_ref=redacted
attempt=1 outcome=TIMEOUT retry_decision=SAFE_RETRY
attempt=2 outcome=TRANSIENT_TRANSACTION retry_decision=SAFE_RETRY
attempt=3 outcome=COMMITTED
logical_outcome=SUCCESS
logical_elapsed_ms=1260
```

Keep the **real operation ID** inside access-controlled durable business ledgers for reconciliation; general logs can carry internal references or hashes. You do not need real IDs on every metric label to reconstruct the full lifecycle.

### 19.5. Auditing Differs from Availability Observability

An `OrderStatusChanged` audit table is persisted durably for compliance/business history; it does not replace counters/logs of driver timeouts. Conversely, a `write_success_total` counter does not prove an audit event exists or that a user was authorized to modify the Order. When proof of correctness is needed, rely on a **transactional outbox/audit log/ledger** with dedicated retention and access controls.

## 20. Runbooks: Which Symptom Calls for Which Response?

### 20.1. Runbook A — Rising Technical Write Errors

**Symptom:** `TECHNICAL_TRANSIENT` on `MongoDB transaction`, `Cassandra conditional_write`, or `Neo4j insert_create` exceeds baseline.

1. Verify both **logical error rate** and **attempt error rate** to see if retries are masking errors.
2. Slice by store, operation, template, and failure kind; rule out normal traffic growth.
3. Inspect pool active/idle/pending, server CPU/disk, network, and replica/leader health.
4. Correlate recent deployments, config/credential rotations, or topology changes.
5. Check for retry storms, connection pool exhaustion, or hot keys/partitions.
6. Throttle upstream concurrency or engage degraded mode/circuit breakers per runbook.
7. **Never** weaken write concern/consistency or drop transactions just to "lower error rates".
8. Check unknown writes needing reconciliation before non-idempotent retries.
9. After recovery, verify data correctness, queue backlogs, residual unknowns, and SLOs.

### 20.2. Runbook B — Rising Business Conflicts While DB Remains Healthy

**Symptom:** `VERSION_CONFLICT` or Cassandra `[applied]=false` rises; latency and pools look normal.

1. Determine whether conflicts represent expected concurrency or an anomaly.
2. Track revisions/operation intents at the source without adding raw user IDs as Prometheus tags.
3. Check for hot spots and writers contending on the same aggregate/partition.
4. Inspect optimistic-locking logic, duplicate subscribers/retries, and event ordering.
5. For idempotent replays, verify payload hash with operation ID and return the stored receipt.
6. For genuine conflicting commands, return a domain conflict; never retry endlessly.
7. If business rules changed after a deploy, check validation versions and feature flags.
8. Watch conflict rate return to baseline without misclassifying it as a technical failure to trigger false pages.

### 20.3. Runbook C — Abnormal Surge in Redis Cache Misses

**Symptom:** cache hit ratio drops and MongoDB read load rises, while Redis connectivity remains healthy.

1. Check whether key formats/namespaces or tenant encodings changed after deploy.
2. Inspect TTLs, eviction policies, memory pressure, and invalidation bursts.
3. Check new workloads, long-tail distributions, and uncached keys.
4. Look for cache stampedes: many concurrent requests hitting the same missing key.
5. Evaluate read-through coalescing, bounded concurrency, and TTL jitter.
6. Do not call `GET nil` a Redis outage; track source latency separately.
7. Ensure prices/authorizations are never cached stale beyond business policy.

### 20.4. Runbook D — Redis Outage Masked by Fallback

**Symptom:** HTTP requests succeed while MongoDB QPS and p99 climb sharply.

1. Check Redis attempt errors, fallback counters, and pool/connection timeouts.
2. Stop Redis retry storms; do not retry dozens of times per request when the cluster is down.
3. Tune cache fallback capacity and source admission control.
4. Verify MongoDB can absorb source fallback load.
5. Keep HTTP logical success separate from Redis technical failures.
6. After recovery, warm/refresh cache gradually so instances do not stampede at once.

### 20.5. Runbook E — Cassandra LWT Contention/Timeouts

**Symptom:** LWT not-applied increases, or write timeouts/coordinator latency rise.

1. Separate `wasApplied=false` from actual timeouts/unavailable errors.
2. Inspect CL, replica health, network, and statement idempotency.
3. Check partition-key distribution, hot tenants, and repeated operation ID frequencies.
4. Do not mistake LWT returning `false` for a failed coordinator.
5. On write timeouts, check for unknown outcomes; read receipts at the required consistency policy.
6. Use backoff/admission control; never blindly retry counter mutations.
7. If schema/query patterns are flawed, fix the data model rather than merely raising driver timeouts.

### 20.6. Runbook F — Neo4j Queries Very Slow With Almost Zero Errors

**Symptom:** graph traversal p99 spikes, `relationshipsCreated` is low, or active transactions run long.

1. Inspect query templates and Cypher `PROFILE`/`EXPLAIN` in an appropriate environment.
2. Look for supernodes, unconstrained path expansions, and missing business-key indexes.
3. Compare driver pool wait against server execution time.
4. Cap traversal depth, result count, and query timeouts.
5. Verify whether missing anchor nodes/relationships reflect domain not-found or projection lag.
6. Check session/transaction cleanup on cancellation and errors.
7. Verify graph mutations are idempotent and track latest source revisions.

### 20.7. Runbook G — Unknown Commit Results

**Symptom:** Order/Payment write command times out after dispatch with no clear commit ACK.

1. Persist a durable `UNKNOWN` status for the operation ID and enqueue a resolution task.
2. Never re-submit the command under a **new operation ID**.
3. Query the authoritative receipt/unique business key under appropriate consistency.
4. Verify payload hash and expected revision.
5. If committed, return the original receipt and mark `CONFIRMED_COMMITTED`.
6. If definitely not applied, retry or compensate per business policy.
7. If still inconclusive, mark `STILL_UNKNOWN` and escalate per deadline.
8. Count detection/resolution transitions, unknown pending, and oldest pending age.
9. Intervene manually only with audit evidence; never guess from client timeouts.

### 20.8. Runbook H — CDC/Batch Partial Failures

**Symptom:** overall bulk response returns OK while some items failed to apply, or CDC lag climbs.

1. Inspect **per-item outcomes**, not just the request-level response.
2. Classify schema errors, transient throttling, conflicts, duplicates, and stale revisions.
3. Checkpoint/ack only events confirmed applied or durably written to a DLQ per policy.
4. Never advance source offsets past unfinished items under concurrent processing.
5. Monitor oldest pending, DLQ age, source history retention, sink errors, and retry queues.
6. If resume tokens expire or logs trim, record a continuity gap and rebuild/reconcile.
7. Test delete tombstones, out-of-order events, and crash recovery.

### 20.9. Runbook I — Permission and Schema Errors After Deploy

**Symptom:** permanent technical failures surge immediately after rollout.

1. Verify driver/server versions, auth roles, and schema mappings/index constraints.
2. Inspect recently changed query template IDs.
3. If permissions are insufficient, fix ACL/RBAC with least privilege—never grant blanket admin access.
4. For mapping/schema incompatibility, roll back or run a controlled migration.
5. Avoid auto-retrying requests carrying identical malformed payloads or unsupported commands.
6. If data was partially written, run reconciliation rather than just fixing the exception.
7. Add integration regression tests to prevent recurrence.

### 20.10. Runbook J — Green Dashboards Yet Customer Complaints

**Symptom:** HTTP 200 and zero exceptions, yet users see wrong orders/balances/statuses.

1. Compare authoritative source state/receipts against read models and caches.
2. Check whether logical outcomes are recorded after commit or prematurely before commit.
3. Audit for `onErrorResume(Mono.empty())`, swallowed errors, or stale-data fallbacks.
4. Check projection lag, DLQs, pending outboxes, and reconciliation mismatches.
5. Check duplicate/reordered events, revision guards, and tombstone retention.
6. Verify whether permissions/visibility are evaluated from a stale graph/cache.
7. Run focused end-to-end assertions on business invariants rather than HTTP status codes alone.

**Every runbook requires confirming blast radius, notifying stakeholders, and preserving evidence per policy.** Metrics guide investigation; they do not replace transaction logs or authoritative sources when repairing data.

## 21. Instrumentation and Classification Test Plan

### 21.1. Per-Store Test Matrix

| Store/Operation | Fault/Condition | Expected Logical Outcome | Attempt/Technical Outcome |
|---|---|---|---|
| MongoDB `findById` | Document absent | `BUSINESS_NOT_FOUND` | Driver success |
| MongoDB optional lookup | Document absent | `EXPECTED_ABSENT` | Driver success |
| MongoDB create | Duplicate operation ID, same payload | `IDEMPOTENT_DUPLICATE` | Duplicate key response |
| MongoDB create | Duplicate unique email for another user | `BUSINESS_REJECTED` | Duplicate key response |
| MongoDB update | `matchedCount=0` from stale revision | `VERSION_CONFLICT` | Driver success |
| MongoDB update | `modifiedCount=0` when value already matches | `SUCCESS`/no-op | Driver success |
| MongoDB transaction | Transient transaction error then commit | `SUCCESS` | One failed, one successful attempt |
| MongoDB commit | Lost ACK after commit | `UNKNOWN_OUTCOME` then resolve | Commit unknown |
| Redis `GET` | Key absent | `EXPECTED_ABSENT` | Driver success |
| Redis `GET` | Connection timeout, Mongo fallback succeeds | `SUCCESS` at API; Redis technical error | Timeout |
| Redis `SET NX` | `false` because lease held | `BUSINESS_REJECTED`/contended | Driver success |
| Redis `DEL` | `0` during cache invalidation | `SUCCESS` idempotent | Driver success |
| Redis script | `WRONGTYPE`/invalid script | `TECHNICAL_PERMANENT` | Command error |
| Cassandra `SELECT` | Zero rows | `BUSINESS_NOT_FOUND` or expected | Driver success |
| Cassandra LWT | `wasApplied=false` | `VERSION_CONFLICT` / duplicate | Driver success |
| Cassandra `INSERT` | Write timeout after dispatch | `UNKNOWN_OUTCOME` | Timeout |
| Cassandra query | Unavailable replicas | `TECHNICAL_TRANSIENT` | Unavailable |
| Neo4j `MATCH` | Zero nodes | `BUSINESS_NOT_FOUND` or lag | Driver success |
| Neo4j `MERGE` | Edge already exists, no new relationship | `IDEMPOTENT_DUPLICATE`/`SUCCESS` | Driver success |
| Neo4j transaction | Transient error + safe retry | `SUCCESS` | Multiple attempts |
| Neo4j constraint | True uniqueness violation | `BUSINESS_REJECTED` | Constraint exception |
| CDC consumer | Duplicate already-applied event | `IDEMPOTENT_DUPLICATE` | Sink may be no-op |
| CDC consumer | Lost history/expired token | `TECHNICAL_PERMANENT` + continuity gap | Source read error |

**No single mapping fits every app.** Tests must codify the business contract distinguishing `BUSINESS_NOT_FOUND` from `EXPECTED_ABSENT` and `VERSION_CONFLICT` from duplicate replay.

### 21.2. Assert Metric Deltas Instead of Responses Alone

A simple instrumenter unit test:

```java
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class OutcomeMetricTest {
    @Test
    void recordsBusinessNotFoundSeparately() {
        var registry = new SimpleMeterRegistry();
        var metrics = new NoSqlOperationMetrics(registry);

        metrics.record(
            StoreKind.MONGODB,
            OperationKind.POINT_READ,
            "ORDER_BY_ID_V2",
            OperationAssessment.notFound(),
            1_000_000L);

        var counter = registry.find("nosql.logical.operations")
            .tags("store", "mongodb",
                  "operation", "point_read",
                  "template", "ORDER_BY_ID_V2",
                  "outcome", "business_not_found",
                  "failure_kind", "none")
            .counter();

        org.junit.jupiter.api.Assertions.assertNotNull(counter);
        assertEquals(1.0, counter.count());
    }
}
```

This tests the Micrometer mapping for one outcome; it **does not prove real MongoDB returns not-found**. Combine with repository/driver integration tests invoking the classifier under real driver conditions.

### 21.3. Testing Retry Amplification

Build a fake driver operation producing:

```text
attempt 1 -> transient exception
attempt 2 -> transient exception
attempt 3 -> success
```

Assert:

- `driver_attempts_total` increases by 3.
- `driver_attempt_failed_total` increases by 2.
- `logical_operations_total{outcome=success}` increases by 1.
- `logical_operations_total{outcome=technical_transient}` stays 0.
- Logical duration includes backoff across the entire chain.
- Traces/logs correlate attempts while metrics retain low-cardinality labels.

### 21.4. Testing Unknown Outcome After Commit

In a controlled integration/chaos test:

1. Send a write with a stable operation ID.
2. Let the server commit, then drop the commit ACK before the client receives it.
3. Verify the classifier does not record `FAILED_NOT_APPLIED`.
4. Persist `UNKNOWN_OUTCOME` and a resolution task.
5. Read the authoritative receipt and confirm commit.
6. Ensure no second Order is created.
7. Verify counts: one unknown detected, one resolution confirmed committed, pending back to 0.

Do not fake this by throwing `new TimeoutException()` before dispatching the request and claiming you tested commit uncertainty. Real tests require network fault injection or a fixture simulating **loss of the ACK after commit**.

### 21.5. Testing Cache Miss vs. Unavailable

Case A:

```text
Redis GET -> nil
MongoDB read -> success
cache_miss += 1
redis_technical_failure += 0
logical_read_success += 1
```

Case B:

```text
Redis GET -> connection refused
MongoDB read -> success
cache_miss += 0
redis_technical_failure += 1
fallback_read += 1
logical_read_success += 1
```

If both cases emit identical metrics, the instrumenter is erasing operational signals.

### 21.6. Testing LWT and `MERGE` Semantics

For Cassandra:

- `INSERT` LWT `applied=true` → business write success.
- `INSERT` LWT `applied=false` with identical idempotency payload → replay/duplicate.
- `INSERT` LWT `applied=false` with different revision/payload → business conflict.
- Write timeout unable to read receipt → unknown.

For Neo4j:

- `MERGE` existing relationship where domain invariant already holds → idempotent success.
- Missing anchor node preventing relationship creation → not-found or dependency lag per business rules.
- Unique constraint mismatch → domain rejection or integrity incident.
- Leader failover/managed transaction retry increments attempts without double-counting the logical outcome.

### 21.7. Testing Metric Cardinality

Generate 10,000 requests with 10,000 distinct order IDs sharing:

```text
store=mongodb
operation=point_read
template=ORDER_BY_ID_V2
outcome=success
failure_kind=none
```

The count of distinct labelsets for that metric **must not grow with Order ID count**. Inspect `MeterRegistry` meter counts and the metrics endpoint; varying IDs/tenant names across requests must never spawn new time series beyond approved enums and known templates.

### 21.8. Testing That Metrics Exclude Secrets/PII

Send requests carrying auth tokens/headers, emails, and Redis keys with user IDs. Assert:

1. Metric labels contain no raw IDs, queries, URIs, or secrets.
2. Structured logs redact sensitive parameters.
3. Trace attributes are sanitized per policy.
4. Error responses exclude full driver stack traces and sensitive queries.
5. Security audits retain sufficient incident correlation without recording unnecessary payloads.

### 21.9. Testing Cancellation and Timeouts in Reactive Flows

Use `StepVerifier`/`reactor-test` to verify cancellations and timeouts, while distinguishing:

- `CANCELLED` was recorded.
- Post-cancel resource cleanup ran.
- Server-side database writes may still commit, creating pending resolution if needed.
- Never emit both `SUCCESS` and `CANCELLED` for the same subscription due to a race.
- Long-lived `Flux` consumers emit event-level metrics, not just stream completion.

When cancellation and `onError` race, use deterministic terminal-signal semantics/synchronization and deterministic tests; never guess outcomes from log arrival order.

### 21.10. Testing Against Real Topologies

Mock-only tests do not verify:

- MongoDB replica set transaction commit/rollback labels.
- Redis cluster timeout/ACL/lease semantics.
- Cassandra consistency/LWT and unavailable replica behavior.
- Neo4j transaction/constraint/leader failover behavior.

Use integration environments matching target versions, feature flags, auth, and topology; document coverage gaps where test labs lack a topology. Never run destructive fault injection in production outside approved procedures.

## 22. Anti-Patterns That Distort Operational Data

### 22.1. Outcome-Layer Anti-Patterns

| Flawed Assumption/Practice | Consequence | Fix |
|---|---|---|
| "No exception means business success" | Cassandra LWT false, Mongo `matched=0`, Neo4j missing anchor go unnoticed | Interpret typed results per contract |
| "Every exception is a system outage" | Duplicate keys/domain conflicts inflate technical error rate | Context-aware classification |
| "Every HTTP 404 is a database failure" | Optional not-found/cache misses trigger noisy paging | Separate API/domain/DB outcomes |
| "Redis `GET` null is a timeout" | Cache miss ratio pollutes availability | Track cache hits/misses separately |
| "`DEL 0` is definitely a failure" | Idempotent invalidation raises false errors | Define delete contract |
| "Mongo `modifiedCount=0` must retry" | Valid no-op retries multiply side effects | Use `matchedCount`/version/business intent |
| "Mongo `E11000` is always success" | Unique email conflicts/bugs are hidden | Resolve via unique constraint + receipt |
| "Cassandra `wasApplied=false` means cluster failure" | LWT contention reports false outage | Classify as business precondition conflict |
| "Neo4j `MERGE` creating 0 edges means error" | Valid replays report false failures | Verify invariant/anchor/summary |
| "Timeout proves the write never reached the DB" | Retries create duplicate writes/payments | `UNKNOWN_OUTCOME` + idempotency |
| "Retryable exception means any callback code is replay-safe" | External side effects duplicate | Scope retry units by idempotency/driver contract |
| "Transaction callback emitted an item, so commit succeeded" | Commit failures get recorded as success | Instrument after transaction terminal boundary |
| "One Java `@Transactional` commits all four stores" | Partial multi-store states mistaken for rollback | Outbox/saga + per-sink outcomes |

### 22.2. Metric-Layer Anti-Patterns

| Flawed Assumption/Practice | Consequence | Fix |
|---|---|---|
| "Count only driver exceptions" | Misses business conflicts and source-sink drift | Domain condition metrics + correctness |
| "Monitor only HTTP 500s" | Retries/fallbacks hide infrastructure failures | Attempt metrics |
| "Count each attempt as one user request" | Distorts error budget | Logical vs. attempt metrics |
| "Bulk HTTP OK means every item succeeded" | Partial failures disappear | Per-item outcome metrics |
| "Count business rejections as DB availability failures" | Technical SLO becomes noisy | Separate SLIs |
| "Skip unknown category; pick fail or success" | Masks lost ACKs/commit uncertainty | `UNKNOWN_OUTCOME` + resolution |
| "Use Trace ID as a metric label for easy lookup" | Cardinality/PII explosion | Aggregate metrics, correlate via traces/logs |
| "Redis key/`tenantId` is a valid label" | High-cardinality series + privacy risk | Stable template/tenant tiers |
| "Average p95 across 10 Pods equals cluster p95" | Mathematically invalid quantile | Histogram bucket aggregation |
| "Raise timeouts to reduce errors" | Hides pool saturation, latency, and unknowns | Fix root cause + bounded retries |
| "Mix reads and transactions in one percentile" | Misrepresents operation performance | Per-operation histograms |
| "Decrement counters when unknowns resolve" | Violates monotonic counter semantics | Transition counters + pending gauge |
| "Count success a second time on unknown resolution" | Double-counts logical commands | Distinct initial/final/transition metrics |
| "Put business IDs from exceptions into labels" | Leaks, cost, and label churn | Error-kind enums, scrubbed logs |
| "Zero stream events for a minute means outage" | False positives on idle sources | Track source activity/progress |

### 22.3. Reactor and Retry Anti-Patterns

| Anti-Pattern | Consequence | Fix |
|---|---|---|
| `doOnNext(recordSuccess)` before transaction commit | Counts business success prematurely | Observe transactional Publisher terminal signal |
| `onErrorResume(Mono.empty())` before attempt metrics | Redis outage disguised as cache miss | Instrument errors before fallback |
| `retryWhen` wrapping the logical instrumenter | One command increments logical counts multiple times | Observe outside retry boundary |
| Manual `subscribe()` inside services | Untracked side effects outside transactions | Compose Publishers |
| `doFinally` launching unsubscribed/async cleanup | Cleanup/termination errors escape flow | `usingWhen` or transaction manager |
| `Mono.just(blockingCall())` on WebFlux | Blocks before subscription, starves event loop | True reactive or `fromCallable`/`boundedElastic` |
| `Flux.collectList()` on huge streams | OOM despite non-blocking `Flux` | Bounded paging/streaming |
| `flatMap(64)` + checkpointing on each completion | Drops slower events on crash | Contiguous checkpointing |
| `Mono.when` across multiple stores treated as atomic | Partial writes | Source transaction + outbox/saga |
| Creating/closing client/driver per request | Pool churn and connection failures | Singleton client lifecycle |

### 22.4. Incident-Response Anti-Patterns

| Wrong Response | Risk | Right Response |
|---|---|---|
| Lower Cassandra CL to turn metrics green | Breaks consistency contract | Weigh availability vs. correctness |
| Raise pool size indefinitely | Increases DB contention | Measure pool wait/active, cut concurrency/query time |
| Enable infinite retries on `E11000` | Useless, amplifies load | Domain resolution |
| Drop index/tenant filters to speed up queries | Data leaks and full scans | Keep authorization; optimize queries |
| Clear Redis PEL or CDC token to clear lag | Breaks event continuity | Rebuild/reconcile with evidence |
| Treat cache fallback as healthy Redis | Masks outage, overloads MongoDB | Track Redis attempt errors + fallback |
| Disable logging/metrics everywhere during outage | Loses diagnostic evidence | Bounded sampling + critical counters/ledger |
| Use metrics as authority to repair payments | Lacks exact commit facts | Authoritative receipts/ledgers |

## 23. Hands-On Exercises

### Exercise 1 — Designing a Per-Operation Taxonomy

An Order service executes:

```text
MongoDB: find/order insert/transaction
Redis: GET, SET NX, DEL
Cassandra: LWT insert receipt, audit write
Neo4j: MATCH and MERGE relationship
```

1. List at least 10 operation names containing no raw IDs.
2. Assign possible outcomes for each operation: success, expected absence, business rejection, version conflict, technical failure, unknown.
3. Identify which events are driver responses without exceptions.
4. Define one logical operation and one driver attempt.
5. Add a policy for `"duplicate key with same operation ID yet different payload"`.
6. Select cardinality-bounded metric dimensions.
7. Write a mapping table: driver code/result → low-level error → final domain outcome.

**Deliverable:** taxonomy document, mapping table, and test cases covering ambiguous scenarios.

### Exercise 2 — Computing Error Rates with Proper Denominators

Given:

```text
5 minutes:
  2,000 logical operations
  1,700 successful
    200 business rejected
     50 expected absent
     30 terminal technical failures
     20 unknown outcomes

  2,500 driver attempts
    160 technical failed attempts
```

1. Compute the logical technical failure rate.
2. Compute the unknown-outcome rate.
3. Compute the driver attempt technical failure rate.
4. Explain why the 200 business rejections should not be added to the datastore outage rate.
5. If the 20 unknowns resolve as committed 30 minutes later, which metrics increase and which decrease?
6. If transactions always execute three driver subcommands, is the attempt/logical ratio still pure retry amplification?
7. Write an explicit SLI contract defining numerator, denominator, and exclusions.

### Exercise 3 — MongoDB Duplicate Keys and Idempotency

An Order command has `operationId=op-9`:

1. Send `insertOne` and store the Order/receipt.
2. Resend the same `operationId` and payload, hitting Mongo duplicate key.
3. Resolve the receipt, return the prior result, and classify as `IDEMPOTENT_DUPLICATE`.
4. Send the same `operationId` with a different payload; classify as business conflict.
5. Send an insert causing a duplicate unique email; distinguish it from replay ID.
6. Use metrics to prove technical error rate does not spike on valid duplicate replays.
7. When receipt lookup times out, classify unknown/technical per evidence rather than defaulting to success.
8. Write integration tests against MongoDB with appropriate unique indexes.

### Exercise 4 — MongoDB Matched vs. Modified Counts

Document:

```json
{
  "tenantId": "t-7",
  "orderId": "o-42",
  "status": "CREATED",
  "revision": 10
}
```

1. Write a conditional update checking `revision=10`.
2. Re-submit the update with `revision=10` after revision became 11.
3. Explain how `matchedCount=0` differs from a timeout.
4. Run `$set` with an unchanged value and compare matched vs. modified counts.
5. When `matchedCount=0`, distinguish not-found from conflict using an appropriate domain check.
6. Design metrics so `modifiedCount=0` is not automatically treated as a technical error.

### Exercise 5 — MongoDB Transaction Retries and Lost ACKs

1. Build an Order + Outbox transaction on a supported MongoDB topology.
2. Inject a transient transaction error forcing the transaction to retry.
3. Record driver attempts/retries and the logical outcome.
4. Inject commit acknowledgment loss right after the transaction actually commits.
5. Do not re-submit under a new `operationId`.
6. Resolve via receipt/source, recording unknown detected and confirmed committed.
7. Assert only one logical Order and one outbox event exist.
8. Explain why `doOnNext(recordSuccess)` mismeasures if placed before commit.

### Exercise 6 — Redis Cache Miss vs. Connectivity Failure

For `Product p-42`:

1. Redis `GET` returns nil, falling back to MongoDB successfully.
2. Redis `GET` hits a connection timeout, falling back to MongoDB successfully.
3. Compare metrics in both cases: `cache_miss`, `redis_attempt_technical_failure`, `fallback_count`, `logical_success`.
4. If MongoDB also times out, what is the logical outcome?
5. Design a Redis outage alert that does not page on a single cache miss.
6. Test TTL expiration/eviction and explain why hit ratio is not availability rate.
7. Do not serve checkout prices from a stale cache if policy requires authoritative pricing.

### Exercise 7 — Redis `SET NX` and `DEL`

1. Run `SET NX` on a new lease key and receive success.
2. Run `SET NX` when the key already exists and receive `false`.
3. Distinguish `false` on a conditional command from a Redis exception.
4. `DEL` an already-deleted cache key returning `0`; classify as idempotent success.
5. Should deleting a business resource that must exist carry a different outcome?
6. Test a timeout immediately after Redis executes `SET NX`; can you know whether the result was `false` or `success`?
7. Use tokens/leases/fencing and duplicate-processing metrics in case an older worker runs past TTL.

### Exercise 8 — Cassandra LWT and Consistency

1. Create a receipts table supporting conditional `INSERT ... IF NOT EXISTS`.
2. Execute the first time (`wasApplied=true`).
3. Execute again with the same operation ID (`wasApplied=false`).
4. With matching payload, classify duplicate; with differing payload, classify conflict.
5. Inject write timeouts/replica unavailable across different consistency policies.
6. Identify unknown write outcome cases requiring receipt reads from an authoritative source.
7. Compare attempt error rates against business rejection rates.
8. Never lower CL just because timeout metrics rise without analyzing business consistency.

### Exercise 9 — Neo4j `MERGE` and Query Latency

1. Create constraints/indexes on User/Order business IDs.
2. Run `MERGE` for a new relationship.
3. Replay the same logical event; `MERGE` may create zero new relationships.
4. Assert final graph invariants rather than only `relationshipsCreated > 0`.
5. When an anchor node is missing, classify not-found or projection lag per contract.
6. Inject a transient error triggering managed transaction retries; measure attempts separately.
7. Profile a traversal over a supernode; inspect p99 and pool waits.
8. Write a slow-query alert that fires even without exceptions.

### Exercise 10 — Batch Writes with Partial Failures

Given 500 documents:

```text
450 committed
20 idempotent duplicates
20 domain conflicts
10 technical failures
```

1. Define the batch-level outcome.
2. Record item-level outcomes without counting 500 items as 500 HTTP requests.
3. Calculate the item technical failure rate and business conflict rate.
4. Retry only the 10 technical failures using stable IDs/payloads/revisions.
5. If the whole batch response is lost, how should unknown outcomes be handled?
6. Write tests for partial item statuses, timeouts, and duplicate replays.
7. If those 10 items move to a DLQ, is the batch considered complete per contract?

### Exercise 11 — Two-Layer PromQL Dashboard

Given metrics:

```text
nosql_logical_operations_total
nosql_driver_attempts_total
nosql_logical_duration_seconds_bucket
nosql_cache_events_total
nosql_unknown_pending
```

1. Write throughput by store/operation.
2. Write logical technical error rate.
3. Write unknown outcome events over 10 minutes.
4. Write business conflict rate.
5. Write p95 latency using `histogram_quantile`.
6. Write cache hit ratio excluding technical errors from the denominator.
7. Write an alert with minimum traffic and dual-window logic.
8. Explain why averaging per-Pod p95 values is wrong.

### Exercise 12 — Cardinality and PII

A team proposes labels:

```text
tenantId, orderId, userId, redisKey, rawQuery, errorMessage
```

1. Estimate series count with 100,000 order IDs and 20,000 users.
2. Identify PII/secrets that could leak into the monitoring backend.
3. Rewrite into `store`, `operation`, `template`, `outcome`, `failureKind`.
4. Use redacted tracing/logging for drill-down.
5. Test 10,000 requests with 10,000 distinct IDs while keeping meter counts stable.
6. Establish a metric schema review policy before adding new labels.

### Exercise 13 — Reactive Instrumentation

1. Write `Mono.defer` + logical observer using `doOnSuccess`/`doOnError`/`doOnCancel`/`doFinally`.
2. Choose empty outcomes matching `Mono<Void>` vs. optional lookups.
3. Place the retry policy **inside** the logical observer while instrumenting attempts separately.
4. Test two failed attempts then success: logical count increments by 1 only.
5. Test subscribing to a `Mono` twice with the same operation ID and receipt deduplication.
6. Test canceling after sending a write without recording success prior to confirmation.
7. Test a transaction callback emitting an item whose commit then fails.
8. Verify cleanup and metric side effects never mask the original exception.

### Exercise 14 — Incident: Green Dashboard Yet Missing Orders

A system reports:

```text
HTTP success rate = 99.99%
MongoDB Order created
Outbox pending increased
Neo4j graph missing 12% of newest Orders
Redis cache returns old status for 4 minutes
```

1. Explain why HTTP success does not prove data correctness.
2. Define projection lag and missing-entity metrics.
3. Identify the source of truth for Order state.
4. Inspect outbox relay, DLQ, CDC checkpoints, retries, and tombstones.
5. Design reconciliation to repair projections.
6. Define a data correctness SLO separate from request availability.
7. Create a runbook and severity tier if authorization relies on the stale graph.

### Exercise 15 — Retry Storm Incident

A Redis cluster sees rising p99 and services automatically retry 5 times within 500 ms:

1. Measure attempt errors, retries, logical errors, pool pending, and server load.
2. Diagram the feedback loop causing retry amplification.
3. Propose backoff + jitter, retry budgets, admission control, and circuit breakers.
4. How should cache `GET` fallbacks be permitted?
5. Why is retrying `INCR` after a timeout unsafe?
6. Build an alert detecting rising retries **before** user-facing errors breach thresholds.
7. Evaluate false positives under low traffic.

### Exercise 16 — Designing SLOs by Contract

Three operations:

```text
GET optional Product metadata
CREATE Order with transactional outbox
PAYMENT capture with external provider
```

1. Define eligible logical requests for each operation.
2. Define good/bad outcomes, business rejections, and unknowns.
3. Choose a technical availability SLI.
4. Choose a correctness/business completion SLI.
5. Decide whether to page on an unknown payment commit and at what deadline.
6. Choose multi-window burn rates aligned with criticality.
7. Document ownership/runbooks and reconciliation steps.

### Exercise 17 — Regression Testing After Refactoring

A PR changes:

```java
return redis.get(key).onErrorResume(e -> Mono.empty());
```

into:

```java
return redis.get(key)
    .doOnError(e -> metrics.recordRedisError(e))
    .onErrorResume(e -> fallbackFromMongo());
```

1. Prove Redis technical failure metrics are no longer masked.
2. Specify which error types should trigger fallback.
3. Avoid `doOnError` double-recording across retries/re-subscriptions.
4. Test the case where MongoDB fallback also times out.
5. Ensure Redis exceptions are not counted as cache misses.
6. Check data freshness and authorization on the fallback source.
7. Test circuit-breaking behavior during extended Redis unavailability.

## 24. Self-Check Questions

1. Why is an aggregate `database error rate` insufficient for operating a multi-store Java platform?
2. Distinguish a **logical operation** from a **driver attempt** in a retried Create Order flow.
3. When 1 logical command takes three attempts before succeeding, what should logical errors and attempt errors equal?
4. How do `EXPECTED_ABSENT` and `BUSINESS_NOT_FOUND` differ in a business contract?
5. Is Redis `GET` returning nil equivalent to Redis unavailable?
6. Is MongoDB `matchedCount=0` a network error?
7. Can MongoDB `modifiedCount=0` with `matchedCount=1` be a success?
8. Does Cassandra LWT `wasApplied=false` mean a timeout?
9. Under what circumstances is Neo4j `MERGE` creating zero new relationships a valid result?
10. How can a MongoDB duplicate key error represent a valid replay, a domain conflict, or a bug?
11. Why shouldn't error classification rely solely on exception messages containing `"duplicate"`?
12. How do `TECHNICAL_TRANSIENT` and `TECHNICAL_PERMANENT` differ in retry strategy?
13. Why doesn't a timeout after sending a write prove the write was not applied?
14. How should `UNKNOWN_OUTCOME` be persisted and reconciled?
15. Why must success never be counted when a commit ACK is uncertain?
16. When an unknown resolves to committed, how should counters/gauges be updated without double counting?
17. How should MongoDB `TransientTransactionError` and `UnknownTransactionCommitResult` be handled differently?
18. Why shouldn't a retryable transaction callback arbitrarily send emails or increment Redis counters?
19. How does Redis `SET NX` returning `false` differ from a Redis technical error?
20. Is Redis `DEL` returning 0 a failure during best-effort cache invalidation?
21. Should Redis ACL errors and `WRONGTYPE` be retried like connectivity timeouts?
22. Should cache hit ratios count Redis errors as cache misses?
23. Why can MongoDB fallback hide a Redis outage from an HTTP 500 dashboard?
24. What happens when fallback sends excessive QPS to the authoritative source?
25. How do Cassandra `ReadTimeout`, `WriteTimeout`, and `Unavailable` differ in outcome certainty?
26. Why can lowering consistency level to reduce timeouts worsen correctness?
27. Does a CQL batch guarantee a distributed transaction across MongoDB+Redis+Neo4j?
28. Is a Neo4j constraint violation always a permanent technical failure?
29. Why doesn't a missing edge in a graph projection prove the authoritative Order does not exist?
30. Should a graph traversal that throws no exceptions yet has high p99 trigger an alert?
31. How do you measure driver pool wait separately from server execution latency?
32. Should an unsubscribed `Mono<T>` already be counted as a logical operation?
33. What metric and idempotency risks arise when a cold `Mono` is subscribed to twice?
34. Why can `doOnNext(recordSuccess)` before transaction commit be wrong?
35. How does `doFinally` handle cancellation differently from `doOnSuccess`?
36. Is an empty completion on `Mono<Void>` a business not-found?
37. Should an infinite-tailing Change Stream `Flux` be measured for `"whole-stream success"`?
38. Why are event-level apply/ack metrics needed for CDC?
39. Can an HTTP OK bulk response still contain item failures?
40. When a 1,000-record batch has one failed item, how should request-level and item-level metrics be recorded?
41. Why can retries produce a high attempt error rate even when the logical error rate is low?
42. When computing attempt/logical ratios, why must transactions issuing multiple subcommands be handled separately?
43. Which metric labels cause high cardinality or PII leaks?
44. Why are query template IDs usually safer as labels than raw query strings?
45. How do counters, gauges, and histograms differ?
46. Why can't you compute overall p95 by averaging p95 across Pods?
47. Why must histogram buckets share matching schemas and units before aggregation?
48. What are the numerator and denominator of the logical technical failure rate?
49. How should unknown outcomes factor into an availability SLI if the API promises a confirmed result within three seconds?
50. How can valid business rejections still worsen the business completion rate?
51. Why does a cache read SLO differ from a payment commit SLO?
52. Under very low traffic, how can ratio-only error alerts become noisy?
53. When should a single unknown payment command trigger an immediate alert?
54. Through what feedback loop can a retry storm overload pools and databases?
55. How do you distinguish a missing MongoDB index from a client pool leak?
56. When Cassandra LWT conflicts climb while availability stays high, what should you investigate?
57. If Redis cache misses rise, why shouldn't you raise TTL indefinitely just to improve the dashboard?
58. When graph data is wrong despite high HTTP 200 rates, which correctness metrics detect it?
59. Why doesn't source revision lag automatically equal time lag?
60. What kind of failure occurred if a CDC checkpoint advanced before the sink committed?
61. Why can raw event payloads in logs/trace attributes leak sensitive information?
62. Should metric labels contain `operationId` to correlate retries?
63. How can trace sampling prevent a rare unknown commit from having a full trace?
64. When a transient technical error succeeds on retry, how should attempt and logical outcomes be recorded?
65. Does `@Transactional` on one datastore guarantee atomicity across MongoDB, Redis, Cassandra, and Neo4j?
66. If an operation committed at the source while Kafka/Neo4j projections lag, should the source logical outcome be flipped to failed?
67. Why shouldn't `ERROR_UNKNOWN` be turned into `FAILED_NOT_APPLIED` solely from a client timeout?
68. When the auth/policy service is unavailable, should queries run without tenant guards to avoid timeouts?
69. Do unit tests using fake repositories prove server transaction labels and LWT behavior?
70. What evidence is required before declaring an incident fully recovered?

## 25. Implementation Checklists and Conclusion

### 25.1. Process for Designing a Trustworthy Error Measurement System

```mermaid
flowchart TD
    A[Define business operation contract] --> B[Map driver result and exceptions]
    B --> C[Classify domain vs technical vs unknown]
    C --> D[Separate logical operation and attempt]
    D --> E[Choose metrics + controlled tags]
    E --> F[Instrument after correct commit boundary]
    F --> G[Add tracing/log redaction]
    G --> H[Define SLI/SLO and alerts]
    H --> I[Run fault injection and integration tests]
    I --> J[Publish dashboards and runbooks]
    J --> K[Reconcile correctness after incidents]
```

### 25.2. Taxonomy and Semantics Checklist

| Question | Required Evidence |
|---|---|
| Where are logical commands defined? | Business operation contract/operation ID |
| Are retry attempts measured separately? | Driver attempt counters and retry tests |
| Is missing data an error or expected? | `EXPECTED_ABSENT` vs. `BUSINESS_NOT_FOUND` per operation |
| Are LWT `false`/`matchedCount=0` conditions classified accurately? | Integration tests per datastore |
| Are duplicate IDs checked against payload/receipt? | Unique idempotency keys + conflict tests |
| Do unknown commits have a state machine/resolution? | Durable ledger, resolution metrics |
| Do transient errors use safe retry policies? | Retryability + idempotency reviews |
| Are business rejections measured separately? | Business condition counters/dashboards |
| Are permanent errors prevented from infinite retries? | Error taxonomy and retry filter tests |
| Do connection/schema/permission errors map cleanly? | Typed adapter classifier |
| Are domain states kept separate from HTTP status codes? | API-to-operation outcome contract |

### 25.3. Instrumentation Checklist

| Question | Evidence |
|---|---|
| Is the logical metric recorded once at terminal? | Observer unit tests / attempt counts |
| Is success recorded **after commit confirmation**? | Transaction integration tests |
| Does `Mono.empty` use the contract-aligned outcome? | Reactive observer tests |
| Is cancellation observed without assuming rollback? | Cancellation/unknown resolution tests |
| Are driver auto-metrics free of double counting? | Meter inventory and instrumentation review |
| Do latency timers use a monotonic clock? | `System.nanoTime` or Micrometer `Timer` |
| Is retry latency included in logical duration? | Backoff/fault-injection tests |
| Do histograms have matching buckets and bounded labels? | Prometheus scrape + p95 queries |
| Are unbounded IDs excluded from metrics? | Cardinality regression tests |
| Do logs/traces apply redaction and sampling? | Security tests |
| Are DB pool/queue/batch/CDC metrics present? | Live dashboard verification |

### 25.4. Per-Store Checklist

| Datastore | Signals That Must Be Distinguished |
|---|---|
| **MongoDB** | Find absent, duplicate keys, matched vs. modified, transient transactions, unknown commits, cursor/resume errors |
| **Redis** | `GET` nil vs. timeout, `SET NX` false vs. connection error, `DEL 0`, TTL/evictions, Redis Streams pending/reclaim |
| **Cassandra** | `SELECT` absent, LWT `wasApplied` false, `ReadTimeout`/`WriteTimeout`/`Unavailable`, CL policies, hot partitions, CDC raw pressure |
| **Neo4j** | `MATCH` absent, `MERGE` no-op, constraint violations, transient transaction retries, pool waits, graph fan-out |
| **Cross-store** | Source commit vs. projection lag, pending outboxes, DLQs, stale revisions, tombstones, reconciliation |

### 25.5. Dashboard, Alerting, and Operations Checklist

1. Panel for **logical technical failures** by store/operation/template.
2. Panel for **driver attempt errors** and retry amplification.
3. Business conflicts, not-found counts, and cache misses displayed **separately**.
4. Unknown detected/pending/resolved counts and oldest pending age tracked.
5. Latency p50/p95/p99 properly scoped by operation, buckets, and histogram aggregation.
6. Pool saturation, queue age, hot partitions/graph queries monitored.
7. Projection lag and data correctness metrics tracked alongside HTTP success.
8. Clear SLO denominators and business/reliability contracts documented.
9. Alerts account for traffic volume, multi-window burn, and business criticality.
10. Alerts include owners, runbooks, and correlated diagnostic metrics.
11. Logs/traces exclude raw credentials, PII, and operation IDs under public labels.
12. Runbooks cover lost ACKs, duplicate deliveries, missing projections, and expired token histories.
13. Regression tests catch misclassifications after refactoring, fallbacks, or retry changes.
14. Post-incident checks verify **authoritative data sources and final correctness**, not just error rates returning to 0.

### 25.6. Quick Decision Table Based on Observed Signals

| Signal from Driver/Application | Do Not Conclude | Outcome / Action to Take |
|---|---|---|
| Redis `GET` nil | "Redis failed" | Cache miss / expected absence; fall back if needed |
| Mongo `findOne` null | "Mongo is unavailable" | Domain not-found per contract |
| Mongo duplicate `E11000` | "Command definitely failed" | Resolve uniqueness, receipt/payload |
| Mongo commit unknown | "Not committed" | Unknown + reconciliation |
| Mongo update `matched=0` | "Database timeout" | Not-found / optimistic conflict |
| Cassandra LWT not applied | "Cassandra outage" | Domain precondition conflict/replay |
| Cassandra write timeout | "Write had no effect" | Unknown outcome / idempotency |
| Neo4j `MERGE` `created=0` | "Graph write failed" | Check invariant / anchor |
| Neo4j no node | "Source entity does not exist" | Domain not-found or projection lag |
| HTTP 200 with fallback | "All dependencies are healthy" | Separate attempt errors and degraded mode |
| Batch request success | "Every item succeeded" | Inspect per-item outcomes |
| CDC no new events | "Consumer died" | Check source activity/progress |
| User cancels HTTP | "Write rolled back" | Track cancel and reconcile if already sent |

### 25.7. Principles to Remember

1. **Measure at the right unit:** one logical business command may span multiple driver attempts; keep both views and never mix denominators.
2. **Exception-free results still carry business meaning:** Redis nil, Cassandra LWT false, Mongo `matched=0`, and Neo4j no-ops must be interpreted per contract.
3. **One exception alone does not tell the whole story:** a Mongo duplicate key can be an idempotent replay, a domain conflict, or a bug; classifiers need context.
4. **An unknown write is not a guaranteed failed write:** timeouts/lost commit ACKs require stable operation IDs and reconciliation.
5. **Business rejections differ from technical failures, yet can still be critical:** keep separate SLIs/alerts for availability, domain health, and business completion.
6. **Never mark success before transaction commit:** intermediate Reactor `onNext`, HTTP responses, or driver ACKs do not guarantee confirmed final state.
7. **Measure retry amplification, saturation, and correctness too:** a dashboard showing only HTTP 200s or exceptions hides degraded modes and stale/duplicate data.
8. **Low-cardinality metrics, controlled logs/traces:** use stable operation/template/outcome enums; keep raw IDs, connection URIs, and user data out of labels.
9. **Define SLOs from user and data contracts:** authoritative sources, deadlines, data freshness, and commit certainty determine good vs. bad events.
10. **Test real failure modes:** timeouts, failovers, duplicates, LWT false, missing graph anchors, Redis disconnects, retries/cancellations, and lost ACKs—not just mocked successes.

**Conclusion:** Operational observability for a Java platform accessing MongoDB, Redis, Cassandra, and Neo4j cannot rely on a single aggregate error chart. A trustworthy instrumentation program must separate **operation types, logical commands vs. driver attempts, business conditions vs. technical failures, and confirmed results vs. unknown outcomes**, while tracking retries, resource usage, latency, and cross-store data drift. Through **a unified taxonomy, cardinality-bounded Micrometer/OpenTelemetry instrumentation, denominator-accurate SLIs/SLOs, runbook-linked alerts, and fault-injection testing**, operations teams can identify when the system is truly unavailable, when business conditions are behaving normally, and when state reconciliation is required to safeguard data correctness.
