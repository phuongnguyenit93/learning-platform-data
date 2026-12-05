# Statement Fetch Size, Consistency, Timeout, and Idempotence

## Learning objectives

After this lesson, you can:

- Use `PreparedStatement`, `BoundStatement`, and `CqlSession` in Apache Cassandra Java Driver 4.x; distinguish preparing a statement from binding parameters per request.
- Explain how `setPageSize(…)` controls fetch page size, differing from CQL `LIMIT` and API pagination cursors.
- Choose `setConsistencyLevel(…)` based on replication factor, local datacenter, SLA, latency, and business consistency requirements.
- Apply `setTimeout(…)` intentionally; distinguish driver, server, connection, and HTTP timeouts, especially when write outcomes are uncertain.
- Evaluate `setIdempotent(…)` before enabling retries or speculative execution, distinguishing statement idempotence from exactly-once business processing.
- Tune policies per statement or execution profile, understanding their relationship to `spring.cassandra.request.*` in Spring Boot.
- Recognize the impact of partition keys, clustering keys, paging, distribution, and query-driven table design on performance.
- Build tests covering replica loss, timeouts, duplicate writes, counters, TTLs, multi-page reads, and concurrent requests.

This lesson belongs to the **Prepared statement** chapter of **SPRING_DATA_CASSANDRA**: accessing Apache Cassandra via entity mapping, repositories, `CassandraTemplate`, and CQL. The parameters covered here are client-side policies for a statement and **do not replace data modeling**. To read quickly by customer and time, you still must design partition keys, clustering order, and read tables to fit the access pattern.

**Scope:** Code examples use Cassandra Java Driver 4.x (`com.datastax.oss.driver.api`) and compatible Spring Data Cassandra / Spring Boot versions. Framework configuration details change across versions; verify your project's dependencies and APIs before shipping to production.

## 1. PreparedStatement, BoundStatement, and CqlSession

CQL statements whose values vary across requests should be prepared once and bound per call:

~~~mermaid
flowchart LR
    A["CQL with ? markers"] --> B["session.prepare(cql)"]
    B --> C["Reused PreparedStatement"]
    C --> D["bind(customer A, month A)"]
    C --> E["bind(customer B, month B)"]
    D --> F["BoundStatement A + options"]
    E --> G["BoundStatement B + options"]
    F --> H["session.execute"]
    G --> H
    H --> I["Cassandra coordinator/replicas"]
~~~

| Component | Purpose |
| --- | --- |
| `CqlSession` | Cluster connection session, typically a shared bean managed by Spring Boot |
| `PreparedStatement` | Prepared CQL query and marker type metadata; should be reused |
| `BoundStatement` | A prepared statement bound with concrete values and execution options |
| `BoundStatementBuilder` | Builder for binding by name/position and setting multiple options |
| `ResultSet` / `AsyncResultSet` | Rows, page metadata, and execution info |
| `DriverExecutionProfile` | Named defaults for request timeout, page size, consistency, etc. |
| `CassandraTemplate` / repository | Spring Data object-mapping and data-access layer |

### 1.1. Query-driven table design before preparing

Suppose we need to read customer order history by month, newest first:

~~~sql
CREATE TABLE orders_by_customer_month (
    customer_id uuid,
    month_bucket text,
    created_at timestamp,
    order_id uuid,
    status text,
    total_amount decimal,
    PRIMARY KEY ((customer_id, month_bucket), created_at, order_id)
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    order_id ASC
);
~~~

The partition key is **`(customer_id, month_bucket)`**; the clustering columns are `created_at` and `order_id`. Valid query for a single partition:

~~~sql
SELECT order_id, created_at, status, total_amount
FROM orders_by_customer_month
WHERE customer_id = ?
  AND month_bucket = ?;
~~~

You cannot fix a query missing `month_bucket` by raising consistency, timeouts, page size, or preparing the statement. The essence of query-driven design is building tables for the questions you need to answer and keeping partitions sized and loaded appropriately.

### 1.2. Prepare once, bind per request

~~~java
import java.time.Duration;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.ConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;

public final class CustomerOrderReader {

    private final CqlSession session;
    private final PreparedStatement selectMonth;

    public CustomerOrderReader(CqlSession session) {
        this.session = session;

        this.selectMonth = session.prepare(
            "SELECT order_id, created_at, status, total_amount " +
            "FROM orders_by_customer_month " +
            "WHERE customer_id = ? AND month_bucket = ?"
        );
    }

    public ResultSet find(UUID customerId, String month) {
        BoundStatement bound = selectMonth
            .bind(customerId, month)
            .setPageSize(200)
            .setConsistencyLevel(ConsistencyLevel.LOCAL_QUORUM)
            .setTimeout(Duration.ofSeconds(2))
            .setIdempotent(true);

        return session.execute(bound);
    }
}
~~~

**Explanation:** `prepare` runs once when the adapter is created; `bind` produces a new statement for the request; each `setXxx` returns a new statement with the updated option. Never call `setPageSize(...)` and discard its return value, because the Driver 4.x statement API is **immutable**.

`PreparedStatement` can be reused across many requests, but allocate a fresh `BoundStatement` or builder per binding call. Never share and mutate the same builder across threads.

### 1.3. Do not prepare in a loop or concatenate values into CQL

~~~java
// Do not run on every request:
PreparedStatement p = session.prepare(
    "SELECT * FROM orders_by_customer_month " +
    "WHERE customer_id = ? AND month_bucket = ?");
