# Units of Measurement, Locale, and Value Interpretation Context

A data value does not carry its full meaning on its own. The string `1.234` can mean one thousand two hundred thirty-four or one point two three four depending on separator conventions; the number `100` can mean 100 meters, 100 kilometers, 100 dong, or 100%; the timestamp `2026-11-29 09:00` is insufficient to pinpoint a global instant without a time zone or UTC offset. A pipeline can compute syntactically valid operations yet return **business-wrong results** if it ignores this context.

In the **Data Models** chapter of the **DATA_PROCESSING** module, the goal is to model data so that normalization, filtering, transformation, grouping, join, and aggregation steps written with Java Collections/Stream API interpret **the same value with the same meaning**. This is especially critical when data crosses multiple languages, regions, batch systems, streaming flows, and distributed worker nodes.

## 1. Values Must Travel with Semantics

An observation can be described by a bundle of information:

```text
Meaningful value =
  raw value
  + data type
  + unit / scale
  + locale and formatting rules
  + point in time / time zone (if relevant)
  + business context and data source
  + interpretation rule version
```

Not every field needs all seven elements. However, **any information that could change how a value is interpreted must be present in the data contract**, either directly in the record or via schemas, source configuration, and reliable versioned references.

| Raw value | Missing information | Two conflicting interpretations | Risk if guessed |
|---|---|---|---|
| `1,234` | Locale and separator rules | 1.234 or 1234 | Wrong magnitude after normalization/aggregation |
| `25` | Temperature unit | 25 °C or 25 °F | Wrong conversion or alert threshold |
| `10` | Time unit | 10 seconds or 10 milliseconds | 1000× wrong timeout/latency |
| `12.5` | Ratio domain | 12.5% or ratio 12.5 | Wrong rate calculation |
| `03/04/2026` | Date format convention | April 3 or March 4 | Wrong reporting period |
| `2026-11-29 09:00` | Time zone/offset | 09:00 in Vietnam or in UTC | Wrong event order, time windows |
| `100 USD` | Currency and conversion time | 100 USD at yesterday's or today's rate | Wrong currency conversion |
| `10 kg` | Quantity semantics | Net item weight or gross weight with packaging | Wrong shipping reconciliation |

**Context-missing data must not be silently defaulted.** Defaults agreed upon at the source level may apply (for example, an entire file guaranteed to use `locale=vi-VN` and `unit=kg`), but that rule, its effective scope, and exception handling must be explicitly documented.

## 2. Units of Measurement: Equal Numbers Are Not Always Addable

### 2.1. Quantity, Unit, and Precision

Distinguish between:

- **Quantity:** what is being measured, such as mass, length, duration, temperature, electrical energy, or selling price.
- **Unit:** how the quantity is expressed, e.g. `kg`, `g`, `m`, `km`, `s`, `ms`, `kWh`.
- **Magnitude:** the number paired with the unit, e.g. `2.5` in `2.5 kg`.
- **Precision / rounding rule:** significant figures or measurement step. `1.20 m` and `1.2 m` have the same magnitude yet may reflect different measurement resolution.

Addition/aggregation must obey **dimensional compatibility**: you can add `500 m` and `1.2 km` after converting to a common unit; you must not add `500 m` and `2 kg`. In sales data, `pricePerKg` and `totalPrice` also represent different quantities even though both use currency units.

Some easily confused pairs:

| Field | Sample value | Correct interpretation |
|---|---|---|
| `durationMs` | `1500` | 1500 ms = 1.5 s |
| `diskSizeMB` | `100` | Under SI convention, 100 MB = 100,000,000 bytes |
| `diskSizeMiB` | `100` | 100 MiB = 104,857,600 bytes |
| `energyKWh` | `2.4` | Energy, not power `kW` |
| `discountRate` | `0.15` | 15% rate if schema defines domain [0,1] |
| `discountPercent` | `15` | 15% if schema defines domain [0,100] |

SI units usually convert by a **multiplicative factor**: `1 km = 1000 m`, `1 s = 1000 ms`. However, do not assume every unit converts by simple multiplication: temperature is an **affine scale with an offset**: `°F = °C × 9/5 + 32`; `K = °C + 273.15`. Notably, a difference of 1 °C equals a difference of 1 K, whereas an absolute temperature of 1 °C **does not equal** 1 K.

