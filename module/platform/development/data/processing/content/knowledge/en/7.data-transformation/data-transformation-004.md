# Combining Fields to Create Derived Attributes

## 1. What Is a Derived Attribute and Why Combine Fields?

In a **DATA_PROCESSING** pipeline, input data often contains individual fields, while filtering, joining, grouping, or aggregation steps need a value **computed from multiple fields**. That value is called a **derived attribute**.

For example, an order record has `quantity`, `unitPrice`, `discount`, and `shippingFee`. Revenue calculation must combine them into `payableAmount`. Another record with `countryCode` and `city` can produce a region key for grouping. `givenName` and `familyName` can produce `displayName`, though the formatting rule must match the language and must not be assumed to establish identity.

**Combining fields** can involve string concatenation, arithmetic formulas, building a multi-part key object, conditional mapping, or combining data after a join. Not every combined result is a single string.

Examples:

| Source Fields | Derived Attribute | Illustrative Rule | Purpose |
| --- | --- | --- | --- |
| `familyName`, `givenName` | `displayName` | Concatenate in declared order and handle empty fields | Display, report export |
| `countryCode`, `city` | `regionKey` | Build a structured two-part key | Group/join by region |
| `unitPrice`, `quantity`, `discount`, `shippingFee` | `payableAmount` | `unitPrice × quantity − discount + shippingFee` | Monetary aggregation |
| `eventTime`, `businessTimezone` | `businessDate` | Convert to business time zone then extract date | Daily reporting |
| `customerType`, `payableAmount` | `segment` | Apply versioned segmentation rule | Filtering and analytics |
| `orderId`, `lineNumber` | `orderLineKey` | Create unambiguous composite key | Deduplication, upsert |

This lesson focuses on **how to design and implement field combination** with Java Collections and the Stream API, while examining results across batch, streaming, and distributed processing. Syntactically valid calculations can still produce wrong metrics if units, transaction boundaries, missing values, or rule versions are overlooked.

### 1.1. Learning Objectives

After this lesson, learners will be able to:

1. Identify input fields, formulas, and output data types for a derived attribute.
2. Combine strings and construct multi-part keys without introducing ambiguity or losing meaning.
3. Compute derived monetary values accurately with `BigDecimal`, controlling rounding and units.
4. Derive attributes based on time, conditions, and versioned reference data.
5. Write a Java `map` function from source records to new records, then `filter`, `groupingBy`, and aggregate on derived attributes.
6. Test edge cases, deduplication, late-arriving data, and reproducibility when formulas evolve.

## 2. Define a Contract for Every Derived Attribute

Do not start with string concatenation or addition. First write down the **output contract**: which inputs are used, which rules apply, how errors are handled, and how correctness is proved.

| Contract Component | What to Specify | Example |
| --- | --- | --- |
| Input list | Which fields, names, and schema version | `quantity`, `unitPrice`, `discount`, `shippingFee` |
| Value domain | Nulls, negatives, bounds, Unicode, time zone, currency | `quantity > 0`, non-negative money |
| Calculation rule | Expression, operation order, data scope | Shipping fee applied **once per order** |
| Output type | String, number, date, enum, or structured record | `BigDecimal`, `RegionKey`, `YearMonth` |
| Units and precision | Currency, decimal places, time unit | USD with 2 decimal places |
| Error policy | Reject, quarantine, leave blank, or use a valid fallback | Do not treat `null` discount as 0 unless confirmed |
| Stability | Depends on current time, locale, or external mutable data? | Pin reporting time zone and normalization policy |
| Lineage | Retain raw values and formula version? | `transformationVersion = 1` |

A good derived attribute must be **determinable from its contract**. The same input record and the same rule version should produce the same output, even when re-executed on a different node.

### 2.1. Distinguishing Three Transformation Layers

- **Normalization**: converts a field to a consistent representation, such as normalizing currency codes or Unicode NFC.
- **Derivation**: combines one or more fields into a new value, such as `lineSubtotal = quantity × unitPrice`.
- **Enrichment**: joins against exchange-rate tables, customer profiles, or product catalogs to add data before deriving results.

These three layers may run in sequence. In particular, if `customerId` has different representations across two sources, normalize keys on both sides **before** joining; if exchange rates depend on the transaction date, specify which effective timestamp selects the rate record.

