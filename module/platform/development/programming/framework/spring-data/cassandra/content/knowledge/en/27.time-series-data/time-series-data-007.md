# Retention-Policy TTLs and Data of Varying Ages

Time-series data grows continuously every minute, second, or event. A learning platform might record progress, learner activities, classroom device metrics, lecture logs, and operational signals. Not all data should live forever: temperature readings might only be needed for 30 days, diagnostic payloads for 3 days, while reporting events may need 12 months or longer.

**Apache Cassandra** provides **Time To Live (TTL)** so a value automatically expires after a specified number of seconds. However, TTL is **not** an immediate physical purge mechanism, nor does it automatically match the “age of an event” stored in a `timestamp` column. In particular, when data has **varying ages**—newly generated, late-arriving, historical backfills, columns with separate lifetimes, or multiple retention policies in the same table—how TTL is set impacts read correctness, tombstones, compaction, storage cost, and performance.

This lesson belongs to the **Time-Series Data** chapter of the **SPRING_DATA_CASSANDRA** module. The module scope covers accessing Apache Cassandra with Spring Data Cassandra via entity mapping, repositories, `CassandraTemplate`, and CQL; learning query-driven table design, partition keys, consistency, paging, and performance control in distributed data systems. This lesson focuses on **“Retention-Policy TTLs and Data of Varying Ages”**: choosing the retention anchor timestamp, applying TTL to new and historical data, selecting suitable schemas/compaction, observing behavior, and testing against real Cassandra.

> **Core principle:** clearly separate **when the event occurred**, **when it was received/written to Cassandra**, **the mutation's write timestamp**, and **when a value's TTL expires**. Choosing the wrong timestamp anchor can cause late data to live past policy limits or still-needed data to expire prematurely.

## 1. Learning Objectives

After this lesson, you can:

1. Explain TTL as **the lifetime of a written value**, not inherently a deadline computed from a clustering column.
2. Distinguish `event_time`, `ingested_at`, `WRITETIME(column)`, and `TTL(column)`.
3. Define retention policies **from ingest time** vs. **from event occurrence time**.
4. Properly handle **late-arriving**, **backfill**, and **replay** events without accidentally extending data lifetimes.
5. Write `INSERT ... USING TTL`, `UPDATE ... USING TTL`, and read `TTL(column)` in CQL.
6. Understand table-level `default_time_to_live`, how it differs from explicit TTL, and the meaning of `TTL 0`.
7. Distinguish regular columns in the same row having different TTLs vs. whole-row expiration.
8. Design tables with **time buckets** and multiple retention tiers, avoiding oversized partitions.
9. Understand the roles of **tombstones, `gc_grace_seconds`, repair, compaction**, and TWCS.
10. Implement TTL writes via the Java Driver in a Spring Data Cassandra application.
11. Structure queries/paging so reads do not repeatedly traverse expired data.
12. Create integration tests and a migration/rollout plan for retention policy changes.

## 2. Scenario: Classroom Device Telemetry

A classroom operations platform receives telemetry from devices every minute. Each event includes:

- `tenant_id`: owning organization.
- `device_id`: device.
- `recorded_at`: when the measurement occurred at the source.
- `event_id`: stable identifier for the measurement.
- `temperature_c`: temperature.
- `battery_pct`: battery percentage.
- `alert_code`: alert code.
- `raw_payload`: potentially large diagnostic payload string.

Example product requirements:

| Data | Policy | Purpose |
| --- | --- | --- |
| Raw diagnostic payload | Retain at most **3 days from event occurrence** | Troubleshoot recent faults |
| General telemetry metrics | Retain **30 days from event occurrence** | Recent charts and analytics |
| Daily summaries | Retain **365 days** | Long-term reporting |
| Device catalog and access permissions | Not subject to this TTL | Operational metadata |

These numbers merely illustrate design trade-offs; real policies must be determined from product, legal, security, and cost requirements.

### 2.1. Daily Device Time-Series Table

```sql
CREATE TABLE IF NOT EXISTS learning.telemetry_by_device_day (
    tenant_id uuid,
    device_id uuid,
    bucket_day date,
    recorded_at timestamp,
    event_id uuid,
    temperature_c double,
    battery_pct int,
    alert_code text,
    raw_payload text,
    PRIMARY KEY ((tenant_id, device_id, bucket_day),
                 recorded_at, event_id)
) WITH CLUSTERING ORDER BY (recorded_at DESC, event_id ASC);
```

Key breakdown:

| Column | Role | Reason |
| --- | --- | --- |
| `tenant_id` | Partition key 1 | Isolate tenant data |
| `device_id` | Partition key 2 | Single-device read path |
| `bucket_day` | Partition key 3 | Partition by day to bound partition size |
| `recorded_at` | Clustering 1 | Order newest measurements first |
| `event_id` | Clustering 2 | Distinguish measurements sharing a timestamp |
| Measurement/alert columns | Regular columns | Can receive per-write TTLs |

With this schema, two records for the same device on different `bucket_day` values belong to **two different partitions**. A query reading one day must bind the full `(tenant_id, device_id, bucket_day)`.

### 2.2. Valid Query

```sql
SELECT recorded_at, event_id, temperature_c,
       battery_pct, alert_code
FROM learning.telemetry_by_device_day
WHERE tenant_id = ?
  AND device_id = ?
  AND bucket_day = ?
  AND recorded_at >= ?
  AND recorded_at < ?;
```

This query follows a known partition + clustering range read path. It is not a cluster-wide scan. However, **having the right partition key alone does not eliminate read overhead** if partitions become too hot or accumulate heavy TTL tombstones.

## 3. Four Timestamps Never to Mix Up

A telemetry event arriving at 10:00 that occurred at 09:00 carries multiple distinct timestamps:

```text
recorded_at / event time:
    2026-11-25 09:00:00 UTC

received_at / ingestion time:
    2026-11-25 10:00:00 UTC

write timestamp of temperature_c:
    microseconds since Unix epoch used for Cassandra LWW

TTL / expiration:
    remaining lifetime in seconds for the written value
```

| Concept | Where Stored? | Used For? |
| --- | --- | --- |
| **Event time** | `recorded_at` column | Sorting/querying by business occurrence time |
| **Ingestion time** | Metadata/logs or another regular column | Tracking processing lag and ingest-anchored retention |
| **Write timestamp** | Cassandra mutation metadata; readable via `WRITETIME(column)` for supported columns | Last-write-wins reconciliation across replicas/cells |
| **TTL/expiration** | Value liveness/expiration metadata | Determining when a value stops being readable as live data |

CQL `timestamp` represents a data point-in-time (typically millisecond resolution), whereas `WRITETIME` returns **microseconds since the Unix epoch** for a regular column. `TTL(column)` returns **remaining seconds**, not an epoch timestamp.

### 3.1. Writing at 10:00 Does Not Make Event Time 10:00

If a measurement with `recorded_at=09:00` arrives late and is written at 10:00, its clustering key remains **09:00**. A default TTL attached to the 10:00 write does not automatically know about a “retain 30 days from 09:00” policy.

This is the single most critical distinction when data has varying ages.

### 3.2. Write Timestamp Is Not TTL

A column can have:

```text
recorded_at = 2026-11-25T09:00:00Z
WRITETIME(temperature_c) = 1795597200000000
TTL(temperature_c) = 2591990 seconds
```

Numbers are illustrative only. `WRITETIME` reflects the mutation version; `TTL` reflects remaining lifetime. Never infer retention policy from only one of them.

## 4. How Cassandra TTL Works

When executing a TTL-enabled mutation, Cassandra stores an expiration deadline alongside the written values. Once expired, those values **are no longer treated as live data** in queries. However, the data and expiration markers can persist in SSTables until eligible for cleanup.

General flow:

```mermaid
flowchart TD
    A["App writes value with TTL=N seconds"] --> B["Cassandra stores value and expiration metadata"]
    B --> C{"TTL still valid?"}
    C -->|Yes| D["Value is live on read"]
    C -->|No| E["Value expired; handled under deletion/tombstone semantics"]
    E --> F["Read path reconciles old data/tombstones"]
    F --> G["Compaction when safety conditions met"]
    G --> H["Eligible for physical reclamation"]
```

Three points to keep in mind:

1. **TTL is in seconds**, not milliseconds.
2. TTL applies to **the values/cells written** by a statement, not automatically to the whole keyspace.
3. **Logical expiration differs from immediate physical reclamation.** Tombstones, replication, repair, and compaction still matter.

