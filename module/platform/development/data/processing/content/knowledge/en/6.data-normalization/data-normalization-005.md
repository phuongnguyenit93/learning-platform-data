# Converting Units of Measurement Before Computation

> **Chapter:** Data Normalization  
> **Module:** DATA_PROCESSING  
> **Objective:** Understand why quantities, units, and rounding rules must be standardized before filtering, joining, grouping, and aggregating; build verifiable conversion steps with Java Collections and the Stream API; apply them in batch, streaming, and resilient distributed systems.

A pipeline receives weight measurements from shipping systems: partner A sends 500 **g**, partner B sends 1.25 **kg**, and partner C sends 0.00075 **t**. Adding `500 + 1.25 + 0.00075` directly yields `501.25075`, which has **no consistent unit** and no meaningful mass. Converting everything to kilograms before adding produces `0.500 + 1.250 + 0.750 = 2.500 kg`.

Unit conversion is not merely multiplying by a factor. A pipeline must know **which quantity type** a measurement belongs to, how the source unit is defined, whether the factor is exact or context-dependent, when the factor applies, where rounding occurs, and how to handle missing or invalid units.

## 1. Wrong Units Cause Business Errors Even When Code Runs Successfully

Consider three problems:

1. **Adding different units:** 500 g + 1.25 kg yields a wrong result if raw numbers are summed.
2. **Adding different quantities:** 2 m + 3 kg is **dimensionally invalid**, even if both sit in numeric columns.
3. **Adding matching units with invalid semantics:** A sensor reports temperatures 20 °C and 22 °C. A sum of 42 °C is rarely a useful metric; if an equal-weighted average of the two readings is needed, the result is 21 °C. Aggregation rules depend on data semantics.

In the DATA_PROCESSING module, normalization precedes **filtering, transformation, joining, grouping, reducing, and aggregating** whenever those operations compare or compute over a common unit system.

~~~mermaid
flowchart LR
    A["Data source + unit metadata"] --> B["Parse and validate schema"]
    B --> C["Identify quantity / dimension"]
    C --> D["Convert to canonical unit"]
    D --> E["Validate canonical value"]
    E --> F["Filter / Join / Group / Aggregate"]
    F --> G["Results with unit and lineage"]
    B --> H["Quarantine: parse error"]
    C --> H
    D --> H
    E --> H
~~~

**Principle:** Never silently assign a default unit to a value missing unit metadata, unless the source contract explicitly specifies that default unit and versions it for auditing.

## 2. Turning a Raw Number into a Meaningful Quantity

A measurement should be described by at least:

| Component | Role | Example |
| --- | --- | --- |
| Numeric value | Observed magnitude | 500 |
| Unit | Unit accompanying the value | g |
| Quantity / dimension | Physical property being measured | Mass |
| Canonical unit | Unit used internally by the pipeline | kg |
| Source and timestamp | Who sent the data and when | carrier_A, 09:05 UTC |
| Precision / resolution | Significant digits and measurement limits | Scale reads to 1 g |
| Rule version | Conversion rule set applied | unit-rules-v1 |

A data record can be logically represented as:

~~~json
{
  "eventId": "E-101",
  "shipmentId": "S-A",
  "quantity": "500",
  "unit": "g",
  "quantityType": "MASS",
  "eventTime": "2026-11-29T09:05:00Z",
  "source": "carrier_A"
}
~~~

`quantity` is kept as a string in the example to preserve its raw representation prior to decimal parsing, after which it is converted to an appropriate numeric type. Real systems may receive numbers in JSON, Avro, Protobuf, or SQL tables, yet still must know **`unit`** and **`quantityType`**.

Unit symbols **are case-sensitive**: `m` is meter, `M` can mean the mega prefix in another context, and `ms` is millisecond rather than meters per second. Never blindly lowercase every unit code; define the valid symbol set and accepted aliases. For example, `"KG"` should map to `kg` only if the source contract confirms it as an alias for kilogram.

## 3. Choosing Canonical Units per Quantity

A pipeline typically maintains one internal canonical unit per quantity type and converts to display units only at system boundaries.

| Quantity | Example source units | Suggested canonical unit | Key notes |
| --- | --- | --- | --- |
| Mass | g, kg, t | kg | 1 g = 0.001 kg; 1 t = 1,000 kg |
| Length | mm, cm, m, km | m | 1 cm = 0.01 m; 1 km = 1,000 m |
| Area | cm², m² | m² | 1 cm² = 0.0001 m² |
| Volume | mL, L, m³ | L or m³ | 1 mL = 0.001 L; 1 m³ = 1,000 L |
| Duration | ms, s, min, h | s or ms | 1 min = 60 s; 1 h = 3,600 s |
| Speed | km/h, m/s | m/s | 1 km/h = 5/18 m/s, typically needs a rounding policy |
| Absolute temperature | °C, °F, K | K (or °C per business) | Has an **offset**, not just a multiplier |
| Currency | VND, USD, EUR | Per reporting contract | Exchange rates depend on time/source, not physical constants |

