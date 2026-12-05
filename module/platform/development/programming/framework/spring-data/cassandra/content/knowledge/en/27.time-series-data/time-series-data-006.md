# Late Events, Re-Delivered Data, and Duplicate Detection

In *time-series* systems, devices, applications, and message brokers often do not deliver data in the exact order events occurred. A sensor may lose connectivity and resend yesterday's readings; a broker may replay the same message after a consumer restarts; two sources might even send **the same event ID with different payloads**. If the application stores that data in Apache Cassandra relying solely on request arrival time, the history table, latest-state table, and summary metrics quickly contradict one another.

This lesson belongs to the **Time-Series Data** chapter of the **`SPRING_DATA_CASSANDRA`** module. The module teaches accessing Cassandra via entity mapping, Repositories, `CassandraTemplate`, and CQL; designing query-driven tables, partition keys, consistency, paging, and performance suited to distributed data systems. Its direct focus is **late events, re-delivered data, and duplicate detection**: how to model keys, choose ingestion policies, control conditional operations, and repair read models affected by late events.

**After this lesson, you can:**

1. Distinguish **event time**, **ingestion time**, **processing time**, **Cassandra write timestamp**, and **watermarks**.
2. Design time-based partition keys so late-arriving events still land in their original bucket.
3. Understand **late arrival**, **out-of-order**, **re-delivery**, **duplicate**, and **correction** cases.
4. Use stable event IDs, payload fingerprints/hashes, and `INSERT ... IF NOT EXISTS` to detect duplicates within an appropriate scope.
5. Know why deduplicating in one table and writing a projection in another **is not an atomic transaction**.
6. Handle retries/timeouts, retention/TTL, event ordering, aggregates, and “latest state” tables.
7. Write CQL and Java Driver/Spring Data Cassandra examples, test concurrency, and build pipeline metrics.

## 1. Context: A Sensor Resends Data After Disconnecting

Suppose a room-temperature monitoring system receives data from many devices. Each event looks like:

```json
{
  "tenantId": "5e039fd0-19a2-4be5-a60c-d104b6fae7c1",
  "sensorId": "room-42",
  "eventId": "ed378e0e-b310-4ae6-b522-bf5f01f589b4",
  "eventTime": "2026-11-24T23:59:58Z",
  "sequence": 8120,
  "temperatureC": 24.6
}
```

The device loses network connectivity at 23:59:59 and only manages to transmit the event at 00:10 the next day. Meanwhile, events from 00:00:01 and 00:00:02 have already been ingested by the application.

If the server computes the bucket from **data receive date** (`2026-11-25`), the `2026-11-24T23:59:58Z` event gets stored under the wrong day. If the `latest_temperature` table accepts normal updates in processing order, the older late event can **overwrite the newer temperature**. If the broker replays the same event after a timeout, the “daily sample count” counter can be incremented a second time.

Three independent anomalies:

| Issue | Symptom | Must Be Handled By |
| --- | --- | --- |
| **Late event** | Yesterday's sample arrives today | Event-time bucketing, lateness/retention policies |
| **Out-of-order event** | Older sample is processed after newer sample | Source ordering/version and conditional latest updates |
| **Duplicate/re-delivery** | Same sample traverses pipeline multiple times | Stable event ID, idempotency/dedup |

A system can experience all three simultaneously. Never treat them as a single bug solvable by raising consistency to `LOCAL_QUORUM`.

## 2. Five Time Concepts to Separate

| Concept | Definition | Example |
| --- | --- | --- |
| **Event time** | When the event actually occurred at the data source | `2026-11-24T23:59:58Z` |
| **Ingestion time** | When the ingress/gateway recorded the event arriving | `2026-11-25T00:10:00Z` |
| **Processing time** | When a consumer starts/finishes processing work | `2026-11-25T00:10:03Z` |
| **Cassandra write timestamp** | Mutation/cell timestamp metadata for version reconciliation | Microseconds per CQL/driver rules |
| **Watermark** | Event-time progress threshold estimated/chosen by the pipeline | `event time <= 23:58` treated as mature enough to close a window, per policy |

**Event time is not write timestamp.** A CQL `event_time timestamp` column is **row data**; Cassandra does not automatically use this value to decide which mutation wins in `latest_temperature`.

**Ingestion time is not the “true date” of historical data.** It is useful for measuring lag, auditing, and ingestion-layer retention, yet if an API asks for “temperatures on Nov 24”, bucketing by receive time produces wrong results.

### One Row Can Carry Multiple Timestamps

```text
event_time   = 2026-11-24 23:59:58 UTC
ingested_at  = 2026-11-25 00:10:00 UTC
processed_at = 2026-11-25 00:10:03 UTC
write_time   = Cassandra metadata, not event_time
```

Name fields clearly and document timezones/units; never use a single field called `timestamp` for every meaning.

## 3. Late, Out-of-Order, Duplicate, and Correction Differ

**Late arrival** is an event arriving past the normal waiting threshold; the event can still be completely valid and unique.

**Out-of-order** means processing order differs from source order. For instance, sequence `12` arrives before `11`. An event can be out-of-order without exceeding the policy's late threshold.

**Re-delivery/replay** is the same event being sent again, typically due to retries, reconnects, consumer restarts, or broker rebalancing.

**Duplicate** means two records represent **the same business intent/event**; requires an explicit identification rule, commonly `(tenantId, sourceId, eventId)`.

**Correction** is new information intentionally amending a past event. It may carry a **new event ID**, `correctsEventId`, and a version, or use a dedicated revision mechanism. Never automatically drop a correction as a duplicate.

| Case | Event ID | Event Time | Handling |
| --- | --- | --- | --- |
| New event | New | May be in the past | Store in event bucket if policy permits |
| Retry of same event | **Same** | Same | Deduplicate; do not add to aggregates twice |
| Retry with different payload | Same | May differ | Flag conflict/corrupt source or resolve via revision contract |
| Out-of-order event | Different | Older than already-received event | Append to history; do not blindly overwrite latest |
| Valid correction | ID/version per contract | May point to old event | Dedicated projection amendment/recomputation flow |

### Sequence Example

```mermaid
sequenceDiagram
    participant S as Sensor
    participant Q as Broker
    participant I as Ingestion
    participant C as Cassandra
    S->>Q: E100, eventTime=10:00:00
    S->>Q: E102, eventTime=10:00:02
    Q->>I: E102 arrives first
    I->>C: Save E102
    Q->>I: E100 arrives late
    I->>C: Save E100 in original event bucket
    Q->>I: E100 replayed
    I->>C: Check event ID, avoid duplicate processing
    Note over C: History, latest state, and aggregates follow separate rules
```

## 4. Start from Queries, Not from Timestamps

A sound time-series model starts by knowing how the system will read:

1. “Give me the samples for **sensor S** on **day D**, newest first.”
2. “Give me samples for sensor S from **10:00 to 10:15**.”
3. “Give me the **latest accepted sample** for sensor S.”
4. “Has event ID E already been recorded?”
5. “What is the total valid sample count in a 5-minute window?”

These are **five distinct query paths/conditions**. Never cram everything into one table and lean on `ALLOW FILTERING`.

| Need | Suggested Table/Flow |
| --- | --- |
| Time-range reads | `sensor_events_by_day` (by sensor, bucket, clustered by time) |
| Event ID check | `sensor_events_by_id` (keyed by stable ID, optionally using LWT) |
| Current state | `latest_sensor_state` (updated with controlled ordering/version) |
| Window totals | `sensor_window_summaries` or replayable streaming aggregates |

