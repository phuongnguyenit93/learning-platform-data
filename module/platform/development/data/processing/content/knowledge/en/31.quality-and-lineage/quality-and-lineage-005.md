# Preserving Measurement Units and Attribute Semantics During Transformations

## 1. Why Can Correctly Typed Transformations Still Produce Wrong Data?

In a **DATA_PROCESSING** pipeline, data flows through normalization, filtering, transformation, joins, grouping, and aggregation using Java Collections, the Stream API, or batch/streaming tools. At each step, converting `String` to `BigDecimal`, renaming columns, or converting values to a common unit still does not guarantee that the result retains its **intended meaning**.

Consider distance data from two sources:

| Event | Source Attribute | Value | Source Unit | Meaning |
|---|---|---:|---|---|
| A | `distance` | 1.5 | `mi` (miles) | Actual trip distance |
| B | `distance` | 500 | `m` (meters) | Actual trip distance |
| C | `distance` | 2 | `km` | Planned route distance |

Directly summing the three numbers yields `503.5`, a meaningless figure because the units differ. Converting all three to meters and summing yields `4,914.016 m`, yet that number is **still wrong from a business standpoint**: event C represents planned distance, distinct from the actual distances of A and B. The true total for actual distance alone is `2,914.016 m`.

Two forms of preservation must happen simultaneously:

1. **Preserving quantities and measurement units:** every value must be interpreted with the right unit, measurement system, conversion factor, and rounding rules.
2. **Preserving attribute semantics:** values must maintain their exact business meaning, measured entity, scope, point in time, state, and calculation conditions.

This is part of **data quality** and **data lineage**: consumers must know what a figure means, where it originated, and how it was transformed.

### After This Lesson, Learners Can

- Distinguish data types, dimensions, representation units, and business semantics of an attribute.
- Establish data contracts for transformations, joins, and aggregations.
- Normalize units in Java while retaining metadata and transformation lineage.
- Detect discrepancies caused by implicit units, mixing attributes, timezones, rounding, or shifting definitions.
- Write tests and monitoring metrics to safeguard invariants in batch and streaming pipelines.

## 2. Distinguishing Type, Dimension, Unit, and Semantics

An attribute should be described across multiple layers of information:

| Layer | Question to Answer | Example |
|---|---|---|
| Representation type | How is the value stored? | `decimal(18, 6)`, `long`, `Instant` |
| Dimension | What kind of physical or logical quantity is being measured? | Length, time, mass, currency |
| Unit | How much quantity corresponds to one numeric unit? | `m`, `km`, `mi`; `s`, `ms` |
| Semantic meaning | What event/entity and rule does the quantity describe? | Actual distance vs. planned distance |
| Context | When, where, and within what scope is the value valid? | Measurement time, timezone, transaction type, rule version |
| Quality and lineage | Where was it measured/ingested, how was it processed, is it trustworthy? | Source system, conversion version, validation status |

`1000` could mean 1,000 milliseconds, 1,000 seconds, 1,000 VND, or an order ID named `1000`. A numeric type alone cannot tell them apart. Likewise, two attributes both denominated in VND are not necessarily additive: `gross_amount` (before specific adjustments/deductions) and `net_amount` (after adjustments/deductions) represent two different metrics.

**Fundamental invariant:** every transformation may change only the **published representation**, or change **meaning** only when governed by a transparent business rule that creates a new attribute with a matching name and definition.

## 3. Converting Units According to Quantity Type

### 3.1. Factor-Based Conversions

For units of the same dimension sharing the same zero origin, use:

\[
x_{\text{target}} = x_{\text{source}} \times k
\]

Examples:

| Source | Target | Rule | Example |
|---|---|---|---|
| Kilometers (`km`) | Meters (`m`) | Multiply by `1000` | `3 km = 3000 m` |
| International miles (`mi`) | Meters (`m`) | Multiply by `1609.344` | `1.5 mi = 2414.016 m` |
| Milliseconds (`ms`) | Seconds (`s`) | Divide by `1000` | `2500 ms = 2.5 s` |
| Kilometers/hour (`km/h`) | Meters/second (`m/s`) | Multiply by `5/18` | `36 km/h = 10 m/s` |
| Percentage (`%`) | Ratio in `[0, 1]` | Divide by `100` | `20% = 0.20` |

