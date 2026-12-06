# Large Integers, Decimals, and Precision Limits

> **Module:** `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` — how Java applications access document, key-value, wide-column, and graph NoSQL stores; driver selection, read/write design, indexing, consistency, transactions, scaling, and error handling with MongoDB, Redis, Cassandra, and Neo4j.  
> **Chapter:** Data Representation. This lesson focuses on preserving the **value**, **precision**, **scale**, and **business meaning** of numbers across Java layers, APIs, drivers, and storage engines.

When a numeric value passes through multiple systems, errors rarely show up as exceptions. For example, a 19-digit integer passed through a `double` can silently shift by several units; or `19.99` processed with floating-point arithmetic becomes `19.989999...`. When data represents money, inventory quantities, identifiers, balances, or scientific measurements, a tiny discrepancy can become a severe business defect.

The central question of this lesson: **What range does the value belong to, how much precision is required, which type stores it, and which operations are permitted to round?**

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **32/64-bit integers**, `BigInteger`, `double`, and `BigDecimal`, along with the concepts of *precision* and *scale*.
2. Identify when type conversions cause **overflow**, **rounding**, or **loss of significant digits**, even when the program completes without throwing.
3. Design Java ↔ JSON ↔ MongoDB/Redis/Cassandra/Neo4j conversion contracts that enforce each system's limits.
4. Specify decimal calculation and rounding rules for currency, tax, and measurements, clearly defining units, scale, and rounding modes.
5. Choose suitable storage types, indexes, and operations for large numbers, and know when numbers must be stored as strings and the impact on comparison/sorting.
6. Test boundary values, malformed inputs, and multi-service read/write flows without altering values outside the contract.

## 2. Four Questions Before Choosing a Numeric Type

For every numeric field, document explicitly:

| Question | Contract Example | Why It Matters |
| --- | --- | --- |
| **Value range?** | `quantity` is a non-negative integer, up to `10^30` | `long` cannot hold the entire range |
| **Unit?** | `amount` is in USD, `amountMinor` is in cents | `100` could mean 100 USD or 100 cents |
| **Precision?** | `unitPrice` has up to 4 fractional digits, with no digit loss allowed | Must not be stored in `double` |
| **Where is rounding applied?** | Round only at invoice generation, using `HALF_EVEN` and scale 2 | Different services rounding independently can disagree |

A requirement specification far better than "store money as decimal" is:

> Input selling price is a finite decimal string with up to 16 integer digits and 4 fractional digits; the system validates the range and never auto-rounds on ingest. Tax is computed with `BigDecimal` at the defined intermediate precision; only the final invoice total is rounded to 2 decimal places using `HALF_EVEN`. The API returns a decimal string and a currency code.

For identifiers such as account numbers or tracking numbers, even if composed solely of digits, they are **not necessarily numbers for arithmetic**. If you need to preserve leading zeros, avoid arithmetic, and enforce fixed formatting, use **strings** from the domain model onward.

## 3. Java: Choosing Numeric Types by Semantics

| Java Type | Range or Representation | What Can It Represent Exactly? | Warnings |
| --- | --- | --- | --- |
| `int` | Signed 32-bit: `-2^31` to `2^31 - 1` | Integers within range | Overflow can silently produce wrong values with standard operators |
| `long` | Signed 64-bit: `-2^63` to `2^63 - 1` | Integers within range | Insufficient for arbitrary-size integers |
| `BigInteger` | Integers bounded by available resources/implementation | Very large integers | Target driver/store may not support it natively |
| `float` / `double` | IEEE 754 binary floating point; `double` typically has 53 bits of significand precision | Certain integers and finite binary fractions within bounds | Many decimals like `0.1` cannot be represented exactly |
| `BigDecimal` | Decimal number equal to **unscaled integer × 10^(-scale)** | Finite decimals with application-controlled precision/scale | Division may require a rounding mode; target store may impose limits |
| `String` | Character sequence | Preserves exact textual representation of a number | No arithmetic; lexicographical order differs from numeric order |

### 3.1. Integer Overflow Is Separate from Decimal Precision

```java
long max = Long.MAX_VALUE;
long wrong = max + 1;             // Overflow: wraps to Long.MIN_VALUE

Math.addExact(max, 1);            // ArithmeticException
BigInteger exact = BigInteger.valueOf(max).add(BigInteger.ONE);

BigInteger huge = new BigInteger("9223372036854775808");
// huge.longValueExact();          // ArithmeticException: out of long range
long truncated = huge.longValue(); // Loses data; do not use when exactness is required
```

