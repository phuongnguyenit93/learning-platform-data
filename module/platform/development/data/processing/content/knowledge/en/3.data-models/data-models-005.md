# Distinguishing Null, Missing Fields, Empty Strings, and Default Values

## 1. Why Distinguish Them Directly in the Data Model?

In **DATA_PROCESSING**, a pipeline may normalize, filter, transform, join, group, and aggregate data using Java Collections, the Stream API, or batch, streaming, and distributed systems. If right from the ingestion step a pipeline treats **missing fields**, **null**, **empty strings**, and **default values** as identical, subsequent operations can run without syntax errors yet produce false information.

Suppose each order has a `region` field:

| Case | JSON received | Meaning at the source data layer |
| --- | --- | --- |
| **Missing/absent field** | `{"orderId":"DH01"}` | Key `region` does not exist in the object |
| **Explicit null** | `{"orderId":"DH01","region":null}` | Key `region` is present, value is JSON null |
| **Empty string** | `{"orderId":"DH01","region":""}` | Key is present, string value of length 0 |
| **Default value** | No dedicated JSON notation | System deliberately fills a value per agreed rules |

For example, if the contract allows filling `region = "UNKNOWN"` **only when the field is missing**, then the initial JSON remains *missing*, while the transformed record carries `region = "UNKNOWN"` with `defaultApplied = true`. If the source explicitly sent `"UNKNOWN"`, then `defaultApplied = false`: the two records end up with the same value, yet differ in origin and data quality.

Additionally:

- The string `"   "` contains three spaces; it is **not yet** an empty string. Only after normalization via `strip()` does it become empty.
- The number `0`, boolean `false`, array `[]`, and object `{}` are all present values. Never treat them as missing fields or null.
- Some systems loosely say "empty" for both null and empty string. In a **data contract**, state exact classifications to avoid ambiguity.

**Foundational principle:** determine the raw presence/state first, then validate types, normalize, apply defaults, and decide which aggregation steps receive the record.

## 2. The Same Input State Can Mean Different Things by Context

### 2.1. CREATE and PATCH

Suppose a customer management API accepts an `addressLine2` field:

| Input sent | In CREATE | In partial-update PATCH |
| --- | --- | --- |
| Key omitted | May apply default or remain unspecified per contract | Usually **keep** current value unchanged |
| `null` sent | May permit unspecified value or reject | May mean **clear** current value if contract allows |
| `""` sent | May store empty or reject | May set to empty or reject; do not assume CLEAR |
| Normal string sent | Validate then store | Validate then update |

Exact semantics must be agreed upon by the business team. The table above is an **illustrative convention**, not a universal default for every REST API.

If a decoder maps both "key omitted" and "`null` sent" into a single Java variable `String value = null`, the PATCH service can no longer tell whether the user intended to **keep** or **clear** the data. This is a data modeling issue, not a flaw specific to JSON.

### 2.2. Data for Reporting

A requirement to "Calculate the percentage of orders with a valid region" must distinguish:

- **Missing field:** perhaps the source system has not rolled out the field yet or omitted it when sending.
- **Explicit null:** source intentionally sent an unset state, or violated a non-null contract.
- **Empty / whitespace-only string:** string field is present, yet content is invalid against the catalog.
- **Default value:** added by the pipeline to keep processing; must not be counted as user-confirmed information.

If you drop all "region-less" rows and divide valid codes by remaining rows, data quality metrics become inflated. Explicitly fix whether the **denominator** is all received orders or only eligible orders per business contract.

## 3. How Are States Represented at Each Layer?

### JSON and Java Map

In JSON, key presence can be checked separately from value. Java `Map` reflects this distinction:

~~~java
import java.util.HashMap;
import java.util.Map;

Map<String, Object> sentNull = new HashMap<>();
sentNull.put("region", null);

System.out.println(sentNull.containsKey("region")); // true
System.out.println(sentNull.get("region"));         // null

Map<String, Object> absent = new HashMap<>();
System.out.println(absent.containsKey("region"));   // false
System.out.println(absent.get("region"));           // also null
~~~

Checking only `map.get("region") == null` **merges missing and explicit null**. Combine `containsKey` with value inspection.

If mapped directly to:

~~~java
record OrderInput(String region) {}
~~~

then a `String` property can represent `null` and `""`, yet **does not by itself tell whether the key was sent**. Some JSON libraries map both missing keys and JSON null to the same Java `null` unless configured to track presence. A bare `Optional<String>` is likewise often insufficient if both states map to `Optional.empty()`.