~~~mermaid
flowchart LR
    A["Source record"] --> B["Parse + schema check"]
    B --> C["Normalize inputs"]
    C --> D["Derive attributes"]
    D --> E["Validate results"]
    E -->|Valid| F["Filter / join / group / aggregate"]
    E -->|Error| G["Quarantine + metrics"]
    F --> H["Sink + reconciliation"]
~~~

## 3. Combining Multiple Text Fields

String concatenation works for **display names**, **report labels**, or **formatted addresses**. However, concatenating strings is not enough to define a **business identifier**.

### 3.1. Creating a Display Name with Explicit Rules

For example, if a contract specifies Vietnamese names ordered as `familyName` followed by `givenName`, the display name can be built as follows:

~~~java
import java.text.Normalizer;
import java.util.Objects;

public class DisplayNameExample {
    static String requiredPart(String value, String field) {
        Objects.requireNonNull(value, field + " must not be null");
        String cleaned = Normalizer.normalize(
                value.strip(), Normalizer.Form.NFC);
        if (cleaned.isBlank()) {
            throw new IllegalArgumentException("Empty " + field);
        }
        return cleaned;
    }

    static String displayName(String familyName, String givenName) {
        return requiredPart(familyName, "familyName")
                + " " + requiredPart(givenName, "givenName");
    }

    public static void main(String[] args) {
        System.out.println(displayName("Nguyễn", "An")); // Nguyễn An
    }
}
~~~

This example's policy requires **both fields**, strips leading/trailing whitespace via `strip()`, normalizes to NFC, and joins with a space. That is an illustrative rule; if inputs allow missing first or last names, declare a separate policy rather than silently printing `null` or generating blank names.

Notes:

- Do not mechanically apply `firstName + " " + lastName` when data spans multiple naming conventions.
- `strip()` does not remove every whitespace-like character, especially certain non-breaking spaces; if full whitespace normalization is needed, define an explicit rule.
- NFC preserves Vietnamese diacritics semantically. Do not strip diacritics when generating `displayName` just to simplify search.
- Display name is **not a unique key**: multiple people can share a name, and a person can change names over time.
- Retain source fields so display names can be regenerated if display policies change.

### 3.2. Combining Addresses and Handling Optional Parts

With `street`, `ward`, `city`, and `country`, `street + ", " + ward + ", " + city` can produce `"null, ..."` or `", , ..."` when a field is absent.

If the contract permits certain optional fields to be missing, stream over a source that accepts `null` elements and filter out absent parts before joining. `List.of(...)` is unsuitable here because it rejects `null` elements:

~~~java
import java.util.Arrays;
import java.util.Objects;
import java.util.stream.Collectors;

static String displayAddress(
        String street, String ward, String city, String country) {
    return Arrays.stream(new String[]{street, ward, city, country})
        .filter(Objects::nonNull)
        .map(String::strip)
        .filter(s -> !s.isEmpty())
        .collect(Collectors.joining(", "));
}
~~~

For **shipping addresses**, omitting a required component like `country` can create an invalid address. Therefore, skip optional parts only when the contract permits, and validate required fields before combining. A formatted display address remains presentation data; exact geolocation steps need structured models.

## 4. Building Composite Keys for Joins, Grouping, and Deduplication

When multiple fields jointly identify an entity or group, prefer a **structured key** over simple string concatenation.

Examples:

- An order line is identified by **(`orderId`, `lineNumber`)**.
- A regional aggregation group is identified by **(`countryCode`, `city`)**.
- A monthly revenue report is identified by **(`yearMonth`, `region`, `currency`)**.

### 4.1. Why Is Direct Concatenation Dangerous?

If you use `country + city`:

- `("VN", "HANOI")` becomes `"VNHANOI"`.
- `("VNH", "ANOI")` also becomes `"VNHANOI"`.

If you use a `"|"` separator and a field can contain that character, the key remains ambiguous. If a key genuinely must be serialized as a string for APIs or partitioning, define an **unambiguous encoding** such as length prefixing or explicit escaping. Never rely on an object's `toString()` output.

### 4.2. Using Records as Keys in Java

~~~java
import java.util.Map;
import java.util.stream.Collectors;
import java.util.List;

