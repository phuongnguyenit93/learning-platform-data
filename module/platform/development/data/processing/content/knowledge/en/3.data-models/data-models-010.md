# Schema Compatibility When Sources or Processors Change Versions

## 1. Context and Objectives

A data processing pipeline is rarely upgraded all at once from end to end. An event-producing application may deploy a new version this morning while the aggregation service still runs older code; data stored in a data lake may have been written months ago. In that reality, the **data schema** becomes the contract connecting data sources, processors, storage layers, and downstream consumers.

Within **DATA_PROCESSING**, schema compatibility checks tie directly to normalization, filtering, transformation, grouping, join, and aggregation steps. A pipeline built with Java Collections or the Stream API may compile and run without syntax errors yet produce wrong results if a field changes units, changes meaning, gets renamed, or disappears.

After this lesson, learners can:

- Distinguish backward compatibility, forward compatibility, full compatibility, and compatibility across multiple versions.
- Evaluate schema changes across both data structure **and** business semantics.
- Design a versioned translation layer into a canonical model, avoiding forcing every processor to understand every source version.
- Plan safe producer/consumer upgrades across batch, streaming, and distributed pipelines.
- Design contract tests and handling strategies for incompatible records, including replay control, state, and result correctness.

## 2. What Contract Does a Schema Represent?

A schema describes record shape: field names, data types, required vs. optional flags, defaults, nested structures, and constraints. In practice, a contract also encompasses **semantic rules** that purely structural schema diff tools may fail to detect.

Example contract for a payment event:

| Component | Contract to publish | Risk on change |
| --- | --- | --- |
| Event identifier | Stable `eventId`, unique per event | Double-counting on replay or retry |
| Customer | `customerId` identifier used for joins | Failed joins if ID rules change |
| Amount | Currency unit, numeric type, decimal scale | Wrong totals even when addition runs |
| Event time | ISO-8601 timestamp, UTC time zone | Wrong time windows or watermarks |
| Version | `schemaVersion` identifying structure | Unknown which adapter applies |
| Missing data | Rules for null, defaults, and optional fields | Runtime errors or wrong defaults |

Three places must be kept distinct:

1. **Writer / producer:** which schema version a component uses when writing records.
2. **Reader / consumer:** which schemas a component reads, including parser, validator, and business logic.
3. **Stored or in-flight data:** older records can still surface long after services upgrade, especially via batch replays, queue backlogs, or long-retention event logs.

A safe change must be evaluated across the entire path, not merely by whether new Java code compiles.

## 3. Forms of Version Compatibility

Suppose **writer v1** produces schema S1, **writer v2** produces S2; **reader v1** and **reader v2** are the corresponding readers.

| Compatibility type | Test question | Deployment implication |
| --- | --- | --- |
| **Backward** | Can reader v2 read data written by writer v1? | Readers can upgrade before all producers migrate |
| **Forward** | Can reader v1 read data written by writer v2? | New producers can coexist with older consumers |
| **Full** | Do both directions above work? | Supports rolling upgrades with two live generations |
| **None / breaking** | Does one or both directions fail? | Needs adapters, a transition phase, or data migration |

**"Can read"** must include decoding, validation, and preserving business meaning. A reader that throws no error yet silently turns cents into major currency units is still a compatibility failure.

In schema registries, modes like **BACKWARD**, **FORWARD**, and **FULL** govern checks between a new schema and registered schemas. The **_TRANSITIVE** suffix checks compatibility across all prior versions, whereas non-transitive checks typically compare only against the immediate predecessor; exact behavior varies across tools and formats. For example, if v3 reads v2 but not v1, checking only against v2 does not prove the system can replay v1 data.

Never assume a serialization format guarantees compatibility automatically:

- **Avro** provides schema resolution and reader defaults; adding a new field with a default often lets new readers read old data. Check actual resolution rules and field aliases on renames.
- **Protocol Buffers** uses wire field tags. Never reuse retired tag numbers; mark them **reserved** as appropriate. Wire compatibility can still diverge from source-code or semantic compatibility.
- **JSON / JSON Schema** depends on how parsers and validators handle unknown fields, missing fields, numeric types, `additionalProperties`, and `required`. Never assume old consumers ignore unknown fields.

## 4. Classifying Schema Changes

