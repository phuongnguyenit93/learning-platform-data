# Configuring Per-Operation Consistency Level, Timeout, and Idempotency

A Java API writes status `COMPLETED` to Cassandra and then receives a timeout. Was the data rolled back so it can be retried immediately? **No.** Some replicas may have received the mutation while the client did not receive enough acknowledgments to satisfy the **consistency level (CL)**. If the operation is a counter increment, retrying can add the point **twice**. If a subsequent read uses a weaker CL, it may also observe stale data. Therefore, consistency level, timeout, and retry safety must be designed **together, per operation**.

This lesson belongs to the **Java and Cassandra** chapter of the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module: Java applications accessing MongoDB (document), Redis (key–value), Cassandra (wide-column), and Neo4j (graph), while evaluating indexing, consistency, transactions, scaling, and errors. Content focuses on **Apache Cassandra Java Driver 4.x**, with package `com.datastax.oss.driver.api`. Examples of CL, timeouts, and configuration are **illustrative** policies, not optimal settings for every cluster. Adjust them based on replication factor (RF), datacenter, schema, version, and SLOs.

> **Core takeaway:** `setConsistencyLevel` decides how many replicas must acknowledge; `setTimeout` caps wait time; `setIdempotent` declares whether a statement can be re-sent repeatedly without corrupting business state. **None of these options substitutes for the other two.**

## 1. Distinguishing Three Decisions of a Cassandra Call

| Decision | Question to Answer | What It Does Not Guarantee |
| --- | --- | --- |
| **Consistency level** | How many replicas must respond for the operation to count as satisfied? | Does not make a query with the wrong partition key fast; does not create cross-store transactions |
| **Timeout** | When does the driver/coordinator stop waiting for a result? | Does not prove the mutation did not execute; does not roll back |
| **Idempotency** | Does sending the same command again produce extra effects? | Does not automatically enforce dedupe across HTTP, queues, or consumers |

Consider three statements:

```sql
-- Pure read by full primary key: usually safe to retry.
SELECT state, version
FROM progress_by_user_course
WHERE tenant_id = 't1' AND user_id = 'u42'
  AND course_id = 'c17' AND lesson_id = 'l03';

-- Setting state: must evaluate timestamps, TTL, and concurrent writes.
UPDATE progress_by_user_course
SET state = 'COMPLETED'
WHERE tenant_id = 't1' AND user_id = 'u42'
  AND course_id = 'c17' AND lesson_id = 'l03';

-- Counter: repeating may increment twice.
UPDATE completed_counts
SET total = total + 1
WHERE tenant_id = 't1' AND course_id = 'c17';
```

Marking `setIdempotent(true)` on a normal SELECT is reasonable, yet valid for mutations only when **proven** that repetition causes no harmful effect. The driver does not analyze statements to infer business intent such as "award one point per submission".

```mermaid
flowchart TD
  A["Receive operation from Java"] --> B{"Read or write?"}
  B -->|Pure read| C["Choose CL, timeout, idempotent=true"]
  B -->|Write| D["Analyze effect if run twice"]
  D --> E{"Guaranteed no duplicate effect?"}
  E -->|With proof| F["Conditionally idempotent"]
  E -->|No / unclear| G["Idempotent=false, needs reconciliation"]
  C --> H["Retry/speculation per policy and deadline"]
  F --> H
  G --> I["No blind retries, handle UNKNOWN_OUTCOME"]
```

## 2. Consistency Level and Replication Factor

Cassandra routes by **partition key** to the partition's replica group. RF specifies the expected number of replicas per strategy and datacenter. CL specifies the acknowledgment level required from replicas as defined by that CL.

Example for a datacenter named `dc1` with RF=3:

```sql
-- Syntax DDL illustration only; do not alter production keyspaces arbitrarily.
CREATE KEYSPACE learning WITH replication = {
  'class': 'NetworkTopologyStrategy',
  'dc1': 3
};

CREATE TABLE learning.progress_by_user_course (
    tenant_id text,
    user_id text,
    course_id text,
    lesson_id text,
    state text,
    version bigint,
    updated_at timestamp,
    PRIMARY KEY ((tenant_id, user_id, course_id), lesson_id)
);
```

| Consistency Level | Semantics to Remember |
| --- | --- |
| `ONE` | One replica responds per CL scope; reads can be stale when replicas lag |
| `LOCAL_ONE` | One replica in the local DC responds |
| `TWO` | Two replicas respond per supported CL semantics |
| `QUORUM` | Majority of total RF across the applicable scope; may involve multiple DCs |
| `LOCAL_QUORUM` | Majority of replicas in the local DC; for RF=3, requires **2** replicas in that DC |
| `ALL` | All replicas in the required scope; hurts availability if any replica fails |
| `EACH_QUORUM` | Quorum in each DC for supported operations, especially writes |
| `SERIAL` / `LOCAL_SERIAL` | Consensus level for the **LWT** phase, not a default read/write level for all statements |

With RF=3 in `dc1`, a `LOCAL_QUORUM` write receiving 2 responses in `dc1` can return success even while the third replica is slow. That **does not mean** the third replica is already updated, or that replicas in other DCs have caught up.

### 2.1. Intersection Condition and Limits of Quorum Reasoning

With RF `N` within a uniform replica scope, the classic condition is:

\[
R+W>N
\]