### 4.1. When Does TTL Start Counting?

Normally, TTL begins at **mutation write time**, rather than counting automatically from `recorded_at`. When retention must follow event time, the application must compute **remaining TTL** from the business deadline before writing, or choose an alternative storage approach.

### 4.2. Primary Keys Do Not “Have TTLs on Their Own”

`tenant_id`, `device_id`, `bucket_day`, `recorded_at`, and `event_id` define row identity and query routing. Never assume key columns carry TTLs independently in the same way regular values do.

A row can retain only a subset of its values if regular columns have different lifetimes. Whether a row remains visible depends on row liveness info and written mutations; avoid using row counts alone to measure exact live cell counts.

### 4.3. TTL and Counters Are Separate Mechanisms

Counter columns do not support TTLs like regular columns. If you need daily event counts that expire automatically, consider normal/summary table models, time buckets, and retention workflows; never run `UPDATE counter ... USING TTL`.

## 5. CQL: Writing with Explicit TTL

`INSERT` syntax:

```sql
INSERT INTO learning.telemetry_by_device_day (
    tenant_id, device_id, bucket_day,
    recorded_at, event_id,
    temperature_c, battery_pct, alert_code
) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
USING TTL ?;
```

The final parameter is **TTL in seconds**, e.g.:

```text
3 days  = 3 * 24 * 3600  = 259200 seconds
30 days = 30 * 24 * 3600 = 2592000 seconds
```

If a fresh measurement arrives right as it occurs, `USING TTL 2592000` roughly equals “retain 30 days from the event”. That equivalence breaks down whenever **events arrive late**.

### 5.1. `UPDATE` with TTL

A single regular column can be updated with its own lifetime:

```sql
UPDATE learning.telemetry_by_device_day
USING TTL ?
SET raw_payload = ?
WHERE tenant_id = ?
  AND device_id = ?
  AND bucket_day = ?
  AND recorded_at = ?
  AND event_id = ?;
```

Only the values written by this mutation receive that TTL policy; updating `raw_payload` **does not reset** the lifetime of `temperature_c` if that statement does not write `temperature_c`.

### 5.2. Reading Current TTL

```sql
SELECT recorded_at,
       event_id,
       temperature_c,
       TTL(temperature_c) AS temperature_ttl_seconds,
       raw_payload,
       TTL(raw_payload) AS payload_ttl_seconds,
       WRITETIME(temperature_c) AS temperature_write_ts
FROM learning.telemetry_by_device_day
WHERE tenant_id = ?
  AND device_id = ?
  AND bucket_day = ?
  AND recorded_at = ?
  AND event_id = ?;
```

Meaning:

- `TTL(temperature_c)`: remaining seconds if the value is alive and has a TTL.
- `TTL(raw_payload)`: the payload's own TTL, which may differ from the metric reading.
- `WRITETIME(temperature_c)`: microsecond write timestamp of the readable metric value.
- Do not call `TTL(recorded_at)` expecting to measure lifetime from a primary key; `recorded_at` is a clustering key.
- When a column is absent, expired, or has no TTL, **`NULL` must be interpreted in context**, rather than assuming a single cause.

Never use `TTL(column)` as a deletion audit log: it does not list historical mutations, only the observable TTL state at read time.

### 5.3. Never Use TTL to Substitute for `WHERE`

TTL is not an access path. A query like:

```sql
-- Does not become efficient simply because rows have TTLs.
SELECT *
FROM learning.telemetry_by_device_day
WHERE alert_code = 'OVERHEAT'
ALLOW FILTERING;
```

can still scan broadly and consume heavy resources. To query alerts by status/tenant over time, design a **dedicated read table** for that query or use an appropriate search technology.

## 6. Policy A: Ingestion-Based Retention

This is the simpler policy:

> “Each measurement is retained for **30 days after the service stores it in Cassandra**.”

For an event written at `2026-11-25T10:00Z`:

```text
write/ingestion = 2026-11-25T10:00Z
TTL = 30 days
approx deadline = 2026-12-25T10:00Z
```

The application uses a fixed TTL:

```sql
INSERT INTO learning.telemetry_by_device_day (
    tenant_id, device_id, bucket_day,
    recorded_at, event_id, temperature_c
) VALUES (?, ?, ?, ?, ?, ?)
USING TTL 2592000;
```

### 6.1. Advantages

- Relatively simple configuration.
- Every newly written value shares the same lifetime from ingest.
- Easy to operate for append-only workloads with low transmission lag.
- Appropriate when the true requirement is “retain N days after system ingestion”.

### 6.2. Limitations

An event that occurred **30 days ago** but is backfilled today will still live another **30 days** from ingestion. If the legal/business policy is “never retain data longer than 30 days from occurrence”, this violates policy.

Example:

```text
event time  = 2026-10-26
ingest time = 2026-11-25
TTL         = 30 days

Approx expiration = 2026-12-25
Approx event age at expiration = 60 days.
```

Ingestion-based policy **is not wrong**, provided it is named accurately and matches the real requirement.

## 7. Policy B: Event-Based Retention

A different requirement:

> “Each measurement is only accessible for **30 days from `recorded_at`**, regardless of whether it arrives early or late.”

Definition:

```text
expiresAt = recordedAt + retentionDuration
remainingTTL = expiresAt - timeOfWrite
```

When writing to Cassandra, compute **remaining TTL seconds**. If the deadline has already passed, **do not write that value** into this retention table.

### 7.1. Example: Arriving 2 Days Late

```text
recorded_at = 2026-11-23T10:00:00Z
ingested_at = 2026-11-25T10:00:00Z
retention   = 30 days

expires_at  = 2026-12-23T10:00:00Z
remaining   = 28 days
USING TTL   ≈ 2419200 seconds
```

Using a full 30-day TTL on a late event extends retention two days beyond policy.

### 7.2. Example: Already-Expired Event

```text
recorded_at = 2026-10-01T10:00:00Z
ingested_at = 2026-11-25T10:00:00Z
retention   = 30 days

expires_at  = 2026-10-31T10:00:00Z
remaining   = negative
```

If policy requires dropping after 30 days, the application **skips the expired measurement** or routes it to an authorized archive store, instead of passing a negative TTL or substituting a fresh positive TTL.

### 7.3. Why Must This Be Calculated in the Application Layer?

CQL `USING TTL` takes a number of seconds and cannot reference the clustering key `recorded_at` to calculate expiration automatically. The application, ingestion pipeline, or batch processor must translate business policy into concrete TTL seconds.

### 7.4. Precision and Clock Skew

TTL uses whole seconds while `Instant` has nanosecond precision; choose a rounding rule when converting. App, coordinator, and replica clocks can also drift.

Therefore:

- Inject a testable `Clock`.
- Standardize timestamp handling on UTC.
- Define rounding up/down to seconds explicitly.
- Allow appropriate tolerance if the business needs exact expiration times.
- Never promise TTL enforces millisecond-accurate physical deletion.
- If strict deletion mandates apply, add access-control/physical-deletion layers, backup retention, and auditing.

## 8. Java Helper to Compute Remaining TTL from Deadline

A helper using `java.time`:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;
import java.util.OptionalInt;

public final class RetentionTtlPolicy {

    private RetentionTtlPolicy() {}

