# Records, Fields, Data Types, and Schemas

> **Data Models · DATA_PROCESSING** — When designing pipelines for normalization, filtering, transformation, grouping, `join`, and aggregation, you must first answer: **what does each record represent, what fields does it have, what are their data types, and what conditions does the schema guarantee?** In Java, Collections and the Stream API help express processing operations. However, if the data model lacks clarity, the exact same `filter` or `groupingBy` snippet can still produce incorrect reports. This lesson lays the foundation for `batch`, `streaming`, and distributed processing alike.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish between a **record**, a **field/attribute**, a **data type**, a **schema**, and **actual values**.
2. Design a schema with clear types and validity constraints for input data, normalized data, post-`join` data, and aggregated output.
3. Map common data types across JSON/CSV, Java 17, and databases; choose `BigDecimal` for money, `LocalDate` for calendar dates, and `Instant` for points in time.
4. Identify identifiers, required or optional fields, `null` rules, value domains, and relationships between tables/records.
5. Recognize how schema changes affect filters, `join` operations, time windows, retained state, and pipeline replayability.
6. Write and verify Java Collections/Stream API examples based on a reconcilable data contract.

## 2. What Are Records and Fields?

A **record** is a meaningful unit of data in the problem domain: an order, a customer, a transaction, or a payment event. A **field** (attribute) is a named piece of information within a record, such as `orderId`, `amount`, or `status`. A **value** is the concrete content of a field in a specific record.

For example, a raw order message in JSON format:

```json
{
  "orderId": " o-101 ",
  "customerId": " c01 ",
  "amountText": "150000",
  "status": " paid ",
  "occurredAt": "2026-11-01T01:00:00Z",
  "promoCode": null
}
```

In this example:

- **One record**: the entire JSON object describing a single order.
- **Field names**: `orderId`, `customerId`, `amountText`, `status`, `occurredAt`, `promoCode`.
- **Values**: `" o-101 "` is the raw value of `orderId`; `"150000"` is a string, not yet a validated monetary amount.
- **Data type in the source representation**: `amountText` is currently a JSON string; after normalization it may become a `BigDecimal` in Java.
- **Business rules**: `orderId` must not be empty; `status` only accepts published values; money must be valid; the reporting date must have a defined time zone.

The same record can appear in multiple representations:

| Representation | How a record typically appears | How fields typically appear |
|---|---|---|
| JSON | An object | Key/value pairs |
| CSV | A row following header conventions | Cells/columns; many values are initially read as strings |
| SQL table | A row | Columns with types and constraints |
| Java | An object, such as a `record` or class | `record` components, fields, or getters |
| Event log | A message/event with a key and metadata | Payload fields along with timestamp, offset, or other attributes |

**Distinguish two meanings of "record":** a *data record* is a general concept; `record` in Java is a language construct for declaring data-carrying classes. Source records do not have to be modeled using a Java `record`.

### Entity Records vs. Event Records

Two records may look similar yet carry very different meanings:

- **Entity / state snapshot**: an `orders` row describing the current state of order `O-101`.
- **Event**: an `OrderPaid` message stating that order `O-101` was paid at a specific point in time.

If an order has two distinct events, then **two valid events** can share the same `orderId`. Therefore, the `orderId` key may be unique in the order-state table, but it is **not necessarily unique in an event stream**. Events typically require their own `eventId`, `eventType`, occurrence timestamp, and possibly a `version` or sequence number.

When deciding how to "deduplicate", "count orders", "update state", or "aggregate revenue", you must explicitly state whether you are computing over **orders**, **events**, or **financial transaction lines**.

## 3. Data Types: Shape and Meaning

A data type describes the values that can be represented and the valid operations on them. However, **having the right type is not enough to be business-valid**: the number `-100` may be valid for a numeric type, yet invalid if the `amount` field requires a positive monetary amount.

