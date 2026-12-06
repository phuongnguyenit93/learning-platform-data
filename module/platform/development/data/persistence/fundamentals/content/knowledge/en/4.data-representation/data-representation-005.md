# Numeric Types, Precision, and Risks of Value Loss

A Java API receives a price of `19.99`, writes it to the database, and returns "saved successfully." Yet a subsequent report displays `20.00`. Another service receives the identifier `9007199254740993` via JSON and reads it as `9007199254740992`. Both operations can complete without throwing an exception: **the value was altered during representation or type conversion**.

This lesson belongs to the **Data Representation** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. The module builds the foundation for durable data storage in Java applications: choosing data models and schemas, querying and indexing; transactions, isolation, and concurrency control; persistence boundaries, connection failures, schema evolution, security, backups, and performance tuning. Under **"Numeric Types, Precision, and Risks of Value Loss,"** we determine how to preserve a number's exact meaning across UIs, Java, JDBC, databases, JSON, and reporting systems.

After this lesson, you will be able to:

- Distinguish **integers**, **exact decimals**, and **binary floating-point numbers**; recognize where each loses information.
- Understand **value range**, **precision**, **scale**, **units of measure**, and **rounding rules** as parts of a data contract.
- Select suitable Java and SQL types to avoid overflow, truncation, unintended rounding, and implicit conversions.
- Design a Java → database → API path where critical values round-trip unchanged.
- Write boundary test criteria and plan checks during schema evolution.

## 1. A Number Is a Business Value, Not Just a String of Digits

For example, `1250` could represent **1,250 VND**, **12.50 in minor currency units**, **1,250 items**, **1.250 kg**, or an **identifier**. Storing `"1250"` without knowing its meaning leaves software unable to pick the right numeric type or display format.

Before selecting a data type, answer:

| Value Property | Questions to Clarify | Example |
| --- | --- | --- |
| **Semantics** | Is it a count, money, ratio, measurement, or identifier? | `quantity` differs from `orderId` even though both are digits |
| **Value range** | What are the min/max bounds? Can it be negative? | Stock on hand may be non-negative; stock adjustments can be negative |
| **Unit** | Cents, dong, kilograms, milliseconds, or percent? | `amountMinorUnits = 1999` means 19.99 major units if the currency uses 100 minor units |
| **Resolution** | What is the smallest meaningful step? | Prices defined to 0.01; sensor readings to 0.1 °C |
| **Required precision** | Is approximation allowed? How much? | Payment totals usually require exact currency arithmetic |
| **Rounding rules** | At which step and by which mode? | Round per invoice line or only on the grand total? |
| **Absent / invalid** | Does `null` differ from 0? Are NaN/Infinity allowed? | "Not yet measured" does not mean measured value is 0 |
| **Conversion rules** | Do alternate formats preserve meaning? | `"000123"` is a code, not to be coerced into the number 123 |

Some types that work fine in memory may be unsuitable over the network or in a database. **Persistence boundaries** must specify both allowed conversions and when input must be rejected.

## 2. Three Numeric Representation Groups to Distinguish

| Group | Common Java Types | Common SQL Types | Characteristics |
| --- | --- | --- | --- |
| **Fixed-width integers** | `byte`, `short`, `int`, `long` | `SMALLINT`, `INTEGER`, `BIGINT` | Exact representation of integers within fixed bounds |
| **Arbitrary-precision integers** | `BigInteger` | `NUMERIC`/`DECIMAL` with zero scale, engine-dependent | Not bounded by Java's 32/64 bits, though still limited by memory, schema, and storage engine |
| **Exact decimals** | `BigDecimal` | `DECIMAL(p,s)`, `NUMERIC(p,s)` | Preserves exact finite decimal numbers within supported bounds; requires precision/scale rules |
| **Binary floating-point** | `float`, `double` | `REAL`, `FLOAT`, `DOUBLE PRECISION` (engine-dependent) | Approximate representation; efficient for scientific/measurement math, yet incurs rounding error |
| **Numeric strings** | `String` | `VARCHAR`, `TEXT` | Preserves literal characters like account numbers or leading zeros; no native arithmetic |

### Integers Have Bounded Ranges

