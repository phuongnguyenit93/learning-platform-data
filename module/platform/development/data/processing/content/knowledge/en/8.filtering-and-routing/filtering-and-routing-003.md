# Defining Behavior When Conditions Encounter Null or Missing Data

In **DATA_PROCESSING** pipelines, normalization, filtering, transformation, grouping, join, and aggregation steps often rely on conditions such as "confirmed order", "amount greater than 0", "country code within supported scope", or "record has a routing key". A seemingly simple condition can encounter missing fields, `null` values, wrong types, or an undetermined result. Writing a `filter` without defining how those cases behave makes a pipeline prone to **wrongly dropping data**, **letting unverified records slip through**, **throwing `NullPointerException`**, or **marking a source as successfully processed even though records actually vanished**.

This topic belongs to the **Filtering and Routing** chapter. The goal is to design a **condition evaluation contract**: recognize data states, choose behavior when information is insufficient, record reasons, and route records to the right processing branch. The contract must apply consistently across **Java Collections and the Stream API**, bounded batches, continuous streaming, and distributed processing systems.

## 1. Distinguishing Null, Missing Data, Empty, and Wrong Type

A data field can fall into several distinct states:

| State | Illustrative JSON for `riskApproved` | Possible Meaning | Automatically Treated as `false`? |
|---|---|---|---|
| Present and valid, value `true` | `{"riskApproved": true}` | Approved | No |
| Present and valid, value `false` | `{"riskApproved": false}` | Rejected approval | It is a valid `false` |
| Present but `null` | `{"riskApproved": null}` | Undetermined, unentered, or intentionally cleared depending on contract | **Not automatically** |
| Missing field | `{}` | Source omitted field or different schema | **Not automatically** |
| Present with wrong type | `{"riskApproved": "true"}` | String, not boolean per schema | Must not guess |
| Present with empty string | `{"riskApproved": ""}` | Data present but invalid when boolean is required | No |
| Present with default-like numeric value | `{"riskApproved": 0}` | Number 0; might be a status code in another schema | Convert only if contract allows |

For list fields, you must also separate `items=[]` (valid empty array) from `items=null` and completely omitting the `items` key. For text fields, `""`, whitespace-only strings, and `null` usually need separate rules. For numbers, **0 is an actual number**, not equivalent to "no data". For timestamps, a malformed string differs from a missing timestamp.

In analytical systems, **SQL `NULL`** represents an unknown/absent value in the SQL model; **Java `null`** is an absent reference; **an absent JSON field** means that member does not exist. They may map to one another in certain steps, yet they do not mean the exact same thing in every context.

### Why Does This Rule Affect Results?

Suppose a filter accepts only risk-approved orders:

```text
riskApproved = true    -> keep
riskApproved = false   -> exclude by business rule
riskApproved = null    -> cannot decide yet
riskApproved absent    -> cannot decide yet, and may also be a schema violation
```

If all four non-true cases are collapsed into `false`, the pipeline silently drops unchecked orders or fields missing due to schema version bugs. If everything "not false" is collapsed into true, the pipeline may admit unapproved orders into results. Therefore, you must **distinguish an unmet condition from an unevaluatable condition**.

## 2. Designing Evaluation Outcomes: TRUE, FALSE, UNKNOWN

At the business layer, a comparison on complete data yields **TRUE** or **FALSE**. When required data is unavailable or untrustworthy, the evaluation can be **UNKNOWN**.

| Outcome | Meaning | Reference Default Action |
|---|---|---|
| `TRUE` | Sufficient data to prove the condition holds | Pass filter or route to `ACCEPT` |
| `FALSE` | Sufficient data to prove the condition fails | Route to `REJECT` with reason |
| `UNKNOWN` | Insufficient valid information to conclude | Route to `QUARANTINE` / `NEEDS_REVIEW`; may retry or enrich per policy |

`UNKNOWN` does not mean a record is definitely wrong. Conversely, it must not be let through simply because the condition has not been proven false.

For critical conditions such as access permissions, payment eligibility, or risk approval, the standard safe policy is **do not accept when the outcome is UNKNOWN**, while preserving the record and reason for investigation. For less sensitive data, such as an optional description field, the business may permit a default value. That default must be declared in the **schema/processing contract**, not guessed inside each `filter` call.

### Three-Valued Logic Table

