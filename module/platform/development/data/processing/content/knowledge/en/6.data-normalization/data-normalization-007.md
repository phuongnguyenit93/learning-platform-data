# Distinguishing Data Repair from Missing-Value Imputation

> **Chapter:** Data Normalization  
> **Module:** DATA_PROCESSING — Designing pipelines for normalization, filtering, transformation, grouping, joining, and aggregation with Java Collections and the Stream API; handling batch, streaming, and distributed processing with state, time windows, backpressure, errors, and result verification.

A record with `region = " tp.hcm "` and a record with `region = null` both need handling before aggregating revenue by region, yet **they are not the same problem**. In the first record, an approved rule can transform the raw string into `HCM`; evidence of the region already exists in the data. In the second record, the system does not know the actual region. Filling in `HCM` from customer history is an **inference (imputation)** that may be right or wrong.

This distinction determines the trustworthiness of analytical outputs. If a pipeline silently turns a missing value into something indistinguishable from a real observation, downstream `filter`, `join`, `group`, or `aggregate` stages can barely detect the distortion. The critical rule is to **keep observed values, evidence-backed repaired values, inferred values, and missing fields distinct**.

## 1. Learning Outcomes

After this lesson, learners can:

1. Distinguish format normalization, evidence-based data repair, recovery from an authoritative source, and missing-value imputation.
2. Detect representations of missing data without conflating them with numeric `0`, meaningful empty strings, or malformed values.
3. Design per-field `repair` / `impute` / `reject` / `quarantine` policies with explicit rules and provenance.
4. Build Java pipelines using explicit types, `BigDecimal`, `Instant`, `record`, Collections, and the Stream API without hiding data reliability.
5. Evaluate the impact of each choice on joins, grouping, aggregation, batch, streaming, time windows, and reprocessing.
6. Verify that normalization is deterministic and that imputation does not accidentally produce results treated as real measurements.

## 2. Three Operations Easily Confused

| Operation | Initial data | Basis for output | Certainty level and suggested label |
| --- | --- | --- | --- |
| **Format normalization** (*normalization*) | `" tp.hcm "` | Whitespace cleaning rules, uppercasing, approved alias table | `REPAIRED`: representation changed, same entity |
| **Evidence-based repair** (*evidence-based repair*) | `"HCM1"` mistyped, with logs/authoritative source confirming `HCM` | Verification rule/reference confirming that exact record | `REPAIRED`: backed by repair evidence; record rule and source |
| **Recovery from authoritative source** | Field missing, yet source of truth holds the value for that exact ID and timestamp | Reconciled source record with version or validity interval | `RECOVERED` or dedicated label: verifiable authoritative source |
| **Missing-value imputation** (*imputation*) | `null` or `""` with no authoritative value | Most common value, median, assumed business rule, model, proxy data | `INFERRED`: carries uncertainty; never equate with true observation |
| **Reject / quarantine** (*reject/quarantine*) | Required field invalid or meaning cannot be established | Input contract and quality policy | Creates no fabricated value; records reason and separate routing |

For instance, `" 00123 " → "00123"` is whitespace normalization. However, `"00123" → 123` **can destroy an identifier** because leading zeros are part of the business key. Similarly, `"1,250"` may mean one thousand two hundred fifty or one point two five zero depending on locale. Without locale metadata, stripping the comma cannot be called a certain repair.

**Rule of thumb:** only when an authoritative value or unambiguous transformation rule exists can you speak of repair/conversion; when a value is missing and you fill it with a prediction, label it as inferred. Pulling data from another reference source can count as **evidence-backed recovery** when the source matches the exact entity, timestamp, and precedence; if it is merely correlated information, it remains imputation.

## 3. Identifying "Missing" Data Before Processing

Missing data is not always stored as `null`. The data source and schema contract govern how values are interpreted.

| Input value | Definitely missing? | Proper handling |
| --- | --- | --- |
| `null` | Usually absent, though schema definition must be checked | Record `MISSING` if permitted by contract; schema error if required |
| `""`, `"   "` | Usually missing for free-text fields | Normalize whitespace then check field policy |
| `"N/A"`, `"unknown"`, `"-"` | Could be a missing sentinel or a valid code | Map to missing only if explicitly defined by schema/source |
| `0` | **Must not default to missing** | Distinguish a measured zero from not-yet-measured |
| `"0"` | Could be a value, identifier, or sentinel | Check column semantics |
| `"1,250"` when decimal dot is required | **Not missing**, rather invalid or ambiguous format | Mark `INVALID`; convert only if locale is known |
| Date-time `"2026-11-29 08:00"` missing timezone | **Not missing**, rather lacks context for an exact `Instant` | Require defined timezone or mark `INVALID` |
| `"2026-11-29T01:00:00Z"` | Timestamp with clear offset | Parses to `Instant`; keep as observed data |