BoundStatement b = p.bind(customerId, bucket);
~~~

The driver caches and manages prepared metadata, yet repeating `prepare` needlessly still adds overhead and complexity. Keep prepared queries fixed in the adapter rather than generating different query texts per value.

`?` markers bind **values**, not identifiers such as table or column names:

~~~sql
-- Do not use ? to replace a table name:
SELECT * FROM ? WHERE customer_id = ?;
~~~

If you need to read multiple tables with compatible schemas, pick the table name from a pre-provisioned **allowlist**, enforce authorization, and prepare each valid CQL query. Never take a client-supplied table name and concatenate it unchecked.

## 2. The four execution settings and precedence

| Setting | Driver 4.x API | Controls | What is NOT guaranteed |
| --- | --- | --- | --- |
| Fetch size | `setPageSize(int)` | Target result page size | `LIMIT`, `OFFSET`, or optimizing bad partition queries |
| Consistency | `setConsistencyLevel(ConsistencyLevel)` | Replica acknowledgment threshold/scope | ACID transactions or business CAS |
| Timeout | `setTimeout(Duration)` | Client-side request wait limit | That the server did not write on client timeout |
| Idempotence | `setIdempotent(Boolean)` | Metadata for safe retries / speculative execution | Exactly-once semantics or making a mutation idempotent |

Options set on `BoundStatement` can override defaults from an execution profile. Two bindings of the same prepared query **can carry different policies**. Tables, primary keys, and replication do not change when you adjust these options.

Example:

~~~java
BoundStatement interactive = selectMonth.bind(customerId, bucket)
    .setPageSize(50)
    .setTimeout(Duration.ofSeconds(2))
    .setConsistencyLevel(ConsistencyLevel.LOCAL_QUORUM)
    .setIdempotent(true);

BoundStatement export = selectMonth.bind(customerId, bucket)
    .setPageSize(500)
    .setTimeout(Duration.ofSeconds(10))
    .setConsistencyLevel(ConsistencyLevel.LOCAL_ONE)
    .setIdempotent(true);
~~~

`LOCAL_ONE` in the export example **only makes sense if the business accepts potentially stale data**. Never assume exports always tolerate weaker consistency than interactive APIs; financial reconciliation reports may demand stricter consistency.

## 3. Fetch size: page size is not LIMIT

### 3.1. One query can trigger multiple fetches

Suppose a partition returns 1,200 rows and the statement uses `setPageSize(100)`:

~~~text
CQL returns 1,200 rows
 |
 +-- page 1: up to ~100 target rows
 +-- page 2: up to ~100 target rows
 +-- ...
 +-- final page: remainder

Iterating the entire ResultSet can trigger multiple fetch requests.
~~~

Page size is a **target**, not a guarantee the server will always return that exact row count. Also, `session.execute(statement)` completing does not mean all 1,200 rows were downloaded upfront: the driver fetches subsequent pages via paging.

~~~java
ResultSet result = session.execute(
    selectMonth.bind(customerId, "2026-11").setPageSize(100));

for (Row row : result) {
    // With the synchronous API, iterating can auto-fetch later pages.
    System.out.println(row.getUuid("order_id"));
}
~~~

Import `Row` from `com.datastax.oss.driver.api.core.cql.Row`. If an API only needs the first page, **do not iterate the entire `ResultSet`** only to slice a small subset for the HTTP response.

### 3.2. Comparing LIMIT, page size, and paging state

~~~sql
SELECT order_id, created_at, status
FROM orders_by_customer_month
WHERE customer_id = ?
  AND month_bucket = ?
LIMIT 20;
~~~

- **`LIMIT 20`:** Caps the total number of rows the query can return under CQL semantics.
- **`pageSize=100`:** Target row count for a single fetch. With `LIMIT 20`, results will not suddenly expand to 100.
- **Paging state:** Continuation token tied to the exact bound query; not an arithmetic page offset.
- **HTTP cursor:** An API-level contract that may wrap paging state, bucket, access checks, and extra metadata.

With `LIMIT 1000` and `pageSize=100`, consuming the full result triggers roughly ten page fetches. With `LIMIT 20` and `pageSize=100`, results remain capped at 20 rows.

### 3.3. AsyncResultSet lets you process only the current page

~~~java
import java.util.concurrent.CompletionStage;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

BoundStatement bound = selectMonth
    .bind(customerId, "2026-11")
    .setPageSize(100)
    .setIdempotent(true);

CompletionStage<AsyncResultSet> pending =
    session.executeAsync(bound);

pending.thenAccept(page -> {
    for (Row row : page.currentPage()) {
        System.out.println(row.getUuid("order_id"));
    }

    if (page.hasMorePages()) {
        // Call page.fetchNextPage() when permitted to continue.
        // Handle CompletionStage chaining and async errors separately.
    }
});
~~~

`page.currentPage()` contains only rows from the current page; `fetchNextPage()` returns a `CompletionStage<AsyncResultSet>` for the next fetch. In production code, handle exceptions, cancellation, resources, and **backpressure** rather than fetching pages unboundedly.

### 3.4. Paging state must be bound to the query and its values

Never apply paging state from `customer_id=A` to `customer_id=B`. Never alter `WHERE`, `LIMIT`, bound values, or schema and assume an old token still works. Never treat the token as an incrementable offset number.

