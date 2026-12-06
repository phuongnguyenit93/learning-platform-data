# Currencies, Units of Measurement, and Values Requiring Custom Converters

## 1. Why Must "Typed" Business Data Be Represented Intentionally?

When storing a string or integer in MongoDB, Redis, Cassandra, or Neo4j, a Java application can often use driver-supported types directly. Yet many business values are **more than bare numbers**:

- `19.95 USD` is a **monetary amount**, carrying a currency, precision rules, and rounding policies.
- `2.5 kg` is a **measurement quantity**, carrying a dimension and a unit; it cannot be added directly to `2.5 m`.
- `0.075` might be a **7.5% rate** or another coefficient; its meaning must be defined by the domain model.
- An ID, timestamp, coordinate, or status may carry special validation and formatting rules.

If an adapter simply stores `double`, `String`, or `Map<String, Object>` without capturing semantics, data can easily be rounded incorrectly, lose units, convert inconsistently, or become unqueryable after a driver change.

This lesson belongs to the **Data Representation** chapter of the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module. It focuses on how Java applications build **value objects** for money and measurement units, then convert them safely to the document, key–value, wide-column, and graph models of MongoDB, Redis, Cassandra, and Neo4j.

Learning objectives for this lesson:

1. Explain why `BigDecimal`, `long`, `Currency`, units of measurement, and rounding rules must be chosen deliberately.
2. Build value objects that enforce business invariants instead of passing raw numbers across layers.
3. Distinguish **representation conversion** (codec/mapper) from **business conversion** (currency exchange, unit conversion, pricing).
4. Design corresponding representations for BSON/Decimal128, Redis JSON or strings, CQL `decimal`, and Neo4j properties.
5. Test bidirectional conversion, schema versioning, precision limits, and legacy data.

## 2. Common Pitfalls When Representing Money or Measurement Units

### 2.1. Binary Floating-Point Error

`double` and `float` use binary floating-point representation, so many decimal fractions cannot be represented with exact precision:

```java
double total = 0.1 + 0.2;
System.out.println(total); // Typically prints 0.30000000000000004
```

The issue goes beyond display formatting: when calculating prices, discounts, taxes, or comparing floating-point values, rounding errors can alter the final result.

In Java, construct `BigDecimal` from **decimal strings** or integers:

```java
BigDecimal good = new BigDecimal("0.10");
BigDecimal alsoGood = BigDecimal.valueOf(10, 2); // 0.10

BigDecimal avoid = new BigDecimal(0.1); // Carries binary error from double
```

`BigDecimal` stores a decimal number with an unscaled value and a scale; it enables exact decimal arithmetic within its usage limits, yet **it does not automatically choose** the rounding policy or fractional digits permitted by the business.

### 2.2. Monetary Amounts Without a Currency Code

The value `1500` could mean 1,500 VND, 1,500 JPY, 15.00 USD if stored in cents, or 1,500 "internal points." Without metadata, readers cannot reliably recover its meaning.

Model **amount + currency code + precision policy**. Even if a system transacts in only one currency, state that assumption explicitly as a controlled rule rather than leaving it implicit in developer assumptions.

### 2.3. Losing Measurement Units and Dimensions

A record like:

```json
{
  "weight": 2.5,
  "length": 150
}
```

does not say whether weight is in kg or g, or whether length is in m or cm. If an older app used grams and a newer app assumes kilograms, the data can be misread by a factor of a thousand.

A better representation for multi-source inputs:

```json
{
  "weight": { "value": "2.5", "unit": "kg" },
  "length": { "value": "150", "unit": "cm" }
}
```

At the normalized storage layer, you can choose a fixed base unit and name the fields explicitly, such as `weightGrams` and `lengthMillimeters`. Choosing **value + unit** versus a **fixed canonical unit** depends on read patterns, queries, and conversion needs.

### 2.4. Converters Silently Dropping Information

Transformations such as `BigDecimal -> double -> JSON -> BigDecimal`, or `"1.2300" -> 1.23`, can lose precision or display scale. Similarly, converting every unit to an integer without checking fractional parts can truncate data.

Converters must answer explicitly: **can the value be restored equivalently, does scale carry meaning, what bounds trigger an error, and when is rounding allowed?**

## 3. A `Money` Value Object in Java

A value object represents **a value and its rules**, is typically immutable, and compares by content rather than identity. For currency, a `Money` type should forbid adding two different currencies without an explicit business conversion.

### 3.1. Defining a Simple Policy

The Java 17 example below applies a policy: monetary values are stored using `java.util.Currency`'s default fraction digits, with **no automatic rounding** on instantiation.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Currency;
import java.util.Objects;

