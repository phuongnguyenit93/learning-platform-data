# Numeric Types, Monetary Precision, and Limits When Using JSON

In NoSQL systems, data is commonly exchanged as JSON or stored in formats close to JSON. This makes representing numbers appear deceptively simple:

~~~json
{
  "productId": "P-1001",
  "price": 199000,
  "quantity": 2,
  "discountRate": 0.15
}
~~~

However, **a number in JSON does not state whether it is a 32-bit integer, 64-bit integer, binary floating-point number, or exact decimal**. The system receiving JSON may parse the value into a different numeric type than the sending system intended. For measurement data, small rounding differences are sometimes acceptable; for monetary amounts, balances, taxes, or settled payments, being off by even a single minor unit can cause reconciliation failures.

This lesson explains how to choose and control **numeric types in NoSQL**, especially as data flows through JSON, JavaScript, Java, and DBMSs such as MongoDB. The focus is on:

1. Distinguishing **business numeric semantics**, **JSON encoding**, and **actual numeric types in memory/DBMS**.
2. Understanding the limits of `Number` and IEEE 754 binary floating-point representation.
3. Representing **exact monetary amounts** using integer minor units or decimals with appropriate precision.
4. Designing schemas, APIs, arithmetic, rounding, and migrations so digits are never silently lost.
5. Identifying cases where JSON **cannot carry complete numeric type information** without an explicit accompanying contract.

There is no single best data type for all numbers. **Item quantities, identifiers, discount rates, settlement amounts, temperatures, and scientific measurements** all have different requirements. Schema design must begin with their meaning and value domains.

## 1. Three Layers That Must Be Distinguished When Handling Numbers

A monetary amount traveling from a UI to a database typically passes through multiple layers:

~~~text
Business domain
  "19.99 USD" (monetary value, currency unit, rounding rule)
       │
       ▼
API / JSON contract
  {"amountMinor":1999,"currency":"USD"}
       │
       ▼
Programming language
  Java: long / BigDecimal
  JavaScript: Number / BigInt / decimal library
       │
       ▼
NoSQL DBMS
  BSON Int64 / Decimal128 / Double ...
  or another database engine's numeric type
       │
       ▼
Returning results via JSON to another client
~~~

Each layer raises different questions:

| Layer | Key question |
| --- | --- |
| **Business** | Is the value a count, measurement, ratio, or money? Can it be negative? How much precision is needed? |
| **Data contract** | Does `1999` mean 1,999 major units or 1,999 minor units? What is the currency? |
| **JSON** | Is the value encoded as a number or string? Is there metadata to recover the type? |
| **Language** | Does the parser use binary floating-point, bounded integers, or decimal? |
| **DBMS** | Which type is used for storage? Which type is used by indexes, comparisons, and arithmetic? |
| **Interoperability** | When read/written through another service, can rounding or type coercion occur? |

**A syntactically valid JSON document does not guarantee accurate monetary data.** Correct data must preserve its meaning end-to-end, including across serialization and deserialization.

### Example of Losing Meaning Without Losing Digits

~~~json
{"amount": 5000}
~~~

The value above could mean:

- 5,000 VND.
- 50.00 USD if the convention is cents.
- 5,000 USD if the convention is dollars.
- 5,000 loyalty points, not money at all.

Therefore, **numeric types do not replace a business schema**. Field names, currency, units, and scale rules are part of the data contract.

## 2. What Does a JSON Number Represent?

In JSON syntax, a number is a sequence of numeric characters that may include a minus sign, integer part, fractional part, and exponent:

~~~json
{
  "count": 42,
  "debt": -125,
  "ratio": 0.125,
  "small": 1.5e-6,
  "large": 1.25E+20
}
~~~

**JSON has no dedicated numeric type keywords** such as `int32`, `int64`, `float32`, `double`, `BigDecimal`, or `Decimal128`. In standard JSON, `42` and `42.0` are simply two ways of writing a number; which internal type a parser assigns depends on the runtime and library.

Key syntax rules worth remembering:

| Example | Valid JSON number? | Reason |
| --- | --- | --- |
| `0`, `-12` | Yes | Integer in JSON form |
| `12.50` | Yes | Has fractional part |
| `1.2e3` | Yes | Has exponent |
| `01` | No | JSON forbids leading zeros on non-zero integer parts |
| `+5` | No | JSON numbers cannot have a leading plus sign |
| `.5` | No | Must be written `0.5` |
| `5.` | No | Must have digits after the decimal point |
| `NaN`, `Infinity` | No | Not part of valid JSON number tokens |
| `"19.99"` | Not a number | This is a valid **string** containing characters representing a number |

A JSON number can carry many digits, such as:

~~~json
{"transactionId": 9007199254740993}
~~~

This syntax is valid, yet **not every program can read that integer accurately**. Precision belongs to the parser and target numeric type, and is not guaranteed by JSON syntax alone.

### Number Semantics Are Not Defined by a Decimal Point

Do not rely on a rule like “has a decimal point means exact decimal, no decimal point means 64-bit integer.” A JavaScript parser uses the same `Number` type for both `19` and `19.99`. Another system might distinguish integers from floats when parsing, or configure its parser to produce `BigDecimal`.

Even `1e3` represents the mathematical value 1000 without indicating whether the sender intended a `long`, `double`, or `Decimal128`. If business logic requires a specific type, the data contract must specify how it is read.

## 3. Why Do Binary Floating-Point Numbers Cause Problems?

Many programming environments use **IEEE 754 binary64** floating-point numbers, commonly called `double`. JavaScript's `Number` is essentially this numeric type.

Binary64 uses a finite number of bits to represent values in **base 2**. It represents many integers within a certain range accurately, as well as fractions whose denominators are powers of 2, such as `0.5` or `0.125`. However, familiar decimal fractions like `0.1` or `0.2` generally **cannot be represented exactly with a finite number of binary bits**.

JavaScript example:

~~~javascript
console.log(0.1 + 0.2);
// 0.30000000000000004

console.log((0.1 + 0.2) === 0.3);
// false
~~~

This behavior is not a bug specific to JSON or MongoDB. It occurs **directly within arithmetic on binary64 numbers**. JSON can transmit `0.1` as short text, yet once a parser converts it to binary64, the value in memory is the closest representable binary number.

### A Common Mistake in Monetary Calculations

~~~javascript
const unitPrice = 0.1;
const quantity = 3;
const total = unitPrice * quantity;

console.log(total);
// Can display 0.30000000000000004
~~~

If a system rounds or compares monetary values across multiple steps, these small discrepancies can lead to mismatched results across services, especially when applying taxes, discounts, or allocations.

**Do not solve this merely by hiding extra decimals at display time.** Calling `toFixed(2)` to make a value look clean does not fix calculation rules in earlier steps, and furthermore returns a **string**, not an exact decimal type suitable for further arbitrary arithmetic.