- Java `int` is 32-bit signed, ranging from **−2,147,483,648 to 2,147,483,647**.
- Java `long` is 64-bit signed, ranging from **−9,223,372,036,854,775,808 to 9,223,372,036,854,775,807**.
- `BigInteger` supports integers up to available memory; when persisting to a DB, still verify column bounds.
- SQL `INTEGER`/`BIGINT` commonly correspond to 32/64-bit in popular relational systems, yet always consult **the specific DB's documentation**, especially for unsigned types or `NUMBER`.

When exact integer fidelity is required, `double` **is not a safe substitute for `long`**. IEEE 754 binary64 has 53 bits of significand precision; it cannot represent every integer above **2^53 = 9,007,199,254,740,992**. For instance, `9,007,199,254,740,993` cannot survive unchanged when converted to binary64.

### Decimal Fractions Are Not Always Binary Fractions

The number `0.1` is finite in base-10, yet in binary it becomes a repeating infinite fraction. Thus `double` stores only an approximation near `0.1`, not the exact fraction $1/10$.

`BigDecimal` stores values as **unscaled integer × 10^(−scale)**. For example, `new BigDecimal("12.30")` has unscaled value `1230` and scale `2`. Because it uses base 10, it retains exact finite decimals passed as strings without passing through binary floating-point.

This does not make all arithmetic infinitely exact. Dividing `1/3` produces a non-terminating decimal; whenever a finite result is needed, **scale and rounding policies** remain mandatory.

## 3. Precision Loss When Using `float`/`double`

Java example:

```java
public class FloatingPointExample {
    public static void main(String[] args) {
        double a = 0.1;
        double b = 0.2;
        double sum = a + b;

        System.out.println(sum);           // 0.30000000000000004
        System.out.println(sum == 0.3);    // false
    }
}
```

This is a natural consequence of binary floating-point representation. `double` provides roughly 15–17 significant decimal digits depending on the value; `float` provides fewer, typically around 6–9 significant digits. These figures are **not** a guarantee of that many exact digits after the decimal point.

**Using `double` is appropriate when** data is inherently approximate measurement, bounded error is acceptable, algorithms account for numerical error, and exact minor-unit monetary fidelity is unnecessary. Simulations, coordinates, sensor signals, or statistics often fit.

**Do not use `double` as primary storage for** monetary amounts requiring exact smallest units, exact discrete counts, very large integer IDs, or rates governed by explicit decimal rounding rules.

### Converting `double` to `BigDecimal` Does Not Recover Lost Data

```java
import java.math.BigDecimal;

BigDecimal fromText = new BigDecimal("0.1");  // exact 0.1
BigDecimal fromBinary = new BigDecimal(0.1);  // exposes the approximate double value

System.out.println(fromText);
// 0.1

System.out.println(fromBinary);
// 0.1000000000000000055511151231257827021181583404541015625
```

`BigDecimal.valueOf(0.1)` produces the shorter decimal `"0.1"` by converting via `double`'s string representation, yet it **cannot restore original digits already lost** if that `double` came from prior arithmetic or rounding casts.

Therefore, when decimal exactness is required, **accept input as decimal text or integer minor units** from the start. Never ingest into `double` and convert later expecting to "fix" precision loss.

### Comparing Approximate Numbers

For floating-point numbers, exact equality checks are generally unsuitable for computed results. You can compare using error tolerances **defined by the problem's semantics**, considering absolute and relative error as needed. There is no single fixed epsilon valid across all scales.

Conversely, if business rules require **exact equality**, adding a tolerance to "ignore a few cents" changes the business rule—it is not a technical fix.

## 4. Precision and Scale in Exact Decimals

For `DECIMAL(p, s)` or `NUMERIC(p, s)`, under standard definitions:

- **Precision `p`**: maximum total number of significant decimal digits declared.
- **Scale `s`**: number of digits reserved to the right of the decimal point.
- Integer-part digits accommodated are typically **`p − s`**, with `0 ≤ s ≤ p` in common designs.

Examples:

| Declaration | Max Integer Digits Declared | Valid Examples | Values Requiring Checks |
| --- | --- | --- | --- |
| `DECIMAL(5,2)` | 3 digits | `999.99`, `12.30` | `1000.00` out of range; `1.234` needs scale handling |
| `DECIMAL(10,2)` | 8 digits | `99999999.99` | `100000000.00` exceeds precision |
| `DECIMAL(18,0)` | 18 digits | Large whole counts within limit | `123.45` has fractional part |
| `DECIMAL(19,4)` | 15 digits | `123456.7890` | Values with more than 4 decimal places |