    /**
     * TTL calculated from event time. If already expired, do not write.
     *
     * policyMaxSeconds must fit the Cassandra version and
     * configured product retention limits.
     */
    public static OptionalInt remainingTtlSeconds(
            Instant recordedAt,
            Duration retention,
            Clock clock,
            int policyMaxSeconds) {

        Objects.requireNonNull(recordedAt, "recordedAt");
        Objects.requireNonNull(retention, "retention");
        Objects.requireNonNull(clock, "clock");

        if (retention.isNegative() || retention.isZero()) {
            throw new IllegalArgumentException(
                "retention must be positive");
        }
        if (policyMaxSeconds < 1) {
            throw new IllegalArgumentException(
                "policyMaxSeconds must be positive");
        }

        Instant expiresAt = recordedAt.plus(retention);
        Duration remaining =
            Duration.between(clock.instant(), expiresAt);

        if (remaining.isZero() || remaining.isNegative()) {
            return OptionalInt.empty();
        }

        // Round up if there are fractional seconds.
        long seconds = remaining.getSeconds();
        if (remaining.getNano() != 0) {
            seconds = Math.addExact(seconds, 1L);
        }

        if (seconds > policyMaxSeconds) {
            throw new IllegalArgumentException(
                "TTL exceeds retention policy maximum");
        }

        return OptionalInt.of(Math.toIntExact(seconds));
    }
}
```

### 8.1. Why Not Multiply Milliseconds by 1,000?

`USING TTL` takes **seconds**, unlike:

- `Instant.toEpochMilli()`: Unix epoch milliseconds.
- `Statement.setQueryTimestamp(long)`: microsecond write timestamp.
- `WRITETIME(column)`: microseconds.
- `TTL(column)`: remaining seconds.

Never pass an epoch timestamp or microseconds into a TTL parameter. Passing `expiresAt.toEpochMilli()` as TTL requests an enormous lifetime and may be rejected by the server.

### 8.2. Why Is `OptionalInt.empty()` Not `TTL=0`?

In the helper, `OptionalInt.empty()` means **deadline already passed → skip mutation**. It does not mean sending `USING TTL 0`.

Depending on version/configuration, `TTL 0` **clears/overrides TTL so the value never expires**, the exact opposite of “already expired, do not store”. Never use `0` as a way to send expired events to Cassandra.

### 8.3. Practical TTL Limits

Cassandra enforces TTL/expiration bounds tied to retention limits and server versions. Notably, versions/distributions handle timestamp limits (including 2038-related overflow/bounds) differently.

Set `policyMaxSeconds` according to **your data contract and actual cluster limits** rather than assuming every positive `int` is valid across all versions.

## 9. Writing Telemetry with Java Driver in a Spring App

Example DAO using `CqlSession` and `PreparedStatement` so TTL is bound explicitly.

### 9.1. Event Record

```java
import java.time.Instant;
import java.util.UUID;

public record TelemetryEvent(
        UUID tenantId,
        UUID deviceId,
        Instant recordedAt,
        UUID eventId,
        double temperatureC,
        Integer batteryPct,
        String alertCode) {
}
```

`bucketDay` is derived from `recordedAt` in UTC, not from the server's receive date when the table partitions by event day.

### 9.2. DAO with Event-Time-Based TTL

```java
import java.time.Clock;
import java.time.Duration;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.Objects;
import java.util.OptionalInt;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

public final class TelemetryRetentionDao {

    private static final int MAX_POLICY_TTL_SECONDS =
        30 * 24 * 3600;

    private final CqlSession session;
    private final Clock clock;
    private final PreparedStatement insert;

    public TelemetryRetentionDao(CqlSession session, Clock clock) {
        this.session = Objects.requireNonNull(session);
        this.clock = Objects.requireNonNull(clock);

        this.insert = session.prepare("""
            INSERT INTO learning.telemetry_by_device_day (
                tenant_id, device_id, bucket_day,
                recorded_at, event_id, temperature_c,
                battery_pct, alert_code
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            USING TTL ?
            """);
    }

    /** false = event already past retention, not written. */
    public boolean insertIfWithinRetention(
            TelemetryEvent event) {

        Objects.requireNonNull(event, "event");
        Objects.requireNonNull(event.tenantId());
        Objects.requireNonNull(event.deviceId());
        Objects.requireNonNull(event.recordedAt());
        Objects.requireNonNull(event.eventId());

        OptionalInt ttl =
            RetentionTtlPolicy.remainingTtlSeconds(
                event.recordedAt(),
                Duration.ofDays(30),
                clock,
                MAX_POLICY_TTL_SECONDS
            );

        if (ttl.isEmpty()) {
            return false;
        }

        LocalDate day = event.recordedAt()
            .atZone(ZoneOffset.UTC)
            .toLocalDate();

        session.execute(insert.bind(
            event.tenantId(),
            event.deviceId(),
            day,
            event.recordedAt(),
            event.eventId(),
            event.temperatureC(),
            event.batteryPct(),
            event.alertCode(),
            ttl.getAsInt()
        ));

        return true;
    }
}
```

This is an illustrative DAO inside Spring Boot; `CqlSession` and `Clock` should be managed via dependency injection/application lifecycle. DTOs need authorization, validation, and null-field policies in the service layer.

### 9.3. Details to Control

1. `eventId` is **stable across retries**; never generate a fresh UUID when the same event is resent.
2. `bucket_day` uses **UTC event time** consistently across writers and readers.
3. TTL is computed at write time from an **immutable deadline**.
4. Before sending, verify the event is **not already expired**.
5. If an event already exists, a replayed mutation can alter write timestamps/TTLs on the written columns.
6. `null` in optional fields must not be blindly assumed to mean “leave untouched” across all CQL write paths.
7. Writing to multiple projection tables requires idempotency/reconciliation; matching TTLs do not create a multi-table transaction.
8. The example uses the synchronous API for clarity; in WebFlux/async pipelines, switch to `executeAsync` or an appropriate adapter so event loops are never blocked.

### 9.4. Why Returning Only a Boolean Is Not Enough for Production

`false` indicates “the event expired and was skipped per policy”. However, Cassandra errors such as timeouts, unavailability, or schema mismatches **are not equivalent reasons** to return `false`.

In real systems, use a clearer result type, such as:

```java
public enum IngestOutcome {
    WRITTEN,
    EXPIRED_SKIPPED
}
```

Exceptions should propagate or be handled per error policy rather than swallowed as “expired”. On retries, preserve the event ID and expiration deadline.

## 10. Data of Varying Ages: Same TTL or Different TTL?

Consider three events all received at `2026-11-25T10:00Z`:

| Event | `recorded_at` | Age at Ingest | 30-Day Ingest-Based TTL | 30-Day Event-Based Remaining TTL |
| --- | --- | --- | --- | --- |
| A | 2026-11-25T09:59Z | 1 minute | 30 days | ~29 days 23 hours 59 minutes |
| B | 2026-11-20T10:00Z | 5 days | 30 days | 25 days |
| C | 2026-10-01T10:00Z | Over 30 days | 30 days | **Already expired; skip** |

If the contract is “retain 30 days from event time”, using a fixed 30-day TTL for A, B, and C breaks policy. Specifically, C would stay alive for 30 extra days despite already being past retention.

### 10.1. Do Not Fix Policy by Changing the Clustering Key

Replacing `recorded_at` with ingestion time misplaces events B and C on charts, breaks business semantics, and confuses pagination. If both timestamps are needed, **store them separately**; never falsify event time just to make TTLs line up.

### 10.2. Very Late Data Still Within Retention

When an event has only a few seconds left before expiration, you can:

- Write it with a deliberate minimum TTL (e.g., 1 second) if short-lived visibility is still needed.
- Skip it below a **minimum processing threshold** (documented policy) if write/tombstone cost is unjustified.
- Route it to a separate audit pipeline if recording is mandatory.

Never arbitrarily set a 30-day TTL just because remaining TTL is near zero—that is an **unauthorized retention extension**.

### 10.3. Multi-Month Backfills

A backfill job should classify records:

```text
eventTime >= now - 30 days:
    compute remaining TTL and write.

eventTime < now - 30 days:
    do not write to the 30-day retention table.

eventTime covered by 365-day reporting policy:
    write to summary table / longer-retention tier if appropriate.
```

**“Importing a history file into Cassandra” does not mean inserting every row blindly.** The pipeline must enforce retention policies before sending mutations.

## 11. Different TTLs Across Columns in the Same Row

Cassandra allows regular values to have distinct lifetimes when written by separate mutations or separate statements.

For example:

- `temperature_c` and `battery_pct`: 30 days.
- `raw_payload`: 3 days.
- `alert_code`: 30 days.

### 11.1. INSERT Metrics with 30-Day TTL

```sql
INSERT INTO learning.telemetry_by_device_day (
    tenant_id, device_id, bucket_day,
    recorded_at, event_id,
    temperature_c, battery_pct, alert_code
) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
USING TTL ?;
```

The TTL parameter is the **remaining 30-day TTL from event time**, not always `2592000`.

### 11.2. UPDATE Payload with 3-Day TTL

```sql
UPDATE learning.telemetry_by_device_day
USING TTL ?
SET raw_payload = ?
WHERE tenant_id = ?
  AND device_id = ?
  AND bucket_day = ?
  AND recorded_at = ?
  AND event_id = ?;
