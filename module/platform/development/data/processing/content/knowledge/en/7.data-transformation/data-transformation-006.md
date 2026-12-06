# Selecting, Renaming, and Dropping Attributes by Contract

> **Chapter:** Data Transformation  
> **Module:** DATA_PROCESSING — Design data processing pipelines through normalization, filtering, transformation, grouping, joining, and aggregation using Java Collections and the Stream API. Learners distinguish batch, streaming, and distributed processing while managing state, time windows, backpressure, errors, and verification.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **selecting attributes (projection/select)**, **renaming (rename/alias)**, and **dropping (drop)** in a data pipeline.
2. Determine output fields from a **data contract**, covering identifier keys, types, units, semantics, nullability, timestamps, versions, and consumer requirements.
3. Distinguish **pure renaming** from **semantic/type/unit conversion**; avoid choosing new names that cause data to be misinterpreted.
4. Apply rules for handling **missing, null, invalid, colliding, or version-evolving fields**.
5. Use Java 17 and the Stream API to perform allowlist-based projection, validated renaming, and dropping of non-contract fields.
6. Explain how projection affects **joins, group-bys, time windows, deduplication, replayability, lineage, privacy, and performance** in batch and streaming.
7. Test schema transformations using invariants, edge cases, and before/after reconciliation.

## 2. Problem Statement: A Source Event Has More Fields Than Needed

Suppose a payment system emits a successful capture event in JSON:

~~~json
{
  "event_id": "EVT-101",
  "event_type": "PAYMENT_CAPTURED",
  "account_ref": "A01",
  "occurred_at": "2026-11-29T10:00:05Z",
  "captured_amount_vnd": 150000,
  "currency": "VND",
  "schema_version": 1,
  "retry_attempt": 2,
  "debug_token": "internal-only"
}
~~~

Pipeline requirement: **aggregate captured amounts by account and transaction minute**, while remaining able to recognize replayed events. The downstream stage expects a stable structure:

~~~json
{
  "eventId": "EVT-101",
  "accountId": "A01",
  "eventTime": "2026-11-29T10:00:05Z",
  "amountVnd": 150000,
  "currency": "VND",
  "schemaVersion": 1
}
~~~

Source fields omitted from the target structure:

- `retry_attempt` is transport metadata; ingestion may record metrics on it before producing canonical data.
- `debug_token` is internal data that must have access control at the source and **must never cross into analytics outputs**.
- `event_type` was already checked by a filter accepting only `PAYMENT_CAPTURED`. Dropping it from the target structure is valid only when the target contract **guarantees all records share that same event type**.

Conversely, never drop `event_id` if downstream needs it for replay deduplication, and never drop `occurred_at` if grouping by **event time**. Never label a field "redundant" merely because one current query does not read it.

**Semantic caution:** `captured_amount_vnd` means "captured amount," not order value, settled amount, post-refund amount, or accounting revenue. Renaming it to `amountVnd` is acceptable only because **the output contract defines it as the captured amount** and currency is always VND. With multiple currencies, add conversion rules or retain source units; renaming alone never converts currencies.

## 3. Three Fundamental Operations

### 3.1. Selecting Fields (Projection)

Projection picks a subset of attributes from the input record to build the desired structure:

~~~text
Source: {event_id, event_type, account_ref, occurred_at,
         captured_amount_vnd, currency, schema_version,
         retry_attempt, debug_token}

Select: {event_id, account_ref, occurred_at,
         captured_amount_vnd, currency, schema_version}
~~~

In relational algebra, projection is written \(\pi_{\text{selected columns}}(R)\). In Java, it typically corresponds to constructing a **new record/DTO** or a new `Map` containing only contract-approved keys.

**An allowlist (list of permitted fields)** is generally safer than "take everything and remove a few fields": if a producer adds `private_note`, the new field **will not leak automatically** into the output. Relying on `SELECT *` can inadvertently change output schemas or leak sensitive data.

Projection is a **per-row** transformation when each source record produces one target record with no accompanying filter or row explosion. It does not reduce record counts, deduplicate, or clean invalid values.

### 3.2. Renaming (Rename)

Renaming changes **attribute names**, not types, values, or meaning:

~~~text
event_id             -> eventId
account_ref          -> accountId
occurred_at          -> eventTime
captured_amount_vnd  -> amountVnd
schema_version       -> schemaVersion
currency             -> currency
~~~

Renaming `occurred_at` to `eventTime` is valid when the source contract confirms that field truly represents the **business occurrence timestamp**. If it is actually the consumer receive time, renaming it does not turn it into event time.

Renaming must avoid **collisions**: if a source carries both `accountId` and `account_ref` and both map to `accountId`, the contract must specify version rules, precedence, or conflict handling. Never silently keep whichever value happens to iterate last in a map.

### 3.3. Dropping (Drop)

Dropping removes attributes from the record **at a defined output boundary**:

~~~text
retry_attempt -> outside the business processing schema
debug_token   -> forbidden from crossing the analytics boundary
event_type    -> used for filtering, then droppable when output contains only PAYMENT_CAPTURED
~~~

Dropping a field from a pipeline DTO **does not erase it from source systems or raw storage**. Raw data may be retained under separate lineage, security, and retention policies. If a requirement mandates purging sensitive fields everywhere, calling `remove` on a downstream object **does not satisfy that requirement**.

### 3.4. Comparison Table

| Transformation | Changes Field Names | Changes Field Count | Changes Values | Primary Risk |
| --- | --- | --- | --- | --- |
| Projection / select | Can keep unchanged | Usually decreases | Not necessarily | Dropping keys or metadata needed downstream |
| Rename / alias | Yes | Usually unchanged | No, if purely renaming | Misleading name or name collision |
| Drop | Keeps remaining names | Decreases | Keeps remaining values | Losing data needed for dedup, joins, windows, audits |
| Cast / normalize | Optional | Not necessarily | May change | Overflow, wrong time zone, precision loss |
| Derive / compute | Adds or replaces fields | May increase | Yes | Wrong formula, mixed units, unclear nulls |
| Filter | Not necessarily | Not necessarily | Drops **records**, not columns | Dropping valid events by mistake |
| Flatten / explode | Optional | Often shifts columns/rows | Repeats parent values | Multiplying rows and sums in joins/group-bys |

In code, these steps may be combined inside a single transformation function, but during **design and testing**, keep each operation's responsibility distinct.

## 4. Building Input and Output Field Contracts

A solid contract documents **why a field is needed, who supplies it, and how anomalies are handled**, rather than merely listing field names.

### 4.1. Illustrative Field Mapping Table

| Source Field | Target Field | Target Type | Required | Rule |
| --- | --- | --- | --- | --- |
| `event_id` | `eventId` | String | Yes | Non-empty; stable ID across retries |
| `account_ref` | `accountId` | String | Yes | Preserves account identity from source |
| `occurred_at` | `eventTime` | Instant | Yes | Parse offset timestamp into UTC instant |
| `captured_amount_vnd` | `amountVnd` | Long | Yes | VND; non-negative, range-checked |
| `currency` | `currency` | String | Yes | Accepts only `VND` in this example |
| `schema_version` | `schemaVersion` | Integer | Yes | Currently supports version 1 |
| `event_type` | — | String | Yes for filtering | Accepts only `PAYMENT_CAPTURED` |
| `retry_attempt` | — | Integer | No | Record telemetry if needed, then drop |
| `debug_token` | — | String | No | Exclude from output; protect logs/raw storage |

This example uses **non-negative captured amounts**: `amountVnd=0` may be valid if zero-amount captures are allowed; production systems must state clearly whether the rule is `> 0` or `>= 0`. Refunds, chargebacks, and reversals need dedicated event types or formulas rather than silently treating them as negative captures.

### 4.2. Non-Negotiable Contract Properties

- **Grain:** each output record is **one valid payment capture event**, not a customer or a one-minute window.
- **Identity:** `eventId` identifies the event occurrence; if transaction revisions exist, include `paymentId`/`revision` or a version key before summing.
- **Time:** `eventTime` differs from `ingestedAt` and `processedAt`; renaming must preserve the true time source.
- **Units:** `amountVnd` is integer VND; never mix it with cents from another currency.
- **Nullability:** required fields must not be null/missing/blank; optional fields need explicit default rules.
- **Versioning:** field mappings, type parsing, and filter rules depend on `schemaVersion`.
- **Access scope:** sensitive fields reach only authorized consumers.
- **Lineage:** you may need `sourceSystem`, `sourceOffset`, and `contractVersion` in separate metadata even if omitted from the business payload.