If exposing cursors to clients, design for:

1. Protecting tokens against tampering/forgery, or storing them server-side.
2. Binding the cursor to user, partition, filters, and data/schema version when needed.
3. Enforcing cursor TTLs and expired-token handling policies.
4. Enforcing page size bounds per request and per overall job.
5. Accounting for new rows appearing across pages under concurrent writes.

### 3.5. Choosing page size for your workload

| Smaller | Larger |
| --- | --- |
| Smaller payload per fetch | Fewer round-trips when processing many rows |
| Usually lowers peak RAM and per-page decoding cost | Can increase memory, network, and per-page processing time |
| May increase fetch count | Can worsen p99 tail latency with wide rows |
| Suits interactive APIs and large rows | Suits exports only when measured and bounded |

Numbers like 100, 200, or 500 in examples **are not universal optimal defaults**. Measure row width, UDT/collection size, network overhead, concurrency, partition size, tombstones, and p95/p99 latency. Raising page size never fixes a hot partition or `ALLOW FILTERING`.

## 4. Consistency: replica acknowledgment threshold

The keyspace's **Replication factor (RF)** specifies the target replica count; a statement's **consistency level (CL)** specifies the required acknowledgment threshold and scope.

Assume a cluster with RF = 3 in DC `dc1` and healthy nodes:

| CL | Responding replicas in typical case | Meaning |
| --- | ---: | --- |
| `LOCAL_ONE` | 1 in local DC | Faster in many cases, but may read an un-updated replica |
| `LOCAL_QUORUM` | 2 in local DC | Majority in local DC; higher availability requirement and cost |
| `QUORUM` | 2 across all DCs in a 1-DC setup | In a single-DC topology, numeric threshold matches local quorum |
| `ALL` | 3 | Sensitive to any single unresponsive replica |

~~~java
BoundStatement bound = selectMonth
    .bind(customerId, "2026-11")
    .setConsistencyLevel(ConsistencyLevel.LOCAL_QUORUM);
~~~

### 4.1. LOCAL_QUORUM in a multi-DC cluster

If a keyspace has `dc1:3, dc2:3`, a `LOCAL_QUORUM` write in `dc1` requires quorum in **`dc1`**, not waiting for `dc2` before replying to the client. Immediately afterward, a client reading in `dc2` at `LOCAL_QUORUM` **does not** get cross-DC read-after-write guarantees by default.

Also distinguish:

- Physical replicas of **one table** replicated by Cassandra.
- Tables `orders_by_id` and `orders_by_customer_month`, which are **two business read models** that may update at different times.
- LWT `IF ...` enforcing write conditions within its supported scope, separate from regular CL.

Raising the consistency level of two queries does not synchronize two separate tables or stop an older business revision from overwriting a newer one.

### 4.2. Limits of quorum intersection

In an ideal single-DC setup reading R replicas and writing W replicas, if `R + W > RF`, the two acknowledgment sets must overlap. With RF=3 and `LOCAL_QUORUM` for both reads and writes, `2+2>3`. Even so, this is not an absolute guarantee that every request sees the "latest value" under concurrent writes, timeouts, competing timestamps, or topology changes.

`LOCAL_QUORUM` with RF=1 still only requires one replica, providing zero fault tolerance despite having "quorum" in the name. Inspect actual RF and topology rather than choosing a CL just because its name sounds strong.

### 4.3. CL is not an ACID transaction

Example:

~~~sql
UPDATE orders_by_id
SET status = 'PAID'
WHERE order_id = ?;
~~~

Even when executed at `LOCAL_QUORUM`, a standard CQL command still upserts; it does not check that the prior status was `CREATED` or verify a revision. If another writer writes `CANCELLED`, the winner depends on timestamps and concurrency.

To enforce "transition only while status is CREATED," use a conditional update:

~~~sql
UPDATE orders_by_id
SET status = 'PAID', revision = 2
WHERE order_id = ?
IF status = 'CREATED' AND revision = 1;
~~~

Cassandra uses LWT for conditions; monitor `[applied]`, latency, and contention. For LWT, Java Driver also provides `setSerialConsistencyLevel(ConsistencyLevel.LOCAL_SERIAL)` or `SERIAL` specifically for the consensus phase. **Never set `SERIAL` as the regular consistency level for general statements.**

### 4.4. Do not downgrade CL merely to mask errors

When encountering `UnavailableException` or timeouts at `LOCAL_QUORUM`, check RF, live node count, local DC name, networking, coordinator logs, and SLAs. Dropping to `LOCAL_ONE` reduces replica response requirements while altering data consistency guarantees. Do so only under an explicitly approved degradation policy.



## 5. Timeout: a client-side wait limit, not a rollback

### 5.1. Distinguishing timeout layers

~~~java
BoundStatement statement = selectMonth
    .bind(customerId, "2026-11")
    .setTimeout(Duration.ofSeconds(2));
~~~

`setTimeout` limits how long the Java Driver waits for a request result. On timeout, **you cannot conclude that Cassandra did not process or apply the write**.

| Timeout | Scope | What to inspect |
| --- | --- | --- |
| Driver request | Client waiting for CQL response | Latency, retries, paging, coordinator |
| Connection | TCP/TLS/connection establishment | DNS, firewall, network, node health |
| Server read/write | Coordinator waiting for replicas | Consistency, RF, node load |
| HTTP/API | End-to-end application request | SLA, business logic, mapping, other dependencies |