SQL-style three-valued logic laws illustrate how conditions combine:

| A | B | `A AND B` | `A OR B` |
|---|---|---|---|
| TRUE | TRUE | TRUE | TRUE |
| TRUE | FALSE | FALSE | TRUE |
| TRUE | UNKNOWN | UNKNOWN | TRUE |
| FALSE | FALSE | FALSE | FALSE |
| FALSE | UNKNOWN | FALSE | UNKNOWN |
| UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |

In addition: `NOT TRUE = FALSE`, `NOT FALSE = TRUE`, `NOT UNKNOWN = UNKNOWN`.

For example, consider "`country = VN AND riskApproved = true`". If `country=SG` (FALSE) and `riskApproved` is unknown (UNKNOWN), the three-valued logical result of the entire expression is **FALSE**. However, a system whose contract **enforces checking all required fields before routing** may still send the record to `QUARANTINE` for missing data before checking business rules. That is a **validation precedence rule**, which must be stated explicitly; it is not a different truth table.

In Java, `Stream.filter` accepts a `Predicate<T>` that must return a primitive `boolean`. Java does not natively provide `UNKNOWN` for `Predicate`. Thus, preserving three states requires **evaluating into a dedicated result type** before calling a filter or router.

## 3. Lock Down Per-Field Policies Before Writing Predicates

A sample contract table for an order event:

| Field | Contract Type | When Missing | When `null` | When Wrong Type | When Valid Value Present |
|---|---|---|---|---|---|
| `orderId` | Non-blank string | `QUARANTINE`, `ORDER_ID_MISSING` | `QUARANTINE`, `ORDER_ID_NULL` | `QUARANTINE`, `ORDER_ID_INVALID` | Used as trace key |
| `country` | Normalized country code string | `QUARANTINE` | `QUARANTINE` | `QUARANTINE` | Only `VN` accepted in example |
| `riskApproved` | Boolean | `QUARANTINE` | `QUARANTINE` | `QUARANTINE` | `true` accepts, `false` rejects per business rule |
| `amount` | Non-negative `BigDecimal` | `QUARANTINE` | `QUARANTINE` | `QUARANTINE` | Must be greater than 0 to be accepted |
| `couponCode` | Optional string | Treated as no coupon **per contract** | Also treated as no coupon if contract declares | `QUARANTINE` or normalization error | If present, verify code and validity |

Additional processing order rules:

1. **Validate presence and types** before executing business rules. Missing, null, wrong-type required fields or schema constraint violations → `QUARANTINE` with a specific reason code.
2. Once data is valid, apply business rules. E.g., `country != VN`, `riskApproved == false`, `amount == 0` → `REJECT` with reason.
3. Only `ACCEPT` when all mandatory conditions hold.
4. When a record has multiple validation errors, this example records the **first error in field order**. If collecting all errors is needed, define a reason list and handle independently; do not rely on arbitrary evaluation order.

**Distinguishing outcomes:** `QUARANTINE` handles missing/invalid data needing remediation; `REJECT` is a business decision made with complete data. Both branches may stay absent from the final output, yet must be **counted and stored separately**.

With a data source carrying `schemaVersion`, a previously optional field may become required. Merging missing and null may be compatible with older schemas, provided you document **which version applies which policy**. Never treat "source omitted field" as "source sent false".

## 4. Common Null Pitfalls in Java

### Calling a Method on a Null Reference

```java
// Can throw NullPointerException when order.country() == null:
boolean isVietnam = order.country().equals("VN");
```

Flipping the comparison makes string equality safer in some cases:

```java
boolean isVietnam = "VN".equals(order.country());
```

Yet getting `false` when `country == null` **does not by itself tell you** whether the record was rejected for a non-VN country or missing data. If it is a required field, validate first.

### Auto-Unboxing a `null` `Boolean`

```java
Boolean approved = order.riskApproved();

// Fails when approved can be null: Java tries to unbox Boolean to boolean.
if (approved) {
    // ...
}

// Does not throw unboxing NPE, but needs a separate policy for null.
boolean confirmed = Boolean.TRUE.equals(approved);
```

`Boolean.TRUE.equals(null)` returns `false` and is technically safe. However, if you want to distinguish "rejected" from "unknown", do not rely solely on `confirmed=false`.

### Comparing Against Absent Numbers or Dates