Never use `longValue()`, `intValue()`, or `doubleValue()` as default conversions when value preservation is required. Use `longValueExact()`, `intValueExact()`, or explicit range checks before converting. For primitive arithmetic that must detect overflow, use `Math.addExact`, `subtractExact`, and `multiplyExact`.

### 3.2. Decimal Numbers Differ from Binary Floating Point

```java
double a = 0.1 + 0.2;
System.out.println(a);            // 0.30000000000000004

BigDecimal b = new BigDecimal("0.1")
    .add(new BigDecimal("0.2"));
System.out.println(b);            // 0.3

BigDecimal risky = new BigDecimal(0.1);
// Reflects the binary approximation of 0.1 already present in double.
BigDecimal fromText = new BigDecimal("0.1"); // Exact per input digits
```

`BigDecimal.valueOf(0.1)` generally produces a cleaner string representation than `new BigDecimal(0.1)`, yet **it cannot recover lost digits** if the source value already passed through `double`. For money and exact decimal data, accept **decimal strings**, `BigDecimal`, or integers in minor units directly.

### 3.3. Precision and Scale Are Different Quantities

- **Precision:** Total number of significant digits in the decimal coefficient.
- **Scale:** Number of digits to the right of the decimal point in `unscaled × 10^(-scale)`. Scale can be negative for powers of 10.
- `new BigDecimal("12.3400")` has **precision 6** and **scale 4**; its numeric value equals `12.34`, while its representation retains four fractional digits.
- `new BigDecimal("1000").stripTrailingZeros()` can yield scientific representation with a negative scale; avoid `stripTrailingZeros()` if the contract requires preserving the original scale.

```java
BigDecimal first = new BigDecimal("1.0");
BigDecimal second = new BigDecimal("1.00");

boolean numericEqual = first.compareTo(second) == 0; // true
boolean sameRepresentation = first.equals(second);   // false

System.out.println(first.precision()); // 2
System.out.println(first.scale());     // 1
System.out.println(second.scale());    // 2
```

`BigDecimal.equals` compares scale as well as numeric value. When using `BigDecimal` as keys in `Map`/`Set` or comparing snapshots, be explicit about **numeric equality** versus **representation equality**.

## 4. Rounding Rules and Preserving Digits

### 4.1. Never Let Division Decide on Its Own

```java
BigDecimal one = BigDecimal.ONE;
BigDecimal three = new BigDecimal("3");

// one.divide(three); // ArithmeticException: non-terminating decimal expansion
BigDecimal rounded = one.divide(
    three, 6, RoundingMode.HALF_EVEN
); // 0.333333
```

A rule stating "round to 2 decimal places" is incomplete: *when is rounding applied*, *which rounding mode is used*, and *is it applied per line item or on the total*? Different approaches yield different results:

```java
BigDecimal line1 = new BigDecimal("0.005");
BigDecimal line2 = new BigDecimal("0.005");

BigDecimal roundEach = line1.setScale(2, RoundingMode.HALF_UP)
    .add(line2.setScale(2, RoundingMode.HALF_UP)); // 0.02

BigDecimal roundTotal = line1.add(line2)
    .setScale(2, RoundingMode.HALF_UP);            // 0.01
```

The system must standardize the calculation according to business and regulatory requirements rather than assuming both approaches are equivalent.

### 4.2. Common Rounding Modes

| Mode | Short Meaning | When Used |
| --- | --- | --- |
| `UNNECESSARY` | Reject if rounding is required | Validate that input does not exceed allowed scale |
| `HALF_UP` | At exact half-unit, round away from 0 | Certain pricing and billing rules |
| `HALF_EVEN` | At exact half-unit, round toward even last digit | Reduces cumulative bias across many calculations |
| `DOWN` | Truncate remainder toward 0 | When business rules permit only truncation |
| `CEILING` / `FLOOR` | Round toward +∞ / -∞ | Must distinguish negative numbers; do not confuse with away-from/toward zero by magnitude |

Use `MathContext` when the contract specifies **significant digits** for an operation; use `setScale` when specifying **digits after the decimal point**.

```java
BigDecimal source = new BigDecimal("1234.56789");
BigDecimal twoFractionDigits = source.setScale(
    2, RoundingMode.HALF_EVEN
); // 1234.57

BigDecimal fourSignificantDigits = source.round(
    new MathContext(4, RoundingMode.HALF_EVEN)
); // 1235
```

These two results answer two different requirements. `MathContext.DECIMAL128` uses 34 significant digits for Java calculations specifying that context; it **does not turn every `BigDecimal` into BSON Decimal128** or allow storing values beyond Decimal128's limits.

### 4.3. Controlled Conversion of Money to Minor Units