**Note differences across engines:** when writing a number whose scale exceeds the column's scale, a DBMS may round, error, or vary by SQL mode/configuration. When exceeding precision, behavior and error codes also depend on the product. **Never infer from a successful `INSERT` that no rounding happened.** Applications should validate beforehand and run round-trip tests against the actual target DB.

In particular, `DECIMAL(10,2)` does not mean "10 digits before the decimal point and 2 after," but typically **10 digits in total**.

### Scale Differs from Business Precision

`1.20` and `1.2` represent the same numeric value yet have different scales/formatting. In `BigDecimal`:

```java
import java.math.BigDecimal;

BigDecimal x = new BigDecimal("1.20");
BigDecimal y = new BigDecimal("1.2");

System.out.println(x.compareTo(y) == 0); // true: same numeric value
System.out.println(x.equals(y));         // false: different scale
System.out.println(x.scale());           // 2
System.out.println(y.scale());           // 1
```

If using `BigDecimal` as a `HashMap` key or comparing with `equals`, enforce a canonical scale rule. For fixed display formatting, use an explicit scale and proper formatter; do not rely solely on `stripTrailingZeros()`, which can switch to scientific notation.

### Risk of Premature Rounding

Suppose the rounding rule is `HALF_UP` to two decimal places:

```text
Round per line:
0.015 → 0.02
0.015 → 0.02
Total   0.04

Sum first, round once:
0.015 + 0.015 = 0.030 → 0.03
```

The two results differ even though both use `HALF_UP`. Hence the business contract must specify **whether rounding occurs per line, per transaction, or at final aggregation**; never simply state "use 2 decimal places."

In Java, `RoundingMode.HALF_UP`, `HALF_EVEN`, `DOWN`, and others are not interchangeable. Never pick one mode globally across a whole system without checking: tax, interest, pricing, and measurement rules may differ.

## 5. Overflow, Narrowing Conversions, and Fractional Loss

Even **exact numeric types** can lose data if bounds are exceeded or casts are misused.

### `int` and `long` Can Overflow Silently

```java
int max = Integer.MAX_VALUE;
int next = max + 1;
System.out.println(next); // -2147483648: silent int overflow

int checked = Math.addExact(max, 1); // ArithmeticException
```

Example with `long` and minor currency units:

```java
long unitPriceMinor = 4_000_000_000_000_000_000L;
long quantity = 3;

long unsafe = unitPriceMinor * quantity; // silent overflow, wrong result
long checked = Math.multiplyExact(unitPriceMinor, quantity);
// ArithmeticException instead of silently accepting corrupted data
```

For quantities that can grow large enough, use `BigInteger` or `BigDecimal` and validate range before persisting to the database. Either way, **size bounds belong to business requirements and schema**, not just Java types.

### Type Casting Can Truncate Values

```java
long big = 3_000_000_000L;
int narrowed = (int) big;      // silent value loss, no exception
int safe = Math.toIntExact(big); // ArithmeticException

double approximate = 19.99;
long truncated = (long) approximate; // 19, fractional part dropped
```

Casts from floating-point to integers also have specific rules for NaN, Infinity, and out-of-range values, so never use casts to validate money or quantities.

With `BigDecimal`, prefer **exactness-enforcing conversions**:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal amount = new BigDecimal("123.00");

long whole = amount.longValueExact(); // 123
long invalid = new BigDecimal("123.45").longValueExact();
// ArithmeticException: non-zero fractional part

BigDecimal exactTwoDigits =
        new BigDecimal("1.20").setScale(2, RoundingMode.UNNECESSARY);

BigDecimal invalidScale =
        new BigDecimal("1.234").setScale(2, RoundingMode.UNNECESSARY);
// ArithmeticException: rounding would be required to reduce scale
```

`setScale(2, RoundingMode.UNNECESSARY)` is helpful at **ingestion boundaries** when inputs are forbidden from carrying more than two significant decimal places. If business rules **allow** rounding, use the approved mode instead of `UNNECESSARY`.

### When Division Has No Finite Decimal Result

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal one = BigDecimal.ONE;
BigDecimal three = new BigDecimal("3");

// one.divide(three) throws ArithmeticException because 1/3 repeats infinitely.

BigDecimal ratio = one.divide(three, 6, RoundingMode.HALF_EVEN);
// 0.333333, explicit scale and rounding policy
```