```java
// Can NPE if amount is null:
boolean eligible = amount.signum() > 0;

// Can NPE if occurredAt is null:
boolean recent = occurredAt.isAfter(cutoff);
```

A better approach is checking at the data boundary, converting into validated domain types, and preserving error reasons. Do not coerce null numbers to 0 because "amount unknown" differs from "amount equals 0".

### Chained Conditions Can Mask Nulls

```java
boolean eligible = order != null
        && order.country() != null
        && "VN".equals(order.country())
        && Boolean.TRUE.equals(order.riskApproved());
```

This snippet avoids some NPEs via short-circuiting, but only returns `true`/`false`. It does not distinguish unsupported country, missing country, rejected risk, or undetermined risk; nor does it emit reasons for the failure branch.

**When data comes from external sources, the right question is not only "how do I avoid an NPE?" but also "how should a record that would previously have triggered an NPE be routed?"**

## 5. Distinguishing Missing Keys from Null-Valued Keys in Java Maps

With `Map<String,Object>`, `get` can return `null` in **two** cases:

- The key **is absent** from the map.
- The key **is present** with its value set to `null`.

To distinguish them, use `containsKey`:

```java
import java.util.HashMap;
import java.util.Map;

Map<String, Object> row = new HashMap<>();

// Field completely missing:
System.out.println(row.containsKey("riskApproved")); // false
System.out.println(row.get("riskApproved"));         // null

// Field present with explicit null:
row.put("riskApproved", null);
System.out.println(row.containsKey("riskApproved")); // true
System.out.println(row.get("riskApproved"));         // null

// Valid false boolean field:
row.put("riskApproved", false);
System.out.println(row.containsKey("riskApproved")); // true
System.out.println(row.get("riskApproved"));         // false
```

`Map.of(...)` rejects `null` keys or values; hence the example deliberately uses `HashMap`. This matters when modeling JSON payloads containing explicit nulls.

When using Jackson's JSON tree model, `JsonNode.get("field")` typically returns a Java `null` reference when the field **does not exist**; an explicit JSON null field is represented by a **`NullNode`** with `isNull() == true`. `has("field")` checks presence (including null), while `hasNonNull("field")` is true only when present and not JSON null. Verify exact behavior against your library version and deserialization setup.

Deserializing directly into a POJO/record with a `Boolean` field can turn both "missing" and "explicit null" into Java `null`. If the contract requires distinguishing them, **check at parse time** or use a three-state type, presence metadata, or custom deserialization.

## 6. Java 17 Pattern: Explicit Routing on Missing Data

The example below receives `Map<String,Object>` rows that are **already parsed** but not yet schema-validated. In the example, money must be `BigDecimal`, country a normalized string, and risk approval a boolean. A valid record is accepted if:

```text
country == "VN"
AND riskApproved == true
AND amount > 0
```

Validation rules check all required fields before business conditions. Thus missing/null/wrong-type values go to `QUARANTINE`; valid records failing business conditions go to `REJECT`.

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

public final class NullAwareOrderRouter {

    enum Decision { ACCEPT, REJECT, QUARANTINE }

    record Result(String orderId, Decision decision, String reason) {}

    static final List<String> REQUIRED_FIELDS =
            List.of("orderId", "country", "riskApproved", "amount");

    static Result route(Map<String, Object> row) {
        String sourceId = row.get("orderId") instanceof String id
                ? id : "<unknown>";

        // Step 1: Check presence and explicit null.
        for (String field : REQUIRED_FIELDS) {
            if (!row.containsKey(field)) {
                return new Result(sourceId, Decision.QUARANTINE,
                        field + "_MISSING");
            }
            if (row.get(field) == null) {
                return new Result(sourceId, Decision.QUARANTINE,
                        field + "_NULL");
            }
        }

        // Step 2: Check types and schema constraints.
        if (!(row.get("orderId") instanceof String id)
                || id.isBlank()) {
            return new Result(sourceId, Decision.QUARANTINE,
                    "orderId_INVALID");
        }
        if (!(row.get("country") instanceof String country)
                || country.isBlank()) {
            return new Result(sourceId, Decision.QUARANTINE,
                    "country_INVALID");
        }
        if (!(row.get("riskApproved") instanceof Boolean approved)) {
            return new Result(sourceId, Decision.QUARANTINE,
                    "riskApproved_INVALID_TYPE");
        }
        if (!(row.get("amount") instanceof BigDecimal amount)
                || amount.signum() < 0) {
            return new Result(sourceId, Decision.QUARANTINE,
                    "amount_INVALID");
        }

        // Step 3: Data is valid; apply business rules.
        if (!"VN".equals(country)) {
            return new Result(id, Decision.REJECT,
                    "COUNTRY_NOT_SUPPORTED");
        }
        if (!approved) {
            return new Result(id, Decision.REJECT,
                    "RISK_NOT_APPROVED");
        }
        if (amount.signum() == 0) {
            return new Result(id, Decision.REJECT,
                    "NON_POSITIVE_AMOUNT");
        }
        return new Result(id, Decision.ACCEPT, "ELIGIBLE");
    }