Suppose a domain uses only USD with **2 fractional digits** and guarantees total cents fit in `long`:

```java
static long toUsdCents(BigDecimal usd) {
    BigDecimal exact = usd.setScale(2, RoundingMode.UNNECESSARY);
    return exact.movePointRight(2).longValueExact();
}

static BigDecimal fromUsdCents(long cents) {
    return BigDecimal.valueOf(cents, 2);
}

long cents = toUsdCents(new BigDecimal("19.99")); // 1999
BigDecimal back = fromUsdCents(cents);           // 19.99

// toUsdCents(new BigDecimal("19.999")); // ArithmeticException
// toUsdCents(new BigDecimal("99999999999999999999.99"));
// -> ArithmeticException when exceeding long range
```

Values larger than `long` must be modeled as `BigInteger` in minor units, or as a sufficiently wide native decimal if supported by the data store. **Never assume every currency has 2 decimal places**: maintain a rule table per currency and business operation.

## 5. Data Transport Boundaries: JSON, JavaScript, and APIs

JSON has numeric syntax, but **it does not require** libraries to store numbers with infinite precision. JavaScript's `Number` uses 64-bit binary floating point: consecutive integers are represented exactly only within `-(2^53 - 1)` to `2^53 - 1`. A Java backend can emit valid JSON that a browser silently alters during parsing.

Common failure example:

```json
{
  "orderId": 9007199254740993,
  "quantity": 123456789012345678901234567890,
  "amount": 19.99
}
```

Clients using JavaScript `JSON.parse` may fail to preserve large integers; likewise, `amount` does not become an exact decimal merely because its JSON literal has two fractional digits. When an API requires exactness, consider **decimal strings in the contract**:

```json
{
  "orderId": "9007199254740993",
  "quantity": "123456789012345678901234567890",
  "unitPrice": "19.9900",
  "currency": "USD",
  "unitPriceScale": 4
}
```

Implementation rules:

1. Define a canonical format: `-` sign if negative, `.` for the decimal separator, no thousands separators, and locale-independent. Specify whether `e/E` exponents are accepted.
2. Define limits on character length, integer digits, fractional digits, value bounds, and precision. Avoid parsing strings with millions of digits.
3. If the API emits strings, clients **must not convert them to `Number` and back**. Clients should use an arbitrary-precision decimal/integer library, or keep them as strings for display.
4. If the API emits JSON numbers, publish a clear client contract: which types process them, maximum safe integer, and where rounding occurs.
5. Do not unexpectedly serialize large numbers in scientific notation. `toPlainString()` is suitable when a non-exponential decimal string is desired, provided scale is bounded to avoid huge strings.
6. When computing request signatures or idempotency hashes, standardize normalization of `1.0`, `1.00`, `+1`, and `01`; if scale carries business meaning, do not strip trailing zeros automatically.

An all-digit identifier should use `String` even if it currently fits within `long`. Requirements around leading zeros, formatting, or identifier growth can make numeric arithmetic the wrong model.

## 6. NoSQL Representation Capability Matrix

| Need | MongoDB (BSON) | Redis | Cassandra (CQL) | Neo4j (property) |
| --- | --- | --- | --- | --- |
| Signed 32-bit integer | `Int32` | String/integer value processed by commands | `int` | 64-bit `INTEGER` |
| Signed 64-bit integer | `Int64` | `INCRBY` and integer commands within signed 64-bit range | `bigint` | 64-bit `INTEGER` |
| Integer beyond 64 bits | No native BSON BigInteger; consider `Decimal128` if it fits, or string/custom schema | Store as string; standard integer commands are insufficient | `varint`, Java `BigInteger` | No native arbitrary BigInteger property; store as string or separate model |
| Exact decimal | BSON `Decimal128` with **34 significant digits** and finite exponent range | Decimal string or scaled integer; no native arbitrary decimal for common arithmetic commands | `decimal`, Java `BigDecimal` | No native BigDecimal property; use scaled integer or string |
| Floating point | `Double` | Float commands / ZSET score with floating-point semantics | `float`, `double` | `FLOAT` (double precision) |
| Numeric sorting/range queries | Accurate with compatible numeric types and appropriate indexes | ZSET scores have precision limits; strings sort lexicographically | Native numeric types in clustering/indexes per query design | `INTEGER`/`FLOAT` compare numerically; strings sort lexicographically |

These are **type capabilities and foundational constraints**, not a guarantee that every query will be fast. When storing numbers as strings, addition, range filtering, sorting, and numeric indexing may require alternative structures or preprocessing.

## 7. MongoDB: Int64, Double, and BSON Decimal128

### 7.1. Choosing the Right BSON Type