Do not arbitrarily truncate excess digits or round across multiple layers, which alters data without callers knowing.

## 6. Choosing Representations by Data Category

| Case | Typically Suitable Option | Risks to Control |
| --- | --- | --- |
| **Whole item counts** | `int`/`long` or `BIGINT` per range | Overflow, negative counts, lost updates under concurrency |
| **Money in defined minor units** | `long`/`BIGINT` if range suffices | Unit confusion (dong vs. cents), multiplication overflow, currencies with different subdivisions |
| **Decimal money** | `BigDecimal` ↔ `DECIMAL(p,s)` | Scale, rounding, precision, currency and tax rules |
| **Interest rates, ratios, financial math** | `BigDecimal` with designed intermediate precision/scale | Premature rounding, non-terminating division, period accrual |
| **Approximate measurements** | `double`/`REAL` or `DOUBLE PRECISION` within error tolerance | Binary error, NaN/Infinity, error accumulation |
| **Exact-step measurements** | Scaled integer or `BigDecimal` | Unit confusion, resolution, unit conversions |
| **Very large sequence numbers** | `long` or `BigInteger`; evaluate client safety over JSON | Digit loss in clients using IEEE 754 binary64 |
| **Postal codes, phone numbers, account numbers, leading-zero codes** | `String`/`VARCHAR` | Stripped leading zeros, format alteration, integer overflow despite needing no math |

Never choose `BigDecimal` simply thinking "it is always safer." `BigDecimal` does not verify units, prevent negative outcomes, enforce rounding policies, or solve concurrency/transactions. Nor are all `double` measurements wrong: correctness depends on **allowable error** and algorithm design.

### Money and Minor Units

If a system uses **2 decimal places** for a currency and stores `19.99` as the integer `1999`, the contract must specify:

- Which `currency` applies; a monetary record should never lack currency.
- `amountMinorUnits` is the **application-defined minor unit**; never assume every currency has 100 minor units.
- Check for overflow when multiplying price by quantity or summing amounts.
- When converting currencies, exchange rate, effective timestamp, precision, and rounding rules must be specified separately.

For multi-currency invoicing systems, store `amount` and `currency` separately; never add two `amount` values in different currencies without a defined conversion rule.

## 7. Java + SQL Example: Preserving Exact Decimals Through Persistence

Suppose the business domain requires **non-negative invoice amounts, two decimal places, and up to 17 integer digits**. We can pick `DECIMAL(19,2)` in a database supporting standard precision/scale semantics. This is an **illustrative requirement**, not a universal rule for all monetary amounts.

### 7.1. Schema Design

```sql
CREATE TABLE invoice_amount (
    invoice_id UUID PRIMARY KEY,
    currency_code CHAR(3) NOT NULL,
    amount DECIMAL(19, 2) NOT NULL,
    CONSTRAINT ck_invoice_amount_nonnegative CHECK (amount >= 0)
);
```

`NOT NULL` and `CHECK` enforce two distinct conditions: a standalone `CHECK (amount >= 0)` must not substitute for `NOT NULL` because SQL uses three-valued logic. `CHAR(3)` here illustrates a three-letter currency code; actual validity must still be checked against supported codes and business rules.

`DECIMAL(19,2)` allocates 17 integer digits and 2 fractional digits under common definitions. Always verify maximum supported magnitudes on the actual target DBMS and schema.

### 7.2. Input Data Types and Scale Control

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Objects;

record InvoiceMoney(BigDecimal amount, String currencyCode) {
    InvoiceMoney {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currencyCode, "currencyCode");

        if (amount.signum() < 0) {
            throw new IllegalArgumentException("Amount must be nonnegative");
        }
        if (!currencyCode.matches("[A-Z]{3}")) {
            throw new IllegalArgumentException("Invalid currency code format");
        }

        // Accept only values exact to two decimal places.
        amount = amount.setScale(2, RoundingMode.UNNECESSARY);