    static Map<String, Object> sample(
            String id, String country, Object approved, Object amount) {
        Map<String, Object> row = new HashMap<>();
        row.put("orderId", id);
        row.put("country", country);
        row.put("riskApproved", approved);
        row.put("amount", amount);
        return row;
    }

    public static void main(String[] args) {
        List<Map<String, Object>> input = new ArrayList<>();

        input.add(sample("O1", "VN", true, new BigDecimal("150")));
        Map<String, Object> missingCountry =
                sample("O2", "VN", true, new BigDecimal("100"));
        missingCountry.remove("country");
        input.add(missingCountry);
        input.add(sample("O3", "VN", null, new BigDecimal("90")));
        input.add(sample("O4", "SG", true, new BigDecimal("100")));
        input.add(sample("O5", "VN", false, new BigDecimal("50")));
        input.add(sample("O6", "VN", true, BigDecimal.ZERO));
        input.add(sample("O7", "VN", "true", new BigDecimal("25")));

        // Evaluate each record once to preserve all outcome branches.
        List<Result> outcomes = input.stream()
                .map(NullAwareOrderRouter::route)
                .toList();

        Map<Decision, Long> counts = outcomes.stream()
                .collect(Collectors.groupingBy(
                        Result::decision,
                        Collectors.counting()));

        outcomes.forEach(System.out::println);
        System.out.println("Counts: " + counts);
    }
}
```

Logical results of the seven records:

| Record | Special Field | Branch | Reason Code |
|---|---|---|---|
| O1 | `VN, true, 150` | `ACCEPT` | `ELIGIBLE` |
| O2 | Missing `country` | `QUARANTINE` | `country_MISSING` |
| O3 | `riskApproved=null` | `QUARANTINE` | `riskApproved_NULL` |
| O4 | `country=SG` | `REJECT` | `COUNTRY_NOT_SUPPORTED` |
| O5 | `riskApproved=false` | `REJECT` | `RISK_NOT_APPROVED` |
| O6 | `amount=0` | `REJECT` | `NON_POSITIVE_AMOUNT` |
| O7 | `riskApproved="true"` (string) | `QUARANTINE` | `riskApproved_INVALID_TYPE` |

Summary: **1 ACCEPT, 3 REJECT, 3 QUARANTINE**. No record vanished during evaluation; routing results for all seven cases were recorded.

The pattern uses `String`/`Boolean`/`BigDecimal` at the Java layer. If a JSON parser defaults to producing `Integer`, `Double`, or another numeric type, perform **controlled normalization during parsing** before invoking the router; do not coerce numeric types arbitrarily inside predicates. For money, `BigDecimal` is generally more appropriate than floating-point numbers.

**Example limitations:** it generates routing results in memory for illustration. In production, attach input ID/offset, raw payload, schema version, ingestion time, quarantine destination, and recoverable output writes. `Result` in the example carries only the decision outcome, not the payload for the sink. A `row == null` Java record also needs boundary checking before calling `route`; the example assumes every list element is a non-null `Map`.

## 7. Do Not Turn Predicates into Error-Hiding Spots

A quick-to-write pattern that is hard to audit:

```java
// Looks convenient, yet silently discards records missing data:
List<Map<String, Object>> valid = input.stream()
        .filter(row -> "VN".equals(row.get("country"))
                && Boolean.TRUE.equals(row.get("riskApproved")))
        .toList();