A structurally invalid value (`INVALID`) and an absent value (`MISSING`) need distinct reason codes. Collapsing both into `null` erases information needed to diagnose source quality.

### Missing Completely at Random, Conditionally, or Value-Dependent

Statistical analysis uses three concepts to describe *mechanisms* of missingness:

- **MCAR — Missing Completely At Random:** probability of missingness depends neither on observed values nor on the missing value itself.
- **MAR — Missing At Random:** given observed variables, missingness no longer depends on unobserved values.
- **MNAR — Missing Not At Random:** probability of missingness depends on the unknown value itself, even after conditioning on observed variables.

For example, a temperature sensor that drops readings only when overheating may exhibit MNAR; mean imputation would artificially suppress heat spikes. These are **hypotheses about the missingness mechanism**, not something confirmed merely by seeing a `null` cell. For critical decisions, inspect data collection processes and result sensitivity.

## 4. Designing Per-Field Policies

A sound policy is defined **before** running data processing, rather than calling `fill(null, 0)` across all columns.

| Field | Repairable/normalizable when | If missing | If invalid/ambiguous | Rationale |
| --- | --- | --- | --- | --- |
| `transactionId` | Trimming permitted if schema allows | Reject/quarantine | Reject/quarantine | Idempotency and lineage key; never fabricate IDs for raw transactions |
| `customerId` | Per authoritative identifier rules | Quarantine when customer join is required | Quarantine | Wrong join can leak or misattribute customer records |
| `region` | Stable alias table (`"TP.HCM" → "HCM"`) | Leave missing; or infer per policy and tag `INFERRED` | Quarantine/reconcile new code | Avoid distorting regional revenue distribution |
| `amount` | Exact parse under declared locale/unit | Keep missing; exclude from sums requiring amounts | Reject/quarantine | `0` means a zero-amount transaction, unlike unknown |
| `eventTime` | Has known offset/timezone to convert to `Instant` | Quarantine/route events missing event time | Quarantine; never assign current time | Avoid wrong windows and event ordering |
| `sensorValue` | Unit conversion via measurement metadata | Keep missing or interpolate if policy approves | Quarantine if out of bounds without repair proof | Interpolation can hide peaks and anomalies |

Policies should document: data type, valid sentinel list, canonicalization rules, reference table version, imputation conditions, source precedence, error thresholds, and threshold-breach actions.

These actions must not be conflated:

- **Keep missing:** pass the record forward for eligible steps while flagging the missing column as `MISSING`.
- **Quarantine:** write the record and reason to an inspection stream while linking to the source for remediation and reprocessing.
- **Reject:** refuse per contract and emit error/metric; never miscount as successfully processed data.
- **Controlled imputation:** populate a representative value into **a separate inferred field or a field paired with a quality flag**, preserving raw/`null` and imputation metadata.
- **Backfill:** when authoritative evidence arrives from the source, reprocess records under an explicit rule version and log change history.

## 5. Transparent Processing Flow

```mermaid
flowchart TD
    A["Raw event + source metadata"] --> B["Check schema and sentinels"]
    B --> C{"Field has a valid value?"}
    C -->|Yes| D["Normalize via deterministic rules"]
    C -->|Present but ambiguous/invalid| E["INVALID + quarantine/reconcile"]
    C -->|No| F["MISSING + reason"]
    D --> G["OBSERVED / REPAIRED"]
    F --> H{"Authoritative proof for same ID and timestamp?"}
    H -->|Yes| I["RECOVERED + source, version"]
    H -->|No| J{"Does policy allow imputation?"}
    J -->|Yes| K["INFERRED + algorithm and uncertainty"]
    J -->|No| L["Keep MISSING"]
    G --> M["Filter / Join / Group / Aggregate"]
    I --> M
    K --> M
    L --> M
    E --> N["Monitored error stream"]
```