record RegionKey(String countryCode, String city) {}
record OrderRow(String orderId, RegionKey region) {}

List<OrderRow> rows = List.of(
    new OrderRow("o-1", new RegionKey("VN", "Hà Nội")),
    new OrderRow("o-2", new RegionKey("VN", "Hà Nội")),
    new OrderRow("o-3", new RegionKey("VN", "Huế"))
);

Map<RegionKey, Long> countByRegion = rows.stream()
    .collect(Collectors.groupingBy(
        OrderRow::region, Collectors.counting()
    ));
// RegionKey("VN", "Hà Nội") -> 2, RegionKey("VN", "Huế") -> 1
~~~

A `record` provides `equals()` and `hashCode()` based on its components, making it suitable for `Map` and `groupingBy` when component fields have clear equality semantics. Still, `RegionKey("vn", "Hà Nội")` and `RegionKey("VN", "Hà Nội")` remain distinct; normalize each component **before creating the key**.

Additionally, place names can be renamed or duplicated across regions. When authoritative geographic codes exist, use those codes as keys rather than relying solely on city names.

### 4.3. Composite Keys and Update Semantics

If an order can alter `lineNumber` or reassign `customerId`, distinguish which key is the **durable identifier** and which attributes are **mutable data**. Do not include frequently changing fields in an idempotency key if changing them would create spurious new entities.

For sensitive data, avoid embedding emails, phone numbers, or personal details directly into partition keys, logs, or file names without justification and proper safeguards.

## 5. Deriving Numeric Values: Money, Quantities, Ratios

Combining numeric fields requires specifying **units**, **application order**, **precision**, **valid bounds**, and **the scope of each charge**.

Suppose **each record represents a single-item order**, shipping fee and discount are **order-level totals**, tax is excluded, and only **USD** with 2 decimal places is supported.

The formulas are:

\[
\operatorname{subtotal} = \operatorname{unitPrice} \times \operatorname{quantity}
\]

\[
\operatorname{payableAmount}
= \operatorname{subtotal} - \operatorname{discount} + \operatorname{shippingFee}
\]

Example: `unitPrice = 19.90 USD`, `quantity = 2`, `discount = 4.80 USD`, `shippingFee = 2.50 USD` yields `payableAmount = 37.50 USD`.

If the input contains **multiple lines per order**, the shipping fee belongs to the order level; adding it to every line **counts shipping multiple times**. Instead, aggregate lines at the order level first, then add shipping once per order—or allocate the fee using an explicit contract if line-level output is required.

### 5.1. Why Use BigDecimal?

Binary floating-point types like `float` or `double` cannot accurately represent all decimal fractions; they work well for many scientific calculations but easily introduce rounding discrepancies in monetary arithmetic.

~~~java
import java.math.BigDecimal;

BigDecimal price = new BigDecimal("19.90");
BigDecimal quantity = BigDecimal.valueOf(2);
BigDecimal subtotal = price.multiply(quantity); // 39.80
~~~

To construct `BigDecimal` from decimal data in JSON or CSV, parse exact strings or parser-supported decimal types. Avoid `new BigDecimal(0.1)` when exact decimal `0.1` is intended; use `new BigDecimal("0.1")`.

`BigDecimal.equals()` checks **scale**: `new BigDecimal("1.0")` and `new BigDecimal("1.00")` return `equals() == false`, even though `compareTo() == 0`. When comparing **monetary values**, use `compareTo()` or normalize scale per contract. Take special care if `BigDecimal` is ever used as a `HashMap` key.

### 5.2. Rounding Policies

No single rounding mode fits all scenarios. Explicitly specify:

- Currency and allowed decimal scale.
- Rounding point: per line, per tax component, per invoice, or final total.
- Rounding mode such as `HALF_UP`, `HALF_EVEN`, or `UNNECESSARY`.
- Handling of refunds, negative amounts, discount codes, and shipping fees.

The code below uses `RoundingMode.UNNECESSARY` to **reject** inputs violating the 2-decimal-place contract rather than silently rounding and hiding errors. In multi-currency systems, scale rules should vary by currency rather than hardcoding 2.

## 6. Complete Java Example: Multiple Fields into OrderDerived