If downstream joins on `orderId`, intermediate contracts must retain `orderId` until after the join. If downstream deduplicates on `eventId`, dropping it too early causes replays to double-count money.

### 4.3. Contract-Driven Transformation Order

A simple pipeline:

~~~mermaid
flowchart LR
    S["Raw data source"] --> D["Decode and detect schema"]
    D --> C["Check event type and version"]
    C --> V["Validate types, nulls, and semantics"]
    V --> P["Select + rename + drop via allowlist"]
    P --> A["Dedup / join / aggregate"]
    A --> O["Version-controlled sink"]
    D --> E["Quarantine parse errors"]
    V --> E
    C --> X["Skip out-of-scope types with metrics"]
~~~

Exact step order can be tuned for performance, but **never drop a field before every step that needs it has run**. For example, counting retry attempts must read `retry_attempt` before dropping it; checking event type must precede dropping `event_type`. When inputs carry sensitive fields, log restrictions and access control start **at ingestion**, not at projection.

## 5. Implementing Select, Rename, and Drop

### 5.1. SQL: Explicit Column Selection Instead of `SELECT *`

Assuming the source table already has properly typed columns:

~~~sql
SELECT
    event_id            AS eventId,
    account_ref         AS accountId,
    occurred_at         AS eventTime,
    captured_amount_vnd AS amountVnd,
    currency            AS currency,
    schema_version      AS schemaVersion
FROM raw_payments
WHERE event_type = 'PAYMENT_CAPTURED'
  AND schema_version = 1
  AND currency = 'VND';
~~~

This is a **projection and aliasing** example, not full normalization. If `occurred_at` is stored as text, parse/cast it to a timestamp using DB capabilities and handle conversion errors. Unquoted aliases may be folded to uppercase or lowercase by the database dialect; verify actual output column names.

Columns `retry_attempt` and `debug_token` do not appear because **they are not selected**. Never treat `SELECT *` as a stable contract: when a producer adds a column, downstream receives unexpected fields.

### 5.2. Java 17: Output Record with an Explicit Allowlist

The Java 17 example below uses `Map<String, Object>` to represent a raw record decoded by a source adapter. It selects required fields, renames them into a typed record, checks version, filters out-of-scope events, and sums totals for reconciliation.