| Change | Initial assessment | Conditions or mitigation |
| --- | --- | --- |
| Add optional field | Usually compatible | Old readers must tolerate unknown fields; new readers handle absence |
| Add required field | Potentially breaking | Old records lack the field; needs valid default or backfill phase |
| Remove field | Potentially breaking | Old consumers may still require the field |
| Rename field | Usually breaking | Use supported aliases or temporarily dual-emit, migrating consumers gradually |
| Change numeric / string type | Format- and data-dependent | Verify casts, overflow, precision loss, and real values |
| Relax / tighten constraints | Direction-dependent | Values valid under new schema may fail old validators |
| Add enum value | Risky for old readers | Needs `UNKNOWN` handling or explicit fallback |
| Change unit, timezone, field meaning | Semantically breaking | Requires transparent conversion and business tests |
| Change partition or join key | Operational impact too | Evaluate key routing, retained state, processing counts, and late data |

**Defaults are not a silver bullet.** If v1 records never stored currency and the v1 contract did not confirm every transaction was USD, defaulting **USD** corrupts results. Likewise, filling current wall time for a missing event timestamp corrupts window grouping.

A helpful question before any change: **"What will old data, new data, and un-upgraded processors encounter while running concurrently?"**

## 5. End-to-End Example: Two Versions of a Payment Event

Suppose source v1 carries a contract confirming all amounts are in **USD cents**:

~~~json
{
  "schemaVersion": 1,
  "event_id": "pay-101",
  "customer_id": "cus-7",
  "amount_cents": 1250,
  "event_time": "2026-11-29T01:00:00Z"
}
~~~

Version v2 changes naming conventions, allows multiple currencies, and encodes amounts as decimal strings to avoid precision loss over JSON:

~~~json
{
  "schemaVersion": 2,
  "eventId": "pay-102",
  "customerId": "cus-7",
  "amount": "7.25",
  "currency": "USD",
  "occurredAt": "2026-11-29T01:01:00Z"
}
~~~

Both records are valid under their respective contracts, yet renaming **customer_id → customerId**, **event_time → occurredAt**, and **amount_cents → amount** can cause reader v1 to reject v2. Specifically, **amount** changes both **unit and representation**; merely renaming a Java variable is insufficient.

### 5.1. Normalizing to an Internal Canonical Model

One sound pattern places a version-aware adapter at the ingestion boundary, translating every record into a single canonical model. Downstream stages depend only on that model.

~~~mermaid
flowchart LR
    A["Sources / stored v1, v2 data"] --> B["Parse and read schemaVersion"]
    B --> C{"Version supported?"}
    C -->|Yes| D["Adapter v1 / Adapter v2"]
    C -->|No| X["Quarantine / DLQ"]
    D --> E["Validate semantic contract"]
    E -->|Valid| F["CanonicalPayment"]
    E -->|Invalid| X
    F --> G["Filter, join, group, aggregate"]
    G --> H["Results and reconciliation"]
~~~

**CanonicalPayment** should remain stable around processing needs rather than mirroring the latest producer payload. Here it holds **eventId**, **customerId**, **amount** as `BigDecimal`, **currency**, and **eventTime** as `Instant`.

The snippet below uses **Java 17+**. It assumes JSON has already been parsed into **`Map<String, Object>`**; JSON decoding itself is outside the example. The rules that v1 is always USD and amounts have at most two decimal places represent an **explicitly confirmed illustrative contract**, not universal defaults.

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

public class PaymentProcessing {

    record CanonicalPayment(
            String eventId,
            String customerId,
            BigDecimal amount,
            String currency,
            Instant eventTime
    ) {}

    static Object required(Map<String, Object> row, String field) {
        Object value = row.get(field);
        if (value == null) {
            throw new IllegalArgumentException("Missing field: " + field);
        }
        return value;
    }

    static String stringField(Map<String, Object> row, String field) {
        Object value = required(row, field);
        if (!(value instanceof String s) || s.isBlank()) {
            throw new IllegalArgumentException("Invalid string: " + field);
        }
        return s;
    }

    static CanonicalPayment normalize(Map<String, Object> row) {
        int version;
        try {
            version = Integer.parseInt(required(row, "schemaVersion").toString());
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException("Invalid schemaVersion", ex);
        }

        CanonicalPayment payment = switch (version) {
            case 1 -> new CanonicalPayment(
                stringField(row, "event_id"),
                stringField(row, "customer_id"),
                BigDecimal.valueOf(
                    Long.parseLong(required(row, "amount_cents").toString()), 2),
                "USD", // Valid only because v1 contract guarantees all amounts are USD.
                Instant.parse(stringField(row, "event_time"))
            );
            case 2 -> new CanonicalPayment(
                stringField(row, "eventId"),
                stringField(row, "customerId"),
                new BigDecimal(stringField(row, "amount")),
                stringField(row, "currency"),
                Instant.parse(stringField(row, "occurredAt"))
            );
            default -> throw new IllegalArgumentException(
                "Unsupported schemaVersion: " + version);
        };

        if (payment.amount().signum() < 0 || payment.amount().scale() > 2) {
            throw new IllegalArgumentException("Invalid payment amount");
        }
        if (!payment.currency().matches("[A-Z]{3}")) {
            throw new IllegalArgumentException("Invalid currency format");
        }
        return payment;
    }