### SQL, CSV, and Schema-Driven Data

| Storage / format | Key points to remember |
| --- | --- |
| JSON object | Missing, null, and empty string are distinct states |
| Java `Map` | `containsKey` preserves key presence |
| Java `String` field | Does not automatically record original key presence |
| Fixed SQL columns | May distinguish SQL NULL and empty string depending on DBMS; cannot recover JSON missing once stored as NULL |
| CSV | Blank cells, missing columns, and null tokens depend on schema and parser settings |
| Avro, Protobuf, schemas with presence | Presence tracking depends on field/type declarations and schema version |

In SQL, `COUNT(*)` normally counts all rows, whereas `COUNT(region)` skips SQL NULL:

~~~sql
SELECT
    COUNT(*) AS total_rows,
    COUNT(region) AS non_null_regions,
    SUM(CASE WHEN region IS NULL THEN 1 ELSE 0 END) AS null_regions,
    SUM(CASE WHEN region = '' THEN 1 ELSE 0 END) AS empty_regions
FROM orders;
~~~

This query **cannot detect** an originally missing JSON key once it has been stored as SQL NULL. If needed for audit, store extra metadata like `region_presence`, the raw record, or a structure preserving presence. SQL empty-string behavior varies across DBMSs and must be verified on the target engine.

## 4. Writing a Contract for Each Data Field

Before coding default rules, define **concrete behavior**:

| Item | Questions to settle | Example for `region` |
| --- | --- | --- |
| Required presence | Must CREATE or snapshot events send the key? | Required, or approved default policy exists |
| Null allowed? | Is explicit null valid, a clear command, or an error? | CREATE: reject; PATCH: CLEAR only when permitted |
| Empty string allowed? | Is `""` a valid business value or invalid input? | Not a valid region code |
| Whitespace handling | Are whitespace-only strings accepted? | Separate `WHITESPACE_ONLY` error; strip on normalize |
| Defaulting condition | Only on missing, on null, or both? | E.g. only on missing → `UNKNOWN` |
| Type and domain | Which strings belong to the accepted catalog? | HCM, HN, and codes per versioned reference table |
| Error handling | Reject, quarantine, or accept with warning? | Quarantine wrong type/null/empty per policy |
| Lineage | Store original state and rule version? | `raw_presence`, `default_applied`, `contract_version` |

**A default is not a "harmless" value.** If missing region codes are filled with a real region, delivery stats for that region inflate falsely. If the business allows filling `UNKNOWN` to continue processing, treat it as an **unknown-region bucket**, never merging it into valid region codes.

One clean organization separates the fields:

~~~json
{
  "orderId": "DH01",
  "rawRegionPresence": "MISSING",
  "normalizedRegion": "UNKNOWN",
  "defaultApplied": true,
  "defaultRuleVersion": "region-default-v1",
  "qualityStatus": "ACCEPTED_WITH_DEFAULT"
}
~~~

This is a **post-transformation record**, not raw JSON. If policy forbids defaulting `region`, reject/quarantine instead of generating `UNKNOWN`.

## 5. Classify First, Default Later: Java 17 Example

This example uses a `Map<String, Object>` produced by a JSON parser that preserves key presence. We define three states—**missing, explicit null, present string**—and further classify present strings into empty, whitespace-only, or non-empty value.

~~~java
import java.util.*;
import java.util.stream.Collectors;

public final class RegionFieldExample {
    private RegionFieldExample() {}

    public sealed interface StringField
            permits Missing, ExplicitNull, Present {}

    public record Missing() implements StringField {}
    public record ExplicitNull() implements StringField {}
    public record Present(String raw) implements StringField {
        public Present {
            Objects.requireNonNull(raw);
        }
    }

    public enum Classification {
        MISSING, EXPLICIT_NULL, EMPTY, WHITESPACE_ONLY, VALUE
    }

    public record NormalizedRegion(
            String code, boolean defaultApplied, Classification origin) {}

    public static StringField read(Map<String, Object> row, String key) {
        Objects.requireNonNull(row);
        if (!row.containsKey(key)) return new Missing();

        Object raw = row.get(key);
        if (raw == null) return new ExplicitNull();
        if (!(raw instanceof String text)) {
            throw new IllegalArgumentException("Not a string: " + key);
        }
        return new Present(text);
    }

