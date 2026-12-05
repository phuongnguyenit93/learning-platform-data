# LOCAL_ONE, LOCAL_QUORUM, and the Role of the Local Datacenter

In **Spring Data Cassandra**, a `findBy...` call, `CassandraTemplate.select(...)`, or a query executed through `CqlTemplate` ultimately becomes a CQL operation on **Apache Cassandra**. The outcome of that operation depends not only on `WHERE`, the partition key, and the stored data, but also on the **consistency level** and how data is replicated across **datacenters (DCs)**.

Two common levels are **`LOCAL_ONE`** and **`LOCAL_QUORUM`**. Both include the word `LOCAL`, yet neither means "there is only one copy of data," "reading from a cache," or "no replication." The word `LOCAL` specifies **the datacenter scope used to satisfy the consistency requirement** of the operation, not where the data exists.

This lesson belongs to the **Consistency** chapter of the `SPRING_DATA_CASSANDRA` module, connecting replica and replication factor theory with `local-datacenter` configuration in Spring Boot/Java Driver, `@Consistency` on repositories, statement-level consistency, and failure scenarios in distributed environments.

## 1. Three components to distinguish: partition, replica, and datacenter

Before choosing a consistency level, you need to understand the path of an operation.

1. **Partition key** determines the token of a partition. Using cluster metadata, Cassandra knows which nodes own that partition's data.
2. **Replica** is a node holding a copy of the partition's data according to the keyspace's replication strategy.
3. **Datacenter (DC)** is a logical group of nodes recognized by Cassandra via topology/snitch configuration. In a multi-region deployment, a DC often corresponds to a deployment region, though the DC name is **Cassandra's topology name**, not automatically the cloud region name.

A **coordinator** receives the request from the application and coordinates the replicas. The coordinator is not necessarily a replica holding the partition being read. Local consistency is evaluated **relative to the coordinator's DC**; therefore, coordinator placement and the driver's routing configuration are key parts of the picture.

```mermaid
flowchart TB
    APP["Spring Data Cassandra App"] --> DR["Java Driver: local DC = dc_east"]
    DR --> CO["Coordinator in dc_east"]
    CO --> A["Replica E1"]
    CO --> B["Replica E2"]
    CO --> C["Replica E3"]
    CO -. "Replicate / stream data to other DC" .-> W["Replicas in dc_west"]
    A --> CL["LOCAL_ONE or LOCAL_QUORUM response condition"]
    B --> CL
    C --> CL
    CL --> APP
```

The diagram only illustrates the logical flow: the **actual number and types of requests** sent to each replica can vary by Cassandra version, node health, and read algorithm. It does not mean the coordinator always sends an identical command to all replicas.

## 2. Replication factor must be evaluated per datacenter

In multi-DC production deployments, a keyspace usually uses `NetworkTopologyStrategy`, allowing you to declare an **individual replication factor (RF) for each DC**.

```sql
-- Example topology with two Cassandra-named DCs.
-- Run DDL only through controlled migration pipelines.
CREATE KEYSPACE IF NOT EXISTS telemetry
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc_east': 3,
    'dc_west': 3
}
AND durable_writes = true;
```

For this hypothetical keyspace:

| Property | Value | Meaning |
| --- | ---: | --- |
| RF of `dc_east` | 3 | Each partition has three replicas placed in this DC |
| RF of `dc_west` | 3 | Each partition has three replicas in the other DC |
| Configured total replicas | 6 | Total logical copies across both DCs |
| `LOCAL_QUORUM` in `dc_east` | 2 | Majority of **3 `dc_east` replicas**, not majority of 6 |
| `LOCAL_QUORUM` in `dc_west` | 2 | Majority of **3 `dc_west` replicas** |

With a local RF of `N`, quorum is calculated as:

\[
Q_{local} = \left\lfloor\frac{N}{2}\right\rfloor + 1
\]

Examples:

| Local RF | `LOCAL_ONE` requires | `LOCAL_QUORUM` requires |
| ---: | ---: | ---: |
| 1 | 1 replica | 1 replica |
| 2 | 1 replica | 2 replicas |
| 3 | 1 replica | 2 replicas |
| 5 | 1 replica | 3 replicas |

