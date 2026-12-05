# Monetary Values, Precision, and Preventing Data Loss

## 1. Why Is Money a Special Type Conversion Problem?

In **SPRING_DATA_COUCHBASE**, the data access layer maps Java entities to JSON documents, saves them via repositories or `CouchbaseTemplate`, queries them with SQL++, and may use reactive APIs. For item counts, floating-point approximations might occasionally be tolerable. For money, being off by even a few minor units can break payments, reconciliation, or refunds.

A monetary value **is not just a bare number**. At minimum, it requires:

- **Amount**.
- **Currency**, such as `VND`, `USD`, `JPY`, or `KWD`.
- **Unit/scale convention**, such as the smallest unit used and decimal places.
- **Rounding rules** when division is inexact.
- **Business semantics**: receivable, captured payment, refund, tax, fee, balance, or credit limit.

For example, `1000` VND and `1000` USD must never be summed directly as the same quantity. Similarly, `10.50` USD cannot be interpreted accurately if another system mistakes `10.50` for cents.

Lesson objectives:

1. Understand why `float`/`double` are unsuitable for exact monetary calculations.
2. Use `BigDecimal`, minor currency units, and a `Money` value object with clear semantics.
3. Choose a JSON contract sustainable across Java, Couchbase SDKs, SQL++, and non-Java clients.
4. Know how mapping works in Spring Data Couchbase and when custom converters/DTOs are needed.
5. Avoid precision loss during read/write, scale changes, large numbers passing through JavaScript, or multi-currency calculations.
6. Design indexes, migrations, round-trip tests, and concurrency controls with CAS/transactions when required.

## 2. JSON `number` Is Not Equivalent to an Exact Decimal Type

JSON has a `number` type, without specifying whether client memory stores it as `int`, `long`, `double`, or `BigDecimal`. All of the following are JSON numbers:

```json
{
  "count": 3,
  "price": 0.1,
  "total": 123456789012345,
  "taxRate": 0.075
}
```

Each JSON decoder can pick a different internal type. Java `double` is IEEE 754 binary floating point, `long` is a 64-bit integer, and `BigDecimal` represents decimals with an `unscaledValue` and `scale`. Information can be lost at **any boundary**:

```mermaid
flowchart LR
    A["Monetary math in Java"] --> B["Spring Data converter"]
    B --> C["Couchbase JSON"]
    C --> D["SQL++ / index"]
    C --> E["Other SDKs / JavaScript"]
    E --> F["API / reports"]
    D --> F
```

Typical errors:

- Using `double` to compute `0.1 + 0.2` and expecting exact `0.3`.
- Converting `BigDecimal` to `double` before serialization.
- Writing amounts in cents while a reader interprets them as dollars.
- Storing amounts as strings while SQL++ queries compare them lexicographically.
- Passing very large 64-bit integers through JavaScript `Number`, causing rounding.
- Reading amounts with a current exchange rate when historical transactions must retain the locked-in rate.

**Rule:** Java types, JSON representation, units, scale, calculation logic, and query patterns must form **one unified data contract**. Changing annotations on an entity alone is insufficient.

## 3. Why Are `float` and `double` Unsuitable for Money?

`float`/`double` represent numbers in binary. Many finite decimal fractions such as `0.1` have no finite binary representation.

```java
double subtotal = 0.1;
double fee = 0.2;

System.out.println(subtotal + fee);
// Usually prints 0.30000000000000004

System.out.println(subtotal + fee == 0.3);
// false
```

The issue is not Couchbase; it occurs before data ever reaches the server. Seeing `0.3` in JSON at one point does not prove subsequent calculations are exact.

A common mistake in business code:

```java
double amount = 19.99;
double total = amount * 3;
// Should not use total as the source for exact financial reconciliation.
```

For money, avoid using `float`/`double` as the canonical format for value objects, tax/fee calculations, or reconciliation records. Only convert to floating point at a **boundary that genuinely tolerates approximation**, such as a chart visualization, and never write that result back as an official monetary amount.

### 3.1. How Does `BigDecimal` Help?

`BigDecimal` operates on decimal values with explicit rounding rules. Construct it from a **string** or an integer with an explicit scale:

```java
import java.math.BigDecimal;

BigDecimal a = new BigDecimal("0.10");
BigDecimal b = new BigDecimal("0.20");

BigDecimal total = a.add(b);
System.out.println(total.toPlainString()); // 0.30
```

Avoid:

```java
BigDecimal unsafe = new BigDecimal(0.1);
// Holds the exact decimal value of the double approximation of 0.1.
```

`BigDecimal.valueOf(0.1)` generally yields a concise representation like `0.1` via `Double.toString`, yet the incoming `double` value may already have lost precision earlier. For amounts from APIs, databases, accounting files, or user input, prefer the **original decimal string** rather than passing through `double`.

