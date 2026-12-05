# Coordinating Cassandra with Queues or Other Storage Systems

## Learning Objectives

In real-world systems, **Apache Cassandra is rarely the sole storage component**. An application might ingest events through Kafka/RabbitMQ or a managed queue, persist durable records in Cassandra, push data to a search engine, update a cache, and forward events to an analytics system. Each tool solves a specific query pattern or operational need, yet they **do not share a single ACID transaction**.

This lesson belongs to the **Application Design** chapter of the `SPRING_DATA_CASSANDRA` module: accessing Cassandra via entity mapping, repositories, `CassandraTemplate`, and CQL; designing query-driven tables, partition keys, consistency, paging, and performance control for a distributed data model. The focus is on **designing data flows and recovery protocols when Cassandra must coordinate with message brokers or other storage systems**.

After this lesson, you will be able to:

- Explicitly define the **source of truth**, query-serving replicas (**projections**), and transaction boundaries of each component.
- Explain the **dual-write problem** and why Cassandra `BATCH`, LWT, or Kafka transactions do not automatically create a cross-system transaction.
- Compare two integration flows: **broker-first** and **Cassandra-first/outbox**.
- Design query-driven Cassandra keys, stable event IDs, deduplication, consumer idempotency, and rebuild processes.
- Distinguish at-most-once, at-least-once, exactly-once effect, and **indeterminate outcomes** on timeout.
- Handle partial failures: Cassandra write succeeds while search write fails, publish succeeds while acknowledgment is lost, or consumer crashes before ack.
- Maintain sound update ordering using aggregate keys, versions, conditional writes when needed, and late-event handling rules.
- Apply retries, backoff, dead-letter queues, reconciliation, tracing, monitoring, TTL/retention, and data security.
- Write CQL and Java/Spring code aligned with the integration pattern, and plan end-to-end tests using fault injection.

## 1. Assigning the Right Role to Each Component

Cassandra excels when data is **modeled around queries**, partition keys are well-defined, write throughput is high, and distribution/replication is required. Yet a Cassandra table does not inherently replace what dedicated message brokers, full-text search engines, or object stores do best.

| Component | Typically Appropriate Role | What Not to Assume |
| --- | --- | --- |
| **Cassandra** | Business records, keyed state, bucketed events, distributed read models. | Handling cross-system transactions or arbitrary full-text search natively. |
| **Message broker/queue** | Asynchronous event delivery, decoupling producers/consumers, load leveling, contract-based replay. | Every broker guarantees end-to-end exactly-once effects. |
| **Search engine** | Full-text search, multi-attribute filtering, relevance ranking, exploratory queries. | Search results are instantaneously synchronized with Cassandra. |
| **Redis/cache** | Reducing read latency and Cassandra load; storing TTL-bound copies. | Cache is the source of truth or automatically immune to stale data. |
| **Object storage** | Storing large payloads, images, files, archives, raw data with separate lifecycles. | An object PUT and a Cassandra INSERT commit/roll back together. |
| **Warehouse/lake** | Reporting, historical analytics, large-scale aggregations. | Serving as a transactional store for real-time request state fixes. |

### Questions to Answer Before Sketching Architecture

1. Which store is the **source of truth** when two copies disagree?
2. Which copies may lag, and by how long?
3. When part of the system fails, does the API report "completed" or "processing"?
4. If a message is sent or received **twice**, what happens?
5. If a consumer crashes halfway through, who resumes?
6. When search/cache needs rebuilding, do source data and checkpoints exist?
7. Which keys back primary queries? Are we accidentally turning Cassandra into a cluster-wide scan table?

**There is no single "best practice" for every flow.** Analytics views can tolerate lag or periodic reconciliation, whereas financial transactions or inventory holds require stronger guarantees.

## 2. Running Example: Device Event Data

An IoT platform ingests events from devices across multiple tenants. Each event contains:

```text
tenantId       = 11111111-1111-4111-8111-111111111111
eventId        = 22222222-2222-4222-8222-222222222222
deviceId       = 33333333-3333-4333-8333-333333333333
eventAt        = 2026-11-25T09:30:00Z
eventType      = "TEMPERATURE_ALERT"
payload        = {"temperatureC": 42.7}
schemaVersion  = 1
```

Three distinct read needs:

- **By event ID:** check whether an event was ingested, for reconciliation/deduplication.
- **By device and day:** display a timeline of recent events.
- **Event search:** filter by keyword/multiple attributes or search across the system within permissions.

Do not assume a single table can serve all three queries efficiently. We will use:

```text
Broker / queue
    |
    v
Consumer
    |
    +--> Cassandra: source events by event ID
    |
    +--> Cassandra: timeline by device/day
    |
    +--> Search: projection with stable document ID
```

In this example, Cassandra holds **accepted source event records**; timeline and search are **projections rebuildable** from the source. The broker transports events and supports redelivery per configuration, yet must not be treated as permanent storage unless retention is explicitly guaranteed.

### Defining an Event Contract

An envelope should include:

| Field | Meaning |
| --- | --- |
| `eventId` | ID **stable across every retry/redelivery** of the same event. |
| `tenantId` | Identity, authorization, and query scope. |
| `aggregateId`/`deviceId` | Entity key, usable as message partition key. |
| `eventAt` | Event timestamp at the source; not necessarily broker arrival time. |
| `eventType` | Event classification. |
| `schemaVersion` | Identifies payload version to deserialize/validate. |
| `payload`/`payloadRef` | Small inline payload or pointer to a large object. |
| `traceId`/`correlationId` | End-to-end tracing, **not** a business deduplication key. |
| `aggregateVersion` if present | State ordering per entity, not global cluster order. |

If an `eventId` is resent with a **different payload**, never silently treat it as the same valid event. The producer contract must declare event IDs immutable; consumers should verify canonical hashes/content or reject conflicting messages.

## 3. Understand the Dual-Write Problem Before Writing Code

Suppose an API writes to Cassandra and publishes a message:

```java
// Counter-example pseudocode:
repository.save(event);       // 1. Cassandra
messageBroker.publish(event); // 2. Broker
return success();
```

This seemingly simple sequence has two failure points:

```text
Case A:
  Cassandra save -> succeeds
  process crashes -> before publish
  => data exists, yet downstream consumers never receive the event

Case B:
  publish -> succeeds
  Cassandra save -> fails
  => consumers receive an event for missing source data
```

Adding `try/catch` or flipping the order **does not eliminate the failure window**. If publish or write times out, the client may not even know the true outcome of the preceding step.

### Why Not Use One Transaction?

| Technology | Boundary to Understand |
| --- | --- |
| Cassandra `BATCH` | Groups Cassandra mutations under Cassandra's semantics; excludes brokers/search/object stores and provides no arbitrary RDBMS isolation. |
| Cassandra LWT/`IF` | Evaluates conditional writes on Cassandra data within supported scope; **does not** bring brokers into Paxos consensus. |
| Kafka transaction | Protects operations inside Kafka per configuration/contract; **does not commit Cassandra atomically with it**. |
| Search bulk API | Sends multiple index operations; cannot roll back a completed Cassandra write. |
| Redis transaction/pipeline | Does not enroll Cassandra or brokers into a shared transaction. |

Ask **"what if the process crashes after every single line?"** That is the first test of any multi-system integration architecture.

## 4. Three Delivery and Processing Guarantees

Concepts to distinguish:

| Concept | Common Meaning | Remaining Risk |
| --- | --- | --- |
| **At-most-once** | Never actively redeliver once a message is considered handled. | Messages can be lost if acked before writes complete. |
| **At-least-once** | Messages may be redelivered until valid acknowledgment arrives. | Consumers can process duplicates. |
| **Exactly-once effect** | Every business intent yields exactly one **observable outcome** per contract. | Requires idempotency/transaction design or real reconciliation protocols. |

"Exactly-once delivery" is often phrased without clear boundaries. A broker may support transactions or dedup **within its own boundary**, which does not prove Cassandra and search both reflect the event exactly once under every failure.

### Ack Is Not the Same as Durable Writes Everywhere

A consumer might do:

```text
Receive message
  → Cassandra write succeeds
  → search index succeeds
  → ack broker
```

If it crashes **after writing both stores but before ack**, the message may be redelivered. If it acks **before writing search**, a crash leaves search permanently missing data unless a rebuild path exists. Therefore consumers need **idempotent processing**, not just "ack at the end."

## 5. Option A: Broker-First, Consumer Builds Projections

A broker-first flow works well when ingress can push events into a reliable broker and the business contract accepts asynchronous Cassandra/search updates.

```mermaid
flowchart TD
    P["Producer / device ingress"] -->|stable eventId| Q["Broker topic / queue"]
    Q --> C["Consumer"]
    C --> V["Validate schema, tenant, event ID"]
    V --> S["Cassandra event source"]
    S --> T["Cassandra timeline projection"]
    T --> I["Search index upsert"]
    I --> A["Ack/commit broker offset"]
    C -. "Error: retry/backoff" .-> Q
    C -. "Poison message" .-> D["Quarantine/DLQ and alert"]
```

