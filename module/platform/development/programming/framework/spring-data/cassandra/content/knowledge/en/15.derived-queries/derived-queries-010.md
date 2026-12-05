# @Consistency for Method-Level Consistency

In **Spring Data Cassandra**, a repository method can derive CQL from its name like `findByKeyTenantIdAndKeyDeviceIdAndKeyReadingDay(...)`, or execute CQL declared via `@Query`. Beyond choosing **which rows to read**, a distributed system must also decide **how many replicas must respond** before an operation is considered successful. That is the role of the *consistency level* (CL) in Apache Cassandra.

The **`@Consistency`** annotation declares a static CL directly on a **repository query method**. It does not alter partition keys, does not create multi-table transactions, does not automatically adjust CL for every write, and does not guarantee every read observes the newest data. This lesson in the **Derived Queries** chapter focuses on declaring it accurately, understanding its guarantee boundaries, picking a CL matching the use case, and testing behavior against a real cluster.

Examples use Spring Data Cassandra paired with **Java Driver 4**. In modern Spring Data Cassandra releases, the annotation's full name is `org.springframework.data.cassandra.repository.Consistency` and accepts `com.datastax.oss.driver.api.core.DefaultConsistencyLevel`. Projects using Java Driver 3 or older Spring Data versions may use a different enum package; do not mix snippets across versions.

## 1. What Is a Consistency Level?

Cassandra distributes a partition's data across multiple **replicas** according to the keyspace's replication strategy and replication factor (RF). Each read/write operation specifies a **consistency level** indicating how many replicas must respond before the coordinator can return success.

For example, in a keyspace with **RF = 3 within one data center**:

- With `LOCAL_ONE`, a read needs one qualifying replica in the local data center to respond.
- With `LOCAL_QUORUM`, the operation needs a local majority: `floor(3 / 2) + 1 = 2`.
- With `ALL`, all involved replicas must respond; availability drops if any replica fails.

On writes, Cassandra can send mutations to owning replicas; CL primarily dictates **how many acknowledgments to wait for** before returning success. On reads, the coordinator gathers enough responses per CL and may perform additional replica checks/reconciliation depending on read type and version.

```mermaid
flowchart TB
    A["Service calls repository method"] --> Q["CQL query + consistency level"]
    Q --> C["Cassandra Coordinator"]
    C --> R1["Replica A"]
    C --> R2["Replica B"]
    C --> R3["Replica C"]
    R1 --> ACK["Check response count against CL"]
    R2 --> ACK
    R3 --> ACK
    ACK --> OUT["Return results or timeout / unavailable error"]
```

This diagram is conceptual: the coordinator does not necessarily send identical read requests to all three replicas under every CL. Keep in mind that **CL is a property of the CQL operation and topology**, not an intrinsic property of an entity class.

## 2. What Scope Does `@Consistency` Control?

In Spring Data Cassandra, the annotation is used as follows:

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import org.springframework.data.cassandra.repository.Consistency;