```

The TTL parameter is the **remaining 3-day TTL from the same event time**. If `raw_payload` is already past expiration at ingest, **skip this UPDATE**.

### 11.3. Reading After Four Days

Assuming all columns were written under policy deadlines with no further updates:

```text
Time T = event time + 4 days:

temperature_c: live (30-day policy).
battery_pct:   live (30-day policy).
alert_code:    live (30-day policy).
raw_payload:   expired (3-day policy).
```

A `SELECT *` returns the same logical row with `raw_payload` no longer holding a readable value. **Never assume a row vanishes as soon as its shortest-TTL column expires.**

### 11.4. Why Care About Row Liveness?

Cassandra tracks row and cell liveness depending on mutation types. When columns have differing TTLs, a row can return a partial subset of fields later on.

This impacts:

- Java DTOs using primitive `double`/`int` unable to represent null.
- APIs assuming every field is always present.
- Mapper validation rules.
- Narrow projection queries selecting only a few columns.
- Observed live row counts and expired cells/tombstones scanned.

Use wrapper types `Double`/`Integer` wherever fields can expire and document the contract clearly. Never mask **“no data”** with default `0` values that look like **“measured 0”**.

## 12. TTL Behavior Across `INSERT`, `UPDATE`, and Re-Writes of Old Data

TTL **binds to the values written by each mutation**, so seemingly small updates can extend expiration.

### 12.1. Updating One Column with a New TTL

```sql
UPDATE learning.telemetry_by_device_day
USING TTL 259200
SET raw_payload = ?
WHERE tenant_id = ?
  AND device_id = ?
  AND bucket_day = ?
  AND recorded_at = ?
  AND event_id = ?;
```

This gives the new `raw_payload` value a TTL of **3 days from the new mutation**, unaware that the original payload was created three days earlier.

If retention follows event time, **recompute remaining TTL**. Never call a `refreshPayload(...)` helper with a hardcoded TTL unless extending retention is intended.

### 12.2. `UPDATE` Leaving Other Columns Untouched

Updating `alert_code`:

```sql
UPDATE learning.telemetry_by_device_day
USING TTL ?
SET alert_code = ?
WHERE tenant_id = ?
  AND device_id = ?
  AND bucket_day = ?
  AND recorded_at = ?
  AND event_id = ?;
```

This does not alter the TTL of `temperature_c` or `raw_payload` because those columns are not rewritten.

### 12.3. Writing `NULL` Can Create Tombstones

A PATCH request omitting `raw_payload` **differs** from a request deleting `raw_payload`. If code executes:

```sql
UPDATE learning.telemetry_by_device_day
SET raw_payload = null
WHERE tenant_id = ?
  AND device_id = ?
  AND bucket_day = ?
  AND recorded_at = ?
  AND event_id = ?;
```

Cassandra treats that as deletion semantics and writes a tombstone. Never pass `NULL` to mean “unchanged”. When omitting fields, issue `UPDATE` for only modified columns or use UNSET via supported driver APIs.

### 12.4. Replaying the Same Key Does Not Automatically Preserve the Original TTL

If every re-ingest runs `USING TTL 2592000`, rows sharing an event ID can get **extended by another 30 days** on every replay. When policy mandates an immutable deadline:

- Compute `expiresAt` from `recordedAt` and retention.
- Recompute remaining TTL on every execution.
- Keep primary keys/event IDs stable.
- Maintain dedup/checkpoints if retries/backfills have side effects.
- Watch write timestamps/TTLs if multiple writers race.

## 13. Table-Level `default_time_to_live`

Cassandra supports the `default_time_to_live` table option to set a default TTL for values written into that table.

Example telemetry table where **all values** default to 30 days **from write time**:

```sql
CREATE TABLE IF NOT EXISTS learning.telemetry_30d_by_device_day (
    tenant_id uuid,
    device_id uuid,
    bucket_day date,
    recorded_at timestamp,
    event_id uuid,
    temperature_c double,
    battery_pct int,
    PRIMARY KEY ((tenant_id, device_id, bucket_day),
                 recorded_at, event_id)
) WITH CLUSTERING ORDER BY (recorded_at DESC, event_id ASC)
  AND default_time_to_live = 2592000;
```

When an INSERT/UPDATE omits a TTL, written values inherit the **table's default TTL** per Cassandra's rules/version.

### 13.1. Table Default TTL Does Not Understand Event Time

`default_time_to_live = 2592000` is a **fixed number of seconds**. It does not compare `recorded_at` against today's date to reject overdue events.

If the table receives late data:

```text
recordedAt = 2026-10-01
writeAt    = 2026-11-25
table default TTL = 30 days

Retained from write => may stay alive until late December,
even though by event time it is past 30 days.
```

Thus, for **event-time retention**, compute TTL explicitly or separate pipelines/schemas so the semantics hold.

### 13.2. Explicit TTL vs. Default TTL

A statement with `USING TTL N` can **override the table default TTL** for values written by that statement, per CQL rules and version. Verify actual behavior when mixing default TTL with multiple writer types.

### 13.3. `TTL 0` Does Not Mean “Expire Immediately”

```sql
-- WARNING: never use this to mark an event as already expired.
INSERT INTO learning.telemetry_30d_by_device_day (
    tenant_id, device_id, bucket_day,
    recorded_at, event_id, temperature_c
) VALUES (?, ?, ?, ?, ?, ?)
USING TTL 0;
```

In standard Cassandra CQL semantics, **`TTL 0` removes/disables TTL** on the written values, including overriding a table's default TTL. It **does not** mean retain for 0 seconds and delete immediately.

Therefore:

- Event past deadline → **skip the mutation**.
- Data intended to live forever → only then consider `TTL 0` with explicit policy approval.
- Changing default TTL → migrate config/DDL and audit write paths.

Never substitute `0` for `OptionalInt.empty()` from Section 8's helper.

### 13.4. Changing Default TTL Does Not Rewrite History

Altering `default_time_to_live` on a table does not cause Cassandra to scan and rewrite TTLs of existing data. It only affects the default for subsequent mutations; previously written TTLs/expirations remain per-value metadata.

Changing historical retention is a **migration policy**, not a single `ALTER TABLE` command.

## 14. Multiple Data-Age Tiers: When to Split Tables?

There are two main approaches.

### 14.1. Single Table with Per-Column TTLs

Suited when:

- Columns are frequently read together.
- Lifetime differences are straightforward.
- Queries share the same partition key and event time.
- Short-lived columns turning null/missing is acceptable.
- Tombstones/compaction with mixed TTLs have been benchmarked.

Drawback: a single logical row holds multiple expiration deadlines, SSTables rarely become “fully expired” cleanly, and reads may traverse many expired cells.

### 14.2. Splitting Tables by Retention Class

Example:

```sql
CREATE TABLE IF NOT EXISTS learning.telemetry_core_30d (
    tenant_id uuid,
    device_id uuid,
    bucket_day date,
    recorded_at timestamp,
    event_id uuid,
    temperature_c double,
    battery_pct int,
    alert_code text,
    PRIMARY KEY ((tenant_id, device_id, bucket_day),
                 recorded_at, event_id)
) WITH CLUSTERING ORDER BY (recorded_at DESC, event_id ASC);