For example, `N=3, W=2, R=2`: the replica sets responding to reads and writes must share at least one overlapping replica. Still, do not immediately conclude **every Cassandra read is linearizable**: you must also consider timestamps, concurrent writes, replica conflict resolution, tombstones, DC-scoped consistency, and LWT.

Specifically, `LOCAL_QUORUM` in `dc1` and a `LOCAL_ONE` read in `dc2` **have no guaranteed overlap** under local quorum reasoning. Never confuse "quorum in one DC" with "globally latest data".

### 2.2. Stronger CL Is Not Automatically Safer in Every Respect

`ALL` demands more replicas, so it can fail just because one replica is unresponsive; `LOCAL_ONE` can preserve higher availability during certain outages, at the cost of higher stale-read risk. These are **trade-offs among freshness, latency, and availability**, not a ranking where "a higher level is always more correct".

## 3. Multi-Datacenter: Local vs. Global Scope

Suppose `dc1` and `dc2` each have RF=3. An application in `dc1` writes with `LOCAL_QUORUM`; it only requires acknowledgments from `dc1` without waiting for `dc2`. Immediately afterward, an application in `dc2` reads with `LOCAL_ONE`: the chosen replica may not have received the update yet.

```mermaid
flowchart LR
  J["Java API in dc1"] --> C["Coordinator dc1"]
  subgraph DC1["dc1, RF=3"]
    A["Replica A"]:::a
    B["Replica B"]:::a
    D["Replica C"]:::a
  end
  subgraph DC2["dc2, RF=3"]
    E["Replica D"]
    F["Replica E"]
    G["Replica F"]
  end
  C --> A
  C --> B
  C --> D
  A -. "replicate to dc2" .-> E
  B -. "replicate to dc2" .-> F
  D -. "replicate to dc2" .-> G
  classDef a fill:#c9e7ff,color:#111
```

The diagram only illustrates replica scope, not physical topology, dispatch order, or exact replicas contacted by the coordinator. In multi-DC designs, determine:

- Are `CqlSession`'s local DC and client routing configured accurately?
- Which APIs need freshness within **the same DC**, and which need cross-region consistency?
- Are degraded responses or stale feeds permitted when one DC is isolated?
- If CL cannot be met, is downgrading permitted? **Never silently downgrade CL** when the product disallows it.
- Does cross-region latency fit HTTP deadlines, or must the read architecture change?

## 4. Set Policy per Operation, Not One CL for the Whole Service

| Operation | Reference CL | Reference Timeout | Idempotency | Error Response |
| --- | --- | --- | --- | --- |
| `progress.findOne` | `LOCAL_QUORUM` | 700 ms | `true` | Bounded retry within deadline; timeout is not not-found |
| `activityFeed.readPage` | `LOCAL_ONE` when staleness allowed | 500 ms per page | `true` | Return degraded/freshness metadata when appropriate |
| `progress.writeSnapshot` | `LOCAL_QUORUM` | 900 ms | Only when proven safe | Timeout → reconcile |
| `counter.increment` | `LOCAL_QUORUM` | 800 ms | **false** | No automatic retries to avoid double-counting |
| `progress.casVersion` | Ordinary `LOCAL_QUORUM` + serial `LOCAL_SERIAL` | 2 seconds | Not by default | Distinguish `[applied]=false` from unknown outcome |
| `report.rebuild` | Per workload/job budget | Per batch | Per mutation | Dedicated checkpoints, idempotency, and bulkhead |

**Numbers are illustrative only**; base them on p95/p99, replica count, RF, topology, and product requirements. For recommendation caches, a few seconds of staleness may be acceptable; for confirming lesson completion or checking access permissions, lowering CL can introduce wrong behavior.

### 4.1. Indexing and Access Patterns Still Matter

CL cannot turn `SELECT WHERE state='COMPLETED' ALLOW FILTERING` into a point lookup. Queries require the **full partition key** matching the schema. On the sample table, the partition key is `(tenant_id,user_id,course_id)`; `lesson_id` is a clustering column. Omitting `course_id` from the predicate is not an efficient "prefix index scan" like in some SQL engines.

## 5. Configuring Cassandra Java Driver 4.x

`CqlSession` represents the logical connection to Cassandra, managing driver metadata, node pools, routing, and I/O resources. Create it once per service lifecycle.

```java
import com.datastax.oss.driver.api.core.CqlSession;
import java.net.InetSocketAddress;

// Composition root / Spring bean, do not place inside each HTTP request:
CqlSession session = CqlSession.builder()
    .addContactPoint(new InetSocketAddress("127.0.0.1", 9042))
    .withLocalDatacenter("dc1")
    .withKeyspace("learning")
    .build();
// Close session on application shutdown.
```

In production, use real contact points, credentials, TLS, and local DC. Never hardcode secrets. When the driver connects to a multi-node cluster, a seed contact point **does not mean** only that node will execute every statement.

### 5.1. Defaults via HOCON

```hocon
datastax-java-driver {
  basic {
    request {
      consistency = LOCAL_QUORUM
      timeout = 2 seconds
      default-idempotence = false
    }
  }
}
```

`application.conf` is loaded by the driver per the environment's configuration mechanism. Verify exact options, defaults, and precedence for the Driver 4.x release in use. You can organize **execution profiles** per operation group and **per-statement overrides** for special paths. Never set `default-idempotence = true` service-wide and assume every mutation is safe.