@Consistency(DefaultConsistencyLevel.LOCAL_QUORUM)
```

This annotation is placed **on a repository query method**. It applies the declared CL to queries executed through that method, covering both **derived queries** and CQL queries declared via `@Query` within repository query methods.

| Declaration Site / Invocation | Can Use `@Consistency` Like This? | What Control to Know |
| --- | --- | --- |
| `findBy...` derived query method | **Yes** | Place annotation directly on the method |
| Repository query method with `@Query` | **Yes** | Can combine `@Consistency` with `@Query` |
| Query method taking `QueryOptions` | Has its own dynamic options mechanism | Pass consistency inside `QueryOptions`, no static annotation needed |
| `CassandraRepository.save(...)` inherited from CRUD API | Do not assume a finder annotation controls this operation | Configure appropriate write options / driver settings |
| Direct calls to `CassandraTemplate`, `CqlTemplate`, `CqlSession` | **No**, annotations on repositories do not carry over | Configure options on template / driver / statement |
| Entire repository interface | Not a direct type-level place for `@Consistency` | Declare on each query method needing non-default CL |

In other words, `@Consistency` is **per-query-method configuration**, not a switch that flips the whole application into strong consistency mode. When a service calls a repository method and then calls a template, the two calls can run with different CLs.

If no CL is specified via annotation or query options, the operation uses the **active defaults** from the Spring Data CQL layer, execution profile, or Java Driver configuration depending on the call path. Never assume every environment defaults to `LOCAL_QUORUM`; check the actual configuration.

## 3. Sample Cassandra Table by Access Pattern

An application stores device readings by tenant, device, and UTC day:

```sql
CREATE TABLE readings_by_device_day (
    tenant_id     text,
    device_id     text,
    reading_day   date,
    reading_time  timeuuid,
    temperature_c decimal,
    PRIMARY KEY ((tenant_id, device_id, reading_day), reading_time)
) WITH CLUSTERING ORDER BY (reading_time DESC);
```

The schema has a **composite partition key** `(tenant_id, device_id, reading_day)` and a **clustering column** `reading_time`. Two practical read requirements:

1. A dashboard reads recent readings for a device on a given day and can tolerate slight synchronization lag.
2. An investigation screen re-reads data at higher consistency to lower the risk of seeing stale replica state after an acknowledged write.

A clearly scoped query:

```sql
SELECT tenant_id, device_id, reading_day,
       reading_time, temperature_c
FROM readings_by_device_day
WHERE tenant_id = ?
  AND device_id = ?
  AND reading_day = ?;
```

**All three partition key components are required** to query one partition. `@Consistency` does not allow omitting `device_id` or `reading_day` and asking Cassandra to scan all tenant data. Consistency level and `WHERE` condition validity are **two independent concerns**.

## 4. Mapping Entities with Composite Keys

Use `@PrimaryKeyClass` to model the table's complete primary key:

```java
import java.io.Serializable;
import java.time.LocalDate;
import java.util.UUID;
import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class ReadingKey implements Serializable {
    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
            type = PrimaryKeyType.PARTITIONED)
    private String tenantId;

    @PrimaryKeyColumn(name = "device_id", ordinal = 1,
            type = PrimaryKeyType.PARTITIONED)
    private String deviceId;

    @PrimaryKeyColumn(name = "reading_day", ordinal = 2,
            type = PrimaryKeyType.PARTITIONED)
    private LocalDate readingDay;

    @PrimaryKeyColumn(name = "reading_time", ordinal = 3,
            type = PrimaryKeyType.CLUSTERED,
            ordering = Ordering.DESCENDING)
    private UUID readingTime;

    public ReadingKey() {}

    // Implement constructor, getters/setters,
    // equals(), and hashCode() covering all four key components.
}
```

```java
import java.math.BigDecimal;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("readings_by_device_day")
public class DeviceReading {
    @PrimaryKey
    private ReadingKey key;

    @Column("temperature_c")
    private BigDecimal temperatureC;

    public DeviceReading() {}

    // Implement constructor and getters/setters.
}
```

These are two **mapping skeletons**, not standalone compilable source files: the noted methods must be implemented. The `UUID` for `reading_time` must be a genuine `timeuuid` when writing; do not substitute `UUID.randomUUID()` (UUID v4) automatically for a timeuuid.

Putting time in the clustering column supports sorting **within each partition**. If an API reads across multiple days, the service must coordinate multiple partitions regardless of the declared CL.

## 5. Attaching `@Consistency` to a Derived Query Method

A repository can declare distinct CLs for two read scenarios:

```java
import java.time.LocalDate;
import java.util.List;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Consistency;

public interface DeviceReadingRepository
        extends CassandraRepository<DeviceReading, ReadingKey> {

    @Consistency(DefaultConsistencyLevel.LOCAL_ONE)
    List<DeviceReading> findByKeyTenantIdAndKeyDeviceIdAndKeyReadingDay(
            String tenantId, String deviceId, LocalDate readingDay);
}
```

In this derived method, Spring Data parses `findByKeyTenantIdAndKeyDeviceIdAndKeyReadingDay` into property paths `key.tenantId`, `key.deviceId`, and `key.readingDay`. Because those three properties form the full partition key, the expected query matches:

```sql
SELECT * FROM readings_by_device_day
WHERE tenant_id = ?
  AND device_id = ?
  AND reading_day = ?;