**The canonical unit does not have to be an SI base unit in every application.** For instance, a telecom system may store durations in microseconds to retain resolution, while a logistics app may use integer grams. What matters is choosing consistently, covering the required value range, and matching computation needs.

Using integers for the smallest unit is a solid option when data has a fixed resolution—for example storing mass in **integer grams** when all measurements have 1 g resolution. Never force data needing milligram precision into integer grams by dropping digits.

## 4. Distinguishing Three Types of Conversion

### 4.1. Linear Conversion by Factor

For units of the same quantity without an offset:

\[
v_{\text{canonical}} = v_{\text{source}} \times f_{\text{source}\to\text{canonical}}
\]

Examples:

\[
500\ \mathrm{g} \times 0.001\ \frac{\mathrm{kg}}{\mathrm{g}}
= 0.500\ \mathrm{kg}
\]

\[
2.5\ \mathrm{km} \times 1000\ \frac{\mathrm{m}}{\mathrm{km}}
= 2500\ \mathrm{m}
\]

When reversing conversions, note that **division** can yield non-terminating decimals. For instance, 1 km/h = 5/18 m/s; never pick a short decimal approximation and silently treat it as exact.

### 4.2. Affine Conversion: Multiply by Factor and Add Offset

For absolute temperatures:

\[
T_{\mathrm{K}} = T_{^\circ\mathrm{C}} + 273.15
\]

\[
T_{^\circ\mathrm{C}} = (T_{^\circ\mathrm{F}}-32)\times\frac{5}{9}
\]

\[
T_{\mathrm{K}} = (T_{^\circ\mathrm{F}}-32)\times\frac{5}{9}+273.15
\]

For example, **32 °F = 0 °C = 273.15 K**. Multiplying 32 directly by 5/9 is wrong because it omits the offset of 32.

Distinguish **absolute temperature** from **temperature difference**. A difference of 10 °C corresponds to a difference of 10 K, not 283.15 K. A difference of 18 °F corresponds to a difference of 10 °C; do not subtract 32 for a temperature delta.

Because the factor 5/9 produces a repeating decimal, `BigDecimal` calculations require a **specified `MathContext` or `scale`/`RoundingMode`** at the division step, followed by error bounds suited to measurement precision.

### 4.3. Context- or Reference-Dependent Conversion

Some conversions cannot use a fixed constant factor:

- **Currency:** USD → VND depends on exchange rate, rate source, buy/sell direction, and transaction timestamp. Version the rate table and rounding policy.
- **Volume ↔ Mass:** Liters of gasoline → kilograms requires density under specified conditions. This computes via an **auxiliary quantity**, not a simple unit rename.
- **Energy/emissions:** Converting fuel volume to CO₂e requires emission factors matching fuel type, methodology, period, and region.
- **Calendar spans:** "One month" has no fixed second count; use calendar rules and concrete reference timestamps. A timestamp and a duration are also not the same data type.

If a source lacks metadata to determine the right factor, the pipeline must mark the record **unconvertible** or quarantine it rather than applying an ungrounded default factor.

## 5. Why Does Operation Order Matter?

In a data normalization pipeline, not every operation can be reordered arbitrarily.

| Operation | If done before conversion | If done after conversion |
| --- | --- | --- |
| Threshold filtering | "Keep values > 1" means different things for g and kg | Compare in a single unit, e.g., > 1 kg |
| Grouping | Grouping by raw unit splits one quantity into multiple groups | Group by business key and canonical dimension |
| Aggregation | Summing raw numbers with mixed units yields nonsense | Summing measurements of the same dimension and unit is meaningful if the metric is additive |
| Range join | Joins fail when one source stores cm and another stores m | Normalize numeric keys and define tolerance before joining |
| Deduplication | "1000 g" and "1 kg" differ as strings yet have equal values | Can compare canonical values **if** the dedup contract specifies it |
| Sorting, top-k | "800 g" can rank higher than "2 kg" if raw numbers are compared | Compare values in the same unit |
| Rounding | Rounding individual rows before unit conversion loses precision | Retain internal precision; round at publication per contract |

### Example of Misordered Filtering

Business rule: **keep only parcels weighing more than 1 kg**.