~~~java
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class ContractProjectionExample {

    // Output schema: contains only contract-approved fields.
    record CanonicalPayment(
        String eventId,
        String accountId,
        Instant eventTime,
        long amountVnd,
        String currency,
        int schemaVersion
    ) {}

    static String requiredText(Map<String, Object> raw, String field) {
        Object value = raw.get(field);
        if (!(value instanceof String text) || text.isBlank()) {
            throw new IllegalArgumentException("Invalid field: " + field);
        }
        return text;
    }

    static long requiredLong(Map<String, Object> raw, String field) {
        Object value = raw.get(field);
        if (!(value instanceof Long number)) {
            throw new IllegalArgumentException("Expected Long: " + field);
        }
        return number;
    }

    static int requiredInteger(Map<String, Object> raw, String field) {
        Object value = raw.get(field);
        if (!(value instanceof Integer number)) {
            throw new IllegalArgumentException("Expected Integer: " + field);
        }
        return number;
    }

    static CanonicalPayment project(Map<String, Object> raw) {
        int schemaVersion = requiredInteger(raw, "schema_version");
        if (schemaVersion != 1) {
            throw new IllegalArgumentException(
                "Unsupported schema_version: " + schemaVersion
            );
        }

        String eventId = requiredText(raw, "event_id");
        String accountId = requiredText(raw, "account_ref");

        Instant eventTime;
        try {
            eventTime = Instant.parse(
                requiredText(raw, "occurred_at")
            );
        } catch (DateTimeParseException ex) {
            throw new IllegalArgumentException(
                "Invalid occurred_at", ex
            );
        }

        long amountVnd = requiredLong(raw, "captured_amount_vnd");
        if (amountVnd < 0) {
            throw new IllegalArgumentException(
                "Negative captured_amount_vnd"
            );
        }

        String currency = requiredText(raw, "currency");
        if (!"VND".equals(currency)) {
            throw new IllegalArgumentException(
                "Unexpected currency: " + currency
            );
        }

        // Validated projection / rename:
        // do not copy retry_attempt or debug_token into the output.
        return new CanonicalPayment(
            eventId, accountId, eventTime,
            amountVnd, currency, schemaVersion
        );
    }

    static boolean isCaptured(Map<String, Object> raw) {
        return "PAYMENT_CAPTURED".equals(
            requiredText(raw, "event_type")
        );
    }

    public static void main(String[] args) {
        List<Map<String, Object>> input = List.of(
            Map.of(
                "event_id", "EVT-101",
                "event_type", "PAYMENT_CAPTURED",
                "account_ref", "A01",
                "occurred_at", "2026-11-29T10:00:05Z",
                "captured_amount_vnd", 150_000L,
                "currency", "VND",
                "schema_version", 1,
                "retry_attempt", 2,
                "debug_token", "internal-only"
            ),
            Map.of(
                "event_id", "EVT-102",
                "event_type", "PAYMENT_CAPTURED",
                "account_ref", "A01",
                "occurred_at", "2026-11-29T10:00:40Z",
                "captured_amount_vnd", 70_000L,
                "currency", "VND",
                "schema_version", 1,
                "retry_attempt", 0,
                "debug_token", "internal-only"
            )
        );

        // Demo on a small list; production can push each record
        // to a sink instead of collecting all records into a List.
        List<CanonicalPayment> canonical = input.stream()
            .filter(ContractProjectionExample::isCaptured)
            .map(ContractProjectionExample::project)
            .toList();

        canonical.forEach(System.out::println);

        Map<String, Long> totals = canonical.stream()
            .collect(Collectors.toMap(
                CanonicalPayment::accountId,
                CanonicalPayment::amountVnd,
                (a, b) -> Math.addExact(a, b),
                TreeMap::new
            ));

        System.out.println("Total by account: " + totals);
    }
}
~~~

Illustrative output:

~~~text
CanonicalPayment[eventId=EVT-101, accountId=A01, eventTime=2026-11-29T10:00:05Z, amountVnd=150000, currency=VND, schemaVersion=1]
CanonicalPayment[eventId=EVT-102, accountId=A01, eventTime=2026-11-29T10:00:40Z, amountVnd=70000, currency=VND, schemaVersion=1]
Total by account: {A01=220000}
~~~

**Explanation:**

- `filter` keeps events belonging to the business scope. Missing or mistyped `event_type` throws via `requiredText`; skipping other event types is governed at the contract level.
- `project` performs validation, selection, and renaming together. Its output is a **typed record** with six attributes; arbitrary producer fields cannot slip through.
- `eventId` is kept so downstream can deduplicate by event ID; projection in this example **does not yet perform deduplication**.
- `eventTime` is a parsed `Instant`; `processingTime` is never substituted as `eventTime`.
- `Math.addExact` detects `long` overflow during summation in this small example; production code may use wider numeric types or overflow handling.
- `Collectors.toMap` builds an account map to illustrate the next stage; it holds state on the heap. With large key counts, use partitioning/spilling or a state store rather than assuming the Stream API is automatically low-memory.
- `Long` and `Integer` fields in the `Map` are **assumed supplied with those exact types by the source adapter**. Another JSON parser might return `BigDecimal` or `Integer` for JSON numbers; adapters must convert **accurately with range checks** rather than calling `Number.longValue()` and silently truncating decimals.
- In production, validation failures go to quarantine with error codes, source, and timestamp; never print payloads containing `debug_token` to logs.

### 5.3. When Data Exceeds Memory

`input.stream().map(...).toList()` above creates a **list holding all outputs**, which works for teaching and small test sets. Over millions or billions of records, project one record at a time and write immediately:

~~~java
// Pseudocode illustrating I/O boundaries, not a complete program:
while (source.hasNext()) {
    Map<String, Object> raw = source.next();
    if (ContractProjectionExample.isCaptured(raw)) {
        CanonicalPayment projected =
            ContractProjectionExample.project(raw);
        sink.write(projected);
    }
}
~~~