A pipeline can support multiple paths: not every imperfect record must be discarded. For instance, a record missing `region` yet having a valid `amount` can still contribute to system-wide total revenue, while never being silently assigned to `HCM` without reliable region data.

**Always preserve the lineage path:** `raw value → normalized value → quality status → rule/source/version`. Preserving this enables replay, before/after repair comparisons, and impact assessment of imputation choices.

## 6. Java 17 Example: Classifying Clearly Before Imputing Missing Values

Consider transaction inputs with `region`, `amount`, and `eventTime`. The program tracks an explicit quality status for each field: `OBSERVED`, `REPAIRED` (normalized), `INFERRED` (imputed), `MISSING`, and `INVALID`. Every field retains `raw` and `ruleId` to explain provenance.

Save this code in `NormalizationVsInference.java` and run with Java 17+.

```java
import java.math.BigDecimal;
import java.text.Normalizer;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class NormalizationVsInference {
    enum Quality {
        OBSERVED, REPAIRED, INFERRED, MISSING, INVALID
    }

    // value == null only when MISSING or INVALID.
    record Field<T>(T value, Quality quality, String ruleId, String raw) {
        Field {
            Objects.requireNonNull(quality, "quality");
            Objects.requireNonNull(ruleId, "ruleId");

            boolean mustHaveValue =
                quality == Quality.OBSERVED ||
                quality == Quality.REPAIRED ||
                quality == Quality.INFERRED;

            if ((value != null) != mustHaveValue) {
                throw new IllegalArgumentException("Value/quality mismatch");
            }
        }
    }

    record Raw(
        String eventId,
        String customerId,
        String region,
        String amount,
        String eventTime
    ) {}

    record Normalized(
        String eventId,
        String customerId,
        Field<String> region,
        Field<BigDecimal> amount,
        Field<Instant> eventTime
    ) {}

    private static final Map<String, String> REGION_ALIASES = Map.of(
        "HCM", "HCM",
        "TP.HCM", "HCM",
        "HO CHI MINH", "HCM",
        "HN", "HN",
        "HÀ NỘI", "HN"
    );
    private static final Set<String> VALID_REGIONS = Set.of("HCM", "HN");

    static Field<String> region(String raw) {
        if (raw == null || raw.isBlank()) {
            return new Field<>(null, Quality.MISSING, "region-absent-v1", raw);
        }

        String key = Normalizer.normalize(raw, Normalizer.Form.NFKC)
            .strip()
            .replaceAll("\\s+", " ")
            .toUpperCase(Locale.ROOT);

        String canonical = REGION_ALIASES.get(key);
        if (canonical == null) {
            return new Field<>(null, Quality.INVALID, "region-unknown-v1", raw);
        }

        boolean unchanged = canonical.equals(raw);
        return new Field<>(
            canonical,
            unchanged ? Quality.OBSERVED : Quality.REPAIRED,
            unchanged ? "region-direct-v1" : "region-alias-v1",
            raw
        );
    }

    // Accept dot decimal separator, at most 2 digits after the dot.
    // Do not guess meaning of commas, currency symbols, or negative signs.
    static Field<BigDecimal> amount(String raw) {
        if (raw == null || raw.isBlank()) {
            return new Field<>(null, Quality.MISSING, "amount-absent-v1", raw);
        }

        String s = raw.strip();
        if (!s.matches("\\d+(\\.\\d{1,2})?")) {
            return new Field<>(null, Quality.INVALID, "amount-format-v1", raw);
        }

        BigDecimal parsed = new BigDecimal(s);
        boolean unchanged = s.equals(raw);
        return new Field<>(
            parsed,
            unchanged ? Quality.OBSERVED : Quality.REPAIRED,
            "amount-decimal-v1",
            raw
        );
    }

    // Only accept ISO-8601 timestamps with timezone/offset,
    // e.g., 2026-11-29T01:00:00Z.
    static Field<Instant> eventTime(String raw) {
        if (raw == null || raw.isBlank()) {
            return new Field<>(null, Quality.MISSING, "time-absent-v1", raw);
        }

        try {
            Instant parsed = Instant.parse(raw.strip());
            return new Field<>(
                parsed,
                raw.equals(raw.strip()) ? Quality.OBSERVED : Quality.REPAIRED,
                "time-iso-instant-v1",
                raw
            );
        } catch (DateTimeParseException e) {
            return new Field<>(null, Quality.INVALID, "time-format-v1", raw);
        }
    }

    static Normalized normalize(Raw raw) {
        Objects.requireNonNull(raw, "raw");
        if (raw.eventId() == null || raw.eventId().isBlank()
                || raw.customerId() == null || raw.customerId().isBlank()) {
            throw new IllegalArgumentException("Required IDs are missing");
        }

        return new Normalized(
            raw.eventId().strip(),
            raw.customerId().strip(),
            region(raw.region()),
            amount(raw.amount()),
            eventTime(raw.eventTime())
        );
    }

    // Use a reference snapshot selected at the exact event time.
    // This is only a proxy value, NOT confirmation of where the transaction occurred.
    static Normalized inferMissingRegion(
        Normalized tx, Map<String, String> customerRegionSnapshot
    ) {
        if (tx.region().quality() != Quality.MISSING) return tx;

        String candidate = customerRegionSnapshot.get(tx.customerId());
        if (candidate == null || !VALID_REGIONS.contains(candidate)) return tx;

        Field<String> inferred = new Field<>(
            candidate, Quality.INFERRED,
            "customer-region-proxy-v1", tx.region().raw()
        );

        return new Normalized(
            tx.eventId(), tx.customerId(),
            inferred, tx.amount(), tx.eventTime()
        );
    }

    public static void main(String[] args) {
        List<Raw> input = List.of(
            new Raw("evt-1", "cus-1", " tp.hcm ", "125.50",
                    "2026-11-29T01:00:00Z"),
            new Raw("evt-2", "cus-2", null, "1,250",
                    "2026-11-29 08:05:00"),
            new Raw("evt-3", "cus-2", null, "0",
                    "2026-11-29T01:10:00Z")
        );

        List<Normalized> normalized = input.stream()
            .map(NormalizationVsInference::normalize)
            .toList();

        // In production: select the profile snapshot valid at eventTime.
        Map<String, String> profileSnapshot = Map.of("cus-2", "HN");

        List<Normalized> enriched = normalized.stream()
            .map(tx -> inferMissingRegion(tx, profileSnapshot))
            .toList();

        System.out.println(enriched.get(0).region().quality()); // REPAIRED
        System.out.println(enriched.get(1).region().quality()); // INFERRED
        System.out.println(enriched.get(1).amount().quality()); // INVALID
        System.out.println(enriched.get(1).eventTime().quality()); // INVALID
        System.out.println(enriched.get(2).amount().value());  // 0
    }
}
```