```

In this snippet, a record with `country=null`, missing `country`, and `country=SG` are all dropped identically. `riskApproved=false` and `riskApproved=null` are likewise dropped identically. The post-`filter` result **retains no reason**, so downstream cannot reconcile lost data.

Follow this flow instead:

```text
[Read, parse raw data]
             |
             v
[Schema check / distinguish missing, null, wrong type]
          /       \
         /         \--- data error ---> [Quarantine with reason]
        v
[Evaluate business condition]
       /       \
      /         \--- FALSE -----------> [Reject with reason]
     v
   TRUE
     |
     v
[Normalize/enrich/join/aggregate] ---> [Commit main sink]
```

If writing records to `QUARANTINE` can also fail, you must have proper error-handling/rollback mechanisms; never checkpoint the source simply because the quarantine branch was **computed** without being durably written.

When you only need accept-or-exclude and a separate validation step already persists full reasons, `Stream.filter` remains a solid choice. The point is **keeping the purpose and scope of the predicate explicit**.

## 8. When Full Semantics Must Be Kept: Three-State Value Types

If a schema needs to distinguish "key absent" from "key present with null" after parsing, you can model it explicitly:

```java
import java.util.Map;
import java.util.Objects;

sealed interface FieldState<T>
        permits Missing, ExplicitNull, Present {}

record Missing<T>() implements FieldState<T> {}

record ExplicitNull<T>() implements FieldState<T> {}

record Present<T>(T value) implements FieldState<T> {
    Present {
        Objects.requireNonNull(value, "present value");
    }
}

final class FieldReader {
    static FieldState<Object> readField(
            Map<String, Object> row, String field) {
        if (!row.containsKey(field)) {
            return new Missing<>();
        }
        Object value = row.get(field);
        return value == null
                ? new ExplicitNull<>()
                : new Present<>(value);
    }
}
```

The `FieldState` type models the three states **MISSING**, **EXPLICIT_NULL**, and **PRESENT**. PRESENT data still requires **type and constraint validation** (for example, the string `"true"` does not automatically become a Boolean). In a real application you can add `Invalid(reason)` as a fourth state or return a separate validation structure.

You do not necessarily need a sealed interface for every field. What matters is **not losing information at the parse layer** when the business contract needs to distinguish the three states.

`Optional<T>` works well to express **presence/absence** of a value in Java API return types, but `Optional.empty()` does not naturally distinguish "missing field" from "explicit null field". If the two states have different rules, a richer result type is needed.

## 9. Comparison with SQL: NULL in WHERE and JOIN

In standard SQL, comparisons with `NULL` normally yield **UNKNOWN**:

```sql
-- Incorrect for checking NULL:
WHERE risk_approved = NULL

-- Correct when filtering rows that are NULL:
WHERE risk_approved IS NULL

-- Keeps only records where condition is TRUE:
WHERE risk_approved = TRUE
```

With `WHERE`, rows evaluating to FALSE **or UNKNOWN** are not selected. That does not mean the system classified the reason. If a Java pipeline mirrors `WHERE risk_approved = TRUE` using `Boolean.TRUE.equals(...)`, `false` and `null` rows are likewise excluded, yet data-error observability still requires counting them separately.

### Distinguishing Unmatched Records from Null-Valued Columns in a Join

```sql
SELECT o.order_id, c.segment
FROM orders o
LEFT JOIN customers c ON o.customer_id = c.customer_id;
```

After a `LEFT JOIN`, `c.segment IS NULL` can happen because:

1. No customer row matched `customer_id`.
2. A matching row exists, yet its `segment` column actually holds `NULL`.

To tell them apart, inspect a **non-null** key column on the customer side (or an engine-provided match flag), for example:

```sql
CASE
  WHEN c.customer_id IS NULL THEN 'CUSTOMER_NOT_FOUND'
  WHEN c.segment IS NULL THEN 'SEGMENT_UNKNOWN'
  ELSE 'SEGMENT_PRESENT'