```

This method uses CL `LOCAL_ONE`. **The method name determines data conditions; the annotation determines the consistency option.** The CQL statement itself contains no `LOCAL_ONE` keyword; the driver attaches CL to the statement's execution options.

When you need two static CL levels for the same read path, define two methods with **distinct business names**, such as `findRecentForDashboard` and `findRecentForInvestigation`, rather than abusing same-named overloads. The `@Query` example next illustrates this explicit approach.

## 6. Combining `@Query` and `@Consistency` on the Same Method

When you want explicit row limits and clear intent per read path, write explicit CQL:

```java
import java.time.LocalDate;
import java.util.List;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Consistency;
import org.springframework.data.cassandra.repository.Query;

public interface ReadingFeedRepository
        extends CassandraRepository<DeviceReading, ReadingKey> {

    @Consistency(DefaultConsistencyLevel.LOCAL_ONE)
    @Query("SELECT * FROM readings_by_device_day " +
           "WHERE tenant_id = ?0 AND device_id = ?1 " +
           "AND reading_day = ?2 LIMIT 20")
    List<DeviceReading> findRecentForDashboard(
            String tenantId, String deviceId, LocalDate readingDay);

    @Consistency(DefaultConsistencyLevel.LOCAL_QUORUM)
    @Query("SELECT * FROM readings_by_device_day " +
           "WHERE tenant_id = ?0 AND device_id = ?1 " +
           "AND reading_day = ?2 LIMIT 20")
    List<DeviceReading> findRecentForInvestigation(
            String tenantId, String deviceId, LocalDate readingDay);
}
```

Both methods hit **the exact same table, conditions, and `LIMIT 20`**, yet request different CLs:

- `findRecentForDashboard`: favors local read latency and availability when the business accepts potentially reading an unconverged replica.
- `findRecentForInvestigation`: requires a majority of replicas in the local data center to respond, potentially increasing latency or error rates during cluster degradation.

`LIMIT 20` caps only the returned row count; it does not replace driver **page size**, does not provide next-page pagination, and does not alter the requirement to supply the full partition key. Methods still must run against the keyspace/schema matching the entity.

In real code, base your CL policy on **SLAs, topology, and write paths**, rather than sprinkling annotations randomly to make queries "feel safer."

## 7. Static Consistency Level vs. Dynamic `QueryOptions`

Spring Data Cassandra lets a query method accept a special `QueryOptions` parameter. This argument is not bound into `WHERE` conditions; it supplies **query execution options**.

Example method **without `@Consistency`** so the caller chooses CL:

```java
import java.time.LocalDate;
import java.util.List;
import org.springframework.data.cassandra.core.cql.QueryOptions;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface ConfigurableReadingRepository
        extends CassandraRepository<DeviceReading, ReadingKey> {

    List<DeviceReading> findByKeyTenantIdAndKeyDeviceIdAndKeyReadingDay(
            String tenantId, String deviceId, LocalDate readingDay,
            QueryOptions options);
}
```

Example service constructing options:

```java
import java.time.LocalDate;
import java.util.List;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import org.springframework.data.cassandra.core.cql.QueryOptions;