**Different RFs across DCs** mean the response count required for `LOCAL_QUORUM` varies depending on which DC the coordinator is in. Never take the cluster's total RF to compute local quorum.

The names `dc_east` and `dc_west` are only examples. They must match the actual DC names reported by Cassandra and the physical topology; declaring a nonexistent name or an RF that exceeds available nodes will cause availability and replica-placement issues.

## 3. LOCAL_ONE: waiting for one local replica

`LOCAL_ONE` requires a **read or write** operation to be satisfied by **one eligible replica in the local DC** according to Cassandra's consistency rules.

### On reads

The coordinator can return results after receiving a sufficient response from one local replica. Because multiple local replicas are not required to participate in this read's success condition, a replica that is slow to converge may return **stale data** relative to a recent write acknowledged on another replica.

### On writes

A `LOCAL_ONE` write can be acknowledged as successful once **one local replica** meets the requirement. Cassandra still has mechanisms to send/propagate the mutation to the partition's owning replicas; **it does not mean it writes only one copy**. However, the application does not wait for all those replicas to acknowledge before receiving success.

### Use cases

`LOCAL_ONE` can be reasonable for dashboards, monitoring metrics, listings that tolerate some convergence delay, or cases prioritizing availability during node degradation. This choice must come from a **business contract**, not solely a desire to shave latency.

**Never interpret `LOCAL_ONE` as "always reads the latest value"** or as a read-after-write guarantee in all scenarios.

## 4. LOCAL_QUORUM: waiting for a majority of local replicas

`LOCAL_QUORUM` requires a majority of replicas **in the coordinator's DC** to meet the consistency condition. With local RF = 3, a quorum is 2 replicas.

### On reads

The coordinator needs enough read responses from the local quorum. When replicas hold differing versions of the data, Cassandra reconciles them according to system rules. Quorum reads generally **reduce the chance of observing stale data** after an acknowledged quorum write in the same DC, though they do not automatically turn every operation into a linearizable transaction.

### On writes

A `LOCAL_QUORUM` write succeeds when a majority of local replicas have acknowledged as required. The remaining replica may not have applied the update yet when the application receives the ACK; the system continues using appropriate convergence/repair mechanisms.

### Benefits and trade-offs

`LOCAL_QUORUM` increases the number of replicas participating in the success condition, making it useful when higher data freshness within a DC is required. In return, operations may incur **higher tail latency** or fail when too few local replicas are available.

| Characteristic | `LOCAL_ONE` | `LOCAL_QUORUM` |
| --- | --- | --- |
| Local RF = 3 | Needs 1 local response | Needs 2 local responses |
| Ability to continue when two local replicas are unavailable | Can still work if one eligible replica is live | Insufficient quorum |
| Likelihood of stale read after weak write | Higher | Can decrease, depending on write CL and concurrency |
| Latency / resources | Typically lighter | May wait for more replicas and perform reconciliation |
| Guarantees global linearizability | No | No |

Neither level is "always better." Consistency level, replication factor, healthy node count, intra-DC network latency, and SLAs must be evaluated **together**.

## 5. R + W > RF: ensuring overlap within the same DC

A foundational rule often used when reasoning about read-after-write is:

\[
R + W > RF
\]

Where:

- `R` is the number of replicas needed to satisfy **a read**.
- `W` is the number of replicas acknowledging **a write**.
- `RF` is the replication factor **of the same replica set under consideration**.

If the same partition is written and read **in the same DC with RF=3**:

| Write CL | Read CL | W + R | Meaning |
| --- | --- | ---: | --- |
| `LOCAL_QUORUM` (2) | `LOCAL_QUORUM` (2) | 4 > 3 | The two quorum sets cannot be completely disjoint |
| `LOCAL_ONE` (1) | `LOCAL_QUORUM` (2) | 3 = 3 | May not overlap |
| `LOCAL_QUORUM` (2) | `LOCAL_ONE` (1) | 3 = 3 | May not overlap |
| `LOCAL_ONE` (1) | `LOCAL_ONE` (1) | 2 < 3 | Insufficient for overlap |