### 2.2. Choosing Canonical Internal Units and Preserving Lineage

At the ingestion boundary, agree on a canonical internal representation, for example:

| Incoming data | Illustrative canonical form | Metadata to retain |
|---|---|---|
| `2.5 km` | `2500 m` | `sourceValue=2.5`, `sourceUnit=km` |
| `750 g` | `0.750 kg` | `sourceUnit=g`, source precision |
| `1.5 s` | `1500 ms` or `Duration` | Input unit |
| `36 °C` | `309.15 K` (if absolute temperature is truly required) | Scale, measurement purpose |
| `12.5%` | `0.125` (ratio) | 0..1 convention, original representation |

The internal canonical form must be **consistent for a given quantity** and declared in the schema, not merely implied by a function name. Choosing `m` over `km`, or `Duration` over milliseconds, depends on the problem as long as boundaries and conversion rules are published. For high-precision quantities, select a numeric type with sufficient range; never use `double` for financial amounts merely for speed.

Retain `rawValue`, `rawUnit`, `sourceId`, and the conversion rule version for auditability while providing canonical fields for analytics. Storing both canonical and raw values is an **intentional data contract choice** that must be managed so the two fields do not diverge on updates.

### 2.3. Currencies Are More Than Ordinary Units

`100 USD` and `100 VND` are not comparable amounts. Adding them directly is meaningless. If a report total must be expressed in a single reporting currency, define:

1. **Currency code** (typically ISO 4217), such as `VND`, `USD`.
2. **Exchange rate and quote direction**, e.g. `VND/USD` vs. `USD/VND`.
3. **Rate source, effective timestamp, and versioning policy**, such as end-of-day rate or transaction-time rate.
4. **Rounding rules and fractional remainder handling** at each step, along with reconciliation policies.

Unit price, tax, discount, and total payment also carry distinct business semantics. Even within the same currency code, add fields only when they represent the same monetary kind under approved policy.

## 3. Language and Locale: Parsing, Storing, and Displaying

**Language** determines text content—Vietnamese, English, Japanese, etc. **Locale** is a set of regional/linguistic conventions governing how numbers, dates, currencies, separators, collation order, and other elements are parsed and formatted. For example, `vi-VN`, `en-US`, and `de-DE` are BCP 47 tags. **Time zone is not synonymous with locale**: `vi-VN` does not automatically determine the time zone of every transaction.

Examples:

| Source locale/format | String | Value per contract |
|---|---|---|
| en-US, comma thousands separator | `1,234.50` | 1234.50 |
| de-DE, dot thousands separator | `1.234,50` | 1234.50 |
| en-US | `12/31/2026` | 31/12/2026 |
| vi-VN with date pattern `dd/MM/yyyy` | `31/12/2026` | 31/12/2026 |

Avoid a "try parsing with every locale and take whichever succeeds" rule: `1,234` is valid under multiple interpretations, and guessing silently corrupts data. Sources must declare input conventions, or records must include sufficient metadata for decoding.

### 3.1. Data Normalization Is Not Display Localization

A pipeline should separate two responsibilities:

```text
Input string + source metadata
  -> validated parsing
  -> typed values and canonical units
  -> processing / join / aggregate
  -> formatted output for users in target locale
```

For instance, store monetary values as `BigDecimal` paired with a currency code, then render as `1.234,50` or `1,234.50` according to viewer context. **Strings formatted for display should never be fed into arithmetic as numbers**; typed values and metadata are the authoritative input for algorithms.

Similarly, dates and times should be stored in well-defined temporal types before formatting for readers. Storing `29/11/2026` purely as text makes comparison, sorting, and time zone resolution difficult. If the information is truly a **business calendar date** (such as birth date or accounting date), `LocalDate` may be the right model; never arbitrarily attach a 00:00 UTC timestamp and alter its meaning.

### 3.2. Scripts and Unicode Encoding

Multilingual text may contain Vietnamese diacritics, Unicode combining characters, or distinct code point sequences that look identical. At ingestion, standardize **character encoding** (typically UTF-8) and comparison normalization rules:

- **NFC** is generally suitable for normalizing Unicode representations while preserving meaningful diacritics.
- **NFKC** collapses compatibility-equivalent characters; apply it only when the business accepts losing stylistic distinctions.
- **Case folding/uppercasing** must have an explicit purpose. Java's `toUpperCase(Locale.ROOT)` works well for many technical keys if confirmed by contract; personal names, prose, and identifiers may have different rules.
- Never strip Vietnamese diacritics to join names: `Hoa` and `Hòa` can be two different names. For display names, prefer joining on stable IDs instead of mutating text to "make them match".

Human-facing collation (`Collator` by locale) differs from stable identifier comparison. Especially in distributed systems, if machines use different collation rules, text-based grouping/joins can behave inconsistently. Technical keys need a single, versioned normalization and comparison rule.

## 4. Context: Same Number, Different Business Meaning

Beyond units and locales, many fields can only be interpreted when you know the **subject, source, time, and calculation rule**:

| Data field | Required context | Consequence when missing |
|---|---|---|
| `price=100` | Per item or per kg; pre-tax or post-tax; currency | Wrong revenue and price-table joins |
| `quantity=10` | Cases, boxes, retail packs, or single units | Wrong inventory when summing across warehouses |
| `status=1` | Code dictionary / workflow version | Confusing `ACTIVE`, `PENDING`, or `DELETED` |
| `score=8` | Scale 0..10 or 0..100; higher is better or worse | Wrong ranking and threshold decisions |
| `temperature=30` | Outdoor, indoor, device surface; °C/°F | Wrong alerts |
| `eventDate=2026-11-29` | UTC date, business region date, or closing date | Wrong window/date partitioning |

Every status code and measurement must link to a **data dictionary** or schema contract. If status `1` changes meaning after a software upgrade, historical records must be decoded under the **version effective when generated**, never silently re-interpreted using the new code table.

### 4.1. Instants, Local Dates, and Time Zones

Distinguish:

- **Instant:** an absolute point on the timeline (e.g. `2026-11-29T02:00:00Z`).
- **OffsetDateTime:** an instant with a UTC offset (e.g. `2026-11-29T09:00:00+07:00`).
- **ZonedDateTime:** an instant with a time zone carrying historical/DST transition rules, e.g. `Asia/Ho_Chi_Minh`.
- **LocalDateTime:** displayed date and time at a location, **insufficient** alone to determine an absolute instant.
- **LocalDate:** calendar date, potentially representing a business day without carrying time-of-day.
- **Duration / Period:** two distinct notions of elapsed time; `Duration` measures exact timeline seconds/nanoseconds, whereas `Period` measures calendar spans such as one month.

For example, `2026-11-29 09:00` in `Asia/Ho_Chi_Minh` corresponds to `2026-11-29T02:00:00Z`. If a source sends an offset/UTC, parse using that offset; if it sends only local wall time, the schema must specify the zone. In regions with daylight saving time (DST), a `LocalDateTime` can **fail to exist or occur twice**; define a rejection/resolution policy instead of assuming every local time is unique.

In **daily revenue totals**, days are usually computed in the agreed business time zone. Two transactions minutes apart in UTC can belong to different calendar days in a given country. In streaming, the timestamp used for **event-time windows** and the ingestion timestamp are separate fields; know which one governs correctness.

### 4.2. Time-Effective Reference Context

An order has `productId`, `quantity`, and `eventTime`, while prices reside in a reference table that changes daily. Joining only on `productId` and taking the current price miscalculates historical revenue. The contract may require an **as-of join**: selecting the price record effective at `eventTime` (based on `validFrom`/`validTo` intervals and rules for gaps/overlaps).

Likewise, exchange rates, packaging conversion factors, region code mappings, and product names can all evolve. In batch, reference data should be pinned to a known version/snapshot; in streaming, specify how late reference updates are handled and which results are recomputed.

## 5. Designing Schemas That Express Meaning

A distance measurement record can carry both raw data and canonical form:

```json
{
  "schemaVersion": 2,
  "measurementId": "evt-1024",
  "source": {
    "rawValue": "1.234,50",
    "unit": "km",
    "locale": "de-DE"
  },
  "normalized": {
    "distanceMeters": "1234500.00",
    "unit": "m"
  },
  "recordedAt": "2026-11-29T02:00:00Z"
}
```