public List<DeviceReading> loadReadings(
        ConfigurableReadingRepository repository,
        String tenantId, String deviceId, LocalDate day) {

    QueryOptions options = QueryOptions.builder()
            .consistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
            .pageSize(100)
            .build();

    return repository
            .findByKeyTenantIdAndKeyDeviceIdAndKeyReadingDay(
                    tenantId, deviceId, day, options);
}
```

In this example:

- `consistencyLevel(...)` sets CL **for that call**.
- `pageSize(100)` tunes driver fetch chunk size, **not total row count**. To avoid unbounded reads, pair with `LIMIT` or explicit pagination contracts.
- `tenantId`, `deviceId`, and `day` still must point to a valid partition.

**Never mix static `@Consistency` with dynamic `QueryOptions` on the same method and assume fixed override rules** without verifying your exact Spring Data Cassandra version. Keeping fixed-CL methods separate from service-controlled CL methods makes code easier to review and test.

## 8. LOCAL_ONE and LOCAL_QUORUM in Practice

Assume a keyspace uses `NetworkTopologyStrategy` with local RF = 3. Reading the same partition previously written in that data center:

| Read CL | Local Replicas Required | Typical Advantage | Limitation |
| --- | ---: | --- | --- |
| `LOCAL_ONE` | 1 | Lower latency and fewer required responses | May read stale state if replicas have not converged |
| `LOCAL_QUORUM` | 2 | Can intersect with quorum-written replicas, lowering stale-read risk | Needs more healthy replicas; can hit timeouts / unavailable |
| `ALL` | 3 in single-DC example | Waits for every replica | Fails readily if a single replica is down |

These are **response-level principles**, not millisecond or throughput guarantees. In multi-datacenter clusters, `LOCAL_QUORUM` is evaluated **within the coordinator's local data center**, unlike cluster-wide `QUORUM`.

### 8.1. Read-After-Write Must Account for Write CL Too

A familiar rule across replicas within the same scope is:

\[
R + W > RF
\]

Where `R` is the number of replicas responding to reads, `W` is the number of replicas acknowledging writes, and `RF` is the corresponding replication factor. With local RF = 3:

| Write CL | Read CL | R + W | Interpretation |
| --- | --- | ---: | --- |
| `LOCAL_QUORUM` (2) | `LOCAL_QUORUM` (2) | 4 > 3 | Overlap guaranteed between local quorum sets |
| `LOCAL_ONE` (1) | `LOCAL_QUORUM` (2) | 3 = 3 | No overlap guarantee from replica counts alone |
| `LOCAL_QUORUM` (2) | `LOCAL_ONE` (1) | 3 = 3 | No overlap guarantee from replica counts alone |
| `LOCAL_ONE` (1) | `LOCAL_ONE` (1) | 2 < 3 | High chance read hits a replica missing the new write |

**The quorum intersection condition** lets you reason about an acknowledged write followed by a read in the same data center without complex concurrent updates/deletes. It does not turn Cassandra into a linearizable ACID transaction system across partitions. For write contention, write timestamps, cross-DC replication, or conditional rules like "create only if absent", analyze deeper and consider **lightweight transactions (LWT)**.

### 8.2. Choosing CL from Business Requirements

- **Dashboards/metrics tolerating seconds of lag:** `LOCAL_ONE` can fit when the API tolerates missing very recent updates temporarily.
- **Immediate read after a quorum write in the same DC:** `LOCAL_QUORUM` on both reads and writes makes sense when overlapping replica sets are desired.
- **Sensitive approval/reconciliation flows:** evaluate business invariants, latency budgets, idempotency, and verification checks; raising CL alone does not solve everything.
- **Multi-datacenter systems:** check replica placement, the driver's local DC, and cross-DC replication; never assume `LOCAL_QUORUM` in DC A means data has reached replicas in DC B.

**Higher consistency does not mean "always better."** It can hurt availability when multiple local replicas degrade; APIs with strict availability SLAs sometimes choose lower CL paired with business-level recovery.

## 9. What `@Consistency` Cannot Solve

### 9.1. Cannot Fix Queries Missing a Partition Key

The following CQL **does not fit** `readings_by_device_day`:

```sql
-- Missing tenant_id and reading_day from composite partition key.
SELECT * FROM readings_by_device_day
WHERE device_id = ?;
```

Putting `@Consistency(DefaultConsistencyLevel.LOCAL_QUORUM)` on the method generating this query **does not turn it into a valid or efficient read path**. The solution is query-driven table design, supplying full keys, or a dedicated read model—not raising CL or adding `ALLOW FILTERING` arbitrarily.

### 9.2. Does Not Configure CL for All Write Operations

A service might execute:

```java
repository.save(reading);
repository.findByKeyTenantIdAndKeyDeviceIdAndKeyReadingDay(
        tenantId, deviceId, readingDay);