The diagram shows basic processing order. Actual retry mechanics depend on the broker/framework: some listeners hold offsets and retry in place, while others use retry topics/queues; not every failure re-enqueues straight back into the original queue.

### Advantages

- Producers do not wait for both Cassandra **and** search inside the same HTTP request when async processing fits the API contract.
- Consumers scale across message partitions/queues while applying load caps.
- If search fails transiently, messages can retry while Cassandra already preserves the source.
- New projections are easy to add via replay/rebuild given sufficient source retention.

### Trade-Offs

- The broker becomes an ingestion bottleneck/failure domain.
- End-to-end lag from message arrival to Cassandra/search visibility must be measured.
- Consumers must tolerate **duplicate delivery** and out-of-order messages.
- If broker retention is short and Cassandra does not retain full source events, replay capability is limited.
- Writing three targets remains non-atomic; source and projections can temporarily diverge.

**APIs must clarify "request accepted" vs. "all projections built."** If a producer only receives a broker ack, claiming "indexed and searchable" has no basis.

## 6. Designing Cassandra Around Real Queries

### 6.1. Source Table by Event ID

To check/deduplicate an event by tenant + event ID:

```sql
CREATE TABLE device_events_by_id (
    tenant_id uuid,
    event_id uuid,
    device_id uuid,
    event_day date,
    event_at timestamp,
    event_type text,
    schema_version int,
    payload_json text,
    payload_hash text,
    PRIMARY KEY ((tenant_id, event_id))
);
```

Here `(tenant_id, event_id)` is the **composite partition key**, enabling lookup by ID:

```sql
SELECT device_id, event_at, event_type, payload_hash
FROM device_events_by_id
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND event_id = 22222222-2222-4222-8222-222222222222;
```

With unique event IDs, this yields many small partitions. Still evaluate massive partition counts, metadata pressure, and retention targets under real workloads. No schema is optimal without data projections.

### 6.2. Timeline Table by Device and Day

An API needs "the 20 latest events for device D on day X":

```sql
CREATE TABLE device_events_by_device_day (
    tenant_id uuid,
    device_id uuid,
    event_day date,
    event_at timestamp,
    event_id uuid,
    event_type text,
    payload_json text,
    PRIMARY KEY (
        (tenant_id, device_id, event_day),
        event_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    event_at DESC, event_id ASC
);
```

Reading one bucket:

```sql
SELECT event_at, event_id, event_type, payload_json
FROM device_events_by_device_day
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND device_id = 33333333-3333-4333-8333-333333333333
  AND event_day = '2026-11-25'
LIMIT 20;
```

If one device emits millions of events per day, partitions can grow too large; use hourly buckets or query-aligned sharding. Never slap on `ALLOW FILTERING` or run full-table queries because a projection lacks keys.

### 6.3. Why Two Tables Are Not Two Sources of Truth

In this example:

- `device_events_by_id` holds **immutable-ID source events**.
- `device_events_by_device_day` is a **projection** derived from those events.

A consumer can crash after writing the source but before writing the projection. On redelivery, it must **verify the source event ID and proceed to update projections**. Skipping the rest of the work simply because the source already exists leaves the timeline incomplete.

### 6.4. Search Uses Deterministic Document IDs

Suppose a search document represents one event:

```text
documentId = "<tenantId>:<eventId>"
fields:
  tenantId, deviceId, eventAt, eventType,
  searchableText, schemaVersion
```

Consumers should **upsert/index using a deterministic document ID**, never "create a document with a random ID" on every delivery. That way redelivering the same event never spawns duplicate search hits.

This provides **document-identity idempotency**; you must still decide merge rules, versioning, and how to handle conflicting payloads carrying the same event ID.

## 7. Writing the Source with IF NOT EXISTS and Verifying Duplicates

An accepted event may be redelivered repeatedly. When producers guarantee an immutable payload per event ID, consumers can use LWT:

```sql
INSERT INTO device_events_by_id (
    tenant_id,
    event_id,
    device_id,
    event_day,
    event_at,
    event_type,
    schema_version,
    payload_json,
    payload_hash
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
IF NOT EXISTS;
```

Outcomes:

| Result | Meaning | Action |
| --- | --- | --- |
| `[applied]=true` | New record accepted. | Proceed to build projections. |
| `[applied]=false` | Event key already exists per LWT. | Read and verify content/hash; if matching, continue ensuring projections; if mismatched, handle conflict. |
| Timeout | **Unknown** whether insert applied. | Verify with the exact same event ID and state; never declare failure blindly or mint a new ID. |

**Do not equate `[applied]=false` with "the entire event is already processed."** It only tells you the source record was not inserted by this attempt. Search, timeline, cache, or other side effects **may still be incomplete**.

### Hashing Requires a Canonicalization Contract

If payloads are JSON, two strings with different key ordering or number formatting can represent identical logical data. Define **canonical serialization/hashing** rules in the producer-consumer contract instead of hashing raw unnormalized text and falsely inferring semantic differences.

If the event ID exists with a genuinely different payload:

- Never overwrite the immutable source.
- Route the message to an **invalid duplicate/conflict** handler.
- Log alerts/correlation IDs and investigate the producer.
- Never index the conflicting version into search.

## 8. Why Must Consumers Be Safe to Run Repeatedly?

One processing attempt involves:

```text
1. Cassandra source (LWT insert or verify)
2. Cassandra timeline (deterministic-key upsert)
3. Search index (deterministic-document-ID upsert)
4. Ack broker
```

Failure matrix:

| Crash Occurs After | Possible Existing State | On Redelivery |
| --- | --- | --- |
| Before source write | Neither source nor projections exist. | Write source, timeline, search. |
| Step 1 | Source exists; timeline/search missing. | Verify source, then proceed to both projections. |
| Step 2 | Source + timeline exist; search missing. | Verify source, upsert timeline and search. |
| Step 3 | All three may be updated; not acked. | Verify and upsert idempotently by stable ID, then ack. |
| Step 4 | Consumer acked per contract. | Normally not redelivered by offset, though manual replay can still occur. |

**Repeated projection updates must yield equivalent business outcomes**, not merely "re-runnable CQL." If every upsert stamps a new timestamp resetting TTL, triggers notifications, or generates invoices, it is no longer idempotent under the required contract.

### Beware of TTL vs. Replay Horizons

If `device_events_by_id` expires after 7 days while the broker allows 30-day replay, old events can look "never seen before" and get re-inserted. Set a **deduplication horizon** at least covering practical retry/replay windows, or retain source events longer / define separate replay policies.

For TTL-bound timeline projections, upserting an old event can **accidentally extend TTL**. To anchor expiration to `eventAt`, enforce an explicit expiration policy rather than equating "every replay `USING TTL 7 days`" with "retain 7 days from event time."

## 9. Spring Data Cassandra and Java Driver: Event-Aware Writes

A gateway should separate **immutable source writes** from projection updates. Here, conditional CQL creates the event ID on first sight and verifies the stored record on redelivery.

### Java Event Model

```java
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

public record DeviceEvent(
        UUID tenantId,
        UUID eventId,
        UUID deviceId,
        LocalDate eventDay,
        Instant eventAt,
        String eventType,
        int schemaVersion,
        String payloadJson,
        String payloadHash) {
}
```

Assume `payloadHash` is computed from a canonical format agreed upon by producer and consumer. Never accept a hash from an untrusted client as proof of authenticity; consumers still validate schemas, permissions, and input integrity.

### Cassandra Source Store Gateway

```java
import java.util.Objects;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import org.springframework.stereotype.Repository;

@Repository
public final class DeviceEventStore {

    private final CqlSession session;
    private final PreparedStatement insert;
    private final PreparedStatement lookup;

    public DeviceEventStore(CqlSession session) {
        this.session = session;

        this.insert = session.prepare("""
            INSERT INTO device_events_by_id (
                tenant_id, event_id, device_id, event_day,
                event_at, event_type, schema_version,
                payload_json, payload_hash
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            IF NOT EXISTS
            """);

        this.lookup = session.prepare("""
            SELECT payload_hash
            FROM device_events_by_id
            WHERE tenant_id = ?
              AND event_id = ?
            """);
    }

    public void ensureStored(DeviceEvent event) {
        BoundStatement write = insert.bind(
                event.tenantId(),
                event.eventId(),
                event.deviceId(),
                event.eventDay(),
                event.eventAt(),
                event.eventType(),
                event.schemaVersion(),
                event.payloadJson(),
                event.payloadHash())
            .setConsistencyLevel(
                    DefaultConsistencyLevel.LOCAL_QUORUM)
            .setSerialConsistencyLevel(
                    DefaultConsistencyLevel.LOCAL_SERIAL);

        ResultSet result = session.execute(write);
        if (result.wasApplied()) {
            return;
        }

        Row existing = session.execute(
                lookup.bind(event.tenantId(), event.eventId())
                      .setConsistencyLevel(
                              DefaultConsistencyLevel.LOCAL_QUORUM))
                .one();

        if (existing == null) {
            throw new IllegalStateException(
                    "Event exists according to CAS but cannot be read");
        }

        if (!Objects.equals(
                existing.getString("payload_hash"),
                event.payloadHash())) {
            throw new IllegalArgumentException(
                    "Conflicting payload for an existing event ID");
        }

        // Source record already exists with matching hash.
        // Consumer must still ensure projections are updated.
    }
}
```

