# BigDecimal, Precision, Scale, and Monetary Accuracy

In Java applications using Hibernate to persist relational data, currency is a classic case requiring **exact decimal representation**, **explicit rounding rules**, and **appropriate database column types**. An amount of `19.99`, a tax rate of `0.075`, or a balance of `1000000.00` must never be altered simply because `double` was chosen, because the database rounded implicitly, or because `precision` and `scale` were misdeclared.

Three core concepts in this article:

- **`BigDecimal`**: Java's exact decimal number type, suitable for representing monetary amounts and decimal arithmetic.
- **`precision`**: the number of significant digits in a `BigDecimal` value, or the total digit limit in a SQL `DECIMAL(p, s)`/`NUMERIC(p, s)` column; these two contexts must be distinguished.
- **`scale`**: the number of decimal places; in SQL `DECIMAL(p, s)` it is typically the maximum digits to the right of the decimal point, whereas in `BigDecimal` it is part of the value representation and can be negative.

This knowledge applies to `@Column(precision = ..., scale = ...)`, `NUMERIC`/`DECIMAL`, JDBC, arithmetic operations, taxes/fees, currency conversion, validation, and transactions.

## 1. Why Are `double` and `float` Not the Default Choice for Money?

`float` and `double` represent numbers in **binary floating-point**. Many familiar decimal fractions, such as `0.1` and `0.2`, have no finite binary representation and must be approximated.

```java
double a = 0.1;
double b = 0.2;

System.out.println(a + b); // 0.30000000000000004
System.out.println((a + b) == 0.3); // false
```

Tiny errors can accumulate during aggregations, fee allocations, reconciliation, equality checks, or rounding at sensitive thresholds. The problem lies in the **representation**, not a bug in Hibernate or JDBC.

```java
import java.math.BigDecimal;

BigDecimal a = new BigDecimal("0.1");
BigDecimal b = new BigDecimal("0.2");

System.out.println(a.add(b)); // 0.3
System.out.println(a.add(b).compareTo(new BigDecimal("0.3")) == 0); // true
```

`BigDecimal` stores a decimal value as an integer without a fractional part (*unscaled value*) and a scaling factor (*scale*). Consequently, a value constructed from a decimal string represents **the exact digits in that string**.

This does not mean every calculation has a finite representation: `1 / 3` still has an infinite decimal expansion, so **division/rounding rules must be chosen**. `BigDecimal` gives the application control over error; it does not define accounting policies by itself.

## 2. Inside BigDecimal: Unscaled Value and Scale

Java's representation formula:

\[
\text{value} = \text{unscaledValue} \times 10^{-\text{scale}}
\]

Examples:

| Input String | `unscaledValue()` | `scale()` | `precision()` | Value |
| --- | ---: | ---: | ---: | ---: |
| `"123.45"` | 12345 | 2 | 5 | 123.45 |
| `"123.4500"` | 1234500 | 4 | 7 | 123.4500 |
| `"0.0010"` | 10 | 4 | 2 | 0.0010 |
| `"1000"` | 1000 | 0 | 4 | 1000 |
| `"1E+3"` | 1 | -3 | 1 | 1000 |
| `"0.00"` | 0 | 2 | 1 | 0.00 |

```java
BigDecimal value = new BigDecimal("123.4500");

System.out.println(value.unscaledValue()); // 1234500
System.out.println(value.scale());         // 4
System.out.println(value.precision());     // 7
System.out.println(value.toPlainString()); // 123.4500
```

`BigDecimal` is **immutable**: methods like `add()`, `multiply()`, `setScale()`, or `stripTrailingZeros()` create and return a new object without modifying the original instance.

```java
BigDecimal price = new BigDecimal("10.00");

price.add(new BigDecimal("2.00"));
System.out.println(price); // 10.00: unchanged

price = price.add(new BigDecimal("2.00"));
System.out.println(price); // 12.00
```

### 2.1. Scale Can Be Negative

`new BigDecimal("1E+3")` represents `1000` with `scale = -3`. Similarly, `new BigDecimal("1000.00").stripTrailingZeros()` can yield a value equivalent to `1E+3` with a negative scale.

In monetary code, **never assume `scale()` is always 0 or positive**, and do not equate the numeric value with the string printed by `toString()`. If you want a string without scientific notation, use `toPlainString()`; if you need exactly two decimal places, set the scale intentionally before outputting.

### 2.2. Value Precision Differs from Column Precision

For `new BigDecimal("0.0010")`, `precision()` returns `2` because the unscaled representation `10` has two significant digits, even though the string shows four digits after the decimal point.

When a column is declared `DECIMAL(19, 4)`, `19` is the **total digit limit** in the SQL type, not a requirement that every Java value stored in the column have `BigDecimal.precision() == 19`.

Keep these separate:

- `value.precision()`: precision of **a specific existing value**.
- `MathContext.precision`: limit on significant digits an arithmetic operation may return.
- SQL `DECIMAL(p, s)` or `@Column(precision=p, scale=s)`: characteristics of the **database column** being mapped.

These are three distinct purposes sharing the same word *precision*.

## 3. What Do SQL DECIMAL(p, s) and NUMERIC(p, s) Mean?

Under standard SQL usage:

- `p` (*precision*) = total number of digits in the stored value.
- `s` (*scale*) = number of digits to the right of the decimal point.
- With `0 <= s <= p`, at most `p - s` digits in the integer part.

Example:

```sql
CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    unit_price DECIMAL(19, 4) NOT NULL,
    currency_code CHAR(3) NOT NULL
);
```

According to common SQL rules, the `unit_price DECIMAL(19, 4)` column has:

```text
Total digits:            19
Fractional digits:        4
Integer digits:          15

Maximum positive limit under configuration:
999999999999999.9999
```

Some column selection examples:

| Definition | Integer Digits | Fractional Digits | Illustrative Scenario |
| --- | ---: | ---: | --- |
| `DECIMAL(10, 2)` | 8 | 2 | Retail prices within moderate monetary ranges |
| `DECIMAL(19, 2)` | 17 | 2 | Large monetary amounts stored to cents |
| `DECIMAL(19, 4)` | 15 | 4 | Unit prices needing four decimal places |
| `DECIMAL(9, 6)` | 3 | 6 | Rates, multipliers, or small-scale unit prices, depending on domain |

**There is no single `(p, s)` pair right for every system.** `DECIMAL(19, 2)` has a huge range but cannot store `0.0001` accurately; `DECIMAL(19, 4)` allows finer fractional detail at the cost of fewer integer digits.

Some DBMSs have specific behaviors. For example, PostgreSQL supports `NUMERIC` without declared length and even allows negative scale or scale greater than precision in modern versions. To improve portability, prefer `0 <= scale <= precision` while consulting **your DBMS's documentation**.

### 3.1. What Happens When Writing More Fractional Digits Than the Column Allows?

Suppose:

```sql
amount NUMERIC(8, 2)
```

and the application sends `123.456`. Depending on the DBMS and configuration, the database may **round**, **truncate**, or **raise an error**; PostgreSQL `numeric(8,2)` coerces the scale by rounding the decimal digits before checking whether the integer part fits the limit.

Therefore, **do not leave money rounding policies up to the database**. Apply rounding rules at a well-defined business boundary before persisting and validate inputs. When writes should fail if invalid fractional digits exist, use `RoundingMode.UNNECESSARY` to detect them rather than silently rounding.

### 3.2. Overflow Can Occur Immediately After Rounding

With `DECIMAL(5, 2)`, the integer part has only three digits. The value `999.999` after rounding to two decimal places can become `1000.00`, **exceeding the limit** and causing a persistence error. Consider value ranges, cumulative calculations, and possible digit growth from rounding.

### 3.3. Do Not Confuse NUMERIC/DECIMAL with FLOAT/DOUBLE

`DECIMAL`/`NUMERIC` are **exact decimal** numeric types at the SQL level (within precision/scale bounds); `REAL`, `FLOAT`, and `DOUBLE PRECISION` are typically approximate binary types. A `DOUBLE` column will not become exact merely because the Java attribute is declared as `BigDecimal`.

## 4. How Does Hibernate Map BigDecimal?

Hibernate ORM maps `java.math.BigDecimal` by default to JDBC **`NUMERIC`**, then relies on the dialect/database to choose the appropriate DDL and JDBC communication. Jakarta Persistence supports `BigDecimal` as a basic entity attribute type.

Entity example with unit price and line total:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.math.BigDecimal;

@Entity
@Table(name = "invoice_line")
public class InvoiceLine {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "unit_price", precision = 19, scale = 4, nullable = false)
    private BigDecimal unitPrice;

    @Column(name = "line_total", precision = 19, scale = 2, nullable = false)
    private BigDecimal lineTotal;

    @Column(name = "currency_code", length = 3, nullable = false)
    private String currencyCode;

    protected InvoiceLine() {
        // No-arg constructor for Jakarta Persistence.
    }

    public InvoiceLine(BigDecimal unitPrice,
                       BigDecimal lineTotal,
                       String currencyCode) {
        this.unitPrice = unitPrice;
        this.lineTotal = lineTotal;
        this.currencyCode = currencyCode;
    }

    public Long getId() {
        return id;
    }

    public BigDecimal getUnitPrice() {
        return unitPrice;
    }

    public BigDecimal getLineTotal() {
        return lineTotal;
    }

    public String getCurrencyCode() {
        return currencyCode;
    }
}
```

Semantically:

- `unitPrice` can hold values like `19.9950` when unit pricing needs finer granularity than the settlement unit.
- `lineTotal` uses scale 2 in an **example where the smallest currency unit is 0.01**; this is not automatically true for all currencies.
- `currencyCode` avoids ambiguity between `100 USD` and `100 JPY`.
- The physical database column must match the specified metadata.

Merely writing annotations **does not ensure** an existing schema updates automatically. On systems with existing data, explicit DDL migrations (Flyway, Liquibase, or an equivalent workflow) are needed, along with Hibernate schema validation if appropriately configured.

### 4.1. What Exactly Does `@Column(precision, scale)` Do?

```java
@Column(precision = 19, scale = 4)
private BigDecimal unitPrice;
```

`precision` and `scale` are **mapping metadata for exact numeric columns**. They affect DDL when the provider generates schemas and describe expected structure. They do **not** mean:

- `BigDecimal` is automatically rounded to four digits on every setter call.
- The Java attribute can never hold an oversized value.
- Hibernate validates all monetary calculation rules before sending SQL.
- `flush()`/`commit()` automatically applies company tax/fee policies.
- The database always rejects rather than rounds values with mismatched scale.

In Jakarta Persistence, omitting `precision`/`scale` defaults them to `0`, meaning the provider **infers them**—not a universal promise that the column will be `DECIMAL(0,0)` or that money has no fractional digits. Always specify both attributes explicitly for monetary columns requiring a portable schema.

### 4.2. Application-Managed Schema vs. Schema Expected by Hibernate

Example SQL migration for PostgreSQL:

```sql
CREATE TABLE invoice_line (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    unit_price NUMERIC(19, 4) NOT NULL,
    line_total NUMERIC(19, 2) NOT NULL,
    currency_code CHAR(3) NOT NULL,
    CONSTRAINT ck_invoice_line_price_nonnegative CHECK (unit_price >= 0),
    CONSTRAINT ck_invoice_line_total_nonnegative CHECK (line_total >= 0)
);
```

The `CHECK` constraints above are **assumed rules** for ordinary sales invoices. Refunds, downward adjustments, or reversal entries may require negative amounts; in such cases, design a suitable representation rather than copying this constraint blindly across all tables.

Type names, `IDENTITY` syntax, and how the database handles trailing zeros depend on the dialect. When specifying `@Column(columnDefinition = "...")`, note that application-supplied SQL fragments are generally less portable than standard `precision`/`scale`.

## 5. Constructing BigDecimal Properly

### 5.1. Use String or valueOf(long)

```java
BigDecimal price = new BigDecimal("19.99");
BigDecimal taxRate = new BigDecimal("0.075");
BigDecimal zero = BigDecimal.ZERO;