| Meaning | Common Java type | Common SQL/source type | Notes |
|---|---|---|---|
| Identifier key | `String`, sometimes `UUID` | `VARCHAR`, `UUID` depending on DB | It is a code, not a quantity to add/subtract |
| Quantity/count | `int`, `long` | `INTEGER`, `BIGINT` | Check bounds and overflow risk |
| Money | `BigDecimal` | `DECIMAL(p,s)` / `NUMERIC` | Currency unit, scale, and rounding rules must be explicit |
| Ratio/probability | `BigDecimal` or `double` as required | `DECIMAL` / `DOUBLE` | `double` is a binary approximation; consider precision requirements |
| Finite status | Java `enum` | `VARCHAR` + `CHECK` or DB enum | Unknown values must have a handling policy |
| Calendar date | `LocalDate` | `DATE` | Does not carry a time zone or time of day by itself |
| Absolute point in time | `Instant` | Timestamp with time zone info depending on DB | Requires conventions for format, precision, and date conversion |
| Boolean | `boolean`/`Boolean` | `BOOLEAN` | `Boolean` can be `null`, `boolean` cannot |
| Optional data | Nullable reference type, or dedicated model | Nullable column | Missing, empty, `null`, and not applicable can have different meanings |
| Nested list/object | `List<T>`, class/`record` | JSON/ARRAY/STRUCT depending on engine | Must model element types, nesting depth, and missing values |

### 3.1. Why Does Money Need `BigDecimal`?

For example:

```java
BigDecimal a = new BigDecimal("0.10");
BigDecimal b = new BigDecimal("0.20");
BigDecimal total = a.add(b); // 0.30
```

`double` often cannot represent many decimal fractions exactly, which can cause discrepancies when adding or comparing monetary values. In contrast, `BigDecimal` stores exact decimal values, though you still need to declare the **currency unit**, **accepted decimal places**, and **rounding rules**.

In the hands-on example below, `amount` is in **whole VND units**, so a valid string consists only of digits and the value must be greater than 0. This is a rule **of the example**, not a rule applicable to all monetary transactions. If a system accepts multiple currencies, `currency` must be a required field and different currencies must not be added directly together.

### 3.2. How Does `Instant` Differ from `LocalDate`?

`Instant` represents a point on the UTC timeline, such as `2026-11-01T01:00:00Z`. `LocalDate` is a calendar date such as `2026-11-01`, containing no time of day or time zone. When computing daily reports in Vietnam:

```java
Instant occurredAt = Instant.parse("2026-11-01T17:30:00Z");
LocalDate businessDate = occurredAt
    .atZone(ZoneId.of("Asia/Ho_Chi_Minh"))
    .toLocalDate();
// businessDate = 2026-11-02
```

If you take the UTC date directly, the result is `2026-11-01`, which differs from the business date in Vietnam. Time zone selection affects **grouping keys**, **time windows**, and reported figures.

### 3.3. Source Data Type Is Not Verified Data Type

A JSON value `"150000"` is a string even though it looks like a number. CSV files can also contain `"00123"` — which might be a **postal code**, not the number 123. Therefore, type conversion must be driven by the schema and field semantics, not by whether a string "looks numeric".

Normalization rules must clearly decide when whitespace trimming or case normalization is allowed automatically and when an error must be returned. In particular, never silently turn an invalid date into the current date or an invalid amount into `0` just to keep the pipeline running.

## 4. Schema as a Data Contract

A **schema** describes the expected structure of a record: field names, types, required/optional flags, and sometimes nested fields. In a reliable pipeline, a **data contract** also specifies business meaning, valid domains, keys, normalization rules, error handling, and versioning.

It can be divided into three complementary levels:

1. **Source schema:** what fields data arriving from JSON/CSV/SQL contains and how it is encoded.
2. **Logical schema:** how the application interprets the data, e.g. `amount: BigDecimal` in VND, `occurredAt: Instant` in UTC.
3. **Physical/output schema:** table structure, record, partition, index, or result `(businessDate, region, orderCount, revenue)`.