This sample uses **Java 17+ and Java Driver 4.x**; `CqlSession` is managed and injected by Spring. It illustrates only **the source write protocol**, omitting input validation, advanced LWT error handling, and full-field verification in case of hash collisions or broken canonicalization.

### Consistency Limits

- `LOCAL_QUORUM` and `LOCAL_SERIAL` here assume a consistent local-DC policy.
- With multi-DC deployments writing from multiple regions, evaluate serial consistency and routing carefully; independent local quorums in two DCs do not automatically yield a single global CAS history.
- An LWT timeout **does not prove the insert failed**. On unknown outcomes, re-verify the key and same `eventId`; never mint a different ID for the same event.
- Never downgrade CL to "push writes through" during replica outages if doing so breaks system data guarantees.

### Why Not Just Use CassandraRepository.save()?

`save(entity)` typically performs a mapped save/upsert. It **is not an `INSERT IF NOT EXISTS`** with immutable-payload verification or dedup protocol. Repositories and `CassandraTemplate` remain great for ordinary reads/writes, while when CAS and explicit `wasApplied()` inspection are needed, prepared CQL via `CqlSession` or template conditional APIs are easier to control.

## 10. Idempotent Projections: Cassandra Timeline and Search

Writing to the timeline with **fixed keys**:

```sql
INSERT INTO device_events_by_device_day (
    tenant_id, device_id, event_day,
    event_at, event_id, event_type, payload_json
) VALUES (?, ?, ?, ?, ?, ?, ?);
```

With identical `tenant_id/device_id/event_day/event_at/event_id`, replaying the same content will never create **a second timeline row under another key**.

However, business-level idempotency requires additional discipline:

- Do not generate a new `eventId` per attempt.
- Do not assign a new `eventAt` timestamp when replaying an older event.
- Do not mutate `payload_json` to conflicting content.
- Do not accidentally shift event lifetime with a "TTL from replay time."
- Do not trigger side effects like incrementing counters, deducting quotas, or sending emails per upsert.

### Search Also Needs Stable Identity

Hypothetical interface:

```java
public interface EventSearchProjection {

    // Upsert/replace by deterministic document ID, e.g., tenantId:eventId.
    void upsert(DeviceEvent event);
}
```

This is an **application interface**, not a built-in API of any specific search engine. Implementations must:

1. Write with a fixed ID.
2. Verify `tenantId/eventId` and indexing authorization.
3. Surface clear success/failure semantics per search client contract.
4. Account for index refresh: HTTP 200 on upsert **does not necessarily** mean search queries see the document immediately.
5. When versioned, handle late events so older versions never overwrite newer state.

### Sequential Execution Does Not Turn Three Stores into a Transaction

Source → timeline → search is merely a **recoverable workflow order**, not a three-way ACID transaction. If the final step fails, the consumer leaves the message unacked for retry or schedules a tracked reconciliation task.

## 11. Spring Kafka Consumer Example: Ack After Projections Complete

Using Spring Kafka with a **synchronous** listener and configured manual acknowledgment:

```java
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.kafka.support.Acknowledgment;
import org.springframework.stereotype.Component;

@Component
public final class DeviceEventConsumer {

    private final DeviceEventStore store;
    private final DeviceTimelineProjection timeline;
    private final EventSearchProjection search;

    public DeviceEventConsumer(
            DeviceEventStore store,
            DeviceTimelineProjection timeline,
            EventSearchProjection search) {
        this.store = store;
        this.timeline = timeline;
        this.search = search;
    }

    @KafkaListener(topics = "device-events", groupId = "event-projectors")
    public void consume(
            ConsumerRecord<String, DeviceEvent> record,
            Acknowledgment acknowledgment) {

        DeviceEvent event = record.value();

        // 1. Validate schema, identity, and tenant first
        //    using an application validator.

        store.ensureStored(event);
        timeline.upsert(event);
        search.upsert(event);

        // Ack only once all three steps have confirmed success.
        acknowledgment.acknowledge();
    }
}
```

Here `DeviceTimelineProjection` is an **application interface** analogous to `EventSearchProjection` backed by the CQL in Section 10. The consumer requires Spring Kafka dependencies, a `DeviceEvent` deserializer, listener container configuration, authentication, and schema validation.

### Conditions for This Ack Pattern to Work

- The container must properly enable **manual acknowledgment** (choose mode and offset commit policy per Spring Kafka version).
- Exceptions before ack must **propagate to an error handler** with configured retry/DLQ policies; never swallow errors and ack anyway.
- Offset commits/acks can fail or lag; **redelivery can still occur**.
- Search writes may succeed before changes become searchable (refresh delay).
- For slow processing, tune `max.poll.interval.ms`, concurrency, and batch/backpressure to avoid unintended consumer rebalances.
- Kafka partition/consumer ordering and Cassandra query semantics must be designed independently.

**Never assume Spring Kafka defaults to manual ack simply because the method accepts `Acknowledgment`.** Container settings must match, and integration tests should verify ack, exception, and restart behavior.

### Why Not Ack Immediately After the Cassandra Source Write?

If search fails:

```text
Cassandra source = OK
Timeline         = OK
Search           = FAILED
Ack              = NO
```

On redelivery, `ensureStored` recognizes the valid matching source, timeline upserts the same key, and search retries. If you acked right after the source write, you would need a **separate mechanism** to ensure search catches up; an individual message marked done will not automatically return.

### What If Search Keeps Failing?

Never let one message block a partition forever:

- Bounded retries with backoff and jitter.
- Retry topics/queues where appropriate.
- Route failed messages to a DLQ/quarantine with event ID and root cause.
- Maintain alerts, failure ownership, and a **post-fix replay workflow**.
- Preserve deduplication during replay.

**A DLQ is an incident-handling queue, not a trash can for silently discarding business data.**

## 12. Java Reactive Consumers: Never Call subscribe() and Ack Immediately

An application using `ReactiveCassandraRepository` may return `Mono<Void>` from its write pipeline. A classic mistake:

```java
// Anti-pattern: does not wait for writes to complete.
public void onEvent(DeviceEvent e, Acknowledgment ack) {
    processReactively(e).subscribe();
    ack.acknowledge(); // Can run before Cassandra/search finishes!
}
```

The detached subscription can fail after the listener acks; the broker no longer tracks it for redelivery.

Proper reactive **composition**:

```java
public Mono<Void> processReactively(DeviceEvent event) {
    return reactiveEventSource.ensureStored(event)
            .then(reactiveTimeline.upsert(event))
            .then(reactiveSearch.upsert(event));
}
```

These reactive gateways are **hypothetical application interfaces**. Integrating ack must follow the async/manual-ack API of your listener framework version and be tested thoroughly. If a listener is intentionally synchronous off the event loop, bridging with a **bounded deadline** can be practical, while never calling `block()` on a Reactor event-loop thread and never treating a timeout as a write rollback.

### Reactor Retries Can Re-Execute CQL

```java
// Risky without knowing per-step semantics:
return processReactively(event)
        .retryWhen(Retry.backoff(3, Duration.ofMillis(100)));
```

This retry can re-run **the entire workflow** after a failure. That is acceptable only when every step is idempotent or reconciled. If any step increments a Cassandra counter or charges a payment API, retries can duplicate side effects.

Therefore, apply **operation-specific retry policies** instead of one blanket `retryWhen` wrapping every step.

## 13. Option B: Cassandra-First and Outbox

When an API must persist an event durably **before** publishing to a broker, consider an **outbox**.

Concept:

```text
HTTP/API
   |
   v
Cassandra: persist record holding the intent/event to publish
   |
   v
Outbox relay: read records by bucket/shard/checkpoint
   |
   v
Broker publish with stable event ID
   |
   v
Downstream consumers
   |
   +--> search/cache/read models
```

### Caveat Before Calling It a "Transactional Outbox"

If a service executes:

```text
1. UPDATE business table
2. INSERT outbox table
```

that **is still a dual write** unless both steps fall inside a supported atomic boundary. Naming a table `outbox` does not eliminate the crash window between step 1 and step 2.

A cleaner design makes **the event/outbox record the authoritative request record**, persisted in **a single keyed mutation**; all other business state derives from that record. Then the API has a single **entry commit point** in Cassandra while downstream projections remain eventually consistent.

