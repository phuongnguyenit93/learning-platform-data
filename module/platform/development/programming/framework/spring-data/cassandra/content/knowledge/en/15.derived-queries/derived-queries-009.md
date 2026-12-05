# QueryOptions in Spring Data Cassandra Query Methods

In Spring Data Cassandra, a **derived query method** is a repository method whose name Spring parses to construct a CQL query, such as `findByKeyCustomerIdAndKeyBucketMonth(...)`. Alongside the values used as search conditions, a repository method can also accept **`QueryOptions`** to tune *how* the query executes at call time: consistency level, fetch page size, timeout, execution profile, or tracing.

Here is the crucial distinction: **`QueryOptions` is not part of the partition key, not a `WHERE` bind parameter, and does not automatically create new filter conditions**. Spring Data recognizes it as a **special parameter** (*special/non-query parameter*), applied to the statement right before execution. The exact same mechanism works for repository methods writing explicit CQL via `@Query`.

This lesson belongs to the **Derived Queries** chapter of the `SPRING_DATA_CASSANDRA` module. The goal is to declare `QueryOptions` properly, use it intentionally in repositories, distinguish it from `@Consistency`, `Pageable`, `LIMIT`, and driver configuration, while keeping Apache Cassandra's principles of query-driven table design, partition keys, consistency, paging, and performance intact.

> **Rule to remember:** the method name and domain parameters determine **which data to read**; `QueryOptions` specifies **certain execution options for that query**. If the generated CQL has the wrong partition key or clustering prefix, changing consistency or page size will not fix the access path.

## 1. The Big Picture: From Repository Method to CQL

When a repository method is called, Spring Data Cassandra handles two kinds of inputs:

1. **Query parameters:** business values bound into `WHERE` conditions, such as `customerId`, `bucketMonth`, `from`, `to`.
2. **Control parameters:** metadata/options understood specially by the framework, such as `QueryOptions`, `Pageable`, `Sort`, or `Limit` in supported versions.

```mermaid
flowchart TD
    A["Call repository method"] --> B["Parse method name or @Query"]
    A --> C["Read domain parameters"]
    A --> D["Receive QueryOptions"]
    B --> E["Build CQL query"]
    C --> E
    E --> F["Bind values via mapping"]
    D --> G["Apply options to statement"]
    F --> G
    G --> H["Java Driver / CqlSession"]
    H --> I["Cassandra coordinator and replicas"]
    I --> J["Map Row to entity"]
```

Example method signature:

```java
List<OrderByCustomerMonth> findByKeyCustomerIdAndKeyBucketMonth(
    UUID customerId,
    LocalDate bucketMonth,
    QueryOptions options
);
```

The first two arguments express key conditions, whereas `options` does not correspond to a CQL column named `options`. Per the Spring Data Cassandra documentation, `QueryOptions` is treated as a **non-query parameter** for both derived methods and string-based `@Query`.

### Role of Each Layer

| Layer | Responsibility | Example |
|---|---|---|
| Repository method | Interprets query name / `@Query`, handles special parameters | `findBy...`, `QueryOptions` |
| Spring Data mapping | Java field names ↔ CQL columns, entities, composite keys | `@Table`, `@PrimaryKeyClass`, `@Column` |
| Query options | Per-request statement execution overrides | `LOCAL_QUORUM`, `pageSize(50)` |
| Java Driver | Connections, parameter encoding, coordinator selection, execution/paging | `CqlSession`, token-aware routing |
| Cassandra | Replica reads/writes by partition key, RF/CL, clustering order | Partition `customer_id + bucket_month` |

`QueryOptions` does not turn Cassandra into a relational SQL ORM: there are no automatic `JOIN` queries, no free offset paging, and no guarantee that querying a regular column becomes efficient just by adding `LIMIT`.

## 2. Which Class Is QueryOptions?

The class used in method signatures lives in package:

```java
import org.springframework.data.cassandra.core.cql.QueryOptions;
```

This is **not** a similarly named class from Hibernate/JPA, nor is it Java Driver's `SimpleStatement` directly. In Spring Data Cassandra, `QueryOptions` is a container of options for the framework to apply onto statements.

Sample construction pattern in modern Spring Data Cassandra releases:

```java
import java.time.Duration;

import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import org.springframework.data.cassandra.core.cql.QueryOptions;

QueryOptions options = QueryOptions.builder()
    .consistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .pageSize(50)
    .timeout(Duration.ofSeconds(3))
    .build();
```

Options are set via the builder; when an attribute is omitted, the underlying mechanism falls back to its default rather than overriding it with `null` or `0`. `QueryOptions.empty()` expresses no explicit overrides.

### Commonly Used Options

| Builder API | Meaning | Things to Watch |
|---|---|---|
| `consistencyLevel(...)` | Consistency level for the statement | ACK count depends on RF/DC; not a schema migration |
| `pageSize(int)` | Target rows per driver fetch page | **Not** CQL `LIMIT` |
| `timeout(Duration)` | Request timeout for the statement | Does not prove the server aborted work on timeout |
| `executionProfile(String)` | Selects a configured driver execution profile | Profile must already exist on the driver session |
| `idempotent(boolean)` | Marks idempotency for driver retry logic | Set true only when business logic permits safe retries |
| `tracing(boolean)` / `withTracing()` | Enables statement tracing | Carries overhead; use selectively |
| `serialConsistencyLevel(...)` | Serial CL for LWT operations | Not for "boosting consistency" of plain `SELECT`s |
| `keyspace(...)` | Specifies keyspace at statement level | Does not fix tables/keys; verify session/schema |
| `routingKey(...)` / `routingKeyspace(...)` | Low-level token routing hints | Easy to misuse if encoding composite partition keys manually |

**Important version note:** the list above reflects modern Spring Data Cassandra APIs. Older versions may lack certain builder methods or use different signatures. Because no project version is assumed, check Javadoc for your exact line and run integration tests before deploying.

## 3. A Schema Aligned with Derived Queries

Suppose an API needs **a customer's orders for a given month**; we design a table clustered by timestamp:

```sql
CREATE TABLE orders_by_customer_month (
    customer_id uuid,
    bucket_month date,
    placed_at timestamp,
    order_id uuid,
    state text,
    total_minor bigint,
    PRIMARY KEY (
        (customer_id, bucket_month),
        placed_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (
    placed_at DESC,
    order_id DESC
);
```

- `customer_id` and `bucket_month` form the **composite partition key**. Both must be supplied to locate a partition.
- `placed_at` and `order_id` are **clustering columns**. Within a partition, results are newest first, breaking timestamp ties by `order_id`.
- `state` and `total_minor` are regular columns, not arbitrary efficient search filters.
- `bucket_month` is computed consistently by the application, such as the first day of the month in UTC. Cassandra does not derive this value from `placed_at` automatically.

Corresponding CQL:

```sql
SELECT *
FROM orders_by_customer_month
WHERE customer_id = ?
  AND bucket_month = ?;
```

This CQL matches the access pattern. Even if you change `QueryOptions.pageSize` from 20 to 200, the partition touched by the query **does not change**. To read multiple months, query multiple partitions in a controlled manner and merge results in the application, or design another projection.

## 4. Mapping Entities with Composite Primary Keys

Spring Data Cassandra commonly represents composite primary keys using `@PrimaryKeyClass` and `@PrimaryKeyColumn`.

```java
import java.io.Serializable;
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class CustomerMonthOrderKey implements Serializable {

    @PrimaryKeyColumn(name = "customer_id", ordinal = 0,
        type = PrimaryKeyType.PARTITIONED)
    private UUID customerId;

    @PrimaryKeyColumn(name = "bucket_month", ordinal = 1,
        type = PrimaryKeyType.PARTITIONED)
    private LocalDate bucketMonth;

    @PrimaryKeyColumn(name = "placed_at", ordinal = 2,
        type = PrimaryKeyType.CLUSTERED, ordering = Ordering.DESCENDING)
    private Instant placedAt;

    @PrimaryKeyColumn(name = "order_id", ordinal = 3,
        type = PrimaryKeyType.CLUSTERED, ordering = Ordering.DESCENDING)
    private UUID orderId;

    // Constructor, getters/setters, and equals/hashCode.
}
```

Entity:

```java
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_customer_month")
public class OrderByCustomerMonth {

    @PrimaryKey
    private CustomerMonthOrderKey key;

    @Column("state")
    private String state;

    @Column("total_minor")
    private Long totalMinor;

    // Constructor, getters/setters.
}
```