public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currency, "currency");

        int digits = currency.getDefaultFractionDigits();
        if (digits < 0) {
            throw new IllegalArgumentException(
                "Unsupported currency fraction digits: " + currency
            );
        }

        // Fail if amount has more significant fractional digits
        // than the chosen storage policy allows.
        amount = amount.setScale(digits, RoundingMode.UNNECESSARY);
    }

    public Money plus(Money other) {
        if (!currency.equals(other.currency())) {
            throw new IllegalArgumentException(
                "Cannot add different currencies"
            );
        }
        return new Money(amount.add(other.amount()), currency);
    }

    public long toMinorUnitsExact() {
        int digits = currency.getDefaultFractionDigits();
        return amount.movePointRight(digits).longValueExact();
    }

    public static Money fromMinorUnits(
        long minorUnits, Currency currency
    ) {
        int digits = currency.getDefaultFractionDigits();
        if (digits < 0) {
            throw new IllegalArgumentException("Unsupported currency");
        }
        return new Money(BigDecimal.valueOf(minorUnits, digits), currency);
    }
}
```

Usage example:

```java
Money first = new Money(
    new BigDecimal("12.35"), Currency.getInstance("USD")
);
Money second = new Money(
    new BigDecimal("7.65"), Currency.getInstance("USD")
);

Money total = first.plus(second); // 20.00 USD
long minor = total.toMinorUnitsExact(); // 2000
```

**Scope of the example policy:** `Currency.getDefaultFractionDigits()` reflects currency metadata in the Java runtime, can vary across codes, and may not match every market rule, cash-handling rule, FX rate, unit price, or historical data requirement. Fractional digits for USD, JPY, and other currencies differ and must never be hardcoded to "always 2." When the domain requires another policy, introduce a `MoneyPolicy` or separate price type and version the rule.

In some domains, negative amounts are valid (refunds, adjusting entries); in others, selling prices must be non-negative. **Place sign constraints on the appropriately scoped type**, such as `NonNegativePrice`, rather than forbidding negative `Money` everywhere.

### 3.2. `BigDecimal` Comparison and Scale Normalization

`BigDecimal.equals` checks both value and scale, whereas `compareTo` checks numeric value:

```java
BigDecimal a = new BigDecimal("1.0");
BigDecimal b = new BigDecimal("1.00");

System.out.println(a.equals(b));    // false
System.out.println(a.compareTo(b)); // 0
```

Having the `Money` constructor normalize scale ensures values with the same currency and amount have a consistent representation inside records. If the domain **must retain the originally entered fractional digits** for display or auditing, store that input metadata separately rather than forcing the financial value object to also serve as a presentation type.

### 3.3. Rounding at Business Boundaries

Computing discounts or currency conversions can produce more fractional digits than the final monetary amount allows. The rule must be specified:

```java
BigDecimal subtotal = new BigDecimal("19.99");
BigDecimal rate = new BigDecimal("0.075"); // 7.5%

BigDecimal rawDiscount = subtotal.multiply(rate); // 1.49925
BigDecimal discount = rawDiscount.setScale(
    2, RoundingMode.HALF_EVEN
); // 1.50 per illustrative policy
```

Decide whether rounding happens **per invoice line** or **on the invoice total**, how remainders are split, when tax is computed, and how cash rounding works. Two valid rules can yield different amounts; a codec must never silently alter this policy.

### 3.4. Currency Exchange Is Business Logic, Not a Codec

Converting from currency A to currency B requires an **exchange rate, rate direction, effective timestamp, and rounding policy**. It is not the same as converting `Money` from Java to BSON.

Example assuming `rate` means "target currency units received per one source currency unit":

```java
static Money exchange(
    Money source,
    Currency target,
    BigDecimal rate,
    RoundingMode rounding
) {
    if (rate.signum() <= 0) {
        throw new IllegalArgumentException("Rate must be positive");
    }
    int digits = target.getDefaultFractionDigits();
    if (digits < 0) {
        throw new IllegalArgumentException("Unsupported target currency");
    }

    BigDecimal converted = source.amount()
        .multiply(rate)
        .setScale(digits, rounding);

    return new Money(converted, target);
}
```

This code illustrates only the formula. A real system needs the rate source, timestamp, fee calculation, bid/ask spread, audit policy, and handling for rates changing between operations.

## 4. Two Money Storage Strategies: Decimal and Integer Minor Units

There is no single best representation for every store and every use case.

| Representation | Example | Advantages | Limits / Notes |
| --- | --- | --- | --- |
| **Exact numeric decimal** | `amount = 19.95`, `currency = USD` | Intuitive for numeric queries; preserves decimal value | Store must support decimal with sufficient precision |
| **Integer minor units** | `minor = 1995`, `currency = USD` | Uses exact integer arithmetic; works well across many drivers | Must know currency minor digits; can overflow `long` |
| **Canonical decimal string** | `"19.95"`, `"USD"` | Preserves exact digit string over JSON/Redis or stores lacking decimal types | String filtering/sorting differs from numeric sorting; must parse |
| **Custom binary/codec** | Versioned bytes | Controls size and wire format | Harder to debug; requires schema migration and testing |

With integer minor units, **do not derive minor units by multiplying every currency by 100**. For example:

```text
USD 19.95 -> 1995 minor units (per 2-digit policy)
JPY  150  ->  150 minor units (per 0-digit policy)
```

This illustrates a currency-specific metadata rule; data must be stored alongside the `currency` code and corresponding scale policy. For a currency with three minor digits or a different business scale rule, the conversion formula must change accordingly.

For very large amounts, `longValueExact()` throws when the integer exceeds `long` bounds. That is a **data-protection signal**—never catch it and truncate digits.

## 5. Converting Money to MongoDB: BSON Decimal128

MongoDB BSON provides the `Decimal128` type for storing decimals with up to **34 significant digits** and an exponent range defined by the Decimal128 format. It works well for many monetary amounts, though **it cannot hold every arbitrary `BigDecimal` value**.

### 5.1. Self-Describing Document

Conceptual example of a product document:

```json
{
  "_id": "P-104",
  "price": {
    "currency": "USD",
    "amount": { "$numberDecimal": "19.95" }
  }
}
```

`$numberDecimal` is how **Extended JSON** represents BSON Decimal128 when exported to JSON; inside MongoDB, `amount` is a BSON Decimal128 field. When serving a JSON API to a frontend, do not treat `$numberDecimal` objects as your application schema: the API can return a decimal string `amount` and `currency`.

### 5.2. Manual Mapper at the Storage Adapter

Assuming `Money` from Section 3:

```java
import org.bson.Document;
import org.bson.types.Decimal128;