### 3.2. `BigDecimal` Does Not Choose Rounding Policy on Its Own

`BigDecimal` executes arithmetic accurately for exact operations, but non-terminating divisions require explicit `scale`/`MathContext` and `RoundingMode`:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal share = new BigDecimal("10.00")
    .divide(new BigDecimal("3"), 2, RoundingMode.HALF_EVEN);
// 3.33
```

Splitting `10.00` into three parts is **not merely** producing three `3.33` shares; their sum is `9.99`, and the remaining `0.01` must be allocated according to an explicit policy. For multi-part payments or refunds, remainder allocation must follow audited rules.

## 4. Money Is a Value Object, Not Just a `BigDecimal`

Create `Money` carrying both amount and currency:

```java
import java.math.BigDecimal;
import java.util.Currency;
import java.util.Objects;

public record Money(BigDecimal amount, Currency currency) {

    public Money {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currency, "currency");
    }

    public Money add(Money other) {
        if (!currency.equals(other.currency())) {
            throw new IllegalArgumentException(
                "Cannot add different currencies");
        }
        return new Money(amount.add(other.amount()), currency);
    }
}
```

A strict system can also validate whether negatives are allowed, maximum scale, amount bounds, allowed currency lists, and exchange-rate rules. Be cautious with `Currency.getDefaultFractionDigits()`: some special codes lack standard fraction digits or historical rules change; avoid relying on an unverified default for all transactions.

### 4.1. Why Must Currencies Be Compared Too?

`Money(10.00, USD)` and `Money(10.00, EUR)` are **not financially equal**, even though their amounts match. When summing multi-currency orders, convert using a chosen FX rate and record the rate, lock-in timestamp, and rounding policy.

```java
Money usd = new Money(
    new BigDecimal("10.00"),
    Currency.getInstance("USD")
);

Money eur = new Money(
    new BigDecimal("10.00"),
    Currency.getInstance("EUR")
);

// usd.add(eur) throws IllegalArgumentException.
```

Value object invariants must be enforced **before writing** and revalidated **when reading** documents produced by SDKs, imports, or other systems.

### 4.2. `equals` and `compareTo` on `BigDecimal`

Two `BigDecimal` instances can share the same numeric value while differing in scale:

```java
BigDecimal x = new BigDecimal("10.0");
BigDecimal y = new BigDecimal("10.00");