These are **mapping templates**, not immediately runnable Java classes because getters/setters, constructors, and key `equals/hashCode` are omitted. In a Java project, place each `public` class in its own file.

`CustomerMonthOrderKey` represents the complete row identity, not merely `order_id`. Thus `CassandraRepository<OrderByCustomerMonth, CustomerMonthOrderKey>` uses an ID type matching the primary key. Declaring a repository ID of `UUID` for `orderId` alone would misrepresent this table's key.

## 5. Derived Queries Accepting QueryOptions as a Special Parameter

A repository can declare:

```java
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.QueryOptions;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface OrderByCustomerMonthRepository
    extends CassandraRepository<OrderByCustomerMonth, CustomerMonthOrderKey> {

    List<OrderByCustomerMonth> findByKeyCustomerIdAndKeyBucketMonth(
        UUID customerId,
        LocalDate bucketMonth,
        QueryOptions options
    );
}
```

The name `findByKeyCustomerIdAndKeyBucketMonth` expresses the Java entity property paths `key.customerId` and `key.bucketMonth`. Spring Data resolves property names into query conditions via mapping metadata. For models with ambiguous field names, apply Spring Data's property path delimiter rules or write `@Query` for explicit CQL control.

Calling the method:

```java
import java.time.Duration;
import java.time.LocalDate;
import java.util.UUID;

import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import org.springframework.data.cassandra.core.cql.QueryOptions;

UUID customerId = UUID.fromString(
    "11111111-1111-1111-1111-111111111111"
);
LocalDate month = LocalDate.of(2026, 11, 1);

QueryOptions quickRead = QueryOptions.builder()
    .consistencyLevel(DefaultConsistencyLevel.LOCAL_ONE)
    .pageSize(25)
    .timeout(Duration.ofSeconds(2))
    .build();

List<OrderByCustomerMonth> orders =
    repository.findByKeyCustomerIdAndKeyBucketMonth(
        customerId, month, quickRead
    );
```

This call assumes `repository` is injected into a service. The first two values **are bound** to `customer_id` and `bucket_month`; `quickRead` is **not a third bind parameter**. It configures statement execution properties.

**Key point:** `pageSize(25)` does not mean the returned `List` holds at most 25 rows. When a repository materializes all results into a list, the driver can fetch subsequent pages until the entire query finishes. To cap total returned rows, use CQL `LIMIT`, `Top`/`First` keywords or the `Limit` special parameter if supported by your version, or use pagination such as `Slice`/scrolling.

## 6. QueryOptions Also Applies to @Query Methods

Alongside derived methods, Spring Data Cassandra documentation allows the exact same special parameter on explicit queries written with `@Query`:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.QueryOptions;
import org.springframework.data.cassandra.repository.Query;

// Declared inside OrderByCustomerMonthRepository:
@Query("SELECT * FROM orders_by_customer_month " +
       "WHERE customer_id = ?0 AND bucket_month = ?1 " +
       "AND placed_at >= ?2 AND placed_at < ?3 LIMIT 100")
List<OrderByCustomerMonth> findInTimeWindow(
    UUID customerId,
    LocalDate bucketMonth,
    Instant fromInclusive,
    Instant toExclusive,
    QueryOptions options
);
```

The four business arguments occupy `?0`, `?1`, `?2`, and `?3`. `QueryOptions` **does not occupy `?4`** because Spring Data recognizes it as a control parameter. If using named parameters, name them cleanly without reserving a placeholder for `QueryOptions`.

The `WHERE` conditions still follow Cassandra's rules: full partition key first, then a range on clustering column `placed_at`. The example uses a **half-open interval** `[fromInclusive, toExclusive)` to avoid double-counting boundary timestamps across adjacent windows.

`LIMIT 100` caps the total at 100 rows; with `options.pageSize(25)`, the driver can fetch in pages of roughly 25 rows. The two numbers do not substitute for one another.

### Comparing the Same Method with Two Different Options

```java
QueryOptions lowLatency = QueryOptions.builder()
    .consistencyLevel(DefaultConsistencyLevel.LOCAL_ONE)
    .pageSize(25)
    .build();

QueryOptions strongerRead = QueryOptions.builder()
    .consistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .pageSize(100)
    .build();

var fastResult = repository.findInTimeWindow(
    customerId, month, from, to, lowLatency
);