## 4. Exact Integer Limits of JavaScript Number

Binary64 has **53 bits of significand precision**. In JavaScript, the range of **safe** integers that remain distinct and support normal integer arithmetic accurately is:

\[
-(2^{53}-1)\ \leq n\ \leq\ 2^{53}-1
\]

The positive bound is:

~~~javascript
console.log(Number.MAX_SAFE_INTEGER);
// 9007199254740991

console.log(Number.isSafeInteger(9007199254740991));
// true
~~~

Larger integers can still be represented as a `Number`, but **adjacent integers are no longer guaranteed to remain distinct values**.

~~~javascript
console.log(9007199254740992 === 9007199254740993);
// true — two literals can no longer be distinguished as Number
~~~

This is especially dangerous when parsing JSON:

~~~javascript
const doc = JSON.parse(
  '{"amountMinor":9007199254740993}'
);

console.log(doc.amountMinor);
// 9007199254740992
~~~

The input JSON had an exact large integer in text form, yet **after conversion to JavaScript Number**, the value was rounded. If the application re-serializes it, writes it to a DBMS, or uses it as an ID, the original digit may be lost permanently.

### BigInt Does Not Automatically Solve JSON

JavaScript provides `BigInt` for working with large integers:

~~~javascript
const amount = BigInt("9007199254740993");

console.log(amount + 1n);
// 9007199254740994n
~~~

However, standard JSON **has no BigInt literal**. For example:

~~~javascript
JSON.stringify({ amountMinor: 9007199254740993n });
// TypeError: Do not know how to serialize a BigInt
~~~

An API typically has to **convert BigInt to a string** or use a serializer with an explicit contract, for example:

~~~javascript
const payload = JSON.stringify({
  amountMinor: amount.toString(),
  currency: "USD"
});

// {"amountMinor":"9007199254740993","currency":"USD"}
~~~

Receiving clients must parse `amountMinor` into the corresponding large-integer or decimal type, and **must not blindly call `Number(...)`**.

### Large Numeric IDs and Monetary Amounts Share the Same Risk at the JSON Layer

Transaction ID `9007199254740993` may be an **identifier**, not a value meant for arithmetic. Even so, if sent as a JSON number and rounded by JavaScript, two distinct IDs can collapse into the same value. Therefore, for long IDs, a **string** is usually more appropriate than a number, even if the ID consists solely of digits.

## 5. Numeric Types in NoSQL Differ Across Engines

“NoSQL” covers a broad family of architectures. Each DBMS provides its own numeric types, operations, and limits. Do not see JSON-like syntax and conclude every engine stores values under the same type.

| System/format | Relevant type or representation | Points to note |
| --- | --- | --- |
| **Standard JSON** | Number without int64/decimal type tags | The parser decides the in-application numeric type |
| **JavaScript** | `Number` (binary64), `BigInt` | Number has a safe integer limit; BigInt does not serialize directly to JSON |
| **Java** | `int`, `long`, `float`, `double`, `BigInteger`, `BigDecimal` | Must choose types and control conversions in serializers/deserializers |
| **MongoDB BSON** | Int32, Int64, Double, Decimal128, and other types | BSON carries numeric type metadata that JSON does not express directly |
| **Amazon DynamoDB** | Number attribute type `N`; API encodes the numeric value as a string inside AttributeValue | Distinguish strings used to encode a Number attribute from business String attributes |
| **Redis** | Values can be strings with numeric commands following Redis types and limits | Check each command individually; do not infer automatic monetary decimal support |

### MongoDB: BSON Has Concrete Numeric Types

MongoDB uses **BSON**, rather than storing all values as plain JSON text. Important types include:

- **Int32:** 32-bit signed integer.
- **Int64 / Long:** 64-bit signed integer.
- **Double:** binary floating-point number.
- **Decimal128:** decimal128 floating-point format with **up to 34 decimal digits of precision** per the format specification.

This matters greatly when storing money. `Decimal128` can represent many decimal values such as `19.99` exactly within its limits; `Double` stores binary approximations.

However, **Decimal128 is not infinite-precision decimal arithmetic**. It still has digit limits and an exponent range; calculations must account for rounding rules, overflow/underflow, and how the driver interacts with values.

Example in `mongosh`:

~~~javascript
db.payments.insertOne({
  paymentId: "PAY-001",
  amountDecimal: NumberDecimal("19.99"),
  amountMinor: NumberLong("1999"),
  currency: "USD"
});
~~~

Here `amountDecimal` and `amountMinor` are **two representations of the same monetary amount** for illustration; in a real system, choose **one authoritative representation** to avoid divergence between fields.

The `NumberDecimal` and `NumberLong` helpers are `mongosh` syntax for working with the corresponding BSON types, **not standard JSON syntax**. You cannot send `NumberDecimal("19.99")` verbatim in a normal JSON payload and expect a standard JSON parser to understand it.

### MongoDB Extended JSON Preserves Type Information

To carry BSON types across JSON boundaries, MongoDB defines **Extended JSON**, which includes type-tagged representations. For example:

~~~json
{
  "paymentId": "PAY-001",
  "amountDecimal": {
    "$numberDecimal": "19.99"
  },
  "amountMinor": {
    "$numberLong": "1999"
  },
  "currency": "USD"
}
~~~

In this representation, `$numberDecimal` and `$numberLong` allow a parser that **understands Extended JSON** to restore the BSON types. However, to a client using standard `JSON.parse`, those two fields are simply **objects with keys starting with `$`**, and do not automatically become decimal or Int64 values.

Therefore, you must agree on **whether the API uses business JSON or MongoDB Extended JSON**. Do not implicitly send Extended JSON to every consumer just because the backend stores BSON.

### DynamoDB: A String in the Wire Format Can Represent a Number

In DynamoDB's low-level API, a numeric attribute may appear as:

~~~json
{
  "amount": {
    "N": "19.99"
  },
  "currency": {
    "S": "USD"
  }
}
~~~

Here `"N"` indicates **DynamoDB's Number type**, while `"19.99"` is the string encoding used to transmit the numeric value per DynamoDB's API contract. That is **different** from creating a DynamoDB String attribute containing `"19.99"`.

SDKs provide mapping layers to convert between language types and DynamoDB types; inspect how large integers and decimals are handled specifically. Do not assume JavaScript `Number` can receive every DynamoDB Number attribute without losing digits.

## 6. Commonly Used Ways to Represent Money

**Money** is never just a bare number. A complete monetary value typically consists of:

- **Amount**.
- **Currency**, such as `VND`, `USD`, `JPY`.
- **Unit and scale** of the amount.
- **Rounding rules**, usually tied to the operation type and business policy.

Three common representations:

| Representation | Example for 19.99 USD | Strengths | Risks / trade-offs |
| --- | --- | --- | --- |
| **Integer minor units** | `amountMinor: 1999`, `currency: "USD"` | Exact in the chosen smallest unit; integer addition/subtraction is easy to control | Must track scale, check overflow, handle allocation/rounding on multiplication/division |
| **Exact decimal** | `Decimal128("19.99")` or Java `BigDecimal("19.99")` | Convenient for rates, taxes, and fractional decimal values | Must bound precision/scale, choose rounding, and manage types across layers |
| **Decimal string in JSON** | `"amount": "19.99"`, `"currency": "USD"` | Preserves exact digit strings across JSON parsers | Must parse/validate into decimal; string sorting is not numeric sorting |

Do not choose `Double`/JavaScript `Number` as the **authoritative** computational representation for money just because JSON parsing or MongoDB writes seem simpler. Some display-only contexts tolerate approximate values, while accounting, payments, and reconciliation normally require an explicit exact model.

### Model A — Integer Minor Units

For USD, we can standardize **1 USD = 100 cents** and store:

~~~json
{
  "orderId": "O-1001",
  "totalMinor": 1999,
  "currency": "USD"
}
~~~

Here `totalMinor = 1999` means **1,999 cents = 19.99 USD**.

Advantages:

- `1999 + 250` is exact integer arithmetic as long as it stays within the chosen numeric type's range.
- Comparing and adding/subtracting totals avoids binary floating-point.
- The JSON model is self-descriptive when fields are named `*Minor` or accompanied by `unit` metadata.

However, **integer minor units do not solve every problem**:

- You must know the exact **currency** and minor unit scale defined by the contract.
- Unit prices, taxes, or exchange rates may require precision **finer than the final settlement unit** before rounding.
- For very large amounts, JavaScript `Number` or `int32` may not suffice.
- Averaging, discount allocation, and percentage multiplication produce fractions that still need rounding rules.

### Do Not Assume Every Currency Has Two Decimal Places

Currencies have different minor unit conventions. Across many payment systems:

| Currency | Example of common minor unit | Illustrative factor |
| --- | --- | --- |
| USD | 1 USD = 100 cents | 100 |
| VND | Transaction amounts are typically represented in whole Dong without decimals | 1 |
| JPY | Amounts are typically represented in whole Yen | 1 |
| KWD | Has minor units down to thousandths under currency conventions | 1000 |

These examples clarify that **no single `scale = 2` applies to all currencies**. Currency unit definitions, payment networks, and business policies can differ or change. In a real system, use a managed and versioned currency/scale definition table rather than guessing from a three-letter code.

For example, the same integer `1999`:

~~~text
USD with scale=2: 19.99 USD
VND with scale=0: 1999 VND
KWD with scale=3: 1.999 KWD
~~~

**Never combine two `amountMinor` values of different currencies directly by addition.** Even with the same scale, 19.99 USD and 19.99 EUR are not the same monetary value.

### Model B — Decimal in Major Currency Units

Example document storing `Decimal128`:

~~~javascript
db.products.insertOne({
  sku: "P-1001",
  currency: "USD",
  unitPrice: NumberDecimal("19.99")
});
~~~

Decimal fits calculations that must preserve significant decimal digits, provided all participating systems use matching decimal types and consistent scale/rounding rules.

When exposing the document via a standard JSON API, define a clear contract, for example:

~~~json
{
  "sku": "P-1001",
  "unitPrice": "19.99",
  "currency": "USD"
}
~~~

In this case `unitPrice` is a **string containing a decimal number**, not an arbitrary string. It must be validated for syntax and valid bounds, then parsed into an exact decimal type in the application.

## 7. Display Price, Calculation Unit Price, and Payable Amount

Another mistake is forcing **every money-related numeric field** to share the same scale and rounding rule.

Consider a utility or fuel billing system priced by usage volume:

~~~text
Unit price:     0.0375 USD / unit
Quantity:       125 units
Line amount:    4.6875 USD before rounding
Payable amount: 4.69 USD if the rule rounds to two decimal places
~~~

If unit prices were stored in **whole cents** from the start, `0.0375 USD` would be rounded to 0.04 USD or 0.03 USD. Rounding too early can create large discrepancies once multiplied by quantity.

A sound design can distinguish:

1. **Unit price at calculation precision**: decimal with appropriate scale or a smaller measurement unit.
2. **Quantity**: integer for discrete items, decimal for weight, volume, or duration.
3. **Unrounded amount**: calculation result prior to rounding.
4. **Rounded payable amount**: the amount actually billed/settled, in a valid currency unit.
5. **Rounding adjustment**: the delta recorded for reconciliation if required by policy.

Thus, the rule “always store money in cents” is useful for **finalized amounts in minor units**, but is not always sufficient for **unit prices or intermediate calculations** needing higher precision.

### Example Contract for an Invoice Line

~~~json
{
  "lineId": "L-001",
  "sku": "SERVICE-01",
  "quantity": "125",
  "unitPrice": "0.0375",
  "currency": "USD",
  "lineAmountBeforeRounding": "4.6875",
  "lineAmountMinor": 469,
  "roundingMode": "HALF_UP"
}
~~~

This is an **illustrative model**, not a universal invoice standard. String-encoded fields must be parsed as decimals, and rounding timing can vary by tax regulation, contract, or payment processor. If a system only needs the final payable amount, intermediate steps may not need to be stored; however, if auditing or recalculation is required, store sufficient inputs along with the **rule version**.

## 8. Rounding Is a Business Rule, Not a Display Detail

Multiplication and division on decimals can produce more decimal places than are payable. You must choose:

- **Target scale**: number of decimal digits or rounding increment.
- **Rounding mode**: how remainders are handled.
- **Rounding point**: per line, per tax component, per transaction, or on invoice total.
- **Negative number handling**: important for refunds, adjustments, and fee reversals.

Common rounding modes:

| Mode | General meaning | Positive example at midpoint |
| --- | --- | --- |
| `HALF_UP` | Round away from zero when equidistant between two values | `1.005 → 1.01` at 2 decimals |
| `HALF_EVEN` | When equidistant, choose the even last digit | `1.005 → 1.00`, `1.015 → 1.02` |
| `DOWN` | Truncate fractional part toward 0 | `1.019 → 1.01` |
| `UP` | Round away from 0 if any fractional part exists | `1.011 → 1.02` |
| `CEILING` | Round toward positive infinity | `-1.011 → -1.01` |
| `FLOOR` | Round toward negative infinity | `-1.011 → -1.02` |

The table examples assume rounding to **two decimal places** using exact decimal arithmetic. A system may use different rules or currency/tax-specific policies; agree on them and document them in the business contract.

### Per-Line Rounding vs. Total Rounding Can Produce Different Results

Suppose three lines each have an unrounded amount of `0.335 USD`.

**Method A — round each line using HALF_UP:**