A request can time out at the driver even though the mutation was applied. Conversely, the server can also return `ReadTimeoutException`/`WriteTimeoutException` before the client timeout expires. Classify exceptions by source instead of blindly increasing every timeout.

### 5.2. Write applied but response lost

~~~mermaid
sequenceDiagram
    participant API
    participant Driver
    participant Cassandra
    API->>Driver: INSERT order
    Driver->>Cassandra: Send mutation
    Cassandra->>Cassandra: Apply mutation
    Cassandra--xDriver: Response lost
    Driver-->>API: Timeout
    Note over API,Cassandra: Row may already be written
~~~

Blind retries can cause side effects:

- Standard `INSERT` acts as an upsert.
- Rewriting `USING TTL 3600` can extend the expiration window.
- Retrying an older revision can overwrite a newer business mutation if timestamps win.
- Counter increments can double-count.
- List appends can insert duplicates.
- `INSERT IF NOT EXISTS` can return `[applied] = false` on retry because the first attempt succeeded.

When exact outcomes matter, implement idempotency keys / request IDs, primary-key state checks, revision/CAS where appropriate, and reconciliation for uncertain outcomes.

### 5.3. Sizing timeouts to your SLA

For a 3-second API SLA, budget time for authentication, business logic, the driver, mapping, and response serialization. A 30-second DB timeout violates that budget; an overly tight timeout triggers false failures during p99 spikes.

For multi-page exports, a per-request timeout **does not bound total export duration**. Enforce job-wide deadlines, row/byte caps, concurrency limits, backpressure, and cancellation policies. Never raise timeouts to hide hot partitions, tombstones, or queries missing a partition key.

## 6. Idempotence: setIdempotent()

### 6.1. Definition

A statement is idempotent if re-sending the operation produces **no additional significant side effects** within the defined business context.

~~~java
BoundStatement read = selectMonth.bind(customerId, "2026-11")
    .setIdempotent(true);
~~~

`SELECT` does not modify data and is normally idempotent. Two reads may observe different state under concurrent writes, but the act of reading itself creates no mutation.

**`setIdempotent(true)` is a hint to the driver**; it does not magically make CQL idempotent, guarantee exactly-once execution, or automatically enable all retries. Retry policies, speculative execution policies, and error types still decide whether extra attempts happen.

### 6.2. Evaluating operations individually

| Statement | Idempotency | Notes |
| --- | --- | --- |
| `SELECT ... WHERE full_partition_key = ?` | Usually `true` | Causes no side effects |
| `INSERT` with same key and scalar values | Possibly | Consider concurrent writers and timestamps |
| `UPDATE ... SET status = 'PAID'` | Depends on business logic | Stale retry could overwrite newer state |
| `INSERT ... USING TTL 3600` | Use caution | Retry refreshes TTL |
| `UPDATE views = views + 1` (counter) | **false** | Retries double-count |
| `UPDATE actions = actions + [?]` (list append) | **false** | Inserts duplicates |
| `INSERT ... IF NOT EXISTS` | Do not assume for whole workflow | Timeouts, `[applied]`, and request IDs |
| CQL write followed by sending email/event | Cannot judge from CQL alone | Downstream side effects exist |

Cassandra resolves write conflicts by **cell-level timestamp**, without comparing business revisions automatically. A statement with fixed values might be idempotent with a single writer, yet unsafe with multiple writers advancing state.

### 6.3. Non-idempotent counter example

~~~sql
CREATE TABLE page_views (
    page_id uuid PRIMARY KEY,
    views counter
);
~~~

~~~java
PreparedStatement increment = session.prepare(
    "UPDATE page_views SET views = views + 1 WHERE page_id = ?"
);

BoundStatement step = increment.bind(pageId)
    .setIdempotent(false)
    .setTimeout(Duration.ofSeconds(2));

session.execute(step);
~~~

If the initial request succeeded on the server but the response was lost, retrying increments the counter again. Neither `PreparedStatement` nor `LOCAL_QUORUM` deduplicates additions. When each event must be counted exactly once, deduplicate at the event/aggregation layer.

### 6.4. List appends and TTL

~~~sql
UPDATE session_history
SET actions = actions + ['LOGIN']
WHERE session_id = ?;
~~~

With `actions list<text>`, retrying an append can add duplicate elements. For unbounded histories, model an event table keyed by user/time bucket with a stable event ID instead of growing a huge collection.

Writing the same value with `USING TTL 3600` a minute later also extends expiration time. "The final value looks the same" **is not enough** to prove idempotence.

### 6.5. Tools serving different guarantee levels

~~~text
setIdempotent(true): metadata letting the driver decide extra attempts
requestId          : identifier for a retried API command
IF NOT EXISTS      : prevents conditional duplicate row creation
revision + CAS     : prevents out-of-order business state transitions
event deduplication: prevents duplicate downstream side effects
~~~

No single statement flag guarantees end-to-end exactly-once semantics.

## 7. Retries, speculative execution, and reconnection

| Mechanism | Trigger | Trade-off |
| --- | --- | --- |
| Retry policy | Failed attempt matching policy rules | Sends extra requests; repeats side effects if unsafe |
| Speculative execution | Slow request; policy allows parallel attempt | Adds load; can increase contention |
| Reconnection policy | Node/connection lost; driver reconnects | Does not resolve ambiguous business workflows |