Example **post-normalization** contract for an order entity:

| Field | Logical type | Required? | Constraints and meaning |
|---|---|---|---|
| `orderId` | `String` | Yes | Non-empty; normalized code; unique per order in snapshot |
| `customerId` | `String` | Yes | Non-empty; used as customer lookup key |
| `amount` | `BigDecimal` | Yes | Positive whole VND amount; do not sum before validation |
| `status` | `Status` enum | Yes | In this example, only `PAID` or `CANCELLED` |
| `occurredAt` | `Instant` | Yes | Occurrence timestamp in UTC; apply time zone rule when deriving report date |
| `promoCode` | `String` or `null` | No | `null` means no promo code; does not affect summation |

This table is **schema + semantic conditions**, not merely a list of column names.

### 4.1. Required, `null`, Absent, and Empty

These cases should be described separately when the source supports distinguishing them:

- **Absent:** JSON does not contain the `promoCode` key.
- **`null`:** JSON contains `"promoCode": null`.
- **Empty string:** `"promoCode": ""`.
- **Whitespace:** `"promoCode": "   "`.
- **Actual value:** `"promoCode": "SALE10"`.

If the contract specifies that all four initial situations mean **no promotion applied**, they can be normalized to `null`. However, that rule must not be applied to `orderId` or `amount`, because doing so would lose the identifier or transaction amount.

Note: different data management systems handle empty strings and `NULL` differently; CSV/JSON readers also have their own default policies. A pipeline must publish its conversion rules to avoid producing multiple outcomes for the same data.

### 4.2. Constraint Levels

Constraints should be categorized to avoid mixing responsibilities:

| Category | Example | Where typically checked |
|---|---|---|
| **Structural** | `orderId`, `amountText` present; valid source types | Parser, schema validator |
| **Domain** | `amount > 0`, `status ∈ {PAID, CANCELLED}` | Post-parse validation |
| **Key** | `orderId` unique in the order-state table | Deduplicator, table constraints |
| **Referential** | `customerId` exists in the authoritative customer set | `JOIN`/lookup or DB constraint |
| **Cross-field** | `refundedAmount ≤ paidAmount` if the model includes refunds | Business validation |
| **Temporal** | `occurredAt` is parseable; windows use event time | Ingestion and window logic |
| **Output** | One unique row per `(businessDate, region)` | Aggregator and sink |

A schema cannot always enforce all constraints by itself: declaring `String customerId` does not prove the customer exists. Checks must be placed at the appropriate processing layer.

## 5. Records Transform Across Pipeline Stages

A pipeline usually does not use the **same schema** from start to finish. Each operation produces a data layer with stronger guarantees or a different shape.

```mermaid
flowchart LR
    R["RawOrder<br/>source strings"] --> V["ValidatedOrder<br/>valid types and rules"]
    V --> F["PAID<br/>business filter"]
    F --> J["EnrichedOrder<br/>add region via join"]
    J --> G["GroupKey + Totals<br/>date, region, order count, revenue"]
    V -->|invalid| E["Error row + reason code"]
    J -->|missing reference| E
```

| Stage | What the record carries | Invariants to preserve |
|---|---|---|
| **Source** `RawOrder` | Strings and details as emitted by source | Not yet concluded valid |
| **Normalize/validate** `ValidatedOrder` | Normalized IDs; typed amount, status, timestamp | No required fields missing or invalid |
| **Filter** | Only `ValidatedOrder` satisfying `status = PAID` | Do not turn valid but filtered-out records into "error records" |
| **Join** `EnrichedOrder` | Adds `region` from reference customer | Correct join key; record count changes must be explainable |
| **Group/aggregate** `(GroupKey, Totals)` | `businessDate`, `region`, `orderCount`, `revenue` | One row per group key; no miscounting or incorrect sums |