System.out.println(x.equals(y));      // false
System.out.println(x.compareTo(y));   // 0
```

- `equals` checks both value and scale.
- `compareTo` compares numeric value only.

If the system must preserve the exact original display distinction between `10.0` and `10.00`, treat scale as meaningful data. If you only need numeric comparison within one currency, normalize scale or use numeric comparison per your contract. Never call `stripTrailingZeros()` arbitrarily if input formatting/auditing must be preserved.

## 5. Three Strategies for Storing Money in Couchbase JSON

Depending on integration and query requirements, three strategies are common.

### 5.1. Strategy A — Minor-Unit Integer

For example, `19.99` USD stored as `1999` cents:

```json
{
  "amount_minor": 1999,
  "currency": "USD",
  "minor_unit_scale": 2
}
```

With JPY, which typically has no fractional digits:

```json
{
  "amount_minor": 1999,
  "currency": "JPY",
  "minor_unit_scale": 0
}
```

Both documents contain `1999`, yet the amounts in major units are `19.99` USD and `1999` JPY respectively. The `minor_unit_scale` field makes the **unit convention** an explicit, verifiable part of the contract.

Advantages:

- Exact integer addition/subtraction provided values stay within range.
- Convenient for SQL++ range queries and indexing on JSON numbers.
- No binary floating-point error from representing decimals.

Limitations:

- `minor_unit_scale` and currency must be agreed across all clients.
- `long` is bounded by `-9_223_372_036_854_775_808` to `9_223_372_036_854_775_807`.
- A JavaScript client using `Number` cannot represent all `long` integers exactly.
- If scale varies by product, currency regulation, or version, data must be versioned and migrated cleanly.
- Integers cannot natively represent unrounded divisions or rates.

This is typically a strong choice for **settled monetary amounts** with well-defined minor units fitting within the chosen integer range.

### 5.2. Strategy B — Decimal Number as a JSON String

Example:

```json
{
  "amount_decimal": "19.99",
  "currency": "USD"
}
```

Advantages:

- Preserves **decimal text and scale** per contract; avoids forcing clients to decode into `double`.
- Fits high-precision values, FX rates requiring exact decimals, or auditing original fractional precision.
- Java can reconstruct values with `new BigDecimal(amountString)`.

Limitations:

- SQL++ treats `amount_decimal` as a **string**, not a number.
- Lexicographical string comparison **differs** from numeric comparison: `"100"` sorts before `"20"`.
- Numeric range queries/sums require a secondary numeric representation or verified conversion and corresponding index.
- Malformed strings like `"1,000.00"`, `"19.99 USD"`, or `"NaN"` must be rejected under an agreed format.

If frequent numeric filtering is needed, you can store both the **exact source field** and a query-friendly numeric field, clearly specifying which is the source of truth, who keeps both in sync, and how consistency is checked.

### 5.3. Strategy C — JSON Decimal Number

Example:

```json
{
  "amount": 19.99,
  "currency": "USD"
}
```

This is valid JSON syntax, but **does not guarantee exact decimal round-trips across all serializers, SDKs, and languages**. If a client decodes the number into `double` and converts back to `BigDecimal`, value or scale can shift. JSON numbers also carry no explicit `scale` metadata.

JSON numbers can suit quantities or approximate metrics; if used for money in a controlled system, **measure and test the exact serialization/deserialization paths, SQL++, and other clients** against business limits rather than assuming identical behavior across versions.

### 5.4. Decision Matrix

| Criterion | Integer Minor Units | Decimal String | JSON Decimal Number |
| --- | --- | --- | --- |
| Monetary exactness within contract bounds | Excellent when integer/scale are right | Excellent when parsing decimal from string | Depends on codec and read/write paths |
| Numeric range queries | Convenient | Not directly on string type | Syntactically convenient; check precision |
| Preserving exact `19.990` formatting | No, unless extra metadata stored | Possible if string is not normalized | Not guaranteed |
| JavaScript `Number` compatibility | Watch large integers | Preserves string without digit loss | Watch floating-point error |
| Multi-currency control | Good when storing currency + scale | Good when storing currency + format | Needs separate currency/scale metadata |
| Migration required when changing representation | Yes | Yes | Yes |

**Default recommendation:** for reconciled monetary amounts with a smallest unit, use **integer minor units + currency + explicit scale** or a verified decimal string contract. Never pick a format simply because it makes the Java entity syntax shorter.

## 6. Converting `BigDecimal` ↔ Minor Units Without Silent Rounding

Enforce a rule: input is accepted only if it represents an **exact** multiple of the currency's scale. In Java:

```java
import java.math.BigDecimal;

public final class MinorUnits {
    private MinorUnits() {}

    public static long toMinorUnitsExact(
            BigDecimal amount, int scale) {
        if (scale < 0 || scale > 18) {
            throw new IllegalArgumentException("Invalid scale");
        }
        return amount.movePointRight(scale).longValueExact();
    }

    public static BigDecimal fromMinorUnits(
            long minorUnits, int scale) {
        if (scale < 0 || scale > 18) {
            throw new IllegalArgumentException("Invalid scale");
        }
        return BigDecimal.valueOf(minorUnits, scale);
    }
}
```

Examples:

```java
long usdMinor = MinorUnits.toMinorUnitsExact(
    new BigDecimal("19.99"), 2
); // 1999

BigDecimal usd = MinorUnits.fromMinorUnits(usdMinor, 2);
// 19.99

long jpyMinor = MinorUnits.toMinorUnitsExact(
    new BigDecimal("1999"), 0
); // 1999
```

If an amount has extra decimal places unrepresentable at the chosen scale:

```java
MinorUnits.toMinorUnitsExact(
    new BigDecimal("19.999"), 2
);
// ArithmeticException: has fractional part smaller than accepted unit.
```

This approach **never rounds silently**. When rounding is required by business logic, isolate it as an explicitly named and audited step:

```java
import java.math.RoundingMode;

BigDecimal input = new BigDecimal("19.995");
BigDecimal rounded = input.setScale(2, RoundingMode.HALF_EVEN);
// 20.00 under HALF_EVEN.