A statement marked idempotent **may become eligible** for retries or speculative execution; there is no guarantee every exception is retried. When enabling speculative reads, monitor p95/p99, speculative attempt counts, request rate, in-flight pool usage, CPU/I/O, and cluster tail latency; if the whole cluster is overloaded, extra attempts make things worse.

Do not mechanically multiply a 2-second timeout by attempt count to estimate total time. Per-attempt deadlines and policies vary by version; enforce SLAs at the API/job layer.

## 8. Named bind markers and BoundStatementBuilder

~~~java
PreparedStatement prepared = session.prepare(
    "SELECT order_id, created_at, status " +
    "FROM orders_by_customer_month " +
    "WHERE customer_id = :customer_id " +
    "AND month_bucket = :month_bucket"
);

BoundStatement bound = prepared.boundStatementBuilder()
    .setUuid("customer_id", customerId)
    .setString("month_bucket", "2026-11")
    .setPageSize(200)
    .setConsistencyLevel(ConsistencyLevel.LOCAL_QUORUM)
    .setTimeout(Duration.ofSeconds(2))
    .setIdempotent(true)
    .build();

ResultSet result = session.execute(bound);
~~~

Named markers reduce parameter ordering bugs, though bound Java types must still match CQL types. With `?` markers, `prepared.bind(v1, v2)` is concise. You do not need to re-prepare when only changing statement execution options.

Never share and mutate one builder across threads; create a separate statement per request. Never interpolate table names or user values directly into CQL strings.


## 9. Execution profiles and default settings

When a statement **does not** explicitly set page size, consistency, timeout, or idempotence, the Java Driver draws values from a `DriverExecutionProfile`. You can define distinct profiles for interactive APIs, exports, or workloads with specific SLAs.

Java Driver 4.x HOCON configuration example:

~~~hocon
datastax-java-driver {
  basic {
    request {
      timeout = 2 seconds
      page-size = 200
      consistency = LOCAL_QUORUM
      default-idempotence = false
    }
  }

  profiles {
    export {
      basic.request.timeout = 10 seconds
      basic.request.page-size = 500
    }
  }
}
~~~

`default-idempotence = false` here is a cautious default: unclassified statements are not assumed idempotent. Queries proven safe can explicitly call `setIdempotent(true)`.

Selecting a profile on a statement:

~~~java
BoundStatement export = selectMonth
    .bind(customerId, "2026-11")
    .setExecutionProfileName("export")
    .setIdempotent(true);
~~~

The `export` profile supplies its own timeout and page size; un-overridden options inherit from the default profile. If the statement also calls `setTimeout(Duration.ofSeconds(3))`, that **explicit** value takes precedence over the profile's timeout. General precedence order:

~~~text
Explicit option set on BoundStatement
    > statement's named execution profile
    > default execution profile
    > driver reference defaults/fallback
~~~

Not every driver option supports hot reloading. When changing HOCON or driver config loaders, know how reloads work and which options apply to an active session, rather than assuming editing a file updates everything live.

### 9.1. Spring Boot configuration

Spring Boot applications commonly set defaults in `application.yml`:

~~~yaml
spring:
  cassandra:
    contact-points:
      - cassandra-1.internal
      - cassandra-2.internal
    local-datacenter: dc1
    keyspace-name: order_service
    request:
      timeout: 2s
      page-size: 200
      consistency: LOCAL_QUORUM
~~~

`local-datacenter` must match the real DC name; `contact-points` are only initial discovery seeds. `keyspace-name` does not define RF, schema, or healthy replica counts.

Spring Boot creates `CqlSession` for you, so never open a second session merely to change timeouts. You can use `spring.cassandra.config` for an advanced HOCON file or `DriverConfigLoaderBuilderCustomizer` to supply additional driver options (depending on Spring Boot version). Explicit overrides on `BoundStatement` take precedence over defaults.

### 9.2. Plain Java Driver and DriverConfigLoader

Outside Spring Boot, you can configure defaults programmatically:

~~~java
import com.datastax.oss.driver.api.core.config.DefaultDriverOption;
import com.datastax.oss.driver.api.core.config.DriverConfigLoader;

DriverConfigLoader loader =
    DriverConfigLoader.programmaticBuilder()
        .withDuration(
            DefaultDriverOption.REQUEST_TIMEOUT,
            Duration.ofSeconds(2))
        .withInt(
            DefaultDriverOption.REQUEST_PAGE_SIZE, 200)
        .withString(
            DefaultDriverOption.REQUEST_CONSISTENCY,
            "LOCAL_QUORUM")
        .withBoolean(
            DefaultDriverOption.REQUEST_DEFAULT_IDEMPOTENCE,
            false)
        .build();
~~~

When constructing `CqlSession` manually, pass the loader via `CqlSession.builder().withConfigLoader(loader)` and manage keyspace, contact points, local DC, SSL/auth, and lifecycle properly. Never mix two session-management paths without good reason.

### 9.3. Inspecting effective configuration

You can verify the default profile's active values:

~~~java
import com.datastax.oss.driver.api.core.config.DriverConfig;
import com.datastax.oss.driver.api.core.config.DriverExecutionProfile;
import com.datastax.oss.driver.api.core.config.DefaultDriverOption;

DriverConfig config = session.getContext().getConfig();
DriverExecutionProfile defaults = config.getDefaultProfile();