For example, a `LOCAL_QUORUM` write gets ACKs from E1 and E2; a `LOCAL_QUORUM` read gets responses from E2 and E3. The two sets intersect at E2. This is the theoretical basis for observing an **acknowledged write** in a subsequent local quorum read.

**However, do not claim "quorum = strong consistency in every situation."** Results still depend on concurrent write contention, timestamps/conflict resolution, deletes/tombstones, timeouts, topology, and read algorithm details. Quorum intersection does not create multi-partition transactions or automatically protect a `read → check → write` sequence.

If business logic requires "write only if value is still X" or "create only if not exists," evaluate **lightweight transactions (LWT)** and serial consistency separately rather than just picking `LOCAL_QUORUM` for independent calls.

## 6. Why does the local datacenter matter?

The word `LOCAL` is interpreted according to **the DC of the coordinator actually serving the request**. The Java Driver handles node selection and request routing; the **local datacenter** configuration tells the driver to prefer nodes in that designated DC.

Suppose:

- Application A is deployed near `dc_east`.
- Application B is deployed near `dc_west`.
- Both call the same keyspace with RF=3 in each DC.

When A sends a request to a coordinator in `dc_east`, `LOCAL_QUORUM` waits for 2 local **east** replicas. When B sends a request to a coordinator in `dc_west`, the exact same CL waits for 2 local **west** replicas.

```mermaid
flowchart LR
    A["Application A"] --> CE["Coordinator dc_east"]
    CE --> E["2/3 east replicas: LOCAL_QUORUM"]
    B["Application B"] --> CW["Coordinator dc_west"]
    CW --> W["2/3 west replicas: LOCAL_QUORUM"]
    E -. "Cross-DC replication" .- W
```

### 6.1. LOCAL does not mean "synchronized across two DCs"

A `LOCAL_QUORUM` write in `dc_east` can succeed **before** the update has been acknowledged by a quorum in `dc_west`. If Application B reads with `LOCAL_QUORUM` in `dc_west` right afterward, **you cannot use each DC's `2 + 2 > 3` math to claim it already sees the east write**. The two local quorum sets reside in **two different DCs** and do not intersect.

```text
dc_east: E1, E2, E3   -- LOCAL_QUORUM write ACKed by E1, E2
dc_west: W1, W2, W3   -- LOCAL_QUORUM read answered by W1, W2

The acknowledged write set and the read set in the other DC share no replicas.
```

This is a critical distinction when applications run active-active across regions. Strict cross-region read-after-write requirements call for an end-to-end consistency strategy and testing, rather than assuming you can just set both sides to `LOCAL_QUORUM`.

### 6.2. Distinguishing LOCAL_QUORUM from QUORUM and EACH_QUORUM

With a keyspace having RF=3 in each DC, total RF=6:

| CL | Response scope | Count in example |
| --- | --- | --- |
| `LOCAL_ONE` | One replica in the coordinator's DC | 1 |
| `LOCAL_QUORUM` | Majority in the coordinator's DC | 2/3 of the local DC |
| `QUORUM` | Majority of replicas across total RF | 4/6 across the cluster |
| `EACH_QUORUM` | Quorum in **each** DC; for supported write operations | 2 in east **and** 2 in west |

`QUORUM` lacks `LOCAL` and may require responses from replicas in a remote DC, increasing cross-region latency and network dependency. `EACH_QUORUM` is a stronger write ACK condition across multiple DCs, trading off significant availability and latency; **do not use it as a normal read CL**.

When evaluating cross-DC consistency, also account for Cassandra version, replication strategy, region-loss tolerance, and business requirements. Do not pick `EACH_QUORUM` mechanically just to "be safer."

## 7. Configuring local datacenter in Spring Boot

In Spring Boot 3.x with Java Driver 4, applications typically configure Cassandra connections via `spring.cassandra.*`. Example:

```yaml
# application-prod.yml -- illustrative, not an actual config.
spring:
  cassandra:
    contact-points:
      - cassandra-east.internal.example
    port: 9042
    local-datacenter: dc_east
    keyspace-name: telemetry
```