The following example uses **Java 17+** and the one-record-per-order model described above. Inputs contain buyer info, region, timestamp, and monetary amounts; derived outputs include display name, region key, UTC month, subtotal, and payable amount.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.text.Normalizer;
import java.time.Instant;
import java.time.YearMonth;
import java.time.ZoneOffset;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.stream.Collectors;

public class DerivedOrderExample {

    record OrderRow(
            String orderId,
            String customerId,
            String familyName,
            String givenName,
            String countryCode,
            String city,
            int quantity,
            BigDecimal unitPrice,
            BigDecimal discount,
            BigDecimal shippingFee,
            String currency,
            Instant orderedAt) {}

    record RegionKey(String countryCode, String city) {}

    record MonthRegionCurrency(
            YearMonth monthUtc, RegionKey region, String currency) {}

    record DerivedOrder(
            String orderId,
            String customerId,
            String displayName,
            RegionKey region,
            YearMonth monthUtc,
            BigDecimal subtotal,
            BigDecimal payableAmount,
            String currency) {}

    static String requiredText(String raw, String field) {
        Objects.requireNonNull(raw, field + " must not be null");
        String value = Normalizer.normalize(
            raw.strip(), Normalizer.Form.NFC);
        if (value.isEmpty()) {
            throw new IllegalArgumentException("Empty " + field);
        }
        return value;
    }

    static BigDecimal money(BigDecimal value, String field) {
        Objects.requireNonNull(value, field + " must not be null");
        if (value.signum() < 0) {
            throw new IllegalArgumentException("Negative " + field);
        }
        // Example contract: USD amounts have at most 2 decimal places.
        return value.setScale(2, RoundingMode.UNNECESSARY);
    }

    static DerivedOrder derive(OrderRow row) {
        Objects.requireNonNull(row, "row");
        String orderId = requiredText(row.orderId(), "orderId");
        String customerId = requiredText(row.customerId(), "customerId");
        String country = requiredText(row.countryCode(), "countryCode");
        String city = requiredText(row.city(), "city");
        String currency = requiredText(row.currency(), "currency");

        // Example accepts exact USD; do not sum across currencies.
        if (!"USD".equals(currency)) {
            throw new IllegalArgumentException("Expected USD");
        }
        if (!country.matches("[A-Z]{2}")) {
            throw new IllegalArgumentException("Invalid countryCode");
        }
        if (row.quantity() <= 0) {
            throw new IllegalArgumentException("Invalid quantity");
        }

        BigDecimal unitPrice = money(row.unitPrice(), "unitPrice");
        BigDecimal discount = money(row.discount(), "discount");
        BigDecimal shippingFee = money(row.shippingFee(), "shippingFee");

        BigDecimal subtotal =
            unitPrice.multiply(BigDecimal.valueOf(row.quantity()));
        if (discount.compareTo(subtotal) > 0) {
            throw new IllegalArgumentException("Discount exceeds subtotal");
        }
        BigDecimal payable = subtotal.subtract(discount).add(shippingFee);

        Instant orderedAt = Objects.requireNonNull(
            row.orderedAt(), "orderedAt");
        YearMonth monthUtc =
            YearMonth.from(orderedAt.atZone(ZoneOffset.UTC));

        String displayName =
            requiredText(row.familyName(), "familyName") + " "
            + requiredText(row.givenName(), "givenName");

        return new DerivedOrder(
            orderId, customerId, displayName,
            new RegionKey(country, city),
            monthUtc, subtotal, payable, currency
        );
    }

    static Map<MonthRegionCurrency, BigDecimal> revenue(
            List<OrderRow> rows) {
        return rows.stream()
            .map(DerivedOrderExample::derive)
            .collect(Collectors.groupingBy(
                d -> new MonthRegionCurrency(
                    d.monthUtc(), d.region(), d.currency()),
                Collectors.reducing(
                    BigDecimal.ZERO,
                    DerivedOrder::payableAmount,
                    BigDecimal::add
                )
            ));
    }