MongoDB provides common BSON numeric types: `int32`, `int64`, `double`, and `decimal128`.

- `Int32/Int64` hold integers within their respective ranges; `Int64` cannot hold arbitrary `BigInteger` values.
- `Double` has binary floating-point precision limits; do not use it as the source of truth for money requiring exact decimals.
- `Decimal128` stores IEEE 754 decimal128 values with up to **34 significant digits** and a finite exponent range. Java `BigDecimal` can have more digits, and **not every `BigDecimal` can be represented exactly as Decimal128**.
- Decimal128 includes special values like NaN/Infinity. If the domain accepts only finite monetary amounts, validate and keep special values out of pipelines.

**Java MongoDB Sync Driver example** (assuming `collection` is `MongoCollection<Document>`, imports condensed):

```java
import org.bson.Document;
import org.bson.types.Decimal128;
import java.math.BigDecimal;
import java.math.BigInteger;

BigDecimal price = new BigDecimal("12345678901234567890.1234");
Decimal128 storedPrice = new Decimal128(price); // Illustrative value within limits

// Use Long only after checking bounds.
BigInteger suppliedCount = new BigInteger("9223372036854775807");
long count64 = suppliedCount.longValueExact();

Document invoice = new Document("_id", "inv-104")
    .append("priceExact", storedPrice)
    .append("count64", count64)
    .append("currency", "USD");

collection.insertOne(invoice);

Document saved = collection.find(
    new Document("_id", "inv-104")
).first();

BigDecimal recovered = saved
    .get("priceExact", Decimal128.class)
    .bigDecimalValue();

if (recovered.compareTo(price) != 0) {
    throw new IllegalStateException("Decimal value changed");
}
```

Values exceeding Decimal128's significant-digit or exponent limits must be **rejected at the conversion boundary** or routed to a declared alternative storage format—never silently rounded down. `Decimal128.bigDecimalValue()` applies only to values convertible to finite `BigDecimal` under its semantics.

MongoDB Extended JSON expresses types explicitly, for example:

```json
{
  "amount": { "$numberDecimal": "19.9900" },
  "maxSigned64": { "$numberLong": "9223372036854775807" }
}
```

This is **Extended JSON** used to preserve BSON metadata across MongoDB tools/serialization; ordinary HTTP APIs do not automatically understand `$numberDecimal` without an explicit contract.

### 7.2. Indexes, Filters, and Updates Must Keep Consistent Types

Suppose `amount` is stored as Decimal128. The application should pass Decimal128 literals or bound parameters when comparing numbers on that field. Avoid storing `Double` in some documents and `Decimal128` in others due to differing ingest paths; mixed types complicate diagnostics, aggregation, round-trips, and schema validation.

When incrementing monetary amounts with `$inc`, the increment value must use the proper decimal type, and atomic/transaction boundaries must be clear. Never parse a JSON number into `double` and convert it back to Decimal128: lost digits cannot be recovered.

**Design decision:** Need more than 34 significant digits or exponents outside Decimal128? You can store a canonical decimal string alongside scale/unit metadata, or use a specialized model, noting that native numeric indexing and aggregation will no longer apply directly. Do not aim to store "unlimited digits" and assume range queries will continue working like native numeric fields.

## 8. Redis: Integer Commands, ZSET Scores, and Decimal Strings

Redis stores key-value data primarily as bytes/strings and provides arithmetic commands over numeric-formatted contents.

### 8.1. Integer Commands Are Bounded by Signed 64-Bit Range

```redis
SET order:104:amountMinor 1999
INCRBY order:104:amountMinor 1
GET order:104:amountMinor
```

`INCR`/`INCRBY` and `HINCRBY` operate on signed 64-bit integers. If the stored value or result overflows, the server returns an error; these commands cannot add a hundred-digit `BigInteger`.

Java with Lettuce (`connection` is `StatefulRedisConnection<String,String>`):

```java
long deltaMinor = 1999L;
String key = "orders:prod:balanceMinor:account-42";

Long newBalanceMinor = connection.sync().incrby(key, deltaMinor);
// Redis processes the increment on a single key atomically.
// Exceptions may occur if data is not a valid integer or overflows.
```

If monetary amounts fit within signed 64-bit integers after converting to minor units, **scaled integers** are straightforward to verify. If they exceed that range, implement `BigInteger` arithmetic in the application with concurrency control via transactions/CAS, or move the source of truth to a store with suitable native types.

### 8.2. Decimal Strings Do Not Automatically Provide Exact Decimal Arithmetic

```redis
SET invoice:104:taxAmount "0.0750"
GET invoice:104:taxAmount
```

