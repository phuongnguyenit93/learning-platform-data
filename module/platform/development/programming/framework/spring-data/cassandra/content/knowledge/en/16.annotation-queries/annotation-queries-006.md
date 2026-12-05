# Passing QueryOptions with Declarative Queries

## 1. The Problem: One CQL Query, Different Execution Needs per Call

In **Spring Data Cassandra**, repositories often define CQL queries using `@Query`. For instance, a query retrieving activities by account and day may serve several callers:

- A recent-activity screen needs fast responses with an appropriate **fetch page size**.
- An internal job needs its own **timeout** so it does not hold requests too long.
- A particular read path needs a **consistency level (CL)** evaluated against the replication factor (RF) and business requirements.
- While troubleshooting an incident, engineers want to turn on **tracing** selectively without editing CQL.

Writing a new repository method for every combination of timeout, page size, and consistency leads to duplicated, hard-to-maintain code. Spring Data Cassandra provides **`QueryOptions`** to pass execution options at **repository invocation time**, including on methods annotated with explicit `@Query` CQL strings.

Core idea:

```text
@Query("SELECT ... WHERE ... ?0 ... ?1")
List<Entity> find...(value1, value2, QueryOptions options);
                                           |
                         not bound to WHERE; applied to the statement
```

**`QueryOptions` belongs to the query execution layer, not the query data.** It does not change the schema, add `WHERE` filters, alter the partition key, add `LIMIT`, or turn an invalid CQL query into a valid one.

After this lesson, you will know how to:

1. Declare `QueryOptions` properly in a `@Query` repository method signature.
2. Use `QueryOptions.builder()` to configure consistency, page size, timeout, idempotency, and tracing.
3. Distinguish parameters **bound into CQL** from parameters **controlling execution**.
4. Understand the relationship between `LIMIT`, `pageSize`, `List`-returning methods, and paging-state pagination.
5. Analyze the impact of RF/CL, timeouts/retries, and query-driven table design.
6. Test that options are actually applied, rather than just verifying that Java code compiles.

This lesson belongs to the **`@Query` Queries** chapter of the `SPRING_DATA_CASSANDRA` module, focusing on repository APIs combined with CQL, entity mapping, and Apache Cassandra's distributed data model.

> Examples target Spring Data Cassandra 4.x, Java Driver 4.x, and typical Spring Boot 3.x configuration. Package names, builders, and `QueryOptions` behavior match Spring Data Cassandra documentation; when upgrading versions, re-verify APIs and run integration tests.

## 2. What Is QueryOptions and Where Is It Handled?

`QueryOptions` lives in package:

```java
import org.springframework.data.cassandra.core.cql.QueryOptions;
```

It describes execution-time options applied to a query. Spring Data Cassandra **recognizes a `QueryOptions` parameter on a repository method as a special parameter**, rather than treating it as a value for `?0`, `?1` in the `@Query` string.

```mermaid
flowchart TD
    A["Service calls repository<br/>accountId, day, from, to, options"] --> B["Spring Data repository proxy"]
    B --> C["@Query CQL + bind values<br/>?0, ?1, ?2, ?3"]
    B --> D["QueryOptions<br/>CL / pageSize / timeout / idempotent"]
    C --> E["Statement / Java Driver"]
    D --> E
    E --> F["Cassandra coordinator"]
    F --> G["Replicas by partition key, RF, and CL"]
    G --> H["ResultSet / mapped to entities"]
```

The key concept is **two separate channels**:

| Channel | Input | Effect |
| --- | --- | --- |
| **Query arguments** | `UUID accountId`, `LocalDate day`, `Instant from`, `Instant to` | Bound to positions `?0`…`?3` in `@Query`; determines **which data** is read. |
| **QueryOptions** | `consistencyLevel`, `pageSize`, `timeout`, `idempotent`, … | Tunes **how the statement is executed**; never participates in `WHERE`. |

For example, a method has **five Java parameters**, yet the CQL string has only **four bind markers**. The fifth parameter is `QueryOptions` and must not have a `?4` marker.

Any field left unset in `QueryOptions` falls back to infrastructure/profile defaults according to your version's resolution rules. Only explicitly set options are applied to the statement, so there is no need to repeat every default on every call.

### Do Not Confuse with Similarly Named Types

- `org.springframework.data.cassandra.core.cql.QueryOptions`: the **Spring Data Cassandra** options class used in repository methods.
- `org.springframework.data.cassandra.core.query.Query`: the query-builder object used with `CassandraTemplate`; not `QueryOptions`.
- `com.datastax.oss.driver.api.core.cql.BoundStatement`: the **Java Driver** statement offering direct controls such as `setPageSize` or `setConsistencyLevel`.
- `org.springframework.data.domain.Pageable`: Spring Data's pagination abstraction, not synonymous with `QueryOptions.pageSize`.
- `WriteOptions`, `InsertOptions`, or `UpdateOptions`: options in Spring Data's write APIs, not reasons to put TTLs or write conditions into `QueryOptions` for a `SELECT`.

## 3. Designing the Cassandra Schema Around the Query

### 3.1. Business Requirement and Partition Key

Suppose a screen displays **an account's activities on a single day**, optionally narrowed to a time range. To avoid cluster-wide scans, design the table with:

- **Partition key**: `(account_id, activity_day)`.
- **Clustering columns**: `(occurred_at, activity_id)`, with timestamps ordered descending.
- Attributes like `activity_type` and `description` as regular columns.

To practice on a single node in DC `dc1`, create the keyspace and table:

```sql
-- Single-node lab, RF=1; do not use this configuration as-is in production.
CREATE KEYSPACE IF NOT EXISTS learning
WITH replication = {
  'class': 'NetworkTopologyStrategy',
  'dc1': 1
};

CREATE TABLE IF NOT EXISTS learning.activity_by_account_day (
    account_id uuid,
    activity_day date,
    occurred_at timestamp,
    activity_id uuid,
    activity_type text,
    description text,
    PRIMARY KEY ((account_id, activity_day), occurred_at, activity_id)
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    activity_id ASC
);
```

**Why is `activity_day` in the partition key?** Queries target a specific account and day. Bucketing by day bounds each partition compared to storing an account's entire history in a single partition. Still, an account with millions of activities per day can create a **hot partition**; measure your workload to choose the right bucket granularity.

**Why is `activity_id` the second clustering column?** Two activities can occur in the same millisecond; adding `activity_id` prevents them from colliding into the same row key.

### 3.2. Reproducible Sample Data

```sql
INSERT INTO learning.activity_by_account_day (
    account_id, activity_day, occurred_at,
    activity_id, activity_type, description
) VALUES (
    11111111-1111-1111-1111-111111111111,
    '2026-11-25',
    '2026-11-25T08:00:00Z',
    22222222-2222-2222-2222-222222222222,
    'LOGIN',
    'Sign in'
);

INSERT INTO learning.activity_by_account_day (
    account_id, activity_day, occurred_at,
    activity_id, activity_type, description
) VALUES (
    11111111-1111-1111-1111-111111111111,
    '2026-11-25',
    '2026-11-25T09:00:00Z',
    33333333-3333-3333-3333-333333333333,
    'VIEW',
    'View order details'
);

INSERT INTO learning.activity_by_account_day (
    account_id, activity_day, occurred_at,
    activity_id, activity_type, description
) VALUES (
    11111111-1111-1111-1111-111111111111,
    '2026-11-25',
    '2026-11-25T10:00:00Z',
    44444444-4444-4444-4444-444444444444,
    'PURCHASE',
    'Checkout payment'
);
```

The query below forms the basis of the repository method:

```sql
SELECT account_id, activity_day, occurred_at,
       activity_id, activity_type, description
FROM learning.activity_by_account_day
WHERE account_id = 11111111-1111-1111-1111-111111111111
  AND activity_day = '2026-11-25'
  AND occurred_at >= '2026-11-25T08:00:00Z'
  AND occurred_at <  '2026-11-25T11:00:00Z'
LIMIT 100;
```

The result contains three activities in default clustering order: `10:00`, `09:00`, `08:00`. The interval `[08:00, 11:00)` is **half-open**: it includes the start timestamp and excludes rows at `11:00`.

Adding `QueryOptions` while dropping `account_id` or `activity_day` from `WHERE` will not magically make the query efficient. **QueryOptions cannot fix a missing partition key.**

## 4. Connecting Spring Boot and Preparing the Entity

A **Spring Boot 3.x** application can add the starter:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-cassandra'
}
```

Configuration in `application.yml`:

```yaml
spring:
  cassandra:
    contact-points: 127.0.0.1
    port: 9042
    local-datacenter: dc1
    keyspace-name: learning
    schema-action: NONE
```

- `contact-points` sets the initial Java Driver endpoints. `127.0.0.1` works when Spring Boot runs on the host and the Cassandra container publishes port `9042`.
- If the app runs **in the same Docker network** as the Cassandra service, use the service hostname instead; `localhost` inside an app container refers to the app container itself.
- `local-datacenter` must match the DC name Cassandra advertises in `system.local`.
- `keyspace-name` must already exist; `schema-action: NONE` is appropriate when DDL is managed by migration scripts.
- On older Spring Boot versions, check the configuration namespace, as older examples used `spring.data.cassandra.*`.

### Entity Mapping for a Composite Primary Key

To keep the focus on `@Query`, this example places `@PrimaryKeyColumn` directly on the entity:

```java
package com.example.activity.domain;

import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("activity_by_account_day")
public class ActivityRecord {

    @PrimaryKeyColumn(name = "account_id", ordinal = 0,
        type = PrimaryKeyType.PARTITIONED)
    private UUID accountId;

    @PrimaryKeyColumn(name = "activity_day", ordinal = 1,
        type = PrimaryKeyType.PARTITIONED)
    private LocalDate activityDay;

    @PrimaryKeyColumn(name = "occurred_at", ordinal = 0,
        type = PrimaryKeyType.CLUSTERED, ordering = Ordering.DESCENDING)
    private Instant occurredAt;

    @PrimaryKeyColumn(name = "activity_id", ordinal = 1,
        type = PrimaryKeyType.CLUSTERED, ordering = Ordering.ASCENDING)
    private UUID activityId;

    @Column("activity_type")
    private String activityType;

    private String description;