`local-datacenter: dc_east` must match **the DC name recognized by Cassandra**. It is used by the Java Driver in its load-balancing/routing policy; it is not a DNS name, Kubernetes namespace, tenant ID, or arbitrary label.

**Two separate settings:**

1. `spring.cassandra.local-datacenter` defines the DC **the driver considers local for coordinator selection** under its policy.
2. Replication strategy/RF is declared in **Cassandra's keyspace schema**; the local datacenter property **does not change replica counts** or data placement.

A system with services in multiple regions can declare a different local DC per deployment while accessing **the same keyspace** replicated across those DCs.

Property names and namespaces vary across Spring Boot versions; older Spring Boot projects may use `spring.data.cassandra.*`. If you configure `CqlSession`/the driver manually, verify which properties the application actually uses at runtime. Do not assume a YAML setting shown in source is automatically active at runtime.

### 7.1. Verifying topology before production

Questions that must be answered:

- Which exact DCs and racks does Cassandra currently report?
- Does the keyspace use `NetworkTopologyStrategy` with sensible RF in each DC?
- Which DC does the driver actually pick coordinators from during normal service traffic?
- Are contact points treated merely as initial discovery points or mistakenly assumed to be a fixed replica list?
- When a DC fails, does the policy fail over coordinators to another DC, and if so, how do `LOCAL_QUORUM` semantics change?

**Cross-DC** failover policies must be explicitly designed, tested, and communicated regarding their CL and latency impact. Never assume `LOCAL_QUORUM` retains the same meaning if coordinators are routed to another datacenter.

## 8. Query-driven table and Spring Data Cassandra repository example

Suppose a telemetry service reads events by tenant, device, and UTC day bucket:

```sql
CREATE TABLE telemetry.events_by_device_day (
    tenant_id     text,
    device_id     text,
    event_day     date,
    occurred_at   timestamp,
    event_id      uuid,
    event_type    text,
    PRIMARY KEY ((tenant_id, device_id, event_day),
                 occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id DESC);
```

A valid read within the proper partition:

```sql
SELECT occurred_at, event_id, event_type
FROM telemetry.events_by_device_day
WHERE tenant_id = ?
  AND device_id = ?
  AND event_day = ?
LIMIT 50;
```

CQL does not support syntax like `WITH CONSISTENCY LOCAL_QUORUM` inside a `SELECT` statement through standard drivers; consistency is sent as a statement **execution option**, or declared at the repository layer as supported by the framework.

### 8.1. Composite key mapping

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
public class DeviceEventKey implements Serializable {
    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
            type = PrimaryKeyType.PARTITIONED)
    private String tenantId;

    @PrimaryKeyColumn(name = "device_id", ordinal = 1,
            type = PrimaryKeyType.PARTITIONED)
    private String deviceId;

    @PrimaryKeyColumn(name = "event_day", ordinal = 2,
            type = PrimaryKeyType.PARTITIONED)
    private LocalDate eventDay;

    @PrimaryKeyColumn(name = "occurred_at", ordinal = 3,
            type = PrimaryKeyType.CLUSTERED,
            ordering = Ordering.DESCENDING)
    private Instant occurredAt;

    @PrimaryKeyColumn(name = "event_id", ordinal = 4,
            type = PrimaryKeyType.CLUSTERED,
            ordering = Ordering.DESCENDING)
    private UUID eventId;

    public DeviceEventKey() {}
    // Add constructor, getters/setters, equals(), and hashCode().
}
```

```java
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("events_by_device_day")
public class DeviceEvent {
    @PrimaryKey
    private DeviceEventKey key;

    @Column("event_type")
    private String eventType;

    public DeviceEvent() {}
    // Add constructor and getters/setters.
}
```

This is a **mapping skeleton**: the noted methods need to be completed. The CQL table is defined in keyspace `telemetry`; the entity example relies on the session's `keyspace-name: telemetry`. CQL `date` maps to `LocalDate`, `timestamp` to `Instant`, and `uuid` to `UUID`. When constructing keys, stay consistent with UTC and `timestamp` millisecond precision.

### 8.2. Setting CL on repository query methods

```java
import java.time.LocalDate;
import java.util.List;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Consistency;
import org.springframework.data.cassandra.repository.Query;