These tables serve different purposes. **Writing them does not magically become a multi-table transaction just because they are invoked from the same service.**

## 5. CQL Schema for Daily History

A baseline design:

```sql
CREATE TABLE IF NOT EXISTS sensor_events_by_day (
    tenant_id uuid,
    sensor_id text,
    event_day date,
    event_time timestamp,
    event_id uuid,
    source_sequence bigint,
    temperature_c double,
    ingested_at timestamp,
    PRIMARY KEY (
        (tenant_id, sensor_id, event_day),
        event_time,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    event_time DESC,
    event_id ASC
);
```

**Key breakdown:**

- `(tenant_id, sensor_id, event_day)` is the **composite partition key**.
- `event_time` is the first clustering column, ordered **descending** to support fetching recent samples within the day.
- `event_id` is an additional clustering column so two events sharing the exact `event_time` stay **two distinct rows**.
- `source_sequence` is a regular column carrying device ordering info; **it does not participate in conflict resolution automatically**.
- `ingested_at` lets you measure arrival lag, **without controlling row placement in clustering order**.

### Why Not Use Only `event_time` as the Clustering Key?

CQL `timestamp` stores/displays at **millisecond** precision. Two events can share a millisecond, especially from high-rate sources. If the primary key contains only `event_time`, writes to the same key will **overwrite** each other based on write timestamp.

Add `event_id` to distinguish events while ensuring a **stable ID across retries**. It does not create a table-wide unique constraint across partitions: the same ID could still appear in another bucket if bucket calculation is buggy.

## 6. Which Bucket Must a Late Event Land In?

With a pipeline defining buckets by **UTC event date**:

```text
eventTime  = 2026-11-24T23:59:58Z
receivedAt = 2026-11-25T00:10:00Z

event_day  = 2026-11-24    (UTC, from eventTime)
NOT        = 2026-11-25    (from receivedAt)
```

In Java:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;

Instant eventTime = Instant.parse(
        "2026-11-24T23:59:58Z");

LocalDate eventDay = eventTime
        .atZone(ZoneOffset.UTC)
        .toLocalDate();
```

**Timezone policies must be explicit.** If business rules define days in each tenant's local timezone, use a configured/versioned `ZoneId` and handle DST/calendar edge cases. Never silently mix UTC buckets and local buckets across services.

### Two Conditions for Key-Based Deduplication

If you rely on the **history table's primary key** to avoid extra rows on retry, the same event must always yield:

1. **The same `tenant_id`, `sensor_id`, and `event_day`.**
2. **The same `event_time` and `event_id`.**

If a retry derives the date from `Instant.now()` instead of the original `eventTime`, the same event lands in **a different partition**, and the history key can no longer detect the duplicate.

## 7. Reading Time Ranges in the Right Partition

Example querying a window within a sensor's day:

```sql
SELECT event_time, event_id, source_sequence,
       temperature_c, ingested_at
FROM sensor_events_by_day
WHERE tenant_id = 5e039fd0-19a2-4be5-a60c-d104b6fae7c1
  AND sensor_id = 'room-42'
  AND event_day = '2026-11-24'
  AND event_time >= '2026-11-24T23:30:00Z'
  AND event_time < '2026-11-25T00:00:00Z';
```

The query specifies the full partition key and filters on the first clustering column; this is **an access path aligned with the table model**. Cassandra applies the declared clustering order to rows inside the partition.

If a range spans **two days**, the application should split it into **two per-bucket queries** and merge results by `event_time`/`event_id` on the read side. Never expect a `SELECT` omitting `event_day` to scan the entire dataset with good performance.

### Paging and Late Arrivals

Large queries need paging, yet **paging state is not an immutable snapshot**. If late events are written while a client steps through pages, results can shift per paging/consistency semantics. For reproducible reports, use cutoffs/watermarks, snapshot materialization, or a dedicated batch mechanism rather than assuming multiple SELECTs see one frozen snapshot.

## 8. Is Rewriting the Same Primary Key Complete Deduplication?

Suppose the same event is resent with the exact same keys:

```sql
INSERT INTO sensor_events_by_day (
    tenant_id, sensor_id, event_day,
    event_time, event_id, temperature_c, ingested_at
) VALUES (?, ?, ?, ?, ?, ?, ?);
```

Because the primary key is identical, Cassandra **does not create a second row** in the history table from a same-key upsert. However, that is **insufficient** to claim the entire pipeline processed the event exactly once:

- Normal `INSERT` is an **upsert**; it does not report “new vs. already existed”.
- A retry can **overwrite columns** with a fresh write timestamp—especially `ingested_at`, TTL, or altered payloads.
- If the service already incremented a counter/updated an aggregate **before or after the upsert**, the same event can still be counted **multiple times**.
- If the event ID matches yet `event_time` or the bucket changed, the full key differs and produces **two rows**.
- There is no table-wide uniqueness constraint on `event_id` alone when it is part of a clustering key.

**Takeaway:** “No duplicate rows under a primary key” is a **single-table storage property**, whereas “no duplicate side effects per event” is a **workflow property**.

## 9. Duplicate Identification Rules Must Be Defined

Ideally, the producer assigns an immutable event ID:

```text
eventIdentity = (tenantId, sourceId, eventId)
```

In many systems, `eventId` is guaranteed unique per tenant; then the key can be `(tenant_id, event_id)`. If IDs are only unique per sensor, include `sensor_id` in the identity scope.

A proper design must specify:

1. Who **generates** the event ID and **when**?
2. Does the event ID **stay unchanged** across API/broker retries?
3. Can an event ID be reused after a device resets?
4. Can two distinct events share a timestamp with different IDs?
5. When the same ID carries a **different payload**, is that a source bug or an intentional correction?
6. How long must the system remember event IDs compared to **how long the broker can replay**?

**Never generate a fresh random UUID inside the ingestion handler on every receipt** and expect to deduplicate by it. If the source provides no ID, define a **deterministic identity** rule from stable attributes, carefully analyzing collision risks and serialization differences.

## 10. Payload Fingerprints/Hashes Detect Conflicting Duplicates

An event ID only answers “same identity or not”; it does not answer “is the payload byte-for-byte identical?”. You can store a **hash of the canonicalized payload**:

```text
canonicalFields = tenantId, sensorId, eventId,
                  eventTime, sourceSequence, temperatureC