- Parcel A: 900 g — after normalization 0.900 kg, must be excluded.
- Parcel B: 1.2 kg — keep.
- Parcel C: 1,500 g — after normalization 1.500 kg, keep.

Checking `rawNumber > 1` alone would keep Parcel A with value 900. Either normalize before comparing thresholds or convert the threshold accurately into the source unit via a verified function.

### When Can Filtering Safely Be Pushed Down Early?

Filters independent of units—such as **valid source, non-empty `shipmentId`, or `eventType = PARCEL_ACCEPTED`**—can run early to reduce load. Threshold filters can be pushed down only if the engine proves the transformation is equivalent and still handles all unit codes, offsets, signs, and invalid values accurately.

Pushing filters down for performance must never change **the set of accepted records**.

## 6. Executable and Verifiable Conversion Contracts

A minimal contract for parcel weights:

| Rule | Specification |
| --- | --- |
| Quantity | MASS |
| Input units | g, kg, t; case-sensitive |
| Canonical unit | kg |
| Factors | g → kg = 0.001; kg → kg = 1; t → kg = 1,000 |
| Numeric type | `BigDecimal` parsed from valid decimal strings |
| Value domain | Parcel mass > 0 and ≤ 500 kg (example rule) |
| Replay key | Unique `eventId` per parcel measurement event |
| Grouping key | `shipmentId` |
| Invalid records | Quarantine with reason code and raw data |
| Duplicates | Same `eventId` and identical payload: drop repeat; differing payload: conflict |
| Output | Total mass of unique valid parcels by `shipmentId` |
| Rounding | Keep internal precision; e.g., display 3 decimal places in output |
| Version | `unit-rules-v1`, applied consistently per run and during replays |

**Critical assumption:** One `eventId` represents one parcel recorded once. If a scale emits **multiple measurements for the same parcel** (e.g., an initial misread followed by a re-weigh), you cannot sum events as separate parcels. Instead, build the **current measurement state per `parcelId`/version**, then aggregate while retracting the effect of superseded readings.

### Choosing Precision During Conversion

`BigDecimal` avoids binary floating-point errors like those in `double`, yet **does not automatically enable non-terminating division or choose business rounding**.

- Use the string constructor, e.g., `new BigDecimal("0.001")`, when factors have exact decimal values.
- For conversions multiplying only by terminating decimal factors, keep unrounded products during normalization.
- For non-terminating division, pick `scale`/`RoundingMode` or `MathContext` per contract and document the policy.
- Round results **after aggregation** when business rules permit; per-row rounding can cause substantial total drift.
- If measurements carry instrument error, exact arithmetic does not remove measurement error. You may need to track uncertainty, resolution, and error bounds separately.

## 7. Java 17 Example: Normalize First, Then Sum

This exercise uses Java Collections to validate and classify inputs and the Java Stream API to group and aggregate. No external sources or sinks are accessed; the **Load** phase is simulated by printing results. This pattern scales into batch ETL.

Input data consists of eight rows:

| Row | eventId | shipmentId | value | unit | Classification |
| ---: | --- | --- | ---: | --- | --- |
| 1 | E1 | A | 500 | g | 0.500 kg |
| 2 | E2 | A | 1.25 | kg | 1.250 kg |
| 3 | E3 | B | 750 | g | 0.750 kg |
| 4 | E4 | B | 0.25 | kg | 0.250 kg |
| 5 | E2 | A | 1.25 | kg | Redelivery of E2 |
| 6 | E5 | A | 10 | m | Wrong-dimension unit |
| 7 | E6 | B | abc | g | Unparseable value |
| 8 | E7 | B | -5 | g | Violates value domain |

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.*;
import java.util.stream.Collectors;

public class MassNormalizationDemo {
    record RawItem(
        String eventId,
        String shipmentId,
        String quantityText,
        String unit
    ) {}

    record Item(
        String eventId,
        String shipmentId,
        BigDecimal kilograms
    ) {}

    record Issue(String eventId, String reason) {}

    // Exact conversion factors to canonical unit kilogram.
    private static final Map<String, BigDecimal> KG_PER_UNIT =
        Map.of(
            "g", new BigDecimal("0.001"),
            "kg", BigDecimal.ONE,
            "t", new BigDecimal("1000")
        );