public interface DeviceEventRepository
        extends CassandraRepository<DeviceEvent, DeviceEventKey> {

    @Consistency(DefaultConsistencyLevel.LOCAL_ONE)
    @Query("SELECT * FROM events_by_device_day " +
           "WHERE tenant_id = ?0 AND device_id = ?1 " +
           "AND event_day = ?2 LIMIT 50")
    List<DeviceEvent> forDashboard(
            String tenantId, String deviceId, LocalDate day);

    @Consistency(DefaultConsistencyLevel.LOCAL_QUORUM)
    @Query("SELECT * FROM events_by_device_day " +
           "WHERE tenant_id = ?0 AND device_id = ?1 " +
           "AND event_day = ?2 LIMIT 50")
    List<DeviceEvent> forInvestigation(
            String tenantId, String deviceId, LocalDate day);
}
```

The two methods use **the same conditions and table**, yet apply two different consistency levels. For Spring Data Cassandra versions aligned with Java Driver 4, `@Consistency` in the repository package accepts `DefaultConsistencyLevel`.

`@Consistency` on a **query method** does not automatically apply to all `save(...)`, `CassandraTemplate`, `CqlTemplate`, or `CqlSession` calls elsewhere. If business logic relies on read-after-write reasoning, you must **verify the write CL** of the corresponding write path.

## 9. Statement options with Java Driver and CqlTemplate

Sometimes a service needs per-call CL or does not use repository query methods. Java Driver 4 supports setting consistency directly on a bound statement:

```java
import java.time.LocalDate;
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;

public ResultSet findByDeviceDay(
        CqlSession session, String tenantId,
        String deviceId, LocalDate day) {

    PreparedStatement ps = session.prepare(
            "SELECT occurred_at, event_id, event_type " +
            "FROM telemetry.events_by_device_day " +
            "WHERE tenant_id = ? AND device_id = ? " +
            "AND event_day = ? LIMIT ?");

    BoundStatement bound = ps.bind(tenantId, deviceId, day, 50)
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM);

    return session.execute(bound);
}
```

This is a **driver-layer** example; avoid calling `session.prepare` on every request in hot read paths—reuse the `PreparedStatement` for fixed query shapes. Calling `setConsistencyLevel` does not alter the CQL and **does not fix a query missing its partition key**.

With `CqlTemplate`:

```java
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import org.springframework.data.cassandra.core.cql.CqlTemplate;

public record DeviceEventBrief(UUID eventId, String eventType) {}