Never conflate `MB` and `MiB`: under SI units, `1 MB = 1,000,000 bytes`; under binary units, `1 MiB = 1,048,576 bytes`. The unit system must be part of the contract rather than guessed from the word "mega".

### 3.2. Conversions with Zero Offsets

For **absolute temperature**, converting Fahrenheit to Celsius is:

\[
T_{^{\circ}C} = (T_{^{\circ}F} - 32)\times\frac{5}{9}
\]

`95 °F = 35 °C`. However, **temperature differences** do not subtract 32: a difference of `18 °F` corresponds to `10 °C`. Applying the absolute temperature formula to a difference produces a wrong result. Therefore, beyond `unit`, you must distinguish `absolute_temperature` from `temperature_delta`.

Conversions with zero offsets do not commute freely with addition: summing two absolute temperatures usually carries no business meaning the way summing two distances does. You must understand the *quantity* before choosing a formula.

### 3.3. Currency, Ratios, Instants, and Durations

- **Currency:** `100 USD` and `100 VND` cannot be summed directly. When converting, store source currency, target currency, exchange rate, rate source, effective timestamp, and rounding rules. Exchange rates are not fixed conversion constants like `km → m`.
- **Ratios:** `0.15` may mean "15%" if the schema specifies a fraction, or "0.15%" if the schema specifies percentage points. A field name like `discount_rate` is not enough to guess the representation.
- **Instants:** `2026-11-29T07:00:00+07:00` and `2026-11-29T00:00:00Z` denote the exact same instant. You can normalize to UTC `Instant`, but you still need the business timezone when determining local "sales date".
- **Durations:** `3000 ms = 3 s`; durations carry no timezone. Instants and durations have completely different meanings even though both can be stored as `long`.

Do not force every date-time field into `LocalDateTime` and assume UTC. `LocalDateTime` lacks an offset/timezone and cannot identify a global point in time without context.

### 3.4. Numeric Precision and Rounding

For data requiring decimal precision control (money, aggregated measurements), consider `BigDecimal` initialized from strings:

`new BigDecimal("1609.344")`

Avoid `new BigDecimal(0.1)` because the `double` argument may already carry binary representation error. Specify `scale` and `RoundingMode` **per business rules**, preferring to retain intermediate precision and round once at the appropriate reporting/settlement boundary. Rounding each event prior to aggregation can accumulate error.

## 4. Preserving Attribute Meaning Across Transform, Join, and Aggregate

### 4.1. Per-Attribute Data Contracts

A data contract should clearly define:

| Canonical Attribute | Type and Unit | Permitted Meaning | Conversion / Validation Rules |
|---|---|---|---|
| `trip_distance_m` | Decimal, meters | Actual distance of a trip | Only from `trip_distance` kind; accepts `m/km/mi`; value ≥ 0 |
| `planned_route_distance_m` | Decimal, meters | Planned distance | Only from `route_distance` kind; never merged into actual |
| `event_time` | `Instant`, UTC | Time the event occurred | Parse explicit offset or verified timezone |
| `ingested_at` | `Instant`, UTC | Time the system received the data | Never replaces `event_time` when computing event windows |
| `amount_vnd` | Decimal, VND | Monetary amount under defined pricing rules | Converted with rate and version; never mix gross/net |
| `discount_fraction` | Decimal, [0, 1] | Discount share relative to original price | Convert percentages per schema; validate range |

Unit suffixes in attribute names like `_m` or `_ms` aid readability, yet **schema and metadata remain the source of truth**. Do not rely solely on field-name suffixes if upstream systems may have changed definitions over time.

### 4.2. Preserving Semantics Across Operations

**Map/normalize.** Convert `distance` to `distance_m` according to the source unit; always retain `distance_kind`, `source_unit`, and conversion version. If the source omits the unit and no contract specifies a default, do not guess.

**Filter.** Filtering conditions must operate on normalized quantities or include unit context. A condition like `distance > 10` across mixed `m` and `km` values has no consistent meaning. Filters by "date" must specify the business timezone.