### 5.2. Per-Statement Override

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import java.time.Duration;

BoundStatement read = findProgress.bind(
        "t1", "u42", "c17", "l03")
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .setTimeout(Duration.ofMillis(700))
    .setPageSize(50)
    .setIdempotent(true);
```

`findProgress` is a previously prepared `PreparedStatement`. Driver 4 uses immutable statements returning a new object on changes, so **capture the return value of `set...`**; never call `read.setTimeout(...)` and discard its result when the code requires the reconfigured statement.

Statements with different policies belong in distinct repository methods; never accept arbitrary CL or CQL strings from HTTP requests.

## 6. Pure Reads from Java: Idempotent with Bounded Retries

Reading status by full primary key:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import java.time.Duration;

PreparedStatement findProgress = session.prepare("""
    SELECT state, version, updated_at
    FROM progress_by_user_course
    WHERE tenant_id = ?
      AND user_id = ?
      AND course_id = ?
      AND lesson_id = ?
    """);

Row row = session.execute(
    findProgress.bind("t1", "u42", "c17", "l03")
        .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
        .setTimeout(Duration.ofMillis(700))
        .setIdempotent(true)
).one();

if (row == null) {
    // No row in read result; this is NOT a timeout.
} else {
    String state = row.getString("state");
    long version = row.getLong("version");
}
```

For pure `SELECT`s, resending causes no side effects, so `setIdempotent(true)` is usually appropriate. Still, whether the driver retries depends on the retry policy, exception type, and remaining time. This flag **does not promise** every read will always be retried.

### 6.1. Read Consistency Is Part of the Write–Read Path

If `write CL = LOCAL_ONE` and `read CL = LOCAL_ONE`, two calls can hit different replicas, risking stale reads. When both writes and reads use `LOCAL_QUORUM` in the same RF=3 DC, acknowledging replica sets overlap, improving freshness guarantees, yet **do not automatically** yield isolation, global ordering, or linearizability across competing writers.

For data involving timestamp conflicts, TTLs, or tombstones, you must still understand how Cassandra reconciles versions. When an API requires cross-DC read-your-writes, choosing `LOCAL_QUORUM` independently in two DCs is not enough to claim a shared fresh observation point.

## 7. Snapshot Writes: Same Statement Is Not Necessarily Retry-Safe

Cassandra `UPDATE` typically carries upsert semantics for the matching key's row:

```sql
UPDATE progress_by_user_course
SET state = 'COMPLETED'
WHERE tenant_id = 't1'
  AND user_id = 'u42'
  AND course_id = 'c17'
  AND lesson_id = 'l03';
```

Repeating a value looks superficially like a no-op. Yet Cassandra mutations carry **write timestamps**; if each attempt gets a different timestamp, a late retry can overwrite a newer update from another client via last-write-wins. Any TTL can also be refreshed when the operation replays.

```text
T0: A wants state=COMPLETED; first attempt sends then times out.
T1: B updates state=REVIEWED with a newer timestamp.
T2: A resends SET state=COMPLETED as a new statement.
T3: With the newly assigned timestamp, A's stale update
    can beat B's REVIEWED state.
```

Thus "SET the same value" **is not enough** to prove idempotency across all concurrent histories. You must define versioning/ownership/timestamps, TTLs, and authoritative source state.

| Operation | How to Evaluate on Retry |
| --- | --- |
| Keyed SELECT | Usually idempotent |
| INSERT with same key and payload | Check timestamps, TTLs, concurrent writes |
| UPDATE setting a value | Not automatically safe when timestamps change |
| DELETE | New tombstones/timestamps can affect concurrent writers |
| UPDATE with TTL | Retries can push back expiration |
| Counter increment/decrement | **Not idempotent** |
| LWT CAS by version | Retry after unknown outcome needs reconciliation |
| Multi-mutation logged batch | Do not infer safety from the word "batch"; evaluate each mutation |

If the business guarantees a **single writer**, versioning, and consistent mutation management, a specific write pattern can be proven driver-idempotent. Document that assumption next to the method instead of tagging every `UPDATE` blindly.

## 8. Counters: Never Auto-Retry Increments

A CQL counter table:

```sql
CREATE TABLE completed_counts (
    tenant_id text,
    course_id text,
    total counter,
    PRIMARY KEY (tenant_id, course_id)
);

UPDATE completed_counts
SET total = total + 1
WHERE tenant_id = 't1'
  AND course_id = 'c17';
```

Java:

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import java.time.Duration;

PreparedStatement increment = session.prepare("""
    UPDATE completed_counts SET total = total + 1
    WHERE tenant_id = ? AND course_id = ?
    """);

session.execute(
    increment.bind("t1", "c17")
        .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
        .setTimeout(Duration.ofMillis(800))
        .setIdempotent(false)
);
```

If Java times out after some replicas applied the increment, **replaying it as a new operation can increment twice**. `setIdempotent(false)` keeps the driver policy from unsafe retries/speculation, yet does not stop HTTP clients or queue consumers from redelivering the same event.

For metrics requiring "count each lesson completion exactly once", maintain a **stable event ID, durable event source, and dedupe/reconciliation mechanism**. A bare counter does not guarantee exactly-once counts across unreliable networks. For financial invariants or high-value reward points, use a ledger/authoritative source with appropriate constraints.

## 9. Lightweight Transactions: Ordinary CL and Serial CL

**Lightweight transactions (LWT)** perform conditional mutations via consensus. Use them when two requests must not both mutate the same prior version.

```sql
UPDATE progress_by_user_course
SET state = 'COMPLETED', version = 8
WHERE tenant_id = 't1'
  AND user_id = 'u42'
  AND course_id = 'c17'
  AND lesson_id = 'l03'