var quorumResult = repository.findInTimeWindow(
    customerId, month, from, to, strongerRead
);
```

Both calls **query the exact same table and CQL conditions**. They differ only in CL and fetch size. Never conclude they are guaranteed to return identical datasets at every moment: in a distributed system, replicas may still be converging and data may mutate between reads. Choose CL based on RF, topology, and business consistency requirements.

## 7. Static @Consistency vs. Dynamic QueryOptions

If a method needs a fixed consistency level for every call, Spring Data Cassandra provides the `@Consistency` annotation:

```java
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import org.springframework.data.cassandra.repository.Consistency;

// Declared inside a repository:
@Consistency(DefaultConsistencyLevel.LOCAL_ONE)
List<OrderByCustomerMonth> findByKeyCustomerIdAndKeyBucketMonth(
    UUID customerId,
    LocalDate bucketMonth
);
```

Use a **separate** method name if the repository already declares a similarly named method taking `QueryOptions`: this is an alternative signature example, not an invitation to create confusing overloads without reason.

| Configuration Approach | Scope | When Appropriate |
|---|---|---|
| `@Consistency(LOCAL_ONE)` | Static per query method declaration | Every call shares the same CL requirement |
| `QueryOptions.builder().consistencyLevel(...)` | Dynamic per repository method call | CL requirements vary by use case |
| Default on `CqlTemplate` / driver execution profile | Applies when statement does not override | Application-wide baseline policy |

Official docs state that `@Consistency` applies a consistency level to a query method and `QueryOptions` applies options prior to execution. **Avoid configuring CL with both the annotation and `QueryOptions` on the same method unless genuinely needed**, as precedence and interaction should be verified on your exact library version. In team docs, designate one authoritative place for setting CL per use case to aid maintainability.

### Consistency Is Not Replication Factor

Suppose a keyspace uses `NetworkTopologyStrategy` with RF=3 in one datacenter:

| Read CL | Illustrative Required Responses | Remarks |
|---|---:|---|
| `LOCAL_ONE` | 1 replica in local DC | Usually lower latency, depends on that replica's state |
| `LOCAL_QUORUM` | 2 of 3 replicas in local DC | Tolerates losing one replica if the other two respond |
| `ALL` | 3 of 3 | One unavailable required replica fails the query |

With RF=1, even `LOCAL_QUORUM` requires only **one** replica, so using it in a single-node setup gives no fault tolerance. CL is a **per-request acknowledgment policy**, RF is a **keyspace property**, and token-aware routing picks coordinators: the three concepts cannot replace one another.

## 8. How Do Page Size, LIMIT, Pageable, and Scrolling Differ?

`QueryOptions.pageSize(n)` is frequently confused with "return at most n results." In fact, it is the driver's **fetch size**:

```text
One partition has 95 matching rows.

QueryOptions.pageSize(20)
    Fetch page 1: roughly 20 rows
    Fetch page 2: roughly 20 rows
    ...
    If caller iterates completely: total can be 95 rows

CQL LIMIT 20
    Total rows of query: at most 20

CQL LIMIT 50 + pageSize(20)
    Total at most 50; driver may take multiple fetches
```

Comparison table:

| Concept | What It Limits / Controls | Creates a Cursor? |
|---|---|---|
| `QueryOptions.pageSize(20)` | Target row count per driver network fetch | Driver tracks paging state as needed |
| CQL `LIMIT 20` | **Maximum total rows** for the query | Does not create a "page two" mechanism |
| `findTop20By...` | Result limit from derived method name | Depends on Spring-generated query |
| `Limit` special parameter | Dynamic query cap in supported versions | Not equivalent to page size |
| `Pageable` + `Slice<T>` | Page retrieval API and has-next metadata | Spring Data uses store-specific paging |
| `CassandraScrollPosition` / scrolling | Paging-position traversal in supported versions | Position ties to paging state |

Example signature cleanly separating responsibilities:

```java
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;