If you must update an existing business row and emit an outbox event simultaneously, design explicitly around Cassandra-supported atomicity boundaries and thoroughly test consistency, outbox discoverability, timeouts, isolation, and replay. Never treat a multi-partition logged batch as an RDBMS/2PC transaction with a broker.

### Bucketed Outbox Schema for Bounded Scanning

```sql
CREATE TABLE integration_events_by_bucket (
    tenant_id uuid,
    bucket_day date,
    shard_id int,
    enqueued_at timestamp,
    event_id uuid,
    aggregate_id uuid,
    event_type text,
    payload_json text,
    schema_version int,
    delivery_state text,
    published_at timestamp,
    PRIMARY KEY (
        (tenant_id, bucket_day, shard_id),
        enqueued_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    enqueued_at ASC,
    event_id ASC
);
```

Meaning:

- `tenant_id/bucket_day/shard_id` defines a partition the relay can scan within bounds.
- `enqueued_at/event_id` orders events chronologically within the partition.
- `delivery_state` is only a **regular column**, not a cluster-wide index for all PENDING rows.
- `event_id` is the stable identity of the event to publish.
- New records must retain sufficient payload and metadata for the relay to republish after restarts.

### Reading Along the Designed Query Path

```sql
SELECT enqueued_at, event_id, aggregate_id,
       event_type, payload_json, schema_version,
       delivery_state
FROM integration_events_by_bucket
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND bucket_day = '2026-11-25'
  AND shard_id = 3
  AND enqueued_at >= '2026-11-25T09:00:00Z'
LIMIT 200;
```

The relay scans **open buckets/shards**, using clustering ranges/paging/checkpoints and skipping already-acknowledged records in the application. Because `delivery_state` is not in the key or an index, queries like:

```sql
-- Not an efficient default outbox lookup path:
-- SELECT * FROM integration_events_by_bucket
-- WHERE delivery_state = 'PENDING';
```

cannot be treated as a "natural" way to fetch all pending items. At high volume, design a dedicated **state-keyed worklist**/checkpoint and reconcile worklist writes so events are never lost.

### Preventing Duplicates on API Retries

With a primary key containing `enqueued_at`, if a client retries and the server generates a brand-new `enqueued_at`, the same `eventId` produces **two rows with different keys**. Therefore producers must preserve **the exact full key**—including bucket, shard, timestamp, and event ID—or maintain an operation-ID lookup table to resolve the original key. Never claim "having `eventId` guarantees deduplication."

## 14. Outbox Relay: Publish Then Mark Still Allows Duplicates

A relay typically performs:

```text
1. Read event with delivery_state=PENDING.
2. Publish event to broker with same eventId.
3. Receive broker acknowledgment.
4. Mark delivery_state=PUBLISHED.
```

Marking state:

```sql
UPDATE integration_events_by_bucket
SET delivery_state = 'PUBLISHED',
    published_at = '2026-11-25T09:31:00Z'
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND bucket_day = '2026-11-25'
  AND shard_id = 3
  AND enqueued_at = '2026-11-25T09:30:00Z'
  AND event_id = 22222222-2222-4222-8222-222222222222
IF delivery_state = 'PENDING';
```

LWT here guards **the state transition inside Cassandra**, without pulling the broker publish into the same transaction.

If the relay crashes **after broker ack but before step 4**, the event remains PENDING and gets republished after restart.

**Sound design accepts duplicate publishing** and requires downstream consumers to enforce event ID deduplication and idempotency.

### Never Mark Before Publishing

If you do:

```text
1. Mark PUBLISHED
2. Publish message
```

a crash between steps 1 and 2 can cause the event to **never be sent**, if relays skip PUBLISHED rows. For at-least-once delivery, publish first and mark/ack afterward, paired with downstream deduplication.

### Multi-Instance Relays

Two relays can scan the same bucket and pick up the same event. Leases/claims via CAS and timeouts reduce duplication, yet still face:

- A relay crashes while holding a lease.
- Lease expires while publish is still in flight.
- Network timeouts leave publish/mark outcomes uncertain.
- Clock skew between two relays.

**Claims/leases do not replace idempotency.** Guaranteeing an event is never republished across all faults is extremely difficult; making downstream consumers handle duplicates safely is essential.

### Retention

Never TTL/delete unpublished outbox rows before ensuring a recovery path exists. Retention must account for at least:

1. Maximum broker outage duration.
2. Allowed replay/backfill window.
3. Time to resolve DLQ items.
4. Projection rebuild requirements.
5. Tombstone/compaction cost when large batches of outbox rows expire.

For long-term history, separate an archive/ledger with its own policy; never retain every pending/published record inside an unbounded hot partition.

## 15. Outbox Polling Is Not `SELECT WHERE status = PENDING`

A dedicated queue provides work distribution and acknowledgment tracking. Cassandra is a **query-key-optimized database**, not a message broker hiding behind a `delivery_state` column.

With `integration_events_by_bucket`, the relay must track:

- **Which buckets are open?** e.g., days that may still hold unconfirmed messages.
- **Which shards does this worker own?** Are leases/checkpoints safe?
- **Which clustering key has it reached?** Can any record be skipped on restart?
- **What about late arrivals?** How do we detect an older-timestamped message written into an already-scanned bucket?
- **What if the first 200 rows are all PUBLISHED?** Does the relay keep paging until it reaches PENDING rows behind them?

Never run `LIMIT 200` and conclude "no more work" simply because the first 200 rows are PUBLISHED. Without a status index, relays must scan bounded pages/partitions and filter status in application code—which gets increasingly expensive as completed rows pile up.

### Options Comparison

| Design | Advantage | Cost / Risk |
| --- | --- | --- |
| Scan open buckets in clustering order | Simple at low traffic and small buckets. | Expensive reads as completed rows accumulate; needs checkpoints and late-arrival handling. |
| Separate PENDING worklist | Avoids scanning completed rows. | Reintroduces consistency problem when writing both source and worklist. |
| Source events live directly in broker | Consumers leverage broker polling and offsets. | Depends on broker retention, availability, and replay support. |
| CDC on write source | Can reduce manual outbox polling. | Requires CDC connector/protocol, checkpoints, and explicit duplicate/error semantics. |

**Do not turn Cassandra into a job queue by adding a `status` column and `ALLOW FILTERING`.** When the core need is queueing, acking, and retrying jobs, a real broker is usually simpler.

## 16. Message Ordering: Send Order Is Not Always Apply Order

Suppose a device reports states:

```text
Device D:
  version=7 -> status=ONLINE
  version=8 -> status=MAINTENANCE
  version=9 -> status=OFFLINE
```

Due to retries, multiple partitions, or parallel consumers, the projection may receive:

```text
Receives version=9 first
Receives version=8 later
```

If the consumer updates state with an unconditional upsert:

```sql
UPDATE device_state_by_id
SET status = 'MAINTENANCE'
WHERE tenant_id = ...
  AND device_id = ...;
```

then the late version 8 update can **overwrite version 9's OFFLINE status**, depending on write timestamps/paths. Never assume "the message with the later `eventAt` always wins," because Cassandra resolves conflicts by write timestamp and replicas can receive writes out of order.

### What Can the Broker Layer Help With?

With Kafka, picking a **per-aggregate message key** (such as `tenantId:deviceId`) routes events for the same aggregate to one partition, giving **offset ordering**. However:

- There is no global order across partitions.
- Producers must preserve a stable key/partitioning contract.
- Retry topics or worker concurrency can reorder application processing.
- Consumers writing multiple sinks share no cross-sink transaction with offsets.
- Replaying historical data can still reintroduce older events.

**Broker ordering helps partially; it does not guarantee Cassandra/search automatically reject stale updates.**

## 17. Using Aggregate Version to Prevent Stale Overwrites

For **current-state tables** (as opposed to immutable event history), store a version:

```sql
CREATE TABLE device_state_by_id (
    tenant_id uuid,
    device_id uuid,
    status text,
    aggregate_version bigint,
    last_event_id uuid,
    PRIMARY KEY ((tenant_id, device_id))
);
```

If current version is 8 and the new event carries version 9, a conditional update looks like:

```sql
UPDATE device_state_by_id
SET status = 'OFFLINE',
    aggregate_version = 9,
    last_event_id = 99999999-9999-4999-8999-999999999999
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND device_id = 33333333-3333-4333-8333-333333333333
IF aggregate_version = 8;
```

Service rules:

1. Read current state and `aggregate_version`.
2. If `event.version` is **less than** `state.version`: stale event; do not update state.
3. If equal: compare event ID/hash to distinguish an idempotent duplicate from conflicting data.
4. If higher by one and the contract requires strict sequence: execute CAS with expected version.
5. If there is a **version gap**: wait/replay/reconcile rather than skipping mandatory transitions.
6. If CAS returns `applied=false`: reload and re-evaluate.
7. On timeout: **outcome unknown**; verify state/operation ID rather than assuming it did not apply.

### Row Initialization Needs Its Own Protocol