    protected ActivityRecord() {
    }

    public UUID getAccountId() { return accountId; }
    public LocalDate getActivityDay() { return activityDay; }
    public Instant getOccurredAt() { return occurredAt; }
    public UUID getActivityId() { return activityId; }
    public String getActivityType() { return activityType; }
    public String getDescription() { return description; }

    // Add controlled constructor/factory and mutators
    // if the application needs to create/write ActivityRecord via repository.
}
```

This entity is **sufficient to illustrate reading/mapping**; in a real project, complete the constructors and instantiation logic. If you switch to `@PrimaryKeyClass`, map the key components and adjust the repository ID type accordingly. `QueryOptions` works independently of how the entity's ID is modeled.

## 5. Declaring `@Query` with a `QueryOptions` Parameter

This is the core pattern. The repository declares a method with four CQL-bound parameters and one `QueryOptions` parameter:

```java
package com.example.activity.repository;

import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.QueryOptions;
import org.springframework.data.cassandra.core.mapping.MapId;
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

import com.example.activity.domain.ActivityRecord;

public interface ActivityRepository
        extends CassandraRepository<ActivityRecord, MapId> {

    @Query(
        "SELECT account_id, activity_day, occurred_at, " +
        "activity_id, activity_type, description " +
        "FROM activity_by_account_day " +
        "WHERE account_id = ?0 AND activity_day = ?1 " +
        "AND occurred_at >= ?2 AND occurred_at < ?3 LIMIT 100"
    )
    List<ActivityRecord> findWindow(
        UUID accountId,
        LocalDate activityDay,
        Instant fromInclusive,
        Instant toExclusive,
        QueryOptions options
    );
}
```

Signature breakdown:

| Parameter Position | Java Type & Name | Position in `@Query` | Role |
| --- | --- | --- | --- |
| 1 | `UUID accountId` | `?0` | First component of partition key. |
| 2 | `LocalDate activityDay` | `?1` | Second component of partition key. |
| 3 | `Instant fromInclusive` | `?2` | Start bound, inclusive. |
| 4 | `Instant toExclusive` | `?3` | End bound, exclusive. |
| 5 | `QueryOptions options` | **No marker** | Statement execution configuration. |

**Do not make this mistake:** `QueryOptions` is a **special parameter**. Never write `?4` just because the method has a fifth Java parameter. If you want another data filter in CQL, declare a normal query parameter with its own type and placeholder.

### What Happens When the Method Is Called?

1. Spring Data reads the CQL defined in `@Query`.
2. `accountId`, `activityDay`, `fromInclusive`, and `toExclusive` are bound to `?0`…`?3`.
3. `QueryOptions` is recognized separately and its configured options are applied to the statement.
4. The Java Driver sends the request to Cassandra, routing via keyspace, contact points, local DC, and partition key.
5. Spring Data maps returned rows into `ActivityRecord` instances; because it returns `List`, the caller receives all returned rows, up to `100` per `LIMIT`.

Syntactically, `QueryOptions` does not strictly have to appear last, but **putting it last** makes the signature readable and reduces bind-index mistakes during maintenance. Keep an integration test suite to catch swapped `?0`/`?1` parameters or mapping errors.

## 6. Building QueryOptions with the Builder and Passing It from a Service

### 6.1. Complete Example with Common Options

```java
package com.example.activity.service;

import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.QueryOptions;
import org.springframework.stereotype.Service;

import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.example.activity.domain.ActivityRecord;
import com.example.activity.repository.ActivityRepository;

@Service
public class ActivityService {

    private final ActivityRepository repository;

    public ActivityService(ActivityRepository repository) {
        this.repository = repository;
    }

    public List<ActivityRecord> readWindow(
            UUID accountId, LocalDate day,
            Instant fromInclusive, Instant toExclusive) {

        if (accountId == null || day == null
                || fromInclusive == null || toExclusive == null) {
            throw new IllegalArgumentException(
                "Account, day, and time range are required");
        }

        if (fromInclusive.isAfter(toExclusive)) {
            throw new IllegalArgumentException(
                "from must be less than or equal to to");
        }

        if (fromInclusive.equals(toExclusive)) {
            return List.of();
        }

        QueryOptions options = QueryOptions.builder()
            .consistencyLevel(DefaultConsistencyLevel.LOCAL_ONE)
            .pageSize(25)
            .timeout(Duration.ofSeconds(3))
            .idempotent(true)
            .build();

        return repository.findWindow(
            accountId, day, fromInclusive, toExclusive, options);
    }
}
```

Explanation:

- `LOCAL_ONE`: an **illustrative consistency level for a lab with RF=1**, not a universal standard for every cluster and business flow.
- `pageSize(25)`: instructs the Java Driver to fetch results in chunks of roughly 25 rows; it does not cap the total query result at 25 rows.
- `timeout(Duration.ofSeconds(3))`: sets a per-statement wait limit; it does not alter server-side timeout configs or system-wide SLAs.
- `idempotent(true)`: marks this `SELECT` as a non-mutating read so the driver can apply configured retry/speculative-execution policies. Never blindly pass `true` for all writes.
- Applies `QueryOptions` to this single call without reconfiguring the entire `CqlSession`.

**Limitation:** This method reads **one partition** corresponding to `accountId` and `day`. If a caller passes a range spanning multiple days, the code will not automatically read other daily partitions. Either require ranges within the chosen bucket or add a bounded multi-bucket orchestration layer.

### 6.2. Creating a Reusable Base Profile

`QueryOptions` is immutable and built via a builder, so you can define a shared baseline for a family of queries:

```java
import java.time.Duration;