Example analysis:

1. `" tp.hcm "` maps to `HCM` via the explicit alias table. Although its format changed, the region still came from the input, so it is marked `REPAIRED`.
2. `region = null` remains `MISSING` after `normalize`. `inferMissingRegion` is a **separate step** that runs only if policy permits using the customer profile's region as a proxy. Output is labeled `INFERRED`.
3. `amount = "1,250"` remains `INVALID`. It cannot become `1250` or `1.250` without format metadata.
4. `eventTime = "2026-11-29 08:05:00"` remains `INVALID` because it lacks a timezone. Substituting `Instant.now()` would place the event in a false processing window.
5. `amount = "0"` is a real value, parsed to `BigDecimal.ZERO`, **never turned into MISSING**.
6. `raw` preserves the initial representation for auditing; `ruleId` explains the processing rule version. In real systems, sensitive raw fields need access controls, retention policies, and safe logging practices.

**Intentional limitations of the example:** the alias table and customer profile snapshot are illustrative data. Cleaning `customerId`, currency domains, refund invoices, temporal profile validity, and real schema governance must be specified separately. Data with `quality = INVALID` must not enter calculations merely because its Java `value` field is `null`.

### Why Separate `normalize` from `inferMissingRegion`?

`normalize` transforms solely via published rules and data inside the record itself; outputs for the same record and rule version must be stable. `inferMissingRegion` depends on an external snapshot and business assumptions. Mixing them obscures whether a change came from an alias update, a profile source change, or an imputation algorithm update.

By separating stages, imputation can be toggled by purpose: high-accuracy accounting reports keep missing values distinct; estimation dashboards can include `INFERRED` values while surfacing the inferred share.

## 7. Imputation: Choose Methods by Semantics, Not Convenience