END
```

This example assumes `customers.customer_id` is a **NOT NULL** key. With other join types or nullable keys, adjust the test accordingly. Without distinguishing them, `filter(segment != null)` after the join hides both missing-reference-table errors and missing-value errors on matched rows.

**Note:** `IS DISTINCT FROM` semantics, null-safe comparison operators, and boolean syntax can vary by DBMS or engine. Do not copy another platform's syntax without verifying compatibility.

## 10. Missing Fields, Null, and Default Configuration

Missing data is not always an error. For example, an optional `couponCode` field may be specified as:

```text
couponCode missing   -> Do not apply coupon
couponCode null      -> Do not apply coupon
couponCode ""        -> Error if empty string is forbidden
couponCode "SAVE10"  -> Verify coupon and apply policy
```

Here merging missing and explicit null is a **published business decision**. The contract can differ, especially in partial-update (PATCH) APIs:

- **Key absent in PATCH** sometimes means "leave current field unchanged".
- **Key with null value** may mean "clear current value".
- **Key with empty string** may mean "set to empty string" or be rejected.

Applying the same `getOrDefault` or `Objects.requireNonNullElse` indiscriminately across all fields can break the distinction between operations. Note: `Map.getOrDefault(key, fallback)` only uses the fallback when there is no mapping for the key; if the key exists mapped to null, it can return null. This differs from `Objects.requireNonNullElse(value, fallback)`, which replaces null values.

### Where to Apply Defaults?

An easily controllable workflow:

1. **Parse verbatim**: know whether the field appeared, its raw value, and its transmitted type.
2. **Validate against schema version**: required, nullable, format, range, enumeration.
3. **Declared normalization**: e.g., country = `trim + uppercase` only when allowed by contract; do not guess from anomalous contents.
4. **Fill defaults for optional fields** using versioned rules.
5. **Evaluate conditions and route**, recording if a value was defaulted.
6. **Write outputs/side outputs and audit**, only then advancing source progress.

Defaults must have an explicit scope. Setting `amount=0` when `amount` is missing can distort revenue; setting `riskApproved=false` when missing can prevent dashboards from separating "denied" from "not evaluated".

## 11. Filtering in Batch: Counting Every Branch So Data Is Not Lost

Batches have finite inputs and can be reconciled upon completion:

| Metric | Example Count |
|---|---:|
| Records read | 1,000 |
| ACCEPT | 820 |
| REJECT with complete conditions | 150 |
| QUARANTINE due to missing/null/wrong type | 30 |
| Total classified | **1,000** |

Invariant to verify (when each input is routed exactly once):

```text
input_count = accept_count + reject_count + quarantine_count