A real `sink.write` needs **bounded buffers, batch sizing, backpressure, retries, and idempotency**. Per-record projection keeps projection memory small, yet **downstream joins, group-bys, sorts, or distincts** may still hold substantial state. Never claim the whole pipeline uses \(O(1)\) memory based solely on the projection step.

### 5.4. Do Not Confuse Renaming with Value Conversion

Another format and unit example:

~~~text
Source:  amount_cents = 12345
Wrong:   simply rename amount_cents -> amountVnd
Right:   define currency, exchange rate, effective time,
         rounding rule, and rate source before converting.
~~~

Renaming `timestamp_text` to `eventTime` is not enough if consumers expect an `Instant`: you must parse it, validate the offset, handle malformed inputs, and define handling for missing time zones.

In SQL, `AS` renames a column; it **does not cast**. In Java, assigning a value to a new field is a pure rename only if **neither type nor semantics changes**; parsing `Instant` in the example is an explicit normalization step governed by contract.

## 6. Handling Missing Fields, Nulls, Type Mismatches, and Collisions

### 6.1. Input Data Scenarios

| Scenario | Example | Recommended Handling in Example Contract |
| --- | --- | --- |
| Required field missing | No `event_id` | Quarantine/reject; never synthesize a replacement ID |
| Required field is null | `"account_ref": null` | Reject or apply an explicitly approved policy |
| Empty string | `"account_ref": ""` | Reject since account cannot be identified |
| Optional field missing | No `retry_attempt` | No impact on canonical schema |
| Wrong numeric type | `"captured_amount_vnd": "150000"` | Controlled parser conversion if contract permits, or reject |
| Fractional number | `150000.7` in integer VND field | Reject; never silently truncate decimals |
| Missing time zone | `"occurred_at": "2026-11-29 10:00:05"` without offset | Reject or apply explicitly specified time zone |
| Unsupported schema version | `schema_version = 3` | Route to new-version branch or quarantine |
| Alias rename collision | Both `account_ref` and `accountId` map to one name | Check for conflict; never silently overwrite |
| Unknown new source field | `private_note` newly appears | Allowlist excludes it; log contract drift if monitored |
| Semantically mismatched value | `currency=USD` in a field named `captured_amount_vnd` | Reject or route to approved conversion branch |
| Required field dropped | Drop `event_id` before dedup | Downstream contract fails; tests must catch it |

Note that **missing differs from null**. With a plain `Map`, `get(key) == null` may mean either key absent or mapped to `null`; if business logic differentiates them, check `containsKey`. With JSON, distinguish **absent field**, **explicit `null`**, and **empty string**.

### 6.2. Renaming Producing Two Identical Target Names

Suppose a new source schema carries:

~~~json
{
  "account_ref": "A01",
  "account_id": "A99"
}
~~~

If the system maps both aliases to `accountId`, calling `put("accountId", ...)` twice retains whichever runs last. Results can silently corrupt without raising errors.

Strict rules:

1. Determine **schema version** before selecting the mapping path.
2. Check whether old and new alias fields share the exact same semantics.
3. When both appear simultaneously, **compare them or apply a published precedence order**; quarantine conflicting values.
4. Ensure each target field has **one authoritative source or one explicit derivation expression**.
5. Run contract tests covering "old only," "new only," "both," and "neither."

When a producer supports a transition window emitting both old and new names, you may accept records where **both values agree**, then deprecate the old name on an agreed schedule.

## 7. Schema Evolution: Never Rely on Field Names Staying Fixed Forever

Suppose version 1 sends `account_ref`, while version 2 renames it to `account_id`. The canonical contract still requires `accountId`.

| Source Version | Source Name | Canonical Name | Rule |
| --- | --- | --- | --- |
| 1 | `account_ref` | `accountId` | Read and validate under v1 |
| 2 | `account_id` | `accountId` | Read and validate under v2 |
| Unknown | ? | — | Quarantine; never guess |

A maintainable code structure:

~~~java
// Pseudocode: readV1/readV2 must implement separate mappings.
int version = requireSchemaVersion(raw);
CanonicalPayment payment = switch (version) {
    case 1 -> readV1(raw);
    case 2 -> readV2(raw);
    default -> throw new UnsupportedSchemaVersion(version);
};
~~~