| Method | Suitable when | Risk |
| --- | --- | --- |
| Keep `MISSING` | Value is absent yet other fields remain usable; truthfulness matters | Reduces coverage of calculations depending on that field |
| Fill a defined constant like `UNKNOWN` | Grouping/reporting **missing records separately**; never use as an entity key | Treating it like a real region turns `UNKNOWN` into fake data |
| Mean/median imputation | Metric fits statistical assumptions and bias has been evaluated | Shrinks variance, masks anomalies, distorts correlations |
| Mode/most-frequent imputation | Categorical field with stable distribution and acceptable confidence | Amplifies the dominant class, skews results |
| Forward fill (last observed value) | Time series with state-persistence semantics, same key, within TTL | Carries expired state forward; changes results on late events |
| Time interpolation | Continuous signal bounded by two readings and approved by policy | Masks peaks/troughs; uses future data in real-time contexts |
| Authoritative source lookup | Matching ID, matching timestamp, and verified source reliability | ID mismatch, stale reference record, or wrong version |
| Predictive model | Error tolerance is acceptable with a proper validation set | Bias, drift, loss of explainability, train/test leakage |

Statistical imputation requires recording `algorithmVersion`, the estimation population, time range, and uncertainty metrics. For example, filling missing sensor readings with the **global mean** shrinks variance and overstates certainty. Never use imputed values as ground-truth labels when training/evaluating models or for financial settlement unless explicitly authorized.

In statistical analyses, compare outcomes across keeping missing values vs. different imputation methods and report sensitivity. Using a single point imputation alone fails to convey uncertainty when missingness is high.

### Reference Data with Effective Validity

When inferring a transaction's region from `customer.defaultRegion`, clarify the temporal semantics:

- **Event time:** use the profile active at event occurrence, avoiding profiles updated after the transaction.
- **Processing time:** pipeline execution may lag by hours or days; reading "current latest" profile corrupts historical outputs.
- **Version:** if the mapping table or imputation model changes, replays can yield different outputs. Store versions or snapshots to reproduce results.
- **Business meaning:** where a customer lives is not necessarily where a transaction took place. It remains a proxy even when the lookup itself is exact.

In distributed processing, ensure every partition uses the same rule version or stamps the version on each output. When reference data changes mid-stream, define update, backfill, and per-window traceability rules.

## 8. Impact on Filtering, Joining, Grouping, and Aggregation

### 8.1 Filtering: Missing and Invalid Records Must Not Vanish Invisibly

A filter `amount != null` drops both unmeasured records and malformed records together. Instead, branch by status: valid records enter totals; `MISSING` records count toward coverage metrics; `INVALID` records route to inspection.

Never blindly drop rows missing an unrelated field. For instance, a transaction with missing `region` yet valid `amount` can still contribute to **total system revenue**, provided it is never implicitly attributed to any specific region.

### 8.2 Joining: Never Use Placeholder Values as Real Keys

If many records lack `customerId` and get assigned `"UNKNOWN"`, joining on `customerId` produces a massive bogus cross-join group. Quarantine missing required keys; on left joins, explicitly define unmatched row behavior and distinguish missing keys from unmatched reference lookups.

Normalized keys must preserve semantics: `"00123"` must not turn into `"123"` if they are distinct IDs. Never use `INFERRED` values as unique entity identifiers.

### 8.3 Grouping: Never Merge Inferred with Observed Without Separate Metrics

When aggregating by region, store alongside each other:

- `observedRevenue`: strictly from observed or verified-repaired regions.
- `estimatedRevenue`: portion attributed via imputation.
- `unassignedRevenue`: valid amounts with unknown region.
- `missingCount`, `invalidCount`: counts of affected records.

The table below shows how the same dataset produces misleading conclusions if statuses are conflated:

| Transaction | Region | Revenue | Region quality |
| --- | --- | ---: | --- |
| A | `HCM` | 100 | `OBSERVED` |
| B | missing | 50 | `MISSING` |
| C | inferred `HCM` | 20 | `INFERRED` |
| D | `HN` | 0 | `OBSERVED` |

**Total valid revenue:** 170. **Observed regional totals:** 100 for HCM and 0 for HN; 50 unassigned, 20 inferred. If a report states `"HCM = 120"` without noting that 20 is estimated, readers will assume all 120 were observed.

### 8.4 Aggregation: Denominators and Zeros Must Be Meaningful

Suppose measurements are `[10, null, 0, 20]`:

- Sum of measured values: `10 + 0 + 20 = 30`.
- Average over **3 valid measurements**: `30 / 3 = 10`.
- Replacing `null` with `0` gives an average over 4 rows of `30 / 4 = 7.5`, changing semantics.
- Dropping `0` by mistaking it for missing inflates the average to `30 / 2 = 15`.

Explicitly define the denominator: "valid measurement count," "total events," or "observed measurements excluding inferred." The same numeric result can carry completely different meanings.

One way to preserve data semantics when summing money with the Stream API:

```java
// Normalized, Field, and Quality from the example above.
List<Normalized> rows = ...;

BigDecimal observedTotal = rows.stream()
    .filter(row -> row.amount().quality() == Quality.OBSERVED
                || row.amount().quality() == Quality.REPAIRED)
    .map(row -> row.amount().value())
    .reduce(BigDecimal.ZERO, BigDecimal::add);

long invalidAmountCount = rows.stream()
    .filter(row -> row.amount().quality() == Quality.INVALID)
    .count();

long missingAmountCount = rows.stream()
    .filter(row -> row.amount().quality() == Quality.MISSING)
    .count();
```

This computes only observed or deterministically format-repaired values; if business rules allow `INFERRED` values in estimates, compute **a separate metric**. Never replace missing amounts with `BigDecimal.ZERO` before establishing the calculation's purpose.

## 9. Batch, Streaming, Windows, and Backpressure

**Batch** can inspect the entire dataset prior to publication: count missing/invalid per column, generate coverage reports, pin rule versions, and run backfills when authoritative data arrives. Re-running with identical inputs, rule versions, reference tables, and conflict resolution order must reproduce identical outputs.

**Streaming** must handle unknown future arrivals, event time, and late events:

1. Never assign `eventTime = processingTime` when a timestamp is missing, unless business rules explicitly define the event by arrival time and label it accordingly.
2. When using `forward fill` per customer/device, scope by **the same key**, TTL, and event-time order. Under out-of-order arrivals, "most recently processed" differs from "latest in event time."
3. Inferred values may need revision when late events or backfills arrive. Sinks must support versioning, upserts/retractions, or explicit correction events per contract; never silently mutate published snapshots.
4. When backlog grows under backpressure, lag between event time and processing time widens. Reference lookups at processing time risk altering inferences; prefer context-accurate snapshot/as-of lookups.
5. Window state and error counts also need consistent checkpointing. Crash recovery replays must not depend on unversioned mutating caches or models.

If interpolation requires both preceding and succeeding points, streaming may need to **defer conclusions** until the watermark passes; if waiting is impossible, retain `MISSING` or emit provisional estimates open to revision.

In **distributed** systems, ensure normalization rules and lookup snapshots propagate uniformly across nodes; preserve quality metrics during aggregations so inferred and missing counts are not lost when merging partitions.

## 10. Quality Monitoring and Traceability

Whenever a value is repaired or inferred, minimal metadata should capture:

| Information group | Example | Role |
| --- | --- | --- |
| Source identity | `sourceId`, `eventId`, `ingestedAt` | Trace back to the original record |
| Raw and normalized values | `rawRegion = " tp.hcm "`, `canonicalRegion = "HCM"` | Compare before and after |
| Quality status | `OBSERVED`, `REPAIRED`, `MISSING`, `INVALID`, `INFERRED`, `RECOVERED` | Distinguish conclusion types |
| Rule | `region-alias-v1` | Reproduce results and audit changes |
| Auxiliary source | Reference table / profile snapshot, version, and effective time | Evaluate basis for repair/inference |
| Confidence (if inferred) | `confidence`, interval estimate, or limitation note | Express uncertainty; avoid presenting as fact |
| Handling decision | `accepted`, `quarantined`, `rejected` with reason | Investigate errors and replay |

Metrics should have explicit denominators, such as:

- `missing_rate(region) = missing_region_rows / all_input_rows`.
- `repair_rate(region) = repaired_region_rows / all_input_rows`.
- `inferred_rate(region) = inferred_region_rows / all_input_rows`.
- `invalid_rate(amount) = invalid_amount_rows / all_input_rows`.
- `aggregate_coverage = usable_amount_rows / eligible_input_rows`.

Break down metrics by source, schema version, time, and partition. A sharp spike in `inferred_rate` may signal a new upstream defect rather than shifted customer behavior. Alert thresholds and quarantine actions must align with business impact; a low rate does not by itself prove inferred values are accurate.