### 5.1. Keys and Relationship Cardinality

Each `orderId` may identify a single order; many orders may belong to the same `customerId`. When joining orders with regions:

```text
orders.customerId  --(expected n:1)--> customers.customerId
      many orders                          one customer
```

If the customer table has **two rows** for the same ID and a one-to-many join occurs, one order can produce **two rows after the join**, multiplying total revenue. If the customer key does not match in an `inner join`, the order disappears from the report. Before summing money, check row counts before/after the join, mismatch rate, and uniqueness of the reference key.

For customer data with historical region changes, joining solely on `customerId` may be insufficient: you must specify whether to use the current region or the region **effective at `occurredAt`**. That is a change in **data model semantics**, not merely SQL/Java syntax.

### 5.2. Outputs Also Need Their Own Schema

Example revenue report by date and region:

```text
GroupKey:
  businessDate : LocalDate  (date in Asia/Ho_Chi_Minh)
  region       : String     (non-empty)

Totals:
  orderCount   : long       (>= 0)
  revenue      : BigDecimal (VND, >= 0)
```

The **unique output key** is typically `(businessDate, region)`, optionally accompanied by `runId`, `snapshotId`, or version if the report stores history across multiple runs. When writing to a database, this key directly relates to safe re-runs (`UPSERT` or overwriting the right version).

## 6. Java 17 Practice: Using Types to Protect the Contract

This example uses **Java Collections and the Stream API** to implement part of a `DATA_PROCESSING` pipeline. Each transformation produces an explicit record type.

**Example policy:** IDs are stripped with `strip()` and uppercased; amounts are positive whole VND; source timestamps are ISO-8601 UTC; status has two values; `promoCode` is optional. Orders missing a reference customer key are excluded from the report and must be reconciled separately. The sample dataset contains no duplicate `orderId`; in real data, a deduplication/versioning contract must be added before aggregation.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.format.DateTimeParseException;
import java.util.*;
import java.util.stream.Collectors;

public class DataModelDemo {
    record RawOrder(String orderId, String customerId, String amountText,
                    String status, String occurredAt, String promoCode) {}

    enum Status { PAID, CANCELLED }

    record ValidatedOrder(String orderId, String customerId,
                          BigDecimal amount, Status status,
                          Instant occurredAt, String promoCode) {}

    record EnrichedOrder(LocalDate businessDate, String region,
                         BigDecimal amount) {}

    record GroupKey(LocalDate businessDate, String region) {}

    record Totals(long orderCount, BigDecimal revenue) {}

    sealed interface ParseResult permits Accepted, Rejected {}
    record Accepted(ValidatedOrder order) implements ParseResult {}
    record Rejected(String reason) implements ParseResult {}

    static String normalizeCode(String value) {
        if (value == null || value.isBlank()) return null;
        return value.strip().toUpperCase(Locale.ROOT);
    }

    static ParseResult parse(RawOrder raw) {
        if (raw == null) return new Rejected("NULL_RECORD");

        String orderId = normalizeCode(raw.orderId());
        String customerId = normalizeCode(raw.customerId());
        String statusText = normalizeCode(raw.status());
        String promoCode = normalizeCode(raw.promoCode()); // may be null

        if (orderId == null) return new Rejected("MISSING_ORDER_ID");
        if (customerId == null) return new Rejected("MISSING_CUSTOMER_ID");
        if (statusText == null
                || !(statusText.equals("PAID")
                     || statusText.equals("CANCELLED"))) {
            return new Rejected("INVALID_STATUS");
        }
        if (raw.amountText() == null) return new Rejected("MISSING_AMOUNT");

        // Example specifies whole VND units; other currencies require a different schema.
        String money = raw.amountText().strip();
        if (!money.matches("[0-9]+"))
            return new Rejected("INVALID_AMOUNT");
        BigDecimal amount = new BigDecimal(money);
        if (amount.signum() <= 0)
            return new Rejected("INVALID_AMOUNT");

        if (raw.occurredAt() == null || raw.occurredAt().isBlank())
            return new Rejected("MISSING_TIMESTAMP");
        try {
            Instant timestamp = Instant.parse(raw.occurredAt().strip());
            return new Accepted(new ValidatedOrder(
                orderId, customerId, amount,
                Status.valueOf(statusText), timestamp, promoCode));
        } catch (DateTimeParseException ex) {
            return new Rejected("INVALID_TIMESTAMP");
        }
    }