This illustrates **version-based branching**; the helper methods and exception above are placeholders.

In real APIs, use a **schema registry or contract versioning** to separate compatible changes from breaking ones. Adding an optional field can usually be ignored by older consumers; removing a required field or changing units/statuses may require contract bumps and backfills.

### 7.1. Four Categories of Changes to Evaluate

- **Adding a field:** an allowlist keeps outputs stable, yet check whether the new field alters the semantics of existing fields.
- **Renaming a field:** requires alias migration, versioned mappings, and collision checks.
- **Changing type:** `int` to `long` can be safe within range; `long` to `double` risks precision loss for money.
- **Changing meaning while keeping the name:** `amountVnd` shifting from captured amount to net-of-refund amount is a **breaking business-contract change**, which schema validation alone cannot catch.

### 7.2. Deprecating a Contract Field Requires Planning

Before dropping a field from a canonical output consumed by multiple downstream systems, inspect the **dependency graph**: joins, dedup, security, audits, dashboards, backfills, ML features, and downstream stores. To retire a field safely:

1. Announce the deprecation, target version, and migration timeline.
2. Update consumers to use replacement fields or adjust their logic.
3. Test compatibility during dual-support transitions per policy.
4. Drop the field from the output schema only once zero dependencies remain.

That is why **dropping a field inside an intermediate step** and **removing it from a public contract** are two distinct decisions.

## 8. Nested Data and Lists: Projection Must Respect Grain

### 8.1. Selecting Fields Inside Nested Objects

Example:

~~~json
{
  "orderId": "O100",
  "customer": {
    "id": "C1",
    "name": "An",
    "phone": "0000000000"
  },
  "items": [
    {"lineNo": 1, "sku": "P1", "qty": 2},
    {"lineNo": 2, "sku": "P2", "qty": 1}
  ]
}
~~~

If the output contract requires only `orderId` and `customer.id`, produce:

~~~json
{
  "orderId": "O100",
  "customerId": "C1"
}
~~~

This is **nested-path projection** plus renaming `customer.id → customerId`; `name` and `phone` are excluded from the output. Decide explicitly how to handle null/missing `customer` or `customer.id`, or conflicts if both top-level `customerId` and `customer.id` appear with different values.

### 8.2. Selecting Fields Inside Arrays Can Multiply Record Counts

If you need per-item `sku` analysis:

~~~text
Input:  1 order, items=[P1, P2]
Output: 2 item rows
    {orderId: O100, lineNo: 1, sku: P1}
    {orderId: O100, lineNo: 2, sku: P2}
~~~

This involves **explode/flatMap**, not projection alone. Retain parent key `orderId` and line key `lineNo` to preserve output grain. Counting post-explode rows as orders, or exploding multiple arrays in a Cartesian product, corrupts reports.

**Lesson on dropping fields:** dropping `customer.phone` from analytics payloads reduces sensitive data exposure, whereas dropping `lineNo` when SKUs can repeat within an order destroys line identity needed for accurate updates and deletes.

## 9. Impact on Batch, Streaming, and Distributed Pipelines

Projection/rename/drop are **stateless per-record transformations** when evaluated independently. However, their outputs determine the correctness of **stateful** downstream operations.

### 9.1. Batch

Batch jobs read a bounded snapshot/file, apply contract-versioned mapping, then join, group, and write outputs. Because records may be re-read during backfills, projection must be:

- **Deterministic and reproducible:** same input and contract version yield the same canonical record.
- **Preserving reconciliation keys:** retain source IDs, versions, or manifest/run IDs as needed.
- **Consistent on errors:** schema failures must never turn into differing default values across runs.
- **Version-appropriate over time:** historical backfills may require v1 mapping even if producers are now on v2.

### 9.2. Micro-Batch and Streaming

Streaming receives continuous events that may arrive duplicated, late, or out of order. Projection must preserve the fields downstream relies on:

| Retained Attribute | Why It Matters in Streaming |
| --- | --- |
| `eventId` | Detects duplicate deliveries; supports idempotency |
| `accountId` | Partitions/groups by account |
| `eventTime` | Assigns events to event-time windows |
| `amountVnd` and `currency` | Aggregates with accurate units |
| `schemaVersion` or contract metadata | Selects mapping and aids debugging on schema changes |
| Business revision (if applicable) | Distinguishes redeliveries from legitimate updates |