IF version = 7;
```

Java Driver 4.x example:

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import java.time.Duration;

PreparedStatement cas = session.prepare("""
    UPDATE progress_by_user_course
    SET state = ?, version = ?
    WHERE tenant_id = ?
      AND user_id = ?
      AND course_id = ?
      AND lesson_id = ?
    IF version = ?
    """);

ResultSet result = session.execute(
    cas.bind("COMPLETED", 8L, "t1", "u42", "c17", "l03", 7L)
        .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
        .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL)
        .setTimeout(Duration.ofSeconds(2))
        .setIdempotent(false)
);

Row row = result.one();
if (row == null) throw new IllegalStateException("Missing LWT result");
boolean applied = row.getBoolean("[applied]");
```

These two settings are distinct:

- `LOCAL_SERIAL`: serial consistency scope for the LWT **consensus phase**.
- `LOCAL_QUORUM`: ordinary consistency of the mutation per related semantics and config.

`SERIAL`/`LOCAL_SERIAL` must not be used as a replacement CL for regular SELECT/UPDATE statements. LWT adds multiple round trips and contention, so it is not the default for all cache writes.

### 9.1. `[applied]=false` Is Completely Different from a Timeout

| Observed Result | Interpretation |
| --- | --- |
| `[applied]=true` | Condition met and mutation applied per LWT |
| `[applied]=false` | Condition unmet in a confirmed execution; not an outage |
| Timeout/connection error | **Unknown** whether the prior command applied |
| Retry after timeout returns `[applied]=false` | May be because the first attempt **already applied**; or another writer changed version |

Example: request A applied version 7 → 8 but lost the ACK. A retries, `IF version=7` now fails; if the API sees `false` and immediately returns `409 Conflict`, the user could be told it "failed" even though the original action succeeded.

**Solution:** store a stable `operationId` and enough payload/version to reconcile within a meaningful boundary; after timeout, re-read with suitable freshness and match `operationId` rather than just comparing state. Never mark every LWT idempotent simply because it has `IF`.

## 10. Timeouts Across Layers Do Not Cancel Commands

```mermaid
flowchart TD
  A["HTTP deadline"] --> B["Bulkhead / queue"]
  B --> C["Driver prepares and sends"]
  C --> D["Coordinator finds replicas per CL"]
  D --> E["Replicas execute and return ACK"]
  E --> F["Driver receives reply"]
  F --> G["Mapping / next page / HTTP response"]
```

| Timeout / Error Layer | Meaning |
| --- | --- |
| `BoundStatement.setTimeout` and `basic.request.timeout` | Driver limit on waiting for request execution |
| `ReadTimeoutException` | Coordinator failed to meet read reply requirement within deadline |
| `WriteTimeoutException` | Failed to meet write ack requirement within deadline; **write may have happened** |
| `UnavailableException` | Insufficient live replicas for CL at check time |
| `DriverTimeoutException` | Client exceeded driver wait limit; server may still be processing |
| `AllNodesFailedException` | Driver could not execute across attempted nodes; inspect specific causes |
| Overall HTTP deadline | Budget from receiving request to returning response, covering queue, retries, pagination, and fallbacks |

Calling `future.cancel(...)` or an HTTP client disconnecting **does not prove** Cassandra halted the mutation. Driver timeouts are a **client observation boundary**, not a distributed rollback across replicas.

### 10.1. Overall Budget and Retries

```text
HTTP Deadline:                  1,000 ms
Validation + mapping/response:    150 ms
Limiter/queue wait:                50 ms
Datastore budget:                 800 ms
  First attempt:                 <= 450 ms
  Backoff + jitter:              50-100 ms
  Next attempt:                  <= remaining time
Max: 2 attempts, ONLY when operation is retry-safe.
```

Never set an 800 ms timeout, run three attempts, and assume the total stays 1 second. If a query spans multiple pages, **each page** adds requests and latency; the overall deadline must cover all of them.

## 11. Retry Policy, Idempotency, and Speculative Execution

Driver 4.x supports retry policies; some deployments enable **speculative execution** to trim tail latency by sending extra attempts when commands run slowly. Both can multiply actual requests sent per logical request.

Implementation principles:

1. Declare `setIdempotent(true)` **only when** running the command multiple times is proven free of harmful effects.
2. Never assume `true` means "the driver must retry", or `false` means "no other layer will replay it".
3. Never blindly enable speculative execution for counters, LWTs, or non-idempotent mutations.
4. Count **retries across driver, service, gateway, HTTP client, and consumers**. 3x retries at multiple layers multiply load.
5. Use backoff + jitter, retry budgets, and overall deadlines; stop retrying when the cluster is overloaded.
6. When replicas cannot satisfy CL, downgrade CL only if **the business contract permits** and report status clearly.

### 11.1. Unsafe Retry Example

```text
T0: POST lesson complete sends counter+1.
T1: Cassandra applies mutation, but reply is lost.
T2: Driver skips retry because setIdempotent(false).
T3: HTTP client sees 503 and resends the entire POST.
T4: Counter+1 executes again.
```