        // Example application bound: 17 integer digits.
        BigDecimal max = new BigDecimal("99999999999999999.99");
        if (amount.compareTo(max) > 0) {
            throw new IllegalArgumentException("Amount exceeds schema range");
        }
    }

    static InvoiceMoney fromText(String raw, String currencyCode) {
        // Accept only canonical decimal syntax; never parse via double.
        if (raw == null || !raw.matches("(0|[1-9][0-9]*)(\\.[0-9]+)?")) {
            throw new IllegalArgumentException("Invalid decimal text");
        }
        return new InvoiceMoney(new BigDecimal(raw), currencyCode);
    }
}
```

This snippet uses a Java 16+ `record` and intentionally **rejects** inputs requiring rounding. It illustrates only a two-decimal non-negative domain; refunds, negative adjustments, or other currencies require dedicated domain types and policies. The currency regex checks *syntax* only, not whether the code is real or valid for the transaction type.

Input like `"001.20"` is rejected above to enforce canonical syntax. If a product allows plus signs, grouping separators, or locale-specific decimal commas, parse them at the UI/edge using a **known locale** and normalize before handing off; never guess locales in the database.

### 7.3. Writing via JDBC

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.UUID;
import javax.sql.DataSource;

final class InvoiceAmountWriter {
    private final DataSource dataSource;

    InvoiceAmountWriter(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    void insert(UUID invoiceId, InvoiceMoney money) throws SQLException {
        String sql = """
                INSERT INTO invoice_amount (invoice_id, currency_code, amount)
                VALUES (?, ?, ?)
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setObject(1, invoiceId);
            ps.setString(2, money.currencyCode());
            ps.setBigDecimal(3, money.amount());
            ps.executeUpdate();
        }
    }
}
```

This example focuses on **type transfer and prepared statements**, assuming a configured `DataSource` and driver with transaction/autocommit managed per application contract. If the insert belongs to an atomic multi-step operation, wrap all steps in the **same transaction** and confirm success only upon commit; `executeUpdate()` alone does not prove commit when `autoCommit=false`.

The corresponding read path must call `ResultSet.getBigDecimal("amount")` and revalidate invariants—**never** read via `getDouble()` and wrap back into `BigDecimal`. If using an ORM, verify the actual generated mapping and column `precision/scale`; annotations do not replace real DB migrations/schemas.

### 7.4. Round-Trip Verification

A numeric round-trip check must verify:

```text
Input text "19.99"
    → BigDecimal("19.99"), scale 2
    → JDBC setBigDecimal
    → DECIMAL(19,2) in database
    → JDBC getBigDecimal
    → Output text "19.99"
```

If the read-back value differs from the accepted input, that is a contract failure even though SQL succeeded. For exact values, compare numeric equality and verify scale/formatting per display rules; never pass through an intermediate `double`.

## 8. JSON, JavaScript, and Intermediary Systems

JSON has a `number` type, yet does not force every client to use the same numeric representation. Many JavaScript applications use IEEE 754 binary64 for `Number`, which affects both large integers and decimal math.

Example:

```javascript
const original = 9007199254740993n; // BigInt
const rounded = Number(original);

console.log(rounded);                // 9007199254740992
console.log(Number.isSafeInteger(rounded)); // false
```

If an API sends identifiers or very large integer counts as JSON numbers, clients can **silently lose digits before display or resubmission**, even though the Java server and database stored them accurately. Therefore:

- For **IDs**, generally use strings to preserve exact identifiers, including leading zeros.
- For **integers that may exceed client safe thresholds**, use decimal strings or an agreed protocol supporting large integers.
- For **financial decimals requiring exactness**, consider canonical decimal strings, or bounded minor units explicitly documented and safe on clients.
- Document **units, value ranges, formatting, and overflow behavior**. Changing field types across API versions can be a breaking change.

Example API contract:

```json
{
  "invoiceId": "000123",
  "currency": "USD",
  "amount": "19.99",
  "balanceMinorUnits": "9007199254740993"
}
```

`invoiceId` is an **identifier**, `amount` is a **canonical decimal text string**, and `balanceMinorUnits` is a **large integer as text**. Clients must parse them with decimal/`BigInt` libraries that preserve precision and format rules. Never parse `"19.99"` into `Number` for financial calculations when the contract demands exact decimal arithmetic.