Dropping `eventTime` and keeping processing time shifts transaction-time revenue windows whenever events arrive late. Watermarks and late-event policies cannot fix a dropped original timestamp.

Dropping `eventId` before deduplication lets events replayed after a sink/checkpoint failure be double-counted. Note that **keeping `eventId` alone does not guarantee exactly-once**: you still need deduplication logic, checkpointed state, and idempotent/transactional sinks.

Projection is often placed early to shrink payload sizes over the network; however, if filters need `event_type` or joins need `orderId`, run those steps first or carry the fields across the required boundary.

### 9.3. Distributed Processing and I/O Optimization

In columnar storage, **projection pushdown** lets readers load only requested columns. Combined with predicate/filter pushdown, engines can skip non-matching data blocks without reading full records.

This saves I/O and memory **when the file format, connector, and execution engine actually support it**. If the source is newline-delimited JSON, parsers typically still read whole lines to locate structure and fields; never claim all projections save equal bandwidth.

In distributed pipelines, **early rename/drop** shrinks record sizes across shuffles, yet still verify:

- Are **partition, join, and event-time keys** preserved?
- Does it alter hash/partition semantics or introduce skew?
- Are all workers running the exact same contract version and schema mapping?
- Does the reduced record retain enough data for retries, replays, audits, and corrections?
- Does the sink support upserts/transactions/versioning or only appends?

If downstream aggregates by account and minute, state still grows with **the number of open keys/windows**; projection reduces bytes per record without changing the asymptotic complexity of `groupingBy` or window state.

### 9.4. Observability and Error Handling

Useful pipeline metrics:

| Metric | Meaning |
| --- | --- |
| `inputRecords` | Records received from source |
| `filteredEventType` | Records outside the requested event type |
| `invalidSchema` | Records failing version or schema checks |
| `missingRequiredField` | Records lacking a required field |
| `invalidTypeOrUnit` | Records failing type casting or unit checks |
| `projectionSucceeded` | Canonical records successfully produced |
| `contractDrift` | Unexpected fields or types detected |
| `duplicateEventId` | Replayed events caught downstream |
| `publishedRecords` | Records confirmed written by sink |
| `outputLag` | End-to-end latency to output |

Never dump sensitive payloads into logs to explain errors. Log **error code, field name, source offset, schema version, trace ID**, and route quarantined records under policy-enforced access controls.

## 10. Testing Contracts and Invariants

### 10.1. Test Matrix

| Test Case | Input | Expectation |
| --- | --- | --- |
| Happy path | Valid v1 `PAYMENT_CAPTURED` event | Canonical record with all six fields, right types and values |
| Non-allowlisted field | Extra `debug_token` present | Field omitted from output |
| Producer adds field | Extra `private_note` present | Output schema stays unchanged |
| Missing ID | Absent `event_id` | Error per contract; no synthetic ID generated |
| Missing timestamp | Absent `occurred_at` | Error; never substitute processing time |
| Invalid timestamp | `occurred_at="29/11/2026"` | Error or version-specific parser |
| Wrong amount type | `captured_amount_vnd="150000"` | Controlled conversion if permitted, or reject |
| Wrong unit/currency | `currency="USD"` | Never blindly assign into `amountVnd` |
| Old and new fields both present | `account_ref=A01` and `account_id=A99` | Conflict handled per version rule |
| Unsupported version | `schema_version=3` | Never guess field mapping |
| Duplicate delivery | Two records with same `event_id` | Projection emits identical records; downstream dedup handles |
| Late input | `eventTime=10:00`, received at 10:02 | Retains `eventTime=10:00` |
| Other event type | `event_type=PAYMENT_FAILED` | Filtered per contract and counted |
| Producer omits debug field | No `retry_attempt` | Canonical schema unaffected |
| Very large input | Millions of records | Stream to sink; do not force full `toList()` |

### 10.2. Invariants to Preserve

**Invariant 1 — Stable output schema.** Under contract v1, every output record has **exactly the six attributes** listed in the mapping table; adding columns upstream never leaks extra fields downstream.