Duration timeout = defaults.getDuration(
    DefaultDriverOption.REQUEST_TIMEOUT);

int pageSize = defaults.getInt(
    DefaultDriverOption.REQUEST_PAGE_SIZE);
~~~

This checks the **default profile**, while individual statements can override settings via `setTimeout`/`setPageSize` or another named profile. Never log secrets, tokens, or TLS private keys when printing configuration.

## 10. Integrating with repositories and CassandraTemplate

Spring Data Cassandra supports entity-based operations:

~~~java
@Table("orders_by_id")
public class OrderById {
    @PrimaryKey("order_id")
    private UUID orderId;

    @Column("status")
    private String status;

    // Constructor, getters, setters...
}

public interface OrderByIdRepository
        extends CassandraRepository<OrderById, UUID> {
}
~~~

Reading from a repository:

~~~java
Optional<OrderById> order =
    orderByIdRepository.findById(orderId);
~~~

Or via `CassandraTemplate`:

~~~java
import static org.springframework.data.cassandra.core.query.Criteria.where;
import static org.springframework.data.cassandra.core.query.Query.query;

OrderById order = cassandraTemplate.selectOne(
    query(where("order_id").is(orderId)),
    OrderById.class
);
~~~

These APIs generate and execute CQL from mapping metadata. They **do not automatically pick up a `BoundStatement` created by another adapter** to apply your `setXxx` calls.

When you need custom per-request policies:

1. Configure defaults and named execution profiles in the driver where appropriate.
2. Use query options/extensions supported by your Spring Data Cassandra version.
3. For exact statement/driver control, build an adapter sharing **the same Spring-managed `CqlSession`**; map rows to DTOs or use appropriate converters.

Never open an extra `CqlSession` per HTTP request. Extra sessions waste connections, metadata overhead, and operational complexity.

### 10.1. Read adapter using CqlSession and DTOs

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.ConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

// Can be placed in a separate Java file.
record OrderCard(
    UUID orderId,
    Instant createdAt,
    String status,
    BigDecimal totalAmount
) {
}

public final class OrderCardReader {

    private final CqlSession session;
    private final PreparedStatement latest20;

    public OrderCardReader(CqlSession session) {
        this.session = session;
        this.latest20 = session.prepare(
            "SELECT order_id, created_at, status, total_amount " +
            "FROM orders_by_customer_month " +
            "WHERE customer_id = ? AND month_bucket = ? LIMIT 20"
        );
    }

    public List<OrderCard> list(UUID customerId, String month) {
        BoundStatement bound = latest20.bind(customerId, month)
            .setPageSize(20)
            .setConsistencyLevel(ConsistencyLevel.LOCAL_QUORUM)
            .setTimeout(Duration.ofSeconds(2))
            .setIdempotent(true);

        List<OrderCard> result = new ArrayList<>();

        for (Row row : session.execute(bound)) {
            result.add(new OrderCard(
                row.getUuid("order_id"),
                row.getInstant("created_at"),
                row.getString("status"),
                row.getBigDecimal("total_amount")
            ));
        }

        return result;
    }
}
~~~

This snippet illustrates the Java Driver path; Java 17+ supports `record`. Ensure types match CQL schema: `timestamp` via `Instant`, `decimal` via `BigDecimal`, `uuid` via `UUID`. For UDTs or complex domain types, Spring Data mapping or custom converters may fit better than manual `Row` extraction.

Although the `for` loop can fetch pages automatically, the query uses `LIMIT 20`, bounding the result. For multi-million-row exports, never collect all rows into an in-memory `List`.

## 11. Conditional updates: regular CL and serial CL

An unconditional upsert:

~~~sql
UPDATE orders_by_id
SET status = 'PAID'
WHERE order_id = ?;
~~~

can write even when the row does not exist and performs no check on prior state. With multiple competing writers, an old retry can overwrite newer state.

When a workflow must transition from `CREATED` to `PAID` with revision tracking:

~~~sql
UPDATE orders_by_id
SET status = 'PAID', revision = 2
WHERE order_id = ?
IF status = 'CREATED' AND revision = 1;
~~~

Java Driver example:

~~~java
PreparedStatement payIfCreated = session.prepare(
    "UPDATE orders_by_id " +
    "SET status = 'PAID', revision = 2 " +
    "WHERE order_id = ? " +
    "IF status = 'CREATED' AND revision = 1"
);

BoundStatement guarded = payIfCreated.bind(orderId)
    .setConsistencyLevel(ConsistencyLevel.LOCAL_QUORUM)
    .setSerialConsistencyLevel(ConsistencyLevel.LOCAL_SERIAL)
    .setTimeout(Duration.ofSeconds(5))
    .setIdempotent(false);

boolean applied = session.execute(guarded).wasApplied();

if (!applied) {
    // Another request may have transitioned the state already.
    // Read current state and handle per business rules.
}
~~~

This is an LWT, carrying consensus overhead and contention risk. `LOCAL_SERIAL` governs the serial phase of LWT; `LOCAL_QUORUM` is the regular CL. `wasApplied()` reflects the CQL condition outcome. If the request **times out**, never assume `applied = false`; the mutation may have applied, so inspect state or reconcile as designed.

## 12. Hands-on: interactive API and export with different SLAs

A service has two read paths against `orders_by_customer_month`:

- An interactive API returning the **20 newest orders** for a customer in a month.
- An export reading multiple pages from predefined partitions/buckets.