    public static void main(String[] args) {
        List<OrderRow> rows = List.of(
            new OrderRow(
                "o-1", "c-1", "Nguyễn", "An", "VN", "Hà Nội", 2,
                new BigDecimal("19.90"), new BigDecimal("4.80"),
                new BigDecimal("2.50"), "USD",
                Instant.parse("2026-11-25T09:00:00Z")
            ),
            new OrderRow(
                "o-2", "c-2", "Trần", "Bình", "VN", "Hà Nội", 3,
                new BigDecimal("5.00"), new BigDecimal("0.00"),
                new BigDecimal("1.00"), "USD",
                Instant.parse("2026-11-26T09:00:00Z")
            )
        );

        DerivedOrder first = derive(rows.get(0));
        System.out.println(first.displayName());  // Nguyễn An
        System.out.println(first.subtotal());     // 39.80
        System.out.println(first.payableAmount()); // 37.50

        System.out.println(revenue(rows));
        // Single key (2026-11, VN/Hà Nội, USD) totals 53.50.
    }
}
~~~

In the code:

1. **`OrderRow`** represents only the raw input; **`DerivedOrder`** represents computed and validated values.
2. **`requiredText`** implements this example's string-handling policy; production identifiers should normalize Unicode/whitespace only when the source contract permits.
3. **`money`** rejects negatives, nulls, and values with more than 2 decimal places requiring rounding. `discount <= subtotal` ensures line totals do not turn negative.
4. **`YearMonth`** is derived from `Instant` in UTC; reports keyed by business time zone must use the declared time zone instead of UTC.
5. **`RegionKey`** is a structured key; `MonthRegionCurrency` combines time, region, and currency for grouping.
6. **`Stream.map`** applies derivation to each record; **`groupingBy`** and **`reducing`** aggregate over normalized values.
7. The result **37.50 + 16.00 = 53.50 USD** reconciles directly against the example data.

The code uses a `Map` whose key iteration order is not guaranteed. Never treat map print order as a report sorting guarantee.

### 6.1. A `map` Function Should Return an Explicit Value

Prefer **pure functions** for derivation: do not mutate input objects, use mutable global variables, or read the system clock unless explicitly specified.

~~~java
List<DerivedOrder> derived = rows.stream()
    .map(DerivedOrderExample::derive)
    .toList();
~~~

Java 16+'s `toList()` returns an unmodifiable list. Even so, materializing all results with `toList()` can exhaust RAM on large inputs; in practice, process in chunks, use cursors, or stream to bounded state and sinks.

## 7. Conditional and Time-Based Derivations

Combining fields is not always direct arithmetic. An attribute like `riskSegment` may depend on **multiple conditions**.

Illustrative policy example:

~~~java
static String segment(BigDecimal payableAmount, String currency) {
    if (!"USD".equals(currency)) {
        throw new IllegalArgumentException("Unsupported currency");
    }
    return payableAmount.compareTo(new BigDecimal("100.00")) >= 0
        ? "HIGH_VALUE"
        : "STANDARD";
}
~~~

This rule assumes USD amounts and a 100.00 USD threshold. With multi-currency inputs, comparing 100 USD directly to 100 JPY is wrong; applying a common threshold requires an exchange rate with an effective timestamp and rounding rules.

Segmentation rules often change with business operations. Therefore, store the **rule version** and effective timestamps, especially when derived values serve as partition keys, report groups, or transaction predicates.

### 7.1. Business Date Is Not Necessarily the UTC Date

From an `Instant` and a time zone, you can derive `businessDate`:

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

static LocalDate businessDate(Instant eventTime, ZoneId zone) {
    return eventTime.atZone(zone).toLocalDate();
}

Instant event = Instant.parse("2026-11-30T17:30:00Z");
System.out.println(businessDate(
    event, ZoneId.of("Asia/Ho_Chi_Minh")
)); // 2026-12-01
~~~

The same `Instant` can fall on **two different days or months** depending on UTC versus the business time zone. Never take a UTC month and label it as the local month. Store the original `eventTime` as an unambiguous timestamp and apply the business time zone during derivation.

In **streaming windows**, the date derived from `eventTime` differs from the ingestion date `ingestTime`. Calling `LocalDate.now()` inside `map` can place a replayed record into a different day than the previous run.

### 7.2. Deriving Attributes from Joined Data

For example, computing `grossAmountLocal = amount × exchangeRate` requires an exchange-rate record carrying **currency pair**, **effective date/time**, **source**, and **rounding rule**. Joining against a changing rate table causes historical data to produce different answers on rerun.

Two choices must be documented clearly:

- **As-of join**: pick the exchange rate effective at the transaction timestamp.
- **Current lookup**: use the latest rate as required by business logic, accepting that reruns change results.

