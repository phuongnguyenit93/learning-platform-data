# CassandraBatchOperations and Template batchOps

In **Spring Data Cassandra**, the `CassandraBatchOperations` API and the `batchOps()` method on `CassandraTemplate` let you **group multiple mutations** (`INSERT`, `UPDATE`, `DELETE`) into **a single CQL batch**. This API helps express related changes and reuse Spring Data entity mapping, yet **it must not be treated like JDBC batching to speed up all writes**, nor **is it a multi-table SQL transaction with rollback and isolation**.

To use batches properly, you need to understand three layers:

1. **CQL BATCH**: Cassandra processes a set of mutations in one request, with distinct semantics between **LOGGED**, **UNLOGGED**, and **COUNTER** batches.
2. **Spring Data `CassandraBatchOperations`**: an object that accumulates entity operations; `batchOps()` starts an accumulation session, and `execute()` sends the batch.
3. **Distributed data model**: partition keys, replicas, consistency levels, timestamps, tombstones, timeouts, and retries still govern the actual outcome.

This lesson belongs to the **Batch** chapter of the **SPRING_DATA_CASSANDRA** module, where applications interact with Cassandra via entity mapping, repositories, `CassandraTemplate`, and CQL queries. The examples target Spring Boot 3.x / Spring Data Cassandra 4.x and Java Driver 4.x; **method overloads, batch options, and reactive APIs must be verified against your project's exact version**.

## 1. What Problem Does Cassandra BATCH Solve?

Suppose the business logic writes **two related events for the same tenant on a given day**. We want to send them as one group of operations instead of issuing individual calls:

~~~text
Without batch:
  template.insert(eventA) ------> request 1
  template.insert(eventB) ------> request 2

With batchOps:
  batch = template.batchOps()
  batch.insert(eventA)
  batch.insert(eventB)
  batch.execute() --------------> one CQL batch request
~~~

This is a **group of write operations**, not a mechanism that merges arbitrary database calls into a long-lived transaction. When creating a batch, the application still must determine:

- Do the two mutations belong to the **same partition**?
- Is there a business semantics requirement to write them together?
- If the request times out, how will the system verify and retry?
- Does each mutation need its own TTL, write timestamp, or `IF` condition?
- Is the total batch size small enough to avoid overloading the coordinator and replicas?

**Do not use batches to fix queries missing a partition key or to solve an oversized partition.** Cassandra still routes each mutation according to the table's keys and replication.

## 2. CQL Syntax: BEGIN BATCH ... APPLY BATCH

CQL supports multiple data-modification statements in one batch:

~~~sql
BEGIN BATCH
    INSERT INTO telemetry_ks.events_by_tenant_day (
        tenant_id, event_day, event_time, event_id,
        event_type, payload
    ) VALUES (?, ?, ?, ?, ?, ?);

    INSERT INTO telemetry_ks.events_by_tenant_day (
        tenant_id, event_day, event_time, event_id,
        event_type, payload
    ) VALUES (?, ?, ?, ?, ?, ?);
APPLY BATCH;
~~~

This is **illustrative CQL with bind markers** meant for prepared/bound statements; to run directly in `cqlsh`, substitute valid literals for `?`. The table/types are declared in the next section.

Notable points:

- `BEGIN BATCH` defaults to a **LOGGED BATCH** in CQL.
- `APPLY BATCH` executes the accumulated set of mutations.
- Batches are for write statements and **cannot contain SELECT** like an arbitrary SQL read/write transaction.
- Each `INSERT`, `UPDATE`, and `DELETE` must still use valid data types and full keys as required by Cassandra.
- One large batch can perform worse than many small requests, especially when mutations scatter across many partitions.

Do not expect Cassandra to execute statements inside a batch in a **guaranteed sequential business order**. If two statements write **different values to the same cell**, the outcome depends on write timestamps and conflict resolution rules; never rely on CQL line order inside a batch to build a state machine.

## 3. LOGGED, UNLOGGED, and COUNTER Batches

| Batch Type | CQL Syntax | Key Meaning | What to Avoid |
| --- | --- | --- | --- |
| **LOGGED** | `BEGIN BATCH` or `BEGIN LOGGED BATCH` | Uses a **batch log** to help complete mutations in the batch after a failure per batch mechanics | Do not treat as a default optimization for multi-partition bulk inserts |
| **UNLOGGED** | `BEGIN UNLOGGED BATCH` | Does not use a batch log for multi-partition atomic guarantees; usually fits same-partition mutations when grouping is justified | Do not treat as atomic across multiple partitions |
| **COUNTER** | `BEGIN COUNTER BATCH` | Dedicated to **counter** mutations | Do not mix counters with regular mutations; retrying counter increments can double-count |

### LOGGED Batch: Atomicity Unlike SQL Isolation