Driver flags **cannot stop HTTP client retries**. You need a stable `operationId`/event ID and business-layer deduplication. The more side effects a write triggers, the more you should separate the authoritative write path from replayable read-model updates.

## 12. Classify Errors by Meaning, Not Just Exception Name

| Symptom | Category | Action |
| --- | --- | --- |
| SELECT returns 0 rows | Valid data result | Return not-found/empty per contract |
| LWT `[applied]=false` | Conflict/unmet condition | Do not report cluster down; reconcile if retried earlier |
| `ReadTimeoutException` | Read failed to meet CL in time | Can retry idempotent SELECT if deadline remains |
| `WriteTimeoutException` | Write **outcome unknown** | Do not retry non-idempotent mutations; query state |
| `UnavailableException` | Insufficient replicas for CL | Investigate topology/CL; never silently downgrade CL |
| `AllNodesFailedException` | No responsive node found across attempts | Inspect network, credentials, TLS, topology, and retry load |
| `InvalidQueryException` | Invalid schema/query | Fix code/migration; infinite retries are wrong |
| Authorization/authentication error | Permissions/credentials | Fix config without leaking secrets |
| Overloaded/busy | Datastore or client overloaded | Bulkhead, backoff, load shedding |
| Overall timeout | Request budget exhausted | Stop new attempts; return appropriate error/unknown outcome |

For public APIs, never expose raw CQL containing sensitive data, node addresses, or stack traces. Classify via **exception types and metadata** for your driver version, not by parsing message strings. Never turn a write timeout into `NOT_FOUND` just because the client received no `ResultSet`.

## 13. Designing a Java Repository with Per-Operation Policies

Keep shared prepared statements, then configure `BoundStatement` per invocation:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import java.time.Duration;
import java.util.Optional;

record ProgressSnapshot(String state, long version) {}

final class ProgressRepository {
    private final CqlSession session;
    private final PreparedStatement findByKey;
    private final PreparedStatement compareAndSet;

    ProgressRepository(CqlSession session) {
        this.session = session;
        this.findByKey = session.prepare("""
            SELECT state, version FROM progress_by_user_course
            WHERE tenant_id=? AND user_id=? AND course_id=? AND lesson_id=?
            """);
        this.compareAndSet = session.prepare("""
            UPDATE progress_by_user_course SET state=?, version=?
            WHERE tenant_id=? AND user_id=? AND course_id=? AND lesson_id=?
            IF version=?
            """);
    }

    Optional<ProgressSnapshot> find(
            String tenant, String user, String course, String lesson) {
        Row row = session.execute(
            findByKey.bind(tenant, user, course, lesson)
                .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
                .setTimeout(Duration.ofMillis(700))
                .setIdempotent(true)
        ).one();
        return row == null ? Optional.empty()
            : Optional.of(new ProgressSnapshot(
                row.getString("state"), row.getLong("version")));
    }

    boolean completeIfVersion(
            String tenant, String user, String course, String lesson,
            long expectedVersion) {
        ResultSet rs = session.execute(
            compareAndSet.bind(
                "COMPLETED", expectedVersion + 1,
                tenant, user, course, lesson, expectedVersion)
                .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
                .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL)
                .setTimeout(Duration.ofSeconds(2))
                .setIdempotent(false)
        );
        Row row = rs.one();
        if (row == null) throw new IllegalStateException("Missing LWT result");
        return row.getBoolean("[applied]");
    }
}
```

**Sample limitation:** `completeIfVersion` returns `true/false` only upon receiving a **valid response**. On timeout, it throws; the service needs an `UNKNOWN_OUTCOME` branch to reconcile. The snippet does not yet persist an operation ID, so **it cannot automatically confirm that a post-timeout retry corresponds to the prior operation**. Never catch all exceptions and return `false`.

## 14. Paging and Full-Request Deadlines

A query reading monthly activity can span multiple pages:

```sql
SELECT event_id, occurred_at, event_type
FROM events_by_user_month
WHERE tenant_id=? AND user_id=? AND event_month=?;
```

Java Driver 4.x provides `AsyncResultSet` to read pages on demand:

```java
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import java.util.concurrent.TimeUnit;

// eventsByMonth is a PreparedStatement matching the partition key.
AsyncResultSet page = session.executeAsync(
    eventsByMonth.bind("t1", "u42", "2026-11")
        .setPageSize(100)
        .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_ONE)
        .setTimeout(java.time.Duration.ofMillis(500))
        .setIdempotent(true)
).toCompletableFuture().get(700, TimeUnit.MILLISECONDS);