BigDecimal cents = BigDecimal.valueOf(1999, 2); // 19.99
BigDecimal whole = BigDecimal.valueOf(19L);      // 19
```

Decimal strings from APIs, files, or forms should be **validated and then parsed from strings**, rather than passing through `double`.

### 5.2. Avoid `new BigDecimal(double)`

```java
BigDecimal wrong = new BigDecimal(0.1);
BigDecimal right = new BigDecimal("0.1");

System.out.println(wrong.toPlainString());
// 0.1000000000000000055511151231257827021181583404541015625

System.out.println(right.toPlainString()); // 0.1
```

`new BigDecimal(0.1)` creates the exact value of **the binary approximation already stored in `double`**, rather than recreating the intent of "one tenth."

If an input source forces a `double`, `BigDecimal.valueOf(double)` uses the representation from `Double.toString(double)` and typically produces a more predictable result than the `BigDecimal(double)` constructor. However, **a value that has already undergone `double` arithmetic may have lost information**; `valueOf` cannot restore lost precision. For money, keeping data as strings or integer minor units from the start is usually better.

### 5.3. Inputs Must Have a Separator Policy

```text
"1234.50"   → numeric string in machine/API format
"1.234,50"  → display format in certain Locales
"1,234.50"  → display format in other Locales
```

Never pass strings containing thousands separators directly into `new BigDecimal(...)`. Use a reliable locale-aware parser with thorough input validation, or standardize API contracts to decimal strings using `.` without grouping separators. **Formatting money for display** and **persisting monetary values** are two separate concerns.

## 6. Rounding with setScale and RoundingMode

`setScale(newScale, roundingMode)` sets the number of fractional digits according to the specified rule:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal raw = new BigDecimal("12.345");

BigDecimal halfUp = raw.setScale(2, RoundingMode.HALF_UP);
BigDecimal halfEven = raw.setScale(2, RoundingMode.HALF_EVEN);
BigDecimal down = raw.setScale(2, RoundingMode.DOWN);

System.out.println(halfUp);   // 12.35
System.out.println(halfEven); // 12.34
System.out.println(down);     // 12.34
```

In `12.345`, the last retained digit is `4`, exactly halfway between `12.34` and `12.35`:

- `HALF_UP`: on exact ties, rounds away from zero.
- `HALF_EVEN`: on exact ties, chooses the result whose last retained digit is **even**.
- `DOWN`: discards excess digits toward zero, **not** always rounding toward negative infinity.
- `UNNECESSARY`: permits no loss of digits; throws `ArithmeticException` if rounding would be required.

Illustration table with scale 2:

| Input | `HALF_UP` | `HALF_EVEN` | `DOWN` |
| --- | --- | --- | --- |
| `12.345` | `12.35` | `12.34` | `12.34` |
| `12.355` | `12.36` | `12.36` | `12.35` |
| `-12.345` | `-12.35` | `-12.34` | `-12.34` |
| `12.344` | `12.34` | `12.34` | `12.34` |

`HALF_EVEN` can reduce statistical bias across repeated roundings on suitable data, but **is not automatically a valid policy for every tax, invoice, market, or contract**. Choose the rounding mode based on applicable business rules, laws, and accounting standards; never arbitrarily switch from `HALF_UP` to `HALF_EVEN` between two environments.

### 6.1. Validating Exact Input Without Rounding

```java
BigDecimal amount = new BigDecimal("19.990");

BigDecimal normalized = amount.setScale(2, RoundingMode.UNNECESSARY);
// 19.99: only strips trailing zero, value unchanged

BigDecimal invalid = new BigDecimal("19.999");
invalid.setScale(2, RoundingMode.UNNECESSARY);
// ArithmeticException: rounding would be required to keep 2 digits
```

`UNNECESSARY` is a solid choice at boundaries where **the caller must supply the exact allowed currency unit**, such as an API accepting payment amounts with exactly two fractional digits. For multiplying tax rates, intermediate values may need extra digits; round at the designated business step instead of rejecting every multi-digit intermediate calculation.

### 6.2. Do Not Round Too Early

Suppose unit price is `0.3333` and quantity is `3`:

```java
BigDecimal unitPrice = new BigDecimal("0.3333");
BigDecimal quantity = new BigDecimal("3");

BigDecimal total = unitPrice
    .multiply(quantity)         // 0.9999
    .setScale(2, RoundingMode.HALF_UP); // 1.00
```

If you round the unit price to two digits first and then multiply:

```java
BigDecimal premature = unitPrice
    .setScale(2, RoundingMode.HALF_UP) // 0.33
    .multiply(quantity);              // 0.99
```

The result differs by `0.01`. Both are well-defined calculation sequences, yet only **one rule** can match the contract. Clearly define whether rounding happens at the **unit price, line item, tax category, or order total** level; do not vary the order across services.

## 7. MathContext: Operation Precision Differs from Scale

```java
import java.math.BigDecimal;
import java.math.MathContext;
import java.math.RoundingMode;

BigDecimal amount = new BigDecimal("12345.6789");

BigDecimal roundedSignificant = amount.round(
    new MathContext(4, RoundingMode.HALF_UP)
); // Result has 4 significant digits: 1.235E+4

BigDecimal roundedFractional = amount.setScale(
    4, RoundingMode.HALF_UP
); // 12345.6789
```

`MathContext(4)` limits **4 significant digits across the entire number**; `setScale(4)` retains **4 digits to the right of the decimal point**. These are not equivalent.

For many common monetary calculations, you can perform exact additions/multiplications first and call `setScale()` at the designated checkpoint. For very long calculation chains or division, `MathContext` may be necessary to bound precision; understand the impact of intermediate rounding.

**`BigDecimal` is not resource-infinite**: despite arbitrary precision in the API, very large results consume memory and CPU, and `scale` is bounded by `int`. Impose reasonable limits on inputs and calculations.

## 8. Division: Specify Scale and Rounding Mode Explicitly

```java
BigDecimal one = BigDecimal.ONE;
BigDecimal three = new BigDecimal("3");

// one.divide(three) throws ArithmeticException:
// 1 / 3 has no finite decimal representation.

BigDecimal quotient = one.divide(
    three,
    4,
    RoundingMode.HALF_UP
);
System.out.println(quotient); // 0.3333
```

There are two cases:

1. **Exact finite result**, e.g., `10 / 4 = 2.5`: `divide()` without a rounding mode can succeed.
2. **Result requiring business-defined finite precision**, such as splitting a total, computing average prices, or exchange rates: explicitly specify scale and rounding mode.

```java
BigDecimal total = new BigDecimal("10.00");
BigDecimal people = BigDecimal.valueOf(3);

BigDecimal provisional = total.divide(
    people,
    2,
    RoundingMode.DOWN
); // 3.33
```

Three shares of `3.33` only sum to `9.99`. The remaining `0.01` **does not vanish automatically**. An allocation policy might set one share to `3.34` and two shares to `3.33`; the invariant is that the allocated shares sum to exactly `10.00`.

For invoices or ledgers, allocation problems can be solved in **integer minor units** using integer division and distributing the remainder in a deterministic order. This technique is particularly effective when multiple lines must sum cleanly to an exact total.

## 9. Comparing BigDecimal: equals Differs from compareTo

This is a frequent bug even after moving away from `double`:

```java
BigDecimal x = new BigDecimal("2.0");
BigDecimal y = new BigDecimal("2.00");

System.out.println(x.equals(y));                 // false
System.out.println(x.compareTo(y) == 0);         // true
System.out.println(x.scale());                   // 1
System.out.println(y.scale());                   // 2
```

- `equals()` checks **both numeric value and scale representation**.
- `compareTo()` compares **numeric value** and treats `2.0` and `2.00` as equal.

To check whether two monetary amounts are equal in quantity, use `compareTo() == 0` **and verify matching currency codes**. Do not use `equals()` directly to test "are these amounts equal" unless scales are normalized.

```java
BigDecimal requested = new BigDecimal("100.0");
BigDecimal available = new BigDecimal("100.00");

boolean sameAmount = requested.compareTo(available) == 0; // true
boolean enough = available.compareTo(requested) >= 0;      // true
```

When using `BigDecimal` as a `HashMap` key or `HashSet` element, `equals()` and `hashCode()` still distinguish `2.0` from `2.00`; a `TreeSet` using natural ordering relies on `compareTo()` and treats them as equivalent. Therefore, if an amount must act as an identity/key, establish scale and currency normalization rules upfront.

### 9.1. `stripTrailingZeros()` Is Not Always Money Normalization

```java
new BigDecimal("1000.00").stripTrailingZeros().toString();
// Can become "1E+3", with a negative scale.
```

If business rules mandate two decimal places:

```java
BigDecimal canonical = new BigDecimal("1000.00")
    .setScale(2, RoundingMode.UNNECESSARY); // 1000.00
```

This keeps a **fixed scale format** when required, rather than stripping all trailing zeros.

## 10. Currency Units: BigDecimal Alone Is Not Enough to Represent Money

A value of `100.00` **does not tell you whether it is USD, EUR, VND, or JPY**. A money representation should include at least:

```text
Money = (amount: BigDecimal, currency: currencyCode)
```

Different currencies have different default fractional digits: USD and EUR typically have 2, JPY typically has 0, and some currencies have 3. Java provides:

```java
import java.util.Currency;

int usdScale = Currency.getInstance("USD").getDefaultFractionDigits(); // 2
int jpyScale = Currency.getInstance("JPY").getDefaultFractionDigits(); // 0
int kwdScale = Currency.getInstance("KWD").getDefaultFractionDigits(); // 3
```