    static Map<String, BigDecimal> totalByCurrency(
            List<Map<String, Object>> rows) {
        return rows.stream()
            .map(PaymentProcessing::normalize)
            .collect(Collectors.groupingBy(
                CanonicalPayment::currency,
                Collectors.reducing(
                    BigDecimal.ZERO,
                    CanonicalPayment::amount,
                    BigDecimal::add
                )
            ));
    }

    public static void main(String[] args) {
        Map<String, Object> v1 = Map.of(
            "schemaVersion", 1,
            "event_id", "pay-101",
            "customer_id", "cus-7",
            "amount_cents", 1250,
            "event_time", "2026-11-29T01:00:00Z"
        );
        Map<String, Object> v2 = Map.of(
            "schemaVersion", 2,
            "eventId", "pay-102",
            "customerId", "cus-7",
            "amount", "7.25",
            "currency", "USD",
            "occurredAt", "2026-11-29T01:01:00Z"
        );

        System.out.println(totalByCurrency(List.of(v1, v2)));
        // {USD=19.75}
    }
}
~~~

In this example:

- **`Map`** represents a parsed record; **`switch`** isolates per-version logic; **`record`** models the internal data structure.
- **`BigDecimal`** aggregates money accurately under decimal arithmetic. Avoid **`double`** for monetary sums.
- **`Instant`** retains explicit UTC timestamps, suitable for event-time windowing later.
- **`Collectors.groupingBy`** and **`Collectors.reducing`** sum separately per currency; never add USD and EUR directly.
- The reader fails on missing fields, contract violations, or unsupported versions. In production, route failed records cleanly to quarantine or a DLQ with error codes, version, and lineage.

This snippet demonstrates normalization and **does not perform deduplication**. If sources retry or deliver at-least-once, two records sharing **`eventId`** can inflate totals. Production systems must enforce deduplication/idempotency before aggregation and specify **`eventId`** uniqueness scope.

A typical follow-on change adds **`channel`** (web/mobile/pos) in v2 or v3. If existing reports do not need it, the canonical model might not change yet. If channel breakdowns are requested, add the canonical field with a v1 fallback like **`UNKNOWN`** only if the business accepts an unknown state rather than guessing a channel.

### 5.2. Where Do Contract-Violating Records Go?

Never wrap the whole stream in a broad **`catch`** that silently swallows errors. Define explicit branches:

| Situation | Recommended action | Reason |
| --- | --- | --- |
| Valid version, translation succeeds | Proceed downstream, emit version-tagged success metrics | Tracks migration progress |
| Missing required field / type mismatch | Route to access-controlled quarantine/DLQ | Prevents corrupting aggregates |
| Unsupported future version | Halt processing or quarantine per policy; alert | Prevents misinterpreting new data |
| Transient schema registry outage | Bounded retry with backoff; hold offset/checkpoint | Recoverable infrastructure fault |
| Duplicate **`eventId`** | Deduplicate per key and retention window | Prevents double-counting on replay |

A DLQ must allow re-ingesting records after fixing adapters. Remember to mask sensitive fields in logs and define offset-commit behavior so quarantined records do not spin in infinite retries.

## 6. Version Upgrades in Production Environments

### 6.1. Choosing Rollout Order

**Backward-compatible case:** New readers can process old data. Upgrade readers first—continuing to ingest v1—then migrate producers to v2. This is usually the safest sequence when queues or storage still hold v1 records.

**Forward-compatible case:** Old readers can process v2 data. Some producers may upgrade while old consumers still run. Even then, when consumers later upgrade, verify they can still read historical v1 data.

**Breaking case:** Neither version reads the other directly. Introduce a transition phase: dual-version adapter, dual-writing both field names for a bounded period, separate topics/versioned endpoints, or backfilling data. The choice depends on historical volume and rollback needs.

Example renaming **`customer_id`** to **`customerId`**:

1. Publish schema v2 and mapping rules, confirming customer ID stability.
2. Update consumers to accept both old and new names; test against historical data.
3. If old consumers cannot upgrade immediately, producers temporarily emit both names under a transition contract ensuring both values match.
4. Roll producers to v2 while monitoring per-version volume and error metrics.
5. Only after zero consumers depend on the old name **and** replay retention for old data expires, consider retiring the old field.

When using a schema registry, defaults and aliases must conform to the serialization format's rules. Dual-writing fields also adds overhead and risks divergence between fields; verify consistency whenever using that pattern.

### 6.2. A Rollback-Safe Rollout Plan

| Phase | Concrete actions | Acceptance evidence |
| --- | --- | --- |
| Discovery | Inventory writers, readers, stored schemas, retention, batch jobs, and replay data | Version/consumer dependency matrix |
| Contract definition | Specify fields/types/defaults/units, keys, timestamps, and semantic constraints | Schemas, sample payloads, and conversion rules |
| Expand reader support | Deploy reader/adapter supporting v1 and v2 | Contract tests and v1 replay pass |
| Gradual producer shift | Canary by producer/partition; track metrics per version | No abnormal errors, skew, or DLQ spikes |
| Reconciliation | Compare record counts, unique records, and currency totals | Differences within defined tolerances |
| Cleanup | Stop emitting deprecated fields past compatibility horizon; remove old adapter safely | Zero remaining consumer or historical replay dependency |

Rolling back a producer is not enough if a reader was prematurely narrowed to accept only v2. During transitions, readers should retain support for all versions needed by rollback and replay. If internal state serialization changed too, also prepare compatible snapshot/checkpoint recovery paths.

## 7. Considerations for Batch, Streaming, and Distributed Execution

### 7.1. Batch and Historical Data

A batch job today may scan years of data spanning multiple schema versions. Verify:

- Schemas are tagged per file/partition or record; never infer version from write date when late writes exist.
- Jobs can read all versions within the backfill window and produce identical outputs on re-run.
- When migrating historical files to a new format, decide between overwrite vs. new version, checksum/aggregate checks, and lineage preservation.
- Semantic changes must be validated against real data; syntactic schema checks miss unit or meaning shifts.

For example, changing **`amount_cents`** to **`amount`** while leaving **`1250`** unchanged inflates reports 100×. Conversion belongs in the adapter and must be tested with expected assertions like **`1250 cents = 12.50 USD`**.

### 7.2. Streaming, Event Time, and State

Streaming complicates migrations because v1 and v2 records interleave within the same time range. Event timestamps must preserve consistent meaning so windows, watermarks, and late-event handling remain valid.

If v1 uses UTC **`event_time`** and v2 uses UTC **`occurredAt`**, an adapter normalizes both to **`eventTime`**. However, if v2 switches to local wall time without a timezone, you cannot reliably derive an **`Instant`**.

Watch closely for:

- **Keyed state:** Changing how **`customerId`** or grouping keys are derived can route the same customer to different state entries or partitions, corrupting results.
- **Windows and watermarks:** Shifting timestamp precision from seconds to milliseconds or switching from event time to processing time alters window placement; verify late-event behavior.
- **Stream-stream joins:** Both inputs must normalize keys, timestamp types, and null policies. Upgrading only one side can silently collapse join match rates without throwing exceptions.
- **Checkpoints / snapshots:** Input record schemas and **state serialization schemas** are separate concerns. Upgrading reader code does not automatically restore old serialized state.
- **Backpressure and retries:** Heavy adapters or registry glitches can throttle pipelines; monitor latency, queue lag, retries, and DLQ rates.
- **Replay:** Reprocessing events requires idempotency, deduplication, sink semantics, and aligned state retention; parsing old schemas does not prevent double-counting.

In distributed pipelines, never assume v1/v2 transition order matches across all partitions. Never infer version from "the latest record was v2". Version metadata must accompany each record, schema ID, or reliable file/container metadata.

### 7.3. Measuring Correctness

"Pipeline threw no errors" is insufficient. Track at minimum: record share by version, parse/validation failure rate, quarantine rate, lag, duplicate counts, join match rate, per-stage in/out counts, and aggregate differences by time bucket/currency.

For example, if enabling v2 drops the customer-table join rate from 99% to 70% with zero Java exceptions, the customer ID contract likely shifted in type or meaning.

## 8. Compatibility Test Matrix

Test across actual **writer × reader** pairs and against every schema version still inside retention/replay windows.