import org.springframework.data.cassandra.core.cql.QueryOptions;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;

QueryOptions baseReadOptions = QueryOptions.builder()
    .consistencyLevel(DefaultConsistencyLevel.LOCAL_ONE)
    .pageSize(50)
    .timeout(Duration.ofSeconds(3))
    .build();

QueryOptions compactReadOptions = baseReadOptions
    .mutate()
    .pageSize(20)
    .build();
```

`mutate()` initializes a builder from an existing `QueryOptions` to derive a new instance. This is convenient for sharing a default read profile while overriding one setting for a specific use case.

In production code, encapsulate options inside a **data-access policy** (factory or service) rather than letting arbitrary HTTP callers pick CL, timeouts, or tracing flags. Execution settings must be controlled, measured, and reviewed.

## 7. Common QueryOptions Fields

The following options belong to `QueryOptions.QueryOptionsBuilder` in modern Spring Data Cassandra releases:

| Option | Builder Example | Purpose | Watch Out For |
| --- | --- | --- | --- |
| **Consistency level** | `consistencyLevel(DefaultConsistencyLevel.LOCAL_ONE)` | Required replica acknowledgments per topology/CL for the request. | Does not change RF or provide transactional snapshot isolation across apps. |
| **Page size** | `pageSize(25)` | Target number of rows fetched per result-set chunk. | **Not** total row limit and not a page number/offset. |
| **Timeout** | `timeout(Duration.ofSeconds(3))` | Request wait limit in the driver. | Does not speed up heavy queries; a timeout does not prove a write failed. |
| **Idempotent** | `idempotent(true)` | Tells the driver whether retrying the statement is safe under policy. | Setting `true` on side-effecting writes risks duplicate effects. |
| **Tracing** | `tracing(true)` | Enables server-side Cassandra tracing for diagnostics. | Adds overhead and can expose query metadata; enable selectively only. |
| **Execution profile** | `executionProfile("read-profile")` | Selects a named profile configured in the Java Driver. | Profile must exist; verify precedence with explicit options. |
| **Keyspace** | `keyspace(CqlIdentifier.fromCql("learning"))` | Sets the statement keyspace when needed. | Changing keyspace does not create entity schemas, tables, or permissions there. |
| **Routing keyspace/key** | `routingKeyspace(...)`, `routingKey(...)` | Advanced token-aware routing overrides. | Wrong overrides misroute requests; prefer binding the full partition key. |
| **Serial consistency** | `serialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL)` | Applies to conditional/LWT phases in valid contexts. | Meaningless on ordinary `SELECT`s; does not increase read freshness arbitrarily. |

If working on older API branches, note that several `readTimeout(...)` overloads are **deprecated**; modern versions recommend `timeout(Duration)`. Never copy an old snippet with deprecated methods without checking current signatures.

### Set Only What You Need

You do not have to populate every option. For example, to override only page size:

```java
QueryOptions pageOnly = QueryOptions.builder()
    .pageSize(40)
    .build();
```

Unset fields inherit defaults from infrastructure, driver profiles, or annotations. This is much cleaner than repeating every Java Driver setting in every service.

### Can You Raise Timeout Extremely High to Make Errors Disappear?

Usually, no. If a query is slow because of a huge partition or heavy tombstones, raising the timeout merely keeps requests waiting longer and ties up resources. Measure latency, partition size, CL, and cluster health first, then tune timeouts against real SLOs.

## 8. QueryOptions Is a Special Parameter: Common Binding Mistakes

### 8.1. Wrong: Treating QueryOptions as a CQL Bind Value

**Incorrect** example:

```java
@Query(
    "SELECT * FROM activity_by_account_day " +
    "WHERE account_id = ?0 AND activity_day = ?1 " +
    "AND occurred_at >= ?2 AND occurred_at < ?3 " +
    "AND description = ?4"
)
List<ActivityRecord> incorrect(
    UUID accountId, LocalDate day, Instant from, Instant to,
    QueryOptions options
);
```

`?4` expects a **fifth data parameter**, whereas Spring Data treats `options` as a special parameter, not a bind value. Furthermore, filtering on `description` is invalid on this table without a dedicated query design or index.

Another mistake is trying to place `QueryOptions` inside the `@Query` string itself, such as "`USING CONSISTENCY ?`" like a data column. Driver-level options are never written as `WHERE` predicates.

### 8.2. Right: Separating Data Parameters from Execution Options

```java
@Query(
    "SELECT * FROM activity_by_account_day " +
    "WHERE account_id = ?0 AND activity_day = ?1 " +
    "AND occurred_at >= ?2 AND occurred_at < ?3 LIMIT 100"
)
List<ActivityRecord> correct(
    UUID accountId, LocalDate day, Instant from, Instant to,
    QueryOptions options
);
```

**Review rule:** Count **bound data values**, not total Java parameters. `QueryOptions` is Spring Data's execution control, so `?0`…`?3` index only the actual query arguments.

### 8.3. Keep `@Query` Synced When Adding or Editing Parameters

If you later add a filter on a supported clustering column or condition:

1. Check schema/CQL first to verify the restriction is valid.
2. Add a Java parameter for the new **data value**.
3. Update `?N` markers in order; never use `QueryOptions`'s position as a marker.
4. Run integration tests with distinct values to catch swapped `UUID`, `LocalDate`, or `Instant` bindings.
5. Confirm that the `QueryOptions` construction still matches performance and consistency policies.

Do not rely on the Java compiler to catch a mistyped CQL marker: errors may only surface at repository initialization or runtime execution.

## 9. Static `@Consistency`, Defaults, and Dynamic `QueryOptions`

Distinguish three levels of configuration:

1. **Driver / Spring Data defaults:** session, execution profile, and template defaults.
2. **`@Consistency` annotation** on a repository method: declares a static CL for that method.
3. **`QueryOptions` method parameter:** per-call configuration when options vary by use case.

Static example:

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import org.springframework.data.cassandra.repository.Consistency;

@Consistency(DefaultConsistencyLevel.LOCAL_ONE)
@Query(
    "SELECT * FROM activity_by_account_day " +
    "WHERE account_id = ?0 AND activity_day = ?1 LIMIT 100"
)
List<ActivityRecord> findDayStatic(
    UUID accountId, LocalDate day
);
```