With a **logged batch**, Cassandra records batch metadata so it can recover mutations if the coordinator fails after the appropriate steps of the flow. The goal is **all-or-eventually-applied** for the batch's mutations under valid operational assumptions.

However, **there is no general transaction isolation across multiple partitions**. While the batch is being applied or while replicas are still converging, another client may see part of the changes before the rest. If the client receives a timeout, it cannot assume the entire batch rolled back; handle **uncertain outcomes**.

### UNLOGGED Batch: Not "Unconditionally Faster Logged"

Skipping the batch log usually trims some coordination overhead, **but it also forfeits multi-partition atomic recovery guarantees**. For mutations within the **same partition**, Cassandra can apply partition-level mutation grouping; that is completely different from running an unlogged batch across many partitions.

When mutations are unrelated and span many partitions, independent requests with bounded concurrency are usually a better model than a massive unlogged batch.

### COUNTER Batch: A Distinct Operation Kind

Counters have increment/decrement semantics, not normal scalar assignment. Re-executing a counter mutation can increment the count again, so **never blindly mark it idempotent** or enable blind retries.

## 4. Example Schema: Multiple Events in One Day Partition

Design the table around the query "fetch the latest events of a tenant on a given day":

~~~sql
CREATE KEYSPACE IF NOT EXISTS telemetry_ks
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3
};

CREATE TABLE IF NOT EXISTS telemetry_ks.events_by_tenant_day (
    tenant_id   uuid,
    event_day   date,
    event_time  timestamp,
    event_id    uuid,
    event_type  text,
    payload     text,
    PRIMARY KEY ((tenant_id, event_day), event_time, event_id)
) WITH CLUSTERING ORDER BY (
    event_time DESC, event_id DESC
);
~~~

| Component | Role |
| --- | --- |
| `(tenant_id, event_day)` | **Composite partition key**, used to route to the replica group |
| `event_time` | Clustering column to read newest events first within the partition |
| `event_id` | Clustering column to disambiguate rows with identical timestamps |
| `event_type`, `payload` | Regular columns written/read per business requirements |

Read query:

~~~sql
SELECT event_time, event_id, event_type, payload
FROM telemetry_ks.events_by_tenant_day
WHERE tenant_id = ?
  AND event_day = ?
LIMIT 50;
~~~

**Query patterns and schema determine performance before considering batches.** The `dc1` example with RF=3 requires a cluster with matching topology/replicas; never run ad-hoc keyspace/table creation commands in production. In real environments, manage schemas via standalone migrations.

Two rows with the same `tenant_id` and `event_day`, but different `event_time`/`event_id`, belong to the **same partition**. If `event_day` differs, the two mutations belong to **two partitions** even when `tenant_id` matches.

## 5. Entity Mapping and Composite Primary Key

To use `CassandraBatchOperations` with entities, Spring Data needs to know the keys and columns corresponding to CQL.

~~~java
import java.io.Serializable;
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.cql.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.Table;

@PrimaryKeyClass
public class EventKey implements Serializable {
    @PrimaryKeyColumn(
        name = "tenant_id", ordinal = 0,
        type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(
        name = "event_day", ordinal = 1,
        type = PrimaryKeyType.PARTITIONED)
    private LocalDate eventDay;

    @PrimaryKeyColumn(
        name = "event_time", ordinal = 2,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.DESCENDING)
    private Instant eventTime;

    @PrimaryKeyColumn(
        name = "event_id", ordinal = 3,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.DESCENDING)
    private UUID eventId;

    // Constructors, getters/setters, and equals/hashCode for the key.
}

@Table("events_by_tenant_day")
public class EventRow {
    @PrimaryKey
    private EventKey key;

    @Column("event_type")
    private String eventType;

    @Column("payload")
    private String payload;