Numeric strings in JSON are used here to preserve exact decimal representation over the wire per system contract; the application parses them into an exact decimal type. JSON numbers may be used if the entire toolchain guarantees zero precision loss. `recordedAt` is the measurement/recording time per contract, not automatically ingestion time.

Key design principles:

1. Name quantities explicitly: `distanceMeters`, `durationMs`, `currencyCode`, `eventTimeUtc`; once a field name specifies a unit, never reuse that name for another unit.
2. Declare types, valid ranges, missing-value constraints, and error rules. `null` (no measurement yet) differs from `0` (measured zero).
3. Supply `locale` whenever input is a format-dependent string; do not attach a locale to numbers/instants already encoded in locale-independent formats unless needed.
4. Define business keys, code catalogs, canonical units, rounding rules, schema versions, and validity scopes.
5. Retain sufficient source lineage to explain or recompute results; route invalid records to a reason-tagged error channel.
6. For continuous data, define event timestamps, late-event policies, output updateability, and reference data lifecycles.

A sound schema spares aggregations from **guessing** which source a record came from or which unit it uses.

## 6. Java: Parse by Locale, Then Normalize Units

The Java 17 example below processes a finite list. It assumes a **verified contract** stating `rawValue` is a decimal string under `localeTag`, `unit` accepts only `m` or `km`, measurements are non-negative, and the canonical target is meters.

```java
import java.math.BigDecimal;
import java.text.DecimalFormat;
import java.text.NumberFormat;
import java.text.ParsePosition;
import java.util.List;
import java.util.Locale;

record RawDistance(
    String id, String rawValue, String unit, String localeTag
) {}

record Distance(
    String id, BigDecimal meters, String sourceUnit, String sourceText
) {}

class DistanceNormalizer {
    static BigDecimal parseDecimal(String text, String localeTag) {
        if (text == null || text.isBlank()) {
            throw new IllegalArgumentException("Missing numeric value");
        }
        if (localeTag == null || localeTag.isBlank()) {
            throw new IllegalArgumentException("Missing source locale");
        }

        Locale locale = Locale.forLanguageTag(localeTag);
        if (locale.getLanguage().isEmpty()) {
            throw new IllegalArgumentException("Invalid locale");
        }
        NumberFormat format = NumberFormat.getNumberInstance(locale);
        if (!(format instanceof DecimalFormat decimalFormat)) {
            throw new IllegalStateException("DecimalFormat unavailable");
        }
        decimalFormat.setParseBigDecimal(true);

        ParsePosition pos = new ParsePosition(0);
        Number parsed = decimalFormat.parse(text, pos);
        if (!(parsed instanceof BigDecimal value)
                || pos.getErrorIndex() >= 0
                || pos.getIndex() != text.length()) {
            throw new IllegalArgumentException("Invalid number: " + text);
        }
        return value;
    }

    static Distance normalize(RawDistance raw) {
        BigDecimal value = parseDecimal(raw.rawValue(), raw.localeTag());
        if (value.signum() < 0) {
            throw new IllegalArgumentException("Distance must be nonnegative");
        }

        BigDecimal factor = switch (raw.unit()) {
            case "m" -> BigDecimal.ONE;
            case "km" -> new BigDecimal("1000");
            default -> throw new IllegalArgumentException(
                "Unsupported distance unit: " + raw.unit());
        };
        return new Distance(
            raw.id(),
            value.multiply(factor),
            raw.unit(),
            raw.rawValue()
        );
    }

    static List<Distance> normalizeAll(List<RawDistance> input) {
        return input.stream().map(DistanceNormalizer::normalize).toList();
    }
}
```

Given two inputs:

```text
RawDistance("A", "1,234.50", "m",  "en-US")
RawDistance("B", "1.234,50", "km", "de-DE")
```

the outputs are `1234.50 m` and `1234500.00 m`. Different display strings are parsed under each source's locale, and different units are converted to the same quantity before summation.