**Join.** Join keys must reflect the exact entity and scope: `order_id` may be unique only within one system or tenant, requiring a composite key `(source_system, tenant_id, order_id)`. Before joining numeric attributes, verify definitions, units, grain, and effective time on both sides. A one-to-many join can duplicate monetary amounts and inflate totals even when every individual unit is valid.

**Group/aggregate.** Only sum measures that are compatible in dimension and business meaning, sharing the same scope/subject. Ratios generally should not be summed directly; averaging ratios must account for denominators/weights. For example, the combined error rate across two groups with different request volumes should be computed as:

\[
\text{errorRate}_{\text{total}} =
\frac{\sum \text{errorCount}}{\sum \text{requestCount}}
\]

rather than taking an unweighted average of the two rates.

**Window/streaming.** When grouping into time windows, keep `event_time`, `processing_time`, and late-data policies consistent. Converting UTC to local dates for reporting can shift date-group membership even though the underlying `Instant` does not change. Retain late-arrival handling and update/retraction policies whenever window totals may change.

## 5. A Traceable Normalization Flow

`Raw input → Identify source schema → Validate metadata → Validate semantics → Convert → Attach provenance → Validate output → Store/aggregate`

A normalized record should contain at least:

- Normalized value and canonical unit; unified name and semantic definition.
- Original value and unit, or an immutable pointer to the source record.
- `source_system`, `event_id`, event timestamp, and schema version.
- `transformation_version` and (where applicable) conversion factor, rate source/rounding rules.
- Validation status and error code when input fails the contract.

Not every target record needs to duplicate the entire raw payload. You can store raw data in an immutable archive and record `source_record_id`, `job_run_id`, and `transformation_version` for lookup. What matters is that the lineage trail can reconstruct the transformation decision even after code upgrades.

When a definition changes (for instance, distance switches from planned to actual), create a new attribute or bump the schema/contract version with an explicit migration plan. Silently changing a column's definition leaves historical reports looking valid while making them incomparable.

## 6. Java Example: Normalizing Distances and Preserving Lineage

The example below uses Java 17, `record`, `BigDecimal`, and the Stream API. Its rules: accept only two known distance kinds, convert `m/km/mi` to `m`, preserve original values, and sum only values sharing the **same meaning**.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;

public class DistancePipeline {
    private static final Set<String> VALID_KINDS =
            Set.of("trip_distance", "route_distance");
    private static final String TRANSFORM_VERSION = "distance-normalizer-v1";

    record RawDistance(
            String eventId,
            String kind,
            BigDecimal value,
            String unit,
            Instant eventTime
    ) {}

    record NormalizedDistance(
            String eventId,
            String kind,
            BigDecimal meters,
            String canonicalUnit,
            BigDecimal originalValue,
            String originalUnit,
            Instant eventTime,
            String transformationVersion
    ) {}

    static NormalizedDistance normalize(RawDistance raw) {
        if (raw == null || raw.eventId() == null || raw.eventId().isBlank()
                || raw.value() == null || raw.unit() == null
                || raw.kind() == null || raw.eventTime() == null) {
            throw new IllegalArgumentException("Missing required source metadata");
        }
        if (!VALID_KINDS.contains(raw.kind())) {
            throw new IllegalArgumentException("Unknown semantic kind: " + raw.kind());
        }
        if (raw.value().signum() < 0) {
            throw new IllegalArgumentException("Distance cannot be negative");
        }

        BigDecimal meters = switch (raw.unit()) {
            case "m"  -> raw.value();
            case "km" -> raw.value().multiply(new BigDecimal("1000"));
            case "mi" -> raw.value().multiply(new BigDecimal("1609.344"));
            default -> throw new IllegalArgumentException(
                    "Unsupported distance unit: " + raw.unit());
        };

        return new NormalizedDistance(
                raw.eventId(),
                raw.kind(),
                meters,
                "m",
                raw.value(),
                raw.unit(),
                raw.eventTime(),
                TRANSFORM_VERSION
        );
    }