```

If you annotate only the **read query method**, never conclude `save(...)` inherits the same CL. For writes, configure write options or write APIs supporting write CL, and verify which mechanism actually takes effect in your library version.

Java Driver 4 example setting CL directly on a write bound statement:

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

// preparedInsert is a PreparedStatement for a valid INSERT statement.
BoundStatement write = preparedInsert.bind(
        tenantId, deviceId, readingDay, readingTime, temperatureC)
        .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM);

// session.execute(write);
```

This example assumes the `INSERT` statement is already prepared with matching column order and bind types; `readingTime` must be a valid timeuuid UUID. The point is illustrating **statement-level write CL**, not requiring every repository to bypass Spring Data for raw driver calls.

### 9.3. Does Not Guarantee Cross-Partition Snapshots

If a request aggregates 30 days of metrics, the service may have to query 30 partitions. Each `LOCAL_QUORUM` query only governs replica responses **for that single operation**; it never provides an atomic point-in-time snapshot across all 30 partitions. New data arriving between reads can cause results to reflect slightly different instants.

### 9.4. Does Not Replace LWT / Serial Consistency

For "create record only if it does not exist", look at CQL `IF NOT EXISTS` and **lightweight transactions**. `SERIAL`/`LOCAL_SERIAL` apply to the consensus phase of conditional writes; never use them as ordinary read levels replacing `LOCAL_QUORUM`. Putting `@Consistency` on a finder never turns a `read → check → write` sequence into an atomic operation.

## 10. Timeouts, Unavailable, and Not Found Are Distinct States

A repository method can finish in several ways:

| Outcome | Meaning | How to Handle |
| --- | --- | --- |
| Rows returned | Query succeeded under chosen CL and predicates | Process data per business logic |
| Empty list / not found | Query executed cleanly; no matching rows in observable state | Return empty result or 404 per API contract |
| Unavailable | Insufficient replicas available to satisfy CL at execution time | Inspect cluster health, topology, CL |
| Read timeout | Insufficient responses received within timeout window | Monitor latency, nodes, resources, retry policy |
| CQL / mapping error | Missing column/table, invalid key predicate, type mismatch | Fix schema/query/mapping, never lower CL to hide bugs |

**Never catch every exception and return an empty list.** When `LOCAL_QUORUM` lacks enough replicas, that does not prove data is absent; returning empty hides an outage and can drive wrong business decisions.

Lowering CL to "fix" timeouts without analysis silently weakens your consistency contract. If degrading from `LOCAL_QUORUM` to `LOCAL_ONE` during incidents is intentional, document the business approval, scope the fallback, and surface stale-data indicators to consumers.

## 11. Verifying Annotations and Testing Against Real Cassandra

A test checking via reflection whether a method carries an annotation is **not enough** to prove the driver executes CQL with that CL. Run integration tests and observe actual execution:

1. Create a keyspace with your target replication factor and prepare `readings_by_device_day`.
2. Build `CqlSession` and repositories using production-like application config; avoid mocking the entire data access layer.
3. Insert test rows, invoke both `LOCAL_ONE` and `LOCAL_QUORUM` methods, and verify returned data matches the target partition.
4. Enable query/statement metadata logging or controlled tracing to confirm the CL applied. Tracing carries overhead—never enable it broadly in production.
5. Simulate slow/down nodes in an environment **safe for fault injection**, verifying timeout/unavailable handling instead of breaking a production cluster.
6. Check what CL the write path uses; evaluate read-after-write only once both sides are known.
7. Test multi-bucket queries and row limits, checking exactly **how many partitions** get read.

In tests combining `@Consistency` and `QueryOptions`, explicitly verify your library version's precedence rules rather than guessing when both are present. When multiple apps/modules share a cluster, also check read paths that do not go through annotated repository methods.