for (var row : page.currentPage()) {
    // Map DTOs for the current page only.
}
if (page.hasMorePages()) {
    // fetchNextPage() when client needs more and overall deadline remains.
}
```

`setPageSize(100)` **does not** mean "the query reads only 100 rows"; every additional fetch adds work and latency. `get(700 ms)` in Java only bounds how long the caller waits for completion; **it does not prove the server stopped computing**.

Paging state must be used with the exact same query, schema/tenant, and driver mechanism; never let clients tamper with state or reuse tokens across tenants. Paging across concurrent writes/deletes **does not** form an immutable snapshot.

## 15. Batches, Multi-Partition Operations, and Cross-Store Data

Cassandra supports `BEGIN BATCH ... APPLY BATCH` with logged/unlogged variants, yet a batch **does not become an isolated SQL transaction** or a transaction spanning MongoDB, Redis, Cassandra, and Neo4j.

- **Same partition:** grouping mutations can be reasonable, while still evaluating size, consistency, and timeouts.
- **Multi-partition logged batch:** provides atomicity guarantees for mutations within supported scope with batchlog overhead; **does not** provide RDBMS-like transaction isolation.
- **Multi-partition unlogged batch:** do not use as a general speedup tool; it can worsen coordinator fan-out.
- **Counter batch:** increment mutations remain non-idempotent on replay.
- **Timed-out batch:** client outcome is unknown; you cannot assume all mutations rolled back.

When updating progress in an authoritative source and projecting to Redis cache, Cassandra activity feed, and Neo4j graph, use a **durable outbox + event ID + version**, with replay/dedup/reconciling consumers. `setIdempotent(true)` in the Cassandra driver never makes an entire cross-store workflow exactly-once.

## 16. Incident Matrix: Slow Replicas, Timeouts, and Unknown LWT Outcomes

When designing CL and retries, trace **concrete failure histories** instead of merely asking "which consistency level is best?".

| Incident | CL / Property | Observable in Java | What Not to Infer |
| --- | --- | --- | --- |
| One `dc1` replica slow, two healthy | RF=3, `LOCAL_QUORUM` | Receives responses from two replicas, succeeds | Third replica has definitely caught up |
| Two `dc1` replicas unreachable | RF=3, `LOCAL_QUORUM` | `Unavailable` or timeout | Should automatically downgrade to `LOCAL_ONE` to succeed |
| Some replicas write yet ACKs fall short | Write CL higher than ACKs received | `WriteTimeoutException` | **All replicas rolled back** |
| Write in `dc1`, immediate read in `dc2` | Write `LOCAL_QUORUM` `dc1`, read `LOCAL_ONE` `dc2` | May observe stale state | Write in `dc1` failed |
| LWT applies then reply drops | `LOCAL_SERIAL` + ordinary CL | Driver timeout; retry sees `[applied]=false` | First attempt never ran |
| Counter writes then times out | `total = total + 1`, non-idempotent | No clear ACK | Resending won't double-count |
| Pure SELECT times out | `setIdempotent(true)` | Exception; retryable per policy | Retrying is always safe for **cluster load** |
| Speculative SELECT hits another node | Idempotent read + speculative policy | Latency may improve | Speculative attempt uses zero extra resources |
| Reading partition with many tombstones | Full partition key supplied | p99/read timeouts still climb | Only changing CL fixes it without fixing model/TTL |
| Node rejects invalid query | Invalid CQL | `InvalidQueryException` | Retrying will fix the schema |
| Consumer applies v7 event after v8 | Writing snapshot to read model | Risk of regressing state | Cassandra understands business version order automatically |

**Resolution approach:** separate quorum unavailability, wait timeouts, conditional results, and business conflicts; each demands its own handler. On unknown write outcomes, **reconcile using stable keys, operation IDs, and versioned state** rather than resending non-idempotent mutations.

### 16.1. Recognizing Unknown Outcomes and Conflicting States

Example write path:

```text
POST /progress/complete
  operationId=op-900, expectedVersion=7
      |
      v
Cassandra LWT -> coordinator applies change to version=8
      |
      X  response lost, Java times out
      |