static Document toBsonMoney(Money money) {
    return new Document("currency",
            money.currency().getCurrencyCode())
        .append("amount", new Decimal128(money.amount()));
}

static Money fromBsonMoney(Document doc) {
    if (doc == null) {
        throw new IllegalArgumentException("Missing money document");
    }
    Decimal128 raw = doc.get("amount", Decimal128.class);
    String code = doc.getString("currency");

    if (raw == null || code == null) {
        throw new IllegalArgumentException("Missing money fields");
    }
    return new Money(
        raw.bigDecimalValue(),
        Currency.getInstance(code)
    );
}
```

Place mappers in the adapter or a controlled shared serialization module—**never** let the domain import `Document` or `Decimal128`. `new Decimal128(amount)` can fail if the value exceeds the format's bounds; catch this at the boundary, log safely with context, and handle it as a persistence/validation error rather than downgrading to `double` "just to make it save."

Never auto-round inside a mapper: monetary values must be validated and rounded per business policy **before** conversion to BSON.

### 5.3. When to Write a `Codec<Money>`?

If many MongoDB POJOs embed `Money`, you can implement `org.bson.codecs.Codec<Money>` and register it in a `CodecRegistry`. The codec is responsible for writing and reading both fields and validating invalid data.

Core example of a codec (imports omitted):

```java
public final class MoneyCodec implements Codec<Money> {
    @Override
    public Class<Money> getEncoderClass() {
        return Money.class;
    }

    @Override
    public void encode(
        BsonWriter writer,
        Money money,
        EncoderContext context
    ) {
        writer.writeStartDocument();
        writer.writeString(
            "currency", money.currency().getCurrencyCode()
        );
        writer.writeDecimal128(
            "amount", new Decimal128(money.amount())
        );
        writer.writeEndDocument();
    }

    @Override
    public Money decode(
        BsonReader reader,
        DecoderContext context
    ) {
        String currencyCode = null;
        BigDecimal amount = null;

        reader.readStartDocument();
        while (reader.readBsonType() != BsonType.END_OF_DOCUMENT) {
            String field = reader.readName();
            switch (field) {
                case "currency" -> currencyCode = reader.readString();
                case "amount" ->
                    amount = reader.readDecimal128().bigDecimalValue();
                default -> reader.skipValue();
            }
        }
        reader.readEndDocument();

        if (currencyCode == null || amount == null) {
            throw new IllegalArgumentException("Invalid money BSON");
        }
        return new Money(
            amount, Currency.getInstance(currencyCode)
        );
    }
}
```

Using a codec requires **registering a compatible `CodecRegistry`** with your POJO provider or read/write path. Do not assume that writing a codec automatically makes nested `Document` reads return `Money` everywhere. In smaller systems, explicit mappers are easier to inspect and migrate; use codecs when reuse clearly pays off.

### 5.4. Indexing and Querying Monetary Amounts

If products are frequently filtered by currency and price range, the query path may benefit from a compound index:

```javascript
db.products.createIndex({
  "price.currency": 1,
  "price.amount": 1
})
```

The index enables matching queries to filter and sort by numeric Decimal128 values; still check `explain` and actual data distribution. When prices are stored as strings, lexicographical sorting orders `"100"` and `"20"` differently from numeric order. When stored in minor units, queries must also account for scale and currency. **Never compare price ranges directly across USD and VND** without converting according to business rules.

## 6. Converting Money to Redis: Define the Serialization Contract Explicitly

Redis commonly stores cached data by key, such as `product:P-104`. While Redis offers multiple data structures, an ordinary string `GET` returns bytes/strings; the application must define the object format.

An easy-to-inspect JSON wire format:

```json
{
  "schemaVersion": 1,
  "amount": "19.95",
  "currency": "USD"
}
```

Storing `amount` as a **canonical decimal string** is safe when producers and consumers span multiple languages or JSON parsers that turn JSON numbers into floating-point values.

Java example with Jackson (version supporting Java records):

```java
public record MoneyWire(
    int schemaVersion,
    String amount,
    String currency
) {}