~~~text
round(0.335, 2) = 0.34
round(0.335, 2) = 0.34
round(0.335, 2) = 0.34
Total = 1.02 USD
~~~

**Method B — sum first, round after:**

~~~text
0.335 + 0.335 + 0.335 = 1.005
round(1.005, 2) = 1.01 USD
~~~

The **0.01 USD** difference does not come from JSON, but from **rounding order rules**. Billing and payment systems must select an appropriate policy and apply it consistently across frontend, backend, reporting, and reconciliation.

### Splitting Money Across Multiple Shares

Suppose `1001 cents` must be split evenly among three recipients:

~~~text
1001 / 3 = 333 cents remainder 2 cents

One sum-preserving allocation:
  A receives 334 cents
  B receives 334 cents
  C receives 333 cents
  Total = 1001 cents
~~~

You cannot simply round all three shares to 334 cents, because the sum would be 1002 cents. You need a deterministic, reproducible **remainder allocation rule**, such as prioritizing by a stable ID ordering or business policy.

**Testable invariant:**

\[
\sum_{i=1}^{n} allocatedMinor_i = totalMinor
\]

This is why integer minor units are often helpful for finalized amounts: allocated sums can be verified with exact integer equality rather than approximate floating-point comparisons.

## 9. Java BigDecimal: One Way to Handle Exact Decimals

In Java, `BigDecimal` is well suited for many monetary calculations requiring exact decimal arithmetic, provided it is **constructed properly**.

### Avoid Constructing BigDecimal Directly from `double`

~~~java
import java.math.BigDecimal;

BigDecimal wrong = new BigDecimal(0.1);
BigDecimal correct = new BigDecimal("0.1");

System.out.println(wrong);
// May print a long decimal string reflecting the binary approximation of 0.1.

System.out.println(correct);
// 0.1
~~~

`new BigDecimal(0.1)` receives an **already approximated `double` value**; it cannot know the developer intended exact decimal `0.1`. Constructing from a string or parsing directly from a decimal token avoids this initial precision loss.

`BigDecimal.valueOf(0.1)` in Java typically yields an intuitive decimal based on the canonical string representation of the `double`, yet if the `double` already lost significant digits in an earlier step, `valueOf` **cannot recover the original data**. For monetary inputs, avoid passing through `double` altogether.

### Computing Totals and Rounding

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

public class DecimalMoneyExample {
    public static void main(String[] args) {
        BigDecimal unitPrice = new BigDecimal("19.99");
        BigDecimal quantity = new BigDecimal("3");
        BigDecimal gross = unitPrice.multiply(quantity);

        BigDecimal discountRate = new BigDecimal("0.15");
        BigDecimal discount = gross.multiply(discountRate);
        BigDecimal payable = gross.subtract(discount)
                .setScale(2, RoundingMode.HALF_UP);

        System.out.println(gross);     // 59.97
        System.out.println(discount);  // 8.9955
        System.out.println(payable);   // 50.97
    }
}
~~~

This example intentionally keeps the discount at intermediate precision, then rounds the final payable amount. If business policy requires rounding line-level discounts first, the formula must be adjusted accordingly.

### Division Requires a Rounding Rule

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal one = new BigDecimal("1");
BigDecimal three = new BigDecimal("3");

BigDecimal result = one.divide(three, 2, RoundingMode.HALF_EVEN);
System.out.println(result); // 0.33
~~~

`1 / 3` has no finite decimal representation. Calling `BigDecimal.divide` without specifying how to handle non-terminating expansions throws an exception. For money, choose precision/scale and rounding mode according to business semantics.

### Do Not Confuse `equals` with Numeric Comparison

~~~java
BigDecimal a = new BigDecimal("1.0");
BigDecimal b = new BigDecimal("1.00");

System.out.println(a.equals(b));     // false
System.out.println(a.compareTo(b));  // 0
~~~

`BigDecimal.equals` compares scale as well as value, whereas `compareTo` compares numeric value. In logic checking “do two amounts have the same value?”, choose the right comparison method, and **never forget the currency**. Two equal `BigDecimal` values do not mean 100 USD equals 100 EUR.

## 10. Safely Converting BigDecimal to Integer Minor Units

Suppose the API receives `"19.99"` USD and the business has defined a storage scale of 2.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

public class MinorUnitConversion {
    public static long toMinorUnitsExact(
            String amountMajor,
            int scale
    ) {
        BigDecimal amount = new BigDecimal(amountMajor);

        // Do not silently round if input precision exceeds the contract.
        BigDecimal normalized = amount.setScale(
                scale,
                RoundingMode.UNNECESSARY
        );

        return normalized.movePointRight(scale).longValueExact();
    }

    public static void main(String[] args) {
        System.out.println(toMinorUnitsExact("19.99", 2)); // 1999
        System.out.println(toMinorUnitsExact("1500", 0));  // 1500

        // toMinorUnitsExact("19.999", 2) will throw an error:
        // must not secretly round to 20.00.
    }
}
~~~

This is an **intentionally non-rounding converter**. If the system genuinely accepts input amounts with extra decimal digits and requires rounding, perform rounding in an **explicit business step prior to conversion**.

`longValueExact()` detects when the integer value cannot fit in a Java `long`. Do not use `longValue()` for money if truncation or overflow is unacceptable.

### Guard Against Overflow Even When Using Integers

Java `long` has bounds:

\[
-2^{63} \leq n \leq 2^{63}-1
\]

Therefore, adding large amounts or multiplying quantities can overflow:

~~~java
long totalMinor = Math.addExact(8_000L, 3_000L);
long lineMinor = Math.multiplyExact(1_999L, 3L);
~~~

`Math.addExact` and `Math.multiplyExact` throw an exception when the result overflows `long`; this is safer than allowing silent wraparound. If the data domain truly exceeds `long`, use `BigInteger`, a decimal type, or a different unit/scale design.

## 11. JavaScript: Validating Numeric Data Before Sending to NoSQL

In JavaScript, if you choose **integer minor units as a JSON number**, you must check **safe integer**:

~~~javascript
function assertSafeMinorUnits(amountMinor) {
  if (!Number.isSafeInteger(amountMinor)) {
    throw new Error("amountMinor must be a safe integer");
  }
  if (amountMinor < 0) {
    throw new Error("amountMinor must not be negative");
  }
}

assertSafeMinorUnits(1999); // valid
assertSafeMinorUnits(19.99); // error: not an integer
assertSafeMinorUnits(Number.MAX_SAFE_INTEGER + 1); // error
~~~

This snippet is for **non-negative monetary amounts**, such as sale prices. For balances, refunds, or adjustment entries that may be negative, do not blindly enforce `amountMinor >= 0`; design signs and transaction types explicitly.

### Beware of Integer Multiplication

Both operands being safe integers **does not guarantee their product remains safe**:

~~~javascript
const unitMinor = 9007199254740000;
const quantity = 10;