CREATE TABLE IF NOT EXISTS learning.telemetry_payload_3d (
    tenant_id uuid,
    device_id uuid,
    bucket_day date,
    recorded_at timestamp,
    event_id uuid,
    raw_payload text,
    PRIMARY KEY ((tenant_id, device_id, bucket_day),
                 recorded_at, event_id)
) WITH CLUSTERING ORDER BY (recorded_at DESC, event_id ASC);
```

Benefits:

- Each table has a cleaner TTL policy and lifecycle.
- Queries that do not need payloads skip the payload table entirely.
- Easier to tune compaction strategies per table.
- Prevents expired payloads from cluttering core-data read paths.
- Easier to enforce distinct retention/security rules.

Trade-offs:

- Write amplification: one event writes to two tables.
- APIs must join in the application when both core fields and payload are needed.
- Two tables **do not automatically form an ACID transaction** across partitions.
- Requires idempotency/reconciliation when only one write succeeds.
- Additional schemas, monitoring, migrations, and storage overhead.

There is no rule saying “different TTLs always require splitting tables”. Decide from **query patterns, data volume, TTL gap, and real benchmarks**.

### 14.3. A 365-Day Summary Table Is a Separate Read Model

Long-term retention tables should store **daily/device aggregates** rather than keeping raw payloads for 365 days when the product only needs overview charts:

```sql
CREATE TABLE IF NOT EXISTS learning.telemetry_daily_rollup (
    tenant_id uuid,
    device_id uuid,
    month_bucket date,
    day date,
    reading_count bigint,
    avg_temperature_c double,
    max_temperature_c double,
    PRIMARY KEY ((tenant_id, device_id, month_bucket), day)
) WITH CLUSTERING ORDER BY (day DESC);
```

This is a regular table holding pre-aggregated values. `reading_count bigint` is **not a counter** and is accurate only if the aggregation pipeline handles completeness properly. Late-arriving source events may require recomputing aggregates or bumping versions; raw data expiring via TTL does not automatically update rollups.

## 15. Time Buckets: Which Partition Holds New vs. Old Data?

`telemetry_by_device_day` places `bucket_day` in the partition key. This helps:

- Bound event counts per partition when event rates are predictable.
- Target the exact partition for a single-day query.
- Avoid reading a device's entire history just to render today.
- Separate cold historical partitions from hot active partitions.
- Build multi-day cursor APIs.

Still, **TTL does not decide the bucket**. Buckets must come from the chosen business timestamp.

### 15.1. Computing the Bucket from Event Time

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;

public static LocalDate eventDayUtc(Instant recordedAt) {
    return recordedAt.atZone(ZoneOffset.UTC).toLocalDate();
}
```

An event occurring at 23:58 UTC that reaches the server the next day still belongs in **the event date's partition**. Using `LocalDate.now()` from the server clock misplaces late data and causes UI queries by `recordedAt` to miss events.

### 15.2. Daily Buckets Are Not Always Small Enough

If a device emits 1 million measurements per day, a daily partition may still grow too large. Consider:

- Hourly buckets.
- Hash-ID sharding for ultra-hot workloads.
- Downsampling frequency.
- Separating raw feeds from aggregates.
- Tightening retention to actual business needs.

Never pick “one hour” or “one day” out of habit. Calculate **event rate × row size × retention**, and measure partition sizes and p95/p99.

### 15.3. Longer Retention May Require Different Partitioning

A 30-day dashboard should not query 30 partitions every time if the UI only wants the 20 latest readings. Read from the newest bucket first and step backward only if short, stopping once enough rows or budget is reached. Long-term reports should read a **rollup table** instead of scanning millions of raw records.

## 16. Paging Across Buckets and TTL-Expired Data

A request:

```http
GET /tenants/T1/devices/D1/telemetry?limit=20&cursor=...
```

may need to gather 20 recent measurements across multiple daily buckets.

Flow:

1. Determine today or the validated starting day.
2. Query that day's partition with an appropriate `LIMIT`/page size.
3. If more live rows are needed, fetch the next page of **the same bucket** using its paging state.
4. Once that bucket is exhausted, move to the previous bucket.
5. Do not read past the permitted retention horizon.
6. Stop upon collecting 20 results or reaching the cost/deadline budget.
7. Return an application cursor containing the bucket date, paging state, and query identity.

### 16.1. Never Reuse Raw Paging State Across Two Buckets

Cassandra paging state is bound to a specific query and bind values. When `bucket_day` shifts from `2026-11-25` to `2026-11-24`, that is **a different partition**.

**Never pass bucket A's paging state to bucket B.** The HTTP cursor must explicitly manage finishing one bucket and starting the next.

### 16.2. Few Live Rows in a Page Does Not Mean End of Data

TTLs can leave a page with very few live rows while Cassandra skips tombstones. Never conclude:

```java
boolean done = items.size() < pageSize;
```

Always check the driver's continuation state, such as `AsyncResultSet.hasMorePages()` or the paging state in synchronous APIs. If a page returns empty while continuation still exists, continue in a controlled loop or return an empty page with a continuation token rather than truncating remaining data.

### 16.3. Never Slice Mid-Page and Emit the Next Page's Token

If a page fetched 50 rows, yet the HTTP response returns 20 and saves the raw paging state for the *next* page, the remaining 30 rows in the current page are **skipped**.

Build an application cursor that tracks an intra-page buffer/offset, or choose query/page sizes that do not slice mid-page. This is critical when TTL expiration causes live row counts per page to fluctuate.

### 16.4. Paging Does Not Freeze a Snapshot

While a user steps from page 1 to page 2:

- Some columns/rows may expire via TTL.
- New events may arrive.
- Backfills may add rows to older buckets.
- Concurrent updates may alter values.

Paging state does not create an immutable transactional snapshot. When reports require exact historical snapshots, build a separate **business snapshot/read model**.

## 17. Tombstones: The Natural Consequence of TTL

TTL does not erase bytes from SSTables immediately. Once a value expires, Cassandra treats it as deleted data under reconciliation rules.

Example:

```text
Day 1:
  10,000 telemetry values written with 3-day TTL.

Day 4:
  Values expire logically.
  Queries no longer return them as live values.
  Yet SSTables and deletion metadata may still exist on disk.

Later:
  Compaction verifies safety conditions before physically reclaiming space.
```

This explains why:

- Disk usage does not drop instantly when TTL expires.
- `LIMIT 20` queries can still be slow when scanning across many expired cells.
- Tables mixing multiple TTLs can keep SSTables alive longer than expected.
- Read p99 latency can climb as data ages.
- Tombstone warnings are signals to investigate, not bugs solved simply by raising thresholds.

### 17.1. Warning and Failure Thresholds

Standard Cassandra releases configure thresholds such as:

- `tombstone_warn_threshold`.
- `tombstone_failure_threshold`.

Defaults, calculation details, and exact behavior depend on server version and distribution. Never copy numbers blindly from documentation of a different version as production defaults.

When warnings rise, inspect **partition sizes, TTL mixing, compaction strategy, SSTables per read, and access paths** before bumping thresholds.

### 17.2. Do Not Run Manual `DELETE` Jobs After TTL Expiration

A scheduled job doing:

```text
SELECT all rows older than 30 days.
DELETE row by row.
```

rarely reduces cost. It generates **extra delete mutations/tombstones**, extra scans, and write amplification.

Enforce retention at write time, partition data into buckets, and let compaction clean up safely; only run explicit `DELETE`s when required by business/privacy rules and after evaluating the impact.

## 18. `gc_grace_seconds` and Repair: Safety Before Physical Cleanup

In replicated Cassandra clusters, a replica may be offline when data expires or is deleted. If tombstones are purged prematurely before an out-of-date replica syncs, deleted data can **reappear** (*zombie data*).

Scenario:

```mermaid
sequenceDiagram
    participant App as Application
    participant A as Replica A
    participant B as Replica B
    participant C as Replica C

    App->>A: Write event with TTL
    A-->>B: Replicate
    A-->>C: Replicate
    Note over C: C is offline for a period
    Note over A,B: Value expires under deletion semantics
    Note over A,B: Dropping tombstones early is risky
    Note over C: C returns holding stale data
    Note over A,B,C: Safe repair/GC policy required
```

`gc_grace_seconds` governs how long deletion metadata is retained before becoming eligible for cleanup under certain conditions. It is **not** a switch meaning “delete immediately when TTL expires”.

### 18.1. Repair Differs from Compaction

- **Repair:** synchronizes data across replicas, especially recovering missed updates/deletes on offline nodes.
- **Compaction:** merges SSTables and reclaims tombstones/obsolete data when safe.
- **TTL:** specifies when a value stops being live.
- **gc_grace:** protects deletion reconciliation over time and server conditions.

These four mechanisms solve **four distinct problems**.

### 18.2. Do Not Blindly Drop `gc_grace_seconds` to `0`

Lowering `gc_grace_seconds` changes cleanup eligibility while increasing risk whenever a replica misses deletions. Repair-based tombstone GC and version-specific improvements must be evaluated individually.

**Never recommend `gc_grace_seconds = 0` as a blanket setting** for all TTL time-series tables. Consider replication factor, node downtime, repair schedules, backup/restore procedures, and server version.

### 18.3. TTL Does Not Purge Backups

Even after values vanish from live table queries, snapshots, backups, CDC/event logs, external stores, or exported files can still hold copies. When retention is a legal/security obligation, enforce policies across the **entire data lifecycle**, not just CQL `USING TTL`.

## 19. `TimeWindowCompactionStrategy` (TWCS) and Varying-Age Data

**TWCS** is commonly considered for time-series data when:

- Workloads are append-heavy with few updates/deletes to old data.
- Write timestamps track chronological order closely.
- TTLs are fairly uniform per table.
- Expirations align cleanly into time windows.
- Few late-arriving/out-of-order writes overlap across multiple data generations.

Illustrative table options:

```sql
CREATE TABLE IF NOT EXISTS learning.telemetry_twcs_example (
    tenant_id uuid,
    device_id uuid,
    bucket_day date,
    recorded_at timestamp,
    event_id uuid,
    temperature_c double,
    PRIMARY KEY ((tenant_id, device_id, bucket_day),
                 recorded_at, event_id)
) WITH CLUSTERING ORDER BY (recorded_at DESC, event_id ASC)
  AND default_time_to_live = 2592000
  AND compaction = {
      'class': 'TimeWindowCompactionStrategy',
      'compaction_window_unit': 'DAYS',
      'compaction_window_size': '1'
  };
```

Verify exact syntax and options against **your target Cassandra version** before applying in production migrations.

### 19.1. How Does TWCS Help?

TWCS groups SSTables into time windows. For chronological data with uniform TTLs and matching write patterns, SSTables holding entirely expired data can be dropped much more cleanly once safety checks pass.

It generally outperforms time-agnostic strategies **on matching workloads**, though it never guarantees every TTL table shrinks instantaneously after N days.

### 19.2. SSTable “Age” Does Not Follow `recorded_at` Directly

**Never assume TWCS uses the `recorded_at` column to assign windows.** Compaction inspects mutation/SSTable write timestamps and metadata—it is not a scheduler reading clustering keys to group events by business age.

Backfilling last month's events today behaves differently from mutations bearing last month's write timestamp; using client-side custom timestamps also requires testing effects on TWCS, expiration, and LWW.

### 19.3. How Do Mixed TTLs Hinder TWCS?

Suppose an SSTable contains:

```text
50% values with 3-day TTL
50% values with 30-day TTL
```

On day 4, half the values expire while **the other half remains live**. The SSTable is not “fully expired”, preventing whole-SSTable drops that would happen if everything shared a 3-day TTL.

This is why some workloads split **`payload_3d`** and **`core_30d`** into two tables to keep TTLs homogeneous.

### 19.4. Backfills and Updates to Old Data Break Expectations

- Late events written into older daily partitions.
- `UPDATE`s on old cells creating fresh write timestamps.
- Non-TTL rows mixed into a predominantly TTL table.
- Mutations with wildly different TTLs landing in the same SSTables.
- Out-of-order arrivals spanning multiple days.
- Bulk `DELETE`s over old data.

These patterns erode TWCS benefits. Never see “TimeWindow” in the name and assume it is automatically optimal.

### 19.5. Choose Compaction Strategies from Measurements

Compare TWCS against your current strategy (STCS/LCS or version-recommended options) using:

- Read/write p95/p99.
- SSTables per read.
- Disk usage across multiple TTL cycles.
- Pending compaction tasks and I/O.
- Tombstone-scanned distributions.
- Repair duration and lag.
- Late-arrival event rates.
- TTL uniformity inside SSTables.

Never switch strategies cluster-wide or trigger major compactions recklessly in production without a canary and rollback plan.

## 20. Observing TTL and Expiration in Cassandra

CQL can inspect TTLs on regular columns:

```sql
SELECT recorded_at, event_id,
       TTL(temperature_c) AS temp_ttl,
       TTL(raw_payload) AS payload_ttl,
       WRITETIME(temperature_c) AS temp_write_ts
FROM learning.telemetry_by_device_day
WHERE tenant_id = ?
  AND device_id = ?
  AND bucket_day = ?
  AND recorded_at = ?
  AND event_id = ?;
```

### 20.1. Interpreting Results Accurately

| Result | Safe to Infer | Not Safe to Infer |
| --- | --- | --- |
| `temp_ttl = 100` | Value has ~100 seconds remaining at read time | Physical disk bytes will vanish in exactly 100 seconds |
| `temp_ttl = NULL` | No remaining TTL observed for this column in this query | The value definitely never had a TTL |
| `payload_ttl < temp_ttl` | The two columns currently have different lifetimes | Both columns were written in the same mutation |
| `WRITETIME` changed | The winning mutation version changed | Business event time changed |
| Query returns no row | No readable row exists for this query | No tombstones/SSTables/backups remain |

### 20.2. From Metrics to Real Issues

Track:

| Metric | Situation |
| --- | --- |
| Retention-lag / expired-but-present in projections | Another pipeline or read model failed to apply policy |
| Late-arrival age histogram | Many late events leaving short remaining TTLs |
| Rejected-expired events | How many events were skipped as already past retention |
| Per-table TTL distribution | Data with widely varying ages/TTLs |
| Tombstone warnings | Reads traversing excessive expired/deleted values |
| Read latency p95/p99 | Whether mixed TTLs/partitions are slowing hot queries |
| SSTables per read | Multiple overlapping versions requiring reconciliation |
| Compaction backlog | Expired TTL values not being reclaimed efficiently |
| Disk footprint by data age | Whether storage/retention meets targets |
| Repair completion | Whether tombstone GC has a safe foundation |

### 20.3. `nodetool`

On a Cassandra node, you can run:

```text
nodetool tablestats learning.telemetry_by_device_day
nodetool tablehistograms learning telemetry_by_device_day
nodetool compactionstats
```

These commands give node/table-level statistics depending on server version. They do not record per-event history; correlate them with query fingerprints, ingest metrics, and logs.

### 20.4. Never Log Raw Payloads or Raw Paging States

Device/learner payloads may contain sensitive info, and paging tokens can leak internal state. For observability, log low-cardinality query IDs, anonymized tenant categories if needed, TTL policy IDs, latencies, event counts, and error classes.

## 21. Time-Series Retention, Consistency, and Retries

### 21.1. Consistency Does Not Govern Business Expiration

`LOCAL_ONE`, `LOCAL_QUORUM`, and other consistency levels specify replica acknowledgment counts per replication factor and datacenter. They **do not turn** an ingestion-based TTL into an event-based TTL.

With inter-node clock skew, replica lag, or differing write timestamps, brief visibility differences can appear. Sync clocks and pick consistency per SLA, while keeping **expiration deadline logic** explicit at ingestion.

### 21.2. Retries Can Extend TTL

Retrying `INSERT ... USING TTL 2592000` hours later shifts the new expiration deadline relative to the original target. With event-based retention, recompute **remaining TTL** on every attempt from the immutable deadline.

Still, if a mutation with a fresh timestamp races an older mutation or tombstone, LWW and expiration can interact unexpectedly. Never assume “same event ID + same values” guarantees retries are completely free of side effects.

### 21.3. Never Abuse Event Time as Write Timestamp

A common flawed shortcut:

```text
"To make TTL count from event time:
 set USING TIMESTAMP = eventTimeMicros
 and USING TTL = 30 days."
```

Never treat this as a standard way to enforce event-time retention. Write timestamps drive **LWW conflict resolution**, which is separate from expiration policy; historical timestamps can cause backfills to **lose silently to newer versions** and disappear, or interact unpredictably with tombstones/compaction.

A much safer approach is computing **remaining TTL** from `expiresAt` while keeping a clean cluster-wide write timestamp policy.

### 21.4. When High-Precision Retention Deadlines Are Required

TTLs operate in whole seconds and interact with clocks, replication, and compaction. For strict rules like “never return data past time X accurate to the millisecond”, Cassandra TTL alone may be insufficient.

Store/check `expiresAt` in the access layer or apply an authorization/business filter alongside system-wide retention and physical deletion plans. That filter **supplements** TTL rather than replacing long-term physical data lifecycle management.

## 22. Testing TTLs Against Real Cassandra

Mocking repositories cannot simulate Cassandra TTL expiration, tombstones, SSTables, compaction, or consistency. Write **integration tests** against real Cassandra, e.g., via Testcontainers.

### 22.1. Functional Test with Short TTL

Prepare a test table/fixture key:

1. Generate fresh `tenantId`, `deviceId`, and `eventId`.
2. Write `temperature_c` with a short TTL (e.g., 3 seconds).
3. Write `raw_payload` with a shorter or longer TTL.
4. Read `TTL(column)` immediately after writing; verify positive remaining seconds.
5. Poll with a timeout to confirm the expired column no longer has a live value.
6. Confirm the longer-TTL column remains live before its TTL expires.
7. Do not assert SSTable disk size drops immediately on expiration.
8. Clean up fixtures cleanly or use an isolated test keyspace/container.