// Declared inside repository:
Slice<OrderByCustomerMonth> findByKeyCustomerIdAndKeyBucketMonth(
    UUID customerId,
    LocalDate bucketMonth,
    Pageable pageable
);
```

Never use `PageRequest.of(10000, 50)` assuming Cassandra supports a cheap, snapshot-stable `OFFSET 500000`. Cassandra paging state is an **opaque** query-bound token, unlike SQL offsets; `Slice` is usually preferable to `Page` when total partition row counts are unneeded.

**A tricky case:** If a method accepts both `Pageable` and `QueryOptions`, check how your Spring Data Cassandra version combines special parameters to avoid conflicting page sizes in two places without understanding precedence. There is no need to mix them just to test `QueryOptions`: write isolated tests for each mechanism first.

## 9. Timeout: Protecting Requests, Not Automatically Aborting All Cassandra Work

Setting a per-call timeout:

```java
import java.time.Duration;
import org.springframework.data.cassandra.core.cql.QueryOptions;

QueryOptions constrained = QueryOptions.builder()
    .timeout(Duration.ofSeconds(2))
    .pageSize(40)
    .build();
```

This is a driver-level statement request timeout. When the client receives a timeout, it does not mean the server and every replica did no work or halted all processing. On writes, some replicas may have already applied the mutation before the client saw the error. On reads, timeout does not mean all data was read or that the query never reached the coordinator.

When timeouts occur, check:

1. Does the partition key pinpoint the target partition?
2. Is the partition overly wide/hot or full of tombstones?
3. What are the page size and actual number of rows your code traverses?
4. Do RF/CL, node health, and network latency meet SLAs?
5. Do driver execution profiles and default timeouts differ from expectations?

Never raise timeouts indefinitely to hide keyless queries or full scans. Nor should you set timeouts aggressively low while enabling uncontrolled retries, which can pile load onto an already struggling cluster.

## 10. Execution Profiles and Defaults

If the same application serves multiple workload classes—such as fast single-partition lookups and multi-row reporting reads—you can configure **driver execution profiles** with distinct defaults for timeouts, consistency, page size, and other driver-supported settings.

```java
QueryOptions options = QueryOptions.builder()
    .executionProfile("analytics-read")
    .build();
```

This example requires the `analytics-read` profile to **already be configured** on the driver session. The method does not create profiles automatically. If the profile does not exist, execution may fail unexpectedly; verify version-specific configuration.

Guidelines for choosing defaults:

- Set a shared baseline profile at the driver layer for typical workloads.
- Pass `QueryOptions` per method call **only when an explicit override is warranted** by the use case.
- Avoid scattering consistency/timeout policies across dozens of methods without conventions.
- Use monitoring to catch methods running with options outside approved operational policies.

When passing no overrides:

```java
QueryOptions noOverrides = QueryOptions.empty();
```

This means **no active overrides** via `QueryOptions`, not "no consistency and no timeout." Driver/template defaults still apply.

## 11. Idempotency, Retries, and Tracing

### 11.1. idempotent(boolean) Does Not Change Business Semantics

```java
QueryOptions options = QueryOptions.builder()
    .idempotent(true)
    .build();
```

This flag is **a hint to the driver** when evaluating retries, speculative execution, and related policies. It **does not turn** an unsafe mutation into an idempotent operation.

For a `SELECT` read query with deterministic conditions, marking idempotent is usually straightforward. For mutations with dynamic TTLs, timestamp-dependent writes, counters, or freshly generated IDs on retry, evaluate separately. If an operation triggers application-level side effects (such as publishing events upon query success), statement-level CQL idempotency alone cannot protect the overall use case.

For read-only **derived query** methods, never treat `idempotent(true)` as a strong-consistency feature or a cure for duplicate business events.

### 11.2. Tracing Carries Overhead

```java
QueryOptions debug = QueryOptions.builder()
    .withTracing()
    .build();
```

Cassandra tracing helps identify coordinators, replicas, and per-stage timing in test/debug environments. However, it adds overhead and produces extra tracing data; never enable tracing unconditionally across all production traffic.

For routine observability, prefer controlled metrics and distributed tracing measuring p50/p95/p99 latency, timeouts/retries, partition sizes, and driver errors. If logging statements/parameters, avoid exposing sensitive data.

## 12. Serial Consistency and LWT Are Not for Normal SELECTs

`QueryOptions` also offers `serialConsistencyLevel(...)`, for example:

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import org.springframework.data.cassandra.core.cql.QueryOptions;

QueryOptions lwtOptions = QueryOptions.builder()
    .consistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .serialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL)
    .build();
```

