# Replication Factor and Operation Consistency Level

In **Apache Cassandra**, a partition typically has multiple copies (*replicas*) stored on different nodes. **Replication factor (RF)** specifies the target number of replicas for data according to the keyspace configuration; **consistency level (CL)** specifies the required level of responses from replicas before a **read/write operation** is considered complete. The two concepts are related, not interchangeable.

This lesson belongs to the **Consistency** chapter of the **SPRING_DATA_CASSANDRA** module. We will look at how to set RF with CQL, calculate quorum, compare CL levels across one or multiple datacenters, handle errors and timeouts, and then apply them using Spring Data Cassandra, `CassandraTemplate`, and the Java Driver. The goal is not to pick the highest CL level, but to choose the **right trade-off among fresh-read capability, latency, and availability** according to business requirements.

## 1. Three layers to distinguish: partition, replication, and consistency

Cassandra determines the replica set of a partition from the **partition key** and topology/token ring. A query goes through a **coordinator**, and then the coordinator coordinates the relevant replicas. RF and CL operate at two layers:

~~~text
Spring Data Cassandra Application
             |
       CqlSession / Driver
             |
             v
        Coordinator
             |
   +---------+---------+
   |         |         |
   v         v         v
Replica A Replica B Replica C

RF=3              : target of three replicas for the partition
CL=ONE            : requires one replica response
CL=LOCAL_QUORUM   : requires two of three replicas in the local DC
CL=ALL            : requires all three replicas to respond
~~~

The coordinator is **not necessarily a replica** of the partition. The target replicas are also chosen based on the replication strategy and topology. CL does not mean Cassandra sends mutations only to the exact number of replicas needed for acknowledgment; it is the number of responses required to **return a result at that CL level**.

| Question | Answering concept |
| --- | --- |
| Which nodes does a partition reside on? | Partition key, token ring, replication strategy |
| How many target copies does each partition have? | Keyspace **RF** |
| How many replicas must acknowledge this write? | Statement **Write CL** |
| How many replicas must respond to this read? | Statement **Read CL** |
| Can a conditional write depend on the previous value? | LWT/serial consistency, not just regular CL |

## 2. Defining the table by query

Suppose the application manages device event history and frequently reads **the most recent events of a device on a given day**.

~~~sql
CREATE KEYSPACE IF NOT EXISTS telemetry_ks
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3
}
AND durable_writes = true;

CREATE TABLE IF NOT EXISTS telemetry_ks.events_by_device_day (
    device_id   text,
    event_day   date,
    occurred_at timestamp,
    event_id    uuid,
    event_type  text,
    payload     text,
    PRIMARY KEY ((device_id, event_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id DESC);
~~~

Key breakdown:

- `(device_id, event_day)` is a **composite partition key**; data for one device on one day belongs to the same partition.
- `occurred_at` and `event_id` are **clustering columns**; rows within a partition are ordered by descending timestamp, followed by ID to distinguish events with the same timestamp.
- `event_type` and `payload` are regular columns. They do not participate in replica distribution.
- `dc1: 3` targets three replicas **in datacenter dc1**; this example assumes dc1 actually has enough nodes.

Query matching the access pattern:

~~~sql
SELECT occurred_at, event_id, event_type
FROM telemetry_ks.events_by_device_day
WHERE device_id = ?
  AND event_day = ?
LIMIT 50;
~~~

A query missing `device_id` or `event_day` cannot be fixed by increasing CL. **CL governs replica responses; it does not change Cassandra's WHERE/partition key rules.**

## 3. RF is declared on the keyspace, not the entity

RF lives in the replication configuration of the **keyspace**. With `NetworkTopologyStrategy`, you can set the number of replicas per datacenter. A few examples:

~~~sql
-- Single datacenter.
CREATE KEYSPACE sample_dc1
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3
};

-- Two datacenters.
CREATE KEYSPACE sample_two_dc
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3,
    'dc2': 3
};
~~~

The two statements above illustrate what RF means, not a requirement to create extra keyspaces in the project. To inspect the actual keyspace:

~~~sql
SELECT keyspace_name, replication, durable_writes
FROM system_schema.keyspaces
WHERE keyspace_name = 'telemetry_ks';
~~~

Or in the `cqlsh` utility:

~~~text
DESCRIBE KEYSPACE telemetry_ks;
~~~

`DESCRIBE` is a `cqlsh` command, not standard CQL that can be sent verbatim through every Java Driver API.

### RF is neither node count nor partition count

| Topology | RF(dc1) | What to understand |
| --- | ---: | --- |
| dc1 has 5 nodes | 3 | A partition targets three appropriate nodes, not all five |
| dc1 has 3 nodes | 3 | A partition targets replicas on all three nodes |
| dc1 has only 1 node | 3 | Cannot have three independent replicas in a DC with only one node |
| dc1 has 4 nodes, dc2 has 4 nodes | 3 in each DC | Targets three replicas in dc1 and three in dc2 |

**Adding nodes does not automatically increase RF.** Changing RF also does not mean every additional replica is immediately synchronized; streaming/repair procedures and topology verification are required depending on the Cassandra version. In production, coordinate with operators before running `ALTER KEYSPACE` or changing replica counts.

## 4. CL is a per-operation choice

Unlike RF, consistency level is applied **per request**, per statement, or via an execution profile/default configuration in the Java Driver.

~~~text
Application writing events    -> LOCAL_QUORUM
Dashboard reading events      -> LOCAL_ONE
API reading latest state      -> LOCAL_QUORUM
Expired data cleanup job      -> LOCAL_QUORUM (depending on needs)
~~~

These are only examples for discussion, not a formula for every system. Each operation may have different requirements for data freshness, latency, fault tolerance, and cost.

With RF=3, writing at CL=ONE **does not prove** that all replicas have received the mutation before the client gets a success response. Similarly, reading at CL=ONE can be served by a replica that has not yet seen the most recent write.

## 5. Common consistency levels

| CL | Read or write? | Main response condition | Key trade-off |
| --- | --- | --- | --- |
| `ONE` | Read, write | 1 replica | Can be faster/more available, but prone to stale reads |
| `TWO` | Read, write | 2 replicas | Fixed count, does not adjust automatically with RF |
| `THREE` | Read, write | 3 replicas | Requires enough replicas to respond |
| `QUORUM` | Read, write | Majority across the **total RF** involved | Across multiple DCs, may depend on remote replicas |
| `LOCAL_ONE` | Read, write | 1 replica in the local DC | Reduces dependency on remote DCs |
| `LOCAL_QUORUM` | Read, write | Majority of replicas in the local DC | Common when the application is deployed near one DC |
| `EACH_QUORUM` | Write | Quorum in **each** DC | Reduces write availability if any DC cannot respond |
| `ALL` | Read, write | All involved replicas | Sensitive to failed or slow nodes |
| `ANY` | Write only | Can be acknowledged by a hint | Does not guarantee an immediate read will see the write |
| `SERIAL` / `LOCAL_SERIAL` | LWT serialization phase | Paxos coordination for conditional operations | Does not replace regular read/write CL |

Each Cassandra version has specific capabilities and limitations that should be checked against the running version. In particular, `ANY` is not a CL for `SELECT`, and accepting a hint does not mean data has already been written to the target replica. Hinted handoff does not replace repair processes.

## 6. Calculating quorum from RF

Quorum is the **majority** of replicas within the scope under consideration:

\[
Q = \left\lfloor\frac{RF}{2}\right\rfloor + 1
\]

| RF | Quorum |
| ---: | ---: |
| 1 | 1 |
| 2 | 2 |
| 3 | 2 |
| 4 | 3 |
| 5 | 3 |

Example with one DC and RF=3:

~~~text
Replica A: responded successfully
Replica B: responded successfully
Replica C: has not responded yet

ONE          -> satisfied (1 of 3)
LOCAL_QUORUM -> satisfied (2 of 3)
ALL          -> not satisfied (3 of 3)
~~~