If state does not exist yet, do not blindly run an UPDATE assuming version 0. Use `INSERT ... IF NOT EXISTS` with initial state and inspect the result. When rows can be deleted and recreated, track a **generation ID** in case stale events from a prior generation arrive late.

### Only Trust Versions from an Authoritative Source

If multiple producer instances increment an in-memory counter independently, collisions and gaps occur easily. Versions must originate from a verifiable authority: aggregate owner, conditional CAS, key-ordered stream, or another source of truth.

### Cost

Running LWT/CAS on every event incurs consensus overhead and can create **hot partitions**. For telemetry requiring only immutable event history, LWT is usually **unnecessary** on every event row. Reserve strong conditionals for **state/invariants that truly need protection**.

## 18. Search Is an Eventually Consistent Projection

Suppose Cassandra already holds an event while search lags by 10 seconds. Two APIs return:

```text
GET /events/{eventId}
  -> Cassandra already has the record

GET /events/search?q=temperature
  -> Search has not indexed the event yet
```

This is **normal behavior in an asynchronous architecture**, not proof that Cassandra data is wrong.

### Clear API Contracts

| API | Backing Store | Expectation to Publish |
| --- | --- | --- |
| Lookup by event ID | Keyed Cassandra source | Reads source state at chosen consistency. |
| Timeline by device/day | Cassandra projection | May briefly omit events while projections catch up. |
| Full-text search | Search index | Eventually consistent with index/refresh delay. |
| Historical reports | Warehouse/lake | Follows published batch/stream watermarks. |

Never report "indexed and immediately searchable" solely because `search.upsert(...)` returned success if the engine has refresh/visibility lag.

### Index Rebuilds

A rebuild strategy requires:

1. Selecting the **source of truth** (e.g., `device_events_by_id` plus a valid scan/export path).
2. A way to traverse the source via token ranges/buckets or snapshot/CDC; a by-ID table does not efficiently support arbitrary per-tenant scans on its own.
3. Defining rebuild checkpoints/watermarks.
4. Indexing with **deterministic document IDs**.
5. Applying live events/versions arriving during rebuild so stale snapshots never overwrite newer data.
6. Comparing counts, checksums, or ID sets within measurable scopes.
7. Swapping index aliases after verification with a clear rollback plan.

**Never scan entire Cassandra tables repeatedly with unbounded `SELECT *` requests** just to recover search; at hundreds of millions of events, use distributed, throttled export/scanning.

## 19. Caching: Invalidation and Two-Stream Races

With Redis/cache, the common pattern is:

```text
Read:
  cache hit  -> return cached value
  cache miss -> read Cassandra -> populate cache -> return

Write:
  write Cassandra
  invalidate/update cache
```

Problem: **writing Cassandra and deleting cache** are not atomic.

### A Race That Serves Stale Data

```text
T1 Reader: cache miss
T2 Reader: reads Cassandra, gets status="DRAFT"
T3 Writer: Cassandra updates status="APPROVED"
T4 Writer: deletes cache key
T5 Reader: writes status="DRAFT" into cache

=> Cache can hold DRAFT even though Cassandra has APPROVED.
```

Mitigations depending on SLA:

- Short cache TTLs with explicit staleness policies.
- Cache values carrying `aggregateVersion` to prevent stale cache writes.
- Stream/CDC-driven invalidation paired with reconciliation.
- Bypass cache or verify source at boundaries for reads needing strong invariants.
- Avoid tenantless cache keys like `deviceId` when data spans multiple tenants.

### Cache Never Replaces the Source of Truth

If the cache is flushed, state must be **rebuildable from Cassandra or another authoritative store**. Never rely on `INCR` in cache periodically flushed to Cassandra for financial quotas without a protocol preventing lost updates.

### Stale Reads and Read-Your-Writes

In Cassandra, proper consistency levels and topology can provide read-your-writes under defined conditions; that **does not extend to cache or search**. A client that just wrote Cassandra can still hit stale cache unless the application explicitly designs read-your-writes paths.

## 20. Object Storage: Large Payloads and Pointers in Cassandra

For images, logs, files, or large payloads, avoid stuffing giant binaries into a Cassandra cell merely because entity mapping allows it.

One approach:

```text
Object storage:
  objects/tenant-1/event-123/blob.bin

Cassandra metadata:
  event_id
  object_key
  checksum
  content_type
  size_bytes
  status
```

Example metadata schema:

```sql
CREATE TABLE event_payload_refs_by_id (
    tenant_id uuid,
    event_id uuid,
    object_key text,
    sha256 text,
    content_type text,
    size_bytes bigint,
    transfer_state text,
    PRIMARY KEY ((tenant_id, event_id))
);
```

### Upload First, Write Cassandra Second

```text
PUT object -> success
INSERT Cassandra pointer -> failure

=> orphaned, unreferenced object
```

### Write Cassandra Pointer First, Upload Second

```text
INSERT Cassandra pointer -> success
PUT object -> failure

=> dangling pointer with no target object
```

Neither order guarantees a joint commit.

### A Recoverable Workflow

1. Derive a **deterministic** `eventId/objectKey` (from namespace and operation ID).
2. Write or record a `PENDING_UPLOAD` state per protocol.
3. Upload the object with checksum/ETag and explicit overwrite/idempotency rules.
4. Verify the object before transitioning state to `AVAILABLE`.
5. Serve files through the API only when both state and authorization are valid.
6. Run reconciliation jobs to clean up expired PENDING records and orphaned objects.
7. Align retention/deletion across both Cassandra metadata **and** object storage, including backups.

If using pre-signed URLs, enforce scope, short lifetimes, content types, size caps, and tenant permissions. Never log sensitive access URLs or secrets to brokers or audit logs.

**Cassandra metadata TTL does not automatically delete objects in another store.** When one expires while the other lingers, an explicit lifecycle process is required.

## 21. CDC: An Alternative to Manual Polling or Dual Writes

**Change Data Capture (CDC)** can stream Cassandra mutations downstream via a mechanism/connector suited to your deployment version.

```mermaid
flowchart LR
    A["App writes Cassandra"] --> B["Cassandra source"]
    B --> C["CDC mechanism / connector"]
    C --> D["Broker"]
    D --> E["Search / Warehouse / Cache"]
```

Appeal: the application avoids manually calling publish after every write. However, CDC **does not eliminate all risk**:

- The CDC mechanism/connector must be **supported and configured properly for your Cassandra version/distribution**.
- Connectors need checkpoints/offsets and safe restart behavior.
- Across disconnects or restarts, downstream systems can receive duplicates.
- Understand whether CDC emits **row mutations** or **business events**; a small UPDATE lacks full business context.
- Deletes, TTL expirations, batches, counters, and schema migrations have edge behaviors that must be tested explicitly.
- When bootstrapping historical data, snapshots and CDC streams need a clean **handoff point** to avoid gaps or duplicates.
- Retention and CDC log backlogs must be monitored so disks do not fill up or fall too far behind to catch up.

### CDC Does Not Automatically Produce Business Audit Events

A mutation showing "status changed to APPROVED" might not record who approved it, why, which request/operation ID ran, or which rules passed. If downstream needs that context, **persist business metadata in the source or event envelope first** rather than expecting a connector to infer it.

### When to Choose Which?

| Need | Option to Evaluate |
| --- | --- |
| Application already has explicit event envelopes | Broker-first or outbox often keeps business semantics clearer. |
| Syncing multiple existing tables to search | CDC can fit if the connector supports the needed mutations and schema. |
| Emitting domain events with actor/operation IDs | Explicit app-created events/outbox are usually clearer semantically. |
| Continuous snapshot + stream | Needs bootstrap/catch-up/checkpoint strategy whether using CDC or brokers. |

**Do not choose CDC merely to avoid writing publish code if nobody owns operating and monitoring the connector.**

## 22. Sagas and Multi-System Business Transactions

A reservation/payment workflow may need to:

```text
Order service (Cassandra)
   |
   +--> Reserve inventory
   +--> Capture payment
   +--> Schedule shipment
   +--> Notify customer
```

You cannot wrap all of those steps into a Cassandra LWT or `BATCH`. A **Saga** breaks the business flow into explicit states and intentional compensating actions.

Example state machine:

```text
REQUESTED
   |
   v
INVENTORY_RESERVED
   |
   v
PAYMENT_CAPTURED
   |
   v
CONFIRMED

If payment fails:
  INVENTORY_RESERVED -> RELEASE_REQUESTED -> FAILED
```

### Compensation Is Not Time Travel

"Releasing inventory" after a reservation was recorded is **a new business action**, not erasing history as if the hold never occurred. For irreversible actions (sent emails, shipped packages), define dedicated handling policies.

Each step should have:

- A stable operation ID / idempotency key.
- Appropriate `PENDING/IN_PROGRESS/SUCCEEDED/FAILED/UNKNOWN` state tracking.
- Deadlines and retry policies tailored to the side effect.
- Explicit outcome reporting; verify state before advancing.
- Compensating actions and reconciliation for partial failures.
- Audit trails with actor and correlation ID when required by the domain.