payloadHash = SHA-256(canonicalEncoding(canonicalFields))
```

**Canonical encoding** matters. Two JSON payloads with different field ordering, numeric formatting (`24.60` vs. `24.6`), or equivalent timestamps in different string formats will yield different hashes if hashed as raw strings.

Policy:

| Same ID? | Same Hash? | Suggested Handling |
| --- | --- | --- |
| No | — | New event |
| Yes | Yes | Duplicate/re-delivery; do not execute side effects twice |
| Yes | No | **Payload conflict**; quarantine/log/review or handle per revision contract |

**Do not confuse a hash with source security/authentication.** It is only a data fingerprint; enforce authentication, authorization, and source validation separately. For sensitive data, avoid logging raw payloads for debugging.

## 11. Canonical Table by Event ID to Mark Receipt

If the pipeline needs to know whether an event ID has already been seen, create a **canonical table** keyed by the stable ID:

```sql
CREATE TABLE IF NOT EXISTS sensor_events_by_id (
    tenant_id uuid,
    event_id uuid,
    sensor_id text,
    event_time timestamp,
    event_day date,
    source_sequence bigint,
    temperature_c double,
    payload_hash text,
    first_seen_at timestamp,
    PRIMARY KEY ((tenant_id, event_id))
);
```

`(tenant_id, event_id)` is a **composite partition key**, so every attempt for **the same identity within a tenant** hits the exact same partition regardless of which day it arrives.

Clear trade-offs:

- Point lookup by ID is very efficient given full keys.
- You cannot scan this table chronologically without another read path/index.
- Each event forms its own partition; fairly uniform IDs spread load well, though metadata/storage overhead must be measured at scale.
- Keeping dedup keys too long consumes disk; expiring them too soon allows old replays to look new.

If `eventId` is only unique per sensor, adjust the primary key to include `sensor_id` and **enforce the same identity rule across all writers**.

## 12. Blocking Duplicates with `INSERT IF NOT EXISTS`

On the canonical table, use a lightweight transaction (LWT):

```sql
INSERT INTO sensor_events_by_id (
    tenant_id, event_id, sensor_id,
    event_time, event_day, source_sequence,
    temperature_c, payload_hash, first_seen_at
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
IF NOT EXISTS;
```

The CQL result contains `[applied]`:

| Response | Interpretation |
| --- | --- |
| `[applied] = true` | Canonical event created conditionally as new |
| `[applied] = false` | Event ID/key already exists; compare hash/owner to classify duplicate vs. conflict |
| Timeout or unknown | **Uncertain** whether the canonical write was applied |

**Why use LWT?** Two consumers receiving the same event may race; `IF NOT EXISTS` puts the **only-one-operation-creates-the-key** decision into Paxos consensus rather than a racy client read-then-upsert.

**Cost:** LWT is significantly more expensive than normal writes and requires serial consistency. Do not apply LWT to every telemetry event if SLAs, throughput, and deduplication needs do not justify it; a partitioned log/stream processor may fit better.

## 13. Java Driver 4.x: Executing Asynchronous Event Claims

Example gateway for **claiming the canonical ID**:

```java
package example.telemetry.data;

import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

public final class EventClaimGateway {
    private final CqlSession session;
    private final PreparedStatement insertIfAbsent;

    public EventClaimGateway(CqlSession session) {
        this.session = session;
        this.insertIfAbsent = session.prepare("""
            INSERT INTO sensor_events_by_id (
                tenant_id, event_id, sensor_id,
                event_time, event_day, source_sequence,
                temperature_c, payload_hash, first_seen_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            IF NOT EXISTS
            """);
    }

    public CompletableFuture<Boolean> claim(
            UUID tenantId, UUID eventId, String sensorId,
            Instant eventTime, LocalDate eventDay,
            long sequence, double temperature,
            String hash, Instant receivedAt) {

        BoundStatement statement = insertIfAbsent.bind(
                tenantId, eventId, sensorId, eventTime,
                eventDay, sequence, temperature, hash, receivedAt)
            .setConsistencyLevel(
                DefaultConsistencyLevel.LOCAL_QUORUM)
            .setSerialConsistencyLevel(
                DefaultConsistencyLevel.LOCAL_SERIAL)
            .setIdempotent(false);

        return session.executeAsync(statement)
                .thenApply(AsyncResultSet::wasApplied)
                .toCompletableFuture();
    }
}
```

Notes:

- `CqlSession` is configured by Spring and **shared**; never open/close per event.
- `PreparedStatement` reuses the query plan; `BoundStatement` binds parameters per request.
- `LOCAL_QUORUM` and `LOCAL_SERIAL` are examples for controlled writers in **a single DC**. In multi-DC setups with competing writers on the same key, evaluate `SERIAL`/writer ownership and topology.
- `Boolean false` represents a **conditional conflict**, not an exception.
- **Timeouts fail the future**, rather than turning into `false`. The outcome remains unknown to the caller.
- `setIdempotent(false)` does not imply retrying an LWT always corrupts data; it is a conservative setting so the driver never blindly assumes retries are workflow-safe. **Business** idempotency also depends on reconciliation and side effects.

## 14. Same Event ID with a Different Payload: Never Silently Ignore

When `claim` returns `false`, the application must inspect the existing **canonical data**. Query by key:

```sql
SELECT sensor_id, event_time, event_day,
       source_sequence, temperature_c, payload_hash
FROM sensor_events_by_id
WHERE tenant_id = ?
  AND event_id = ?;
```

Then:

```text
IF existing.payload_hash == incoming.payload_hash:
    DUPLICATE_SAME_EVENT
ELSE:
    CONFLICT_SAME_ID_DIFFERENT_PAYLOAD
```

A failed `INSERT IF NOT EXISTS` can also return the existing row's columns in the LWT response; however, **never assume every conditional response returns all columns**. If reading the returned row, inspect `ColumnDefinitions`; if full payload fields are required, query by key.

**Never overwrite the canonical row with an unconditional UPSERT** upon seeing the same ID with a different hash. Follow an explicit **correction protocol**: revisions, controlled tombstones, replacement events, or source investigation.

### What If the Same Event Arrives with Different Numeric Formatting?

If `24.60` and `24.6` are equivalent in business terms, canonicalize before hashing. If a sensor can change precision or units, include **`schemaVersion`/`unit`** in the contract so semantic changes are not misclassified as identical duplicates.

## 15. Dangerous Boundary: Claimed Event Not Yet Projected to History

A two-table design:

```text
1. LWT INSERT sensor_events_by_id IF NOT EXISTS
2. INSERT sensor_events_by_day (projection)
```

If step 1 **succeeds** and the process crashes before step 2:

```text
Canonical row:  present
History row:    missing
```

When the broker redelivers the event, `IF NOT EXISTS` returns `false`. If the application immediately `ack`s and drops all duplicates, **the history row may never be written**.

This is a **dual-write gap**: two steps across different tables/partitions do not automatically form a global ACID transaction.

### The Right Fix Is Designing for Recovery

- Decide whether `sensor_events_by_id` or a durable broker log is the **source of truth**.
- Write projections with **deterministic keys/values from the canonical event**, so re-processing never creates duplicate rows.
- When a projection is missing, run **replay/reconciliation** to rebuild it rather than assuming “claimed means all projections finished”.
- Never `ack` the broker message before the application's **durable acceptance** criteria are satisfied per contract.
- If strict multi-table atomicity is mandatory, rethink the data model/transaction boundary; never claim LWT on one table covers the other.

**Essence:** deduplicating to reject new duplicates and retrying to finish incomplete steps are **two distinct responsibilities**.

## 16. A Recoverable Ingest Pipeline

Conceptual diagram:

```mermaid
flowchart TD
    A["Broker/HTTP: event E"] --> B["Validate identity/schema/eventTime"]
    B --> C["Canonical event/ID claim"]
    C --> D{"Result"}
    D -->|"New"| E["Write history projection"]
    D -->|"Duplicate same payload"| F["Verify all projections exist"]
    D -->|"Same ID, different payload"| G["Quarantine / revision policy"]
    D -->|"Timeout, unknown"| H["Read/reconcile by eventId"]
    E --> I["Finish projection / record progress"]
    F --> I
    H --> F
    I --> J["Ack source per delivery contract"]
    I --> K["Update guarded aggregates/latest"]
```

This diagram is not a single-step transaction. In practice, explicitly decide **where acks happen**, which projections are mandatory, and **how to recover** if crashes occur between any two nodes.

One design retains messages in a **durable event log with sufficient retention** so projectors can replay freely. Another pairs a canonical event table with a **scannable outbox/processing-state queue**. Storing canonical rows scattered solely by UUID **with no scan/replay path** makes finding missing projections much harder.

## 17. Idempotent Projection Does Not Mean Every Side Effect Is Idempotent

For the history table, an event with full keys:

```sql
INSERT INTO sensor_events_by_day (
    tenant_id, sensor_id, event_day, event_time, event_id,
    source_sequence, temperature_c, ingested_at
) VALUES (?, ?, ?, ?, ?, ?, ?, ?);
```

When **all values and primary keys come deterministically from the canonical event**, re-running `INSERT` preserves the **same single logical row**. Still, guard against:

1. Is `ingested_at` preserved from first receipt or overwritten with “retry time”?
2. Does a TTL get extended on every rewrite?
3. Can payload fields change across retries?
4. Does another writer modify the same key?
5. Is there a subsequent **counter/aggregate** increment after the upsert?

**Counter increments are not idempotent**: re-running `SET samples = samples + 1` adds another increment. Upserting history by the same key **does not prevent counters from double-counting**.

Therefore distinguish:

- **Projection-row idempotency**: re-processing creates no extra logical row.
- **Aggregate idempotency**: re-processing does not double-count metrics.
- **Workflow idempotency**: re-processing does not send duplicate notifications, charge twice, or re-publish events.

## 18. Writing History via the Java Driver

Projection gateway:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

public final class EventHistoryGateway {
    private final CqlSession session;
    private final PreparedStatement insert;

    public EventHistoryGateway(CqlSession session) {
        this.session = session;
        this.insert = session.prepare("""
            INSERT INTO sensor_events_by_day (
                tenant_id, sensor_id, event_day, event_time, event_id,
                source_sequence, temperature_c, ingested_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """);
    }

    public CompletableFuture<Void> project(
            UUID tenantId, String sensorId, LocalDate eventDay,
            Instant eventTime, UUID eventId, long sequence,
            double temperature, Instant firstSeenAt) {

        return session.executeAsync(insert.bind(
                    tenantId, sensorId, eventDay, eventTime, eventId,
                    sequence, temperature, firstSeenAt))
                .thenApply(ignored -> (Void) null)
                .toCompletableFuture();
    }
}
```

Take `firstSeenAt` from the canonical event; **never substitute `Instant.now()` on each retry** if you want to preserve initial receipt time.

**Be careful with driver `setIdempotent(true)`:** only set it once you confirm the statement **can safely be re-sent** given your schema/TTL/writes and downstream workflow effects. Upserting one row by the same key and payload is usually safer than counter increments, yet driver retries still re-execute the write; never mistake it for exactly-once delivery.

## 19. Spring Data Cassandra: Entity Mapping for Buckets

The composite key of `sensor_events_by_day` has three partition components and two clustering columns:

```java
package example.telemetry.data;

import java.io.Serializable;
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class SensorEventKey implements Serializable {
    @PrimaryKeyColumn(
        name = "tenant_id", ordinal = 0,
        type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(
        name = "sensor_id", ordinal = 1,
        type = PrimaryKeyType.PARTITIONED)
    private String sensorId;

    @PrimaryKeyColumn(
        name = "event_day", ordinal = 2,
        type = PrimaryKeyType.PARTITIONED)
    private LocalDate eventDay;

    @PrimaryKeyColumn(
        name = "event_time", ordinal = 3,
        type = PrimaryKeyType.CLUSTERED)
    private Instant eventTime;

    @PrimaryKeyColumn(
        name = "event_id", ordinal = 4,
        type = PrimaryKeyType.CLUSTERED)
    private UUID eventId;

    public SensorEventKey() {}
    // Constructor, getters/setters, equals, and hashCode.
}
```

Entity:

```java
package example.telemetry.data;

import java.time.Instant;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("sensor_events_by_day")
public class SensorEventRow {
    @PrimaryKey
    private SensorEventKey key;

    @Column("source_sequence")
    private Long sourceSequence;

    @Column("temperature_c")
    private Double temperatureC;

    @Column("ingested_at")
    private Instant ingestedAt;

    public SensorEventRow() {}
    // Constructor, getters/setters.
}
```

These snippets are **mapping skeletons**. Add constructors/getters/setters, key `equals/hashCode`, verify `Instant`/`LocalDate` mapping/conversion for your Spring Data version, and write integration tests against the real schema.

**Key limitation:** Repositories and `CassandraTemplate` handle entity mapping, yet `save(...)` does not automatically detect “this event was already processed elsewhere”, does not deduplicate by ID across different partitions, and does not combine two tables into a transaction.

## 20. Which Parts Should Repositories and Templates Own?

A Repository can handle keyed entity reads and writes:

```java
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface SensorEventRepository
        extends CassandraRepository<SensorEventRow, SensorEventKey> {
}
```

However, implementation responsibilities should be layered:

| Layer | Appropriate API | Responsibility |
| --- | --- | --- |
| Entity/history reads | Repository, `CassandraTemplate` | Mapping, lookups, bounded paging |
| Canonical claim | `CqlSession`/CQL `IF NOT EXISTS` or Spring API with full conditional support | Explicit handling of LWT/`[applied]`/timeouts |
| Projection writes | Prepared statements, appropriate template update/insert | Idempotent row writes under stable keys |
| Latest state | LWT/version/state machine | Prevent late events from overwriting newer state |
| Aggregation | Dedicated processor/read model | Dedup, windows, corrections, replay |

If using Spring Data Cassandra `@Version`, understand that it protects **optimistic updates on that specific entity**; it does not enforce `event_id` uniqueness across tables with different partition keys.

**Never invoke a Repository `save` alongside a driver LWT and treat them as one atomic operation.**

## 21. Late Events Must Not Automatically Update the Latest Table

A latest-state table:

```sql
CREATE TABLE IF NOT EXISTS latest_sensor_state (
    tenant_id uuid,
    sensor_id text,
    event_id uuid,
    event_time timestamp,
    source_sequence bigint,
    temperature_c double,
    PRIMARY KEY ((tenant_id, sensor_id))
);
```

If every event performs an unconditional upsert:

```sql
UPDATE latest_sensor_state
SET event_id = ?,
    event_time = ?,
    source_sequence = ?,
    temperature_c = ?
WHERE tenant_id = ?
  AND sensor_id = ?;
```

then an **older event processed late** can win on Cassandra write timestamp and hide the newer value. The `event_time` column does not govern last-write-wins for the remaining columns.

### Define an Explicit Ordering Rule

If the device guarantees a monotonically increasing sequence across restarts, define:

```text
incoming.sequence > latest.sequence
    -> eligible to update latest
incoming.sequence <= latest.sequence
    -> still store in history, do not update latest
```

If sequences reset on device reboot, include a **source epoch/generation** in the ordering comparison; otherwise a fresh post-reboot event with a low sequence number looks older than it is.

**Never rely on sequence as truth if the hardware vendor does not guarantee its semantics.** If only event time exists, define tie-breaking/clock-quality rules and decide whether corrections are allowed.

## 22. Guarding Latest State with Optimistic CAS

A clean, business-explicit pattern:

1. Read `latest_sensor_state` by `(tenant_id, sensor_id)`.
2. Compare the incoming event's order against `source_sequence` (and source epoch if present).
3. If the incoming event is **not newer**, skip updating latest.
4. If newer, execute `UPDATE ... IF source_sequence = <read value>`.
5. If CAS returns `false`, re-read and re-evaluate from scratch within a **retry cap**.
6. If no row exists yet, bootstrap via `INSERT ... IF NOT EXISTS`.

Example update guarded by the **known previous sequence**:

```sql
UPDATE latest_sensor_state
SET event_id = ?,
    event_time = ?,
    source_sequence = ?,
    temperature_c = ?
WHERE tenant_id = ?
  AND sensor_id = ?
IF source_sequence = ?;
```

The `IF` clause **checks the previously read version**, rather than directly enforcing `incoming > existing`. **The application must compare business ordering first**, while CAS detects concurrent updates since the read.

### Why Not Simply Use `MAX(event_time)`?

- Cassandra does not evaluate `MAX(event_time)` as an automatic upsert guard.
- Device clocks can jump backward or into the future.
- Two events can fall in the same millisecond.
- A valid correction may reference an older event yet require updating state under special rules.

If latest state follows complex rules, build a **state machine/projection processor** with clear ordering keys rather than relying on last-write-wins as business ordering.

## 23. Watermarks Are a Progress Policy, Not a Cassandra Timestamp

In streaming analytics, a **watermark** represents the event-time threshold prior to which the pipeline believes most data has already been observed.

One simple strategy:

\[
\text{watermark} = \text{maxObservedEventTime} - \text{allowedLateness}
\]

If `maxObservedEventTime = 10:15` and `allowedLateness = 5 minutes`, the watermark is `10:10`. A window ending at `10:09` may be considered ready to **tentatively close** per policy.

**Note:** this formula is only one strategy. Real stream processors may maintain watermarks per partition, accounting for event-time skew, idle partitions, and state. A watermark is **never an absolute guarantee** that no older events remain.

### Never Use Watermarks as a Blind Data-Loss Filter

When an event older than the watermark arrives:

- **Drop and log**, if the SLA permits discarding overdue events.
- **Quarantine** for manual reconciliation.
- **Accept into history**, without mutating closed aggregates.
- **Accept and emit a correction/retraction**, if downstream supports updating past results.

Publish the policy clearly. A “yesterday's final summary” screen and a complete history table can have **different convergence latencies**.

## 24. Handling Events Later Than Allowed Lateness

Example:

```text
Window 10:00 - 10:05 has already been published.
Current watermark is 10:12.
A new event arrives with eventTime = 10:03.
```

You have four options, with no single universal answer:

| Policy | Strength | Trade-Off |
| --- | --- | --- |
| **Discard** | Published results stay immutable | Drops late data |
| **History-only** | Keeps fuller history | Aggregates diverge from history unless explained |
| **Recompute window** | Aggregates reflect new data | Extra I/O/CPU; requires versions/corrections |
| **Correction event** | Auditable change log | Downstream must support updates/retractions |

**Booking/payment example:** late data can alter critical business decisions; never drop valid domain events solely because an analytics watermark passed. A watermark is a **pipeline tool**, not license to discard valid business records.

## 25. Aggregates: Risk of Double Counting on Duplicates

Suppose a summary table tracks 5-minute sample counts:

```sql
CREATE TABLE IF NOT EXISTS sensor_window_summaries (
    tenant_id uuid,
    sensor_id text,
    window_start timestamp,
    sample_count bigint,
    sum_temperature double,
    version bigint,
    PRIMARY KEY ((tenant_id, sensor_id), window_start)
);
```

If a processor increments `sample_count` on every received event **without deduplication**, a redelivered message gets counted multiple times. Even with a `counter` column sending `+1`, retrying the counter update itself can double-count.

### Three Approaches

1. **Snapshot recomputation:** read canonical events in the window, recompute `count/sum`, and write a controlled **snapshot/version value**.
2. **Stateful streaming aggregation:** the processor tracks event IDs/window state using checkpoints and replay with verified semantics.
3. **Event ledger + incremental projection:** emit per-event idempotent deltas with recovery for gaps between ledger and aggregate.

**Never assume an `INSERT IF NOT EXISTS` on the canonical table and an `UPDATE counter +1` on the summary table form a transaction.** Two operations across different partitions/tables can partially succeed.

### `COUNT(*)` Is Not a General Real-Time Solution

`SELECT COUNT(*)` over large partitions or across many partitions can be resource-intensive. For frequent dashboards, consider materialized aggregates with replay/reconciliation strategies instead of making Cassandra count every event on every HTTP request.

## 26. TTL and Retention Must Not Be Derived Naively from Event Time

In Cassandra, **TTL for a normal mutation** is measured from write time plus the TTL duration, not aligned automatically to the row's `event_time` column.

Suppose the policy is “retain events for 30 days from **event date**”:

```text
Event occurred:      2026-10-01
Event arrived late:  2026-10-25
Configured TTL:      30 days from write time

Consequence: may remain until 2026-11-24,
whereas event-time policy expected expiration on 2026-10-31.
```

### Sensible Policy

- If retention follows **event time**, compute target expiration `expiresAt` from the event timestamp/bucket.
- At write time, calculate **remaining time**; if already past expiration, drop/archive/quarantine per business policy.
- If using `USING TTL ?` on INSERT, compute the appropriate TTL and enforce **valid bounds** on seconds; avoid negative/zero values being misinterpreted.
- To expire an entire day's events together, compute from **UTC day + retention** rather than adding 30 days independently per ingestion.
- Never abuse `USING TIMESTAMP` set to event time as a TTL workaround; that is reconciliation metadata distinct from event time.

**Rewriting the same row with a TTL** can extend cell lifetimes depending on mutation/options. If projections are replayed, ensure **retention is not accidentally extended** for old events.

## 27. Dedup Horizon Must Exceed Replay Horizon

If the broker can replay events for **14 days**, while `sensor_events_by_id` keeps event IDs for only **7 days**, an event replayed on day 10 will look like a **new event**.

```text
Day 0:  event E claimed and projected.
Day 7:  dedup key expires.
Day 10: broker replays E.
        INSERT IF NOT EXISTS sees no key -> applied=true.
        Aggregates risk processing E again.
```

**Designing the dedup horizon:**

| Component | Must Compare |
| --- | --- |
| Broker retention/replay | How long can a message return? |
| Offline device buffer | How long can a device buffer before resending? |
| Manual backfill | Can last year's events be re-imported? |
| Canonical dedup TTL | Does the table still remember the event ID? |
| History retention | Does the event row still exist for reconciliation? |
| Aggregate corrections | Are edits to old windows still permitted? |

If deduplication must outlive history, you may need to **retain an ID ledger** on a different retention schedule than the main time-series table. If IDs must be purged for privacy/retention, **document explicitly that replays past that cutoff can no longer be deduplicated**.

## 28. Tombstones, Repairs, and Re-Delivered Data

Deletes and TTLs create tombstones in Cassandra. After `gc_grace_seconds` and compaction, old data is cleaned up under operational/repair rules.

Scenario to avoid:

1. Canonical event expires via TTL.
2. History copy or a replica was offline for a long period.
3. The event arrives again after the dedup window.
4. The app accepts it as new or observes inconsistent data.

This is **not necessarily a Cassandra bug**: you chose a retention/dedup policy shorter than the replay window.

**Do not tweak `gc_grace_seconds` arbitrarily to fix deduplication.** That setting governs repair/replica safety, not turning a table into an infinite event ledger. The real solution lies in **ID retention, reliable replay sources, and recovery policies**.

## 29. Last-Write-Wins Does Not Understand Event Order

Cassandra normally reconciles regular cells by **write timestamp**. Contrast that with:

```text
E10 eventTime = 10:00
E11 eventTime = 10:01

E11 is ingested at 10:01:01.
E10 is ingested late at 10:05:00.

If both events unconditionally UPDATE the latest row:
  E10 can win due to a newer write timestamp,
  even though its eventTime is older.
```

Raising regular consistency from `ONE` to `QUORUM` **does not make Cassandra compare `eventTime`/`sourceSequence`**.

**Distinguish clearly:**

- **Write timestamp**: metadata used for cell-level conflict resolution.
- **Event time**: a business value inside the row.
- **Source sequence**: an order guaranteed by the source (if available).
- **LWT condition**: a predicate placed by the application on a mutation to guard updates.

Never use an explicit write timestamp taken from an untrusted device as default “business ordering”: clock skew and future timestamps can shadow legitimate later updates.

## 30. Multi-DC, Consistency, and Deduplication

If the same event can be ingested in multiple datacenters, define **writer ownership**:

| Question | Why It Matters |
| --- | --- |
| Can the same event ID enter two DCs simultaneously? | Two claim attempts may race on the same key |
| Use `SERIAL` or `LOCAL_SERIAL`? | LWT consensus scope differs |
| From which DC are post-claim reads issued? | Regular consistency/replication lag affects visibility |
| Does any path write the canonical row without `IF`? | Bypassing CAS breaks the invariant |
| How does writer failover work? | Must never silently create two authorities for the same ID |

**An LWT statement** can be configured as:

```java
BoundStatement bound = prepared.bind(/* event fields */)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .setSerialConsistencyLevel(DefaultConsistencyLevel.SERIAL);
```

This snippet is illustrative; `SERIAL` requires evaluating cross-DC latency and specific topology. **`LOCAL_SERIAL` only coordinates within the local DC** per Cassandra rules; never treat two DCs independently running `LOCAL_SERIAL` as a global dedup transaction.

Regular `LOCAL_QUORUM`/`QUORUM` neither turns an unguarded `INSERT` into CAS nor provides exactly-once guarantees for downstream side effects after a claim.

## 31. Failure Behavior: Classify Instead of Blind Retries

| Outcome | What Is Known | Suggested Action |
| --- | --- | --- |
| Claim `[applied] = true` | Canonical event created | Start/continue projection |
| Claim `[applied] = false` | Key already exists | Read/compare hash; verify projection/replay |
| Claim timeout | Uncertain whether event was created | Read/reconcile by ID; never assume `false` |
| Projection write timeout | Uncertain whether projection wrote | Idempotent retry by PK or reconcile |
| Aggregate update timeout | Uncertain whether delta applied | Avoid blind counter increments that risk double-counting |
| Schema/permission error | Invalid query/config | Fix code/deployment; never retry infinitely |
| Broker redelivery | Message sent before | Idempotency by event ID, not delivery count |

### An Application-Layer Outcome Type

```java
public sealed interface IngestOutcome {
    record NewAccepted() implements IngestOutcome {}
    record DuplicateAccepted() implements IngestOutcome {}
    record PayloadConflict() implements IngestOutcome {}
    record PendingReconciliation() implements IngestOutcome {}
}
```

These `record` types are an illustrative Java 17+ domain model. **Never return `DuplicateAccepted` when you only know `IF NOT EXISTS` returned `false` without verifying the payload/projection**, if your contract requires completed processing.

## 32. Correction Workflow Instead of Overwriting Old Events

Suppose a sensor discovers E100 reported a wrong temperature. A correction arrives:

```json
{
  "eventId": "4b89007a-f81d-4f87-9827-31360782bd46",
  "correctsEventId": "ed378e0e-b310-4ae6-b522-bf5f01f589b4",
  "revision": 2,
  "eventTime": "2026-11-24T23:59:58Z",
  "temperatureC": 23.1
}
```

Corrections should follow **explicit business rules**:

1. Same authenticated source.
2. Original event exists (or has a valid reason not to exist anymore).
3. Revision is newer than the currently accepted revision.
4. Record an audit entry of the amendment; never silently overwrite history if traceability is required.
5. Recompute/retract aggregates in the affected window.
6. If the correction affects latest state, decide by revision rules, **not by `eventTime` alone**.

**Never treat a correction sharing a timestamp as a duplicate.** Distinguish **“the same event arriving again”** from **“a new event describing an amendment to old data”**.

## 33. Performance: Hot Partitions, LWT Contention, and Bucket Size

A sensor sending 10,000 events/second makes a **sensor/day** partition very hot and large. When every event hits one daily bucket, one replica set absorbs all writes for that sensor.

Options:

- Switch to **hourly** buckets or shorter windows if queries/retention suit it.
- Add a **shard** to the partition key when you genuinely need to spread an ultra-hot sensor.
- Bound partition sizes, rows/page, query ranges, and concurrency.
- Shrink payloads via narrow column projections.
- Use **LWT ID claims** selectively; avoid forcing unrelated events to contend on the same partition marker.

### Sharding Requires Redesigning Reads

For instance, if `shard_no` is merely a clustering column in `PRIMARY KEY ((tenant_id, sensor_id, event_day), shard_no, event_time, event_id)`, all shards **still sit in one partition**. To spread write load, the shard must be inside the **partition key**:

```sql
-- Sketch of a sharded table key:
PRIMARY KEY (
    (tenant_id, sensor_id, event_day, shard_no),
    event_time, event_id
)
```

However, reading “all events for sensor on day D” must **fan out to all shards**, merge/sort, and paginate with bounds. Sharding is not free and does not prevent duplicates if IDs/buckets are unstable.

## 34. An Observable Ingest State Machine

Track state per **event identity** or in a recoverable workflow log:

```mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> CLAIMED: canonical insert applied
    RECEIVED --> DUPLICATE: id already exists
    RECEIVED --> UNCERTAIN: timeout
    CLAIMED --> PROJECTED: history write succeeded
    PROJECTED --> AGGREGATED: aggregate/latest confirmed
    AGGREGATED --> COMPLETE: source acked
    UNCERTAIN --> CLAIMED: reconcile confirmed row
    UNCERTAIN --> RETRY: unknown, per policy
    DUPLICATE --> PROJECTED: missing projection detected
    DUPLICATE --> COMPLETE: projections complete
    RETRY --> RECEIVED
```

This diagram is a **business model**, not Cassandra automatically providing cross-state transactions. Durable state requires an appropriate table/queue/offset store; without tracking progress and pending events, crashes can leave data unprojected.

### “Received” State Must Be Precisely Defined

An HTTP `202 Accepted` while the event sits only in memory does not mean durable storage. When to send the response depends on the contract: durable broker commit, canonical claim, or all read models projected.

Never promise callers “the event is visible on every dashboard” when only the canonical ID has been saved.

## 35. Integration Testing: Mandatory Scenarios

| Case | Input / Sequence | What to Verify |
| --- | --- | --- |
| 1. New event | E1 once | Canonical and history rows accurate |
| 2. Replay same payload | E1, E1 | Single identity; aggregate not double-counted |
| 3. Replay different payload | E1, E1' | Conflict/quarantine; no silent overwrite |
| 4. Out-of-order | E3 then E2 | History holds both; latest does not regress |
| 5. Across midnight | Event 23:59, received 00:10 | Bucket derived from UTC event day |
| 6. Two same-ms events | E4/E5 different IDs | Two separate history rows |
| 7. Competing consumers | Same event ID concurrently | LWT claim never produces two `applied=true` within guarded scope |
| 8. Crash after claim | Claim ok, projection unwritten | Replay/reconciliation completes projection |
| 9. Crash after projection | Projection ok, unacked | Replay produces no extra side effects |
| 10. Claim timeout | No response | Neither assumed duplicate nor definitely new |
| 11. Dedup TTL expired | Replay past horizon | Handled per documented retention policy |
| 12. Valid correction | E1 then correction C1 | Audit + recompute/retract per workflow |
| 13. Late past watermark | Old event after window publish | Drop/quarantine/correction per policy |
| 14. Multi-DC | Same ID from two regions | Verify serial scope/writer ownership |
| 15. Hot sensor | Many events/s in one bucket | Track p95/p99/partition size; evaluate sharding |

**Integration tests against real Cassandra/Driver versions are required**, because mocking `Repository.save` or an in-memory `Map<UUID,...>` cannot verify LWT, consistency, TTL, or paging behavior.

## 36. Practice Lab A: Late Data Across a Day Boundary

**Step 1 — Create the history table** `sensor_events_by_day` as in Section 5 inside a test keyspace.

**Step 2 — Pick two events**:

```text
E1:
  eventId = ed378e0e-b310-4ae6-b522-bf5f01f589b4
  eventTime = 2026-11-24T23:59:58Z
  receivedAt = 2026-11-25T00:10:00Z

E2:
  eventId = 3d245a30-fe5f-4e58-aacb-59c5d2de7843
  eventTime = 2026-11-25T00:00:01Z
  receivedAt = 2026-11-25T00:00:02Z
```

**Step 3 — Compute `event_day` from UTC event time**, not ingestion time.

**Step 4 — Write E2 first, E1 second** using CQL `INSERT` with full keys.

**Step 5 — Query `2026-11-24` and `2026-11-25` buckets separately**, verifying each event resides in its proper day.

**Step 6 — Resend E1** with the **same event ID, timestamp, and bucket**, confirming no second logical row is created in that partition.

**Step 7 — Test wrong bucketing** using `receivedAt` in a test environment; demonstrate why the same event splits into two rows across two partitions.

**Step 8 — Discuss**: if a tenant uses a local date different from UTC, where must partition key rules change?

## 37. Practice Lab B: LWT Claim and Projection Recovery

**Step 1 — Create the canonical table** `sensor_events_by_id` per Section 11.

**Step 2 — Same event ID**: run two `INSERT ... IF NOT EXISTS` statements from two test consumers.

**Step 3 — Inspect `[applied]`**. When processed successfully within the same Paxos scope, both should never return `true`.

**Step 4 — Send the same ID with a different hash**. On `false`, read the canonical row and report `PayloadConflict` rather than upserting blindly.

**Step 5 — Simulate a crash** immediately after the canonical claim succeeds and before writing history.

**Step 6 — Replay the event**. Verify the logic does not blindly skip on `[applied]=false` but **rebuilds the missing history**.

**Step 7 — Simulate timeouts** on claim and projection separately; log uncertain outcomes and reconcile via SELECT by ID/PK.

**Step 8 — Test broker ack**: ensure the contract never reports completion while a mandatory step lacks durable recovery protection.

**Step 9 — If using aggregates**, verify replays do not increment `sample_count` a second time.

## 38. Practice Lab C: Late Events and Latest State

**Step 1 — Create `latest_sensor_state`** per Section 21.

**Step 2 — Write event sequence 102**, then deliver late event sequence 100.

**Step 3 — With a plain UPDATE**, observe how the late event can overwrite `latest` if it carries a newer write timestamp.

**Step 4 — Add ordering logic**: read current sequence and propose updating latest only when the incoming sequence is greater.

**Step 5 — Guard the write with `IF source_sequence = ?`**, bootstrapping with `IF NOT EXISTS`.

**Step 6 — Race two writers**: when CAS fails, re-read and re-check order before retrying.

**Step 7 — Simulate a sensor restart** resetting sequence numbers; propose adding a source epoch/generation to the comparison.

**Step 8 — Discuss**: should a correction to an old event update latest state or only mend window history/aggregates?

## 39. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Bucketing by receive time | Late events land in wrong day | Bucket by event time per timezone policy |
| Generating new UUID on retry | Cannot recognize replays | Stable event ID from source/ingestion boundary |
| Using event timestamp as sole unique key | Same-millisecond events overwrite | Add event ID to clustering key |
| Relying only on history PK for full-pipeline dedup | Aggregates/counters still double-count | Deduplicate by identity + separate side-effect design |
| `IF NOT EXISTS` on ID table then dropping all false results | Crash after claim leaves missing projections | Reconcile/replay projections |
| Treating same ID with different payload as duplicate | Hides source bugs/corrections | Hashing, quarantine, revision contract |
| Upserting latest by ingestion time | Old late event overwrites newer state | Ordering + CAS/versioning per domain |
| Using `LOCAL_QUORUM` as a unique-event guard | Quorum does not provide CAS | LWT/identity authority when needed |
| Using independent `LOCAL_SERIAL` across multiple DCs | May violate global invariants | `SERIAL`/appropriate writer ownership |
| Fixed TTL from write time | Late events outlive event-time retention | Compute expiry per policy |
| Dedup TTL shorter than broker replay | Old event looks “new” | Align dedup horizon |
| Incrementing `counter +1` for every message | Redeliveries double-count | Replayable dedup/aggregation |
| Calling `COUNT(*)` on massive partitions | High read latency/load | Materialized aggregates + reconciliation |
| Treating watermark as proof no old events remain | Drops valid data | Choose explicit late-event policy |
| Putting shard only in clustering columns | Fails to mitigate hot partitions | Put shard in partition key |
| No way to scan pending events | Crashes strand records permanently | Durable log/outbox/progress + recovery |
| Treating `timeout` as `false` | Wrong replays or double writes | Classify as unknown + read-verify |
| No tenant auth checks on ingest/read | Cross-tenant data leaks/injection | Authentication, authorization, explicit schema |

## 40. Monitoring and Operations

To diagnose why reported numbers diverge, monitor both **pipeline semantics** and Cassandra performance:

| Metric | Meaning |
| --- | --- |
| Event ingestion lag (p50/p95/p99) | `ingestedAt - eventTime`, isolating clock skew |
| Late event rate | Share of events arriving past lateness policy |
| Out-of-order rate | Share of sequences/times older than previously observed |
| Duplicate rate | Matching event IDs with matching hash |
| Payload conflict rate | Matching IDs with differing hash |
| Claim LWT applied/false/unknown | Dedup health and Paxos cost |
| Projection recovery backlog | Canonical claimed, history/aggregate missing |
| Correction/retraction count | Windows/dashboards requiring amendment |
| Watermark lag | Delay of event-time progress |
| Cassandra p95/p99 latency | CQL performance per query shape |
| Hot partition/bucket size | Overload risk from hot sensors |
| TTL/tombstone/repair health | Retention and storage consistency |
| Broker replay/consumer lag | Redelivery likelihood and processing delay |

**Attach correlation IDs/event IDs to controlled traces**, while avoiding logging raw payloads containing private data. Dashboards should distinguish “event not yet arrived”, “event dropped as too late”, “claimed but not yet projected”, and “projection updated after late event”.

### Limitations of Lag Metrics

If device clocks drift, `ingestedAt - eventTime` can become **negative** or huge. That may reflect clock skew rather than network delay. Track clock-quality/source health and never use negative lag to treat a “future” event as valid automatically.

## 41. Self-Check Questions

**Question 1.** An event occurred at 23:59 yesterday and arrives at 00:10 today; from which timestamp should `event_day` be computed?

<details>
<summary>Suggested Answer</summary>

From **event time** normalized per timezone/bucketing policy, not ingestion time. Using UTC, the event belongs to yesterday's bucket.
</details>

**Question 2.** Are two events sharing `event_time` necessarily duplicates?

<details>
<summary>Suggested Answer</summary>

No. They can be two distinct events occurring in the same millisecond. A stable event ID/identity is needed to distinguish them.
</details>

**Question 3.** Does re-sending an `INSERT` with the same history primary key guarantee aggregates are computed only once?

<details>
<summary>Suggested Answer</summary>

No. The history table keeps a single row, yet counters, notifications, or separate aggregates can still update repeatedly.
</details>

**Question 4.** If LWT claim returns `[applied] = false`, can the message be acked immediately?

<details>
<summary>Suggested Answer</summary>

Not necessarily. You must distinguish same-payload duplicates from conflicts and verify mandatory projections completed; a previous attempt may have claimed the event and crashed before projecting.
</details>

**Question 5.** If `[applied]` is missing due to a timeout, can you treat it as `false`?

<details>
<summary>Suggested Answer</summary>

No. The write may have committed without the client receiving confirmation. Read/reconcile by event ID and retry within bounds.
</details>

**Question 6.** How should the same ID with a different hash be handled?

<details>
<summary>Suggested Answer</summary>

Follow the conflict/revision contract; usually quarantine or reject for investigation rather than silently overwriting the canonical event or treating it as an identical duplicate.
</details>

**Question 7.** Why can an older event arriving later revert `latest_sensor_state` to an older value?

<details>
<summary>Suggested Answer</summary>

Because Cassandra reconciles normal upserts by write timestamp, not `event_time`/`source_sequence`. Explicit ordering policies and CAS/optimistic updates are required for latest state.
</details>

**Question 8.** Once a watermark passes a window, is it guaranteed no older events will arrive?

<details>
<summary>Suggested Answer</summary>

No. A watermark is a progress estimate/policy; late events can still arrive and must follow drop, history-only, recompute, or correction rules.
</details>

**Question 9.** Why must dedup TTL account for broker replay duration?

<details>
<summary>Suggested Answer</summary>

If the dedup key expires before an old message can return, the replay will be treated as a new event and may double-count.
</details>

**Question 10.** Can `LOCAL_QUORUM` replace `IF NOT EXISTS` for exact deduplication?

<details>
<summary>Suggested Answer</summary>

No. Regular consistency only controls replica acknowledgment; it does not enforce an atomic “ID does not exist yet” condition.
</details>

**Question 11.** Do canonical LWT deduplication and projecting to another table form a two-table transaction?

<details>
<summary>Suggested Answer</summary>

No. Crashing between steps leaves a dual-write gap; durable replay/outbox/progress tracking and idempotent projections are needed for recovery.
</details>

**Question 12.** When should you avoid using a counter column to count events?

<details>
<summary>Suggested Answer</summary>

Whenever each event must be counted exactly once under a business contract and the pipeline does not already guarantee deduplicated aggregation. Counter increments are not idempotent; retries double-count.
</details>

## 42. Pre-Production Review Checklist

1. Is **event identity** defined and kept stable across retries?
2. Are **late**, **out-of-order**, **duplicate**, and **correction** events handled separately?
3. Are event-time timezones and source clock quality clear?
4. Are buckets computed from event time rather than ingestion time?
5. Does the history primary key include event ID to prevent same-millisecond collisions?
6. Do range queries supply the full partition key and bound fan-out across buckets?
7. Are LWT/identity authorities used if strict deduplication is required?
8. Are **same ID, different payload hash** conflicts detected?
9. Are **claim timeout unknown** states handled instead of assuming `false`?
10. Can the pipeline **replay/reconcile** after crashes between claim and projection?
11. Is the exact broker/HTTP `ack` point clearly defined?
12. Are aggregates/counters protected against double-counting on redelivery?
13. Does latest state use ordering keys/CAS so old events never overwrite newer state?
14. Can source sequences reset; if so, are epochs/generations tracked?
15. Are watermarks/allowed lateness defined for overdue events?
16. Is there a correction/retraction policy once aggregates are published?
17. Are TTL/retention aligned to event time vs. ingestion time and matched to the dedup horizon?
18. Is there a repair/tombstone plan without lowering `gc_grace_seconds` to “fix duplicates”?
19. In multi-DC setups, do writer ownership and serial consistency match invariants?
20. Is tenant authorization enforced on both ingest and read paths?
21. Are concurrency, batch sizes, bucket sizes, and query pages/bytes bounded?
22. Do integration tests cover all failure modes from Section 35?
23. Are **lag, duplicates, conflicts, unknowns, recovery backlog, late corrections, and p99** monitored?
24. Do operations runbooks explain how to reconcile discrepancies across history/summary/latest?

## 43. Key Takeaways

- **Event time differs from ingestion time**, processing time, and Cassandra write timestamp. History buckets should follow **event occurrence time** and your product's timezone policy.
- **Late does not mean duplicate**, and **out-of-order does not mean erroneous**. Distinguish each case cleanly.
- **A stable event ID across retries** is the foundation of deduplication; same ID with a different payload requires a conflict/revision policy.
- **History keys combining event time and event ID** prevent same-millisecond collisions, without automatically deduplicating the entire pipeline.
- **`INSERT ... IF NOT EXISTS`** on a canonical ID protects claims, yet `[applied] = false` must be interpreted properly and **timeouts do not mean `false`**.
- **Claiming in one table and writing history/aggregates in another is not an ACID transaction.** Design durable replay, idempotent projections, and reconciliation for dual-write gaps.
- **Counter increments are not idempotent**, so broker redeliveries can double-count even when the history table holds only one row.
- **Latest state must use ordering/versions/CAS**; Cassandra last-write-wins never compares `eventTime`/`sourceSequence` automatically.
- **Watermarks are policy thresholds**, not guarantees that older events will stop arriving; late events need drop/history-only/recompute/correction rules.
- **TTLs apply per mutation/write, not automatically from event time.** The dedup horizon must cover replays, offline devices, and backfills.
- **Spring Data Cassandra mapping, Repositories, and `CassandraTemplate` do not alter Cassandra semantics.** Partition design, LWTs, consistency, and recovery determine data correctness.

### References

- [Apache Cassandra – Data Modeling](https://cassandra.apache.org/doc/stable/cassandra/developing/data-modeling/intro.html)
- [Apache Cassandra – CQL Data Definition](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/ddl.html)
- [Apache Cassandra – CQL Data Manipulation](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html)
- [Apache Cassandra – CQL Consistency](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/consistency.html)
- [Apache Cassandra – Storage Engine](https://cassandra.apache.org/doc/stable/cassandra/architecture/storage-engine.html)
- [Apache Cassandra Java Driver – Prepared Statements](https://apache.github.io/cassandra-java-driver/4.18.0/core/statements/prepared/)
- [Apache Cassandra Java Driver – Paging](https://apache.github.io/cassandra-java-driver/4.18.0/core/paging/)
- [Apache Cassandra Java Driver – Consistency](https://apache.github.io/cassandra-java-driver/4.18.0/core/consistency/)
- [Spring Data for Apache Cassandra – Object Mapping](https://docs.spring.io/spring-data/cassandra/reference/object-mapping.html)
- [Spring Data for Apache Cassandra – CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html)
- [Spring Data for Apache Cassandra – Repository Query Methods](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/query-methods.html)