> **Version note:** `@Consistency` belongs to Spring Data Cassandra repositories, though its argument type/signature can vary across branches; check your exact API before using the snippet. For projects preferring runtime options, the `QueryOptions` approach shown earlier is cleaner.

If a method combines **both** `@Consistency` and a `QueryOptions` carrying its own CL, verify the exact **application order and precedence** in your version rather than guessing. A more maintainable pattern is letting one clear policy own the CL of each read path.

Example of two use cases sharing one CQL query with different options:

```java
QueryOptions fastRead = QueryOptions.builder()
    .consistencyLevel(DefaultConsistencyLevel.LOCAL_ONE)
    .pageSize(50)
    .build();

QueryOptions strongerRead = QueryOptions.builder()
    .consistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .pageSize(50)
    .build();
```

These are **two conceptual profiles**, not a recommendation to use `LOCAL_QUORUM` in an RF=1 lab to "make reads stronger." With RF=3 in a local DC, `LOCAL_QUORUM` requires two valid replicas; with RF=1, local quorum is still just one replica.

| Approach | When Chosen | Advantage | Risk |
| --- | --- | --- | --- |
| Driver defaults | At session/profile setup | Less boilerplate, system-wide baseline | One default may not fit every query. |
| `@Consistency` | At method declaration | Static policy is immediately visible | Hard to reuse one method with different CLs. |
| `QueryOptions` | On every method call | Flexible CL, timeout, and page size | Letting callers choose freely can break consistency/latency SLAs. |

## 10. PageSize Is Neither LIMIT Nor API Pagination

A common misconception is thinking:

```java
QueryOptions.builder().pageSize(25).build();
```

means the query returns only **25 rows**. That is **false**.

### 10.1. Three Distinct Concepts

| Concept | Where? | Effect |
| --- | --- | --- |
| **`LIMIT 100`** | CQL in `@Query` | Caps the maximum at **100 rows** for a single query execution. |
| **`pageSize(25)`** | `QueryOptions` / Java Driver | Requests the result set in network fetch chunks of roughly **25 rows**. |
| **API pagination/cursor** | Repository method, `Pageable`/`Slice`/`Window`, or paging state | Controls how clients retrieve slices of data across multiple requests. |

Suppose `@Query` specifies `LIMIT 100`, options set `pageSize(25)`, and the method returns `List<ActivityRecord>`. If 70 matching rows exist, executing and iterating the result **fetches multiple driver pages** to assemble a 70-element list; it does not stop at 25 rows just because `pageSize` is 25.

```mermaid
sequenceDiagram
    participant API as Service / Repository
    participant Driver as Java Driver
    participant DB as Cassandra
    API->>Driver: @Query LIMIT 100, pageSize=25
    Driver->>DB: Fetch page 1
    DB-->>Driver: First rows
    Driver-->>API: Page 1 / Rows
    API->>Driver: Continue iterating to build List
    Driver->>DB: Fetch next page if more remain
    DB-->>Driver: Remaining rows
    Driver-->>API: Full iterated result
```

### 10.2. What If the API Really Wants 25 Rows per Page?

Design **API-level pagination**: use repository mechanisms returning `Slice`/`Window`, Java Driver paging state as supported by your version, or a keyset cursor aligned with the clustering key.

- In Cassandra, **paging state** is an opaque token bound to a specific statement and query parameters; never treat it as a SQL offset or a permanent durable ID.
- If concurrent writes happen between page requests, results across pages can shift; define a clear consistency/ordering contract.
- `Pageable` is not `QueryOptions`; combining multiple special parameters depends on framework repository rules in your version—always verify with integration tests instead of assuming every combination works.
- On a very large partition, materializing an entire `List` in the service still creates heap pressure regardless of how small `pageSize` is.