For sensitive data, `raw` values or inference trails may contain personal information. Store only what is necessary under retention and access-control policies; aggregated metrics can be retained longer than detailed records.

## 11. Testing Critical Contracts

| Test | Input | Expected result |
| --- | --- | --- |
| Deterministic normalization | `" tp.hcm "` | `HCM`, `REPAIRED`, `region-alias-v1` |
| Canonical value | `"HCM"` | `HCM`, `OBSERVED` |
| Truly missing | `null` or blank `region` | `MISSING`, no auto-guessing |
| Unknown code | `"HCM-X"` | `INVALID`, not auto-fixed to `HCM` |
| Zero value | `"0"` | `BigDecimal.ZERO`, `OBSERVED` |
| Ambiguous numeric string | `"1,250"` with no declared locale | `INVALID` |
| Missing timezone | `"2026-11-29 08:05:00"` | `INVALID`, no `Instant.now()` fallback |
| Controlled imputation | `MISSING` + valid proxy profile | `INFERRED`, retains rule and snapshot version |
| Never overwrite observed data | `OBSERVED region = HCM` + profile = HN | Keeps `HCM`, not replaced by profile |
| Replay | Same input + rules + lookup version | Same value, status, and reason |
| Join on missing key | `customerId = null` | No bogus match via `UNKNOWN` |
| Aggregation | `[10, null, 0, 20]` | Valid average = 10; missing metric = 1 |
| Late streaming event | Window update after emission | Explicit correction emitted; never silently alter published output |

Verification code for several invariants from the Java example:

```java
// Can be placed in main() or tests using your project's test framework.
Field<String> known = region(" tp.hcm ");
if (!"HCM".equals(known.value()) || known.quality() != Quality.REPAIRED) {
    throw new AssertionError("Region normalization failed");
}

Field<String> absent = region(null);
if (absent.quality() != Quality.MISSING || absent.value() != null) {
    throw new AssertionError("Missing value was fabricated");
}

if (amount("0").quality() != Quality.OBSERVED ||
    amount("1,250").quality() != Quality.INVALID) {
    throw new AssertionError("Zero/invalid semantics changed");
}

Normalized observed = normalize(
    new Raw("evt-x", "cus-x", "HCM", "0", "2026-11-29T01:00:00Z")
);
Normalized unchanged = inferMissingRegion(observed, Map.of("cus-x", "HN"));
if (!"HCM".equals(unchanged.region().value())) {
    throw new AssertionError("Inference overwrote observed data");
}
```

Add property-based and boundary tests tailored to your schema, especially for Unicode strings, decimals, separators, timezones, DST dates, and versioned reference data. Tests add real value when they target **business decisions**, not merely comparing a handful of strings.

## 12. Practice Exercise

A Java system ingests purchase events, each with `eventId`, `customerId`, `region`, `amount`, and `eventTime`. In a batch of 10,000 transactions, 1,000 lack `region`, 200 have unknown region codes, and 50 have comma-formatted amounts without a source locale. The system also has a time-varying `customer.defaultRegion` table.

Design a pipeline `read → validate → normalize → (optional inference) → filter → group → aggregate → sink` that:

1. States repair and imputation policies per field, including which fields must be quarantined.
2. Designs `record`/DTO structures carrying provenance and quality status without collapsing all errors into `null`.
3. Explains how `customer.defaultRegion` is joined by event time and why it must not be labeled a verified transaction region.
4. Computes and reports regional revenue separately for verified records, inferred attributions, and unassigned revenue.
5. Specifies handling for late events, alias updates, and reference table changes while preserving replayability.
6. Proposes at least five test cases, including one catching numeric `0` conflated with missing and one catching bogus joins via an `UNKNOWN` key.

**Self-check hint:** if dashboard viewers see a single revenue number, can they tell what percentage was observed versus inferred? If a batch is re-run after reference table updates, can you explain why the result changed?

## Key Takeaways

**Data repair** requires clear rules or evidence that preserve the meaning of existing data. **Missing-value imputation** creates a value with uncertainty based on assumptions or correlated information. Both operations can coexist in one pipeline, yet they require **two distinct contracts**, separate quality labels, and independent provenance. In DATA_PROCESSING, this separation enables safe normalization, accurate entity joins, aggregations with honest denominators, reproducible batch runs, and streaming pipelines that never silently alter results when late data arrives.