    static Item normalize(RawItem raw) {
        if (raw == null || raw.eventId() == null
                || raw.shipmentId() == null
                || raw.quantityText() == null
                || raw.unit() == null) {
            throw new IllegalArgumentException("Missing field");
        }

        String eventId = raw.eventId().trim();
        String shipmentId = raw.shipmentId().trim();
        String unit = raw.unit().trim();

        if (eventId.isEmpty() || shipmentId.isEmpty()) {
            throw new IllegalArgumentException("Blank key");
        }

        BigDecimal factor = KG_PER_UNIT.get(unit);
        if (factor == null) {
            throw new IllegalArgumentException(
                "Unsupported mass unit: " + unit
            );
        }

        final BigDecimal value;
        try {
            value = new BigDecimal(raw.quantityText().trim());
        } catch (NumberFormatException e) {
            throw new IllegalArgumentException("Invalid decimal");
        }

        BigDecimal kilograms = value.multiply(factor);
        if (kilograms.signum() <= 0 ||
                kilograms.compareTo(new BigDecimal("500")) > 0) {
            throw new IllegalArgumentException(
                "Mass outside (0, 500] kg"
            );
        }

        return new Item(eventId, shipmentId, kilograms);
    }

    public static void main(String[] args) {
        List<RawItem> input = List.of(
            new RawItem("E1", "A", "500", "g"),
            new RawItem("E2", "A", "1.25", "kg"),
            new RawItem("E3", "B", "750", "g"),
            new RawItem("E4", "B", "0.25", "kg"),
            new RawItem("E2", "A", "1.25", "kg"),
            new RawItem("E5", "A", "10", "m"),
            new RawItem("E6", "B", "abc", "g"),
            new RawItem("E7", "B", "-5", "g")
        );

        Map<String, RawItem> seen = new LinkedHashMap<>();
        List<Item> accepted = new ArrayList<>();
        List<Issue> issues = new ArrayList<>();
        int duplicates = 0;
        int invalid = 0;
        int conflicts = 0;

        for (RawItem raw : input) {
            try {
                Item item = normalize(raw);
                RawItem first = seen.putIfAbsent(item.eventId(), raw);
                if (first == null) {
                    accepted.add(item);
                } else if (first.equals(raw)) {
                    duplicates++;
                } else {
                    conflicts++;
                    issues.add(new Issue(
                        item.eventId(),
                        "Conflicting payload for eventId"
                    ));
                }
            } catch (IllegalArgumentException e) {
                invalid++;
                issues.add(new Issue(
                    raw == null ? "(null)" : raw.eventId(),
                    e.getMessage()
                ));
            }
        }

        // Only sum values that have been converted and deduplicated.
        Map<String, BigDecimal> totals = accepted.stream()
            .collect(Collectors.groupingBy(
                Item::shipmentId,
                TreeMap::new,
                Collectors.reducing(
                    BigDecimal.ZERO,
                    Item::kilograms,
                    BigDecimal::add
                )
            ));

        System.out.println(
            "raw=" + input.size()
            + ", accepted=" + accepted.size()
            + ", replay=" + duplicates
            + ", invalid=" + invalid
            + ", conflict=" + conflicts
        );

        totals.forEach((shipment, totalKg) -> {
            // Fixture display rule: 3 decimal places.
            // Round only at output, not per individual parcel.
            String formatted = totalKg.setScale(
                3, RoundingMode.HALF_UP
            ).toPlainString();

            System.out.println(shipment + "=" + formatted + " kg");
        });

        issues.forEach(issue ->
            System.out.println(
                "Issue " + issue.eventId() + ": " + issue.reason()
            )
        );
    }
}
~~~

Core output (the `Issue` list following it has three lines for E5, E6, and E7):

~~~text
raw=8, accepted=4, replay=1, invalid=3, conflict=0
A=1.750 kg
B=1.000 kg
~~~

**Explanation:**

1. Record E1 (**500 g**) is converted to **0.500 kg** before adding to E2 (**1.25 kg**).
2. Record E3 (**750 g**) equals **0.750 kg**, which with E4 (**0.25 kg**) gives total B = **1.000 kg**.
3. The redelivery of E2 is dropped by `eventId` and payload, avoiding inflating A by another 1.25 kg.
4. The record with unit **m** is rejected because meters measure length, not the declared mass dimension.
5. Value `"abc"` fails `BigDecimal` parsing; the negative value violates the **parcel mass > 0** rule in this exercise.
6. Only after classification does the program use the Stream API with **`groupingBy`** and **`reducing`** to compute totals.

The example holds the replay `Map` in memory for a single batch. For long-lived event streams, you need **durable state, TTL, and replay handling**. Conflict detection here compares raw payloads; real systems may compare **canonical payloads** or contract checksums, consistently and without hiding business changes.

### Self-Check Questions