1,000 = 820 + 150 + 30
```

If one record is exploded into multiple items during a transform step, do not apply this invariant between **parent record count** and **child item count**. Reconcile at the same granularity or retain `parentId/childId` to account for multiplicity.

A batch "successfully completed" should require:

- Reading the entire snapshot/source per contract.
- Classifying every record into a deterministic branch, including data errors.
- Writing ACCEPT, REJECT, and QUARANTINE results per policy, or fully recording branches without sinks as specified.
- Completing commits and reconciliation; never report success if the quarantine file failed to write.

You can set a **quality threshold**, such as `quarantine_ratio ≤ 0.5%`, and fail the batch if exceeded. Such thresholds must reflect actual data SLAs; the number here is only illustrative.

### Empty or All-Null Data Examples

- 0 input records because the snapshot is genuinely empty: may complete with all three counters = 0.
- 100 input records, all with `riskApproved` null: `quarantine=100` per example; must not be labeled "empty source".
- 100 input records, all with valid `riskApproved=false`: `reject=100`; must not be lumped with quality errors.

This distinction determines alerts, retries, data-remediation ownership, and report meaning.

## 12. Streaming: Missing Data May Arrive Later, Yet Cannot Wait Forever

In streaming, an event may arrive **before required reference information**. For instance, an order needs to check customer segment from a separate update stream. A field missing at processing time does not necessarily mean the data will never exist.

Common policies:

| Situation | Response | Trade-off |
|---|---|---|
| Required field truly missing in payload | Quarantine and request source fix | Does not guess data |
| Field absent due to late join stream | Buffer/wait up to a bounded duration | Consumes state, increases latency |
| Reference wait timeout expired | "Unresolved" side output, or decide per policy | Requires reconciliation/backfill |
| Event arrives again after data fix | Controlled dedup/replay, re-evaluate | Must prevent double counting |
| Condition flips after an update | Upsert or retract previously emitted results | Sink must support updates or versioning |

**Do not** turn UNKNOWN into TRUE merely to boost throughput; nor should you hold waiting state indefinitely. The contract must specify wait duration, start timestamp, latency measurement, memory/state limits, timeout behavior, and update ingestion policy.

### Event Time and Time Windows

Suppose an event is received at 10:05 but occurred at 10:01, and its missing field is supplemented at 10:08. If aggregating by **occurrence minute**, the event still belongs to the 10:01 event-time window. When processed later, that window may already be published or closed by the watermark.

Specify clearly:

- Do pending or quarantined records retain their **original event time**?
- Once supplemented, are prior results **updated/upserted/retracted** or sent to a reconciliation period?
- Are allowed lateness and state retention long enough for supplementation?
- If a closed window cannot be updated, which compensation stream receives the record?
- Can retries replaying the same event ID cause double counting?

**A filter decision at processing time does not automatically change when the event occurred.** Preserving event time is essential for consistent window semantics.

### Backpressure and Error-Branch Load

If a producer upgrades schema versions and 90% of records miss a required field, quarantine traffic can surge sharply. The error branch must have its own queue limits, sink throughput, retries, and alerts. Optimizing only the ACCEPT path while the quarantine sink stalls still risks data loss or delayed checkpoints.

## 13. Distributed Processing: Same Condition Must Yield Same Decision

When multiple workers evaluate data concurrently, an ambiguous condition yields different outcomes across partitions or service versions.

Example:

```text
Worker A (schema v1): field riskApproved missing -> treated as false -> REJECT
Worker B (schema v2): field riskApproved missing -> QUARANTINE
```

One batch can send identical records to two different branches merely because workers do not share the same version/policy. Ensure:

- **Schema and policy versions** can be identified per record or per run.
- **Consistent normalization**: country uppercasing/trimming, locale, timezone, boolean parsing, decimal parsing under shared rules.
- **Deterministic decision function** from normalized data + policy version. Avoid depending on system clock or hidden mutable state unless required by business logic and explicitly modeled.
- **Stable routing keys**, e.g., event ID for quarantine and order ID for business sink; handle missing keys properly.
- **Checkpoints and idempotency**: records sent to quarantine/accept branches must be safely persisted before the source offset is acknowledged as processed.
- **Aggregate metrics by outcome** to spot any worker with an unusually high UNKNOWN rate.

Watch out for distributed joins: an unmatched row at present may be due to reference records not yet synced to the worker, not necessarily a bad source key. Distinguish a **missing field in the payload** from a **lookup miss in reference state/table**; the two errors typically need different handling.

### A Record Can Change Branches Once Fixed

An event initially missing `riskApproved` goes to `QUARANTINE`. After receiving a contract-compliant patch, it can become `ACCEPT`. Do not push the new event with the same ID into an append-only sink without controls:

1. Identify the event and patch revision.
2. Record the route transition (`QUARANTINE → ACCEPT`) in log/audit.
3. Ensure reprocessing does not double-count into aggregates.
4. If prior results were published, use upserts/retractions or adjustment entries.
5. Checkpoint only after the change has been committed per system semantics.

## 14. Observability and Testing for Null/Missing Policies

Metrics to include:

| Metric | Meaning |
|---|---|
| `records_seen_total` | Total records received from source |
| `records_routed_total{outcome="accept/reject/quarantine"}` | Record counts by final decision |
| `validation_failure_total{field,reason}` | Tallies missing/null/wrong-type/invalid fields |
| `business_reject_total{reason}` | Business rejection reasons when data is complete |
| `quarantine_backlog`, `quarantine_oldest_age_seconds` | Tracks unresolved records |
| `retry_total`, `reprocessed_total` | Observes supplementary processing/replays |
| `side_output_commit_failure_total` | Detects quarantine branch write failures |
| `route_evaluation_latency_seconds` | Monitors evaluation/routing latency |
| `event_time_lag_seconds` | Lag from occurrence time to successful processing |

Metric labels should have low cardinality, such as `field` from the schema list and `reason` from a fixed code set. **Never attach event ID, order ID, raw payload, or personal data to metric labels**; use controlled logs/traces to trace specific records.

### Test Case Matrix

| Case | Input Data | Expected under Sample Policy |
|---|---|---|
| All fields present and eligible | VN, approved=true, amount=150 | ACCEPT |
| Valid false boolean | VN, approved=false, amount=150 | REJECT/RISK_NOT_APPROVED |
| Explicit null boolean | `riskApproved=null` | QUARANTINE/riskApproved_NULL |
| Missing boolean key | `riskApproved` absent | QUARANTINE/riskApproved_MISSING |
| String instead of boolean | `riskApproved="true"` | QUARANTINE/riskApproved_INVALID_TYPE |
| Explicit null country | `country=null` | QUARANTINE/country_NULL |
| Unsupported country | `country="SG"`, other fields valid | REJECT/COUNTRY_NOT_SUPPORTED |
| Null amount | `amount=null` | QUARANTINE/amount_NULL |
| Zero amount | `amount=0`, other fields valid | REJECT/NON_POSITIVE_AMOUNT |
| Negative amount | `amount=-5` | QUARANTINE/amount_INVALID |
| Blank ID | `orderId=""` | QUARANTINE/orderId_INVALID |
| Multiple missing fields | Missing country and riskApproved | Validation picks first error in published order |
| All records excluded | 100 records failing business rule | Input=100, REJECT=100, must not report input=0 |
| Replay from checkpoint | Same event ID re-sent | No double counting or unexpected duplicate writes |
| Schema upgrade | Old records missing new field | Versioned policy; backward compatible if specified |
| Side output failure | Quarantine sink unavailable | Must not report success if uncommitted |
| Closed window | Late event just supplemented with missing field | Follows reconciliation/upsert/retraction policy |

Verifications cover: **actual output in each branch**, **reason code**, **records received vs. records processed**, **commit/checkpoint status**, and **re-run results**. Tests checking only that Java does not throw an NPE are insufficient.

## 15. Common Design Mistakes

1. **Conflating false with null and missing.** A validly rejected order is not the same as an unevaluated order.
2. **Using `row.get(field) == null` to detect missing fields.** `get` does not distinguish absent from explicit null in maps allowing nulls.
3. **Using `Boolean.TRUE.equals(value)` without recording a reason.** Avoids NPEs yet can silently drop invalid records.
4. **Using `String.valueOf(null)` or arbitrary string concatenation.** Can produce the literal string `"null"` instead of representing a missing field.
5. **Treating empty, 0, and null as synonymous.** Easily corrupts numbers, especially money and aggregations.
6. **Applying defaults before defining PATCH or schema semantics.** Can turn "unchanged" into "clear" or vice versa.
7. **Having only a single `filter(false)` branch for all non-passing data.** Misses quality errors and removes any chance for remediation.
8. **Ignoring quarantine sink failures.** Routing without committing does not mean safe processing.
9. **Not versioning policy in distributed systems.** Two workers can route the same record into two different branches.
10. **Waiting indefinitely for supplemental data without timeout/TTL.** State grows unbounded and blocks watermarks or checkpoints.
11. **Re-adding fixed records without idempotency.** Doubles revenue.
12. **Turning UNKNOWN into TRUE "to avoid missing anything".** Can let records not meeting business criteria slip through.

## 16. Checklist for Locking Down the Filtering and Routing Contract

- [ ] Listed required, optional, nullable fields, types, formats, enums, and schema versions.
- [ ] Defined separate rules for **absent**, **explicit null**, **empty values**, **wrong types**, **defaults**, and **valid values**.
- [ ] Have a way to represent `TRUE/FALSE/UNKNOWN` conditions or equivalent validation outcomes without silent merging.
- [ ] Defined validation precedence relative to business rules and when multiple errors occur.
- [ ] Have ACCEPT, REJECT, QUARANTINE branches (or suitable names) and stable reason codes.
- [ ] Error records retain source ID, schema version, timestamp, and enough data for repair/replay.
- [ ] Identified which fields are intentionally defaulted and which must fail/quarantine.
- [ ] For batch, have total record reconciliation and completion criteria covering all side branches.
- [ ] For streaming, have timeouts/state TTL, late-data handling, backpressure, and retries.
- [ ] For distributed systems, uniform policy across workers, checkpoint after commit, and idempotent sinks.
- [ ] Have metrics and tests for missing/null/false/zero/wrong-type, multiple errors, replays, and side-output failures.

**Key takeaway:** Accurate filtering and routing require distinguishing three situations: **condition true**, **condition false on valid data**, and **undecidable due to missing, null, or invalid data**. In DATA_PROCESSING, how branches are chosen and reasons are recorded matters just as much as the `filter` expression itself. A consistent policy keeps Java, batch, streaming, and distributed pipelines accurate and verifiable.