    // Constructors/getters/setters compatible with Spring Data.
}
~~~

The snippet focuses on metadata and omits boilerplate; the two public classes must live in **two separate Java files** if used verbatim. With `@PrimaryKeyClass`, implement `equals`/`hashCode` and accessors consistent with the mapping. Every component of the primary key must be non-null before writing.

In Spring Boot configuration, set the default keyspace accordingly or use qualified table names in CQL:

~~~yaml
spring:
  cassandra:
    contact-points: 127.0.0.1
    port: 9042
    local-datacenter: dc1
    keyspace-name: telemetry_ks
    schema-action: none
~~~

Configuration values illustrate a test environment only. In production, configure TLS, authentication, contact points, local datacenter, and monitoring according to actual infrastructure.

## 6. What Is `CassandraBatchOperations`?

Spring Data Cassandra provides the **`CassandraBatchOperations`** interface to collect mapped entity operations before execution. You typically obtain this object from **`CassandraTemplate.batchOps()`**.

~~~java
import org.springframework.data.cassandra.core.CassandraBatchOperations;
import org.springframework.data.cassandra.core.CassandraTemplate;

CassandraBatchOperations batch = cassandraTemplate.batchOps();

batch.insert(firstEvent);
batch.insert(secondEvent);
batch.execute();
~~~

In this example, `firstEvent` and `secondEvent` are two `EventRow` entities created with complete keys; `cassandraTemplate` is a configured `CassandraTemplate` bean.

Flow:

~~~text
CassandraTemplate (shared across the service)
     |
     +-- batchOps() ---> CassandraBatchOperations (new accumulation session)
                            |
                            +-- insert(eventA)
                            +-- insert(eventB)
                            +-- execute()
                                  |
                                  v
                             CQL BATCH
                                  |
                                  v
                          Coordinator / replicas
~~~

**Key takeaway:** calls to `insert(...)` before `execute()` are steps to **register mutations into the batch**. Writing to Cassandra happens when the batch is executed, not after each entity is added to the batch.

`CassandraTemplate` can be reused across multiple requests following normal bean management. Conversely, a `CassandraBatchOperations` object is a **stateful accumulator** for a single execution; never share the same batch object across HTTP requests or unrelated threads. Create a fresh batch for each logical mutation group.

## 7. Service Example: Inserting Two Events in the Same Partition

A service can verify that two events actually share a partition before batching them:

~~~java
import java.util.Objects;
import org.springframework.data.cassandra.core.CassandraBatchOperations;
import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.stereotype.Service;

@Service
public class EventBatchWriter {
    private final CassandraTemplate template;

    public EventBatchWriter(CassandraTemplate template) {
        this.template = template;
    }