**Serial consistency** applies to the consensus phase of **lightweight transactions (LWT)**, such as `INSERT ... IF NOT EXISTS` or `UPDATE ... IF state = ...`. It does not turn a regular derived `SELECT` into an LWT, nor does it change partition key routing. For conditional updates, you need **a CQL query with valid LWT conditions**; adding options alone is not enough.

In particular, repository write paths can behave differently across methods. Never sprinkle `LOCAL_SERIAL` onto query methods without a clear LWT purpose and exact testing against your running Cassandra version.

## 13. QueryOptions Cannot Fix Invalid Query Conditions

A counterproductive example:

```java
// Invalid read model if state is only a regular column.
List<OrderByCustomerMonth> findByState(
    String state,
    QueryOptions options
);
```

`orders_by_customer_month` is partitioned by **`customer_id + bucket_month`**. Querying `WHERE state = ?` gives Cassandra no usable partition key; passing options like:

```java
QueryOptions expensive = QueryOptions.builder()
    .pageSize(10)
    .timeout(Duration.ofSeconds(30))
    .consistencyLevel(DefaultConsistencyLevel.LOCAL_ONE)
    .build();
```

**does not solve** querying by a non-key column. If the business needs "orders by state system-wide", design a projection table keyed by **`state`, time bucket, and shard**, or use a purpose-built search/analytics engine.

Likewise, `ORDER BY` in derived queries must follow **clustering order**, never sorting arbitrarily by `total_minor`. Spring may build a query from a method name or `Sort`, yet Cassandra decides whether syntax and access patterns are valid.

**`@AllowFiltering`** may allow certain queries to run via server-side filtering, yet never guarantees low cost—especially on large partitions or widely distributed data. Nor is `QueryOptions` a directive that "adds `ALLOW FILTERING` to the query."

## 14. How QueryOptions Differs from Other Options

| API or Object | Where Is It Placed? | How to Understand It |
|---|---|---|
| `QueryOptions` | Repository method argument or supported query/template APIs | Statement execution attributes |
| `@Consistency` | Annotation on a repository query method | Static CL per method |
| `Pageable` / `Sort` | Repository special parameters | Paging/sorting supported by repository mechanisms |
| `Limit` | Special parameter or `Top/First` | Caps **total** rows returned by query |
| `org.springframework.data.cassandra.core.query.Query` | Building queries via `CassandraTemplate` | Describes CQL criteria, projection, sort, options |
| `Query.queryOptions(QueryOptions)` | Spring Data Cassandra Query API | Attaches execution options to a specific `Query` |
| Java Driver `Statement` | `CqlSession` layer | Direct statement tuning via driver API |
| `WriteOptions` | Options for supported write operations | Specialized class for write settings |

Example using `CassandraTemplate` instead of a repository:

```java
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;
import org.springframework.data.cassandra.core.cql.QueryOptions;

Query query = Query.query(
        Criteria.where("customer_id").is(customerId)
            .and("bucket_month").is(month))
    .queryOptions(QueryOptions.builder()
        .pageSize(50)
        .consistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
        .build());
```

This snippet illustrates **expressing the same intent** at the template layer; remaining imports (such as `DefaultConsistencyLevel`, `customerId`, `month`) belong in surrounding code. `Query.queryOptions(...)` is provided by Spring Data in corresponding versions. It does not produce a different partition-key query; it remains `customer_id = ? AND bucket_month = ?`.

At a lower level, Java Driver provides `SimpleStatement`, `PreparedStatement`, and `BoundStatement` with equivalent setters such as `setPageSize`, `setConsistencyLevel`, and `setTimeout`. Never spin up a second `CqlSession` just to pass different options when a shared Spring Boot session already exists.

## 15. Relationship Between QueryOptions and Token Routing

A query supplying the full partition key **can** be token-aware routed by the Java Driver when prepared statement metadata and bind values are present. `QueryOptions` can influence certain advanced routing hints, yet **it cannot synthesize a valid routing key** when CQL lacks full partition key conditions.

Example of a solid read path:

```sql
SELECT *
FROM orders_by_customer_month
WHERE customer_id = ?
  AND bucket_month = ?;
```

Once the driver has the required metadata, from the bound `customer_id` and `bucket_month` it computes the token and prefers a coordinator close to the partition's replicas. Changing `pageSize` or `timeout` does not change which partition the query reads.