    public static Classification classify(StringField field) {
        if (field instanceof Missing) return Classification.MISSING;
        if (field instanceof ExplicitNull) {
            return Classification.EXPLICIT_NULL;
        }
        String raw = ((Present) field).raw();
        if (raw.isEmpty()) return Classification.EMPTY;
        if (raw.strip().isEmpty()) {
            return Classification.WHITESPACE_ONLY;
        }
        return Classification.VALUE;
    }

    // Illustrative policy: ONLY missing defaults to UNKNOWN.
    public static NormalizedRegion normalizeForCreate(StringField field) {
        Classification source = classify(field);
        if (source == Classification.MISSING) {
            return new NormalizedRegion("UNKNOWN", true, source);
        }
        if (source != Classification.VALUE) {
            throw new IllegalArgumentException("Invalid region: " + source);
        }
        String code = ((Present) field).raw()
                .strip().toUpperCase(Locale.ROOT);
        // In production, validate code against the region catalog.
        return new NormalizedRegion(code, false, source);
    }

    public static Map<Classification, Long> countRawStates(
            List<Map<String, Object>> rows) {
        return rows.stream()
                .map(row -> classify(read(row, "region")))
                .collect(Collectors.groupingBy(
                        state -> state,
                        () -> new EnumMap<>(Classification.class),
                        Collectors.counting()));
    }

    public static void main(String[] args) {
        Map<String, Object> missing = new HashMap<>();
        Map<String, Object> sentNull = new HashMap<>();
        sentNull.put("region", null);
        Map<String, Object> empty = Map.of("region", "");
        Map<String, Object> whitespace = Map.of("region", "   ");
        Map<String, Object> valid = Map.of("region", " hcm ");

        List<Map<String, Object>> rows = List.of(
                missing, sentNull, empty, whitespace, valid);
        System.out.println(countRawStates(rows));
        System.out.println(normalizeForCreate(read(missing, "region")));
        System.out.println(normalizeForCreate(read(valid, "region")));
    }
}
~~~

Among the five sample records, each classification has **one record**. The missing record becomes `UNKNOWN` with `defaultApplied = true` per the example policy; `" hcm "` becomes `HCM` with `defaultApplied = false`. If a value is not a string, the code throws an explicit error rather than coercing it to a string or applying a default.

Note that `Map.of("region", null)` is **invalid** in Java: `Map.of` rejects null keys/values, so the snippet intentionally uses `HashMap`. Likewise, avoid `map.getOrDefault("region", "UNKNOWN")` as a general solution: it returns the default only when the key has **no mapping**, whereas a present key mapped to null still returns null; and it preserves no origin tracking.

### UPDATE/PATCH Contracts Differ from CREATE

For PATCH, you can use a command type `Keep` / `Clear` / `Set(code)` instead of a plain `Optional<String>`:

| PATCH input | Decoded command | Meaning |
| --- | --- | --- |
| Missing field | KEEP | Leave `region` unchanged |
| Explicit null | CLEAR or ERROR | Clear only when business rules permit |
| Empty / whitespace-only string | ERROR | Empty region codes not accepted |
| String `" hcm "` | SET("HCM") | Normalize and update if code is valid |

Using `Optional.empty()` for both KEEP and CLEAR makes streaming or database updates ambiguous. Command intent must be resolved **before** performing any write operation.

## 6. Impact on Filtering, Joins, GroupBy, and Aggregation

### Filtering

The check `region != null` does not filter out `""` or `"   "`. Conversely, calling `strip()` before checking null throws an exception. APIs like `Stream.ofNullable()` or `filter(Objects::nonNull)` drop nulls from the stream; while appropriate for certain calculations, that is **inappropriate** when measuring the rate of null records in source data.

### Joins

Before joining on `region`, decide whether missing/empty keys may participate. In SQL, `NULL = NULL` does not evaluate to TRUE, so inner joins using `=` typically exclude NULL rows. Meanwhile, an empty string may compare as an ordinary string value, causing false matches if a lookup table contains a blank key. If all invalid fields are defaulted to `UNKNOWN`, different root causes collapse into one key and lose explainability.

### GroupBy and Statistics

Separate **raw state metrics** from **post-normalization metrics**. Suppose six orders have:

- MISSING: 1; EXPLICIT_NULL: 1; EMPTY: 1.
- WHITESPACE_ONLY: 1; VALUE: 2.