public List<DeviceEventBrief> listEvents(
        CqlTemplate template, String tenantId,
        String deviceId, LocalDate day) {

    SimpleStatement stmt = SimpleStatement.builder(
            "SELECT event_id, event_type " +
            "FROM telemetry.events_by_device_day " +
            "WHERE tenant_id = ? AND device_id = ? " +
            "AND event_day = ? LIMIT 50")
            .addPositionalValues(tenantId, deviceId, day)
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_ONE)
            .build();

    return template.query(stmt, (row, index) ->
            new DeviceEventBrief(
                    row.getUuid("event_id"),
                    row.getString("event_type")));
}
```

This is an **illustrative lower-level CQL access path**, without creating a new session per request. A `SimpleStatement` with bound values is not automatically equivalent to a reused server-side `PreparedStatement`. With `CassandraTemplate`, choose options/query execution according to your project version's API; never assume a repository annotation affects template calls.

## 10. A common cross-DC mistake

Consider two services deployed across two regions:

- **Service A** in `dc_east` receives device status updates and writes at `LOCAL_QUORUM`.
- **Service B** in `dc_west` serves a dashboard and reads at `LOCAL_QUORUM`.
- Each DC has RF=3; mutations are replicating between DCs.

Sequence of events:

```text
T1: A writes event X, receives ACKs from 2 east replicas.
T2: Not enough west replicas have applied event X yet.
T3: B reads in west, receives responses from 2 west replicas.
T4: B may still not see event X.
T5: West replicas gradually converge and B can read X.
```

This **does not contradict** `R + W > RF` within a single DC, because the east write and west read use two different replica sets. If the product requires users writing in region A to read immediately in region B, you must define a **cross-region consistency model**, RPO/RTO targets, routing coordination, and stale-read tolerance.

Architectural options may include: pinning reads to the recently written region for a window, using stronger cross-region acknowledgment for truly critical operations, or designing explicit asynchronous confirmation in the UX. Each option carries different network, latency, and availability costs and must be tested in a representative environment.

## 11. When nodes fail: how do LOCAL_ONE and LOCAL_QUORUM differ?

Suppose `dc_east` has exactly three replicas E1/E2/E3 for a partition:

| East replica status | `LOCAL_ONE` | `LOCAL_QUORUM` |
| --- | --- | --- |
| All 3 healthy | Can satisfy | Can satisfy |
| 1 replica failed, 2 left | Can satisfy | Can satisfy if the 2 remaining replicas respond adequately |
| 2 replicas failed, 1 left | Can still satisfy | Insufficient local quorum |
| All 3 unavailable | Insufficient local replicas | Insufficient local replicas |

This is a **replica-count** analysis, not a guarantee of success for every query: overload, network timeouts, coordinator issues, or auth/schema errors can still cause requests to fail.

If `dc_west` is healthy while the coordinator is serving from `dc_east`, `LOCAL_QUORUM` **does not automatically add two replicas from west** to substitute for east's local quorum. Picking a coordinator in another DC is a separate routing/failover decision and can alter semantics and latency.

### Distinguishing errors

| Situation | Meaning | What the application should do |
| --- | --- | --- |
| No rows found, query succeeded | No matching rows in the observed state | Handle per API and data contract |
| `Unavailable` / insufficient eligible replicas | Not enough replicas to meet CL at execution time | Check topology, RF, nodes, and incidents |
| `ReadTimeout` / `WriteTimeout` | Insufficient responses within deadline | Monitor latency, load, network faults, and retry policy |
| Driver connects to wrong DC | Coordinator/routing does not match assumptions | Check local DC, contact points, and session configuration |
| Query has wrong partition key | CQL lacks a valid or cheap access path | Fix schema/query; changing CL will not solve it |

Do not turn every timeout into "no data," and do not **silently downgrade CL** to mask incidents without authorization from the business contract. Retries must be bounded and account for write **idempotency**.

## 12. Paging, partition keys, and latency

Whether using `LOCAL_ONE` or `LOCAL_QUORUM`, Cassandra still relies on partition/clustering key design to read data.

For instance, `events_by_device_day` is bucketed by `(tenant_id, device_id, event_day)`. If an API queries 7 days of data, the service must read **seven day partitions** (or the relevant bucket count per system strategy); increasing CL cannot merge them into one partition.

For multi-row queries:

- Bound the scope using the full partition key and allowed date range.
- Use `LIMIT` and proper paging state/cursors; do not simulate large `OFFSET`s.
- Distinguish the **driver's page size** from the **overall row limit** and API page size.
- Do not assume each page is a consistent snapshot when writers update concurrently.
- With `LOCAL_QUORUM`, measure impact on p95/p99 in scenarios with large partitions, heavy tombstones, or slow replicas.

`LOCAL_QUORUM` increases replica response requirements; **it does not reduce the amount of data read**. CQL optimization, fan-out limits, and bucket design still must be handled independently.

## 13. Testing and observing local DC in production

A reliable test suite should go beyond calling a repository and seeing data returned:

1. **Verify topology:** DC/rack names reported by Cassandra match driver config, and the keyspace uses the expected replication strategy/RF.
2. **Verify driver local DC:** confirm coordinators for normal requests reside in the intended DC; do not just check `application.yml`.
3. **Verify statement CL:** `@Consistency` on repositories and `setConsistencyLevel(...)` on the driver are actually applied on the read path; use proper observability/tracing tools.
4. **Same-DC read-after-write:** test both `LOCAL_ONE` and `LOCAL_QUORUM` with a known write CL, both with healthy nodes and with a slowed replica in a test environment.
5. **Cross-DC scenario:** write in east and read in west while introducing link latency; verify the API does not assume instant synchronization.
6. **Controlled fault injection:** test losing a local replica/network link in staging; never inject faults in production merely to prove quorum math.
7. **Operational observability:** p50/p95/p99, read/write timeouts, unavailable counts, retries, speculative executions if enabled, healthy replica counts, repair/streaming backlog, and cross-region latency.
8. **Check paging/fan-out:** even high-CL queries reading many partitions can still cause timeouts and exceed load budgets.

Detailed tracing or logging carries overhead; enable it in a controlled manner and avoid logging sensitive bind values. If tests run only on a single-DC cluster, **you cannot infer** that a multi-DC system will behave identically during failover or cross-region synchronization.

## 14. Checklist for choosing consistency level

| Question | Rationale |
| --- | --- |
| Does the API need to see the latest write in the **same DC** or **across another DC**? | Local quorums in two different DCs do not overlap |
| What is the keyspace RF in the coordinator's DC? | Determines how many responses local quorum requires |
| What is the write CL for this data? | Read-after-write reasoning requires both `R` and `W` |
| Which DC does the Java Driver treat as local? | Governs coordinator/routing for normal requests |
| What should the system do if one node or an entire DC goes down? | Different CLs create availability and latency trade-offs |
| Can data face concurrent writes, deletes, or TTL? | Quorum alone does not protect every business invariant |
| Does the CQL query include the full partition key and row limits? | CL cannot repair a query missing an access pattern |
| Is LWT or a cross-region confirmation workflow actually needed? | Avoid using local quorum as a substitute for transactions/global sync |

A sound CL decision should be **documented in the API contract or architecture docs**, including rationale, DC/RF config, accepted failure modes, and observability plan. Do not choose based on a single benchmark latency number.

## 15. Scenario exercises

**Scenario A — Quorum formula.** A keyspace uses `NetworkTopologyStrategy` with `dc_east: 5` and `dc_west: 3`. A request arrives at an east coordinator. How many responses does `LOCAL_QUORUM` require?

**Suggested answer:** `floor(5/2)+1 = 3` east replicas. Do not use total RF=8, and do not use west's RF=3.

**Scenario B — Read-after-write.** An east writer uses `LOCAL_ONE`, and an east reader uses `LOCAL_QUORUM`; east RF=3. Can you guarantee the read always sees an acknowledged write?

**Suggested answer:** Not from CL alone. `W=1`, `R=2`, `R+W=3` is not greater than 3; the read replica set may not intersect with the replica that ACKed the write.

**Scenario C — Cross-DC.** An east writer uses `LOCAL_QUORUM`, and a west reader also uses `LOCAL_QUORUM`, each DC having RF=3. Is immediate read-your-write guaranteed?

**Suggested answer:** No. East quorum and west quorum share no replicas. You need routing/synchronous acknowledgment architecture tailored to cross-region requirements and real testing.

**Scenario D — Wrong local DC.** An application runs near `dc_east`, yet its driver is configured with `local-datacenter: dc_west`. It calls `LOCAL_ONE`. What issues can occur?

**Suggested answer:** The driver may pick coordinators in west, adding cross-region latency and evaluating `LOCAL_ONE` against west instead of east. Routing must be verified and fixed against actual topology.

**Scenario E — Lost replicas.** In a DC with RF=3, two replicas of a partition are down. Can you switch read CL from `LOCAL_QUORUM` to `LOCAL_ONE` to get a result?

**Suggested answer:** In terms of replica count, `LOCAL_ONE` can still respond if the last replica is healthy; however, that is a **change to the consistency contract** and may return stale data. Use it only when degraded mode is approved by business rules, never to silently mask failures.

## Conclusion

**`LOCAL_ONE`** requires one replica to respond in the local datacenter, whereas **`LOCAL_QUORUM`** requires a local majority based on **that DC's own replication factor**. Local consistency helps avoid waiting on remote DC replicas to finish a request, but does not by itself guarantee cross-datacenter read-after-write or turn queries into linearizable transactions.

In Spring Data Cassandra, follow the sequence: **understand topology and RF → configure the driver's local datacenter properly → design partition keys/CQL → select read and write CL per business needs → apply at repository or statement level → test failures and monitor latency**. That approach protects distributed data correctness while keeping latency and failures within bounds the product can accept.