console.log(Number.isSafeInteger(unitMinor)); // true
console.log(Number.isSafeInteger(quantity));  // true

const totalMinor = unitMinor * quantity;
console.log(Number.isSafeInteger(totalMinor)); // false
~~~

Validate **the result of addition/multiplication** or use big integers. Do not validate only the individual inputs and assume the total is always exact.

### Parsing Large Numeric Strings with the Right Type

~~~javascript
function parseUnsignedMinorString(raw) {
  if (typeof raw !== "string" || !/^(0|[1-9][0-9]*)$/.test(raw)) {
    throw new Error("Invalid nonnegative integer string");
  }
  return BigInt(raw);
}

const amountMinor = parseUnsignedMinorString("9007199254740993");
console.log(amountMinor + 2n); // 9007199254740995n
~~~

This example only handles **non-negative integers**, and `BigInt` has no fractional part. When division yielding fractions or multi-currency arithmetic is needed, define rounding/scale explicitly; `BigInt` does not act as a decimal type by itself.

### Storing as String Must Not Lose Arithmetic Capability

A JSON API like:

~~~json
{
  "amountMinor": "9007199254740993",
  "currency": "USD"
}
~~~

is chosen to preserve digits across parsers; however, the application must not do:

~~~javascript
const amount = Number(payload.amountMinor);
// Precision may be lost.
~~~

Instead, parse using `BigInt` or the appropriate decimal/big-integer type, then validate bounds. If data is stored in a **string** column/attribute in the DBMS, lexicographical sorting is not numeric sorting:

~~~text
Lexicographic string order:
  "100" < "20"

Numeric order:
  20 < 100
~~~

Therefore, you cannot treat “store numbers as strings” as a complete solution. Consider **query, index, and aggregation requirements** alongside precision preservation.

## 12. Invalid Numbers and Surprising JSON Behaviors

JavaScript has numeric values `NaN` and `Infinity`, yet standard JSON **has no corresponding literals**.

~~~javascript
const raw = {
  ratio: NaN,
  overflow: Infinity
};

console.log(JSON.stringify(raw));
// {"ratio":null,"overflow":null}
~~~

If the application does not validate before serializing, a bad calculation result can silently turn into `null` in JSON, causing downstream systems to interpret it as “missing data” instead of “invalid calculation”.

Therefore, validate explicitly:

~~~javascript
function assertFiniteNumber(value) {
  if (typeof value !== "number" || !Number.isFinite(value)) {
    throw new Error("Expected a finite number");
  }
}
~~~

A JSON number with a huge exponent can also become non-finite in a parser using binary64:

~~~javascript
const doc = JSON.parse('{"magnitude":1e309}');
console.log(doc.magnitude); // Infinity in JavaScript
~~~

This demonstrates that **valid JSON syntax does not guarantee a valid application value domain**. Validate after parsing and enforce appropriate numeric bounds before persisting.

### Distinguishing `0`, `null`, and Missing Fields

~~~json
{"amountMinor": 0}
~~~

differs from:

~~~json
{"amountMinor": null}
~~~

and differs from:

~~~json
{}
~~~

For example:

- `0` may be a valid amount, such as a free order.
- `null` may mean the amount has not been computed yet, if the contract allows it.
- A missing field may indicate corrupted data or a legacy-schema document.

Do not automatically coerce all of them to `0` via a default if the system must distinguish **free**, **unknown price**, and **malformed data**.

### Negative Numbers and Negative Zero

JSON allows writing `-0`. In JavaScript, `-0 === 0` is `true`, though some operations distinguish the sign of zero. For money, normalize zero values per the contract to avoid unnecessary representation variants in payloads.

For refunds, negative numbers can carry clear semantics; however, some designs keep `amountMinor` always non-negative paired with `transactionType` (DEBIT/CREDIT/REFUND) to avoid sign confusion. No single rule fits every ledger; what matters is **never allowing arbitrary negative numbers in fields intended only for positive prices**.

## 13. Designing JSON Schema for Monetary Amounts

JSON Schema validates **payload shape**: types, required fields, value ranges, patterns, enums, etc. However, the schema must match the representation range that participating systems actually support.

### Case A — JavaScript-Safe Integer Minor Units

For an API serving only USD and non-negative prices, bounded within the safe integer range:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "UsdPrice",
  "type": "object",
  "required": ["amountMinor", "currency"],
  "additionalProperties": false,
  "properties": {
    "amountMinor": {
      "type": "integer",
      "minimum": 0,
      "maximum": 9007199254740991
    },
    "currency": {
      "const": "USD"
    }
  }
}
~~~

This is an **illustrative API contract**, not a mandatory limit for all DBMSs. The `maximum` value is chosen because JavaScript `Number` clients can safely represent every integer in that range.

Issues that still must be handled outside JSON Schema:

- Does the DBMS storage type match the published range?
- Can totals after addition/multiplication exceed the limit?
- Has anyone already truncated digits from a large integer **before JSON Schema runs**?
- Is `amountMinor` understood as cents because `currency` is fixed to USD by contract?

**Caution:** if a parser already rounded a large JSON number before passing it to the validator, the validator **cannot recover the original integer token** from the rounded value. When preserving large numbers is required, use lossless parsing or strings in the contract.

### Case B — Syntax-Controlled Decimal String

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "UsdPriceDecimalString",
  "type": "object",
  "required": ["amount", "currency"],
  "additionalProperties": false,
  "properties": {
    "amount": {
      "type": "string",
      "pattern": "^(0|[1-9][0-9]*)(\\.[0-9]{1,2})?$"
    },
    "currency": {
      "const": "USD"
    }
  }
}
~~~

This pattern permits strings like `"0"`, `"19.9"`, `"19.99"`, while rejecting negative values, plus signs, or more than two decimal places. It **only constrains syntax**, not maximum numeric value or other business rules. To check whether `"9999999999999999999999.99"` is allowed, the application must parse it as a decimal and check bounds.

If supporting multiple currencies, define **per-currency scales** and specific rules when values have different numbers of decimal places. Do not blindly apply a global `multipleOf: 0.01` to all monetary amounts.

### Are `number`, `integer`, and `multipleOf` Enough to Guarantee Monetary Accuracy?

JSON Schema distinguishes `number` and `integer` under JSON Schema semantics, but:

- It does not dictate the in-memory type of every parser.
- A floating-point-based validator may struggle with certain decimal values or `multipleOf` unless it uses appropriate numeric algorithms.
- It does not define tax calculation, rounding, currency conversion, or idempotency.
- It cannot rescue data already rounded prior to validation.

Therefore, pair schemas with **application-layer parsing and calculation rules** and appropriate DBMS storage types.

## 14. Modeling a Monetary Transaction Document

Suppose a payment system needs to store the finalized settled amount without needing deeper-scale unit prices. A JSON representation might be:

~~~json
{
  "paymentId": "PAY-1001",
  "schemaVersion": 2,
  "currency": "USD",
  "amountMinor": 5097,
  "status": "CAPTURED",
  "createdAt": "2026-11-14T08:00:00Z"
}
~~~

Business contract:

~~~text
paymentId:
  Stable payment identifier, never use floating-point.

currency:
  Currency code in the system's supported currency catalog.

amountMinor:
  Finalized amount in the minor unit defined for currency.
  Non-negative for standard payment capture.
  Not "dollars", and not binary floating-point.

schemaVersion:
  Data contract version to distinguish field interpretation.
~~~

### When Money Involves Two Currencies

Avoid:

~~~json
{
  "total": 100,
  "sourceCurrency": "USD",
  "targetCurrency": "VND"
}
~~~

because is `total` the amount **before or after conversion**? Which exchange rate, at what timestamp, and with what rounding?

A clearer representation may be needed:

~~~json
{
  "conversionId": "FX-1001",
  "source": {
    "amountMinor": 10000,
    "currency": "USD"
  },
  "target": {
    "amountMinor": 2500000,
    "currency": "VND"
  },
  "rate": "25000",
  "rateDirection": "VND_PER_USD",
  "rateCapturedAt": "2026-11-14T08:00:00Z",
  "roundingPolicy": "SETTLEMENT_V1"
}
~~~

This example assumes **100.00 USD = 2,500,000 VND** at an illustrative rate of 25,000 VND/USD; **it is not a live market rate**. Real systems also involve spreads, fees, settlement rules, rate dates, and rate precision.

The goal is to show that **currency conversion is a calculation with source data and rules**, not simply renaming the currency on a single number.

### Do Not Confuse With Measurement Decimals

A sensor document:

~~~json
{
  "deviceId": "D-17",
  "temperatureC": 28.4375,
  "confidence": 0.998
}
~~~

may accept binary64 in some applications if measurement error and calculations are controlled within domain tolerances. Temperature readings with physical measurement noise are fundamentally different from **charging exactly 19.99 USD**. Forcing every sensor metric into `Decimal128` does not necessarily yield commensurate benefits.

## 15. Choosing Types and Indexes by Access Path

In NoSQL, storage type selection affects **comparisons, sorting, indexes, and aggregations**:

| Storage type | Numeric queries | Sorting / range conditions | Notes |
| --- | --- | --- | --- |
| BSON Int64 | Supports integer arithmetic per DBMS semantics | By numeric value | Driver must preserve int64 |
| BSON Decimal128 | Supports decimal operations per DBMS capabilities | By numeric value | Must control precision/rounding |
| BSON Double | Supports floating-point operations | By approximate numeric value | Risk of imprecise decimal money representation |
| Digit string | Requires parsing/casting for numeric math | Defaults to string order, not numeric order | Preserves digits, but lacks automatic numeric semantics |
| DynamoDB Number | Has DBMS numeric attribute semantics | Per DynamoDB condition/index capabilities | API encodes values as strings in AttributeValue |

For example, if a MongoDB collection contains:

~~~json
{"price": "100"}
{"price": "20"}
{"price": "9"}
~~~

then sorting by string `price` does not match numeric sorting `9, 20, 100`. Adding a `priceNumber` field for lookups can help in some systems, yet introduces **two representations** that must be kept consistent. Whenever possible, pick the **right numeric type in the DBMS** and keep the JSON API format explicit, rather than relying on strings everywhere.

### Beware of Mixed Types in the Same Field

Suppose legacy data has:

~~~text
price = "199.00"       (string)
price = 199.00         (double)
price = Decimal128     (decimal)
~~~

A filter or index on `price` will behave according to the DBMS's type comparison rules. Do not trust query results when strings, doubles, and decimals are mixed in the same field. In MongoDB, BSON defines type ordering and comparison rules; numeric values can compare differently from string values. The system must **clean and unify types**, not just add an index.

An inspection query could be:

~~~javascript
db.products.find({
  price: { $type: "string" }
});

db.products.find({
  price: { $type: "double" }
});

db.products.find({
  price: { $type: "decimal" }
});
~~~

These commands only illustrate **how to identify field types in MongoDB**, not an automatic migration. Before converting, verify whether source values retain sufficient accuracy.

## 16. Concurrent Operations on Money: Precision Alone Is Not Enough

Storing money as integer minor units or `Decimal128` **does not automatically protect balance invariants across concurrent requests**.

Suppose a wallet has `balanceMinor = 1000` cents. Two requests simultaneously try to debit 700 cents:

~~~text
Client A reads 1000 cents → sufficient
Client B reads 1000 cents → sufficient

A writes balance 300.
B writes balance 300.

Both A and B report debiting 700, even though final balance only dropped by 700.
~~~

This is a **lost update**. Exact integer types do not resolve the race between check and write.

One design pattern in MongoDB is **condition and update in a single command on one document**, for example with amounts within representable numeric bounds:

~~~javascript
const debitMinor = 700;

const result = db.wallets.updateOne(
  {
    _id: "W-1001",
    balanceMinor: { $gte: debitMinor }
  },
  {
    $inc: { balanceMinor: -debitMinor }
  }
);

if (result.matchedCount !== 1) {
  // Insufficient balance, wallet does not exist, or condition did not match.
}
~~~

This is a **conceptual pattern**, not a complete e-wallet system. You must define the type of `balanceMinor`, sign handling, permissions, transaction scope, idempotency, offsetting ledger entries, auditing, and timeout handling. If the application uses JavaScript `Number` for `debitMinor`, ensure it is a safe integer.

**Distinguish two layers of correctness:**

1. **Arithmetic precision:** addition/subtraction introduces no digit drift.
2. **Atomicity and business invariants:** concurrent updates cannot corrupt balances, duplicate requests are rejected, and the ledger stays consistent.

A financial system needs both; choosing `Decimal128` without designing transactions and auditing is not enough.

## 17. JSON Across Multiple Languages: Which Contract Is Safe?

Suppose a Java backend stores money in `BigDecimal` or `long`, while a JavaScript frontend receives it over HTTP JSON. Options include:

### Option 1 — JSON Number as Bounded Integer Minor Units

~~~json
{
  "amountMinor": 1999,
  "currency": "USD"
}
~~~

**Suitable when:** values are bounded within JavaScript's safe integer range, all parties understand the scale, and calculations stay within bounds. Advantage: simple API, easy to work with numbers.

**Unsuitable when:** integers can exceed safe integers or a client might parse into a narrower numeric type without control.

### Option 2 — JSON String as Integer Minor Units

~~~json
{
  "amountMinor": "9007199254740993",
  "currency": "USD"
}
~~~

**Suitable when:** large integers must be preserved intact across parsers. All parties must parse with `BigInteger`/`BigInt` or an appropriate big-integer type, validate format, and manage sorting/indexing in the DBMS.