### 10.3. Beware Queries Without LIMIT

A `@Query("SELECT ... WHERE account_id = ?0 AND activity_day = ?1")` returning `List` can read a vast number of rows in a large partition. Adding `pageSize(25)` **does not cap the total row count**. Always combine `LIMIT`, paging, request caps, and workload-appropriate bucketing.

## 11. Consistency Level Must Align with RF and Topology

`QueryOptions.consistencyLevel(...)` chooses the **number of replica acknowledgments** required for an operation; it does not alter RF or the physical cluster topology.

Assuming **a single DC** with RF=3:

| CL | Required Replica Responses | General Effect |
| --- | ---: | --- |
| `LOCAL_ONE` | 1 replica in local DC | Often lower wait time, but risks reading from a replica that has not caught up. |
| `LOCAL_QUORUM` | 2 replicas in local DC | Stronger acknowledgment check; can raise latency and lower availability during replica failures. |
| `ALL` | 3 replicas | Sensitive to any slow or unavailable replica. |

In a **single-node lab with RF=1**, `LOCAL_QUORUM` still only needs one replica in that DC. You cannot evaluate RF=3 fault tolerance from a single-node lab.

### Does QueryOptions Guarantee "Reading the Latest Write"?

Not automatically. Read visibility depends on **read CL + write CL + RF + available replicas + write timestamps and conditional semantics**. Raising read CL cannot fix writes sent with the wrong partition key or wrong monetary conversion.

If your domain requires **linearizable compare-and-set**, design conditional/LWT writes and matching serial consistency settings; never use `LOCAL_QUORUM` on an ordinary `SELECT` as a substitute.

### Choose CL by Use Case, Never from User Input

Never let an HTTP parameter like `?consistency=ALL` pass straight into `QueryOptions.consistencyLevel(ALL)` unchecked. A caller could degrade latency or availability. Define a small set of **approved policies** per business flow, constrain choices, and monitor latency and errors.

## 12. Timeout, Idempotency, Retries, and Tracing

### 12.1. Request Timeouts Cannot Fix Bad Queries

`timeout(Duration.ofSeconds(3))` tells the driver how long to wait for the operation. Requests can time out for many reasons: slow replicas, resource saturation, huge partitions, excessive tombstones, unreachable CL, or network issues.

Sensible tuning steps:

1. Measure baseline, p95, and p99 latency by query fingerprint.
2. Verify `WHERE` supplies the full partition key and valid clustering restrictions.
3. Check rows read, `LIMIT`, page count, partition size, tombstones, and node load.
4. Cross-check CL against SLOs.
5. Only then pick a timeout within the API's request budget; overly long timeouts can exhaust application threads and connections.

**Do not misinterpret write timeouts:** Cassandra may have partially or fully applied a mutation before the client receives a timeout. For writes, design retries and idempotency around business semantics.

### 12.2. Idempotent: Metadata for the Driver, Not a Business Mechanism

`idempotent(true)` does not make a side-effecting operation safe to repeat. It **declares** that re-executing the statement is acceptable under your analyzed semantics.

- Normal `SELECT` queries perform no mutations and are generally idempotent.
- `UPDATE counter = counter + 1` is **not** idempotent when re-executed.
- `INSERT` with TTLs, server-generated timestamps, or state-dependent logic may differ across retries; never set `idempotent(true)` mechanically.
- LWT `IF NOT EXISTS`/`IF ...` must handle `[applied]` results and ambiguous timeout states according to business rules.

Whether the driver actually retries or runs speculative execution still depends on **driver policies**, error types, and configuration. `idempotent(true)` neither guarantees a retry will occur nor guarantees reading the exact same snapshot across attempts.

### 12.3. Tracing When Investigating Tough Issues

You can build temporary diagnostic options:

```java
QueryOptions debugRead = QueryOptions.builder()
    .pageSize(25)
    .tracing(true)
    .timeout(Duration.ofSeconds(5))
    .build();
```

**Tracing carries overhead** and generates detailed query metadata that can be sensitive. Enable it selectively in a lab or authorized diagnostic window with proper access and retention controls. Never enable `tracing(true)` for all production requests.

### 12.4. Execution Profiles

When driver execution profiles are configured via driver settings/documentation, you can select one:

```java
QueryOptions profileBased = QueryOptions.builder()
    .executionProfile("read-profile")
    .pageSize(25)
    .build();
```

`read-profile` is an **example name**, not a built-in default profile. If the named profile is undefined, requests fail at runtime. When combining a profile with explicit options, verify precedence in your running version.

## 13. What QueryOptions Cannot Do

Common misconceptions that lead to misconfiguration:

| Goal | Does QueryOptions Solve It? | Proper Approach |
| --- | --- | --- |
| Find all events by `description` across the cluster | **No** | Design query-driven tables/indexes; do not rely on `ALLOW FILTERING` by default. |
| Automatically add a date filter when account is bound | **No** | Update `@Query` and pass the exact `LocalDate activityDay`. |
| Turn a `SELECT` into "return only 25 results" | `pageSize` **no** | Use `LIMIT` / API-level pagination. |
| Sort results by any arbitrary column | **No** | Cassandra only orders by clustering keys within valid restrictions; model tables accordingly. |
| Create a keyspace or raise RF | **No** | Manage schema/topology via CQL and operations procedures. |
| Create indexes automatically | **No** | Deliberately choose indexes or read tables and benchmark performance. |
| Set username/password/TLS per request | **No** | Configure `CqlSession`/driver and proper secret management. |
| Guarantee a delete/insert runs only once | **No** | Design LWT/idempotency and conflict handling. |
| Fix clock skew or time-zone bugs | **No** | Normalize `Instant`/`LocalDate` in the business time zone. |
| Automate multi-partition distributed transactions | **No** | Design Cassandra-appropriate workflows, reconciliation, and consistency rules. |

### Advanced Keyspace/Routing Options

The builder exposes keyspace and routing options. This is **not** a way to swap an entity's schema with a string: if entity mapping and `@Query` target a fixed table, setting another keyspace on the statement will not make that table or its columns exist there.

In single-keyspace applications, let the session and Spring Data configuration own the keyspace. Avoid setting raw routing keys or tokens manually when the full partition key is bound and the driver already computes token-aware routing.

### Serial Consistency

`serialConsistencyLevel(...)` applies to **conditional statements / LWTs**. Do not apply it to ordinary `SELECT` queries thinking it guarantees fresher reads; when working with LWTs, learn their serial phase, normal consistency, timeouts, and retry pitfalls separately.

## 14. Common Errors and Troubleshooting

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Repository reports missing bind parameter or invalid query | Treating `QueryOptions` as `?N` in `@Query`, or reordering parameters. | Count only **query arguments**, verify `?0`…`?3`, and test startup/execution. |
| `QueryOptions` imported from wrong package | Using an unrelated class or confusing with core `Query`. | Import `org.springframework.data.cassandra.core.cql.QueryOptions`. |
| Compile error on `readTimeout(...)` or deprecation warning | Using API from an older Spring Data release. | Prefer `timeout(Duration)` on modern branches; check Javadoc. |
| `pageSize(25)` set, yet repository returns 70 rows | Page size controls fetch chunks; `List` collects across pages. | Add `LIMIT` and use proper paging APIs when 25-row API pages are needed. |
| Query remains slow despite smaller page size | Huge partition, many tombstones, wide scan, RF/CL, or slow node. | Profile query/cluster; redesign bucketing, bound data, and manage paging. |
| `ReadTimeoutException` after lowering timeout | Timeout budget tighter than real latency; slow query or cluster. | Compare SLO, p95/p99, retries, and cluster load before tuning. |
| `UnavailableException` at high CL | Too few replicas available to satisfy CL in DC/topology. | Check RF, live replicas, DC, and CL; do not just bump timeout. |
| Query with `QueryOptions` still throws `InvalidQueryException` | `WHERE` violates partition/clustering rules or invalid CQL. | Fix schema/query; `QueryOptions` does not alter query restrictions. |
| Missing rows around midnight | Writer and reader compute `activity_day` in different time zones. | Standardize bucketing rules and handle any mis-bucketed data migration. |
| `@Query` and derived query return different results | Differing predicates, `LIMIT`, sort order, or execution options. | Compare generated CQL, bound values, CL, and applied options. |
| Calling `executionProfile("read-profile")` fails | Profile is not defined in Java Driver config. | Define a valid profile and test startup/queries; never assume defaults exist. |
| Latency rises after enabling tracing | Tracing adds execution and metadata overhead. | Enable selectively only and turn off after diagnosis. |
| LWT does not apply even though no exception is thrown | `IF NOT EXISTS`/`IF` condition evaluated false. | Inspect `[applied]` and handle conflicts; options do not report conditional success. |

### Recommended Diagnostic Order

1. **CQL**: does the raw query run with the same partition key and literals in `cqlsh`?
2. **Binding**: do `?0`, `?1`, `?2`, `?3` match types and positions, and is `QueryOptions` excluded from markers?
3. **Session**: is the app connected to the intended host, port, keyspace, and local DC?
4. **Options**: which CL, `pageSize`, and timeout are actually applied? Is an execution profile or annotation overriding them?
5. **Results**: do `LIMIT` and `List`/`Slice` match the goal?
6. **Cluster**: are nodes/replicas healthy, RF/CL compatible, and what do latency and tombstones look like?
7. **Domain logic**: are time boundaries, time zones, and bucketing consistent between writers and readers?

## 15. Practice Exercises: Same `@Query`, Different `QueryOptions`

### Exercise 1 — From Repository Method to CQL

Using `learning.activity_by_account_day` and the three sample rows, invoke:

```java
UUID accountId = UUID.fromString(
    "11111111-1111-1111-1111-111111111111");

LocalDate day = LocalDate.of(2026, 11, 25);
Instant from = Instant.parse("2026-11-25T08:00:00Z");
Instant to = Instant.parse("2026-11-25T11:00:00Z");

QueryOptions options = QueryOptions.builder()
    .consistencyLevel(DefaultConsistencyLevel.LOCAL_ONE)
    .pageSize(25)
    .build();

List<ActivityRecord> rows =
    repository.findWindow(accountId, day, from, to, options);
```