Quorum is not "a majority of nodes in the entire cluster," because each partition has its own set of replicas. `LOCAL_QUORUM` is computed from the RF of the **local DC**, whereas `QUORUM` uses the total RF associated with the keyspace in multi-DC configurations.

## 7. Two datacenters: LOCAL_QUORUM vs. QUORUM

Suppose a keyspace has:

~~~sql
CREATE KEYSPACE telemetry_two_dc
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3,
    'dc2': 3
};
~~~

~~~text
Datacenter dc1                    Datacenter dc2
   A     B     C                     X     Y     Z
   |     |     |                     |     |     |
   +-----+-----+                     +-----+-----+
       RF=3                              RF=3

LOCAL_QUORUM in dc1: requires 2 replicas in dc1
LOCAL_QUORUM in dc2: requires 2 replicas in dc2
Global QUORUM:       requires 4 replicas out of 6 total
EACH_QUORUM (write): requires 2 replicas in dc1 AND 2 replicas in dc2
ALL:                 requires all 6 replicas
~~~

Do not confuse `EACH_QUORUM` with `QUORUM`: both may require at least four responses in this example, but **EACH_QUORUM imposes a separate requirement per DC**, while QUORUM counts across the total.

If the application and coordinator are in dc1, `LOCAL_QUORUM` typically does not wait for two replicas in dc2 to report success. That reduces dependency on cross-datacenter networking, **but does not guarantee that dc2 replicas have finished writing the data** when the dc1 application receives the acknowledgment.

If the system shifts traffic from dc1 to dc2 after an outage, you must define RPO/RTO requirements and account for the risk of mutations acknowledged only in dc1. Do not design multi-region failover solely from a CL table; test actual propagation times and disconnect scenarios.

## 8. R + W > RF: overlap between read and write sets

Let `W` be the number of replicas required to respond for a **write**, and `R` be the number of replicas required to respond for a **read** within the same RF scope. If:

\[
R + W > RF
\]

then by counting, the two responding replica sets must share at least one **overlapping** replica.

| RF | Write CL (W) | Read CL (R) | R + W | Guaranteed overlap? |
| ---: | --- | --- | ---: | --- |
| 3 | ONE (1) | ONE (1) | 2 | No |
| 3 | ONE (1) | QUORUM (2) | 3 | No |
| 3 | QUORUM (2) | ONE (1) | 3 | No |
| 3 | QUORUM (2) | QUORUM (2) | 4 | **Yes** |
| 3 | ALL (3) | ONE (1) | 4 | **Yes** |

This is why RF=3 combined with **write LOCAL_QUORUM and read LOCAL_QUORUM** is considered when you need reads close to recently written state within the **same DC**.

### This formula does NOT turn Cassandra into a SQL transaction

The overlap reasoning relies on suitable assumptions and does not by itself guarantee:

- No other writer is overwriting or deleting the same cell.
- The chosen value strictly follows "when the request reached the server"; Cassandra also uses **write timestamps** and tie-breaking rules.
- A read-check-update sequence is atomic.
- All datacenters have synchronized data immediately after one DC returns success.
- Multi-request pagination provides an immutable snapshot.

If business logic needs atomic compare-and-set, you must evaluate **lightweight transactions (LWT)** rather than merely raising CL.

## 9. When a replica fails, how does CL affect behavior?

Suppose a partition has RF=3 in dc1, where A and B are up and C is down:

~~~text
A: UP    B: UP    C: DOWN
RF=3
~~~

| CL | Responses required | Possible outcome |
| --- | ---: | --- |
| `ONE` | 1 | Can succeed via A or B |
| `LOCAL_QUORUM` | 2 | Can succeed if A and B respond in time |
| `ALL` | 3 | Cannot be satisfied because C does not respond |

If **only one replica** of the partition remains operational, `LOCAL_QUORUM` (2/3) will not get enough responses, while `ONE` may still serve some operations. This is an **availability vs. consistency** trade-off, not a justification to automatically downgrade CL system-wide during an incident.