Avoid setting `routingKey(...)` manually unless you thoroughly understand **composite partition key** encoding and keyspace metadata. A wrong routing hint leads the driver to a suboptimal coordinator; routing alone never fixes partition design or data consistency.

## 16. Evaluating Performance and Consistency in Practice

Options should align with SLAs and how Cassandra executes queries:

| Scenario | What Is Typically Needed | Role of QueryOptions |
|---|---|---|
| Latest 20 orders for a customer in a month | Full partition key + result limit | Pick suitable CL, timeout, page size |
| Reading 100,000 historical orders for one customer | Time bucketing + explicit paging/streaming | Tune fetch size, not total limit |
| Query hitting many tombstones | Fix TTL/delete model, repair/compaction, partition design | Higher timeout is at best a temporary band-aid |
| Replicas out of sync | Pick CL matching RF and freshness SLA | `LOCAL_QUORUM` can fit, yet is not an ACID transaction |
| High traffic volume | Cap concurrency, backpressure, fan-out | Profiles/timeouts help bound part of resource usage |
| Query missing partition key | Change schema / read model | `QueryOptions` **cannot fix it** |

A tiny `pageSize` can increase fetch round-trips and latency; an overly huge one can raise response time, network payload, and memory usage. Benchmark on representative data tracking **p95/p99**, row sizes, tombstones, and fetch page counts rather than picking `pageSize` solely from UI display row counts.

With `LOCAL_QUORUM`, RF=3 in one DC, and a healthy cluster, reads require acknowledgment from a majority of local replicas; yet that does not synchronize writes across multiple projection tables or grant multi-partition ACID transactions. Consistency is a business decision tied to topology, not a decorative setting.

## 17. A Lab to Verify QueryOptions in Repositories

Practice in an **isolated test keyspace**, without enabling schema actions that could drop real data. Using the table and entity from Sections 3–4:

1. Create a lab keyspace with RF matching node count; create `orders_by_customer_month` per the CQL example.
2. Confirm `@PrimaryKeyClass` and the entity are scanned by Spring Data.
3. Insert 60 rows into the **same** `customer_id + bucket_month` with varying `placed_at`/`order_id` using dummy data.
4. Build `QueryOptions.builder().pageSize(10).build()`.
5. Call derived method `findByKeyCustomerIdAndKeyBucketMonth(..., options)`.
6. Inspect materialized row count: when returning a `List` without `LIMIT`, **never assume only 10 rows return**.
7. Call `@Query` with `LIMIT 25` alongside `pageSize(10)`; verify total rows cap at 25.
8. Test `LOCAL_ONE` vs. `LOCAL_QUORUM` options in an environment with suitable RF, observing latency and failures when replicas are down.
9. Inspect logging/metrics to verify `QueryOptions` does not occupy a bind marker and the statement receives the configured page size/timeout.
10. Try derived method `findByState(...)` in the lab to observe directly that execution options cannot fix an access path missing a partition key.

### Skeleton Integration Test Example

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.cassandra.core.cql.QueryOptions;

@SpringBootTest
class DerivedQueryOptionsTest {

    @Autowired
    OrderByCustomerMonthRepository repository;