    public void writePair(EventRow first, EventRow second) {
        EventKey a = first.getKey();
        EventKey b = second.getKey();

        if (!Objects.equals(a.getTenantId(), b.getTenantId())
                || !Objects.equals(a.getEventDay(), b.getEventDay())) {
            throw new IllegalArgumentException(
                "Sample batch only allows a single partition");
        }

        CassandraBatchOperations batch = template.batchOps();
        batch.insert(first);
        batch.insert(second);
        batch.execute();
    }
}
~~~

This snippet assumes `EventRow` has `getKey()` and `EventKey` has `getTenantId()`/`getEventDay()` as mapped above. In a real application, also validate nulls, payload sizes, mutation counts, and tenant permissions.

This example is **restricted to one partition by business convention**; Cassandra itself does not forbid multi-partition logged batches. This check helps prevent a helper meant for small paired-event writes from being misused to group thousands of unrelated tenants or days.

### Why Not Call insert Inside a Huge Loop?

~~~java
// DO NOT DO THIS: packing all historical data into one giant batch.
CassandraBatchOperations batch = template.batchOps();
for (EventRow event : allEventsForManyTenants) {
    batch.insert(event);
}
batch.execute();
~~~

The loop does not ensure events share a partition, total batch size can become huge, and the coordinator becomes a load bottleneck. If you need to ingest millions of events, use an async driver/pipeline with bounded concurrency, backpressure, partition-aware scheduling, and throughput monitoring, rather than treating `batchOps()` as a bulk loader.

## 8. Combining insert, update, delete in One Batch

`CassandraBatchOperations` exposes basic entity operations. An example maintenance flow updating **three distinct rows in the same partition**:

~~~java
public void applyChanges(
        EventRow newEvent,
        EventRow revisedEvent,
        EventRow obsoleteEvent) {

    CassandraBatchOperations batch = template.batchOps();
    batch.insert(newEvent);
    batch.update(revisedEvent);
    batch.delete(obsoleteEvent);
    batch.execute();
}
~~~

Here `template` is the service's `CassandraTemplate`. These operations should only be grouped once you confirm:

- Each entity has a valid primary key.
- Rows being updated/deleted are **distinct** if specific effect ordering matters.
- The three mutations are related, small in size, and share the intended access scope.
- Retry mechanisms cause no unintended side effects.
- Do not confuse `delete(entity)` with removing a Java object from memory: Cassandra must apply the mutation/tombstone.

Important notes on mapped write semantics:

| Method | Intent | Warning |
| --- | --- | --- |
| `batch.insert(entity)` | Registers an INSERT from entity mapping | Regular INSERT has **upsert** semantics by primary key |
| `batch.update(entity)` | Registers an UPDATE from entity mapping | Can write multiple properties; not automatic like JPA dirty checking |
| `batch.delete(entity)` | Registers a DELETE from entity/key | Creates a tombstone; does not necessarily prove the row previously existed |
| `batch.execute()` | Sends the batch containing accumulated mutations | Timeouts can leave an uncertain outcome |

Do not assume an `update(entity)` operation writes only the single Java field you just changed. If you need a **partial update** with a specific TTL/timestamp for one column, use CQL or an appropriate template query/update instead of passing the whole old entity into a batch.

## 9. Single Partition vs. Multi-Partition: Fundamental Differences

Comparison:

~~~text
Case A: same partition
  eventA: (tenant=T1, day=D1, time=10:00, id=E1)
  eventB: (tenant=T1, day=D1, time=10:01, id=E2)

Case B: different partitions
  eventA: (tenant=T1, day=D1, time=10:00, id=E1)
  eventB: (tenant=T2, day=D1, time=10:01, id=E2)

Case C: different partitions despite same tenant
  eventA: (tenant=T1, day=D1, time=10:00, id=E1)
  eventB: (tenant=T1, day=D2, time=10:01, id=E2)
~~~

**A** fits better when the application wants to group a small set of mutations. **B/C** can force the coordinator to contact replica sets for multiple distinct tokens/partitions and raise error complexity and visibility gaps.

| Aspect | Same Partition | Multiple Partitions |
| --- | --- | --- |
| Routing | Single partition's replica group | Multiple potentially distinct replica groups |
| Coordination cost | Usually easier to control | Can scale up with partition count/size |
| Isolation | Partition-scoped mutation semantics; consider batch/versioning | **No isolation across multiple partitions** |
| Logged batch | Can be used, though measure overhead | Aids batch recovery, yet coordination cost is higher |
| Unlogged batch | May fit if requirements and version align | No multi-partition atomic delivery guarantee |
| Throughput goal | Not necessarily faster than single writes | Independent async writes are usually better if grouping isn't needed |

**Same tenant does not mean same partition** if the partition key also includes a day, bucket, shard, or another field. Evaluate using the **full partition key values**, not service names or business aggregates.

## 10. BatchOps and Batch Type: Check Version-Specific APIs

`CassandraTemplate.batchOps()` provides a convenient way to start a batch. Some Spring Data Cassandra versions support choosing the **batch type** via corresponding overloads or configuration, but **never assume a method signature from one version applies to every project**.

When you must explicitly specify `LOGGED`, `UNLOGGED`, or `COUNTER`, you can use **Java Driver 4.x** with `BatchStatement` and `DefaultBatchType`. This also makes request-level options like consistency level explicit:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BatchStatement;
import com.datastax.oss.driver.api.core.cql.DefaultBatchType;
import com.datastax.oss.driver.api.core.cql.BoundStatement;

BoundStatement first = preparedInsert.bind(
    tenantId, eventDay, firstTime, firstId,
    "ORDER_PAID", firstPayload
);
BoundStatement second = preparedInsert.bind(
    tenantId, eventDay, secondTime, secondId,
    "ORDER_SHIPPED", secondPayload
);

BatchStatement batch = BatchStatement.builder(DefaultBatchType.LOGGED)
    .addStatement(first)
    .addStatement(second)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .build();

session.execute(batch);
~~~

Assume `preparedInsert` is a `PreparedStatement` already prepared with the six-marker `INSERT` matching the schema, and `session` is the `CqlSession` bean. The UUID/LocalDate/Instant/String variables are created and validated before binding.

If the operation contains **only** same-partition mutations, you can consider:

~~~java
BatchStatement unlogged =
    BatchStatement.builder(DefaultBatchType.UNLOGGED)
        .addStatement(first)
        .addStatement(second)
        .build();

session.execute(unlogged);
~~~

Do not assume UNLOGGED is always faster than LOGGED at all sizes/loads. **Benchmark on real data/clusters** and understand recovery semantics before choosing. This snippet uses the low-level driver API; it **does not automatically invoke custom converters** configured solely for Spring Data mapping.

## 11. How `batchOps()` Differs From Separate Calls and repository.saveAll

The following styles have **purposes and semantics that are not equivalent by default**:

~~~java
// Two separate logical requests.
template.insert(firstEvent);
template.insert(secondEvent);

// One session grouping mutations into a CQL batch.
CassandraBatchOperations batch = template.batchOps();
batch.insert(firstEvent);
batch.insert(secondEvent);
batch.execute();

// Repository API for saving multiple entities.
repository.saveAll(events);
~~~

Do not assume `repository.saveAll(events)` uses the same batch type, acknowledgment behavior, or timeout policy as `batchOps()`. Depending on the Spring Data version, repositories may implement saving a collection of entities differently; inspect the API and measure real requests when semantics/performance matter.

Likewise, `@Transactional` on a Spring Data Cassandra service **does not turn multiple CQL mutations and external system calls into a rollback-capable SQL transaction**. Before applying a pattern from JPA/JDBC, ask which partitions, batch log, and consistency Cassandra will use for the mutations.

## 12. Atomicity, Isolation, and Durability: Do Not Conflate

In relational SQL systems, people expect a transaction to roll back completely and hide intermediate state from readers. With Cassandra BATCH, separate three questions:

| Question | How Does Cassandra Batch Answer? |
| --- | --- |
| Can mutations be replayed after a failure? | **LOGGED** batches use a batch log for recovery per Cassandra's mechanism |
| Do readers see all partitions update simultaneously? | **No cross-partition isolation** like a SQL transaction |
| If the client times out, did all mutations fail? | **Cannot conclude that**; may have applied partially or fully |
| If one operation throws an exception, is there SQL rollback? | **No** equivalent general multi-table rollback mechanism |
| If two statements write the same cell, does the "later" line win? | Resolved by write timestamp, not by batch statement order by default |
| Do RF/CL change the data model? | No; they only govern replicas and response requirements |

A **logged batch** provides guarantees around **completing the batch's mutations** under suitable conditions, yet it does not mean a **linearizable multi-partition transaction** or an atomic read-modify-write transaction.

In flows strictly requiring "transition state only if currently NEW", think of **LWT/conditional writes** and idempotency design, rather than merely switching from separate `update` calls to `batchOps()`.

## 13. Consistency Level of a Batch

RF belongs to the keyspace; CL belongs to the **write request**. With RF=3 in one DC and `LOCAL_QUORUM`, a local majority of replicas must respond per operation semantics.

Example setting CL on a Java Driver batch:

~~~java
BatchStatement batch = BatchStatement.builder(DefaultBatchType.LOGGED)
    .addStatement(first)
    .addStatement(second)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .build();
~~~

A batch containing statements for multiple partitions can involve multiple replica sets. Do not infer from RF=3 that all partitions hit the exact same three nodes.

**High CL does not turn an unlogged batch into an atomic multi-partition transaction.** CL only describes replica acknowledgment requirements; batch type and recovery algorithms are separate concerns. At the same time, higher CL can make requests more sensitive to slow or failing nodes.

When using `CassandraBatchOperations` through Spring Data, CL typically comes from driver/execution-profile configuration or version-supported options. If you need exact control over CL and batch type for a special request, use the appropriate Spring Data API or the driver directly and verify effective execution options.

## 14. Timeouts and Retries: Even a Batch Has Uncertain Outcomes

A common scenario:

~~~text
T0  Client sends LOGGED batch with two mutations
T1  Coordinator records batch per Cassandra mechanism
T2  Some replicas have received mutations
T3  Client times out or loses connection
T4  Worker/driver plans to retry the same batch
~~~

At T3, the client cannot know for sure whether the changes fully applied, are undergoing recovery, or remain incomplete. A retry may re-execute mutations that already happened.

### Designing Safer Retries

- Generate **stable primary keys and event IDs** at business intake time; never generate new IDs on each retry.
- Treat a batch as idempotent only if **every mutation inside** is safe to repeat and triggers no unintended side effects.
- Avoid putting counter increments or list appends into standard retry flows.
- Account for **write timestamps** and TTLs: retrying an older operation with a new timestamp can overwrite a newer update; TTLs can shift expiration deadlines.
- Bound attempt counts and concurrency, and use backoff with jitter; never retry infinitely when Cassandra is overloaded.
- When ambiguity arises, read back by the **exact primary key/appropriate CL** or run reconciliation using the business command ID.

With Java Driver, the `setIdempotent(true)` flag is a **declaration about statement semantics**, not a mechanism that automatically achieves exactly-once:

~~~java
// Set true only when every mutation in the batch is genuinely
// safe to repeat in the business model.
BatchStatement candidate = BatchStatement.builder(DefaultBatchType.LOGGED)
    .addStatement(first)
    .addStatement(second)
    .setIdempotent(true)
    .build();
~~~

Do not toggle this flag merely so the driver retries more aggressively. Audit retry policies, request timeouts, error categories, and idempotency **across the whole API/queue/DB stack**, not just individual CQL statements.

## 15. Write Timestamps, TTLs, and Tombstones Inside a Batch

### Write Timestamp

Cassandra resolves competing writes by **cell write timestamp**. CQL allows specifying timestamps, yet you should not use uncoordinated custom timestamps to "order" multiple statements inside a batch.

~~~sql
BEGIN BATCH
    INSERT INTO telemetry_ks.events_by_tenant_day (
        tenant_id, event_day, event_time, event_id, event_type
    ) VALUES (?, ?, ?, ?, ?);