long minor = MinorUnits.toMinorUnitsExact(rounded, 2);
// 2000
```

`RoundingMode.HALF_EVEN` is only an example, **not** a universal rule across all countries, banks, or transaction types. Taxes, fees, discounts, and refunds need dedicated policies often governed by legal/operational rules.

### 6.1. Scale Source Is a Business Decision

Java's `Currency.getDefaultFractionDigits()` reports standard fractional digits for a currency code, which is not always sufficient for every domain:

- VND/JPY commonly operate in major units with zero decimal places; USD commonly uses 2; KWD commonly uses 3.
- Some special codes return an undefined scale.
- A system may use higher precision for **internal unit prices** or **FX rates** than for actual settlement units.
- Historical records may reflect older rules if a currency policy changed.

Therefore, define a **scale policy by currency, product, and effective date**, rather than letting every service call `Currency.getDefaultFractionDigits()` ad hoc and persist inconsistent formats.

## 7. Explicit Persistence Entity Design for Spring Data Couchbase

To avoid depending on how each framework version defaults `BigDecimal` to number or string, store **integer minor units** directly in the entity:

```java
package com.example.payments;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
public record PaymentDocument(
    @Id String id,
    @Field("amount_minor") long amountMinor,
    @Field("currency") String currency,
    @Field("minor_unit_scale") int minorUnitScale,
    @Field("payment_status") String paymentStatus,
    @Version Long version
) {}
```

Suppose an order payment is constructed:

```java
PaymentDocument payment = new PaymentDocument(
    "payment::1001",
    MinorUnits.toMinorUnitsExact(
        new java.math.BigDecimal("19.99"), 2),
    "USD",
    2,
    "CAPTURED",
    null
);
```

Illustrative JSON body:

```json
{
  "_class": "com.example.payments.PaymentDocument",
  "amount_minor": 1999,
  "currency": "USD",
  "minor_unit_scale": 2,
  "payment_status": "CAPTURED"
}
```

Explanation:

- `@Id` manages document key `payment::1001`, without requiring an `id` field in the body.
- `@Field` fixes stable stored names for SQL++/indexes to reference.
- `@Version` enables optimistic locking via CAS; it is neither a monetary field nor a schema version.
- `_class` illustrates the type hint under standard settings, which may differ when using `@TypeAlias`/type mappers.
- Expiry/TTL is Couchbase metadata; it never becomes a monetary property just because it is numeric.

Persistence entities can be converted at the boundary into domain `Money`. Separating the domain model from the persistence record ensures JSON field names and types are **explicitly defined**.

### 7.1. Mapper Between Domain `Money` and Record

```java
import java.math.BigDecimal;
import java.util.Currency;

Money fromRecord(PaymentDocument p) {
    Currency c = Currency.getInstance(p.currency());
    int expectedScale = configuredScaleFor(c, p.id());
    if (p.minorUnitScale() != expectedScale) {
        throw new IllegalStateException("Scale does not match contract");
    }
    BigDecimal amount = BigDecimal.valueOf(
        p.amountMinor(), p.minorUnitScale());
    return new Money(amount, c);
}
```

`configuredScaleFor` is a **domain method the application must implement** to look up the chosen scale policy (e.g., by payment type or version), not a built-in Java/Spring Data API. If historical rules must be supported, do not blindly apply the **current scale** to all past transactions; check against the policy/version valid when written.

## 8. When Is `CouchbaseCustomConversions` Needed for a Monetary Value?

If the system chooses JSON strings and still wants the entity property to use a dedicated domain type, declare a value object:

```java
import java.math.BigDecimal;
import java.util.Objects;

public record ExactDecimal(BigDecimal value) {
    public ExactDecimal {
        Objects.requireNonNull(value, "value");
    }
}
```

And bidirectional converters between `ExactDecimal` and string:

```java
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.ReadingConverter;
import org.springframework.data.convert.WritingConverter;

@WritingConverter
public final class DecimalWritingConverter
        implements Converter<ExactDecimal, String> {

    @Override
    public String convert(ExactDecimal source) {
        return source.value().toPlainString();
    }
}