    @Test
    void queryOptionsAreNotBindParameters() {
        UUID customer = UUID.fromString(
            "11111111-1111-1111-1111-111111111111"
        );
        LocalDate month = LocalDate.of(2026, 11, 1);

        QueryOptions options = QueryOptions.builder()
            .pageSize(10)
            .build();

        List<OrderByCustomerMonth> result =
            repository.findByKeyCustomerIdAndKeyBucketMonth(
                customer, month, options
            );

        assertNotNull(result);
        // Seed fixture data in setup to assert exact row counts/values.
    }
}
```

This is a **test skeleton**, not runnable until you provide a Cassandra environment, complete entity classes, and proper seed data. It illustrates passing `QueryOptions` as the last parameter without **generating a third column/placeholder**. For strict assertions, seed deterministic data and compare CQL/tracing/row counts in a controlled setup.

## 18. Common Mistakes When Using QueryOptions

| Mistake or Misconception | Symptom | Fix |
|---|---|---|
| Wrong `QueryOptions` import | Repository fails to recognize special parameter | Import `org.springframework.data.cassandra.core.cql.QueryOptions` |
| Treating `QueryOptions` as `@Query ?2` | Bind marker / argument count mismatch | Index only domain arguments in CQL |
| Thinking `pageSize(10)` means `LIMIT 10` | `List` returns dozens or hundreds of rows | Use `LIMIT`, `Top`, `Limit`, or a paging API |
| Setting CL incompatible with RF | Queries fail when replicas are missing | Align keyspace RF, DC, and CL |
| Setting timeout too low | Spikes in timeouts/retries and load | Measure p95/p99, check partitions/tombstones and timeout policy |
| Blindly setting `idempotent(true)` | Retries cause duplicate business side effects | Set only when the statement is genuinely idempotent |
| Enabling tracing on every request | Extra latency and trace storage overhead | Enable selectively for tests/debugging |
| Combining `@Consistency` and dynamic CL | Unpredictable behavior across versions | Pick one place to configure CL, test precedence if needed |
| Derived query filtering only `state` | CQL rejected or triggers broad filtering | Design tables around access patterns |
| Mixing `Pageable` and `QueryOptions` arbitrarily | Unclear page size / cursor behavior | Check special-parameter interaction in your exact version |
| Upgrading Spring Data versions | Builder methods or query signatures change | Pin dependencies and run integration tests |

A frequent mistake is concluding: "the query runs on a single node with `QueryOptions`, so it is safe in production." With different RF, DCs, dataset sizes, and TTLs, the exact same CQL can hit hot partitions, tombstones, timeouts, or paging issues. Always test on representative topology and data.

## 19. Checklist Before Adding QueryOptions to a Query Method

1. **Right parameter type?** `org.springframework.data.cassandra.core.cql.QueryOptions` is the special parameter.
2. **Valid query conditions?** Full partition key and schema-aligned clustering conditions included?
3. **Correct bind markers?** Never reference `QueryOptions` in `WHERE`, even with `@Query`.
4. **CL compatible with RF/DC?** `LOCAL_ONE` and `LOCAL_QUORUM` require different replica counts across topologies.
5. **Total result count bounded?** `pageSize` is not `LIMIT`; avoid materializing huge lists.
6. **Paging state needed?** Use `Slice`/scrolling/driver paging matching your version and access pattern.
7. **Reasonable timeout?** Benchmark on representative data; avoid infinite increases to hide slow queries.
8. **Execution profile exists?** Check for conflicts with per-call overrides in options.
9. **Accurate idempotency?** Never mislabel unsafe mutations for driver retries.
10. **Controlled tracing?** Keep off for blanket production traffic.
11. **Conflicts with `@Consistency` or defaults?** Pick a consistent policy and document it clearly.
12. **Round-trip/query tests in place?** Verify options are actually applied to statements on your real dependencies and Cassandra cluster.

**Conclusion:** `QueryOptions` is a mechanism to **customize repository query execution per invocation**. It works for both **derived methods** and **`@Query` methods**, and never counts as a CQL bind argument. Used properly, `QueryOptions` lets you tune consistency, fetch size, timeout, execution profiles, and tracing—while **partition keys, clustering, paging, and distributed data modeling** still decide whether the query is valid and performant.

## References

- [Spring Data Cassandra — Cassandra-specific Query Methods](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/query-methods.html): special parameters, `QueryOptions`, `@Consistency`, derived and `@Query`.
- [Spring Data Cassandra — QueryOptions API](https://docs.spring.io/spring-data/cassandra/docs/current/api/org/springframework/data/cassandra/core/cql/QueryOptions.html): `QueryOptions` class, `builder()`, `empty()`.
- [Spring Data Cassandra — QueryOptionsBuilder API](https://docs.spring.io/spring-data/cassandra/docs/current/api/org/springframework/data/cassandra/core/cql/QueryOptions.QueryOptionsBuilder.html): consistency, pageSize, timeout, executionProfile, tracing, and idempotent.
- [Spring Data Cassandra — Mapping](https://docs.spring.io/spring-data/cassandra/reference/object-mapping.html): `@Table`, `@PrimaryKeyClass`, composite keys.
- [Spring Data Cassandra — Derived Query Methods](https://docs.spring.io/spring-data/cassandra/reference/repositories/query-methods-details.html): parsing property paths and special parameters.