### Option 3 — JSON String as Decimal Major Units

~~~json
{
  "amount": "19.99",
  "currency": "USD"
}
~~~

**Suitable when:** exact decimals are needed, especially for unit prices and intermediate calculations. All parties parse with a decimal library, and define precision/scale and rounding policies before persisting or converting to minor units.

### Option 4 — Type-Tagged JSON, Such as Extended JSON

~~~json
{
  "amount": {
    "$numberDecimal": "19.99"
  },
  "currency": "USD"
}
~~~

**Suitable when:** a specific integration contract understands Extended JSON and needs to preserve BSON types. Unsuitable when consumers expect ordinary business JSON and lack a specialized parser.

**There is no single “standard JSON money format” for every application.** Pick one representation with clear rules and ensure every language/driver preserves its meaning.

## 18. Migrating from Floating-Point to Decimal or Minor Units

Suppose a legacy system stores:

~~~json
{
  "orderId": "O-1001",
  "currency": "USD",
  "total": 19.99
}
~~~

in a `total` field parsed and stored as binary64. Later, the system wants to migrate to:

~~~json
{
  "orderId": "O-1001",
  "schemaVersion": 2,
  "currency": "USD",
  "totalMinor": 1999
}
~~~

Do not assume that multiplying every old `total` by 100 and casting to integer **always recovers the exact original data**. For values that underwent floating-point arithmetic, rounding may already be wrong; there may also be bugs from legacy pricing, tax, or FX rules.

### Questions to Answer Before Migrating

1. **Origin of old values:** were they entered from decimal strings, computed through multiple float operations, or rounded once?
2. **Currency and scale:** is the currency known for certain on every record?
3. **Value range:** do any amounts exceed the target integer range?
4. **Legacy rounding rules:** is there an existing contract or algorithm version?
5. **Anomalous documents:** null, missing, string, NaN after conversion, negative values, unsupported currencies.
6. **Consumer impact:** APIs, reports, search indexes, caches, import/export jobs.
7. **Reconciliation evidence:** can records be checked against original invoices, payment gateways, or ledgers?

### Controlled Migration

A workflow:

~~~text
1. Measure record counts by data type and schema version.
2. Define target representation, scale, rounding, and limits.
3. Deploy readers supporting both v1 and v2.
4. New writers produce only v2 data.
5. Backfill in batches, with IDs and checkpoints.
6. For legacy records:
     - Prefer authoritative decimal/ledger sources if still available.
     - If only double exists, apply an approved conversion policy.
     - Reject/quarantine records that cannot be determined accurately.
7. Reconcile per transaction and in aggregate reports.
8. Switch all consumers to v2 when safe.
9. Remove v1 support after verifying completion.
~~~

### Do Not Blindly “Round and Move On” Historical Data

If a value was rounded to `9007199254740992` before storage while the original token was `9007199254740993`, **no conversion algorithm can reliably deduce the original token solely from the rounded number**.

Similarly, if product prices were miscalculated by floats across multiple steps and the payment total was settled under an old algorithm, a migration cannot arbitrarily alter the settled total and call it accurate. You need **authoritative data sources, correction policies, and an audit trail**.

## 19. Anti-Patterns When Using JSON and NoSQL

| Anti-pattern | Why it is dangerous | Mitigation |
| --- | --- | --- |
| Using `double` for money needing exact reconciliation | Binary representation error | Integer minor units or appropriate decimal |
| Storing `amount: 1999` without recording scale | Unclear whether it means 19.99 USD or 1,999 USD | `amountMinor` + currency or scale metadata |
| Assuming every currency has 2 decimal places | Wrong for VND, JPY, KWD, and other rules | System-managed currency/scale table |
| Sending large int64 in a JSON number to JavaScript | Exceeds safe integer, loses digits | String or contract-backed lossless parser |
| Using `BigInt` then calling `JSON.stringify` directly | Serialization throws an error | Encode as string or agreed format |
| Treating `"19.99"` strings as numbers in DBMS | Sort/index may use lexicographic order | Parse and store an appropriate numeric type |
| Creating `BigDecimal` from a rounded `double` | Cannot recover original decimal digits | Parse from decimal string/token |
| Calling `toFixed(2)` only at display time | Cosmetic only; does not fix prior calculation errors | Consistent calculation/rounding rules |
| Rounding too early | Invoice totals drift | Choose proper intermediate precision and rounding point |
| Adding amounts across different currencies | Sum is meaningless | Convert with explicit rate, direction, policy, and timestamp |
| Not checking for overflow | Integer sums or products wrap silently | Sufficiently wide types, exact arithmetic, domain bounds |
| Mixing string/double/decimal in the same field | Unpredictable queries/indexes/aggregations | Validation, migration, and schema versioning |
| Turning NaN/Infinity errors into `null` | Masks faulty calculations | Validate finite numbers before serialization |
| Assuming `Decimal128` prevents concurrent write races | Lost updates still happen despite arithmetic precision | Atomic conditional updates/transactions |
| Dual-writing decimal total and minor total out of sync | Two monetary sources can diverge | Pick one authoritative source, derive the other by rule |

## 20. Testing Edge Cases for Numbers and Money

Tests should not cover only simple prices like 10 or 100. Cases to watch closely:

### 20.1. Serialization Round-Trip Testing

If the contract uses strings for large integers:

~~~text
Input: "9007199254740993"
  → Parse BigInt/BigInteger
  → Persist with appropriate type
  → Read back
  → Serialize as JSON string
Output must be: "9007199254740993"
~~~

If the output is `"9007199254740992"`, some step rounded and lost a digit.

### 20.2. Addition/Subtraction and Allocation Testing

Example:

~~~text
Input:
  totalMinor = 1001
  recipients = 3

Output:
  allocations = [334, 334, 333]

Assertions:
  all allocations are non-negative integers
  sum(allocations) = totalMinor
  max(allocations) - min(allocations) <= 1
~~~

For negative amounts or multiple fee types, adjust assertions to match business rules; the test above only covers evenly splitting a **non-negative** total.

### 20.3. Rounding Testing

Maintain a test table approved by the business:

| Decimal input | Target scale | Rounding mode | Expected |
| --- | ---: | --- | --- |
| `1.005` | 2 | HALF_UP | `1.01` |
| `1.005` | 2 | HALF_EVEN | `1.00` |
| `1.015` | 2 | HALF_EVEN | `1.02` |
| `-1.005` | 2 | HALF_UP | `-1.01` |
| `100.000` | 2 | UNNECESSARY | `100.00` |
| `19.999` | 2 | UNNECESSARY | Error because rounding is required |

These expected results assume inputs were parsed as **exact decimals**, without passing through `double`.

### 20.4. Value Domain Testing