When reproducible historical reports are needed, prefer storing the `exchangeRateId` or rate snapshot version used, alongside the formula, for reconciliation.

## 8. Transformation Ordering in the Pipeline

Operation order can determine the outcome. An order-processing pipeline must decide where derivation sits relative to filtering, deduplication, joining, grouping, and aggregation.

~~~mermaid
flowchart TD
    A["Source: file / DB / collection / event"] --> B["Parse + schema version"]
    B --> C["Validate + normalize"]
    C --> D["Dedup by orderId / eventId"]
    D --> E["Map to DerivedOrder"]
    E --> F["Filter by attributes"]
    F --> G["Join / group / aggregate"]
    G --> H["Sink + reconciliation"]
    C --> X["Contract-invalid records"]
    E --> X
    X --> Y["Quarantine / DLQ / metrics"]
~~~

If you compute `payableAmount` and then filter `payableAmount > 0`, ensure negative or null inputs are not silently dropped by `filter` before being recorded in error metrics.

### 8.1. Watch Field Scope Carefully

Suppose order `o-1` has two line items and `shippingFee = 2.50` in the **header**:

| Line | Quantity | Unit Price | Header Shipping Fee |
| --- | ---: | ---: | ---: |
| 1 | 2 | 10.00 | 2.50 |
| 2 | 1 | 5.00 | 2.50 |

If you join the header onto each line and calculate `quantity × unitPrice + shippingFee` per line, the sum is `20.00 + 2.50 + 5.00 + 2.50 = 30.00`, whereas **the correct total when shipping is charged once is 27.50**.

Solution: sum line amounts at the line level `(20.00 + 5.00)`, then add `2.50` shipping at the **order level**, or allocate shipping per an explicit contract if line-level output is required.

Similarly, a `discount` might apply per line, per order, or per cart. Without establishing scope, you cannot pick a valid formula.

### 8.2. Watch Out When Joins Multiply Records

A transaction record joined against a catalog table with duplicate keys can be **multiplied**. Subsequent summation of `payableAmount` inflates totals even when per-record derivation logic is completely correct.

Before using enrichment data, verify expected cardinality (`1:1`, `n:1`, `1:n`), effective time ranges, and tie-breaking for multiple matches. Track row counts and monetary sums before and after joins to catch discrepancies.

## 9. Designing for Batch, Streaming, and Distributed Systems

### 9.1. Batch and Backfills

Batch jobs typically read a bounded dataset. When adding a new derived attribute:

- **Backfills** must use the same schema and rule version as reporting targets.
- **Rerun outputs** must reconcile by key, record count, and monetary totals.
- **Raw fields** should be retained per data policy so values can be recomputed when logic changes.
- **Result writes** require staging/transactions or idempotent upserts so retries do not create duplicates.
- **Formula changes** such as moving shipping or tax between order level and line level must be treated as business changes and tested against historical data.

Materializing `payableAmount` speeds up queries but risks becoming **stale** when inputs change. If `quantity` or `discount` is amended, dependent derived attributes and aggregates must be recomputed.

### 9.2. Streaming, Event Ordering, and State

Event streams may emit multiple changes for the same order, deliver at-least-once, or send late events. When `payableAmount` depends on final state, clarify:

- **Are events snapshots or deltas?** Snapshots carry full order state; deltas carry only changes. You cannot apply one formula while ignoring that distinction.
- **Is there version ordering?** If update v3 arrives before v2, updating state by arrival order can overwrite newer values with older ones.
- **How is deduplication done?** Replayed events with the same `eventId` must be idempotent; genuine amendments must apply exactly once.
- **Does the attribute depend on multiple events?** Hold state until all inputs arrive or emit provisional results per policy.
- **Has the window closed?** Late events may require corrections/retractions rather than simple addition.
- **Does derivation change the partition key?** If a derived key becomes the partition key, rule changes require a repartitioning and state-migration plan.

For example, if a stream emits **`OrderCreated`** followed by **`DiscountApplied`**, the order total should not default discount to 0 as a permanent result unless provisional-state policies specify it. A state table keyed by `orderId` can wait and update `payableAmount`, while the sink supports replacing old aggregate rows.

### 9.3. Parallel Streams and Transformation Purity