Java can read the string and call `new BigDecimal(value)`, but if concurrent requests perform separate `GET`–compute–`SET` cycles, they can overwrite one another. Use `WATCH/MULTI/EXEC` with bounded retries, or centralize writes in a store with suitable transaction semantics.

`INCRBYFLOAT` and floating-point arithmetic in Lua scripts are unsuitable for guaranteeing **exact decimals** for money. Traditional Redis Lua uses floating-point numbers for arithmetic; `tonumber` on very large integers can lose digits. If the domain requires arbitrary-precision decimals, choose the algorithm, bounds, and concurrency mechanism explicitly rather than calling a float command and hoping for exact results.

### 8.3. Redis ZSET Scores Do Not Hold All Large Numbers Exactly

Sorted Sets use **double-precision floating-point scores**. This works well for leaderboards, but scores cannot distinguish all consecutive integers outside the 53-bit `Number` safe range, nor represent decimals like `0.1` exactly.

For example, two distinct sequential IDs:

```text
9007199254740992
9007199254740993
```

Converting both directly to ZSET scores can cause them to collapse instead of remaining distinct. If large values are IDs, **store the ID in the member** and use scores only for an attribute whose range and precision fit. If you must sort arbitrary integers, consider fixed-width keys and order-preserving encodings designed and tested for the purpose, or use a store with native numeric support. Lexicographical sorting of ordinary numeric strings places `"10" < "2"`, contrary to numeric order.

## 9. Cassandra: CQL `varint` and `decimal` for Wide-Precision Data

Cassandra provides several CQL numeric types: `int` (32-bit), `bigint` (signed 64-bit), `varint` (arbitrary-precision integer), and `decimal` (arbitrary-precision decimal per the CQL decimal model). With Cassandra Java Driver 4, `varint` maps naturally to `BigInteger` and `decimal` maps to `BigDecimal`.

### 9.1. Schema Matching Actual Numeric Needs

```sql
CREATE TABLE metrics_by_id (
    id uuid PRIMARY KEY,
    exact_count varint,
    exact_rate decimal,
    recorded_at timestamp
);
```

In this schema, `exact_count` can hold integers larger than `long`, and `exact_rate` preserves the decimal per its stored representation. Cassandra `decimal` is not capped at **34 significant digits** like BSON Decimal128. However, overly long numbers still consume storage, bandwidth, and CPU; the application must enforce domain bounds.

### 9.2. Java Driver: Binding `BigInteger` and `BigDecimal` Directly

```java
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import java.math.BigDecimal;
import java.math.BigInteger;
import java.util.UUID;

BigInteger exactCount = new BigInteger(
    "1234567890123456789012345678901234567890"
);
BigDecimal exactRate = new BigDecimal(
    "0.0000000000000001234567890123456789"
);
UUID id = UUID.randomUUID();

PreparedStatement insert = session.prepare(
    "INSERT INTO metrics_by_id " +
    "(id, exact_count, exact_rate) VALUES (?, ?, ?)"
);
session.execute(insert.bind(id, exactCount, exactRate));

PreparedStatement select = session.prepare(
    "SELECT exact_count, exact_rate FROM metrics_by_id WHERE id = ?"
);
Row row = session.execute(select.bind(id)).one();

BigInteger storedCount = row.getBigInteger("exact_count");
BigDecimal storedRate = row.getBigDecimal("exact_rate");

if (!storedCount.equals(exactCount)
        || storedRate.compareTo(exactRate) != 0) {
    throw new IllegalStateException("Numeric round-trip mismatch");
}
```

`session` is a reused `CqlSession`, the keyspace is selected, and the table already exists. `getBigDecimal`/`getBigInteger` require `null` checks if the schema permits missing values; this example assumes the row exists and both columns are populated.

### 9.3. Arbitrary Precision Does Not Mean Unlimited

Cassandra `decimal`/`varint` support wide ranges, yet physical limits on size, digit count, bandwidth, memory, latency, and partition size still apply. **Avoid** accepting arbitrary precision/scale from HTTP inputs and writing them unchecked.

Indexes and query models must accompany the schema: filtering or sorting by numeric values in Cassandra does not mean you can freely add `WHERE exact_rate > ?` on any table; queries must follow partition/clustering keys and supported indexing mechanisms. A `decimal` column can be exact in value while remaining unsuitable for an unmodeled query path.

Also distinguish Cassandra `bigint` (64-bit) from Java `BigInteger`: having "big" in the name does not imply infinite precision.

## 10. Neo4j: Integer Properties, Float Properties, and Large-Number Limits