- If E1 were changed to **0.5 kg** with the same `eventId` in a **different snapshot**, would shipment A's total change? No, the physical mass stays identical, though the raw payload changed. You must decide whether that represents a replacement source record or a new event to pick the right dedup rule.
- If a 1-tonne parcel is added, the function above rejects it for exceeding **500 kg/parcel**, even though `1 t = 1000 kg` is a valid conversion. **Valid unit conversion** and **business acceptance** are two separate steps.
- If output displays only one decimal place, total B might render as `1.0 kg`, while internal data must retain precision matching the input.

## 8. Arithmetic: Why Adding After Rounding Can Be Wrong

Suppose three small parcels weigh `0.004 kg` each. Rounding **each parcel** to two decimal places via `HALF_UP` turns each into `0.00 kg`, giving a sum of **`0.00 kg`**. Yet the exact sum of the three parcels is `0.012 kg`, which rounds at the **final total** to two decimal places as **`0.01 kg`**.

\[
\operatorname{round}(a)+\operatorname{round}(b)
\neq \operatorname{round}(a+b)
\]

in the general case.

When designing a contract:

- Define measurement resolution and precision/scale sufficient for both **individual records** and **multi-record sums**.
- Choose where rounding happens: when storing a record at instrument resolution, when applying a business rule, or only at presentation. Never round merely because a type cast is convenient.
- Publish units alongside values: `"1.25"` without a `kg`/`g` label does not satisfy the contract.
- For factors that are non-terminating decimal fractions, choose a `MathContext` and test conversion error bounds.
- For multi-hop conversions `A→B→C`, check divergence from `A→C` if intermediate rounding occurs.

### Averages and Rates

If two sources report group averages, **never take the simple average of two averages** when group sizes differ. Combine sums and counts:

\[
\bar{x}
=
\frac{\sum_i n_i\bar{x}_i}{\sum_i n_i}
\]

Then convert if the conversion makes sense for the metric. For an **affine** conversion such as °C to °F, an equal-weighted mean of temperatures can be converted after averaging given enough precision; however, **sums of absolute temperatures** should never be treated as meaningful quantities. When weights are unequal, apply explicit weights or time intervals.

## 9. Joins, Grouping, and Composite Calculations

### 9.1. Joining Measurement Data with a Metadata Table

In IoT systems, each sensor has an ID but does not necessarily include a unit code in every payload. The pipeline joins with a configuration table:

| sensorId | quantityType | unit | validFrom | validTo |
| --- | --- | --- | --- | --- |
| S1 | MASS | g | 2026-11-01T00:00Z | 2026-12-01T00:00Z |
| S2 | MASS | kg | 2026-11-01T00:00Z | 2026-12-01T00:00Z |
| S3 | TEMPERATURE | °C | 2026-11-01T00:00Z | 2026-12-01T00:00Z |

If sensor S1 switches from a gram scale to a kilogram scale mid-month, joining all historical events against **the current configuration** corrupts historical measurements. You need a **temporal/as-of join** by `eventTime` and configuration validity intervals.

**Never share one key solely because values are numeric.** S1 and S3 having numeric values cannot be summed together; check `quantityType`.

### 9.2. Area, Volume, and Rates

Unit conversion factors **must be raised to the power of the dimension**:

\[
1\ \mathrm{cm} = 0.01\ \mathrm{m}
\]

\[
1\ \mathrm{cm}^2 = (0.01)^2\ \mathrm{m}^2
= 0.0001\ \mathrm{m}^2
\]

\[
1\ \mathrm{cm}^3 = (0.01)^3\ \mathrm{m}^3
= 0.000001\ \mathrm{m}^3
\]

Using the length factor `0.01` directly for area `cm² → m²` is off by 100×. For composite units such as `km/h`, `g/L`, or `kg/m²`, convert both numerator and denominator:

\[
1\ \mathrm{km/h}
=\frac{1000\ \mathrm{m}}{3600\ \mathrm{s}}
=\frac{5}{18}\ \mathrm{m/s}
\]

A **rate** (speed, unit price, ratio) should not be summed as independent values without weights and denominators. For example, to combine average throughput across two workers, compute **total events divided by appropriate total duration**, rather than blindly taking the unweighted average of the two workers' throughputs.

## 10. Batch: Reproducible Snapshot-Based Normalization

A batch job processing measurements for day D should follow phases:

1. **Freeze inputs:** File checksum or offset range, cutoff time, schema version, unit conversion table version.
2. **Parse and classify:** Partition into accepted, filtered, replay, invalid, and conflict in mutually exclusive buckets.
3. **Normalize:** Parse `BigDecimal`, identify `quantityType`, look up factor, and convert to the canonical unit.
4. **Compute:** Apply threshold filters using the canonical unit, join time-aligned dimensions, group, and aggregate.
5. **Reconcile:** Compare post-conversion totals against a reference dataset; check row counts and invariants.
6. **Publish:** Write staging, verify quality, then publish/replace the batch atomically or via suitable upserts.
7. **Re-run:** Identical inputs and rules yield identical outputs with no duplicate totals.

ETL can normalize in Java workers **before loading** clean records. ELT can load raw records including `unit` and `quantityType` into the data warehouse, then use SQL/engine transforms to normalize before aggregating. Regardless of where transformation runs, final computations must adhere to **the same unit contract**.

### Illustrative SQL Example for ELT

Raw data has `event_id`, `shipment_id`, `quantity_text`, and `unit_code`. `TRY_CAST` syntax depends on the database engine; adapt the example to your engine and add quarantine storage.

~~~sql
WITH parsed AS (
    SELECT
        event_id,
        shipment_id,
        unit_code,
        TRY_CAST(quantity_text AS DECIMAL(24, 6)) AS quantity,
        CASE unit_code
            WHEN 'g'  THEN CAST(0.001 AS DECIMAL(12, 6))
            WHEN 'kg' THEN CAST(1     AS DECIMAL(12, 6))
            WHEN 't'  THEN CAST(1000  AS DECIMAL(12, 6))
            ELSE NULL
        END AS factor_kg
    FROM raw_items
    WHERE batch_id = :batch_id
),
normalized AS (
    SELECT
        event_id,
        shipment_id,
        quantity * factor_kg AS kilograms
    FROM parsed
    WHERE event_id IS NOT NULL
      AND shipment_id IS NOT NULL
      AND quantity > 0
      AND factor_kg IS NOT NULL
      AND quantity * factor_kg <= 500
),
deduplicated AS (
    -- Example only; before picking one row,
    -- check whether duplicate event_ids have conflicting payloads.
    SELECT *,
           ROW_NUMBER() OVER (
               PARTITION BY event_id
               ORDER BY event_id
           ) AS rn
    FROM normalized
)
SELECT shipment_id, SUM(kilograms) AS total_kg
FROM deduplicated
WHERE rn = 1
GROUP BY shipment_id;
~~~

**Technical warning for the SQL example:** Using `ORDER BY event_id` across rows sharing the same `event_id` does not establish deterministic ordering among duplicates, so it is meaningful only after verifying those rows are contract-equivalent. The SQL snippet also omits full quarantine handling and conflict checking. `DECIMAL(24,6)` is merely an **illustrative resolution cap** that can lose precision if inputs exceed 6 decimal places; design precision/scale and overflow checks per real requirements.

## 11. Streaming: Units, Windows, and State

In streaming, measurements arrive continuously from sensors or carriers. Pipelines must handle **event time**, metadata changes, replays, and open group state.

~~~mermaid
flowchart LR
    A["Events + eventTime"] --> B["Schema / unit metadata"]
    B --> C["Canonicalize quantity"]
    C --> D["Dedup / state by eventId"]
    D --> E["Window by event time"]
    E --> F["Aggregate in canonical unit"]
    F --> G["Upsert provisional / final results"]
    B --> H["Invalid / quarantine"]
    D --> I["Checkpoint / restore"]
~~~

### 11.1. Windowing by Which Timestamp?

Example of three weights:

| Event | Event time | Arrival time | Mass | 5-minute event-time window |
| --- | --- | --- | --- | --- |
| E1 | 09:04:50 | 09:06:10 | 500 g = 0.500 kg | [09:00, 09:05) |
| E2 | 09:04:55 | 09:04:56 | 1 kg = 1.000 kg | [09:00, 09:05) |
| E3 | 09:05:00 | 09:05:01 | 250 g = 0.250 kg | [09:05, 09:10) |

If business logic uses **event time**, E1 belongs to the first window even though it arrived after E3. Even with accurate unit conversion, window totals can still change due to **late data**.

- **Watermarks** estimate event-time progress to trigger/close windows per policy, without guaranteeing all earlier events have arrived.
- **Allowed lateness** determines whether E1 updates the already-emitted total for the first window.
- **State TTL** must retain dedup and window state across permitted replay/correction horizons; do not retain state indefinitely for unbounded streams.
- **Provisional/final** semantics must be explicit: the 09:05 result may be provisional, while finalization follows cutoffs and late-event policies.

### 11.2. When a Source Corrects a Previously Sent Measurement

Suppose parcel P1 initially measures **1.2 kg** and is later corrected to **1.1 kg**. Summing both events overstates total mass. The business model may require:

1. Maintain state for **parcel P1** by version.
2. When a new version arrives, obtain the normalized old value **1.2 kg** and new value **1.1 kg**.
3. Retract the old contribution and add the new one to the aggregate: `delta = 1.1 − 1.2 = -0.1 kg`.
4. Ignore identical version/payload replays; raise an error if the same version carries conflicting content.
5. Handle late measurements or unversioned events per the source contract.

Thus, **deduplicating by `eventId`** and **maintaining latest state by `parcelId`** are two distinct responsibilities. Unit conversion must happen consistently before comparing values and computing deltas.

### 11.3. Backpressure and Distributed Systems

When incoming measurements outpace transformation or sink writes, queues grow. Apply **backpressure**, queue bounds, read throttling, and concurrency controls to prevent out-of-memory failures. Monitor lag from `source → accepted → aggregated → published`.

Across multiple workers:

- Route events by the proper key when deduplicating or holding state for the same `parcelId`.
- Merge partial aggregates across partitions only when they share **the same `quantityType`, canonical unit, schema, and `ruleVersion`**.
- If one partition uses an older factor version while another uses a newer version, global totals become inconsistent.
- For `BigDecimal` additions, enforce range/precision limits and handle sink boundaries properly. For divisions or floating-point math, summation order or precision loss can cause results to vary across partitioning layouts.
- During rebalances or restarts, restore state, unit-table versions, and read offsets **consistently** so measurements are neither double-counted nor dropped.

## 12. Common Mistakes and Clear Handling

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Missing unit | Cannot tell whether value is g or kg | Quarantine or apply default **explicitly confirmed in the source contract** |
| Unit mismatches `quantityType` | E.g., meters mixed into kilograms | Reject and record "dimension mismatch" |
| Inconsistent unit aliases | `KG`, `Kg`, `kg` may be misinterpreted | Maintain a versioned alias table; do not randomly alter case |
| Wrong dimensional factor | 1 cm² → 0.01 m² | Test powers of dimensions, e.g., cm² → 0.0001 m² |
| Dropping temperature offset | 32 °F treated as 17.78 °C | Distinguish absolute temperature from temperature difference |
| Premature rounding | Small amounts vanish before summing | Keep precision during normalization; round where contracted |
| Using `double` for exact decimals | Accumulated representation error | Use `BigDecimal` or scaled integer types when appropriate |
| Treating time-varying factors as constants | Wrong exchange rates or CO₂e reports | Temporal joins with factor source and version |
| Replaying the same event | Total mass inflates erroneously | Dedup, idempotent sink, and checkpoints |
| Corrections on the same entity | Both old and new values summed | State by `entityId`/version with retract/add |
| Unannounced unit switch by source | Values jump by orders of magnitude | Monitor distributions, alert on drift, and verify metadata |

**Data errors** such as invalid units cannot be fixed by blindly retrying the same record. **Transient infrastructure failures** such as an unreachable factor store can use bounded retries with backoff and alerts. Never lump both failure types into the same retry mechanism.

## 13. Verifying Conversions with Invariants

A useful verification suite must be independent of implementation order:

| Test | Input | Expected |
| --- | --- | --- |
| Mass conversion | 500 g | 0.500 kg |
| Equivalence | 1,000 g and 1 kg | Equal canonical value |
| Volume unit | 1,000 mL | 1 L |
| Area | 100 cm² | 0.01 m² |
| Absolute temperature | 32 °F | 0 °C |
| Temperature delta | 18 °F delta | 10 °C delta |
| Wrong quantity | 2 m in a MASS pipeline | Invalid, excluded from sum |
| Invalid number | `"abc"` g | Invalid, with reason |
| Precision | 3 × 0.004 kg | Total 0.012 kg prior to rounding |
| Replay | E2 appears twice identically | Counted once |
| Conflict | Same `eventId`, different payload | Conflict detected |
| Correction | Parcel changes 1.2 → 1.1 kg | Aggregate decreases by 0.1 kg |
| Late event | 09:04:50 arrives after 09:06 | Windowed by event time and policy |
| Batch replay | Same input/snapshot/version | Same output, no sink duplicates |

### Record Count Invariant

When every row falls into exactly one category:

\[
N_{\text{raw}}
=
N_{\text{accepted}} +
N_{\text{replay}} +
N_{\text{invalid}} +
N_{\text{conflict}} +
N_{\text{filtered}}
\]

For the Java fixture: **8 = 4 + 1 + 3 + 0 + 0**.

### Quantity Conservation Invariant