For certain units/pseudo-currencies, the API may return `-1` when there is no default fractional digit count. **ISO 4217 metadata does not replace business rules**: commodity pricing, FX, exchange rates, crypto, or internal pricing may use custom precision/scale; banking and payment processors may also enforce distinct limits.

### 10.1. Simple Money Value Object

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Currency;
import java.util.Objects;

public final class Money {
    private final BigDecimal amount;
    private final Currency currency;

    private Money(BigDecimal amount, Currency currency) {
        this.amount = amount;
        this.currency = currency;
    }

    public static Money of(BigDecimal input, Currency currency) {
        Objects.requireNonNull(input, "amount");
        Objects.requireNonNull(currency, "currency");

        int scale = currency.getDefaultFractionDigits();
        if (scale < 0) {
            throw new IllegalArgumentException(
                "Currency has no default fraction digits: " + currency
            );
        }

        BigDecimal normalized = input.setScale(
            scale, RoundingMode.UNNECESSARY
        );
        return new Money(normalized, currency);
    }

    public Money add(Money other) {
        Objects.requireNonNull(other, "other");
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException("Currency mismatch");
        }
        return new Money(amount.add(other.amount), currency);
    }

    public BigDecimal amount() {
        return amount;
    }

    public Currency currency() {
        return currency;
    }

    @Override
    public boolean equals(Object object) {
        if (this == object) return true;
        if (!(object instanceof Money other)) return false;
        return amount.equals(other.amount)
            && currency.equals(other.currency);
    }

    @Override
    public int hashCode() {
        return Objects.hash(amount, currency);
    }
}
```

This is a **pure Java value object**, not yet an entity/embeddable. `Money.of()` intentionally uses `UNNECESSARY`: it **rejects amounts whose fractional digits do not match the default unit** instead of silently rounding. That policy works well for certain payment flows, but **must not be reused verbatim** for unit prices with 4–6 decimal places or exchange rates.

To support other cases, model `UnitPrice`, `ExchangeRate`, `TaxRate`, or rounding policies separately. Do not force every decimal number in the application into the currency's settlement scale.

## 11. Mapping Money with Jakarta Persistence Embeddable

When storing `amount` and `currency_code` on the same entity, `@Embeddable` groups both columns into a single object attribute:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;
import java.math.BigDecimal;

@Embeddable
public class MonetaryValue {

    @Column(name = "amount", precision = 19, scale = 2, nullable = false)
    private BigDecimal amount;

    @Column(name = "currency_code", length = 3, nullable = false)
    private String currencyCode;

    protected MonetaryValue() {
        // JPA constructor
    }

    public MonetaryValue(BigDecimal amount, String currencyCode) {
        this.amount = amount;
        this.currencyCode = currencyCode;
    }

    public BigDecimal getAmount() {
        return amount;
    }

    public String getCurrencyCode() {
        return currencyCode;
    }
}
```

Using it in an entity:

```java
import jakarta.persistence.Embedded;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;

@Entity
public class Payment {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Embedded
    private MonetaryValue paid;

    protected Payment() {
    }

    public Payment(MonetaryValue paid) {
        this.paid = paid;
    }
}
```

This is a minimal version illustrating the mapping; production applications need **currency/scale validation rules**, valid constructors/factories, invariant enforcement, and reusable mappings. An `@Embeddable` is mapped onto the owning entity's table without needing a separate table.

### 11.1. When an Entity Has Two Money Attributes

If an entity stores both `subtotal` and `total`, the `amount`/`currency_code` column names will collide if embedded twice. Use `@AttributeOverride` to specify each column explicitly:

```java
import jakarta.persistence.AttributeOverride;
import jakarta.persistence.AttributeOverrides;
import jakarta.persistence.Column;
import jakarta.persistence.Embedded;

// Inside an @Entity...
@Embedded
@AttributeOverrides({
    @AttributeOverride(
        name = "amount",
        column = @Column(
            name = "subtotal_amount",
            precision = 19,
            scale = 2,
            nullable = false
        )
    ),
    @AttributeOverride(
        name = "currencyCode",
        column = @Column(name = "subtotal_currency", length = 3, nullable = false)
    )
})
private MonetaryValue subtotal;

@Embedded
@AttributeOverrides({
    @AttributeOverride(
        name = "amount",
        column = @Column(
            name = "total_amount",
            precision = 19,
            scale = 2,
            nullable = false
        )
    ),
    @AttributeOverride(
        name = "currencyCode",
        column = @Column(name = "total_currency", length = 3, nullable = false)
    )
})
private MonetaryValue total;
```

Note that mapping annotations do not guarantee `subtotal.currencyCode` and `total.currencyCode` match. If business rules require the same currency, enforce that in a domain service or through an appropriate model design.

## 12. Validation: Checking Before Data Reaches the Database

Jakarta Bean Validation (when added as a dependency and integrated into the runtime) provides annotations to express constraints:

```java
import jakarta.persistence.Column;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.Digits;
import jakarta.validation.constraints.NotNull;
import java.math.BigDecimal;

// Excerpt from entity/embeddable:
@NotNull
@DecimalMin("0.00")
@Digits(integer = 17, fraction = 2)
@Column(name = "amount", precision = 19, scale = 2, nullable = false)
private BigDecimal amount;
```

Meanings:

| Constraint | Purpose |
| --- | --- |
| `@NotNull` | Rejects null values at the validation layer |
| `@DecimalMin("0.00")` | Requires a non-negative amount in this example |
| `@Digits(integer=17, fraction=2)` | At most 17 integer digits and 2 fractional digits |
| `@Column(precision=19, scale=2)` | Describes the SQL column precision |
| `CHECK` and column types in database | Protects data at the database level, even outside the application |

`@Digits` is a validation constraint **distinct** from `@Column` SQL metadata. A project that adds the annotations without **installing/activating Bean Validation** will not automatically trigger the expected checks. Validation also does not replace business rounding logic.

For example, with `@Digits(fraction=2)`, `new BigDecimal("10.000")` has scale 3 and may fail validation even though numerically it equals `10.00`. If trailing zeros should be accepted, normalize in a controlled way before validation according to your system's policy.

Never rely solely on service-layer validation: direct SQL operations, data imports, and other applications can bypass it. Combine **application validation + database constraints + controlled migrations**.

## 13. Calculating Taxes, Fees, Discounts, and Payable Amounts

A typical monetary calculation workflow requires at least four decisions:

1. **Input scale** for quantities and unit prices?
2. **Intermediate scale** for tax rates, exchange rates, and allocation factors?
3. **Rounding checkpoint** per line item or per invoice total?
4. **Rounding mode** mandated by law/contract/company rules?

Example for a USD line item:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal unitPrice = new BigDecimal("19.9950");
BigDecimal quantity = new BigDecimal("3");
BigDecimal taxRate = new BigDecimal("0.075"); // 7.5%

BigDecimal subtotalExact = unitPrice.multiply(quantity);
// 59.9850

BigDecimal taxExact = subtotalExact.multiply(taxRate);
// 4.4988750

BigDecimal subtotal = subtotalExact.setScale(2, RoundingMode.HALF_UP);
// 59.99

BigDecimal tax = taxExact.setScale(2, RoundingMode.HALF_UP);
// 4.50

BigDecimal total = subtotal.add(tax);
// 64.49
```

This example **assumes** each component (`subtotal`, `tax`) is rounded separately to two digits at a defined step; if a contract specifies calculating tax on the rounded subtotal, the calculation may differ. What matters is documenting the policy as a consistent formula.

An example of operation ordering:

```text
Original unit price:   19.9950
Quantity:                    3
Exact subtotal:        59.9850

Round unit price first: 20.00 × 3 = 60.00
Round subtotal later:   59.9850 → 59.99
Difference:                          0.01
```

Identical inputs with different rounding orders yield different outcomes. Without a unified rule, two microservices both using `BigDecimal` can still diverge in monetary totals.

### 13.1. Discounts

Suppose the pre-discount price is `199.99`, with a `12.5%` discount:

```java
BigDecimal gross = new BigDecimal("199.99");
BigDecimal discountRate = new BigDecimal("0.125");

BigDecimal discount = gross
    .multiply(discountRate)
    .setScale(2, RoundingMode.HALF_UP); // 25.00

BigDecimal net = gross.subtract(discount); // 174.99
```

This is a sample policy. When allocating a discount across multiple line items, ensure **the sum of allocated discounts equals the total order discount**, handling remainders using a deterministic rule.

### 13.2. Exchange Rates and Currency Conversion

Never add two different currencies directly. When converting:

```java
BigDecimal usd = new BigDecimal("100.00");
BigDecimal vndPerUsd = new BigDecimal("25123.4567");

BigDecimal vndExact = usd.multiply(vndPerUsd);
BigDecimal vnd = vndExact.setScale(0, RoundingMode.HALF_UP);
```

Explicitly record the **rate direction** (`VND per USD`, not `USD per VND`), effective timestamp, rate source, intermediate precision, rounding rule, and target currency. `BigDecimal` cannot protect against inverted exchange rates or unit mix-ups.

## 14. JDBC and Hibernate: Avoid Passing Through `double` in the Data Pipeline

A typical sound pipeline:

```text
API decimal string
    ↓ parse BigDecimal from string
domain amount/rate with scale rules
    ↓ BigDecimal
Hibernate/JPA BigDecimal attribute
    ↓ JDBC NUMERIC / DECIMAL
DB DECIMAL(p,s) / NUMERIC(p,s)
    ↓ JDBC getBigDecimal()
entity/DTO BigDecimal
    ↓ serialize under a consistent contract
API decimal string or JSON number with client constraints
```

When writing JDBC directly:

```java
String sql = "INSERT INTO payment(amount) VALUES (?)";