### CSV, Spreadsheets, and ETL Can Also Lose Values

- `"000123"` may be auto-detected as a number by spreadsheet tools and stripped to `123`.
- `"1,234"` can mean one thousand two hundred thirty-four or one point two three four depending on locale.
- `"1.234567890123456789"` can be rounded by tools using binary floats.
- Exporting `DECIMAL(19,4)` to CSV and importing into `DECIMAL(19,2)` can round values on import.
- Missing values may be coerced into `0`, corrupting data without raising a type error.

For data exchange, specify **input/output schemas** explicitly and validate on ingestion rather than letting tools guess column types.

## 9. Risks in Type Conversion, Aggregation, and Schema Evolution

Data-losing conversions often occur outside single-row inserts:

| Conversion | Risk | Mitigation |
| --- | --- | --- |
| `long → int` | Overflow or sign flip out of range | `Math.toIntExact`, explicit range checks |
| `BigDecimal → double` | Loss of exact decimal digits | Keep `BigDecimal` or strings along exact paths |
| `DECIMAL(19,4) → DECIMAL(19,2)` | Rounding or failure when altering column | Audit existing values, pick rounding policy, verified backfill |
| `BIGINT → INTEGER` | Existing values exceed target range | Scan data and project growth before migration |
| `SUM`/`AVG` and division | Result type, scale, overflow depend on engine/expression | Cast intentionally, test boundary inputs and JDBC result mapping |
| Unit conversion `kg → g` | Multiplier can overflow or introduce decimals | Specify units, ranges, rounding, and audit conversion |
| Exact numbers via JSON/CSV | Client or import tool rounds/coerces types | Use strings where needed, explicit schemas, round-trip checks |
| `NULL → 0` | Loses distinction between "no data" and "zero" | Enforce nullability/defaults per business rules |

### Traps in `SUM` and `AVG`

A query like `AVG(quantity)` can return different types and scales across engines or column types. Never assume dividing two integers yields the decimal precision you expect. Pick the target type and computation explicitly, inspect result metadata/mapping, and test edge values.

When aggregating a million rows, the sum can overflow `int` even when every row is valid. Choose a sufficiently wide accumulator type or larger integer/decimal; in Java, `Math.addExact` catches overflows instead of silently returning bad totals.

### Narrowing Scale in Migrations Is Not Harmless

Suppose an old column `rate DECIMAL(12,6)` is narrowed to `DECIMAL(12,4)`. Before altering the schema:

1. Count rows with more than 4 significant decimal digits; distinguish trailing zeros from non-zero digits.
2. Decide policy: reject migration, apply defined rounding, or retain raw values in an auxiliary column.
3. Dry-run the conversion on a copy and reconcile row counts, sums, min/max, errors, and altered values.
4. Test old/new application versions and related APIs/ETLs during rollout.
5. Plan rollback and preserve raw data long enough if the conversion drops information.

Once digits are **truncated** or passed through an approximate type, widening `DECIMAL` back later cannot recover what was lost.

## 10. Testing Numeric Contracts and Acceptance Criteria

Correctness cannot be proven merely by inserting one happy-path number. Tests must cover the full path across **Java, driver, DB, API, and consumers** wherever conversions happen.

| Test Category | Sample Data | Pass Condition |
| --- | --- | --- |
| **Simple values** | `0`, `1`, `19.99` | Written and read back identically per contract |
| **Precision boundaries** | `99999999999999999.99` for `DECIMAL(19,2)` | Accepted if valid; larger values explicitly rejected |
| **Scale boundaries** | `1.23`, `1.230`, `1.234` | Distinguishes trailing zeros from values needing rounding; defined behavior |
| **Rounding** | `0.015 + 0.015` | Matches "round per line" or "round at end" policy |
| **Overflow** | `Integer.MAX_VALUE + 1`, `long` near limit | Never persists wrapped values; surfaces clear error |
| **Negative / absent** | `−1`, `null`, `0` | Matches business rules; never equates null with 0 |
| **Approximate values** | `0.1 + 0.2`, very small numbers | Error stays within defined measurement tolerance |
| **Large JSON integers** | `9007199254740993` | Consumers never round IDs or exact integers |
| **Leading-zero codes** | `"000123"` | String retains all characters after import/export |
| **Schema migration** | `DECIMAL(12,6)` to `DECIMAL(12,4)` | Clearly reports every changed value, failure, and recovery path |
| **Large aggregations** | Rows whose sum exceeds `int` | Accumulator type suffices; verified against reference totals |