@ReadingConverter
public final class DecimalReadingConverter
        implements Converter<String, ExactDecimal> {

    @Override
    public ExactDecimal convert(String source) {
        return new ExactDecimal(new BigDecimal(source));
    }
}
```

When using `AbstractCouchbaseConfiguration`, register them via:

```java
@Override
protected void additionalConverters(List<Object> converters) {
    converters.add(new DecimalWritingConverter());
    converters.add(new DecimalReadingConverter());
}
```

This override belongs in the active Couchbase configuration class; import `java.util.List` and verify repositories/templates use that conversions bean.

**Key distinction:** the `ExactDecimal ↔ String` converter converts **a single property's value**. If JSON requires both `currency` and `amount_decimal` as sibling top-level fields, use an appropriate persistence DTO/mapper or a verified root mapping; do not expect a single-value converter to split into two fields automatically.

A type-wide `Converter<BigDecimal, Double>` is a dangerous choice for money: it risks precision loss, affects multiple entities, and conflicts with built-in converters. Whenever possible, use dedicated domain types and an agreed representation.

### 8.1. Do Not Assume Every Default `BigDecimal` Shares the Same JSON Representation

Different versions of Spring Data Couchbase, SDKs, and codecs may route `BigDecimal` through different conversion paths. Never assert that every `BigDecimal` property always defaults to a JSON number or always defaults to a string. For exact monetary data:

1. Lock down the contract (minor-unit integer/decimal string or a verified format).
2. Inspect the converters actually registered in the application.
3. Write to a `CouchbaseDocument` and verify the actual value type.
4. Persist via repository/template, read raw JSON via SDK, and round-trip.
5. Test with a client in another language if the system spans multiple services.

## 9. Precision Across JavaScript and Other Clients

Java `long` covers a wider integer range than JavaScript `Number` can represent exactly. In JavaScript, integers in `-(2^53 - 1)` to `2^53 - 1` are represented exactly by `Number`. A risky example:

```json
{
  "amount_minor": 9007199254740993,
  "currency": "USD",
  "minor_unit_scale": 2
}
```

A client decoding this number into JavaScript `Number` can round it to another number; if it writes the JSON back, the data is altered even though the business logic performed no arithmetic.

Options:

- Enforce amount caps so integers always remain within the safe range of **all** clients.
- If huge integers are required, store the numeric value as a **decimal string** per contract and parse with a big-integer/decimal type on the client.
- Use a dedicated encoding or multi-part object with a shared serializer contract across services.
- Verify how other SDKs handle large JSON numbers before exchanging financial data.

**Do not conflate** JavaScript `Number` risks with concluding that every Couchbase Server JSON handler rounds the same way. Data loss can occur in an intermediate client, query pipeline, serializer, or report exporter; isolate the exact boundary causing loss.

### 9.1. Scale and Display Data Are Also Information

`"19.990"` and `"19.99"` have equal decimal values but different trailing digits. If you must prove the **exact original input** or reconcile user-entered records, store the original input/metadata as needed.

Never treat UI locale formatting as the source of truth for amounts. UIs may render thousand separators and decimal commas depending on locale, whereas JSON contracts should use a neutral format such as a dot-decimal string with no grouping separators.

## 10. Taxes, Fees, Discounts, and Remainder Allocation

Storage precision cannot rescue faulty arithmetic when **computing amounts**. Common situations:

- Orders with multiple line items.
- Calculating tax per line item versus on the invoice total can round differently.
- Percentage discounts need allocation across line items.
- Partial refunds must ensure the sum of refunded parts equals the refundable amount.

Define operation order and rounding points clearly.

### 10.1. Illustrative Calculation and Rounding Rule

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal subtotal = new BigDecimal("99.99");
BigDecimal rate = new BigDecimal("0.075");

BigDecimal rawTax = subtotal.multiply(rate);
// 7.49925

BigDecimal chargedTax =
    rawTax.setScale(2, RoundingMode.HALF_UP);
// 7.50
```

Note `HALF_UP` is only illustrative. Systems need rules tailored to markets, contracts, tax laws, and payment partners.

Rounding each item before summing can produce a different total than summing all items and rounding once. Explicitly decide **at which level rounding happens** and store sufficient audit evidence (tax basis, rate, rounding rule, finalized amounts).

### 10.2. Splitting Money Into Multiple Shares

Splitting `10.00` USD into three equal parts cannot yield three identical cent amounts. One minor-unit integer approach:

```java
long totalCents = 1000L;
long portions = 3L;
long base = totalCents / portions;     // 333
long remainder = totalCents % portions; // 1

long first = base + 1; // 334
long second = base;    // 333
long third = base;     // 333

assert first + second + third == totalCents;
```

The policy "add remainder to the first share" is a business decision. Proportional allocation or fairness rules may be needed, provided the parts always sum to the original total and the result is recorded clearly.

## 11. SQL++ Queries with Minor-Unit Amounts

Suppose documents in bucket `shop`, scope `billing`, collection `payments` have body:

```json
{
  "amount_minor": 1999,
  "currency": "USD",
  "minor_unit_scale": 2,
  "payment_status": "CAPTURED"
}
```

Query USD payments of at least `10.00` USD, i.e., `1000` minor units:

```sql
SELECT META(p).id AS paymentId,
       p.currency,
       p.amount_minor,
       p.minor_unit_scale
FROM `shop`.`billing`.`payments` AS p
WHERE p.currency = "USD"
  AND p.amount_minor >= 1000
  AND p.payment_status = "CAPTURED"
ORDER BY p.amount_minor;
```

An illustrative index for a workload filtering currency, status, and amount range:

```sql
CREATE INDEX ix_payments_currency_status_amount
ON `shop`.`billing`.`payments`(
    currency,
    payment_status,
    amount_minor
);
```

Real indexes must be evaluated via `EXPLAIN`, selectivity, `ORDER BY`, and query frequency. Java converters do not create indexes automatically. SQL++ operates on **stored JSON types** and does not understand Java's `Money`.