try (java.sql.PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setBigDecimal(1, new BigDecimal("123.45"));
    ps.executeUpdate();
}
```

When reading:

```java
BigDecimal amount = resultSet.getBigDecimal("amount");
```

Never convert `BigDecimal` to `double` just to bind a parameter, write a log, populate a DTO, or call a repository. An operation like `amount.doubleValue()` can lose precision if the value has many digits or no finite binary representation.

### 14.1. Retrieving Data from SQL Aggregates

A query like:

```sql
SELECT SUM(amount) FROM payment WHERE currency_code = 'USD';
```

conceptually remains a decimal sum; **the return type, precision, and scale of an aggregate expression** can vary by DBMS, JDBC driver, and dialect. For example, Hibernate/JPA can map the `SUM` result of a `BigDecimal` attribute to `BigDecimal`, but you must still check how the database handles null (no matching rows), overflow, and aggregate precision limits.

A sum must never be assumed to belong to a single currency if the query accidentally mixes currencies. Either **GROUP BY `currency_code`**, or filter to a single currency and include the currency alongside the result.

## 15. JSON and Inter-Service Communication: Avoiding Client-Side Digit Loss

Java preserves `BigDecimal` accurately, whereas a JavaScript client typically parses a JSON number into an IEEE 754 binary floating-point `Number`. For very large monetary amounts or many decimal places, parsing can drop digits.

Two common contract designs:

### Option A — Decimal String

```json
{
  "amount": "12345678901234567890.12",
  "currency": "USD"
}
```

The Java service reads `"amount"` and constructs `BigDecimal` from the string. Clients need a decimal library or string/integer arithmetic to compute accurately; do not parse it into a JS `Number` and expect all digits to survive.

### Option B — Integer Minor Units

```json
{
  "minorUnits": "12345",
  "currency": "USD",
  "scale": 2
}
```

`minorUnits = 12345` represents `123.45 USD` at scale 2. In JavaScript environments, use strings or `BigInt` for large integers exceeding the safe integer range. This approach works well for many payment systems only when **scale is validly defined**; do not hardcode scale 2 for every currency.

Under any contract, distinguish:

- **Business value:** the payable monetary amount.
- **Transport format:** JSON string, number, or minor units.
- **Display format:** separators, currency symbols, and Locale.
- **Transaction unit:** currency code and rounding policy.

Exact storage in the database does not ensure accuracy if a gateway or frontend converts values to `double`.

## 16. When to Use Integer Cents Instead of BigDecimal?

An alternative design stores `long` counts of **minor units**:

```java
long cents = 1999L; // 19.99 USD
```

Advantages:

- Integer addition/subtraction has no binary fraction error.
- Fits flows that strictly operate in whole minor units, such as `cents`.
- Remainder allocation via integer division is straightforward.

Trade-offs:

- Each currency has a different fractional digit count; currency and scale must be tracked.
- `long` is bounded from `-2^63` to `2^63-1`; guard against overflow using `Math.addExact()` and `Math.multiplyExact()` where appropriate.
- Unit prices or exchange rates needing higher precision than minor units cannot be represented with `long` alone.
- Switching currencies or changing unit conventions requires explicit conversion logic.

Both `BigDecimal` and minor-unit integers **can be correct** when scale/rounding policies are well-defined. Choose one representation suited to the domain, keep it consistent across database, API, and events, and avoid ad-hoc conversions back and forth.

## 17. Common Mistakes in Hibernate and Monetary Data

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| `0.1 + 0.2` becomes `0.30000000000000004` | Binary floating-point arithmetic | Use `BigDecimal` created from String; avoid `double` |
| `new BigDecimal(0.1)` has many digits | Constructor received exact `double` binary value | `new BigDecimal("0.1")` or `valueOf` if `double` is unavoidable |
| `ArithmeticException` on `divide()` | Quotient has non-terminating decimal, no rounding mode | `divide(divisor, scale, roundingMode)` |
| `ArithmeticException` on `setScale(..., UNNECESSARY)` | Value requires rounding to fit target scale | Reject input or apply approved rounding policy |
| `2.0.equals(2.00)` is false | `equals()` compares scale as well | Compare amounts using `compareTo()` or normalize scale |
| Saved `12.345` and read back `12.35` | DB column or some layer coerced scale to 2 | Check DDL, input policy, rounding, and JDBC |
| Insert fails with numeric overflow | Total digits exceed `DECIMAL(p,s)`, possibly post-rounding | Increase `precision` via migration; enforce domain limits |
| Unit price total differs by a few cents | Rounding before vs. after multiplication or division | Define a single rounding checkpoint; verify remainder allocation |
| Sum of line items does not match invoice total | Lines rounded differently from total rule | Choose per-line vs. whole-invoice rounding; allocate remainders |
| Backend is accurate but frontend loses digits | JSON number parsed as JS `Number` | Contract with decimal string or safe minor units |
| Production schema differs from `@Column` | Migration not run or DDL managed independently | Reconcile migrations/schema; do not rely solely on annotations |
| Two amounts of 100 added despite different currencies | Currency not stored/checked | `Money` value object; block cross-currency addition |

### 17.1. Changing Rounding Policy Is a Business Change

Changing `HALF_UP` to `HALF_EVEN`, changing scale 2 to 4, or moving the rounding step can alter payments, revenue, taxes, and reconciliation. Such changes must be treated as **changes to monetary rules and data**, accompanied by regression tests and plans for previously recorded amounts—never slipped in as a routine formatting tweak.

### 17.2. Changing Precision/Scale Is a Data Migration

Suppose production uses `NUMERIC(12,2)` and needs to change to `NUMERIC(19,4)`:

- Audit all places handling monetary amounts: Java entities, validation, SQL, reports, views, integrations/ETL, and APIs.
- Plan the migration per DBMS; widening precision/scale is usually less risky than narrowing, yet still requires evaluating table locks, indexes, and impact on live data.
- For narrowing `NUMERIC(19,4)` to `(19,2)`, decide explicitly whether existing third/fourth decimal digits are rounded, rejected, or adjusted; **never let a migration silently drop value**.
- Historical snapshots/events may contain amounts with older scales; define a compatibility strategy before rollout.

Having accurate `@Column(precision, scale)` in Hibernate **does not guarantee** all migrations and external systems follow the same contract.

## 18. Designing a Clear Monetary Processing Flow

Example e-commerce flow storing four-decimal-place unit prices while settling USD totals to two decimal places:

```text
1. Receive source data
   unitPrice: "19.9950" USD
   quantity: "3"