For additive measurements (such as **masses of distinct parcels**) in canonical unit kg:

\[
\sum_{\text{shipment}} \mathrm{totalKg(shipment)}
=
\sum_{\text{accepted unique items}}\mathrm{massKg(item)}
\]

For the Java fixture: **1.750 + 1.000 = 2.750 kg**. Do not apply a "sum all measurements" invariant to absolute temperatures or to multiple readings of the same physical object.

### Round-Trip Checks

For precision-preserving conversions with non-zero factors, test:

\[
v_A \xrightarrow{\text{A→B}} v_B \xrightarrow{\text{B→A}} v'_A
\]

The final value \(v'_A\) must equal \(v_A\) or fall within a **defined error tolerance** when division/rounding occurs. Test round-trips separately on boundary values, very large/small numbers, negatives (if allowed by the quantity), and high-resolution numbers. Round-trips alone cannot verify physical factor correctness if both directions share the same wrong factor, so include **independent reference benchmarks**.

### Operational Monitoring

Monitor unrecognized-unit rate, missing-unit percentage, out-of-range canonical values, errors per source, pre/post-conversion distributions, factor-join latency, results per `ruleVersion`, processing time, and replay diffs. A sudden jump such as median mass increasing 1,000× may indicate a source switched from kg to g without updating metadata.

## 14. Tiered Hands-On Exercises

### Exercise 1 — Convert and Filter

Create a list of 12 mass readings in g/kg/t along with a few invalid units and values. Use Java Collections to parse, validate bounds, and convert to kg. Keep only parcels **heavier than 1 kg** after normalization.

**Pass criteria:** No direct comparison on raw values, and every excluded row has a recorded reason.

### Exercise 2 — Stream API and Aggregation

Use the Stream API with `groupingBy` on `shipmentId` and `reducing` on `BigDecimal`. Add one redelivery with the same `eventId` and one conflicting record with the same `eventId` but a different payload.

**Pass criteria:** Totals stay unchanged on valid replays; conflicts are explicitly reported and record counts reconcile.

### Exercise 3 — Non-Linear Conversions

Add temperature records in °C, °F, and K. Write functions distinguishing **absolute temperature** from **temperature difference**, and compute average temperature under a published rule. Test 32 °F, 0 °C, and 273.15 K.

**Pass criteria:** All three absolute temperatures yield the same canonical temperature; no offset is applied to temperature deltas.

### Exercise 4 — Time-Effective Factor Joins

Design a sensor metadata table with `unit` and validity intervals. Switch one sensor from `g` to `kg`. Use `eventTime` to select the right metadata version; test with late events.

**Pass criteria:** Equal raw numbers from different periods are interpreted according to the unit active at event time, not the current unit.

### Exercise 5 — Resilient Pipeline

Simulate streaming with 2 partitions, a 5-minute window, one late event, one weight-correction event, and a worker crash before committing offsets. Design state, dedup, retraction, checkpoints, idempotent sink, and backpressure.

**Pass criteria:** Finalized results match a reference batch over the same dataset and cutoff; replays do not inflate totals, and lineage records unit metadata and `ruleVersion`.

## 15. Pre-Publication Checklist

- [ ] Every measurement has an explicit **quantity type and unit**, or a documented missing-value policy.
- [ ] Canonical units are chosen per quantity without mixing dimensions.
- [ ] Factor and alias tables are versioned, with time-dependent lookups checked.
- [ ] Conversions distinguish linear, affine, and context-dependent cases.
- [ ] Source resolution, precision, scale, rounding, and overflow limits are specified.
- [ ] Threshold filtering, sorting, joins, and grouping use canonical values whenever comparing measurements.
- [ ] `eventId` dedup and `entityId`/version corrections are handled separately.
- [ ] Wrong units, malformed numbers, and missing metadata are tracked/quarantined.
- [ ] Batch uses snapshots/versions for reproducibility; streaming handles event time, windows, TTL, and late events.
- [ ] Distributed workers apply uniform rules with proper checkpoints, retries, and backpressure.
- [ ] Record counts, total quantities, and independent benchmarks verify conversion accuracy.
- [ ] Final outputs carry unit labels, timestamps/cutoffs, `ruleVersion`, and provisional/final status as needed.

**Core takeaway:** Unit conversion is **part of the data contract**, not an arbitrary multiplier slapped in front of `SUM`. Only when dimensions, factors, precision, temporal metadata, and error policies are explicit can a DATA_PROCESSING pipeline reliably normalize, filter, transform, join, group, and aggregate—from Java Collections and the Stream API to batch, streaming, and resilient distributed systems.