### 11.1. Do Not Compare Decimal Strings as Numbers

With JSON:

```json
{"amount_decimal": "100"}
```

and:

```json
{"amount_decimal": "20"}
```

Lexicographical comparison sorts `"100"` before `"20"`. When range queries or sums are needed, maintain a normalized numeric field or an appropriate verified conversion mechanism. Calling a string-to-number conversion function inside `WHERE` can affect plain index usability on the string field. Depending on workload, consider an **expression index** or a dedicated minor-unit integer field.

### 11.2. Aggregations Must Group by Currency and Scale

Never sum USD and JPY into a unitless total:

```sql
SELECT p.currency,
       p.minor_unit_scale,
       SUM(p.amount_minor) AS totalMinor
FROM `shop`.`billing`.`payments` AS p
WHERE p.payment_status = "CAPTURED"
GROUP BY p.currency, p.minor_unit_scale;
```

Results must be read as totals grouped by **currency and scale**. If data mixes multiple scales for the same currency, convert appropriately before reporting a total. For very large totals, evaluate precision/overflow on the server, codec, and receiving client; never assume `SUM` automatically guarantees financial exactness across every dataset.

If cross-currency totals are needed, apply an explicit FX rate policy and record source amounts, source currencies, applied rate, lock-in time, target currency, and rounding rule.

### 11.3. Auditing Malformed Data Types

```sql
SELECT META(p).id AS paymentId,
       TYPE(p.amount_minor) AS amountType,
       TYPE(p.currency) AS currencyType,
       p.minor_unit_scale
FROM `shop`.`billing`.`payments` AS p
WHERE p.amount_minor IS MISSING
   OR p.currency IS MISSING
   OR TYPE(p.amount_minor) != "number"
   OR TYPE(p.currency) != "string";
```

`MISSING` denotes an absent field, distinct from JSON `null`. When reading into entities, validate missing fields, nulls, and wrong types; never assume every document was created by your repository.

## 12. Do Not Equate Prices, Balances, and Integer Updates

Prices and payment amounts may both use integer fields, yet **update semantics** differ:

- **List price**: typically superseded by a new version with change auditing.
- **Payment record**: should be recorded as a stateful event/record, avoiding silent edits to finalized amounts.
- **Account balance**: must account for concurrent transfers, refunds, fees, and total-balance invariants.
- **Counter**: suitable for counting events; does not become a financial ledger merely by being an integer.

If two requests read a balance simultaneously and compute `balance - amount`, blind overwrites cause discrepancies. `@Version`/CAS detects concurrent modifications on a single document, but does not automatically verify multi-account transfer invariants.

For changes spanning **multiple documents**, application-level Couchbase transactions or controlled ledger/idempotency designs may be required. A `@WritingConverter` does not create transactions or enforce financial invariants.

### 12.1. TTL Is Not a Financial Record Retention Policy

TTL/expiry suits sessions or temporary caches. For payments, refunds, or auditable records, never apply arbitrary expiry simply because `@Document(expiry=...)` is convenient. Retention durations depend on business and compliance obligations, independent of currency representation.

## 13. Managing Concurrent Updates with CAS and Idempotency

In Couchbase, every document has a server-managed CAS value. When an application uses Spring Data's `@Version`, optimistic locking can rely on CAS to detect whether an entity changed since being read.

General workflow:

```text
1. Read the current payment document and CAS/version.
2. Validate status and allowed business transition.
3. Create new status, keeping committed amount/currency intact.
4. Perform conditional write using CAS/version.
5. On conflict, re-read and re-evaluate business rules before retrying.
```

Never blindly retry an external payment action (charge/refund) merely because of a CAS conflict: you risk charging the payment gateway twice. Use an idempotency key and reconcile external side effects.

Many Couchbase APIs provide single-document KV mutations, which do not fully protect multi-step, multi-document business operations. Use transactions or consistency strategies matching system requirements, and test behavior under failure scenarios.

## 14. Migration: From `double price` to an Exact Money Contract

Suppose the legacy system stored:

```json
{
  "price": 19.99,
  "currency": "USD"
}
```

The new schema desires:

```json
{
  "schema_version": 2,
  "amount_minor": 1999,
  "currency": "USD",
  "minor_unit_scale": 2
}
```

This changes the **JSON type, field names, and unit rules**. Simply changing the Java field from `double` to `long` will not automatically convert legacy documents accurately.

### 14.1. Controlled Migration Steps