    public static void main(String[] args) {
        Instant time = Instant.parse("2026-11-29T00:00:00Z");
        List<RawDistance> source = List.of(
                new RawDistance("A", "trip_distance", new BigDecimal("1.5"), "mi", time),
                new RawDistance("B", "trip_distance", new BigDecimal("500"), "m", time),
                new RawDistance("C", "route_distance", new BigDecimal("2"), "km", time)
        );

        List<NormalizedDistance> rows = source.stream()
                .map(DistancePipeline::normalize)
                .toList();

        Map<String, BigDecimal> totalsByMeaning = rows.stream()
                .collect(Collectors.groupingBy(
                        NormalizedDistance::kind,
                        Collectors.reducing(
                                BigDecimal.ZERO,
                                NormalizedDistance::meters,
                                BigDecimal::add)
                ));

        System.out.println(totalsByMeaning.get("trip_distance"));  // 2914.016
        System.out.println(totalsByMeaning.get("route_distance")); // 2000
        System.out.println(rows.get(0).originalUnit());            // mi
        System.out.println(rows.get(0).transformationVersion());   // distance-normalizer-v1
    }
}
```

**Why is this example safer than a plain `map(value -> value * factor)`?**

1. Validates data and metadata prior to conversion. Unclear `unit` or `kind` values are rejected.
2. Uses explicitly declared factors; measurements remain in `BigDecimal` to prevent premature precision loss.
3. Retains `originalValue` and `originalUnit` for investigating anomalies.
4. Groups by `kind`, preventing planned distances from being summed with actual distances.
5. Records the transformation version for reruns or comparisons after rule changes.

In a real system, store the unit catalog, `kind` definitions, source rules, and effective versions in a change-controlled contract rather than scattering them across multiple `switch` statements. This example also assumes non-negative measurements; if a domain supports negative values (such as signed displacement), design dedicated semantic types and validation rules.

## 7. Quality Checks: From Single Records to the Whole Pipeline

### 7.1. Record-Level Checks

| Check Type | Scenario to Catch | Suggested Handling |
|---|---|---|
| Completeness | Value `12.3` present but `unit` missing | Reject or quarantine; inspect contract |
| Dimension validity | Passing `s` into a distance field | Report `DIMENSION_MISMATCH` |
| Semantic validity | Assigning `route_distance` into `trip_distance_m` | Report `SEMANTIC_MISMATCH` |
| Range validity | Actual trip distance = `-3 m` | Fail per contract; never silently clamp to 0 |
| Time validity | Missing timezone when instant comparison is required | Require an explicit timezone |
| Precision validity | Converting money without a rounding rule | Reject until the rule is configured |
| Lineage validity | Target record lacks source ID/version | Block publication to trusted tables |

The contract must also distinguish **`null`, `0`, and "not applicable"**. They are not equivalent: unknown distance (`null`) differs from a trip with 0 m actual distance; no discount may be 0%, whereas "discount not applicable" is a distinct business state.

### 7.2. Example-Based, Property-Based, and Invariant Tests

Do not test only a single conversion factor. Also test:

| Input and Condition | Expected Outcome |
|---|---|
| `1.5 mi`, `trip_distance` | `2414.016 m`, original source retained |
| `3 km` + `500 m`, both `trip_distance` | `3500 m` |
| `2 km`, `route_distance` | Excluded from the `trip_distance` total |
| `10` with missing `unit` | Error, no arbitrary default assigned |
| `36 km/h` | `10 m/s` if contract is speed |
| `95 °F` absolute | `35 °C` |
| `18 °F` delta | `10 °C`, without subtracting 32 |
| `20%` under percentage schema | `0.20` as fraction |

Properties to verify across broad inputs:

- **Equivalence preservation:** after conversion, source and target values represent the same quantity (within allowed precision).
- **Controlled round-trip:** `m → km → m` yields an equivalent value within specified tolerance; do not enforce exact equality after lossy rounding.
- **Aggregation consistency:** for additive quantities and linear conversions without zero offsets, converting each component then summing must match summing first then converting (within precision bounds).
- **Semantic isolation:** adding a `route_distance` record must never alter the `trip_distance` sum.
- **Idempotency against double conversion:** a normalized record must never be mistaken for raw input and multiplied by a factor a second time; schemas or record types must separate stages.
- **Reproducibility:** identical raw data, contract, and rule version must produce identical normalized outputs in batch and streaming.

The aggregation property does not apply unconditionally to absolute temperatures, ratios, timestamps, or currency conversions with time-varying exchange rates.

### 7.3. Observability Metrics and Error Response

Monitor record counts/throughput at every step, missing-unit rates, parse failures, semantic errors, quarantined counts, and post-conversion statistical shifts. For instance, count `missing_unit_count`, `unsupported_unit_count`, `semantic_mismatch_count`, and `quarantined_record_count`, segmented by source system + schema version.

In **batch**, summarize input/output row counts, error counts, unit distributions, and reconciliation reports. In **streaming**, alert when unit distributions shift abruptly, manage late arrivals, and update aggregates strictly under window policy. If a source sending `ms` suddenly switches to `s` while keeping the same field name, treat it as a signal to inspect the contract immediately.

Never "fix" every bad record with default values: bad defaults erase trails and propagate incorrect figures. Route records to quarantine with `error_code`, `source_record_id`, and metadata needed for reprocessing.

## 8. Common Pipeline Design Pitfalls

| Mistake | Consequence | Prevention |
|---|---|---|
| Summing two values sharing a column name but different units | Meaningless total | Normalize units and check dimensions before aggregating |
| Normalizing units while mixing planned and actual | Corrupted business metrics | Retain semantic types; group or rename attributes separately |
| Using `double` and rounding at every step | Hard-to-reconcile drift | Specify precision and rounding rules; defer rounding |
| Converting `ms` to `s` while keeping the name `latency_ms` | Downstream consumers apply the factor again | Rename/version schema for the new unit and maintain lineage |
| Overwriting source values with normalized values | Unable to trace or re-verify | Keep raw data immutable or store source references |
| Substituting `ingested_at` for `event_time` | Events grouped into wrong windows | Publish explicit time semantics and timezone rules |
| Joining across mismatched grains leading to duplicates | Totals multiplied several times | Verify keys, cardinality, and grain before joining |
| Changing FX rates or definitions without versioning | Historical reports become irreproducible | Attach conversion/contract versions and effective dates |

## 9. Hands-On Scenario

An e-commerce system ingests:

```text
Source A: shipping_distance = 2.5, unit = "km",
          distance_kind = "actual", event_time = "2026-11-29T07:00:00+07:00"