### 12.1. Interactive API: bounding total rows

~~~java
PreparedStatement latest20 = session.prepare(
    "SELECT order_id, created_at, status, total_amount " +
    "FROM orders_by_customer_month " +
    "WHERE customer_id = ? AND month_bucket = ? LIMIT 20"
);

BoundStatement interactive = latest20
    .bind(customerId, "2026-11")
    .setPageSize(20)
    .setConsistencyLevel(ConsistencyLevel.LOCAL_QUORUM)
    .setTimeout(Duration.ofSeconds(2))
    .setIdempotent(true);

ResultSet page = session.execute(interactive);
~~~

`LIMIT 20` caps results, while `setPageSize(20)` only controls fetch sizing. `LOCAL_QUORUM` depends on your actual RF and local DC, rather than magically guaranteeing strong consistency independent of topology.

### 12.2. Export: multiple pages, bounded resources

~~~java
PreparedStatement allInMonth = session.prepare(
    "SELECT order_id, created_at, status, total_amount " +
    "FROM orders_by_customer_month " +
    "WHERE customer_id = ? AND month_bucket = ?"
);

BoundStatement export = allInMonth
    .bind(customerId, "2026-11")
    .setPageSize(500)
    .setConsistencyLevel(ConsistencyLevel.LOCAL_ONE)
    .setTimeout(Duration.ofSeconds(10))
    .setIdempotent(true);
~~~

`LOCAL_ONE` here **only illustrates when business logic allows stale reads**, not a default recommendation for all exports. If the report supports financial reconciliation, a stricter CL or read path may be required. Choose according to the business contract.

Alongside statement options, exports must:

1. Cap total duration and total rows/bytes.
2. Process pages via streaming with backpressure rather than loading everything into RAM.
3. Limit concurrent exports so they do not starve interactive APIs.
4. Monitor fetch counts, latency, throughput, errors, and retries/speculation.
5. When spanning multiple buckets, merge cursors cleanly: Cassandra does not sort cluster-wide with a single paging state.
6. Define behavior when rows change mid-pagination.

### 12.3. Essential test cases

| Scenario | Expected behavior |
| --- | --- |
| `LIMIT 20` and `pageSize=100` | Total rows never exceed 20 |
| `LIMIT 1000` and `pageSize=100` | Multiple pages fetched when consuming results |
| Only the first page needed | Does not accidentally iterate the whole `ResultSet` |
| RF3, `LOCAL_QUORUM` in one DC | Requires two replicas responding under healthy assumptions |
| One replica down in RF3 staging | Measure actual availability and latency |
| Query missing `month_bucket` | CQL fails to satisfy composite partition key |
| Timeout after `INSERT` | Outcome uncertain; do not auto-repeat side effects |
| Retried counter update | Risk of double-incrementing |
| LWT returns `[applied]=false` | Must not treat as a successful new write |
| Named profile timeout 10s, statement sets 3s | Statement override wins |
| Excessively large page size | Measure network, memory, and p99 before/after |
| Speculative execution on `SELECT` | Measure request rate and cluster load |
| Reading same data across two DCs | Do not assume cross-DC read-after-write |

## 13. Observability and error handling

| Symptom | Likely cause | How to investigate |
| --- | --- | --- |
| Timeout even after raising page size | Hot partition, tombstones, slow replica | Inspect query, schema, server metrics |
| Actual requests higher than `execute` calls | Paging, retries, or speculative executions | Attempt/page metrics, driver logs |
| Missing or duplicated rows while paging | Wrong paging state, changed query/values, concurrent writes | Cursor contract, partition, bucket |
| `UnavailableException` at `LOCAL_QUORUM` | Too few healthy replicas in DC | RF, local DC, `nodetool status` |
| Retry upsert regresses revision | Unprotected business version | CAS/revision, writer ordering |
| Counter over-increments | Non-idempotent mutation retried | Idempotency policy, event dedup |
| Export slows down interactive API | Excessive paging or concurrency | Concurrency limits, backpressure |
| Changing YAML does not change timeout | Multiple config layers or statement override | Actual `DriverConfig`/`ExecutionProfile` |
| CL is right yet two tables diverge | Read model not yet synchronized | Projection lag, replay, reconciliation |

### 13.1. Investigation order for slow queries

1. Does the query supply the full partition key and valid clustering restrictions?
2. Is there `ALLOW FILTERING`, a huge collection, or excessive tombstones/partition size?
3. Are unintended extra page fetches happening via iterator consumption?
4. Does the CL require slow or down replicas?
5. Are driver retries or speculation inflating request rate?
6. Is the timeout at the driver, server, or HTTP layer?
7. Only adjust page size, timeout, or pools after collecting measurements.

### 13.2. Investigation order for write timeouts

1. Identify what side effects the CQL statement can produce.
2. Determine whether the write already applied, via key/idempotency key or conditional writes.
3. If `[applied]=false`, distinguish an old retry from a payload conflict.
4. Inspect competing writers, revisions, and event ordering.
5. Check whether read-model tables have caught up with the source.
6. Implement bounded retries, logging/tracing, and reconciliation.