### Never Use Cassandra Counters for Strict Quotas

Counter increments/decrements do not support LWT or TTL and **are not idempotent**. Never rely on them as the sole guard for non-negative inventory or exact financial balances under retries.

When an invariant belongs to keyed state, consider **regular rows + version/LWT** or a more suitable coordinator/transaction store. Even with LWT, external payments still require dedicated workflows and idempotency.

## 23. Consistency, Multi-DC, and Replay

Cassandra provides replication/consistency for **Cassandra data**, whereas brokers, search engines, and caches each maintain their own consistency and replication models.

| Concern | What to Keep in Mind |
| --- | --- |
| `LOCAL_QUORUM` in Cassandra | Counts replica acks in the local DC; does not mean remote DCs observe updates immediately. |
| Broker producer ack | Confirms only per broker/producer contract; does not confirm downstream projections. |
| Consumer offset commit | Tracks consumption progress; forms no transaction with Cassandra/search. |
| Search index refresh | An accepted write may not be immediately searchable. |
| Redis/cache TTL | Cached entries can be stale even when Cassandra is newer. |
| LWT `SERIAL/LOCAL_SERIAL` | Guards conditional operations within configured scope; excludes external systems. |
| Replay | Replays old events and can overwrite newer state without versioning/idempotency. |

### Distinguish Three Timestamps

An event can carry:

```text
eventAt       : when the device recorded the event
receivedAt    : when ingress accepted it
projectedAt   : when the consumer updated the projection
```

Cassandra also exposes `WRITETIME(column)` (microseconds) on eligible regular cells; this **is not `eventAt`** and carries no actor or operation ID.

Never decide "which event wins" solely from unchecked wall-clock timestamps. Distributed clients/timezones suffer clock skew; late arrivals must still obey versioning and business ordering.

### Cross-Region Lag

If a broker runs primarily in region A while Cassandra replicates across multiple DCs:

- Consumers in region A write at `LOCAL_QUORUM`.
- Queries in region B may temporarily miss projections.
- Search engines in B have their own refresh/replication lag.

API design must state **how much eventual consistency is acceptable**; "write succeeded" in one store does not imply every region and every store is already synchronized.

## 24. Retries Matched to Failure and Operation Semantics

No single `retryWhen` or retry policy works safely across an entire pipeline.

### Classification Table

| Scenario | Assessment | Preferred Action |
| --- | --- | --- |
| Keyed Cassandra read timeout | Likely transient, no write side effects. | Bounded retry if deadline and load permit. |
| Source `INSERT IF NOT EXISTS` returns `[applied]=false` | **Confirmed** duplicate/conflict. | Read and compare hash; continue projections if valid. |
| Source LWT timeout | Outcome unknown. | Verify with the same event ID; never mint a new ID. |
| Search upsert timeout | May have indexed with lost response. | Retry **with same document ID/payload/version** after idempotency review. |
| Broker publish timeout | Broker may have accepted message. | Check producer semantics; allow duplicate publish with stable event ID. |
| Counter increment timeout | Non-idempotent; may have incremented. | Never retry blindly; use ledger/reconciliation when accuracy matters. |
| LWT guard failed | Not a network error. | Re-read, re-evaluate rules, bounded CAS retry if still valid. |
| Invalid payload schema/version | Deterministic error for this message. | Quarantine/DLQ, fix producer/consumer/schema; never retry infinitely. |
| Authentication/authorization error | Likely config/permission fault. | Block and alert; do not assume transient. |
| Search cluster overloaded | Potentially recoverable. | Backoff, concurrency caps, rate limits/circuit breakers. |
| Tenant sends duplicate event ID with different payload | Identity contract violation. | Reject/quarantine; never overwrite source record. |

### Backoff and Jitter Do Not Fix Logic Bugs

Illustrative policy:

```text
max attempts = 4
initial backoff = 100ms
max backoff = 2s
jitter = random 0..50%
overall processing deadline = per SLA
```

These are **examples only**, not universal settings. In practice:

- Retry budgets must account for all layers: producer, consumer, SDK, driver, and proxies.
- Never let one bad message stall a consumer partition indefinitely.
- Never retry mapping exceptions with backoff hoping the schema fixes itself.
- Never silently drop consistency levels during Cassandra outages if that violates data guarantees.
- For unknown-outcome writes, retries belong inside an **idempotent protocol**, not merely catching exception class names.

### Limit Speculative Execution

Some clients/drivers support speculative execution or automatic retries. Configure them strictly according to **statement idempotence**. Counter increments, side-effecting steps, and certain conditional workflows are not automatically safe merely because a CQL statement is short.

## 25. DLQs, Poison Messages, and Reprocessing Workflows

A **poison message** is a message a consumer repeatedly fails to process due to an unresolved data, config, or rule error.

Example:

```text
eventType = TEMPERATURE_ALERT
schemaVersion = 999
consumer supports only versions 1..3
```

Retrying this message endlessly on the same partition blocks valid events behind it.

### What a DLQ/Quarantine Record Should Capture

- Event ID, tenant/aggregate ID, and schema version (access-restricted).
- Message envelope or pointer to securely stored payload.
- Normalized error details, attempt count, and timestamp.
- Topic/partition/offset or broker-specific delivery metadata.
- Correlation ID / trace ID for end-to-end investigation.
- Resolution state: new, investigating, fixed, replayed, or intentionally rejected.

### Never Ack Before Safely Persisting to DLQ

When a consumer cannot process a message and wants to "move to DLQ and advance":

```text
1. Write/publish to DLQ with confirmed outcome or
   a sufficiently recoverable protocol.
2. Record state per policy.
3. Only then commit/ack the original message offset.
```

Acking the original message first and failing the DLQ write can **drop the event from tracked processing**.

Even when DLQ publishing succeeds, a lost response can cause the same poison message to appear multiple times in the DLQ. Use **event ID and attempt identity** to deduplicate rather than assuming each failure creates one unique DLQ record.

### Replays Must Use Corrected Data/Code

After adding `schemaVersion=999` support or fixing bad data:

1. Fix the root cause rather than merely clearing exceptions.
2. Ensure replays preserve the original `eventId` and message identity.
3. Check whether the source record already exists and whether hashes/payloads conflict.
4. Replay into the **idempotent** consumer pipeline.
5. Verify Cassandra source, projections, and search converge.
6. Mark resolved with complete operational records.

**A DLQ is not infinite permanent storage.** Retention and access controls must cover investigation and promised replay windows.

## 26. Reconciliation: Detecting and Fixing State Drift

Even an idempotently designed pipeline can suffer from:

- An operator accidentally deleting an index.
- A consumer bug silently dropping one event type.
- A DLQ left unprocessed for days.
- Partial timeline data loss after a bad deployment.
- Search mapping changes without a rebuild.
- Stale cache entries from invalidation races.

Hence, **reconciliation** outside the main hot path is essential.

### Authoritative Verification Source

In this lesson's example:

```text
device_events_by_id         = accepted event source
device_events_by_device_day = projection
search index                = projection
```

A windowed verification job can:

1. Read event IDs from a **designed scan path, bucket, or source export**.
2. Verify presence in the timeline by device/day keys.
3. Verify search documents by deterministic ID or bulk reconciliation APIs.
4. Compare required hashes/versions.
5. Idempotently upsert missing or stale projections.
6. Emit mismatch metrics and alert when thresholds are exceeded.

**Never run full-table `count()` or large `ALLOW FILTERING` queries as a routine production reconciliation job.** Design a bounded scan source such as time-bucketed event ledgers, token-range exports, snapshots, or streams.

### Do Not Compare Counts Alone

```text
Cassandra has 100 events
Search has 100 documents
```

does not prove they contain the same 100 events: one document could be missing while another is duplicated. For critical data, compare **identities, checksums/versions, and tenant scopes**, not just counts.

### Reconciliation Itself Can Fail

Jobs need:

- Checkpoints.
- Restart resumability.
- QPS and concurrency caps.
- Per-operation retry policies.
- Progress/backlog metrics.
- Guards preventing older snapshots from overwriting newer live state.

## 27. Schema Evolution and Message Contract Versioning

Producers and consumers are often deployed independently. If a producer adds fields or changes data semantics:

```json
{
  "eventId": "22222222-2222-4222-8222-222222222222",
  "schemaVersion": 2,
  "eventType": "TEMPERATURE_ALERT",
  "temperatureC": 42.7,
  "sensorZone": "ROOM_A"
}
```

older consumers might not recognize `sensorZone`.

### Compatibility Strategies

- **Adding optional fields** is far safer to roll out than removing or redefining existing fields.
- Never change `Celsius` to `Fahrenheit` while keeping the same field name and version.
- Maintain a schema registry, version contract, or explicit compatibility docs.
- When a new field is mandatory, deploy compatible consumers first or follow a controlled upgrade sequence.
- Never reuse an `eventId` with conflicting content to "patch a schema bug" while bypassing immutability.
- To amend an older event, emit a **correction event** with its own identity referencing the original, or follow an explicit audited correction process.