Neo4j numeric properties primarily consist of **signed 64-bit `INTEGER`** and **double-precision floating-point `FLOAT`**. There is no native numeric property with arbitrary Java `BigInteger` or `BigDecimal` semantics.

When storing monetary values:

- If values fit in signed 64-bit integers with a fixed scale, prefer storing an **integer in minor units**, paired with explicit currency/scale.
- If numbers are too large, you can store a canonical string or use a specialized model, keeping in mind Cypher will not sum, subtract, or sort strings numerically.
- Never convert `BigDecimal` to `double` and store it as `FLOAT` if the domain requires exact decimals.

Java Neo4j Driver example using scaled integers:

```java
BigDecimal usd = new BigDecimal("19.99");
long amountMinor = usd.setScale(2, RoundingMode.UNNECESSARY)
    .movePointRight(2)
    .longValueExact();

try (var session = neo4jDriver.session(
        SessionConfig.forDatabase("commerce"))) {
    session.executeWrite(tx -> {
        tx.run(
            "MERGE (o:Order {id: $id}) " +
            "SET o.amountMinor = $amountMinor, o.currency = $currency",
            Map.of(
                "id", "ord-104",
                "amountMinor", amountMinor,
                "currency", "USD"
            )
        ).consume();
        return null;
    });
}
```

`neo4jDriver` is preconfigured; imports like `SessionConfig`, `Map`, and `BigDecimal` are omitted. Before rendering to JSON/UI, convert `amountMinor` back via `BigDecimal.valueOf(amountMinor, 2)`. Naming the property `amountMinor` prevents mistaking `1999` for `1999 USD`.

A **Cypher query** such as `ORDER BY o.amountText` sorts lexicographically when stored as a string; it provides no guarantee equivalent to decimal sorting. If range queries and aggregations on money are needed, let the query contract drive the numeric storage design rather than merely choosing what "can be saved."

## 11. Designing Numeric Data Across Multiple Stores

Consider a Java application with four goals:

| Data | Chosen Source of Truth | Other Replicas/Targets | Conversion Rules |
| --- | --- | --- | --- |
| Selling price requiring exact decimal | MongoDB `Decimal128` when range fits | JSON API, events | Encode as canonical decimal string; never pass through `double` |
| Very large quantities | Cassandra `varint` | API, Java calculations | `BigInteger` ↔ string; do not cast to `long` when out of range |
| Cumulative balance in minor units | Redis integer or durable transactional store per domain | Neo4j/Redis cache dashboards | Use `long` only when bounded; convert with `longValueExact` |
| Graph relationships with order totals | Neo4j `INTEGER` minor units if in range | Reporting service | Currency and scale are part of the contract; never interpret money as float |

Each type transition requires a **controlled boundary**:

```mermaid
flowchart LR
    A["Input: decimal string + unit"] --> B["Java: parse + validate"]
    B --> C["Domain: BigDecimal/BigInteger"]
    C --> D{"Does target type hold exact value?"}
    D -->|Yes| E["Driver: encode native type"]
    D -->|No| F["Reject or choose alternative schema"]
    E --> G["NoSQL store"]
    G --> H["Driver: decode"]
    H --> I["Verify round-trip"]
    I --> J["API: serialize per contract"]
```

Never include an automatic fallback branch like "if too large, downcast to double." When a number falls outside the supported range, **failing fast** with a proper validation/schema error is far easier to control than silently writing corrupted values.

### 11.1. Domain Validation Pattern in Java

```java
import java.math.BigDecimal;
import java.math.BigInteger;
import java.math.RoundingMode;

record ExactQuantity(BigInteger value) {
    ExactQuantity {
        if (value == null || value.signum() < 0
                || value.toString().length() > 60) {
            throw new IllegalArgumentException("Invalid quantity");
        }
    }
}

record ExactPrice(String currency, BigDecimal amount) {
    ExactPrice {
        if (!"USD".equals(currency) || amount == null) {
            throw new IllegalArgumentException("Invalid currency/amount");
        }
        // Illustrative bounds: 16 integer digits, up to 4 decimal digits.
        if (amount.signum() < 0
                || amount.compareTo(
                    new BigDecimal("9999999999999999.9999")) > 0) {
            throw new IllegalArgumentException("Amount out of range");
        }
        amount = amount.setScale(4, RoundingMode.UNNECESSARY);
    }
}
```

This illustrative domain schema is **intentionally scoped to USD**. `ExactQuantity.value.toString().length()` is a simple check for an already-parsed non-negative number; at the HTTP boundary, you must also limit string length **before calling `new BigInteger(text)`** to guard against massive inputs. For `BigDecimal`, bound digit count, exponent, and scale both before and after parsing—do not validate value only after an extreme exponent string has already been allocated.