## 14. Common misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "Page size caps total rows returned." | It is only a per-fetch target; `LIMIT` caps CQL result size. |
| "Once prepared, a query is fast regardless of `WHERE`." | Preparing does not fix access patterns or partition keys. |
| "One `execute` always equals one round-trip." | Paging, retries, and speculative attempts can send extra requests. |
| "`LOCAL_QUORUM` always needs three replicas." | With RF3 in one DC, it normally needs two. |
| "High CL keeps all denormalized tables in sync." | Replica replication differs from cross-table projection consistency. |
| "Timeout means the `INSERT` did not write." | The mutation may already have applied. |
| "`setIdempotent(true)` makes an `UPDATE` safe." | The flag only declares already-proven safety. |
| "Setting `true` automatically enables speculation." | Requires corresponding policy/config. |
| "Counter increments can be retried because they're prepared." | Counter increments remain non-idempotent. |
| "TTL does not affect idempotence." | Rewriting can extend expiration. |
| "Raising timeouts fixes hot partitions." | Must fix schema, query, or load distribution. |
| "Each different option needs a new `prepare`." | `BoundStatement` carries per-execution options. |
| "Page size lets you jump to page 10000." | Cassandra pages via tokens/cursors, not arbitrary offsets. |

## 15. Self-check questions

**Q1.** Does `setPageSize(100)` cap a query at a maximum of 100 rows?

*Hint:* No; continuing to iterate on the client triggers additional page fetches.

**Q2.** How does `LIMIT 20` differ from `pageSize=20`?

*Hint:* One caps total CQL rows returned; the other controls how many rows each fetch requests.

**Q3.** With RF3 in a single DC, how many replicas must respond for `LOCAL_QUORUM`?

*Answer:* Two.

**Q4.** Does a timeout after `INSERT` prove the server did not write the row?

*Hint:* No; the response may have been lost.

**Q5.** Why shouldn't `setIdempotent(true)` be applied blindly to every `UPDATE`?

*Hint:* Stale retries, counters, TTLs, list appends, and state transitions can cause unintended side effects.

**Q6.** Why doesn't `setTimeout(Duration.ofSeconds(2))` on a multi-page export guarantee the whole export finishes in two seconds?

*Hint:* Subsequent pages require additional fetches and processing; you need an overall job deadline.

**Q7.** If an execution profile sets a 10-second timeout while the statement sets 3 seconds, which takes effect?

*Answer:* The direct override on the statement.

**Q8.** When is `LOCAL_SERIAL` used?

*Hint:* For the serial phase of LWT, not as the default consistency for regular `SELECT`s.

**Q9.** Can one customer's paging state be reused for another customer?

*Hint:* No; the token is tied to the specific query and its bound values.

**Q10.** Does `CassandraRepository.findById` automatically use a `BoundStatement` constructed elsewhere?

*Hint:* No; the repository generates its own queries via Spring Data and the session's driver config.

## 16. Production checklist

- **Access pattern:** Tables, partition keys, and clustering keys fit the query.
- **Prepare:** Fixed CQL templates prepared and reused; values bound with matching types.
- **Statement:** Each request gets its own bound statement; capture return values of immutable setters.
- **Paging:** `LIMIT` matches contract; page size tuned for payload/p99; cursors bound to queries.
- **Consistency:** Account for RF, local DC, multi-DC, SLA, and staleness tolerance.
- **Timeout:** Budget HTTP/driver/server timeouts; never blindly retry uncertain mutations.
- **Idempotency:** Classify operations; never mark unsafe counters or list appends `true`.
- **Retry/speculation:** Monitor extra attempts, tail latency, and cluster load.
- **LWT:** Use only when conditional guards are needed; check `[applied]` and handle CAS failures.
- **Profiles:** Single source of truth per default; remember statement overrides take precedence.
- **Spring Data:** Use repositories/templates for entity mapping; use a `CqlSession` adapter when custom options are needed.
- **Operations:** Track page counts, timeouts, unavailable errors, p95/p99, tombstones, partition sizes, and projection lag.
- **Testing:** Test post-write timeouts, replica loss, duplicate request retries, multi-page reads, concurrent writers, and multi-DC setups.

## References

- [Apache Cassandra Java Driver 4.x — Documentation](https://apache.github.io/cassandra-java-driver/4.19.0/): prepared/bound statements, paging, query profiles, and configuration.
- [Apache Cassandra — CQL Reference](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/index.html): primary keys, SELECT/LIMIT, consistency, and conditional statements.
- [Spring Data Cassandra — Reference](https://docs.spring.io/spring-data/cassandra/reference/): entity mapping, repositories, and `CassandraTemplate`.
- [Spring Boot — NoSQL Support](https://docs.spring.io/spring-boot/reference/data/nosql.html): Cassandra configuration and `CqlSession` integration.

## Conclusion

In Apache Cassandra Java Driver 4.x, **prepare CQL once and bind per request**. `setPageSize` only controls fetch sizing, `setConsistencyLevel` chooses the replica acknowledgment threshold, `setTimeout` caps client wait time, and `setIdempotent` signals whether re-sending the statement is safe. Options can be set on `BoundStatement` or inherited from execution profiles, but they never alter data modeling or business semantics on their own.

With **SPRING_DATA_CASSANDRA**, Spring Data repositories and `CassandraTemplate` handle mapping and execution, while `CqlSession` gives direct statement-level control when needed. To build a reliable application on distributed Cassandra, start with **query-driven tables and proper partition keys**, then coordinate paging, RF/CL, timeouts, retries, LWT, idempotence, and observability around your SLAs. Sustainable performance and correctness come from overall system design, not merely raising fetch sizes or timeouts.