    public static void main(String[] args) {
        List<RawOrder> input = List.of(
            new RawOrder(" o-101 ", " c01 ", "150000", " paid ",
                "2026-11-01T01:00:00Z", ""),
            new RawOrder("O-102", "C02", "90000", "PAID",
                "2026-11-01T01:05:00Z", null),
            new RawOrder("O-103", "C01", "200000", "CANCELLED",
                "2026-11-01T01:10:00Z", "FALL"),
            new RawOrder("O-104", "C99", "40000", "PAID",
                "2026-11-01T01:15:00Z", null),
            new RawOrder("O-105", "C02", "abc", "PAID",
                "2026-11-01T01:20:00Z", null),
            new RawOrder("O-106", "C02", "60000", "PAID",
                "not-a-timestamp", null)
        );

        Map<String, String> regionByCustomer = Map.of(
            "C01", "Bắc", "C02", "Nam"
        );
        List<ValidatedOrder> valid = new ArrayList<>();
        List<String> rejected = new ArrayList<>();

        // Parse and validate each record, retaining error codes for reconciliation.
        for (int i = 0; i < input.size(); i++) {
            ParseResult result = parse(input.get(i));
            if (result instanceof Accepted accepted) {
                valid.add(accepted.order());
            } else if (result instanceof Rejected error) {
                rejected.add("row=" + (i + 1) + " " + error.reason());
            }
        }

        List<ValidatedOrder> paid = valid.stream()
            .filter(order -> order.status() == Status.PAID)
            .toList();

        ZoneId reportingZone = ZoneId.of("Asia/Ho_Chi_Minh");
        List<EnrichedOrder> joined = paid.stream()
            .filter(order -> regionByCustomer.containsKey(order.customerId()))
            .map(order -> new EnrichedOrder(
                order.occurredAt().atZone(reportingZone).toLocalDate(),
                regionByCustomer.get(order.customerId()),
                order.amount()))
            .toList();

        Map<GroupKey, Totals> report = joined.stream().collect(
            Collectors.groupingBy(
                row -> new GroupKey(row.businessDate(), row.region()),
                Collectors.reducing(
                    new Totals(0L, BigDecimal.ZERO),
                    row -> new Totals(1L, row.amount()),
                    (a, b) -> new Totals(
                        a.orderCount() + b.orderCount(),
                        a.revenue().add(b.revenue()))
                )
            )
        );

        System.out.printf(
            "raw=%d valid=%d invalid=%d paid=%d joined=%d unmatched=%d groups=%d%n",
            input.size(), valid.size(), rejected.size(), paid.size(),
            joined.size(), paid.size() - joined.size(), report.size());

        report.entrySet().stream()
            .sorted(Comparator
                .comparing((Map.Entry<GroupKey, Totals> e) ->
                    e.getKey().businessDate())
                .thenComparing(e -> e.getKey().region()))
            .forEach(entry -> System.out.printf(
                "%s | %s | %d | %s%n",
                entry.getKey().businessDate(),
                entry.getKey().region(),
                entry.getValue().orderCount(),
                entry.getValue().revenue().toPlainString()));

        rejected.forEach(System.out::println);
    }
}
```

**Expected output:**

```text
raw=6 valid=4 invalid=2 paid=3 joined=2 unmatched=1 groups=2
2026-11-01 | Bắc | 1 | 150000
2026-11-01 | Nam | 1 | 90000
row=5 INVALID_AMOUNT
row=6 INVALID_TIMESTAMP
```

Viewing across the successive schemas:

- `RawOrder` holds six records; many fields are still unverified strings.
- `ValidatedOrder` holds four records. `O-105` has an invalid money type/format and `O-106` has an invalid timestamp, so they are recorded in the error list.
- Status filtering keeps three `PAID` records; `O-103` is a valid order but does not belong in this report.
- `EnrichedOrder` has two records after `join`; `O-104` has no `customerId=C99` in the reference data and is counted as `unmatched=1`.
- `Map<GroupKey, Totals>` has two groups: `Bắc` `150000` VND and `Nam` `90000` VND.

**Count reconciliation**: `6 = 2 invalid records + 1 non-PAID order + 1 missing reference + 2 aggregated orders`. **Revenue reconciliation**: `SUM(revenue) = 150000 + 90000 = 240000`. The `40000` amount for `O-104` is not included because the example contract uses an `inner join` against referenced regions. In production, records missing a reference should be written to an error stream or pending-review queue along with lineage details.

**Limitation:** A Java `record` is a convenient data-carrier class, but it does not automatically enforce all schema constraints. `ValidatedOrder` is only safe when constructed via `parse` or a validating factory/constructor; other code can still invoke the constructor directly with invalid values. In production systems, enforce invariants at the object creation boundary so code cannot bypass validation.

## 7. When Data Does Not Match the Schema

Anomalies must be handled **before** calculations lose track of the record:

| Case | Example | Possible actions | Impact to record |
|---|---|---|---|
| Missing required field | `orderId=null` | Quarantine, return error code | Order cannot be identified |
| Invalid format | `amountText="abc"` | Quarantine, do not auto-assign `0` | Revenue could be lost if silently dropped |
| Out-of-domain value | `status="UNKNOWN"` | Quarantine or extend schema under control | Avoid misfiltering statuses |
| Duplicate key | Two records with the same `orderId` | Deduplicate/pick version per contract | Do not double-count an order |
| Missing reference | `C99` not yet in customer table | Quarantine or group under `UNKNOWN` if contract permits | `inner join` may reduce row count |
| New column at source | Added `currency` | Check compatibility, update parser | May change monetary meaning and aggregation |
| New timestamp format | ISO UTC changed to local time string | Bump parser version and time zone rule | Risk of wrong dates/windows |

Do not lump all errors into a function returning `null` and drop them via `filter(Objects::nonNull)` without metrics. At scale, retain the **error code**, source identifier, ingestion time, schema version, record position, and replay policy. Error streams must be monitored; dropping data can cause reported numbers to diverge from reality.

## 8. Schema Evolution and Version Compatibility

Schemas evolve as business requirements expand. For example, an initial version only handles VND; the next version needs a `currency` field.

```text
Schema v1:
  orderId, customerId, amount, status, occurredAt