**Never sleep indefinitely.** If using Awaitility, set bounded timeouts and poll intervals, and avoid asserting exact second-by-second TTL values since OS scheduling and network jitter vary.

### 22.2. Java Driver Test Snippet

Integration test body snippet:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.UUID;

import com.datastax.oss.driver.api.core.cql.SimpleStatement;

UUID tenantId = UUID.randomUUID();
UUID deviceId = UUID.randomUUID();
UUID eventId = UUID.randomUUID();

Instant recordedAt = Instant.parse(
    "2026-11-25T09:00:00Z");
LocalDate day = recordedAt.atZone(ZoneOffset.UTC).toLocalDate();

session.execute(SimpleStatement.newInstance(
    """
    INSERT INTO learning.telemetry_by_device_day (
        tenant_id, device_id, bucket_day,
        recorded_at, event_id, temperature_c
    ) VALUES (?, ?, ?, ?, ?, ?)
    USING TTL ?
    """,
    tenantId, deviceId, day, recordedAt, eventId,
    24.5d, 3
));

// Read TTL(temperature_c) using the full key.
// Poll with timeout until the regular value expires.
// Do not assume SSTables were compacted from SELECT alone.
```

This snippet lives inside a test class providing `session` and schema. A full test needs proper imports, fixtures, and lifecycle hooks; this is not a standalone Java source file.

### 22.3. Testing the Helper with a Fixed `Clock`

`RetentionTtlPolicy` can be unit-tested without Cassandra:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;

Instant now = Instant.parse("2026-11-25T10:00:00Z");
Clock fixed = Clock.fixed(now, ZoneOffset.UTC);

// Event is 2 days old => 28 days remaining TTL.
Instant eventTime = now.minus(Duration.ofDays(2));

int ttl = RetentionTtlPolicy.remainingTtlSeconds(
    eventTime,
    Duration.ofDays(30),
    fixed,
    30 * 24 * 3600
).orElseThrow();

assertThat(ttl).isEqualTo(28 * 24 * 3600);

// Event older than 30 days => skipped.
assertThat(RetentionTtlPolicy.remainingTtlSeconds(
    now.minus(Duration.ofDays(31)),
    Duration.ofDays(30),
    fixed,
    30 * 24 * 3600
)).isEmpty();
```

This assumes AssertJ inside a test method. Using `Clock.fixed` keeps tests deterministic; never use `Thread.sleep` to verify date/duration arithmetic.

### 22.4. Minimum Test Matrix

| Test Case | Outcome to Verify |
| --- | --- |
| Fresh event, 30-day TTL | TTL bound in seconds accurately |
| Event 2 days late | Remaining TTL roughly 28 days |
| Event past 30 days | Not written to retention table |
| Event with only hundreds of ms left | Rounded to seconds per explicit policy |
| 3-day column + 30-day column | Short column expires first; long column stays live |
| Update one column | Does not refresh other columns' TTLs |
| Replay same event ID | No extra row created from shifted primary key |
| Replay days later | Does not extend deadline past policy |
| `TTL 0` with table default TTL | Semantics verified on target server version |
| `default_time_to_live` changed | No assumption that history rewrites automatically |
| Query one bucket | Never reads data from another day |
| Page with few live rows | Continuation handled properly |
| Out-of-order backfill | Clustered by event time, not ingest time |
| TWCS + uniform TTL | Measure SSTables/compaction across realistic cycles |
| TWCS + mixed TTLs | Measure real impact, not just DDL syntax |
| Offline replica / repair | Only test on appropriate multi-node topology |
| Personal data / backups | Review retention beyond Cassandra tables |

### 22.5. Limits of Single-Node Testcontainers

Testcontainers is great for verifying CQL, TTLs, and entity mapping. Still, a single node **cannot fully reproduce**:

- Replication factor > 1 and repairs.
- Clock skew between replicas and coordinators.
- Network partitions.
- Tombstone resurrection scenarios.
- Multi-terabyte production cluster p99s.
- Compaction behavior over months of retention.

Run benchmarks/chaos tests on an isolated cluster with representative topology when evaluating performance and operational safety.

## 23. Migrating When Retention Policies Change

Suppose a system previously retained raw telemetry for **90 days from ingest**, and now wants **30 days from event time**.

Simply updating the `USING TTL` constant in new writers **will not make existing data immediately comply with the new policy**.

A migration requires:

1. Identifying affected tables, event types, and downstream copies.
2. Finalizing the new policy and effective date.
3. Assessing existing data by **event age**: what is already past 30 days?
4. Creating new schemas/retention tables if splitting retention classes.
5. Updating writers/backfills/retries to calculate remaining TTL from event time.
6. Updating readers/cursors so overdue data still physically alive is not returned accidentally.
7. Reconciling data between old and new tables.
8. Planning safe retirement/deletion of legacy data, including snapshots/backups.
9. Testing compaction/repair on representative topology.
10. Rolling out via canary while watching storage, read latency, and warnings.
11. Keeping a rollback plan that does not violate strict retention rules.
12. Documenting policy owners and deadlines.

### 23.1. Do Not Migrate Retention by Updating Every Row Unless Necessary

A full-table scan updating TTL on every cell can cause:

- Massive write amplification.
- Heavy tombstone/compaction pressure.
- Altered write timestamps and LWW outcomes.
- Severe load on hot partitions.
- No transactional rollback across millions of rows.
- Breaking TWCS behavior by rewriting old data.

Consider a **new table + bounded dual-write + controlled backfill + cutover** pattern at large scale. Not every migration needs this; choose based on volume and risk.

### 23.2. Fix Readers Before Physical Cleanup

If retention means “never return expired data to clients”, a transition period may require readers to apply a **business time-bound filter** so legacy live rows under the old TTL are not exposed.

At the same time, handle physical deletion per policy, since “hidden in the API” **does not mean deleted from disk/backups**.

## 24. Common Pitfalls and Fixes

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| Month-old backfilled event lives 30 more days | Fixed ingest-based TTL used | Compute remaining TTL from event time |
| Overdue event gets inserted | Deadline not checked before writing | Skip/route per retention policy |
| `TTL 0` makes values live forever | Confused `0` with immediate expiry | Skip write when deadline passed |
| Payload column expired while metrics remain | Per-cell TTLs differ | Mapper/API handles partial rows |
| Payload lifetime extended on replay | Fixed-TTL `UPDATE` run on every retry | Use immutable deadline / remaining TTL |
| CQL `TTL(recorded_at)` invalid | Calling `TTL` on primary key | Inspect `TTL` on regular columns |
| `WRITETIME` treated as event time | Confused mutation version with business time | Store and query explicit event/ingest time |
| TTL expired yet disk does not shrink | SSTables and compaction/gc-grace | Inspect compaction/repair/tombstones |
| `LIMIT 20` query still slow | Scanning many expired cells/tombstones | Narrow buckets/ranges, fix retention |
| TWCS enabled yet SSTables linger | Mixed TTLs, non-TTL rows, late updates/backfills | Evaluate workload/strategy |
| Partition huge despite TTL | Bucket too wide or high event rate | Smaller buckets / shards / read models |
| Query missing partition key | Wrong access path | Design query-driven table |
| Paging drops rows across buckets | Misusing raw paging state | Cursor manages bucket + paging state |
| Same event lands in two partitions | Bucket derived from ingest time on retry | Standardize on `recordedAt` + UTC |
| `repository.save` applies unexpected TTL | Abstraction/write options diverge from policy | Check real CQL; use explicit TTL |
| Changing default TTL leaves old data untouched | New default does not rewrite history | Plan explicit migration |
| Lowered `gc_grace` to clean faster | Zombie data risk | Review repair, replica downtime, and version |
| Strict retention yet backups keep old records | TTL applied only to main table | Add backup/snapshot deletion policies |
| Counter TTL rejected | Counters do not support TTL | Use regular table / bucket / aggregate |
| Custom write timestamp used to backdate TTL | Confused LWW timestamp with expiration | Compute remaining TTL from deadline |
| Raised tombstone thresholds to silence warnings | Masks real load | Measure read path; fix schema/lifecycle |

### 24.1. Debugging Workflow