Source B: shipping_distance = 750, unit = "m",
          distance_kind = "actual", event_time = "2026-11-29T00:00:00Z"
Source C: shipping_distance = 3, unit = "km",
          distance_kind = "estimated", event_time = "2026-11-29T00:00:00Z"
```

**Task:** normalize to `shipping_distance_m`, calculate total **actual** shipping distance, and determine event timestamps.

**Reference solution:**

1. Source A is `2500 m`; Source B is `750 m`; Source C is `3000 m`, but has kind `estimated`.
2. Total actual shipping distance is `2500 + 750 = 3250 m`. Exclude Source C from this sum.
3. The two timestamp strings in A and B represent the exact same instant `2026-11-29T00:00:00Z`. Source C has the same instant, yet a different semantic meaning.
4. Every output record should preserve source ID, original unit, `distance_kind`, parsed timestamp, and normalization version.
5. When aggregating by "operational day", include the business-specified timezone; UTC dates and local dates may not align.

**Follow-up question:** if a job changes `shipping_distance` from planned distance to actual distance without changing the column name or schema, are historical results still comparable? The answer is **not by default**: you must identify the boundary where the definition changed, version the metric, and define how historical data is handled.

## 10. Pre-Publication Checklist for Normalized Data

- [ ] Every key attribute has an explicit business definition, dimension, unit, and valid range.
- [ ] Source → target conversion rules are versioned, including precision, rounding, and effective dates.
- [ ] Fields with different meanings are never merged merely because they share a name or type.
- [ ] Filters, joins, groupings, and windows have been checked for grain, time semantics, units, and meaning.
- [ ] Raw data and lineage metadata suffice to explain or reproduce outputs.
- [ ] Missing units, wrong dimensions, and semantic mismatches are detected and handled observably.
- [ ] Tests cover concrete values, edge cases, and aggregation invariants.
- [ ] Data enters user-facing tables/reports only after satisfying the contract.

**Key takeaway:** Normalization establishes a uniform representation; data quality is preserved only when **quantities, units, business definitions, and lineage** are kept accurate across every processing step.