Schema v2:
  orderId, customerId, amount, currency, status, occurredAt, promoCode?
```

This is not just "adding a column": if `amount` can now be USD or VND, the pipeline **must not `SUM(amount)` across multiple currencies** without converting or normalizing units using the specified exchange rate and effective time. For v1 records, defaulting `currency=VND` is only valid if the v1 contract **guarantees all prior amounts were in VND**.

| Change | Risk | Control measure |
|---|---|---|
| Add optional field | Old consumer does not recognize new field or strict parser rejects it | Verify unknown-field tolerance, use appropriate defaults |
| Add required field | Old records lack the field and fail to parse | Version bump, migration, or transition period |
| Rename field | Consumer still looks for the old name | Add alias/adapter or run parallel deployment by version |
| Change type `String` → `Decimal` | Old data contains separators or malformed strings | Controlled normalization, conversion error statistics |
| Change field meaning | Name/type unchanged, but amount shifts from dollars/dong to cents/minor units | Explicit contract versioning and migration |
| Change grouping key | Reports before and after have different group counts | Version results and explain comparison periods |

**Backward compatibility** and **forward compatibility** are relationships among **schema versions, writers, and readers**; they cannot be concluded merely from adding or removing a field. With JSON, Avro, Protobuf, a schema registry, or SQL, compatibility details depend on the format, default rules, and system configuration. You must test **actual consumers**, not just syntactic validity of schema files.

In long-running streaming pipelines, **multiple message versions may coexist** because older events remain in the log. Consumers must know how to read versioned data or support a transition period to avoid crashing on replay. When writing batch outputs, record `schemaVersion` and `contractVersion` to identify which rules produced the report.

## 9. Data Models in Batch, Streaming, and Distributed Processing

**The same record and logical schema** can be operated under different execution models. Each environment adds its own constraints:

| Aspect | Batch | Streaming | Distributed |
|---|---|---|---|
| **Input** | Finite set, usually files/snapshots | Continuous events, potentially multiple versions | Data partitioned across many workers/nodes |
| **Record key** | Deduplicate against chosen snapshot | Distinguish `eventId` and entity key; manage replay | Consistent routing by the same key required |
| **Time** | Select batch date range, fix snapshot | Event time, processing time, windows, late data | Time zones, clocks, and windows must align across nodes |
| **State** | Can hold a `Map` within one run | State by key and window; retention/checkpoint required | State split by partition; recovery and skew handling needed |
| **Errors** | Invalid-record set per `runId` | Side output/dead-letter, retry, replay | Aggregate error reports across partitions |
| **Correctness** | Reproducible results for same snapshot/schema | Handle duplicate events and late-updated results | Combining results must preserve addition/counting and group keys |

### 9.1. Event Time and Windows

To compute revenue every five minutes, the input schema must carry a reliable timestamp field such as `occurredAt`. A record with `occurredAt=08:59` processed at `09:03` should belong to the `[08:55,09:00)` window when using **event time**, not automatically to the processing-time window.

**Watermarks** and *late events* policies determine when window results are emitted, updated, or dropped. A plain `LocalDate` is insufficient for five-minute windowing; you need a sufficiently precise timestamp and consistent time zone/clock conventions.

### 9.2. State and Backpressure

A `Map<GroupKey, Totals>` grows with the number of groups, not necessarily the number of records. However, when the number of customers/keys/windows grows continuously, state can exceed RAM limits. Streaming engines may use a state backend, checkpoints, or out-of-core storage; TTL policies can evict old state, but also alter the ability to handle late events.

If events arrive faster than validate/join/aggregate throughput, the system needs **backpressure or source throttling**, monitoring queue lag, processing latency, state key count, and error rate. A Java `Stream<T>` or `parallelStream()` does not by itself distribute checkpoints, replay, and state across multiple machines.

### 9.3. Data Types Govern Distributed Aggregation

Aggregations such as `COUNT` and `BigDecimal` summation can be computed partially and merged, provided all nodes use the **same unit, filtering rules, grouping keys, and precision**. If one node uses UTC while another uses Vietnam time, daily group results can be wrong even though each node computes accurately locally.

For `AVG`, you must pass **(sum, count)** to merge, rather than averaging per-partition averages when partition sizes differ. For large joins, data usually must be shuffled by key and checked to ensure reference keys do not duplicate rows.

## 10. Verifying the Data Model Before Outputting Results

To make reports explainable and repeatable, verify the **schema**, **record semantics**, and **pipeline invariants**:

1. **Field types:** parse `amount`, `occurredAt`, and `status` per rules; test `null`, empty, malformed, and out-of-domain values.
2. **Identifiers:** `orderId`, `eventId`, and `customerId` have published uniqueness scopes; track duplicates or version conflicts.
3. **Time zones:** test timestamps near midnight UTC and Vietnam time to verify `businessDate`.
4. **After filter:** all retained records satisfy `PAID`; valid non-PAID records are counted separately.
5. **After join:** track unmatched keys and multi-match keys; any disappeared or multiplied monetary amounts must be explainable.
6. **After group:** total `orderCount` equals the number of records fed into aggregation; total `revenue` equals the sum of amounts over that exact set of records.
7. **Versioning:** test records under old/new schemas; stored data can be read and replayed.
8. **Output writes:** unique group keys, appropriate `UPSERT`/overwrite choice, no duplicate results on re-run.
9. **Operations:** track `input_count`, `invalid_count`, `unmatched_count`, lag, state size, backpressure, and sink errors; tag with `runId`/snapshot/schema version.

The Java example satisfies these identities:

```text
raw_count = invalid_count + valid_count
          = 2 + 4 = 6