Then total received records is:

\[
N_{\text{received}}
= N_{\text{missing}} + N_{\text{null}} + N_{\text{empty}}
+ N_{\text{whitespace}} + N_{\text{value}}
= 6
\]

If the missing record is defaulted to `UNKNOWN`, the raw MISSING count must still equal 1. Never "rewrite" input quality metrics after applying defaults. Valid-region rates must also check against the catalog: **VALUE** merely means a non-empty string, not a business-valid region code.

Similarly for numbers or booleans: `quantity = 0` can be a valid value; `isConfirmed = false` is also valid. Never automatically apply defaults to `0` and `false` as though they meant "no data".

## 7. Batch, Streaming, and Distributed Processing

**Batch:** Reading the same snapshot, schema version, and missing/null/default policy ensures reproducible re-runs. Changing a default rule from `UNKNOWN` to quarantine is a contract change; record `contract_version`, counts per error type, and reference catalogs. For CSV, verify parser settings before importing, since blank cells and missing columns may already have been conflated.

**Streaming:** Distinguish **full snapshot** events from **partial update** events. In a PATCH event, an omitted key may mean retain current state, while an explicit null may mean delete. Persist state by order key, event version, and authoritative update order; retries must not re-run transformations that incorrectly revert values to defaults. Late corrections changing `region` may require subtracting an order from its old group and adding it to the new group, depending on time windows and update policies.

**Distributed:** All partitions must classify and normalize identically; if task A treats empty strings as null while task B preserves empty strings, regional totals will diverge. When backpressure, retries, or error records occur, specify quarantine handling and accepted/rejected/defaulted counts so denominators do not shift silently. Deduplication by event key and pre/post count checks help catch lost or duplicated data.

Each execution model uses different mechanisms for state, event time, windows, errors, and backpressure; all must honor the **exact same field semantics**.

## 8. Test Scenarios and Invariants

| Case | Outcome to verify |
| --- | --- |
| JSON without `region` | `MISSING`; if an approved default applies, preserve lineage |
| JSON with `"region": null` | `EXPLICIT_NULL`; not treated as missing |
| JSON with `"region": ""` | `EMPTY`; not converted to null |
| JSON with `"region": "   "` | `WHITESPACE_ONLY` in raw state |
| JSON with `"region": " hcm "` | `VALUE`; normalized to `HCM` if permitted |
| JSON with `"region": 123` | Type error, not coerced or defaulted |
| JSON with `"region": "UNKNOWN"` | Source-sent value; `defaultApplied = false` |
| Missing with default policy | Output assigned default with `defaultApplied = true` and rule version |
| PATCH with missing field | Retains previous data |
| PATCH with null | Clears or errors per contract, not treated as KEEP |
| `quantity = 0` or `isConfirmed = false` | Kept as valid values, no default applied |
| Re-run same snapshot and contract | Raw states, default/reject counts, and KPIs match |
| Parallel execution or reordered inputs | Raw classification totals and business metrics unchanged |
| Redeliver same event in stream | No duplicate records or counts |

Useful **invariants** to assert:

1. Every record is assigned to exactly one raw state (optionally splitting `VALUE` into whitespace-only vs. non-empty content).
2. Sum of records across raw state buckets equals total received records after source deduplication rules.
3. `defaultApplied = true` only when a default rule actually executed. A source-sent value matching the default remains a source value.
4. Type errors, domain errors, invalid nulls, and empty strings are never silently converted into valid business values.
5. CREATE default rules are never applied to PATCH events with omitted fields.
6. Identical source data and contract version yield equivalent results on re-run, even under reordered execution.

**Self-check.** Given CREATE JSON `{"quantity":0,"note":"","region":null}` with field `language` omitted, suppose the contract states: `quantity` is a non-negative integer; `note` allows empty strings; `region` is required non-null; `language` defaults to `"vi"` when missing. Result: **`quantity = 0`** and **`note = ""`** are valid; **`language = "vi"`** with default lineage; **`region`** is rejected. Never turn `region` into `UNKNOWN` when the contract only specifies a default for `language`.

To design an accurate data model, lock down **whether a field is present, whether null or empty is accepted, when defaults apply, and what audit trail must be stored**. Once those questions are answered prior to implementation, normalization, filtering, transformation, join, and aggregation pipelines preserve data meaning and verify results consistently across batch, streaming, and distributed systems.