**Example limitations:** `DecimalFormat` and JDK locale definitions can accept grouping patterns looser than a strict source format intends. Checking `ParsePosition` catches trailing unparsed text, yet **does not replace** full input grammar validation (grouping separator placement, permitted characters, decimal scale) per contract. In production CSV/API pipelines, validate against an explicit source schema and dedicated parser rules; never infer locale from string contents. This example throws exceptions directly to expose bad records; production pipelines typically route failed records to a dead-letter/quarantine sink with reason codes.

Once data is **normalized** to the same quantity and unit, aggregate with `BigDecimal`:

```java
import java.math.BigDecimal;
import java.util.List;

class DistanceAggregation {
    static BigDecimal totalMeters(List<Distance> distances) {
        return distances.stream()
            .map(Distance::meters)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
    }
}
```

The sum of the two examples is `1235734.50 m`. If a source has unknown distances, missing values must follow a dedicated policy; **never** silently convert them to `BigDecimal.ZERO`, which distorts statistical meaning.

### 6.1. Parsing and Formatting Are Two Separate Directions

When presenting results, apply the viewer's locale:

```java
import java.math.BigDecimal;
import java.text.NumberFormat;
import java.util.Locale;

class DistancePresenter {
    static String display(BigDecimal meters, Locale viewerLocale) {
        NumberFormat format = NumberFormat.getNumberInstance(viewerLocale);
        format.setMinimumFractionDigits(2);
        format.setMaximumFractionDigits(2);
        return format.format(meters) + " m";
    }
}
```

Rounding to two digits in the snippet above is an **illustrative presentation rule**; internally stored numbers keep calculation precision. When rounding is required for accounting or non-terminating unit conversions, specify `scale` and `RoundingMode` per business rules directly in the contract.

## 7. Java: Resolve Temporal Semantics Before Grouping

When sources send ISO-8601 timestamps with offsets, Java converts them to `Instant`:

```java
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.LocalDate;

class BusinessTime {
    static Instant parseEventTime(String timestampWithOffset) {
        return OffsetDateTime.parse(timestampWithOffset).toInstant();
    }

    static LocalDate businessDate(Instant eventTime, String zoneName) {
        ZoneId zone = ZoneId.of(zoneName);
        return eventTime.atZone(zone).toLocalDate();
    }
}
```

For example, the `Instant` `2026-11-29T02:00:00Z` formats as 09:00 on the same date in `Asia/Ho_Chi_Minh`. When a source provides local wall time without an offset, **never** call `Instant.parse` or blindly append `Z`. Know the source time zone, handle DST gaps/overlaps, and only then construct an `Instant`.

With the Stream API, grouping by business date looks like:

```java
// Where eventTime is Instant and zoneName is defined by the source contract:
// Map<LocalDate, Long> countByBusinessDate = events.stream()
//     .collect(Collectors.groupingBy(
//         event -> BusinessTime.businessDate(event.eventTime(), zoneName),
//         Collectors.counting()
//     ));
```

This models grouping on a **finite collection**. When a source emits events continuously, finalizing daily totals also requires watermarks/late-data policies and window state; `java.util.stream.Stream` does not provide those guarantees built-in.

## 8. Consequences Across Pipeline Stages

| Pipeline stage | Context questions to answer | If ignored |
|---|---|---|
| **Normalize** | Which locale do number/date strings use? Which target unit? | Turns `1,234` into wrong magnitude |
| **Filter** | Which unit and scale does the filter threshold use compared to inputs? | Drops valid records, e.g. `30 °F` vs. `20 °C` threshold |
| **Transform** | Does the formula have a multiplier/offset? Where does rounding occur? | Wrong temperature, rate, or currency conversions |
| **Group** | Are codes/keys normalized consistently? Which time zone defines days? | Splits groups erroneously or merges distinct entities |
| **Join** | Do both sides share IDs, units, and reference versions? | Matches wrong historical prices/codes/states |
| **Aggregate** | Do values share quantity, currency, and effective scope? | Meaningless sums or averages |
| **Batch/streaming** | Did source configurations change over time? Which version does replay use? | Different results when re-running the same data |
| **Distributed** | Do all nodes share locales, reference data, and normalization rules? | Same record produces different outcomes across partitions |