valid_count = not_paid_count + paid_count
            = 1 + 3 = 4

paid_count = unmatched_count + joined_count
           = 1 + 2 = 3

SUM(output.orderCount) = joined_count = 2
SUM(output.revenue) = 150000 + 90000 = 240000 VND
```

These checks hold under the example contract because the `join` is n:1 with unique customer keys and the processing branches are mutually exclusive. If you use a `left join`, one-to-many join, or split one order into multiple rows, the reconciliation formulas must change to match the model.

## 11. Common Data Modeling Pitfalls

- **Describing fields without describing meaning:** `amount` is numeric, but unclear whether VND or USD, pre-tax or post-tax.
- **Treating the source type as the canonical type:** keeping dates and money as `String` throughout the pipeline so errors only surface during aggregation.
- **Confusing an event key with an order key:** deduplicating every record by `orderId` can drop valid update events.
- **Silently replacing missing values with defaults:** turning a `null` monetary value into `0` under-reports revenue.
- **Ignoring `NULL` in joins:** an inner join can silently drop records without warning.
- **Mixing instants and calendar dates:** grouping `Instant` by UTC date when reports require local business time.
- **Changing schemas without updating the contract:** adding currencies or changing field semantics while continuing to `SUM` as before.
- **Assuming one row per key:** joining against a non-unique reference table can multiply revenue.
- **Assuming Java types enforce all invariants:** constructors, external sources, or serialization can create unvalidated state.
- **Forgetting to record source and schema versions:** making it impossible to explain why two runs produced different numbers.

## 12. Questions and Exercises

1. Distinguish **record**, **field**, **value**, **data type**, and **schema** using an order example with `orderId=O-101`.
2. A source sends `amountText="00123"` and `customerId="00123"`. Why do these two identical character strings need to be handled as different types and meanings?
3. How does `"promoCode": null` differ from JSON omitting `promoCode` completely? Under what circumstances can both be normalized to the same state?
4. Why does `2026-11-01T17:30:00Z` belong to `2026-11-02` when reporting in Vietnam time?
5. If a reference table contains two customer records with the same `customerId`, how will the join and revenue change? What constraints should be added?
6. If schema v2 adds `currency`, what contracts and checks must be updated in a v1 pipeline that currently sums all `amount` values?
7. A streaming system receives events again after a checkpoint. How must `eventId`, `orderId`, and version be distinguished to both avoid double-counting and preserve valid updates?
8. Add a `sourceId` field to `RawOrder`, update the contract, and describe how to track errors per source without altering valid monetary totals.

**Key takeaway:** A **record** is a unit of data; a **field** is a piece of information in the record; a **data type** defines representation; and a **schema** defines structure and serves as the foundation for a **processing contract**. Every normalization, filter, transformation, join, grouping, and aggregation step can alter the schema or validity constraints. Whether using Java Collections/Stream API, batch, streaming, or distributed systems, keep business definitions consistent, manage versions, and verify results at each data boundary.