Java cannot tell for sure whether the command applied.
```

A sound handling policy:

1. Keep `operationId=op-900` unchanged; never mint a new ID on retry.
2. Record `UNKNOWN_OUTCOME`, rather than returning `NOT_FOUND` or claiming "definitely not applied".
3. Read back from a source with suitable freshness; verify `state`, `version`, and the stored `operationId` from the same mutation if schema supports it.
4. If intent and operation ID match, return the already-completed result; if another actor won, return conflict or hand off to reconciliation.
5. If still ambiguous or the store is unavailable, keep a pending-inspection state rather than issuing risky mutations.

Reading back **only `state=COMPLETED`** is insufficient to prove it was this caller's operation: another client could have set that state too. Cross-HTTP-retry idempotency requires actor/operation/payload-hash proof.

## 17. Observability: Track CL, Retries, and True Cost Beyond 5xx Counts

Break down metrics by **datastore, operation, CL, and DC**, avoiding high-cardinality labels like `userId` or `eventId`.

| Metric | Question Answered |
| --- | --- |
| `requestLatency p50/p95/p99` by operation/CL | Is LWT slower than reads; which DC concentrates issues? |
| `ReadTimeoutException` / `WriteTimeoutException` | Which requests missed response thresholds within deadline? |
| `UnavailableException` | Are live replicas missing or RF/CL mismatched? |
| `DriverTimeoutException` / pool wait | Is driver/client slow due to network, queue, or server? |
| `retries` and `retryBudgetExhausted` | Are multiple retry layers multiplying real request counts? |
| `speculativeExecutions` | Are extra read attempts cutting p99 or fueling overload? |
| `LWT applied=false rate`, `LWT latency` | Is contention/version conflict high? |
| `unknownWriteOutcomes` / `reconciliationCompleted` | How many writes had unknown outcomes, and were they resolved? |
| `inFlight`, `queueDepth`, `poolAcquireWait` | Are bulkheads/driver queues filling up? |
| `tombstonesScanned` / compaction backlog | Are read timeouts caused by accumulating TTL/deleted data? |
| `pagesFetchedPerRequest` / `fullRequestDuration` | Are APIs fetching more pages than budgeted? |
| `sourceCheckpoint` / read model lag | Is the Cassandra projection caught up with the authoritative source? |

### 17.1. Never Treat Raising Timeouts as a Universal Fix

If read p99 rises due to an oversized partition, increasing timeouts holds connections/threads longer and accumulates in-flight load, worsening degradation. If timeouts spike when a replica dies, investigate topology, retry policies, and CL. If LWTs frequently return `[applied]=false` under multi-writer contention, fix write partitioning or versioning rules rather than just bumping timeouts.

A sound operational loop:

1. Measure latency and errors separately for **reads, snapshot writes, counters, and LWTs**.
2. Define HTTP deadlines and reserve headroom for mapping/responses.
3. Size statement timeouts leaving room for queues and retries **when retryable**.
4. Cap in-flight counts and queues; stop slow commands from exhausting Java pools.
5. Enable speculative execution only on idempotent reads with measured benefit.
6. Test under replica loss, read-model lag, and hot partitions.
7. Alert on unknown outcomes and reconciliation success rates.

### 17.2. Log with Correlation IDs Without Leaking Data

Log `requestId` or `operationId` under controlled policies, along with operation kind, CL, deadline, and exception class. Never log raw credentials, tokens, PII, CQL populated with sensitive parameters, or full raw driver errors to clients.

## 18. Integration Testing and Fault Injection on Real Cassandra

Mocking thrown exceptions tests `catch` branches, yet fails to prove how many replicas Cassandra updated before timing out or how far another DC replicated. Maintain a dedicated lab environment matching RF, versions, topology, and data volume.

| Scenario | Test Setup | Expected Result |
| --- | --- | --- |
| RF=3, one replica down | Stop one replica in lab | `LOCAL_QUORUM` can still succeed with two healthy replicas |
| RF=3, two replicas down | Isolate two replicas | `LOCAL_QUORUM` fails; never falls back silently when disallowed |
| Cross-DC replication lag | Write locally, read from another DC before catch-up | Never claim cross-DC read-your-writes without guarantees |
| Counter sent twice | Replay same event ID | Exposes double-increment risk; policy enforces dedupe/reconcile |
| LWT applies then response drops | Controlled ACK drop | Retry may see `[applied]=false`; service reconciles properly |
| Stale writer retries after newer writer | Fix ordering of two changes | Does not regress business state |
| SELECT with speculative execution | Enable in scoped test | Measure extra attempts, load, and p99 improvement/regression |
| Multi-page query | Large partition with many results | Overall deadline and max pages strictly enforced |
| Heavy tombstones from TTL | Create/delete many rows in lab partition | Distinguish read amplification from CL errors |
| Hot partition | Concentrate high QPS on one partition key | Load bounded, p99 alerted, pool not exhausted |
| Read model vs. source version skew | Event v8 followed by late v7 | Consumer rejects applying stale version |
| Network timeout after mutation | Drop response between coordinator and Java | Does not report definite failure; enters unknown-outcome state |

**Never run fault injection in production** to verify lesson concepts. ACK-drop tests must record exact timing, which replicas received the mutation, coordinator responses, and reconciliation details. A single run showing no data loss **does not prove** all timeouts are safe.

### 18.1. Testing Version Logic Is Only Half the Problem

```java
record ProgressEvent(
    String eventId,
    long version,
    String state
) {}

static boolean shouldApply(long currentVersion, ProgressEvent incoming) {
    return incoming.version() > currentVersion;
}