Especially for **join and group**, normalize keys to canonical form **before partitioning data**. If one side has `customerId="abc"` and the other has `"ABC"`, uppercasing only during comparison on some nodes can route them to different partitions. Whether `abc` and `ABC` represent the same ID must be governed by the **identity contract**.

In distributed processing, all nodes must run the same schema version, time rules, mapping tables, and exchange rates. Updating a reference table mid-run without versioning can mix two interpretations inside one batch or window. Aggregate outputs should tag reference versions or effective cutoffs whenever reconciliation depends on them.

## 9. An Enforceable Sample Data Contract

Consider a delivery-distance reporting pipeline receiving measurements from carriers:

| Attribute | Illustrative contract |
|---|---|
| `sourceId` | Originating system identifier, non-empty |
| `measurementId` | Unique ID per source, used to detect redeliveries |
| `rawDistance` | Decimal string, parsed per declared `sourceLocale` |
| `sourceLocale` | Supported BCP 47 tag; never inferred from string content |
| `sourceUnit` | Only `m` or `km` allowed; unsupported units must error |
| `distanceMeters` | Non-negative `BigDecimal`, derived from source number and unit |
| `eventTime` | Timestamp with offset or UTC, normalized to `Instant` |
| `businessZone` | IANA time zone designated by business contract for delivery day |
| `schemaVersion` | Required to apply version-matched parsing and mapping rules |
| Aggregation output | Sum `distanceMeters` by entity key and defined business date |
| Data errors | Quarantine with `sourceId`, ID, failing field, reason; never turn bad numbers into 0 |
| Replay | Reuse compatible reference schemas/rules; avoid double-counting by ID |

A record rejected for an unknown unit should follow an **approved business workflow**: source corrects the record, wait for mapping table update, or exclude from stats and report exclusion counts. Never silently drop the unit and keep summing.

## 10. How to Verify the Model and Processing Logic

A strong test suite crafts inputs with the same magnitude but **different representations**, and inputs with the same representation but **different meanings**.

| Test | Illustrative input | Expected result |
|---|---|---|
| Locale | `1,234.50` en-US and `1.234,50` de-DE | Parse to the same number 1234.50 |
| Ambiguous input | `1,234` with no locale | Reject/require metadata; never guess |
| Compatible units | `1500 m` and `1.5 km` | Normalize to equal values |
| Dimensionality | `2 kg` + `3 m` | Raise invalid-operation error |
| Temperature scale | `0 °C` and `32 °F` | Convert to identical absolute temperature |
| Ratio | `12.5%` with type `percent` | Canonical 0.125 if contract uses [0,1] |
| Time | `09:00+07:00` and `02:00Z` same day | Same `Instant` |
| Business day | Events near UTC midnight in two zones | Date calculated in published `businessZone` |
| Unicode | Precomposed vs. combining character forms | Compare cleanly per chosen normalization |
| Historical price join | Same SKU, daily price changes | Select price effective at event timestamp |
| Replay | Re-run same source with same schema/reference versions | Stable results, no double-counting |
| Invalid data | Trailing characters, unknown unit, missing locale | Detect errors, log reasons, measure error rates |

Verify **boundary conditions** too (end of day, start of window, very large numbers, high decimal precision, combining Unicode sequences). Whenever upgrading parsing libraries or JDK versions, re-run locale tests because CLDR locale data and formatting behaviors can shift across environments.

### Self-Check Questions

1. Why can `1500` and `1.5` represent the exact same distance, yet adding those two numbers directly is wrong?
2. Which fields must a contract declare to parse `1.234,50` accurately into a `BigDecimal`?
3. Why is `100 USD + 100 VND` meaningless without specifying a target currency and exchange rate?
4. When should a business date field use `Instant` versus `LocalDate`?
5. Why is joining a price table on `productId` alone insufficient if prices change over time?
6. Should you strip Vietnamese diacritics or uppercase all customer names to "fix" join mismatches? When is key normalization permitted?
7. If two workers on separate machines interpret locales or exchange rates differently, how can aggregated results fail?

**Core principle:** process numbers only after knowing **what they measure**, **in what unit**, **under which formatting convention**, and **in which effective context**. Only when the model specifies these explicitly can a pipeline filter, convert, join, and aggregate consistently while remaining reproducible and explainable.