1. **Audit**: find JSON `number`, `string`, missing fields, invalid currencies, negative prices, previously rounded values, and all write code paths.
2. **Finalize target contract**: field names, per-currency scales, rounding policy, allowed ranges, and large-number representation.
3. **Assess recoverability**: if values were previously rounded by `double`, exact original amounts cannot always be recovered. Reconcile against authoritative sources such as invoices or payment providers.
4. **Build compatible readers**: distinguish V1/V2 schemas without guessing units from digit counts.
5. **Switch writers**: new services write V2; align SDK clients, ETL, and reports.
6. **Backfill**: migrate in batches with strict validation, CAS-guarded retries, error logging, and per-currency aggregate reconciliation.
7. **Update SQL++/indexes**: ensure V2 queries do not silently drop V1 documents.
8. **Retire V1 readers** once metrics are reconciled and rollback plans are verified.

**Crucial:** migration output must be reconciled against authoritative records, not merely by confirming `BigDecimal` reads back the same string.

### 14.2. Do Not "Fix" Legacy Data by Rounding Everything to Two Decimals

Suppose V1 contains `price=19.999`. It could be bad data needing cleanup, or an **internal unit price more precise than cents** before multiplying by quantity and rounding at invoice level. Calling `setScale(2)` and overwriting erases information. Before migrating, clarify what the value represents: unit price, settled payment amount, or exchange rate.

Likewise, VND does not automatically share the same scale in every system; internal pricing may use finer units than settlement currency. Tie the target schema to actual business definitions and history.

## 15. Round-Trip Testing and Reconciliation

### 15.1. Testing Minor-Unit Integer Conversion

```java
BigDecimal original = new BigDecimal("123456.78");
long minor = MinorUnits.toMinorUnitsExact(original, 2);
BigDecimal restored = MinorUnits.fromMinorUnits(minor, 2);

assert minor == 12345678L;
assert original.compareTo(restored) == 0;
```

Also test:

- `0`, `-0.01`, negative refunds, and signed amounts per policy.
- `1.00`, `1.0`, and `1` with expected scale.
- Sub-unit values such as `0.001` USD at scale 2.
- Very large amounts triggering `longValueExact()` overflow.
- Currencies with scales 0, 2, 3, and unsupported currency codes.
- Data read from JSON numbers/strings violating the contract.

### 15.2. Testing Mapping in Spring Data Couchbase

With a Spring-configured `converter` bean:

```java
PaymentDocument payment = new PaymentDocument(
    "payment::1001", 1999L, "USD", 2, "CAPTURED", null
);

CouchbaseDocument target = new CouchbaseDocument();
converter.write(payment, target);

System.out.println(target.export());
// Verify amount_minor is a number and currency is a string.

PaymentDocument restored =
    converter.read(PaymentDocument.class, target);
```

This is an in-method test example, writing nothing to the server. When using `@Version`, also test real save/read cycles via repository/template to verify CAS; do not expect a `CouchbaseDocument` round-trip alone to simulate all server metadata.

### 15.3. Multi-Client Integration Tests

| Scenario | What to Verify |
| --- | --- |
| Repository writes, SDK reads | JSON body has right types, units, and currency. |
| SDK writes, repository reads | Entity/validation decodes amount and scale properly. |
| JavaScript reads large numbers | No precision loss, or data is kept as strings. |
| SQL++ filters amounts | Query uses right numeric field and index. |
| SQL++ aggregates | Does not mix currencies/scales or exceed precision bounds. |
| Mixed V1/V2 | Reader handles or flags records needing migration. |
| Two concurrent writes | CAS/idempotency prevents overwriting invalid state. |
| Refund/charge retry | External side effect is not duplicated unintentionally. |
| Different locales | Input/serialization does not depend on UI commas or dots. |
| Application rollback | Legacy clients have an explicit policy for new schemas. |

## 16. Monetary Discrepancy Diagnostic Table

| Symptom | Possible Causes | Resolution |
| --- | --- | --- |
| `0.1 + 0.2` does not equal `0.3` | Using `double` | Move official calculations to `BigDecimal` or integer minor units. |
| `new BigDecimal(0.1)` contains extra digits | Constructed from binary double | Parse original decimal string; never pass through `double`. |
| Amount read from JSON has wrong scale | `minor_unit_scale` omitted or inconsistent | Fix scale by currency/version and validate on read. |
| 19.99 USD becomes 1999 USD | Mixing up major/minor units | Use clear field names and exact conversion checks. |
| Large integer changes after another SDK | Passed through JavaScript `Number` or imprecise codec | Enforce range caps or use decimal string/safe encoding. |
| SQL++ sorts `"100"` less than `"20"` | Strings compared lexicographically | Query on numeric field or use appropriate conversion/index. |
| Revenue total makes no sense | Summing across currencies/scales | Group by currency/scale and convert with audited FX rates. |
| Cent discrepancy across line items | Rounding at inconsistent steps | Lock down rounding policy and remainder allocation rules. |
| `.000` lost after read/write | Scale normalized or converted to number | Store original input/scale when formatting is meaningful. |
| Reading V1 documents fails | V1 JSON is decimal number, V2 is minor-unit integer | Use read compatibility, migration, and reconciliation. |
| Two balance updates overwrite each other | Missing CAS/transaction/idempotency | Design atomicity matching business scope. |
| Custom converter never invoked | Not registered in `CouchbaseCustomConversions` | Check `additionalConverters` and actual repository bean. |