2. Parse and validate
   BigDecimal("19.9950")
   BigDecimal("3")
   Currency = USD
   quantity must be positive; unitPrice must be valid

3. Compute exact amount
   subtotalExact = unitPrice × quantity
                 = 59.9850

4. Apply defined rounding policy
   subtotalPayable = 59.99 (HALF_UP at line level)

5. Apply taxes, fees, discounts per explicit rules
   specify base, rate, rounding point, and ordering

6. Persist
   unitPrice     NUMERIC(19,4)
   lineTotal     NUMERIC(19,2)
   currencyCode  CHAR(3)

7. Verify invariants
   sum of lines + taxes/fees - discounts = payable total
   same currency; remainder allocation preserves total

8. Return result
   amount as decimal string or minor units + currency
```

Within the same system, you might use three decimal purposes **with distinct scales**:

| Value | Example | Scale to Consider |
| --- | --- | --- |
| Unit price | Price per item / per kWh | 4 or more depending on business rules |
| Tax/exchange rate | Multiplier | 4–10 or per contract/source |
| Payable amount | Amount actually paid by customer | Per minor unit and payment processor |

This is an **illustrative data plan**, not a universal rule. If a payment gateway requires integer minor units or regulations mandate a specific tax formula, follow those concrete requirements.

## 19. Practice Questions

**Question 1.** Can `@Column(precision = 19, scale = 2)` guarantee that every `BigDecimal` multiplication always rounds to two decimal places?

**Answer:** No. The annotation describes database column metadata; Java multiplication follows `BigDecimal`'s exact arithmetic rules. To round to two digits, choose the proper checkpoint and call `setScale(2, roundingMode)` in business logic.

**Question 2.** Does `new BigDecimal("9.99").multiply(new BigDecimal("3"))` return `29.97` exactly?

**Answer:** Yes. This multiplies finite decimals constructed from strings, and `29.97` is exactly representable. If a precision-limiting `MathContext` is supplied, the result may be rounded according to that context.

**Question 3.** How many integer digits does `DECIMAL(8,3)` allow at most?

**Answer:** Five digits (`8 - 3 = 5`) under standard SQL rules. `99999.999` fits, while `100000.000` overflows the integer portion.

**Question 4.** Why is `new BigDecimal("1.00").equals(new BigDecimal("1.0"))` `false`?

**Answer:** The two values have different scales (`2` and `1`). Use `compareTo(...) == 0` to compare numeric values, along with currency checks for Money.

**Question 5.** A project receives JSON amount `12345678901234567890.12`, and the frontend processes it as a JavaScript Number. Does Hibernate ensure the final stored data is accurate?

**Answer:** No. Digits can already be lost before reaching Hibernate. Design the contract using decimal strings or JavaScript-safe minor units, then parse into `BigDecimal` on the backend.

**Question 6.** The value `10.005` needs to be stored in `DECIMAL(19,2)`. Should `HALF_UP` or `HALF_EVEN` be applied?

**Answer:** That cannot be decided from the data type alone. You must know the rounding rules of the transaction, contract, and applicable regulations. Once the policy is established, apply it consistently before persisting.

**Question 7.** Should you use `long` cents or `BigDecimal`?

**Answer:** Use `long` minor units if the entire workflow operates in whole smallest currency units, fits within `long`, and has explicit currency/scale handling. Use `BigDecimal` for unit prices, rates, or monetary values requiring varied decimal precision. Both approaches require validation and rounding rules.

## 20. References

Standards and vendor guides helpful for verifying exact API/DBMS details:

- [Java SE BigDecimal Javadoc](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/math/BigDecimal.html): unscaled value, scale, precision, arithmetic, `equals()`/`compareTo()`, `MathContext`, rounding, and division.
- [Java SE RoundingMode Javadoc](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/math/RoundingMode.html): semantics of `HALF_UP`, `HALF_EVEN`, `DOWN`, `UNNECESSARY`, and other modes.
- [Java SE Currency Javadoc](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Currency.html): ISO 4217 currency codes and default fraction digits.
- [Jakarta Persistence 3.2 `@Column`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/Column.html): `precision` and `scale` metadata for exact numeric columns; default attribute values.
- [Hibernate ORM User Guide — Mapping basic types](https://docs.hibernate.org/stable/orm/userguide/html_single/): mapping `BigDecimal` to JDBC `NUMERIC` and type/dialect behavior.
- [PostgreSQL — Numeric types](https://www.postgresql.org/docs/current/datatype-numeric.html): `NUMERIC(p,s)`, rounding on storage, precision limits, and differences from floating-point types.
- [PostgreSQL — Monetary types](https://www.postgresql.org/docs/current/datatype-money.html): caveats regarding the specialized `money` type and differences from `numeric`.

## Conclusion

Monetary accuracy must be protected **across the entire data pipeline**. Construct `BigDecimal` from decimal strings or integer units; distinguish value precision, `MathContext`, and SQL column precision; use `@Column(precision, scale)` alongside matching `DECIMAL`/`NUMERIC` schemas; choose rounding checkpoints and modes per business rules; always store the **currency code**; and avoid converting through `double` during JDBC binding, API serialization, or calculations. Only when **representation, formulas, rounding, schema, and contracts** are aligned will a Hibernate application preserve monetary amounts accurately from input to database and output.