### Database Migrations and Consumer Rollouts

For example, when adding a column to Cassandra:

1. Apply schema migration and verify **schema agreement**.
2. Keep older consumers running cleanly against the updated schema.
3. Enable producers to emit the new envelope.
4. Have new consumers handle both old and new versions during the transition window.
5. Run reconciliation/backfill if needed.

Never assume deploying a new app binary makes every replica immediately aware of schema changes or clears all older in-flight messages.

### Hashing, Serialization, and Versions

If payload hashes depend on wire representation, changing serialization can produce different hashes for the same event. In the dedup contract, specify:

- Which fields enter the hash.
- Encoding, numeric formatting, and key ordering.
- Whether `schemaVersion` is hashed.
- Canonicalization steps prior to comparison.
- Behavior on missing or duplicate fields.

This belongs to the **event identity contract**, not merely a JSON library detail.

## 28. Partitioning, Batching, and Load Limits During Integration

Cassandra scales smoothly when workloads distribute evenly and queries supply partition keys. Integrating with brokers can **concentrate load onto hot keys**:

```text
1 million events/sec system-wide
  does not mean 1 million distinct partitions

If 80% of events come from one large device/tenant:
  one partition/time bucket can become a hotspot
```

### What to Measure

| Factor | Question |
| --- | --- |
| Partition key | Does data distribute evenly across the token ring? |
| Bucket size | How many rows and tombstones accumulate per device/day? |
| Broker partition key | Are all events accidentally funneling into one broker partition? |
| Consumer concurrency | Are too many concurrent writes hitting the same Cassandra partition? |
| LWT | Is `IF NOT EXISTS` on every event driving Paxos costs too high? |
| TTL | Does expiring data cause excessive tombstones or read amplification? |
| Payload size | Are huge binaries or JSON blobs written on every event? |
| Search bulk throughput | Are batch sizes and refresh intervals tuned appropriately? |
| Backpressure | When Cassandra slows down, do consumers reduce demand or pause? |

### Batches Are Not a General Throughput Trick

Cassandra `BATCH` primarily groups Cassandra mutations semantically; large multi-partition batches create coordinator bottlenecks without reducing actual network I/O.

Avoid:

```sql
-- Bad idea: stuffing thousands of cross-partition events
-- into one giant BATCH just to go "faster."
-- BEGIN BATCH
--   INSERT INTO ...;
--   INSERT INTO ...;
--   ...
-- APPLY BATCH;
```

For throughput, favor prepared statements, controlled consumer/network batching, well-tuned async concurrency, and write/read-aligned schemas. Search and object stores also need their own batch caps and deadlines.

### Consumer Backpressure

When Cassandra is overloaded:

- Reduce in-flight requests.
- Throttle/pause consumers using the framework's API.
- Honor deadlines and retry budgets.
- Monitor growing consumer lag.
- Never ack unprocessed messages just to drain the queue.
- Never let one noisy tenant starve processing capacity for other tenants.

**Increasing concurrency indefinitely does not fix a slow cluster**; it amplifies timeouts and redeliveries.

## 29. End-to-End Security and Privacy Across Systems

A single event can touch:

```text
Broker topic
Cassandra event source
Cassandra projection
Search index
Redis cache
DLQ / retry topic
Logs, traces
Backups / object storage
```

Security and retention policies must therefore span **the entire journey**, not just Cassandra tables.

### Practical Requirements

1. **Tenant isolation:** include tenant in keys/queries and enforce authorization in both consumers and read APIs.
2. **Credential separation:** grant Cassandra, search, and broker accounts only required privileges.
3. **Encryption:** apply TLS, encryption at rest, and key management aligned with sensitivity.
4. **Payload minimization:** avoid putting unnecessary sensitive fields into topics or search indexes.
5. **Log hygiene:** log event/correlation IDs safely; keep raw PII and tokens out of logs.
6. **DLQ access control:** failed messages often hold raw payloads; never treat DLQs like public logs.
7. **Retention:** Cassandra TTL does not purge copies in brokers, search, caches, archives, or backups.
8. **Deletion workflows:** on deletion requests, identify every copy and derivative to delete or retain per regulations.
9. **Schema validation:** never blindly trust broker payloads; consumers still validate content and origin.
10. **Idempotency key privacy:** event, actor, and tenant IDs can leak activity metadata; restrict exposure.

### A "DELETE" Does Not Propagate Automatically

```sql
DELETE FROM device_events_by_id
WHERE tenant_id = ...
  AND event_id = ...;
```

Deleting from Cassandra **does not automatically** remove search documents, Redis cache entries, object payloads, or archived broker messages. Requested deletions need an explicit, idempotent, reconcilable **deletion event/workflow** plus replay guards so old replays never resurrect deleted records.

### Tombstones and Replay Zombies

In Cassandra, tombstones represent deletes across replicas; `gc_grace_seconds`, repair, and compaction govern operations. There are also **application-level "zombies"**: older broker messages or search rebuilds resurrecting data after a deletion workflow completed.

Maintain **deletion markers, generations, or version policies** plus replay rules to decide whether an entity may be rebuilt, rather than relying solely on the absence of a source row.

## 30. End-to-End Pipeline Observability

An ingestion request might return quickly while search lags by 20 minutes. Monitoring only HTTP 2xx or Cassandra write latency hides delayed data.

### Minimum Metric Set

| Metric | Meaning |
| --- | --- |
| Producer publish success/failure | Are producers successfully reaching the broker? |
| Consumer lag/backlog | Lag per consumer group, partition, and tenant. |
| End-to-end event latency | `projectedAt - receivedAt` or appropriate watermarks. |
| Cassandra write latency p50/p95/p99 | Source and projection write costs. |
| LWT `applied=false` ratio | Valid duplicates, conflicts, or producer ID bugs. |
| Search upsert/refresh lag | Delay before events become searchable. |
| Retry attempts by reason | Which transient errors occur; any retry storms? |
| DLQ depth / oldest age | Poison messages and unresolved backlog. |
| Reconciliation mismatches | Which projections diverge from the source. |
| Unknown-outcome operations | Timed-out writes/publishes awaiting reconciliation. |
| Hot partitions/shards | Keys throttling Cassandra or the broker. |
| Orphan/pending object counts | Uploads lacking verified metadata. |
| Security/authz failures | Cross-tenant attempts or invalid permissions. |

### Tracing by Event ID

```text
eventId=E123
tenantId=T7
traceId=R91

ingress.accepted       09:30:00.100
broker.published       09:30:00.140
consumer.attempt=1     09:30:00.180
cassandra.source       OK
cassandra.timeline     OK
search.index           TIMEOUT

consumer.attempt=2     09:30:01.500
cassandra.source       DUPLICATE_MATCH
cassandra.timeline     OK
search.index           OK
broker.ack             OK
```

This is an illustrative trace, not production data. In production, keep sensitive payloads out of logs and use correlation IDs plus sampling to control volume.

### Impact-Based Alerting

Alert not only when a node dies, but when:

- Events exceed committed processing deadlines.
- DLQ message age crosses thresholds.
- Projection mismatches persist.
- Unknown-outcome writes remain unresolved.
- Search refresh lag breaches API SLAs.
- Reconciliation backlogs climb steadily.

**Operational success means guaranteeing convergence and recovery, not merely getting individual CQL calls to succeed.**

## 31. Integration Testing and Fault Injection

Unit testing mappers and hashes is necessary, yet the scariest failures occur **between systems**. Run integration tests with Cassandra, a broker, and a search client/test double capable of controlled fault injection.

### Test Matrix

| Scenario | Expected Verification |
| --- | --- |
| Single valid event | Source, timeline, and search share identical identity/content; acked last. |
| Duplicate event delivery | No duplicate source or search document; timeline avoids extra rows. |
| Duplicate event ID with different payload | Rejected/quarantined; immutable source untouched. |
| Crash after Cassandra source | Redelivery completes timeline/search instead of skipping because source exists. |
| Crash after Cassandra timeline | Redelivery safely upserts timeline and completes search. |
| Crash after search before ack | Broker redelivers; idempotent sinks keep final state accurate. |
| Broker accepted publish, producer timed out | Potential duplicate; consumer deduplicates via event ID. |
| Repeated search timeouts | Backoff/DLQ/reconciliation per policy; never ack early and lose events. |
| Unsupported schema version | Cleanly quarantined; never infinitely retried blocking the partition. |
| Event v9 arrives before v8 | State projection is not overwritten by stale v8. |
| Event v8 missing when v9 arrives | If strict sequence is required, gap is detected and handled. |
| Replay after retention/dedup TTL expires | Does not resurrect invalid state or duplicate one intent. |
| Outbox relay crashes after publish | May republish; downstream stays accurate. |
| Multiple outbox publisher instances | Leases/claims drop zero events and idempotency holds. |
| Cache invalidation race | API honors staleness policy; data reconverges. |
| Object PUT succeeds, Cassandra metadata fails | Orphan detected and cleaned up or reconciled. |
| Delete data then replay old event | Deletion policy blocks unauthorized resurrection. |
| Multi-DC network partition | Consistency/routing follows contract without assuming global local quorum. |