**Invariant 2 — Value and identity preservation.** For valid records, rename/projection leaves `eventId`, `accountId`, and `amountVnd` unchanged in business meaning. Parsing `Instant` preserves the exact absolute instant of the offset string.

**Invariant 3 — No record-count change from projection.** Given \(N\) valid records after filtering and no explode/dedup inside projection, there are \(N\) canonical records. Any difference must be explained by another business step or processing errors.

**Invariant 4 — No loss of attributes required downstream.** Join, dedup, and window stages must receive required keys, versions, and timestamps until their work completes.

**Invariant 5 — No leakage of forbidden fields.** Outputs, logs, and sinks contain neither `debug_token` nor unauthorized fields. Check **error/trace payloads** as well, not only the happy path.

**Invariant 6 — Replays yield identical results.** Same record, same contract version, and same rules produce the exact same canonical record. Single-effect sink writes additionally require idempotency/checkpointing.

### 10.3. Sample Dataset Reconciliation

For the two valid records `EVT-101` and `EVT-102`:

~~~text
After select/rename/drop:
  Valid input events:      2
  Canonical events:        2
  eventId list:            [EVT-101, EVT-102]
  Total for A01:           150000 + 70000 = 220000 VND
  Both eventTimes within:  [10:00:00, 10:01:00) UTC
  debug_token in output?   No
~~~

Final sign-off checks should compare fields against the contract, verify pre/post-filter counts, check keys/currencies/timestamps, tally rejected records, and confirm zero forbidden fields. For financial data, reconcile totals against an authoritative source over the same scope/snapshot.

## 11. Practice Exercises

**Exercise 1 — Projection or filter?** A record has 12 fields. One requirement keeps 6 fields; another keeps only `PAYMENT_CAPTURED` events. Which operation does each represent?

**Answer:** Choosing 6 attributes is **projection/select**; keeping only one event type is **record filtering**. Both can run together, but they act along different axes of the dataset.

**Exercise 2 — Is renaming enough?** A source supplies `amount_cents=12345` and `currency=USD`. The contract needs `amountVnd`. Can you simply alias `amount_cents AS amountVnd`?

**Answer:** No. You need unit conversion using an approved exchange rate, effective time, and rounding rule; renaming alone corrupts the semantics.

**Exercise 3 — Dropping breaks deduplication.** A consumer uses `eventId` to deduplicate, but the transformation layer drops it because dashboards do not display IDs. What goes wrong?

**Answer:** The consumer loses the key needed to recognize replayed events, so replays can double-count transactions. Keep the ID in intermediate schemas or pass it as metadata until deduplication completes.

**Exercise 4 — Version change.** The producer migrates `account_ref` to `account_id` in v2. If an event contains both fields with conflicting values, which one should win?

**Answer:** Follow the defined version and conflict policy, which may require quarantining the record. Never pick based on map iteration order or whichever field is read first.

**Exercise 5 — Nested data.** An order contains three items. We select `orderId` and `items[].sku`, then explode. How many output rows are produced? Is this purely projection?

**Answer:** Usually three item rows. Beyond selecting fields, **explode** changes the grain and multiplies row counts. Retain item keys if updates or deduplication are needed.

**Exercise 6 — Memory.** The reader uses `Files.lines`, yet the projection ends with `toList()` over 100 million records. Is heap usage guaranteed small?

**Answer:** No. `toList()` buffers every record. Process per record and write to a bounded-buffer sink; downstream group/join/sort steps still require appropriate state sizing.

**Exercise 7 — Data policy.** A producer adds a sensitive `private_note` field, while the consumer uses `SELECT *`. What goes wrong and how do you fix it?

**Answer:** The new field can reach unauthorized systems and mutate the output schema. Switch to an **allowlist**, manage contract versions, monitor schema drift, and scrub logs/error payloads too.

---

**Key takeaway:** Selecting, renaming, and dropping attributes are foundational operations in DATA_PROCESSING, yet correctness comes from the **data contract**. Every field needs clear **meaning, type, unit, authoritative source, lifecycle, and consumers**. Safe projection stabilizes outputs and trims unnecessary data; renaming must preserve semantics; dropping is safe only when it never compromises **joins, deduplication, event-time processing, recovery, or reconciliation**.