### 11.2. Preserving Unit and Scale in Events

Suppose an order total event is published from MongoDB to a graph service:

```json
{
  "schemaVersion": 2,
  "eventId": "evt-104",
  "orderId": "ord-104",
  "amount": "19.9900",
  "currency": "USD",
  "amountScale": 4,
  "roundingPolicy": "NONE_AT_INGEST"
}
```

If Neo4j stores the amount in cents, the consumer converts it only when an explicit rounding rule to scale 2 exists or when trailing fractional digits are verified to be zero. `19.9900` converts cleanly to cents; `19.9990` must be rounded per policy or rejected—never naively truncated. Events should be versioned so consumers know field semantics when the schema evolves.

## 12. Common Mistakes

1. **Confusing `bigint` with `BigInteger`:** CQL `bigint` and BSON Int64 are signed 64-bit, unlike CQL `varint` and Java `BigInteger`.
2. **Using `double` for money:** `0.1 + 0.2` does not equal `0.3` exactly in binary floating point.
3. **Calling `new BigDecimal(double)` after passing through `double`:** Lost digits cannot be recovered.
4. **Sending large integers as JSON numbers to JavaScript frontends:** Sequential IDs outside the 53-bit safe range become indistinguishable.
5. **Converting `BigInteger` to `long` with `longValue()`:** Silently wraps/truncates instead of throwing.
6. **Treating BSON Decimal128 as unlimited decimal:** It is limited to 34 significant digits and a finite exponent range.
7. **Treating Redis ZSET scores as arbitrary integers:** Scores are floating-point doubles and cannot preserve every large integer.
8. **Treating Neo4j `FLOAT` as an exact decimal:** Use scaled integers or another model for exact currency.
9. **Storing large numbers as strings and using `ORDER BY`/lexicographical comparison:** `"100"` sorts before `"20"` even though 100 is greater than 20.
10. **Letting each service pick its own rounding rule:** Summing line-rounded values and rounding the sum can yield different totals.
11. **Failing to lock down unit/currency/scale:** `1999` alone does not tell you whether it means 1999 USD, 19.99 USD, or 1999 points.
12. **Failing to guard against special values and oversized inputs:** Floating-point/Decimal128 NaN/Infinity, extreme exponents, and million-digit strings can cause crashes or resource exhaustion.

## 13. Testing Precision, Range, and Round-Trips

A minimal test suite should verify both **numeric value** and **representation** according to the contract.

| Test | Input | Expected Result |
| --- | --- | --- |
| Java overflow | `Long.MAX_VALUE + 1` | Exact arithmetic detects the error |
| BigInteger beyond signed 64-bit | `9223372036854775808` | Cassandra `varint` preserves it; Mongo Int64 / Neo4j INTEGER / Redis INCRBY reject as native integer |
| JSON JavaScript safety | `9007199254740993` | Sent as string so clients do not lose digits |
| Exact decimal | `0.1 + 0.2` | `BigDecimal` from string yields `0.3` |
| Scale | `1.0` and `1.00` | Equal via `compareTo`, different scale via `equals` |
| Half-way rounding | `0.005` to scale 2 | `HALF_UP` and `HALF_EVEN` behave per contract, never assumed |
| Disallow rounding | `19.999` to scale 2 | `UNNECESSARY` throws exception |
| MongoDB Decimal128 | Decimal within 34 significant digits | Write/read and `BigDecimal` comparison show zero drift |
| MongoDB beyond Decimal128 | Value needing > 34 significant digits without rounding | Rejected or routed to declared alternative schema |
| Redis integer boundary | `INCRBY` of 1 from `Long.MAX_VALUE` | Receives overflow error; data does not wrap |
| Redis ZSET score | Two consecutive integers near `2^53` | Does not rely on score for exact large-integer identity |
| Cassandra varint/decimal | 40-digit integer and high-precision decimal | Round-trip preserves value via codec |
| Neo4j amountMinor | `1999` cents, `USD` | Reads back as `19.99` USD per schema |
| String numeric comparison | `"2"`, `"10"`, `"100"` | Demonstrates lexicographical order differs from numeric order |
| Unit conversion | USD ↔ cents or ms ↔ s | Explicit scale rule and overflow/precision checks |
| Input limits | Million-digit string or extreme exponent | Rejected early per bounds before excessive resource consumption |

### 13.1. Java Round-Trip Verification Example