With `BigDecimal`, compare using `compareTo` when only numeric magnitude matters; if business rules care about exact scale, assert `scale()` too. With `double`, apply tolerances meaningful to the measurement. With integers and exact money, assert **exact equality** without tolerance.

### Sample Contract for `invoice.amount`

```yaml
field: invoice.amount
meaning: "Non-negative invoice amount in major currency units"
java_type: BigDecimal
database_type: "DECIMAL(19,2)"
scale: 2
precision: 19
accepted_input: "Canonical decimal string, never via double"
rounding_on_input: "UNNECESSARY (reject if rounding would be needed)"
unit: "Paired with each invoice's currency_code"
json_representation: "String, e.g. \"19.99\""
round_trip_requirement: "Preserve numeric value across Java -> DB -> API"
overflow_behavior: "Reject before write, plus DB constraint"
```

This is an **illustrative contract**; digit counts, rounding rules, and units must be approved by the business domain. If taxes, multi-party splits, or currency conversions are involved, add policies for **when rounding happens and how remainders are allocated**; `DECIMAL(19,2)` alone does not solve those calculations.

## 11. Reasoning and Practice Exercises

**Exercise 1 — Recognizing error.** A developer uses `double` to sum monetary amounts and calls `BigDecimal.valueOf(result)` right before saving. Does this guarantee accuracy to the exact dong/cent?

*Hint:* No. Values passed through binary floating-point arithmetic can already carry error; converting to `BigDecimal` at the end cannot reconstruct the ideal original decimal result. Compute with `BigDecimal` from strings or minor units from the beginning.

**Exercise 2 — Type selection.** You need to store: (a) whole product counts up to 3 billion, (b) bank account number `"001234567890"`, (c) sensor temperature allowing 0.1 °C error, (d) prices with two decimal places. Propose Java and SQL types, state ranges, and checks.

*Hint:* (a) exceeds `int`, consider `long/BIGINT`; (b) `String/VARCHAR` to keep leading zeros; (c) `double` can fit with error analysis, or integer tenths of °C; (d) `BigDecimal/DECIMAL` or contracted minor units.

**Exercise 3 — Precision and scale.** A `DECIMAL(5,2)` column receives `999.99`, `1000.00`, and `12.345`. Which are valid in range/scale? What can happen to the value with an extra decimal digit?

*Hint:* `999.99` fits, `1000.00` exceeds precision. `12.345` requires scale reduction so the DB may round or reject depending on engine/configuration; the application must define and verify its policy.

**Exercise 4 — Round-trip.** A Java server stores ID `9007199254740993` as a `long`, serializes it as a JSON number, and a JavaScript app parses and sends it back. Why did the ID change? How do you preserve it?

*Hint:* The number exceeds `Number`'s safe integer range. Transmit IDs as strings, not `Number`; if large-integer math is needed, use `BigInt` or an appropriate library.

**Exercise 5 — Rounding and sums.** Two lines each have value `0.015`. Compare summing per-line rounded amounts vs. rounding at the end under `HALF_UP` at scale 2. Who decides which rule applies?

*Hint:* Results are `0.04` and `0.03`, respectively. The rule is part of an approved business/accounting contract, never implicitly picked by a framework.

**Controlled Lab:** In a test environment, create a `DECIMAL(19,2)` table and write boundary `BigDecimal` values, values requiring rounding, and out-of-range values; read them back via `getBigDecimal()`. Next, send via JSON to a client using `Number` and compare with string encoding. Build a table showing **initial value, type at each step, post-round-trip value, pass/fail status, and root cause if different**. Base findings on the actual DB/driver in use.

## Remember

**Data persisted durably can still be wrong** if it was rounded, overflowed, narrowed, or reformatted prior to writing. To keep numbers accurate in Java applications, define semantics, units, ranges, precision, scale, and rounding rules from the business domain; choose `int/long`, `BigInteger`, `BigDecimal`, or `double` appropriately; control conversions across Java–SQL–JSON–ETL; and test round-trips along with boundary values. This forms the bedrock for reliable schemas, transactions, and persistence flows.