Even with enough live nodes, requests can still time out due to slow networking, overloaded coordinators/replicas, excessive tombstones, or hot partitions. **Having enough replicas in theory does not guarantee every request will succeed.**

## 10. Writes and reads through the coordinator

### Writes

The client sends a mutation to the coordinator; the coordinator identifies the partition's replicas, forwards the mutation to the required nodes, and collects responses.

~~~text
UPDATE status=PROCESSED
      |
      v
  Coordinator
   /   |    \
  v    v     v
  A    B     C
 ack  ack  timeout

RF=3 / LOCAL_QUORUM -> can complete
RF=3 / ALL          -> insufficient acks
~~~

On each replica, Cassandra uses storage mechanisms such as commit log/memtable depending on version and configuration. CL defines when the request is reported as successful, **not a promise that all replicas are immediately synchronized**.

### Reads

The coordinator reconciles the required responses, and Cassandra resolves data by timestamp/tombstone. A low-CL read can receive data from a replica that has not caught up with the latest write:

~~~text
T0: Replica A receives write for event-123 at CL=ONE
T1: Replica B has not yet seen the new mutation
T2: A SELECT at CL=ONE is served from B
T3: Client may temporarily see stale data or no row
~~~

Reading and writing at quorum CL within the same scope increases the likelihood of replica overlap, but **concurrent writes, timestamps, and deletes/TTLs** must still be considered separately.

## 11. A timeout does not mean the mutation was not written

Example:

~~~text
Client writes event-123 with CL=LOCAL_QUORUM
  - Replica A receives the mutation
  - Replica B receives it slowly
  - Client times out waiting for the response

What the client knows: it did not receive CL acknowledgment in time.
What the client DOES NOT know for sure: how far the data got, or whether the request may still complete late.
~~~

Consequences:

1. **Do not generate a new ID for the same event on each retry**, if you want to avoid creating multiple rows with different primary keys.
2. Distinguish `UnavailableException` (not enough replicas according to the coordinator's view) from read/write timeouts and network errors; handling may differ.
3. Only automatically retry statements that are truly **idempotent**, with bounded retry counts and timeout policies.
4. Counters, list mutations, LWTs, and side effects outside Cassandra do not share the same retry semantics as an upsert on a stable key.
5. If you need to verify the outcome, read by the exact primary key at an appropriate CL, combined with business rules and reconciliation when needed.

Do not assume raising CL will fix timeouts caused by hot partitions or schema-mismatched queries. Analyze replica counts, coordinator load, packet loss, latency, tombstones, and backpressure.

## 12. Applying CL with the Java Driver in Spring Boot

Spring Boot 3.x commonly uses the synchronous starter:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-cassandra</artifactId>
</dependency>
~~~

Session configuration example:

~~~yaml
spring:
  cassandra:
    contact-points: cassandra-dc1.internal
    port: 9042
    local-datacenter: dc1
    keyspace-name: telemetry_ks
    schema-action: none
~~~

In Java Driver 4.x, setting CL on a bound statement:

~~~java
import java.time.LocalDate;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;

public final class EventReader {
    private final CqlSession session;
    private final PreparedStatement recent;

    public EventReader(CqlSession session) {
        this.session = session;
        this.recent = session.prepare("""
            SELECT occurred_at, event_id, event_type
            FROM telemetry_ks.events_by_device_day
            WHERE device_id = ? AND event_day = ?
            LIMIT 50
            """);
    }

    public ResultSet read(String deviceId, LocalDate day) {
        BoundStatement statement = recent.bind(deviceId, day)
            .setConsistencyLevel(
                DefaultConsistencyLevel.LOCAL_QUORUM)
            .setPageSize(25);

        return session.execute(statement);
    }
}
~~~

Here:

- `CqlSession` should be managed by Spring and reused, not recreated per request.
- `LOCAL_QUORUM` applies only to the **statement** being executed; it does not update the keyspace's replication strategy.
- `setPageSize(25)` adjusts the fetch size; it does not change CL and does not create a transactional snapshot.
- A prepared statement enables query reuse and type-safe binding, but **cannot fix a SELECT missing its partition key**.

Writes can specify their own CL level:

~~~java
PreparedStatement update = session.prepare("""
    UPDATE telemetry_ks.events_by_device_day
    SET event_type = ?
    WHERE device_id = ?
      AND event_day = ?
      AND occurred_at = ?
      AND event_id = ?
    """);

BoundStatement write = update.bind(
    newEventType, deviceId, day, occurredAt, eventId
).setConsistencyLevel(
    DefaultConsistencyLevel.LOCAL_QUORUM
);

session.execute(write);
~~~

Variables such as `newEventType`, `occurredAt`, and `eventId` must have the appropriate Java/CQL types and be declared in the enclosing method. The CQL above uses the **full primary key**; an `UPDATE` write is still typically an upsert and does not check row existence by default.

The driver also supports **execution profiles** to apply default CLs per request group. Verify the configuration namespaces, profiles, and APIs for your exact driver/Spring Boot version before deploying to production.

## 13. Repository, CassandraTemplate, and CL

Example entity/repository declaration with a composite key:

~~~java
@PrimaryKeyClass
public class EventKey implements Serializable {
    @PrimaryKeyColumn(name = "device_id", ordinal = 0,
                      type = PrimaryKeyType.PARTITIONED)
    private String deviceId;

    @PrimaryKeyColumn(name = "event_day", ordinal = 1,
                      type = PrimaryKeyType.PARTITIONED)
    private LocalDate eventDay;

    @PrimaryKeyColumn(name = "occurred_at", ordinal = 2,
                      type = PrimaryKeyType.CLUSTERED,
                      ordering = Ordering.DESCENDING)
    private Instant occurredAt;

    @PrimaryKeyColumn(name = "event_id", ordinal = 3,
                      type = PrimaryKeyType.CLUSTERED,
                      ordering = Ordering.DESCENDING)
    private UUID eventId;

    // Appropriate constructor/getter/setter/equals/hashCode.
}

@Table("events_by_device_day")
public class EventRow {
    @PrimaryKey
    private EventKey key;

    @Column("event_type")
    private String eventType;

    @Column("payload")
    private String payload;
}
~~~

Imports and Java boilerplate are omitted; the example should be split into appropriate files, with constructors/accessors completed and mapping verified on the project's Spring Data Cassandra version.

Typical repository:

~~~java
public interface EventRepository
        extends CassandraRepository<EventRow, EventKey> {

    @Query("""
        SELECT * FROM events_by_device_day
        WHERE device_id = ?0 AND event_day = ?1
        LIMIT 50
        """)
    List<EventRow> recentByDeviceAndDay(
        String deviceId, LocalDate day);
}
~~~

**Method names or the `@Query` annotation do not select RF or CL.** RF belongs to the keyspace; CL is typically taken from driver configuration/execution profiles or options supported by the Spring Data Cassandra version. `CassandraTemplate` and `CqlTemplate` are different API layers, yet still execute through the driver under the **same CQL/consistency constraints**.

If you need an explicit CL for an operation where the repository or template does not offer convenient options, you can use `CqlSession` and `BoundStatement` as shown in the previous section. Do not invent a YAML property and expect all repository methods to honor that CL.

## 14. Choosing CL by access pattern and business needs

| Scenario | Consideration | Risk to understand |
| --- | --- | --- |
| Telemetry dashboard tolerating a few seconds of lag | Read `LOCAL_ONE` | May observe stale data |
| Immediately viewing recently written state in the same DC | Write and read `LOCAL_QUORUM` when local RF=3 | Quorum overlaps under suitable assumptions, not a transaction |
| Writing events with a stable ID and retries | CL per SLO, often considering `LOCAL_QUORUM` | Timeout does not prove the write did not happen |
| Writing and reading across two different DCs | Design RF/CL and multi-DC failover separately | `LOCAL_QUORUM` in write DC does not force read DC to have caught up |
| Need conditional comparison before updating | **LWT**, not merely high CL | Consensus cost, latency |
| Want requests to fail if any replica is down | `ALL` in special cases | Low availability |

**`LOCAL_QUORUM` is often useful for applications tied to a single DC**, but it is not a universal answer. Choose CL based on RPO/RTO, node count, cross-region latency, SLA, stale-read tolerance, and resilience when replicas go down.

## 15. Why high CL is not enough for compare-and-set

Suppose two requests both read state `NEW` and want to change it to `PROCESSED` and `CANCELLED`. Even with `LOCAL_QUORUM`, the **read → check in Java → update** sequence still has a race condition.

Cassandra provides **lightweight transactions (LWT)**:

~~~sql
UPDATE telemetry_ks.events_by_device_day
SET event_type = 'PROCESSED'
WHERE device_id = ?
  AND event_day = ?
  AND occurred_at = ?
  AND event_id = ?
IF event_type = 'NEW';
~~~

Example statement configuration for regular CL and serial consistency phases:

~~~java
BoundStatement conditional = conditionalPrepared.bind(
    deviceId, day, occurredAt, eventId
).setConsistencyLevel(
    DefaultConsistencyLevel.LOCAL_QUORUM
).setSerialConsistencyLevel(
    DefaultConsistencyLevel.LOCAL_SERIAL
);
~~~

Here `conditionalPrepared` is a `PreparedStatement` prepared for the `UPDATE ... IF ...` CQL above. The application must check the **applied** column/result to know whether the condition was actually applied. LWT uses a consensus mechanism that costs more than regular writes; do not use it for every mutation just because you want "stronger CL."

In multi-DC deployments, choosing between `LOCAL_SERIAL` and `SERIAL` also involves consensus/consistency scope depending on the Cassandra version. Evaluate carefully if multiple datacenters perform conditional writes or during failover.

## 16. When data looks unexpected: diagnose the real cause

**Reading the wrong partition:** the writer computes `event_day` in UTC while the reader uses another timezone. Increasing CL will not help locate the data.

**Converter representation mismatch:** the writer stores an enum as `'paid'` while the reader binds `'PAID'`. Cassandra compares CQL values directly and does not normalize strings.

**Writes with unusual timestamps:** a writer uses `USING TIMESTAMP` too far in the future, causing subsequent normal writes to lose even at high CL.

**TTL and tombstones:** the data genuinely expired or was deleted. A quorum read can be completely accurate and still return no value.

**Different DC:** a `LOCAL_QUORUM` write in dc1 does not prove dc2 replicas have fully received it; reading from dc2 right away may show a different state.

**Concurrent writes:** Cassandra resolves cells by timestamp and tie-breaking rules; CL does not impose a global transaction order by HTTP request arrival time.

**Oversized partition:** latency from a hot partition cannot be cured by increasing CL. Redesign bucketing/sharding, query bounds, paging, and payload sizes.

When troubleshooting, inspect the **actual keys and bound values**, RF, both read/write CLs, datacenter, TTL, timestamps, replica health, driver metrics, and CQL schema before drawing conclusions.

## 17. Testing and observing on a cluster

Steps you can run in an authorized test environment:

1. Read replication config from `system_schema.keyspaces`.
2. Use administrative tools like `nodetool status` to inspect DCs and live nodes.
3. In `cqlsh`, view/set the session CL:

~~~text
CONSISTENCY;
CONSISTENCY LOCAL_QUORUM;
~~~

4. Write an event with a stable primary key; read the same key at appropriate CLs.
5. In a test environment, simulate an unavailable replica to compare RF=3 behavior across `ONE`, `LOCAL_QUORUM`, and `ALL`.
6. Test write timeouts/retries and ensure no new `event_id` is generated for the same business request.
7. Monitor unavailable/read timeout/write timeout counts, p95/p99 latency, request rate, and repair/tombstone status.

Do not induce node failures or alter replication in production just to test theory; those actions require operational procedures and recovery plans.

| Test | Expectation |
| --- | --- |
| Local RF=3, one replica down | `LOCAL_QUORUM` can still operate; `ALL` lacks responses |
| Local RF=3, two replicas down | `LOCAL_QUORUM` cannot be met |
| Write ONE, read ONE | May miss the latest write when replicas are out of sync |
| Write LOCAL_QUORUM, read LOCAL_QUORUM | Increases chance of reading fresh data via overlapping replicas |
| Two DCs, local RF=3 each | Local `LOCAL_QUORUM` needs 2; global `QUORUM` needs 4 |
| LWT with two competing writers | Only the conditional write meeting the condition is applied |
| Data past TTL | Higher CL will not bring expired values back |

## 18. Replication and consistency checklist

- [ ] Topology, number of datacenters and nodes, and fault-tolerance requirements are known.
- [ ] Keyspace RF matches actual topology, without confusing RF with total node count.
- [ ] Quorum is calculated against local or total RF according to the CL scope.
- [ ] Java Driver is configured with the correct local datacenter.
- [ ] Explicit CL is set for each critical read/write group rather than relying on unchecked defaults.
- [ ] Stale-read tolerance, latency, and availability targets are defined.
- [ ] Limitations of `R + W > RF` under concurrent writes, timestamps, and cross-DC are understood.
- [ ] Retry/idempotency/timeout policies and stable business IDs are in place.
- [ ] LWT is used for atomic conditions instead of just raising CL.
- [ ] Queries supply the correct partition key; `ALLOW FILTERING` is not abused.
- [ ] Repair plans and failover tests exist when changing RF/topology.
- [ ] Latency, timeouts, unavailable errors, tombstones, and replica health are monitored.

## 19. Self-check

**Question 1.** RF=3 in dc1; how many replica responses does `LOCAL_QUORUM` require?

**Answer:** Two of the three replicas in dc1.

**Question 2.** With RF=3 and one replica down, can `ALL` still be achieved?

**Answer:** No, because `ALL` requires all three replicas; `LOCAL_QUORUM` can still succeed if the remaining two replicas respond in time.

**Question 3.** Two DCs have RF=3 each. How does `LOCAL_QUORUM` in dc1 differ from global `QUORUM`?

**Answer:** `LOCAL_QUORUM` requires two responses in dc1; global `QUORUM` requires four responses out of the six total replicas.

**Question 4.** Why do write ONE and read ONE not guarantee always seeing the latest write?

**Answer:** The read may be served by a replica that has not yet received the mutation written to another replica.

**Question 5.** Is `R + W > RF` equivalent to linearizable multi-table SQL transactions?

**Answer:** No. It is a replica-set overlap argument within a single scope; concurrent writes, timestamps, TTL, LWT, and multiple tables still require separate handling.

**Question 6.** Does CL=ALL automatically make `UPDATE ... IF event_type='NEW'` work without using LWT?

**Answer:** No. Compare-and-set semantics require CQL conditional writes/LWT and checking the `applied` result.

**Question 7.** If a write request times out, should you generate a new `event_id` and retry?

**Answer:** Not by default. The previous write may already have succeeded; a new ID can create duplicate business event records. Use a stable key and an appropriate retry policy.

**Question 8.** Will increasing CL fix a query like `WHERE event_type='PAID'` on a device/day table when the partition key is missing?

**Answer:** No. CL does not change the key/index model; you must design the proper access path or another query-specific table.

---

**Key takeaway:** **RF** is the target number of copies of a partition per keyspace and datacenter; **CL** is the number of replicas required to respond for a read/write request to be acknowledged. With RF=3, `LOCAL_QUORUM` requires 2/3, while `ALL` requires 3/3. In multi-DC setups, distinguish `LOCAL_QUORUM`, `QUORUM`, and `EACH_QUORUM`. Spring Data Cassandra uses the keyspace's RF and CL from the driver/statement/options; **CL does not replace partition key design, retry/idempotency, timestamp resolution, or LWT**.