```java
static void assertExact(BigDecimal expected, BigDecimal actual) {
    if (expected.compareTo(actual) != 0) {
        throw new AssertionError(
            "Expected " + expected.toPlainString() +
            ", actual " + actual.toPlainString()
        );
    }
}

// If scale is part of the contract, check as well:
// if (expected.scale() != actual.scale()) throw new AssertionError(...);

static void assertExact(BigInteger expected, BigInteger actual) {
    if (!expected.equals(actual)) {
        throw new AssertionError("Integer value changed");
    }
}
```

Comparing with `compareTo` suffices when only **numeric value** matters; when preserving exact representation (e.g., `19.9900` with scale 4) is required, also verify `scale` and canonical formatting. This is a business decision—there is no single comparison mode right for every scenario.

### 13.2. End-to-End Testing Before Schema Changes

When changing a field from `long` to `decimal` or `string`, test the entire pipeline: HTTP request → DTO → domain → driver → store → event → consumer → HTTP response. Easily overlooked places include JSON serializers, ORM/driver mappings, aggregations, hash/idempotency keys, caches, sorting, report exports, and frontend code.

Before migrating stored data, determine whether numbers previously stored in `double` still have an authoritative source from which to recover. Switching storage from `double` to `Decimal128` **does not automatically heal** digits that were already lost.

## 14. Design Exercise

**Context:** A Java e-commerce platform uses MongoDB for orders, Redis for caching and ranking, Cassandra for large measurement/counter series, and Neo4j for customer relationships and interaction history. The following data must be exchanged:

| Field | Example | Requirements |
| --- | --- | --- |
| `orderId` | `"00009223372036854775808"` | Preserve leading zeros; never used for arithmetic |
| `amount` | `"12345678901234567890.1234"` | Exact decimal, USD currency, up to 4 fractional digits |
| `eventCount` | `"123456789012345678901234567890123456789"` | Large integer, requires exact addition |
| `rankScore` | `0.875` | Floating-point acceptable if used only for ranking |
| `invoiceTotal` | `"19.9950"` | Invoiced to 2 decimal places per a defined rounding policy |

**Tasks:**

1. Choose the Java type for each field and explain why `long`, `BigInteger`, `BigDecimal`, `String`, or `double` is or is not suitable.
2. Choose the storage types for MongoDB, Redis, Cassandra, and Neo4j wherever each field must exist. Identify which fields **cannot** be stored as native numbers without losing values.
3. Design a JSON API specifying canonical format, validation, unit/scale, and error handling for out-of-range inputs.
4. Write at least five test cases: overflow, JSON safe integer, Decimal128 limit, Redis 53-bit score, and rounding before vs. after addition.
5. Contrast the policy for `rankScore` (approximate allowed) with `amount`/`eventCount` (exact required). If range filtering and numeric sorting are needed, design the appropriate index or store.

**Solution hints:** `orderId` should be a string; `amount` and `invoiceTotal` use `BigDecimal` in Java and MongoDB Decimal128 if within bounds; `eventCount` uses `BigInteger` in Java and Cassandra `varint`; Neo4j/Redis can store strings if only display is needed, though arithmetic/sorting will require separate solutions. For `rankScore`, `double`/ZSET score can suffice when the contract permits approximation. Never round `invoiceTotal` before knowing which calculation stage permits rounding.

## 15. Checklist Before Taking Numeric Types to Production

- [ ] Every field has documented min/max bounds, sign rules, unit/currency, and scale.
- [ ] `BigInteger` or `BigDecimal` is chosen when exactness is needed; primitive conversions use range-checked APIs.
- [ ] Rounding mode, rounding stage, and intermediate precision are explicitly defined.
- [ ] HTTP boundaries validate format, length, precision, scale, and exponents before parsing/computation.
- [ ] JSON contracts preserve large integers, exact decimals, and leading zeros where applicable.
- [ ] MongoDB stores `Decimal128` **only when** values stay within 34 significant digits and valid bounds.
- [ ] Redis integer commands stay within signed 64 bits; ZSET scores are never used as arbitrary-precision integers.
- [ ] Cassandra `varint`/`decimal` have resource limits, schemas, and matching query patterns enforced.
- [ ] Neo4j monetary values use scaled integers when within bounds, or an explicitly documented alternative schema.
- [ ] Numeric strings are kept distinct from native numerics regarding range filters, sorting, indexes, and aggregations.
- [ ] Round-trip tests run from request to response across all stores and event consumers.
- [ ] Schema migrations and legacy clients do not alter numeric meaning during expansion.

**Completion criteria:** For any numeric field, the designer must be able to state its **value range**, **required precision**, **unit and scale**, **rounding policy**, **Java/NoSQL types**, and **round-trip tests proving zero unintended data loss**. Writing down these six items before wiring up drivers prevents silent numerical drift and ensures the right data model from day one.