- Value of 0, minimum and maximum valid amounts.
- Negative numbers in fields where negatives are forbidden.
- Fractional numbers in fields requiring integers.
- Integers near `Number.MAX_SAFE_INTEGER`.
- Values exceeding `long` or storage decimal limits.
- Strings with spaces, thousand separators, locale commas, or out-of-contract exponents.
- `null`, missing fields, wrong types.
- Extremely long numeric strings causing high parse/memory cost.
- Invalid or unsupported currencies.
- Two clients concurrently updating the same balance/order.
- Retried requests after timeout.

These tests help uncover **digit loss**, **unit mismatches**, and **concurrent update violations**.

## 21. Practice Exercises

### Exercise 1 — Detecting Precision Loss Over JSON

An API returns:

~~~json
{"ledgerEntryId": 9007199254740993}
~~~

The JavaScript frontend uses `JSON.parse` and sends that ID back to the backend. Explain the risk and propose another JSON representation that preserves the ID.

**Hint:** JavaScript `Number` cannot distinguish all integers greater than `2^53 - 1`. Long IDs should be sent as strings and never converted via `Number`.

### Exercise 2 — Currency Unit Conversion

Given three records:

~~~json
{"amountMinor":1999,"currency":"USD"}
{"amountMinor":1999,"currency":"VND"}
{"amountMinor":1999,"currency":"KWD"}
~~~

Suppose the contract uses scales USD=2, VND=0, KWD=3. Interpret each major amount and explain why the three `amountMinor` values cannot be summed to form a total.

**Hint:** they are 19.99 USD, 1,999 VND, and 1.999 KWD respectively. Different currencies cannot be meaningfully summed without conversion.

### Exercise 3 — Java BigDecimal

Why does:

~~~java
new BigDecimal(0.1)
~~~

differ from:

~~~java
new BigDecimal("0.1")
~~~

in a monetary calculation context?

**Hint:** the `double` literal `0.1` is already binary-approximated before being passed to the constructor; the string `"0.1"` preserves the exact specified decimal digits.

### Exercise 4 — Rounding Rules

An invoice has three lines, each with an unrounded price of `0.335 USD`. Compute:

1. The total if each line is rounded with HALF_UP to two decimal places.
2. The total if all three lines are summed first and then rounded with HALF_UP.
3. The difference and why the system must choose a single rule.

**Hint:** the results are 1.02 USD and 1.01 USD; a 0.01 USD discrepancy.

### Exercise 5 — Schema Design for Multi-Currency Orders

An application has orders in USD, VND, JPY, and KWD. Propose a suitable business JSON schema for **finalized** monetary amounts. Specify:

- Which fields are needed to identify currency and amount unit?
- Should `price` of type `double` be allowed?
- If the JavaScript frontend must read amounts exceeding safe integers, which payload type should be chosen?
- When reporting totals across multiple currencies, what conversion metadata must be stored?

**Hint:** one approach is `currency + amountMinor` with per-currency scale rules, using strings for integers exceeding the safe range of common JSON parsers.

### Exercise 6 — Numeric Types in MongoDB

A collection has an `amount` field mixing `"19.99"` strings, doubles, and `Decimal128`. Why do indexes or sorts on `amount` fail to guarantee consistent numeric semantics? Propose a safe way to inventory, convert, and version the data.

**Hint:** distinguish existing data types, identify authoritative sources, define conversion/rounding rules, inspect malformed records, and account for legacy consumers.

### Exercise 7 — E-Wallet Balance

A wallet stores its balance in integer minor units. Two requests simultaneously debit 700 cents from a 1,000-cent balance. If each request reads first and updates afterward, what can happen? Is using an integer type enough to prevent bugs?

**Hint:** integers provide arithmetic precision, not read–check–write atomicity. Conditional updates/transactions and idempotency rules are required.

### Exercise 8 — Allocating Money

Write pseudocode to split 1,001 cents evenly among three recipients such that:

- Every share is an integer number of cents.
- No recipient gets a negative amount.
- Shares differ by at most 1 cent.
- The sum is exactly 1,001 cents.

**Hint:** perform integer division and distribute the remainder in a deterministic order.

## 22. Sample Monetary Specification for Cross-Service Alignment

A development team might document the data contract as follows:

~~~yaml
field: totalMinor
businessMeaning: "Final charged amount"
currencyField: currency
amountUnit: "Currency-specific minor unit"
minorScaleSource: "Versioned supported-currency configuration"
jsonRepresentation:
  type: string
  reason: "Preserve all integer digits across JSON consumers"
internalRepresentation:
  java: "BigInteger or bounded long after range check"
  javascript: "BigInt after strict string validation"
databaseRepresentation:
  mongodb: "BSON Int64 when within range, or another approved exact numeric representation"
constraints:
  - "Integer amount"
  - "Nonnegative for capture operations"
  - "Currency must be supported"
  - "No implicit binary floating-point conversion"
arithmetic:
  - "Overflow checked"
  - "No addition across different currencies"
rounding:
  input: "Defined by pricing/settlement business rule"
  finalAmount: "Already quantized to the selected minor unit"
schemaVersion: 2
verification:
  - "Round-trip exactness"
  - "Currency scale cases"
  - "Maximum amount and overflow"
  - "Idempotency and concurrent updates"
~~~

This is an **illustrative specification template**, not an executable MongoDB or JSON Schema configuration. Systems that do not require large amounts may choose JSON numbers bounded by safe integers; systems needing decimals may use decimal strings backed by exact decimal types in the backend. The core principle is that **decisions must be explicit and consistent across all layers**.

## 23. Key Takeaways

When designing numeric types and schemas in NoSQL, distinguish three aspects:

**First — numeric types are a representation commitment.** A JSON number carries no `int64` or exact decimal tag. When parsed into JavaScript `Number`, large integers can lose digits and decimal fractions like `0.1` undergo binary approximation. MongoDB BSON, Java `BigDecimal`, and other numeric types each have specific capabilities, yet are not automatically preserved across arbitrary JSON payloads.

**Second — money requires units and business rules.** Use **integer minor units** for finalized settled amounts or **exact decimals** for calculations requiring finer decimal places. Always store currency, choose appropriate scales, guard against overflow, and specify rounding timing and modes. Never assume every currency has two decimal places.

**Third — accuracy must be protected end-to-end.** An exact numeric type in the DBMS will not help if the API parses inputs into `Number` and rounds them before writing. Nor does an exact monetary amount by itself prevent lost updates or duplicate request processing. Validation, serialization, storage, arithmetic, transactions, migrations, reconciliation, and testing must all follow the same contract.

**Practical rule:** for each numeric field, explicitly document its **meaning, unit, value range, precision/scale, storage type, JSON encoding, allowed arithmetic, and rounding rule** before implementation. This is the foundation for leveraging flexible NoSQL schemas without compromising the accuracy of critical data.