// Illustrating strictly increasing version condition:
assert shouldApply(7, new ProgressEvent("e900", 8, "COMPLETED"));
assert !shouldApply(8, new ProgressEvent("e899", 7, "IN_PROGRESS"));
```

This checks Java logic, **not read–modify–write atomicity in Cassandra** when multiple workers update concurrently. Preventing two writers from reading version 7 and overwriting each other requires LWT, a single-writer-per-key pattern, or a fully designed ownership/versioning mechanism.

## 19. Exercise: Progress API, Counters, and Latest Activity

A learning platform has Cassandra RF=3 in `dc1`, Redis caching dashboards, MongoDB storing profiles/outbox in another flow, and Neo4j powering recommendations. Use cases:

- `GET /tenants/t1/users/u42/courses/c17/lessons/l03`: read state/version.
- `POST /tenants/t1/users/u42/courses/c17/lessons/l03/complete`: transition to COMPLETED when expectedVersion=7.
- `POST /courses/c17/completions/counter`: accept an event ID and increment completions by one.
- `GET /users/u42/activity?month=2026-11`: read the 20 latest events in the monthly partition.

An incident happens: an LWT completion **may have applied** yet Java timed out and the user clicked again; the counter was replayed twice by a consumer; and a dashboard reading from another DC's replica displayed an older version.

### 19.1. Practice Questions

1. With RF=3, why does `LOCAL_QUORUM` require 2 replicas in `dc1`? What happens if one replica dies?
2. Distinguish ordinary CL `LOCAL_QUORUM` from serial CL `LOCAL_SERIAL` in an `IF version=?`.
3. Write a `PreparedStatement` for SELECT by full primary key; set suitable timeout and idempotency.
4. Why should `counter increment` not be marked idempotent merely because consumers can receive duplicate messages?
5. On a post-write timeout, why is concluding "retry because it definitely did not write" wrong?
6. When an LWT retry gets `[applied]=false`, how do you distinguish your own prior request from another writer?
7. If writer B sets `REVIEWED` and then writer A retries `COMPLETED` with a newer timestamp, how can state change?
8. Given a 1-second HTTP deadline, are two attempts of 800 ms each appropriate?
9. When is `LOCAL_ONE` acceptable, and when does dropping from `LOCAL_QUORUM` break correctness?
10. Should speculative execution be enabled for SELECT? Why not enable it arbitrarily for counters?
11. Does `setPageSize(20)` guarantee reading at most 20 rows across the whole API and waiting only once?
12. When Cassandra's read model lags behind the MongoDB outbox, which version/checkpoint reveals stale data?
13. What fault injection tests validate lost ACKs, replica loss, hot partitions, and LWT contention?
14. Build an operation policy table specifying CL, timeout, idempotency, retries, and reconciliation path.

### 19.2. Reference Guidance

- Use **full partition keys** and `PreparedStatement` for point reads. Pure reads usually use `setIdempotent(true)`; writes must evaluate timestamps, TTLs, and concurrency.
- `LOCAL_QUORUM` with RF=3 requires two replicas in the local DC. Higher CL can shrink stale-read windows at the cost of availability during replica failures.
- LWT needs serial CL for consensus; `[applied]` is a conditional outcome, whereas timeout is an unknown outcome.
- Counters risk double-counting on retries; stable event IDs and authoritative sources/replay handle exactness at the business layer.
- Retries must fit inside the **overall deadline**, avoiding driver + gateway + consumer stacking attempts.
- Use versions and `operationId` to reconcile; never treat `state=COMPLETED` alone as sole proof.
- Separate Cassandra read-model metrics from Redis cache lag and MongoDB outbox flows; never equate a Cassandra ACK with a cross-store transaction.

## 20. Pre-Release Checklist

1. **Intent:** is the operation a read, snapshot write, counter, LWT, or batch? What happens if replayed?
2. **Partition:** does the query bind the full partition key and proper clustering, avoiding uncontrolled `ALLOW FILTERING`?
3. **Replication:** are RF, local DC, topology, and replica health verified?
4. **CL:** is `LOCAL_ONE`/`LOCAL_QUORUM`/etc. documented per operation and freshness SLO?
5. **Serial CL:** do LWTs use `SERIAL`/`LOCAL_SERIAL` matching scope and requirements?
6. **Timeouts:** are driver timeout, coordinator read/write timeout, and HTTP deadline distinguished?
7. **Idempotency:** have timestamps, TTLs, DELETEs, counters, CAS, and external side effects been evaluated?
8. **Retries:** do driver, service, gateway, and consumers share a total retry budget with backoff/jitter?
9. **Speculation:** enabled only for operations proven safe, with extra-load metrics?
10. **Unknown outcomes:** after a write timeout, are `operationId` and a sufficiently fresh reconciliation path in place?
11. **Results:** are 0-row SELECT, LWT `[applied]=false`, and driver exceptions kept distinct?
12. **Paging:** are page size, max rows, overall deadline, and tenant-bound paging state clear?
13. **Availability:** is there an approved degraded/fallback policy without silent CL downgrades?
14. **Data lifecycle:** how do TTLs, tombstones, compaction, repair, and event replay affect freshness?
15. **Observability:** are p95/p99, retries, speculation, unavailable, unknown writes, LWT conflicts, and lag measured?
16. **Testing:** tested with real RF, replica loss, lost ACKs, version races, and duplicate events?
17. **Security:** is tenant derived from auth context, queries parameterized, and secrets kept out of logs?
18. **Multi-store:** are Cassandra commits clearly separated from Redis/MongoDB/Neo4j updates?

## 21. Conclusion

**Consistency level, timeout, and idempotency are three complementary protection layers, never interchangeable.** Consistency level defines replica acknowledgment requirements; timeout defines how long client/coordinator waits; idempotency answers whether replaying the operation causes duplicate business effects. A `WriteTimeoutException` **does not prove** a mutation rolled back; a `LOCAL_QUORUM` read does not replace proper partition design; `setIdempotent(true)` does not make counter increments exact under replay.

In Java applications, **assign policies per Cassandra operation**: pure `SELECT`s can usually retry; snapshot writes must evaluate timestamps/TTLs/versions; counters must not retry blindly; LWTs need serial consistency and reconciliation on timeouts. When integrating MongoDB, Redis, and Neo4j, Cassandra CL policies still do not create cross-datastore transactions. Keeping business outcomes correct during failures requires stable event/operation IDs, authoritative sources, budgeted retry models, and testable recovery/reconciliation paths.

### Reference Documentation

- Apache Cassandra — Official documentation on replication, consistency, data modeling, and CQL: https://cassandra.apache.org/doc/latest/
- Apache Cassandra — CQL reference (conditional mutations and consistency levels): https://cassandra.apache.org/doc/latest/cassandra/developing/cql/
- Apache Cassandra Java Driver — Versioned docs maintained by Apache: https://apache.github.io/cassandra-java-driver/
- Java Driver 4.17 (`com.datastax.oss.driver.api` namespace): https://docs.datastax.com/en/developer/java-driver/4.17/
- Apache Cassandra — Operations, repair, and observability docs: https://cassandra.apache.org/doc/latest/cassandra/managing/