    UPDATE telemetry_ks.events_by_tenant_day
    SET payload = ?
    WHERE tenant_id = ?
      AND event_day = ?
      AND event_time = ?
      AND event_id = ?;
APPLY BATCH;
~~~

**Do not** build logic assuming "the second statement always beats the first statement" when they write the same cell. Avoid writing two different values to the same column/key inside one batch; if a final state is needed, compute **one definitive mutation** in the application layer.

### TTL

With CQL `INSERT` or `UPDATE`, `USING TTL` can be specified per statement syntax. Example mutation with TTL:

~~~sql
INSERT INTO telemetry_ks.events_by_tenant_day (
    tenant_id, event_day, event_time, event_id, event_type
) VALUES (?, ?, ?, ?, ?)
USING TTL ?;
~~~

TTL is specified in **seconds**. Within a batch, each mutation/cell's TTL can behave differently depending on the written values. **Do not assume `batchOps()` automatically attaches a business TTL** to all entities; when you need TTL control, use version-appropriate `WriteOptions` or statement APIs.

### DELETE and Tombstones

Grouping multiple `DELETE`s into a batch **does not make tombstones disappear**. Deletions create metadata so replicas can reconcile removed data; mass partition deletes or TTL expirations can overload compaction/reads.

Avoid jobs that "delete all expired data using batches of hundreds of thousands of rows" without tombstone sizing. For periodic retention, designing TTLs, time buckets, and appropriate compaction is usually far more sustainable.

## 16. LWT / IF NOT EXISTS and Conditional Batches

A requirement like **"write the event only if it does not exist yet"** is not solved by a regular `LOGGED BATCH`:

~~~sql
INSERT INTO telemetry_ks.events_by_tenant_day (
    tenant_id, event_day, event_time, event_id, event_type
) VALUES (?, ?, ?, ?, ?)
IF NOT EXISTS;
~~~

`IF NOT EXISTS` uses a **lightweight transaction (LWT)** with conditional semantics. Cassandra supports certain forms of conditional batches, yet conditions/partition scope and statement mixing carry **version-specific constraints**; do not assume you can arbitrarily combine multi-partition LWTs via `batchOps()`.

If you need a state transition chain like:

~~~text
NEW -> PAID -> SHIPPED
~~~

use a **state machine** and conditional updates when checking prior state is required. **A LOGGED batch does not automatically provide compare-and-set**, nor does it create an atomic transaction with a payment gateway or message broker.

With LWT, code must inspect **applied** and handle lost responses: a retry may receive `applied=false` even though the initial attempt succeeded. Only mark a business operation "complete" with solid evidence or reconciliation.

## 17. Why Are Batches Not a Bulk Loader?

Cassandra is designed for distributed writes straight to each partition's replicas. If a job ingests 1 million events scattered across many tenants/days:

~~~text
1 million events across many partitions
          |
          +-- 1 giant batch  ---> coordinator bears heavy load,
          |                       batch log/timeout/memory
          |
          +-- many small requests, bounded concurrency
                             ---> distributed across coordinators/
                                  replicas by token and backpressure
~~~

**Choose batching when semantics require grouping mutations, not because "more rows per batch is faster".**

Risks of large batches:

| Symptom | Cause / Risk |
| --- | --- |
| Oversized-batch warning | Mutations exceed Cassandra's configured warn threshold |
| Batch rejected | Exceeds configured/version size fail limit |
| Coordinator CPU/heap spikes | Having to coordinate many mutations/partitions in one request |
| p95/p99 latency climbs | Slow replicas, batch log, and coordination overhead |
| Hard-to-verify timeouts | Uncertain outcome, many keys needing reconciliation |
| Cross-DC long-network dependency | CL/replicas and mutations spanning multiple datacenters |
| Increased tombstones or repair load | Excessive deletes/TTLs across many partitions |

Cassandra provides thresholds such as `batch_size_warn_threshold_in_kb` and `batch_size_fail_threshold_in_kb` in certain versions/configurations; **do not rely on a single hardcoded default**, as clusters/versions can change them.

### Large-Scale Ingestion Approaches

Depending on requirements, consider:

1. Java Driver asynchronous statements or an ingestion pipeline with **bounded concurrency**.
2. Moderate grouping by **partition key** only when justified by business semantics, never arbitrary row counts.
3. Backpressure, bounded retries, idempotency keys, and latency/timeout metrics.
4. Environment-appropriate bulk loading tools if data volume is massive.

Never build giant batches merely to "reduce Java method calls". Single-request network round-trip latency is not the sole measure of total throughput or data safety.

## 18. Evaluating Cross-Partition Batches with a Business Example

A store maintains two read tables for two access patterns:

~~~text
orders_by_customer_day
  -> look up orders by customer/day

orders_by_status_day
  -> look up orders by status/day
~~~

Transitioning status from `NEW` to `PAID` may require updating both tables. A **small logged batch** can be considered to help **eventually apply all related mutations** in a denormalized model.

However:

- The two tables have **different partition keys** and may live on different replica sets.
- A reader querying the status table may see the new state before or after a reader on the customer table; **there is no multi-table snapshot**.
- When changing status, you must handle both **deleting the row under the old status** and **inserting the row under the new status**, not just appending.
- A batch does not synchronize side effects in caches, search engines, queues, or payment systems.
- On write timeout, you must have a way to **reconcile both read paths** by business ID.

Thus a logged batch is **one tool** in denormalized design, not a replacement for transactional outboxes, workflow engines, or business consistency verification.

## 19. Choosing the Right Tool in Spring Data Cassandra

| Scenario | Tool to Consider | Rationale |
| --- | --- | --- |
| Single-entity CRUD | `CassandraRepository` / `CassandraTemplate` | Simple mapped write, no batch needed |
| Group a few related INSERT/UPDATE/DELETEs | **`CassandraTemplate.batchOps()`** | Typed entity API, clear batch creation and execution |
| Partial update of one column | `CassandraTemplate` with Query/Update or `CqlTemplate` | Avoids overwriting with full old entity |
| Explicit LOGGED/UNLOGGED and custom CL | Driver `BatchStatement` or version-supported batch options API | Explicit control over execution options |
| Writing counters | Typed CQL counter; consider counter batch only when appropriate | Counters are non-idempotent; never mix with regular mutations |
| Conditional transition required | LWT/`IF` | Checks current value before applying |
| Very large continuous ingestion | Bounded async pipeline | Better request distribution and backpressure than giant batches |
| Using WebFlux/reactive | Version's reactive API or async driver | Non-blocking I/O does not alter CQL semantics |

Spring Data Cassandra APIs vary by version; **never copy a reactive method or batch-type overload that does not exist** without checking your dependencies. For synchronous code in this lesson, `CassandraTemplate.batchOps()` is the central API.

## 20. Common Mistakes When Using batchOps

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking `batchOps()` equals a SQL transaction | No equivalent multi-partition rollback/isolation | Distinguish logged-batch recovery from transaction isolation |
| Packing thousands of tenants into one batch | Hot coordinator/batch log, timeouts | Cap size, group by partition, or use async writes |
| Using multi-partition UNLOGGED expecting all-or-nothing | Partial writes visible | Pick an appropriate model and add reconciliation |
| Using LOGGED solely for throughput | Usually adds unnecessary overhead | Benchmark; use batches when semantics require them |
| Calling `insert` and forgetting `execute` | Mutations never sent for that batch session | Treat as complete only after `execute` and result checks |
| Sharing one `CassandraBatchOperations` across requests | Mixed mutations, state leaks, concurrency bugs | Create a fresh batch object per workflow |
| Treating `update(entity)` as dirty checking | May overwrite columns with stale data | Use CQL partial updates or appropriate conditions |
| Writing different values to the same cell in two statements | Outcome governed by timestamp/tie-break | Compute one final value in the service |
| Retrying counters/lists like regular INSERTs | Multiple increments/duplicates | Never blindly mark idempotent |
| Thinking timeout means rollback | May have applied partially or fully | Verify by key and reconcile |
| Batching mass deletes | Tombstone and read/compaction pressure | Use time buckets/TTL, limit deletes |
| Thinking LOGGED batch replaces LWT | Does not guarantee compare-and-set | Use conditional writes when needed |

## 21. Hands-On Testing Plan

Execute on a test cluster whose schema matches your actual Cassandra/driver/Spring Data versions; never induce node failures in production to test batches.

### Practice A: Two Events in the Same Partition

1. Create `firstEvent` and `secondEvent` with identical `tenantId` and `eventDay`, but different `eventTime`/`eventId`.
2. Call `template.batchOps()`, `insert(firstEvent)`, `insert(secondEvent)`, `execute()`.
3. Query the partition by tenant/day and verify both rows are stored.
4. Repeat the batch with the **same keys and values** in the test environment and observe upsert semantics.

### Practice B: Update and Delete

1. Write three distinct rows in one partition.
2. Run a batch containing `update(second)` and `delete(third)`, avoiding overlapping mutations on the same cell.
3. Read back to verify the updated column and deleted row.
4. Check tombstones/latency if repeating multiple rounds in the test environment.

### Practice C: Logged vs. Unlogged

1. Prepare several mutations in the **same partition**, confirming the query works independently.
2. Execute sequentially via the driver with `DefaultBatchType.LOGGED` and `DefaultBatchType.UNLOGGED` on isolated test data.
3. Measure p95/p99 latency, request counts, errors, and coordinator load.
4. Test mutations across **two partitions** with test data; observe logging, timeouts, and guarantee differences without assuming isolation.

### Practice D: Timeout Scenario

1. Write a small batch with fixed primary keys and business IDs.
2. Simulate a network/timeout failure **in a controlled test environment**.
3. Do not generate a fresh ID and retry blindly; read back using the exact key.
4. Verify retry safety of value-assignment mutations versus counter increments/list appends.

### Test Matrix

| Scenario | Expected Verification |
| --- | --- |
| Batch without `execute()` | No batch mutations sent by that accumulator session |
| Two rows in same partition | Written and read back accurately by key |
| Multiple partitions | Behavior matches batch type/CL; do not assume isolation |
| LOGGED batch times out | Uncertain outcome; requires verification/reconciliation |
| Multi-partition UNLOGGED batch fails | Do not assume all mutations applied |
| Counter batch retried | Risk of incrementing multiple times |
| `update(entity)` with stale entity | Risk of overwriting other cells; inspect generated CQL |
| Batch with DELETE/TTL | Observe tombstones and cell TTLs via CQL |
| Batch exceeds size threshold | Warnings/errors per cluster configuration |
| Conditional LWT | Check `applied`, do not infer from execute success |

For a specific partition, you can inspect via CQL:

~~~sql
SELECT event_time, event_id, event_type, payload
FROM telemetry_ks.events_by_tenant_day
WHERE tenant_id = ?
  AND event_day = ?
LIMIT 100;
~~~

In real test suites, use prepared statements/parameter binding; never concatenate untrusted input into CQL.

## 22. Pre-Production Checklist for CassandraBatchOperations

- [ ] Batch has a clear **business purpose**, not used just because "bulk is always faster".
- [ ] Know the exact **partition key** of every entity/mutation.
- [ ] Prefer small, same-partition batches when appropriate; bound mutation count and bytes.
- [ ] Choose LOGGED/UNLOGGED/COUNTER based on semantics and API version.
- [ ] Never mix counter mutations with regular mutations.
- [ ] Do not assume SQL-like multi-partition isolation/rollback.
- [ ] Distinguish mapped entity updates from partial updates and LWT.
- [ ] No two competing statements writing conflicting values to the same cell relying on CQL order.
- [ ] Have stable idempotency/primary keys, retry policies, and ambiguous-outcome handling.
- [ ] TTL, write timestamps, and DELETEs/tombstones controlled explicitly.
- [ ] CL/local datacenter and RF aligned with availability/latency goals.
- [ ] Metrics for batch size, warnings, p95/p99, timeouts/unavailable, tombstones, and retries.
- [ ] Tested logged/unlogged and multi-partition behavior on a representative test cluster.
- [ ] Never share one stateful `CassandraBatchOperations` object across multiple requests.

## 23. Self-Check

**Question 1.** How does `CassandraTemplate.batchOps()` differ from `template.insert(entity)`?

**Answer:** `batchOps()` returns an object that accumulates multiple mutations before `execute()` sends them as one batch. `template.insert(entity)` is a single write operation via the template API.

**Question 2.** Why shouldn't you group 10,000 events from many tenants/days into one logged batch?

**Answer:** Mutations span many partitions/replicas, spiking coordinator/batch log cost, memory, and timeouts. Batches are not a bulk-throughput optimizer; use small requests and bounded concurrency when grouping semantics aren't needed.

**Question 3.** Does a logged batch allow readers on two different tables to see both changes simultaneously like a SQL transaction?

**Answer:** No. The batch log helps recover mutation application, but does not provide transaction isolation across partitions/tables.

**Question 4.** If two events share a tenant but have different days, are they in the same partition?

**Answer:** Not in the example table, because the partition key is the pair `(tenant_id, event_day)`.

**Question 5.** Does `batch.update(entity)` guarantee writing only the Java field you just modified?

**Answer:** Not by default. A mapped update can write multiple entity properties; for partial updates, use the appropriate Query/Update/CQL API.

**Question 6.** If the client times out calling `batch.execute()`, should you conclude it rolled back?

**Answer:** No. Treat the outcome as uncertain, inspect by primary key, and handle idempotency/retries and reconciliation.

**Question 7.** Does setting `setIdempotent(true)` make counter increments safe to retry?

**Answer:** No. The flag is merely a declaration to the driver; counter increments can still execute multiple times.

**Question 8.** When you need "update only if current status is NEW", is a LOGGED batch sufficient?

**Answer:** No. You need a conditional write/LWT with an appropriate `IF` clause and must check the `applied` result.

---

**Remember:** **`CassandraBatchOperations`** paired with **`CassandraTemplate.batchOps()`** is a convenient way to group entity `insert/update/delete` calls and then invoke **`execute()`**. However, batching in Cassandra means **partitioned distributed writes**, not JDBC bulk batching or full SQL transactions. Distinguish **LOGGED/UNLOGGED/COUNTER**, favor small related mutation groups, understand cross-partition isolation, control timeouts/retries/idempotency, and measure real load. Use LWT when conditional updates are needed; use a backpressure-controlled pipeline instead of a giant batch when ingesting large volumes.