`derive(row)` should not increment global counters, mutate shared `Map`s, or call external services with side effects. This makes reordering, parallel execution, and replays safe.

With `parallelStream()`, transformations and collectors must be safe for parallel execution; immutable `BigDecimal` values and `Collectors.groupingBy(..., reducing(...))` are semantically sound, though actual speed depends on dataset size, group count, and combiner cost. Never assume `parallelStream()` is faster.

In distributed pipelines, deploy **the same formula version** across all nodes computing the same output. If node A runs formula v1 and node B runs v2, merging results produces inconsistent aggregates.

### 9.4. Backpressure and Resource Bounds

Not every combination requires long-lived state; computing `lineSubtotal` on one row is a local `map`. However, correlating multiple events by `orderId` or joining with reference data may require buffers, state, or caches.

Place bounds on input string sizes, pending incomplete records, wait timeouts, batch sizes, key counts in state, and retry counts. Monitor `processing_lag`, `transformation_latency`, `state_size`, and `quarantine_count` to detect bottlenecks.

## 10. Managing Changes and Lineage of Derived Attributes

Once an attribute is consumed downstream, it becomes a **new data contract**, no longer just a local variable in Java.

For example, rule v1:

\[
payable = unitPrice \times quantity - discount + shippingFee
\]

Rule v2 adds tax:

\[
payable = unitPrice \times quantity - discount + shippingFee + tax
\]

Both formulas share the name `payable` but have different semantics. Mixing v1 and v2 in the same report without annotation causes hard-to-trace discrepancies. You can:

1. Publish the formula name/version and effective date.
2. Record data sources, schema versions, raw fields, and tax/exchange rates applied.
3. Recompute historical data under the chosen policy or retain old figures with clear labels.
4. Audit consumers reading `payable` to determine whether to upgrade them or support both versions.
5. Prepare a rollback plan and before/after reconciliation.

For persisted derived attributes, distinguish:

- **Compute on read**: avoids maintaining derived columns, but costs CPU and can yield different values if rules change.
- **Compute on write**: fast reads and consistent as of write time, but needs update mechanisms when source fields change.
- **Materialized view**: can refresh automatically when the platform supports it, but requires understanding staleness, consistency, and late-data handling.

Some derivation rules require **immutable parameters** such as time zone, price-table version, or `businessRuleVersion`. Never rely implicitly on `Locale.getDefault()`, the system clock, or "latest" reference data when exact reproducibility of historical results is required.

## 11. Test and Reconciliation Matrix

Tests must verify **both the formula and the data scope**. For the example code in Section 6:

| Case | Expected Result |
| --- | --- |
| `19.90 × 2 − 4.80 + 2.50` | `37.50 USD` |
| `5.00 × 3 − 0.00 + 1.00` | `16.00 USD` |
| Two orders in same month, region, USD | Total `53.50 USD`, single group key |
| `quantity = 0` or negative | Rejected per example contract |
| `unitPrice = null` | Rejected, not silently replaced with 0 |
| `discount > subtotal` | Rejected to prevent negative item subtotal |
| `unitPrice = 1.001` | Rejected under 2-decimal-place rule; not silently rounded |
| `currency = EUR` | Rejected since example supports USD only |
| `countryCode` not 2 uppercase ASCII letters | Rejected per country-code constraint |
| Two records with same `orderId` from retry | Deduplicated before aggregation; not double-counted |
| Two line items in one order with header shipping fee | Shipping added once if contract specifies order-level fee |
| Blank `familyName` or `givenName` | Rejected per example `displayName` contract |
| Timestamp crossing UTC vs. local day boundary | Business date/month follows defined time zone |
| Reference join matches two rows | Report cardinality error or resolve per rule without doubling totals |
| Discount amended after initial calculation | Derived field and aggregate recomputed or updated via correction |
| Rerun same input with same formula version | Derived and aggregated outputs remain unchanged |

### 11.1. Useful Invariants

Under a contract disallowing discounts exceeding subtotal and negative money inputs:

\[
0 \leq discount \leq subtotal
\]

\[
payableAmount \geq 0
\]

Furthermore, if all orders share the same currency and appear exactly once in the aggregated dataset, you can reconcile:

\[
\sum payableAmount
= \sum subtotal - \sum discount + \sum shippingFee
\]