Effective debugging path: **original input → math and rounding → value object → converter → `CouchbaseDocument` → JSON on server → SQL++/other SDKs → domain object after read**. Pinpoint the first boundary where discrepancy occurs before modifying schemas.

## 17. Comprehensive Practice Exercises

### Exercise 1 — Comparing `double`, `BigDecimal`, and Minor Units

Compare addition using `0.10` and `0.20`. Test `new BigDecimal(0.1)` versus `new BigDecimal("0.1")`. Implement `toMinorUnitsExact` for USD and JPY, and verify that `19.999` USD is rejected without a rounding policy.

### Exercise 2 — Storing Payments in Minor Units

Create `PaymentDocument` with `amount_minor`, `currency`, and `minor_unit_scale`. Persist via repository, read raw JSON via SDK, read back into Java, and verify amount/currency against domain rules. Test documents missing currency and JSON with `amount_minor` as a string.

### Exercise 3 — Tax Calculation and Remainder Allocation

Given three payable items, decide when to round and how to allocate leftover cents. Prove the child amounts sum to the invoice total in minor units; persist the rounding rule so reconciliation results are reproducible.

### Exercise 4 — Queries and Indexes

In a test collection, create payments in USD, VND, and KWD with differing scales. Run amount range queries and group by currency and scale. Compare querying on a decimal string versus a numeric field. Inspect `EXPLAIN` to evaluate indexes.

### Exercise 5 — Migration and Concurrency

Prepare V1 data storing amounts as JSON decimal numbers and V2 data storing minor units. Outline a batched migration with auditing and CAS; note which V1 values cannot be restored exactly. Simulate two writers updating the same payment and explain how idempotency prevents double charges/refunds.

### Self-Check Questions

1. Why is `BigDecimal` preferred over `double` for monetary calculations?
2. Why does `new BigDecimal(0.1)` differ from `new BigDecimal("0.1")`?
3. How do `BigDecimal.equals` and `compareTo` behave on `10.0` and `10.00`?
4. Do `1999` minor units of USD and JPY represent the same major-unit amount?
5. When does `longValueExact()` throw an error, and why is that helpful?
6. Why do decimal strings preserve precision while complicating SQL++ range queries?
7. Why must you not assume all JSON SDKs handle `BigDecimal` identically?
8. Which integers can lose precision when passing through JavaScript `Number`?
9. What information must be stored when converting from one currency to another?
10. How do `minor_unit_scale` and `schema_version` differ in meaning?
11. Why must aggregations group by currency and scale when summing?
12. Why does converting a JSON `price` field not automatically prevent concurrent overwrites?
13. How do `@Version`/CAS and transactions help a payment workflow?
14. Why can migrating from `double` fail to always recover the original monetary amount?
15. Why should automatic TTL not be used for long-term reconciliation records?
16. When must you test repository, direct SDK, and SQL++ together for the same payment record?

## References

- [Spring Data Couchbase — Modeling Entities](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): entity mapping, fields, type information, and JSON data.
- [Spring Data Couchbase — Custom Conversions](https://docs.spring.io/spring-data/couchbase/reference/data-commons/custom-conversions.html): explicit conversion, read/write direction, and registering converters.
- [Couchbase Server — SQL++ Data Types](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/datatypes.html): `number`, `string`, `NULL`, and `MISSING` representations.
- [Couchbase Server — SQL++ Aggregate Functions](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/aggregatefun.html): aggregations over stored data.
- [Couchbase Server — CREATE INDEX](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/createindex.html): indexes on currency, status, and amount fields.
- [Couchbase Java SDK — JSON Modelling](https://docs.couchbase.com/java-sdk/current/howtos/json.html): serializers, JSON data model, and read/write paths.
- [Java SE — BigDecimal API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/math/BigDecimal.html): precision, scale, `longValueExact`, rounding, and operations.
- [Java SE — Currency API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Currency.html): currency codes and default fraction digits.

> **Remember:** For money, lock down **amount + currency + scale + rounding rules** before picking a storage type. Use exact decimal arithmetic or integer minor units to avoid uncontrolled rounding error, verify JSON round-trips across all clients, and manage migrations/concurrency as part of the data contract rather than secondary converter details.