### Typical Redelivery Test

```text
Given:
  event E has no source record yet

Attempt 1:
  write Cassandra source -> OK
  write Cassandra timeline -> OK
  search.upsert(E) -> throws error
  broker offset not acked

Attempt 2:
  Cassandra source IF NOT EXISTS -> applied=false
  read hash -> matches
  write timeline same key -> OK
  search.upsert same document ID -> OK
  broker ack -> OK

Then:
  source has exactly one event ID E
  timeline has one row for that event key
  search has one document with ID E
  no extra non-idempotent side effects emitted
```

### Testing Timeouts After an Operation Already Succeeded

Mocks that fail **before doing work** miss the hardest failure mode. Use fault injection to:

1. Let the target store finish writing.
2. Drop the response back to the client.
3. Force the application through unknown-outcome handling.
4. Observe retries/replays with the same event ID.
5. Verify source and projections eventually converge.

With LWT, timeouts do not equate to `applied=false`; with counter increments, retries can over-count. Tests must preserve **the true semantics of each write type**.

### Performance and Retention Testing

Beyond functionality, measure:

- Consumer lag when Cassandra slows down.
- p99 latency under large partitions, tombstones, and high retry rates.
- Source LWT cost at production-like QPS.
- Search/object-store fan-out under concurrency.
- Outbox relay scan efficiency across many PUBLISHED rows.
- GC/compaction/repair behavior under heavy TTL churn.
- Large historical rebuilds without overloading production clusters.

Never run fault injection or experimental deletes/migrations on production data.

## 32. Choosing an Architecture by Requirements

| Core Requirement | Pattern to Evaluate | Must Explicitly Clarify |
| --- | --- | --- |
| High-throughput event ingestion, async downstream | Broker-first, Cassandra event source + projections. | Retention, acks, idempotency, lag. |
| API must persist event in Cassandra before publishing | Cassandra-first with event/outbox as entry source. | Single-mutation commit boundary, relay/query buckets, duplicate publishes. |
| Sync existing Cassandra tables to search | CDC or rebuild/catch-up pipeline. | Connector support/version, checkpoints, snapshot gaps. |
| Multi-criteria search dashboard | Search projection from event source. | Refresh lag, rebuilds, tenant permissions. |
| Cache to reduce latency | Cache-aside / event-driven invalidation. | Staleness, races, TTL, read-your-writes. |
| Large files/payloads | Object store + Cassandra metadata. | Orphans/dangling pointers, checksums, retention. |
| Multi-service reservations/payments | Saga/workflow with idempotency and compensation. | No shared rollback, unknown outcomes, auditing. |
| Strict quotas | Regular state + LWT or dedicated coordinator. | Versioning, contention, timeouts, all writers. |

### Decision Checklist

1. Is the **source of truth** Cassandra, the broker, or another event ledger?
2. Is the API contract strictly synchronous or does it accept `202 Accepted/PENDING`?
3. Which ID stays immutable across retries, and is it scoped by tenant?
4. When one step succeeds and the next fails, how does the system resume?
5. Is the consumer idempotent across Cassandra, search, and side effects?
6. Can you detect **conflicting** duplicate payloads rather than blindly skipping matching keys?
7. Do you need per-aggregate ordering and a trusted version source?
8. Are TTLs/retentions across source, broker, DLQ, cache, and archives compatible with replay?
9. Which query path or export powers source/projection rebuilds?
10. Have multi-DC consistency and topology been tested alongside the broker and search?
11. Does observability track lag, mismatches, unknown outcomes, and DLQ age?
12. Do integration tests inject crashes before and after **every** side effect?

## 33. Practice Exercises

**Question 1 — Dual Write.** An API writes to Cassandra successfully and crashes before publishing a message. Why doesn't raising Cassandra consistency to QUORUM fix this?

**Hint:** QUORUM only governs replica acks inside Cassandra. It never enrolls the broker in a shared transaction; you need a relayable outbox/source event or equivalent workflow.

**Question 2 — Redelivery.** A consumer receives event E for the first time, writes the source, and search fails. On retry, the source LWT returns `[applied]=false`. Should it ack immediately?

**Hint:** No. Verify the matching duplicate record and **continue ensuring missing projections are updated**.

**Question 3 — Consumer Ack.** Why is acking a broker right after calling `subscribe()` on a `Mono` dangerous?

**Hint:** The write may still be running or fail after acking; the message is no longer tracked for retry per contract. Compose and await completion via appropriate listener APIs.

**Question 4 — Outbox.** A relay publishes an event successfully then loses connectivity before marking PUBLISHED. On restart, could it publish again?

**Hint:** Yes. The broker is not part of the Cassandra update; downstream must deduplicate and remain idempotent.

**Question 5 — TTL.** Source events have a 7-day TTL while the broker retains messages for 30 days. When replaying an event on day 20, what risk occurs?

**Hint:** The dedup record may have expired, making the old event look brand new. Align retention/dedup horizons or enforce separate replay policies.

**Question 6 — Ordering.** Search state is at version 9 when the consumer receives a late event for version 8. Should it upsert using the current timestamp?

**Hint:** No, as that could overwrite newer state. Use version guards or appropriate index versioning strategies.

**Question 7 — Cassandra Query Design.** You need all outbox rows with `delivery_state='PENDING'`, yet that column is neither in the key nor indexed. Should you use cluster-wide `ALLOW FILTERING` as the default polling query?

**Hint:** No. Design buckets/shards, checkpoints/worklists, or consider broker/CDC alternatives.

**Question 8 — Search.** Cassandra holds an event, yet search does not find it. Can we conclude the event was never stored?

**Hint:** No. Search is an eventually consistent projection; check the event source by ID, plus lag and reconciliation metrics.

**Question 9 — Cache.** A writer deletes cache after writing Cassandra; can a reader concurrently reading stale data repopulate the cache afterward?

**Hint:** Yes. That is an invalidation race; use short TTLs, versioning, or suitable anti-staleness strategies.

**Question 10 — Object Storage.** Object upload succeeds, then inserting Cassandra metadata fails. Is there automatic rollback?

**Hint:** No. You need orphan detection, cleanup/retry, and deterministic object keys.

**Question 11 — Transactions.** Kafka transactions are enabled. Can we conclude Kafka, Cassandra, and search commit together?

**Hint:** No. Kafka's transaction boundary does not span Cassandra or search.

**Question 12 — Exactly-Once.** A consumer receives a message once in a happy-path test. Does that prove an exactly-once effect?

**Hint:** No. You must test crashes, redeliveries, post-write timeouts, duplicates, and partial failures.

**Question 13 — DLQ.** A malformed-schema message retries endlessly, blocking thousands of valid messages. What should be done?

**Hint:** Classify permanent errors, route to a monitored quarantine/DLQ, and replay after fixing—never ack and silently discard.

**Question 14 — Multi-Tenant.** Search document IDs use only `eventId`, while event IDs are unique only within a tenant. What is the risk?

**Hint:** Documents across two tenants can collide. Use tenant-scoped identities and enforce index/search authorization.

**Question 15 — Reconciliation.** Both Cassandra and search report 100 records. Is that enough to guarantee full synchronization?

**Hint:** No. Compare identities/hashes/versions; two sets of equal size can still contain different items.

## Summary

**Coordinating Cassandra with queues or other storage systems is a distributed protocol design problem, not just calling another API after `repository.save()`.** Cassandra, brokers, search engines, caches, and object stores each have separate acknowledgment boundaries, consistency models, retry behaviors, and retention rules. Never treat `BATCH`, LWT, or broker transactions as a shared cross-system ACID transaction.

The two dominant architectures are **broker-first** (consumers write the event source and projections, then ack) and **Cassandra-first/outbox** (persist an authoritative event/intent, and relays publish to the broker). Both must embrace crashes, redeliveries, and **indeterminate outcomes after timeouts**. Convergence requires **stable event IDs, duplicate verification, idempotent projections, ordering/version policies, bounded retries, DLQs, and reconciliation**—never treating `[applied]=false` on the source as proof that every downstream store finished.

In the `SPRING_DATA_CASSANDRA` module, keep designs **query-driven in Cassandra**: complete partition keys, sensible buckets/shards, minimal scans, and LWT only where needed; use repositories/`CassandraTemplate` for entity mapping and prepared CQL/`CqlSession` when explicit `IF`/result/consistency control is required. Pair that with lag monitoring, step-by-step crash tests, tenant security, aligned TTL/retention, and rebuild procedures so multiple systems serve one product reliably and recover cleanly when any component fails.