The condition **exactly once and at the same order scope** is crucial. If the dataset includes retries or each line item carries the header shipping fee, that equation can hold over the raw rows while disagreeing with actual collectible revenue.

### 11.2. Operational Observability Metrics

Track:

- `records_in`, `records_derived`, `records_invalid`, `records_quarantined`.
- `missing_field_count`, `currency_mismatch_count`, `invalid_amount_count`.
- `duplicate_order_count`, `join_multiple_matches_count`.
- `sum_subtotal`, `sum_discount`, `sum_shipping`, `sum_payable` by currency.
- `group_key_count`, `state_size`, `late_event_count`, `retry_count`, `processing_lag`.
- `transformationVersion`, schema version, and result distribution by version.

Counters must have clear definitions so records are not counted multiple times across retries. Mark a batch or checkpoint complete only once reconciliation and error thresholds satisfy system rules.

## 12. Practice Exercise: Deriving Attributes from Shipping Data

A delivery system receives input:

~~~json
{
  "orderId": "O-102",
  "customerId": "C-08",
  "givenName": "Lan",
  "familyName": "Trần",
  "provinceCode": "79",
  "districtCode": "001",
  "orderedAt": "2026-11-30T17:30:00Z",
  "currency": "USD",
  "unitPrice": "12.50",
  "quantity": 3,
  "discount": "2.50",
  "shippingFee": "1.50"
}
~~~

Requirements:

- `displayName` from family and given names per Vietnamese convention.
- `deliveryRegionKey` combining `provinceCode` and `districtCode`, used as a grouping key.
- `businessDate` in `Asia/Ho_Chi_Minh`.
- `subtotal` and `payableAmount` using `BigDecimal`, before tax.
- `highValue` with an assumed business threshold of `40.00 USD`.

**Reference answers:**

- `displayName = "Trần Lan"`.
- `deliveryRegionKey = ("79", "001")`. Keep `districtCode` as a string to preserve leading zeros.
- `businessDate = 2026-12-01`.
- `subtotal = 12.50 × 3 = 37.50 USD`.
- `payableAmount = 37.50 − 2.50 + 1.50 = 36.50 USD`.
- `highValue = false` under the `>= 40.00 USD` threshold.

Extend the scenario: in v2, shipping fees move from a single order-level charge to multiple service-type charges, and some orders receive discount adjustments after the initial event was emitted. Identify what schema, formula, replay mechanism, and reconciliation changes are needed to avoid miscalculating money.

**Implementation hints:**

1. Read and validate source fields, retaining raw values and schema version.
2. Normalize each geographic code without dropping leading zeros; create `record DeliveryRegionKey(String province, String district)`.
3. Convert timestamps to `ZoneId.of("Asia/Ho_Chi_Minh")` before deriving `businessDate`.
4. Write a pure `derive` function using `BigDecimal` and report errors with the corresponding `orderId`/field.
5. Ensure each `orderId` and status version is handled per policy before grouping/aggregating.
6. Write tests for nulls, other currencies, invalid region codes, order-level vs. line-level fees, duplicate data, and late-arriving events.

## 13. Checklist Before Putting Field Combination into Production

- Source fields, data types, units, required fields, and schema version are defined.
- Derivation formula explicitly states **record grain** (line item, order, customer, time window).
- Policies exist for missing data, invalid values, nulls, and Unicode/whitespace in strings.
- Composite keys are explicitly structured without ambiguous string concatenation; collisions checked.
- Currency, scale, rounding, time zone, and parameter effective timestamps are published.
- Normalize, derive, dedup, join, group, and aggregate steps are ordered verifiably.
- Tested for side effects, retries, replays, late data, and post-derivation updates.
- Formula versioning, backfill/migration, and rollback mechanisms exist when derived data is persisted.
- Monetary totals, group counts, row counts, errors, and lineage are reconciled for investigation.

**Conclusion:** Combining fields to create derived attributes is a crucial step between data normalization and filtering, joining, grouping, and aggregation in DATA_PROCESSING. Its quality rests on **the data contract, calculation scope, type precision, structured keys, and reproducibility**. When transformation functions validate inputs, use explicit formulas, and verify outputs, the same rules can be used safely across Java Collections, the Stream API, batch, and streaming.