public final class MoneyJsonConverter {
    private final ObjectMapper mapper;

    public MoneyJsonConverter(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    public String encode(Money value)
            throws JsonProcessingException {
        MoneyWire wire = new MoneyWire(
            1,
            value.amount().toPlainString(),
            value.currency().getCurrencyCode()
        );
        return mapper.writeValueAsString(wire);
    }

    public Money decode(String json)
            throws JsonProcessingException {
        MoneyWire wire = mapper.readValue(json, MoneyWire.class);
        if (wire.schemaVersion() != 1) {
            throw new IllegalArgumentException(
                "Unsupported money schema"
            );
        }
        return new Money(
            new BigDecimal(wire.amount()),
            Currency.getInstance(wire.currency())
        );
    }
}
```

In a Lettuce adapter:

```java
String key = "price:v1:" + productId;
String wire = converter.encode(price);

// Illustrative TTL, depending on cache policy:
redis.setex(key, 60, wire);

String cached = redis.get(key);
Money restored = cached == null
        ? null
        : converter.decode(cached);
```

A cache miss differs from a **parse error**: do not silently treat corrupted JSON as "cache miss" when the error needs detection, because it may signal a producer writing the wrong schema. For non-authoritative caches, policy may allow deleting the bad entry, recording a metric, and reloading from the source—while monitoring to avoid a loop of regenerating bad entries.

### Is a Redis Hash Better Than a JSON String?

You can store `amount` and `currency` as two fields in a Redis Hash. However, if fields are updated independently, readers could observe a temporarily inconsistent state. Update them together via multi-field operations, Lua, or transactions when required; in particular, **keep `amount` and `currency` together**. A JSON value is simple for atomic single-`SET` consistency, at the cost of re-serializing the whole object on updates.

Also establish key namespaces and schema versions, TTLs, size limits, invalidation strategies, and protections against reading stale cached prices when business operations require exact live prices.

## 7. Converting Money to Cassandra: The CQL `decimal` Type

Cassandra provides the CQL `decimal` type, which maps to Java `BigDecimal` in the Java Driver. Illustrative table:

```sql
CREATE TABLE product_prices_by_id (
    product_id text PRIMARY KEY,
    amount decimal,
    currency text
);
```

Java adapter:

```java
PreparedStatement insert = session.prepare(
    "INSERT INTO product_prices_by_id " +
    "(product_id, amount, currency) VALUES (?, ?, ?)"
);

Money price = new Money(
    new BigDecimal("19.95"), Currency.getInstance("USD")
);

session.execute(insert.bind(
    "P-104",
    price.amount(),
    price.currency().getCurrencyCode()
));
```

And the read side:

```java
PreparedStatement select = session.prepare(
    "SELECT amount, currency " +
    "FROM product_prices_by_id WHERE product_id = ?"
);

Row row = session.execute(
    select.bind("P-104")
).one();

if (row != null) {
    BigDecimal amount = row.getBigDecimal("amount");
    String currencyCode = row.getString("currency");

    Money restored = new Money(
        amount, Currency.getInstance(currencyCode)
    );
}
```

This assumes a pre-initialized, long-lived shared `CqlSession`, an appropriate keyspace, and non-null required columns. `decimal` differs from `double`: it can represent exact decimals per the CQL model, though extremely large `BigDecimal` values still impact storage, bandwidth, and performance. Domain limits on magnitude and scale should still be validated.

**Design note:** Cassandra optimizes queries by partition key; merely having an `amount` column does not let you efficiently filter or sort all rows by price like a general-purpose search engine. To serve "all USD products priced between A and B," design an appropriate access path/table or consider another store.

If money can be represented using `long` minor units, CQL `bigint` is an option—provided currency code and scale rules are stored explicitly. Switching from `decimal` to `bigint` later requires verifying exact convertibility before migration.

## 8. Converting Money to Neo4j: Never Assume Decimal128 Exists

Property types supported by the Neo4j Java Driver are **not identical** to BSON and CQL types. Do not assume you can pass a `BigDecimal` directly and have it stored as an arbitrary-precision decimal.

One option when monetary values **fit within `long` in minor units**:

```cypher
MERGE (p:Product {id: $productId})
SET p.priceMinor = $priceMinor,
    p.priceCurrency = $currency
```

Java code in the adapter:

```java
Money price = new Money(
    new BigDecimal("19.95"),
    Currency.getInstance("USD")
);

try (Session neo4jSession = driver.session()) {
    neo4jSession.executeWrite(tx -> {
        tx.run(
            "MERGE (p:Product {id: $productId}) " +
            "SET p.priceMinor = $priceMinor, " +
            "    p.priceCurrency = $currency",
            Map.of(
                "productId", "P-104",
                "priceMinor", price.toMinorUnitsExact(),
                "currency", price.currency().getCurrencyCode()
            )
        ).consume();
        return null;
    });
}
```

On read:

```java
long minor = record.get("priceMinor").asLong();
String code = record.get("priceCurrency").asString();

Money restored = Money.fromMinorUnits(
    minor, Currency.getInstance(code)
);
```

This representation is accurate for the **chosen money policy and `long` range**. If values can exceed `long`, or if storing exchange rates or unit prices with higher precision than the currency's minor unit, do not lossily coerce them to integer minor units. Consider decimal strings with explicit parsing, or avoid copying monetary values into the graph if the graph only needs product IDs and relationships—keeping in mind that string price range queries are not equivalent to numeric queries.

Neo4j is typically well suited for relationship queries. If MongoDB is the authoritative price source, a price in Neo4j is an **eventually consistent projection**. Payment finalization decisions should not rely on an unverified projection instead of the authoritative source.

## 9. Measurement Quantities: Separate Magnitude, Unit, and Dimension

### 9.1. Three Distinct Concepts

- **Magnitude:** `2.5`, `100`, `0.001`.
- **Unit:** `kg`, `g`, `m`, `cm`, `s`.
- **Dimension:** mass, length, time, temperature, etc.

Converting `1 m` to `100 cm` is valid because both share the length dimension. Adding `2 kg` to `3 m` is meaningless. Conversion factors can be multiplicative/divisive constants, though not every unit scale is linear around zero.

**Avoid putting both `METER` and `KILOGRAM` into a single enum and allowing arbitrary conversions:** domain types should prevent conversions across different dimensions.

### 9.2. A `Length` Value Object Using a Canonical Unit

Java 17 example:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Objects;

enum LengthUnit {
    METER(new BigDecimal("1")),
    CENTIMETER(new BigDecimal("0.01")),
    MILLIMETER(new BigDecimal("0.001")),
    KILOMETER(new BigDecimal("1000"));

    private final BigDecimal metersPerUnit;

    LengthUnit(BigDecimal metersPerUnit) {
        this.metersPerUnit = metersPerUnit;
    }

    public BigDecimal metersPerUnit() {
        return metersPerUnit;
    }
}

public record Length(BigDecimal meters) {
    public Length {
        Objects.requireNonNull(meters, "meters");
        if (meters.signum() < 0) {
            throw new IllegalArgumentException(
                "Length must not be negative"
            );
        }
    }

    public static Length of(
        BigDecimal magnitude,
        LengthUnit sourceUnit
    ) {
        Objects.requireNonNull(magnitude, "magnitude");
        Objects.requireNonNull(sourceUnit, "sourceUnit");
        return new Length(
            magnitude.multiply(sourceUnit.metersPerUnit())
        );
    }

    public BigDecimal in(
        LengthUnit targetUnit,
        int scale,
        RoundingMode rounding
    ) {
        return meters.divide(
            targetUnit.metersPerUnit(), scale, rounding
        );
    }
}
```

Usage:

```java
Length length = Length.of(
    new BigDecimal("125"), LengthUnit.CENTIMETER
);
// Internally: 1.25 meters.

BigDecimal millimeters = length.in(
    LengthUnit.MILLIMETER, 0, RoundingMode.UNNECESSARY
); // 1250
```

Internally, the value object always stores **meters**. Whether the user enters centimeters or kilometers affects only parsing; which unit is displayed depends on the use case. `in(...)` requires an explicit scale and rounding mode from the caller to prevent unexpected rounding. When units are powers of ten, conversions within appropriate bounds can be exact; still check scale/precision limits and invalid inputs.

**Example scope:** this type permits only non-negative lengths. For coordinates or *displacement* that can be negative, define a separate type rather than reusing `Length`'s non-negative invariant.

### 9.3. Temperature Is an Example Where Multiplication Alone Fails

Celsius and Fahrenheit have a zero-point offset:

```text
°F = °C × 9 / 5 + 32
K  = °C + 273.15
```

Thus, a generic converter relying solely on `factorToBase` fails for absolute temperatures. For quantities with offsets or non-linear units, implement a dedicated conversion strategy alongside explicit precision and rounding rules.

### 9.4. Mass, Volume, and Sensor Data

A warehouse receiving data from multiple sensors might see `2500 g`, `2.5 kg`, and `0.0025 t`. Two valid strategies exist:

1. **Normalize at ingestion:** convert to a single internal unit (`massGrams` or `massKg`) and store source metadata separately if needed for auditing.
2. **Store both raw and canonical:** store `rawValue`, `rawUnit` alongside `canonicalValue`, `canonicalUnit`, plus the conversion formula version.

The second strategy is valuable when raw data may need reprocessing or when sensor resolution carries meaning. For instance, a sensor reporting `2.5 kg` at `0.1 kg` resolution does not suddenly become microgram-accurate simply by multiplying out to micrograms.

## 10. Representing Measurement Quantities in NoSQL Systems

| Store | Recommended Storage Form | Questions to Resolve |
| --- | --- | --- |
| **MongoDB** | Nested document `{value: Decimal128, unit: "kg"}` or canonical field `massKg: Decimal128` | Numeric indexing, filtering on a single unit, schema evolution |
| **Redis** | Versioned JSON `{"value":"2.5","unit":"kg"}` or string/binary | TTL, cache invalidation, codec compatibility |
| **Cassandra** | Columns `value decimal` + `unit text` or a canonical column per table design | Partition key matching queries; are units uniform before aggregation? |
| **Neo4j** | Integer property `massGrams` when range fits, or exact string + unit | Is numeric filtering needed in the graph? Does the quantity truly need replication here? |

### 10.1. Critical Rule for Queries and Aggregations

If a collection contains both `100 cm` and `1 m`, querying `length.value > 50` is meaningless without considering the unit. Either:

- Normalize to a common unit before querying, or
- Filter by unit and convert results explicitly, or
- Design an index/canonical field for efficient range queries.

Never compare converted values across units using text strings. Nor should you mix a "mass" filter onto a column holding both mass and length simply because both share a numeric data type.

### 10.2. BSON Example for Canonical Length

```java
static Document toBsonLength(Length value) {
    return new Document(
        "meters", new Decimal128(value.meters())
    ).append("schemaVersion", 1);
}

static Length fromBsonLength(Document doc) {
    if (doc.getInteger("schemaVersion") != 1) {
        throw new IllegalArgumentException(
            "Unsupported length schema"
        );
    }
    Decimal128 raw = doc.get("meters", Decimal128.class);
    if (raw == null) {
        throw new IllegalArgumentException("Missing meters");
    }
    return new Length(raw.bigDecimalValue());
}
```

This mapper follows an explicit contract: stored data is always in **meters**, even though the API may accept centimeters, kilometers, or millimeters. `Decimal128` has its own limits; out-of-range errors must be handled before writing.

## 11. Unit Price Differs from Money

A selling price of **19.95 USD** for an item is a monetary amount. However, **1.235 USD/kg** is a **unit price**, which can carry more decimal places than the currency's smallest unit because multiplying by quantity produces the payable amount.

Do not force unit prices into `Money` if the `Money` policy permits only two decimal places for USD. Use a dedicated type:

```java
public record UnitPricePerKg(
    BigDecimal amountPerKg,
    Currency currency
) {
    public UnitPricePerKg {
        Objects.requireNonNull(amountPerKg);
        Objects.requireNonNull(currency);
        if (amountPerKg.signum() < 0) {
            throw new IllegalArgumentException("Negative price");
        }
    }

    public Money chargeFor(
        BigDecimal kilograms,
        RoundingMode rounding
    ) {
        if (kilograms.signum() < 0) {
            throw new IllegalArgumentException("Negative quantity");
        }

        int digits = currency.getDefaultFractionDigits();
        BigDecimal total = amountPerKg
            .multiply(kilograms)
            .setScale(digits, rounding);

        return new Money(total, currency);
    }
}
```

Example:

```text
Unit price:   1.235 USD/kg
Mass:         0.5 kg
Extended:     0.6175 USD
Rounded:      0.62 USD (e.g., HALF_EVEN at 2 decimal places)
```

Rounding the unit price `1.235` to `1.24` before multiplying can change the result. Where rounding applies should be determined by the business domain and covered by tests; codecs only translate representations and **never round values without authorization**.

Similar distinct types include `Percentage`, `TaxRate`, `ExchangeRate`, `Distance`, `Mass`, `Volume`, and `Temperature`. Even though all use `BigDecimal`, they have different units and constraints.

## 12. Where Should Custom Converters Live in a Java Architecture?

One clean organization:

```text
domain/
  Money.java
  Length.java
  UnitPricePerKg.java

application/
  ProductPricingService.java
  port/ProductPriceRepository.java

adapter/out/mongo/
  MongoProductPriceRepository.java
  MoneyBsonMapper.java

adapter/out/redis/
  RedisProductPriceCache.java
  MoneyJsonConverter.java

adapter/out/cassandra/
  CassandraPriceProjection.java

adapter/out/neo4j/
  Neo4jPriceProjection.java
```

The domain owns **meaning, calculation rules, and invariants**. Adapters own **how BSON, Redis wire formats, CQL, and Cypher are read and written**. Application services coordinate business workflows using domain value objects rather than parsing monetary JSON or calling `getDecimal128`.

Conversion flow:

```mermaid
flowchart LR
    Raw["API input\namount + currency/unit"] --> Parse["Validate / parse input"]
    Parse --> Domain["Value object\nMoney / Length"]
    Domain --> Rule["Business rules\nrounding / conversion"]
    Rule --> Adapter["Storage adapter\nformat-specific mapper"]
    Adapter --> Store[("MongoDB / Redis / Cassandra / Neo4j")]
    Store --> Adapter
    Adapter --> Domain
```

A practical rule: **converters preserve meaning; services enforce business rules**. For example:

- `MoneyJsonConverter.decode` translates `"19.95"` and `"USD"` into `Money`.
- `PricingService.applyDiscount` computes discounts and chooses rounding.
- `Length.of` converts `cm` to `m` within the length dimension.
- `MongoMoneyMapper` stores `Money` as BSON decimal and never converts USD to EUR on its own.

If sharing serialization logic across adapters, reuse only **driver-independent intermediate representations** (such as a `MoneyWire` DTO) and avoid having one adapter import another adapter's BSON classes.

## 13. Data Errors Must Be Surfaced Explicitly

### 13.1. Distinguishing Input Errors, Store Errors, and Converter Errors

| Situation | Cause | Appropriate Behavior |
| --- | --- | --- |
| `"amount": "hello"` | Input is not a decimal number | Report validation error; do not write |
| `currency = "???"` | Invalid currency code | Report currency error; do not apply hidden default |
| `19.999 USD` into cent-only policy | Business scale mismatch | Require explicit rounding or reject |
| Value exceeds `long` on minor-unit conversion | Overflow | Reject or intentionally switch representation |
| `BigDecimal` exceeds Decimal128 range | BSON limit | Do not silently downgrade to double |
| Record missing `currency` | Legacy/corrupted schema | Explicit migration or version handling |
| Document has `lengthUnit = "kg"` | Wrong dimension | Reject; do not feed number into `Length` |
| Malformed Redis JSON | Corrupted cache / incompatible codec | Metric + invalidation/fallback per use case |
| Consumer receives unsupported `schemaVersion` | Incompatible producer/consumer rollout | Hold event, alert, and perform planned upgrade/conversion |

Never return `Optional.empty()` for every parse error: "does not exist" is fundamentally different from "exists but cannot be decoded."

### 13.2. Size and Precision Limits

`BigDecimal` can represent numbers with vast digits and scale. Untrusted input containing huge decimal strings can exhaust memory/CPU and fail storage writes.

Enforce reasonable bounds at the boundary, such as:

- Maximum character length of numeric strings and domain bounds on precision/scale.
- Value ranges: non-negative unit prices, valid item quantities, bounded tax rates.
- Currency and unit codes restricted to an allowlist of supported codes.
- Consistent formatting, rounding, and invalid-data protections across APIs.

Derive these bounds from real business requirements rather than simply relying on what the driver happens to store.

## 14. Schema Changes and Legacy Data Compatibility

Suppose version 1 stored:

```json
{
  "productId": "P-104",
  "price": 1995
}
```

Assume `price` previously meant USD cents. In version 2, the system supports multiple currencies:

```json
{
  "productId": "P-104",
  "priceV2": {
    "amount": "19.95",
    "currency": "USD"
  }
}
```

If you simply change the mapper and read `1995` as `1995 USD`, prices will be off by a factor of one hundred. A safe migration plan requires:

1. **Document legacy schema semantics accurately:** `1995` is cents, not USD; verify the assumption's source and any exceptions.
2. **Expand the reader:** support `priceV1` and `priceV2` in a controlled manner, or use `schemaVersion`. When both appear, define precedence and check consistency.
3. **Switch the writer:** write the new schema, or perform temporary dual-writes under a rollback-capable rollout plan; never maintain two independent sources of truth long-term.
4. **Backfill:** migrate legacy records and verify record counts, total amounts per currency, and converter errors.
5. **Contract the reader:** drop v1 support only after all producers, consumers, caches, projections, and historical records are compatible.
6. **Handle replays:** old events carry old schemas; converters must remain version-aware to avoid regenerating corrupted data after projections have been upgraded.

Across multiple stores, a value may exist in MongoDB (source), Redis (cache), Cassandra (historical records), and Neo4j (projection). Migrating the source schema **does not** upgrade all replicas simultaneously. Emit events with explicit schema/version metadata and ensure consumers can process valid data throughout the rollout window.

Changing a **currency policy** or minor-digit count over time is even harder than changing field structure. If historical data depends on a prior policy, persist or reconstruct the exact policy effective at write time rather than silently reinterpreting all past transactions under current settings.

## 15. Round-Trip Testing and Converter Invariants

A sound converter should satisfy:

```text
decode(encode(value)) is equivalent to value
```

"Equivalence" should follow **domain rules**, not merely byte equality or `BigDecimal.equals` at arbitrary scales. For scale-normalized `Money`, objects after an encode/decode round-trip can be asserted with `equals`. For `Length`, compare numeric values in the canonical unit; if preserving original input units is required, verify that input metadata as well.

### 15.1. Essential Test Matrix

| Test Case | What to Verify |
| --- | --- |
| `12.35 USD` round-trip via BSON/Redis/CQL/Neo4j | Amount and currency preserved in chosen representation |
| Zero-decimal currency | Never multiplied or divided by 100 implicitly |
| Three-decimal currency | Never truncated to 2 decimal places |
| `0.1 + 0.2` using decimal | No binary floating-point error |
| Valid negative amounts | Domain policy permits and converter preserves sign |
| Unit prices with extra decimal digits | Not prematurely coerced into `Money` |
| Values exceeding `long` or Decimal128 | Explicit error; no silent overflow or truncation |
| `125 cm -> m -> mm` | Canonical value accurate with no unintended precision loss |
| `2 kg` to `m` | Cross-dimension conversion disallowed |
| Celsius to Fahrenheit | Includes both factor and offset |
| Legacy records missing `schemaVersion` | Read only under an explicit migration rule |
| Corrupted Redis JSON or invalid currency | Critical errors are never swallowed |

### 15.2. JUnit Example for `Money`

```java
@Test
void moneyMinorUnitsRoundTrip() {
    Currency usd = Currency.getInstance("USD");
    Money original = new Money(
        new BigDecimal("19.95"), usd
    );

    long minor = original.toMinorUnitsExact();
    Money restored = Money.fromMinorUnits(minor, usd);

    assertEquals(original, restored);
}

@Test
void differentCurrenciesCannotBeAdded() {
    Money usd = new Money(
        new BigDecimal("1.00"), Currency.getInstance("USD")
    );
    Money eur = new Money(
        new BigDecimal("1.00"), Currency.getInstance("EUR")
    );

    assertThrows(
        IllegalArgumentException.class,
        () -> usd.plus(eur)
    );
}

@Test
void excessiveFractionIsNotSilentlyRounded() {
    assertThrows(
        ArithmeticException.class,
        () -> new Money(
            new BigDecimal("1.234"),
            Currency.getInstance("USD")
        )
    );
}
```

This example uses JUnit 5 and the `Money` policy from Section 3. Round-trip tests should be complemented by **integration tests against real drivers/stores** for BSON Decimal128, CQL decimal, Redis serialization, and Neo4j properties. Unit tests prove Java logic only, not schema/codec compatibility with real data stores.

### 15.3. Property-Based Checks

Beyond fixed examples, generate varied valid inputs to verify:

- For every valid `Money` within `long` bounds, `fromMinorUnits(toMinorUnits(m), currency)` yields the same value.
- For every valid `Length`, converting to another unit and back via exact division or allowed rounding stays within specified tolerance.
- Codecs never alter currency or unit codes.
- Parsers always reject invalid codes, mismatched dimensions, or out-of-bounds inputs.

Specify **acceptable tolerance** for measurements when rounding is permitted, rather than demanding byte-level equality between decimal representations of differing scales.

## 16. Practice Exercise: Multi-Store Product Price and Dimension Data

A Java system receives the following input data:

```json
{
  "productId": "P-104",
  "price": { "amount": "19.95", "currency": "USD" },
  "shippingWeight": { "value": "2500", "unit": "g" },
  "boxLength": { "value": "125", "unit": "cm" }
}
```

Business requirements:

- Payment prices must be exact and include a currency code.
- Product pages read from a Redis cache; MongoDB stores the authoritative product.
- Cassandra records parcel weight history by device and day.
- Neo4j primarily stores product relationships for recommendations; if a price copy exists there, it is display-only and may lag.

**Tasks:**

1. Sketch Java value objects for `Money`, `Mass`, and `Length`. Indicate where rounding is permitted.
2. Choose MongoDB representations for all three values. Identify which fields should use `Decimal128` and which need `unit`/`schemaVersion`.
3. Propose a versioned Redis JSON schema that avoids turning prices into `double`.
4. If Cassandra receives weights in multiple units, decide whether to store raw values, canonical values, or both; explain how to query accurately.
5. Explain why copying only `priceMinor` to Neo4j may suffice for certain queries yet must not serve as the payment-confirmation source.
6. Design one test proving `2500 g = 2.5 kg` and another ensuring `2.5 kg` cannot be compared to `2.5 m` as the same quantity.
7. Suppose legacy records store `price=1995` meaning cents. Outline the migration steps to `amount + currency` without mis-scaling prices.

**Implementation hints:**

- `Money` holds `amount=19.95` and `currency=USD`; MongoDB stores Decimal128 plus currency code, or `minor=1995` with an explicit scale policy.
- `Mass` normalizes `2500 g` to `2.5 kg` or `2500 g` under a single unit; `Length` normalizes `125 cm` to `1.25 m`.
- Redis uses `"amount":"19.95"`; cache only the fields needed for display, with TTL and `schemaVersion`.
- Cassandra records require keys aligned to queries (device, day, timestamp, etc.), not just weight; if storing canonical values, field names/metadata must declare the unit.
- Neo4j should not be forced to store full financial data when the graph serves relationships. If stored, use explicit conversions and sync from the authoritative source.
- The first migration step is verifying that `1995` means **USD minor units**, before converting to `19.95 USD`.

## 17. Key Takeaways

- **Money is never just a bare number.** Always express amount, currency code, and precision/rounding policies; never use `double` for prices requiring exactness.
- **Measurements require dimensions.** Convert length, mass, and time via canonical units; never mix units across dimensions and never assume every conversion is a simple multiplication factor.
- **Value objects protect semantics in Java.** `Money`, `Length`, and `UnitPrice` enforce invariants; codecs and mappers only translate to storage forms.
- **Each NoSQL engine has different representation limits.** MongoDB Decimal128, Redis wire/JSON, Cassandra `decimal`, and Neo4j integer/string properties each require dedicated converters.
- **Do not treat currency exchange as serialization.** Exchange rates, sources, effective times, rounding, and fees are separate business rules.
- **Store enough metadata to read back and query accurately:** currency code, unit, `schemaVersion`, and precision policy where needed—avoid guessing from bare numbers.
- **Converters must round-trip under control**, catching overflow, invalid scale, corrupted data, and legacy schemas, and must be tested with boundary values against real drivers.