## 12. Method-Level CL Selection Checklist

1. **State the consistency contract:** can the API accept stale reads? Which writes must be visible immediately, and in which DC?
2. **Measure topology:** replication strategy, per-DC RF, driver local DC, and replica health.
3. **Design valid queries:** full partition keys and bounded results; CL never replaces schema/query design.
4. **Choose static vs. dynamic:** `@Consistency` for fixed-CL methods; `QueryOptions` for service-controlled per-call options.
5. **Check write CL:** never infer write consistency from a finder annotation.
6. **Separate normal CL from serial CL:** LWT has its own mechanism and cost.
7. **Design error handling:** never merge timeouts/unavailable into "not found"; bound retries and only retry when safe.
8. **Observe trade-offs:** p50/p95/p99 latency, error rates, read repair, node load across CLs.
9. **Test on real versions:** packages for `@Consistency`/`DefaultConsistencyLevel`, query derivation, and option precedence must match your Spring Data/driver versions.

## 13. Scenario Exercises

**Exercise A.** A query method has `@Consistency(DefaultConsistencyLevel.LOCAL_QUORUM)` and omits `device_id`, while the partition key is `(tenant_id, device_id, reading_day)`. Does higher CL make the query valid?

**Answer:** No. CL only governs replica response thresholds for the operation; it never fixes missing partition key conditions. Supply full keys or design another read model.

**Exercise B.** In a DC with RF=3, writers use `LOCAL_ONE` and readers use `LOCAL_QUORUM`. Can you guarantee readers always see the latest write via quorum math?

**Answer:** No. With `W=1` and `R=2`, `R+W=3`, which is not strictly greater than RF=3; counting alone gives no overlap guarantee between the two replica sets.

**Exercise C.** Dashboards accept slight lag, while reconciliation pages need higher freshness. Must every repository query method share the same CL?

**Answer:** Not necessarily. You can use `@Consistency(LOCAL_ONE)` for dashboard reads and `@Consistency(LOCAL_QUORUM)` for reconciliation reads, after checking write CL and business requirements first.

**Exercise D.** A repository `findBy...` has `@Consistency(LOCAL_QUORUM)`, and later the service calls `CqlTemplate` to read an auxiliary table. Is the template call guaranteed to use `LOCAL_QUORUM`?

**Answer:** No. An annotation on a repository query method does not propagate to independent template calls; templates/drivers need their own CL configuration.

**Exercise E.** An application catches `ReadTimeoutException` and returns `Optional.empty()`, treating it as "no result." What is wrong?

**Answer:** A timeout means the read failed to finish under the requested conditions, not that the data does not exist. Classify infrastructure failures and handle errors properly without corrupting business state.

## Conclusion

**`@Consistency`** in Spring Data Cassandra declares a **static consistency level per repository query method**, covering both derived queries and `@Query` methods. `LOCAL_ONE` and `LOCAL_QUORUM` control how many local replicas must respond, trading off **observable freshness, latency, and availability**. Evaluating read-after-write requires knowing **both read CL and write CL**, replication factor, and data centers involved.

Follow the sequence: **define the query contract → design partition keys → choose CL from business needs and topology → declare annotations/options → test on real Cassandra → monitor errors and performance**. Never use `@Consistency` as a substitute for query-driven table design, validation, paging, LWT, or proper distributed data handling.

### References

- Spring Data Cassandra — [Cassandra-specific Query Methods](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/query-methods.html), sections on *Query Options* and `@Consistency`.
- Spring Data Cassandra — [`Consistency` annotation API](https://docs.spring.io/spring-data/cassandra/docs/current/api/org/springframework/data/cassandra/repository/Consistency.html).
- Apache Cassandra — [Dynamo / Tunable Consistency](https://cassandra.apache.org/doc/latest/cassandra/architecture/dynamo.html), explaining `LOCAL_ONE`, `LOCAL_QUORUM`, and `R + W > RF`.