| Input / condition | Expected behavior |
| --- | --- |
| Valid v1 record | New reader normalizes to canonical; 1250 cents becomes 12.50 USD |
| Valid v2 record | New reader normalizes 7.25 USD accurately |
| Mixed v1/v2 in one batch | USD total equals 19.75 regardless of record arrival order |
| Reader v1 encounters v2 record | Matches published contract: reads cleanly or rejects under control |
| Missing **`customerId`** in v2 | Rejected; never silently turns into empty string |
| Unsupported **`schemaVersion`** | Routed to quarantine/DLQ and metric increments; never treated as v2 |
| Malformed **`amount`** or >2 decimal places | Rejected per payment contract |
| v1 record with unconfirmed USD currency | Do not default USD; raise contract/conversion error |
| Duplicate **`eventId`** appears twice | Dedup/idempotency layer prevents double summation |
| Late events and replay across checkpoints | Window/state outputs remain accurate per policy |
| Join v1/v2 on customer key | Normalized keys maintain expected join match rate |
| Proposed schema v3 reading v1 data | Passes if system claims backward transitive compatibility |

With a schema registry, pair **structural checks** (schema compatibility checks) with **semantic tests** using sample records and business outputs. A registry PASS never replaces tests for unit conversion, domain constraints, or duplicate records.

Organize tests in three layers:

1. **Adapter unit tests:** valid samples, missing fields, wrong types, and boundary values per version.
2. **Producer/consumer contract tests:** real producer payloads read by current reader implementations, including older versions still within retention.
3. **Integration/replay tests:** run mixed-version datasets through parse → normalize → join → aggregate → sink and reconcile counts and totals.

## 9. Common Mistakes

**Comparing only field names and types.** Two schemas both declaring **`amount: number`** are incompatible if one means cents and the other means major currency units.

**Upgrading all consumers at once without checking backlog.** Old records can arrive hours post-deploy or during batch re-runs months later.

**Using convenient defaults without justification.** Defaults like **`currency = USD`**, **`eventTime = now()`**, or **`customerId = unknown`** disguise bad data as valid transactions.

**Dropping failing records from Streams without metrics.** Filtering out failed `map`/parse results silently lowers reported revenue while operational dashboards stay green.

**Reusing field names or tag numbers with different meanings.** Especially hazardous when wire-level schema checks report "compatible".

**Deleting old adapters immediately when producers stop emitting v1.** Backfills, replays, event logs, and snapshots can still hold v1 records.

## 10. Applied Exercise

An order-processing system currently has two streams:

- Producer v1 emits **`order_id`**, **`user_id`**, **`total_cents`**, **`created_at`**.
- Producer v2 emits **`orderId`**, **`customerId`**, **`totalAmount`**, and **`currency`**; historical data can be replayed for 90 days.
- A streaming job totals amounts per customer every 15 minutes and joins against a customer profile table.

Task: identify breaking changes; propose a canonical model and rollout plan to keep v1/v2 running safely together; design tests proving totals remain accurate without inflating unmatched joins.

**Solution hints:**

1. Renaming **`order_id`**, **`user_id`** and converting **`total_cents → totalAmount`** require an adapter; specifically verify whether **`user_id → customerId`** shares the same ID namespace.
2. Canonical model can hold **`orderId`**, **`customerId`**, **`amount`**, **`currency`**, **`eventTime`**, and **`source schemaVersion`** for lineage. Default currency on v1 only if confirmed by the v1 contract.
3. Deploy dual-version readers first, test 90-day replay, and join using canonical keys.
4. Test duplicate **`orderId`**, late orders, 15-minute window boundaries, watermark shifts, and checkpoint recovery.
5. Post-deploy, reconcile unique order counts, join match rates, currency totals, and diffs against a baseline dataset.

## 11. Checklist Before Approving a New Schema

- Identified all **writers**, **readers**, historical records, and data retention windows.
- Documented required fields, types, defaults, enums, business semantics, units, time zones, and keys.
- Defined desired compatibility direction and verified across the right number of versions.
- Built adapters or transition plans for any breaking changes.
- Evaluated effects on batch replay, streaming windows, joins, partitioning, checkpoints, and idempotency.
- Written tests covering old/new records, invalid records, and mixed datasets with reconcilable totals.
- Prepared metrics, alerts, quarantine/DLQ, rollback plans, and retirement criteria for legacy version support.

**Conclusion:** Schema compatibility is the ability of multiple generations of sources and processors to operate together while preserving data meaning. A versioned normalization layer, explicit semantic contracts, writer/reader testing with historical data, and output reconciliation form the foundation for safely evolving Java data pipelines.