Expect **3 rows**, in default clustering order `10:00`, `09:00`, `08:00`.

Explain why `options` is not bound as `?4` and why `?0`…`?3` must keep their order even if you change how `QueryOptions` is constructed.

### Exercise 2 — Proving `pageSize` Is Not `LIMIT`

Insert at least 60 activities into the **same partition**, each with a distinct `activity_id`. Execute a query with `LIMIT 100` using:

- `pageSize(10)`.
- `pageSize(25)`.
- `pageSize(50)`.

When the method returns `List` and all results are consumed, the returned row count follows **the dataset and `LIMIT`**, not 10/25/50. Observe latency and fetch counts using appropriate monitoring tools; never ship tiny page sizes to production merely because a lab passed.

### Exercise 3 — Changing Timeout Without Changing the Query Pattern

Using the same `@Query`, call with `timeout(Duration.ofMillis(500))` and `timeout(Duration.ofSeconds(3))` in a controlled lab environment. Record timeout behavior and latency **without deliberately overloading a shared cluster**. Explain why increasing the timeout cannot fix an oversized partition.

### Exercise 4 — CL and RF

On an RF=1 lab, test `LOCAL_ONE` and `LOCAL_QUORUM` as supported by the cluster; explain why neither simulates a **2-of-3 quorum**. If given a dedicated multi-node RF=3 test cluster, evaluate required replica responses and latency when one replica becomes unavailable.

### Exercise 5 — Catching a Bind Error

Create a temporary lab method that intentionally puts `?4` in `@Query` when there are only four query arguments plus `QueryOptions`. Inspect the error reported by the framework/driver, then fix it back to `?0`…`?3`. Do not leave the broken method in deployment branches.

### Exercise 6 — `QueryOptions` with Derived Queries

Alongside `@Query`, you can declare a partition-aligned derived method such as:

```java
List<ActivityRecord> findByAccountIdAndActivityDay(
    UUID accountId, LocalDate activityDay, QueryOptions options
);
```

Compare passing options here with `findWindow` declared via `@Query`. Note that **passing the same `QueryOptions` object does not mean the two CQL queries share the same predicates or result limits**.

## 16. Review Checklist

- [ ] `@Query` contains Cassandra-valid CQL matching the primary key and partition key.
- [ ] `QueryOptions` is imported from `org.springframework.data.cassandra.core.cql`.
- [ ] `QueryOptions` is declared as a special parameter without consuming a `?N` marker.
- [ ] Query arguments use CQL-compatible Java types (`UUID`, `LocalDate`, `Instant`…).
- [ ] Full partition key is present, ranges follow clustering keys, and `ALLOW FILTERING` is not masking design flaws.
- [ ] `consistencyLevel` aligns with RF/DC, business goals, and read/write CL policies.
- [ ] `pageSize` is not confused with `LIMIT`, offset, or API page numbers.
- [ ] `List`-returning methods have bounded results; true API pagination uses `Slice`/`Window`/paging state contracts.
- [ ] `timeout` aligns with SLOs and measured latency rather than hiding cluster issues.
- [ ] `idempotent(true)` is set only when re-execution is genuinely safe; retry policies are understood.
- [ ] Tracing is enabled selectively without inflating overhead or leaking sensitive data.
- [ ] `@Consistency`, execution profiles, and dynamic `QueryOptions` are not mixed with unclear precedence.
- [ ] `QueryOptions` is not misused to alter TTLs, schemas, auth/TLS, or LWT semantics.
- [ ] Integration tests cover multiple page sizes, timeouts, CLs, and invalid bind cases.
- [ ] Latency, request timeouts, retries, partition sizes, and tombstones are monitored.
- [ ] Query execution tuning is separated from business inputs, with runtime options strictly controlled.

## 17. References

- [Spring Data Cassandra — Cassandra-specific Query Methods](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/query-methods.html): explains `QueryOptions` as a special parameter supported on both derived and `@Query` repository methods.
- [Spring Data Cassandra 4.4 — QueryOptions API](https://docs.spring.io/spring-data/cassandra/docs/4.4.x/api/org/springframework/data/cassandra/core/cql/QueryOptions.html): `QueryOptions` class and `builder()`.
- [Spring Data Cassandra — QueryOptionsBuilder API](https://docs.spring.io/spring-data/cassandra/docs/current/api/org/springframework/data/cassandra/core/cql/QueryOptions.QueryOptionsBuilder.html): builder options such as consistency, page size, and timeout.
- [Spring Data Cassandra — Prepared Statements](https://docs.spring.io/spring-data/cassandra/reference/cassandra/prepared-statements.html): preparing/binding values to avoid concatenating arbitrary input into CQL.

When consulting documentation, always match the exact **Spring Boot, Spring Data Cassandra, and Java Driver** versions used in your application.

**Conclusion:** Passing `QueryOptions` to a `@Query` repository method cleanly **separates CQL data criteria from execution policy**. Parameters `?0`…`?N` decide which rows are queried, while `QueryOptions` sets consistency, page size, and timeout for that invocation. Regardless of API flexibility, correct and fast execution still depends on **query-driven schema design, partition keys, replication/CL, paging, idempotency, and performance observability**.