1. Confirm whether true policy is **from event time or ingestion time**.
2. Inspect `recorded_at`, write time, and retention class of a concrete event.
3. Check whether CQL uses `USING TTL` or relies on `default_time_to_live`.
4. Query `TTL(column)` and `WRITETIME(column)` on a live regular column.
5. Check whether retries/backfills **extend** expirations.
6. Check whether columns in the same row carry differing TTLs.
7. Measure partition sizes, read p95/p99, and tombstone warnings.
8. Inspect compaction strategy, SSTables, `gc_grace_seconds`, and repairs.
9. Check other buckets or projection tables.
10. Reproduce using `Clock.fixed` and a test Cassandra instance; update policy and re-measure.

## 25. Practice Exercises

Given table:

```sql
CREATE TABLE learning.activity_events_by_student_day (
    tenant_id uuid,
    student_id uuid,
    event_day date,
    event_at timestamp,
    event_id uuid,
    event_type text,
    raw_context text,
    duration_ms bigint,
    PRIMARY KEY ((tenant_id, student_id, event_day),
                 event_at, event_id)
) WITH CLUSTERING ORDER BY (event_at DESC, event_id ASC);
```

Requirements:

- `raw_context` may be retained for only **2 days from event time**.
- `event_type` and `duration_ms` are retained **14 days from event time**.
- Weekly summary reports are retained **1 year**.
- Events may arrive 1–20 days late.
- Some events are replayed by an at-least-once message queue.

Answer the following:

1. What is the table's partition key?
2. Why must `event_day` come from `event_at` rather than ingest time?
3. If today's event is ingested immediately, roughly how many seconds is the TTL for `duration_ms`?
4. If an event is already 3 days old, what remaining TTL should `raw_context` get?
5. If an event is 3 days old, how long should `duration_ms` remain live per policy?
6. If an event is 18 days old, should it be written to the 14-day raw retention table?
7. Does `USING TTL 1209600` automatically know `event_at` was 4 days ago?
8. Compare ingestion-based vs. event-based retention for an event arriving 10 days late.
9. What unit does `TTL(event_type)` return?
10. What unit does `WRITETIME(duration_ms)` return and what is it used for?
11. Why is `TTL(event_at)` invalid in this design?
12. Can `USING TTL 0` be used to “mark as expired immediately”?
13. When `raw_context` expires while `event_type` remains live, how does the row read back?
14. If the Java entity uses primitive `long durationMs` and the column expires, what risk arises?
15. When replaying an event a week later, why does a fixed 14-day TTL violate policy?
16. How does `Clock.fixed` help test remaining TTL?
17. Why should `USING TIMESTAMP = eventTimeMicros` not be used to solve TTL?
18. Does table-level `default_time_to_live` enforce retention from event time automatically?
19. When modifying `default_time_to_live`, is existing data rewritten automatically?
20. When should `raw_context_2d` be split into a separate table from `activity_core_14d`?
21. At very high event rates, what problem can daily buckets still cause?
22. How must queries across multiple days manage paging state?
23. Why might `LIMIT 20` still scan many tombstones?
24. Which write patterns suit TWCS?
25. How can mixing 2-day and 14-day TTLs inside one SSTable affect cleanup?
26. Why is setting `gc_grace_seconds` too low dangerous?
27. Does `LOCAL_QUORUM` turn ingestion-based retention into event-based retention?
28. When backfilling 100,000 historical events, how should records be classified by age before writing?
29. Should a 1-year report be built from all raw events on every request?
30. How should an integration test verify separate TTLs on two columns?
31. Why is a single-node Testcontainers setup insufficient to prove production repair/tombstone GC?
32. When legal deletion is required, what storage locations beyond Cassandra tables must be checked?
33. When tightening retention from 14 days to 7 days, why is updating the writer constant alone insufficient?
34. Which dashboards help spot surges in late arrivals or expired-skipped events?
35. Which criteria decide between one table vs. multiple tables for differing TTLs?

**Solution guide:** Event-time retention policies must compute **`expiresAt = eventAt + retention`**, then compute `remainingTTL` at write time. Events past their deadline must not be written to that retention table. A 2-day `raw_context` may already be expired when a late event arrives while 14-day `duration_ms` remains valid. TTL applies in seconds to regular cells, not epochs on primary keys. Logical TTL expiration does not mean immediate physical deletion; compaction/TWCS/repair and bucket design govern performance.

## 26. Pre-Deployment Checklist

- [ ] Clearly defined **event-time retention** vs. **ingestion-time retention**.
- [ ] `event_time` and `ingestion_time` are never conflated.
- [ ] Understood `WRITETIME` is mutation timestamp metadata, not business age.
- [ ] TTLs passed in **seconds** within server version limits.
- [ ] Event-based policies compute **`expiresAt`** and **remaining TTL**.
- [ ] Overdue events are never sent with `TTL 0`.
- [ ] Second-rounding, clock skew, and UTC rules are explicit.
- [ ] Late-arriving events, backfills, and replays all enforce policy.
- [ ] Primary keys/event IDs remain stable across retries.
- [ ] Buckets use event time consistently across writers and readers.
- [ ] No oversized/hot partitions exceed budget.
- [ ] Per-column TTL differences handled cleanly in mappers/APIs.
- [ ] Sensitive short-TTL fields isolated into separate read/write paths where appropriate.
- [ ] Never write `NULL` when intending to leave a field unchanged.
- [ ] Never run uncontrolled `save()` calls that refresh TTLs en masse.
- [ ] Distinguished `default_time_to_live` from explicit TTLs.
- [ ] Verified `TTL 0` semantics on target Cassandra version.
- [ ] Evaluated existing-data impact when changing table default TTL.
- [ ] Queries supply full partition keys and valid clustering ranges.
- [ ] Cursors never reuse raw paging states across different buckets.
- [ ] Never infer end-of-results solely from a small or empty page.
- [ ] Metrics track late arrivals, expired skips, and TTL distributions.
- [ ] Tombstone warnings, SSTables/read, and p95/p99 monitored.
- [ ] Compaction strategy matches TTL mix and update patterns.
- [ ] If using TWCS, evaluated out-of-order writes and SSTable expiration.
- [ ] Never lowered `gc_grace_seconds` without repair/offline risk assessment.
- [ ] Lifecycle retention covers snapshots, backups, and external stores.
- [ ] Retention migrations include a plan for legacy data.
- [ ] `Clock.fixed` unit tests and real Cassandra integration tests exist.
- [ ] Never claim operational QA completeness merely because CQL executed cleanly.

## 27. Key Takeaways

**Cassandra TTL is the lifetime of a written value, not automatically the age of an event.** When required to retain data for N days **from event time**, the application must compute `expiresAt` and **remaining TTL** at write time; overdue events must be skipped or routed under another policy. Using a fixed TTL from ingestion lets late-arriving data live longer than allowed.

**Regular columns in the same row can carry different TTLs.** A 3-day payload can expire ahead of 30-day metrics, producing partial rows and tombstones. Consider splitting tables by retention class when doing so simplifies read paths, security, and compaction—though not every workload requires splitting.

**Logical TTL expiration does not mean physical data vanishes.** Tombstones, `gc_grace`, repair, SSTables, and compaction/TWCS continue to affect performance and data safety. Time buckets, clustering, paging, and observability must be designed around queries; never use TTLs or Reactor/driver abstractions to mask a flawed read model.

### References

- [Apache Cassandra — Time To Live (TTL)](https://cassandra.apache.org/doc/stable/cassandra/managing/operating/ttl.html)
- [Apache Cassandra — CQL Data Manipulation](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html)
- [Apache Cassandra — CQL Functions: TTL and WRITETIME](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/functions.html)
- [Apache Cassandra — Tombstones](https://cassandra.apache.org/doc/stable/cassandra/managing/operating/compaction/tombstones.html)
- [Apache Cassandra — TimeWindowCompactionStrategy](https://cassandra.apache.org/doc/stable/cassandra/managing/operating/compaction/twcs.html)
- [Apache Cassandra — Repair](https://cassandra.apache.org/doc/stable/cassandra/managing/operating/repair.html)
- [Apache Cassandra Java Driver 4 — Prepared Statements](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/statements/prepared/)
- [Spring Data Cassandra — CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html)
- [Spring Data Cassandra — Mapping](https://docs.spring.io/spring-data/cassandra/reference/object-mapping.html)
- [Spring Data Cassandra — Repository Query Methods](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/query-methods.html)
