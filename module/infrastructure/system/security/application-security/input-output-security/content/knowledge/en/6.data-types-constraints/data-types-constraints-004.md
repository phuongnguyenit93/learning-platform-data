# Numeric Precision, Scale, and Overflow

Numeric values are commonly used to determine payment amounts, granted quantities, allowed quotas, memory sizes, or transaction states. An input can be syntactically valid as a number and still corrupt calculations if the application chooses an unsuitable data type, leaves precision or scale limits unclear, rounds inconsistently, or fails to guard against overflow. Such bugs can lead to financial loss, quota bypass, incorrect resource allocation, bypassed limit checks, or data divergence between the API and database.

Within the scope of SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, this lesson explains how to represent and validate numbers safely from input ingestion through calculation, storage, and response serialization. The focus is on understanding precision (number of significant digits), scale (number of digits after the decimal point), overflow/underflow, numeric type selection, and rounding policies. Every application layer must agree on units, value ranges, and arithmetic rules so numeric data is never interpreted differently across tiers.

## 1. What are precision, scale, and range?

These three concepts are frequently confused:

- **Precision** is the number of significant digits a data type or representation can hold. For database decimal types, precision is typically the total declared digit count.
- **Scale** is the number of digits to the right of the decimal point. For DECIMAL(12, 2), precision is 12 and scale is 2.
- **Range** is the minimum and maximum value span a type or column can represent.

With DECIMAL(p, s), p is the total digit count and s is the number of fractional digits. The maximum number of integer digits is p - s. For example, DECIMAL(12, 2) holds at most 10 integer digits and 2 fractional digits; the largest positive value is 9,999,999,999.99. Values with more integer digits exceed precision; values with more fractional digits must be handled according to the system's rounding or rejection rules.

| Concept | Example | Question to answer |
|---|---|---|
| Precision | DECIMAL(12, 2) holds 12 total digits. | How many digits can be preserved? |
| Scale | DECIMAL(12, 2) has 2 digits after the decimal point. | How much fractional granularity must be kept? |
| Integer range | A 32-bit integer has a finite representable range. | What are the minimum and maximum values? |
| Overflow | Addition or multiplication exceeds the representable range. | Does the system reject, error, wrap, or produce a wrong result? |
| Underflow | Value is too small for the type's resolution. | Does the value round to 0 or lose accuracy? |
| Rounding | 12.345 stored at scale 2. | Which rounding rule applies and at which step? |

Precision and scale are not merely storage choices—they are part of the business contract. Monetary amounts, exchange rates, percentages, material quantities, and coordinates each have distinct precision/scale needs. You cannot pick one generic decimal type for all quantities without specifying units and acceptable error tolerances.

## 2. Numeric type families and safety properties

### 2.1. Fixed-width integers

Integer types such as signed 32-bit, signed 64-bit, or unsigned 64-bit have fixed representable ranges. For example:

| Type | Minimum value | Maximum value |
|---|---:|---:|
| Signed 8-bit | -128 | 127 |
| Signed 16-bit | -32,768 | 32,767 |
| Signed 32-bit | -2,147,483,648 | 2,147,483,647 |
| Signed 64-bit | -9,223,372,036,854,775,808 | 9,223,372,036,854,775,807 |
| Unsigned 32-bit | 0 | 4,294,967,295 |

Integer types suit counts, numeric IDs, whole-unit quantities, or money represented in minor units. However, the width must suffice for the entire data lifecycle. A database column may hold 64-bit integers while JavaScript clients only represent integers accurately up to 2^53 - 1. Serializing large numbers as JSON numbers and parsing them in JavaScript can alter the value even though the database stored it accurately.

Overflow behavior depends on the language, type, and compiler flags. Some environments wrap modulo two's complement; some throw exceptions; some languages treat signed overflow as undefined behavior. Never rely on default behavior. Check bounds before arithmetic or use checked arithmetic operations and reject out-of-range results.

### 2.2. Binary floating-point numbers

Float and double typically follow IEEE 754. They represent numbers using a sign, exponent, and significand in base 2. Many common decimal fractions have no finite binary representation, so results are only approximations. For example, adding 0.1 + 0.2 can yield roughly 0.30000000000000004 instead of exactly 0.3.

Floating-point types are useful for simulations, graphics, physical measurements, and scientific algorithms that tolerate approximation error. They are generally unsuitable for storing and calculating money, balances, or values requiring exact comparison in currency units. Exact equality checks can fail due to accumulated rounding error; epsilon comparisons fit only when an error tolerance is explicitly defined, not as a general fix for monetary logic.

Floats also carry special values such as NaN, +Infinity, -Infinity, and potentially signed zero. These values can break validation and comparison assumptions: NaN is not equal to itself, while Infinity can bypass naive type checks that only assert “this is a number”. Check finiteness before using floating-point values.

### 2.3. Exact decimals

Decimals store or compute numbers in base 10, which generally fits currencies, rates, and quantities governed by decimal rules. Databases typically provide NUMERIC or DECIMAL with fixed precision and scale. Some languages offer decimal types or arbitrary-precision decimal libraries.

Decimals do not automatically solve every problem. The application must still choose precision, scale, bounds, rounding rules, and out-of-range behavior. A decimal calculation can stay exact in intermediate steps yet be rounded when written to a column with lower scale. If each layer picks a different scale, final totals can still diverge.

### 2.4. Large integers and BigInt

BigInt or arbitrary-width integer types represent large integers without precision loss within available resource limits. They are useful when computing money in minor units or handling large counters. However:

- BigInt represents integers only; it does not replace decimals for fractions requiring scale.
- Not all APIs or libraries support BigInt natively.
- JavaScript's JSON.stringify does not serialize BigInt by default; convert to string or the API's specified format.
- Do not mix BigInt and Number in arithmetic; convert deliberately and check bounds.
- Arbitrary-size integers can still exhaust CPU/memory if inputs with millions of digits are accepted.

## 3. Choosing representations by business meaning

Never pick a numeric type merely for convenience in the programming language. Start from units and business rules:

| Data | Commonly suitable representation | What to define |
|---|---|---|
| Money in a single currency | Integer in minor units or DECIMAL/NUMERIC | Currency decimal places, transaction limits, rounding rules. |
| Exchange rate | DECIMAL/NUMERIC with sufficient scale | Source precision, effective time, conversion rounding rules. |
| Percentage / rate | Decimal or integer in basis points | Whether stored as 0.125, 12.5, or 1250 basis points. |
| Material quantity | Integer if discrete units only; decimal if fractional | Unit of measure, smallest increment, inventory limits. |
| Duration | Integer in milliseconds/microseconds or agreed decimal | Unit, resolution, time bounds. |
| Physical measurement | Float/double or decimal depending on tolerance | Allowed error tolerance, resolution, comparison rule. |
| ID / counter | Sufficiently wide integer or non-numeric identifier | Must not overflow; must not lose precision across JSON and clients. |

For currency, never assume every currency has two decimal places. Some currencies have no fractional subunit in normal settlement, while others use three decimal places. Pull rules from an authoritative currency configuration and state storage units explicitly. When using minor units, field names should reflect the unit, such as amountMinorUnits, rather than simply amount.

When storing money as minor-unit integers, perform arithmetic in a wide enough type. For instance, unit price times quantity can overflow even when each operand individually is valid. When using DECIMAL, choose precision large enough for maximum values and intermediate products, not just typical single-line totals.

## 4. Controlling overflow and underflow

Overflow occurs when an operation's result exceeds the maximum or falls below the minimum representable value of the type. Underflow usually refers to a value too small for the type's resolution, causing it to round to 0 or near 0. With fixed-scale decimals, values with excess fractional digits are rounded, truncated, or rejected depending on the system.

### 4.1. High-risk operations

- **Addition:** summing many valid values can exceed the range even when each term is valid.
- **Subtraction:** results can become negative when business rules disallow it, or exceed signed-type limits.
- **Multiplication:** price times quantity, percentage times base amount, or element size times element count grows rapidly.
- **Division:** division by zero, remainder loss, rounding, and Infinity/NaN in floating-point types.
- **Type casting:** narrowing 64-bit to 32-bit, decimal to integer, or string to number can drop digits, wrap, or throw errors.
- **Accumulation:** running totals across multiple records can overflow even if each row sits within range.

For example, if an API accepts a positive integer quantity without an upper bound, an attacker can send a huge number. Computing price × quantity can overflow, turning the total negative or bogus depending on type and language. If the system only checks total <= limit without guarding against overflow, a wrapped result can slip past the check.

### 4.2. Pre-operation bounds checks

For bounded integers, check bounds before adding or multiplying. For positive integers a and b, multiplication can be checked via a <= MAX / b before computing, while handling b = 0 and negative signs separately. For positive addition, check a <= MAX - b. Conditions must be written for signed/unsigned semantics and avoid overflowing inside the check itself.

Prefer APIs or types with checked or saturating arithmetic according to policy. Saturating arithmetic clamps to MAX/MIN and can fit graphics or telemetry, but it usually does not fit money, quotas, or entitlements because it hides errors. In business logic, overflow should normally fail the operation explicitly.

### 4.3. Checking bounds at every meaningful boundary

API checks alone are insufficient if the same use case can be triggered via queues, imports, or internal jobs. The business layer must enforce invariants; the database should have CHECK constraints, appropriate column types, and bounds to protect data against alternative write paths or coding bugs. Each layer must enforce its own scope of responsibility.

Do not use database constraints as the sole input-control layer. When a constraint fails, the application must still translate the error into a safe response and ensure the transaction leaves no partial changes. Early validation also prevents executing side effects before discovering an out-of-range value.

## 5. Scale and rounding policy

Scale defines fractional granularity. If a column has scale 2, the value 12.345 cannot be stored verbatim. The system must specify whether to reject, round, or truncate. Silent truncation introduces financial discrepancies and divergence across systems.

### 5.1. Explicit rounding modes

Common rounding modes include:

- **Half up:** exact halfway fractions round away from zero per the defined rule.
- **Half even (banker's rounding):** on exact ties, choose the even final digit; this can reduce cumulative bias across many operations.
- **Toward zero:** drop fractional digits toward zero.
- **Floor / ceiling:** round mathematically down or up; pay close attention to negative numbers.

No single rounding mode fits every domain. Rules must align with contracts, accounting standards, currency rules, payment providers, and applicable regulations. Document the mode in specs and code; never rely on runtime or database defaults.

### 5.2. Defining when rounding occurs

Rounding each line item and summing can differ from summing exact values and rounding once. For instance, three amounts of 0.005 rounded individually to two decimal places can yield a different total than summing to 0.015 and rounding the total. Invoices, taxes, commissions, and currency conversions must define whether rounding occurs per line, per tax type, per conversion step, or on the final total.

### 5.3. Java decimal example

When using BigDecimal, construct values from validated decimal strings to avoid introducing double's binary approximation into arithmetic. Specify scale and RoundingMode at the step where rounding is needed:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal unitPrice = new BigDecimal("19.95");
BigDecimal quantity = new BigDecimal("3");

BigDecimal total = unitPrice.multiply(quantity);
BigDecimal payable = total.setScale(2, RoundingMode.HALF_EVEN);
~~~

This example illustrates decimal multiplication and rounding to scale 2. In real business logic, quantity may need to be an integer; bounds must be verified before constructing or computing. Never use new BigDecimal(0.1) for monetary data because the double argument is already a binary approximation. Also validate precision/range before writing to a database column.

### 5.4. Minor-units money example

When the currency has a fixed scale in the use case, monetary amounts can be stored as minor-unit integers:

~~~ts
const unitPriceMinor = 1995n; // 19.95 in a 2-decimal minor unit
const quantity = 3n;
const totalMinor = unitPriceMinor * quantity;

if (totalMinor > MAX_ORDER_TOTAL_MINOR) {
  throw new RangeError("Tổng tiền vượt giới hạn");
}

// JSON does not serialize BigInt by default; API specifies an integer string.
const response = {
  totalMinorUnits: totalMinor.toString()
};
~~~

BigInt prevents integer precision loss in JavaScript, yet it does not enforce business range bounds by itself. MAX_ORDER_TOTAL_MINOR must be an authoritative constant, and input values must still be parsed against strict integer syntax. When persisting to the database, ensure the column has sufficient range. If an API returns large integers, decimal strings are generally safer than JSON numbers for JavaScript clients.

## 6. Safe ingestion and parsing of numeric inputs

### 6.1. Do not rely on type checks alone or loose parsers

JavaScript's number type can hold NaN and Infinity. Some parsing functions read a valid prefix and ignore the remainder; for instance, parseInt or parseFloat can parse part of a string instead of rejecting the whole input. Number can also turn an empty or whitespace-only string into 0. Parsing must therefore pair full-syntax validation with range checks.

A numeric ingestion pipeline should:

1. Specify the input format explicitly: JSON number, integer string, decimal string, or locale-formatted input.
2. Reject extra characters, invalid thousands separators, disallowed exponent notation, and empty strings.
3. Parse using a library or type with appropriate precision; never pass through float if exact decimal precision is needed.
4. Check finiteness, precision, scale, sign, and range.
5. Check cross-field rules and business semantics before performing arithmetic.

### 6.2. Checking numbers in JavaScript

For integers using Number, Number.isSafeInteger verifies that the integer can be represented accurately:

~~~js
function parseQuantity(value) {
  if (typeof value !== "number" || !Number.isSafeInteger(value)) {
    throw new TypeError("quantity phải là số nguyên an toàn");
  }
  if (value < 1 || value > 1000) {
    throw new RangeError("quantity nằm ngoài giới hạn");
  }
  return value;
}
~~~

For values requiring decimal precision, use an appropriate decimal library or minor-unit integer representation. When receiving large numbers via JSON, remember that JSON.parse converts JSON numbers into Number and may lose precision before validation runs. To preserve large values intact, the API contract should transmit them as formatted numeric strings and parse them into the appropriate type.

### 6.3. Limiting length and complexity

A string with millions of digits can consume excessive CPU and memory in a parser even if ultimately rejected. Enforce length limits before parsing, cap integer and fractional digit counts, restrict exponents, and limit array element counts. On public APIs, apply both rate limiting and payload size limits.

### 6.4. Do not confuse locale formats with machine formats

Users may enter 1.234,56 or 1,234.56 depending on locale. If the server guesses which separator is dot vs. comma, the same string can be interpreted as two different numbers. Machine-to-machine APIs should use a defined invariant format, typically a dot decimal separator with no thousands grouping separators. UIs may render according to locale, but must normalize to the canonical value before sending. Never blindly replace commas with dots.

## 7. Storing and passing numbers across layers

### 7.1. Database DECIMAL / NUMERIC

Declare precision and scale according to realistic value bounds. For a DECIMAL(p, s) column, the maximum integer digits are p - s. Account for the largest values arising from sums, products, taxes, invoice totals, or long-term accumulations. Do not size a column only for a single unit price when arithmetic can generate much larger totals.

Depending on the database and configuration, values exceeding precision or scale may be rejected, rounded, or coerced. Verify your engine's behavior, version, and strict mode; never assume all databases behave identically. Use parameterized queries to pass numeric values instead of concatenating SQL strings. CHECK constraints can protect business domains such as amount >= 0, paired with application-layer validation.

Illustrative schema example:

~~~sql
CREATE TABLE invoice_line (
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price DECIMAL(14, 4) NOT NULL CHECK (unit_price >= 0),
    line_total DECIMAL(18, 4) NOT NULL CHECK (line_total >= 0)
);
~~~

Precision and scale here are illustrative only. They must be chosen from price caps, quantities, calculation precision, and business rules. If the system must store base prices at scale 4 while settling payable amounts in minor units, model those two concepts separately rather than forcing both into one column.

### 7.2. Numeric types between database and application

A BIGINT column can exceed JavaScript's safe integer range. If the driver converts BIGINT to Number automatically, values can be rounded before application code sees them. Configure the driver to return strings/BigInt or an exact type and align the API contract accordingly. Likewise, DECIMAL may be returned by drivers as strings to preserve scale; do not parse it straight into Number when exactness is required.

Never let a tier silently turn decimals into floats, integers into 32-bit values, or large numbers into JSON numbers. Document types in models, drivers, serializers, and API contracts; test round-trips with boundary values to catch dropped digits.

### 7.3. JSON and APIs

JSON has a single generic number type without precision/scale metadata or client-language integer bounds. Different clients can parse the same JSON number into different types. If values can exceed JavaScript Number's safe precision or require fixed scale, consider sending canonical decimal strings or structured objects with value and currency/unit. The contract must specify syntax, scale, sign, and range.

When returning numbers from an API, serialize using a standard library; never apply locale formatting inside JSON. If an API returns numeric strings, clients must understand they are invariant machine values, not display strings. For money, return both the currency code and the value in the defined unit; never infer currency from display symbols.

## 8. Overflow in security-critical flows

Arithmetic errors become security vulnerabilities when results govern privileges, resources, or money:

- **Quota bypass:** cumulative usage wraps into a small number, letting quota checks permit additional resources.
- **Payment bypass:** overflow in totals or discounts produces an incorrect payable amount.
- **Improper memory allocation:** multiplying element count by element size overflows, allocating a smaller buffer than expected.
- **Inventory overrun:** quantity or inventory additions overflow, causing the system to accept unfulfillable orders.
- **Broken expiration checks:** timestamp or time-unit conversions overflow, miscomputing expiration limits.
- **Reconciliation mismatch:** one layer rounds or truncates scale differently from another, causing paid and ledger amounts to diverge.

For calculations involving buffer sizes, offsets, or indices, use appropriate types and validate before multiplying or adding. Afterward, verify the result remains within resource limits and granted bounds. Do not check only individual inputs: check intermediate results and final totals as well.

## 9. Testing precision, scale, and overflow

Testing should focus on boundaries and sequences of operations, not just a few normal values. For each numeric field, identify MIN, MAX, precision, scale, and rounding mode; then write tests just below, exactly at, and just above each boundary.

| Group | Test case | Expected outcome |
|---|---|---|
| Range | MIN, MAX, MIN - 1, MAX + 1. | Out-of-range values rejected explicitly; no wrapping. |
| Precision | Integer digits exceeding p - s. | Rejected or handled per published policy; no silent digit loss. |
| Scale | Values with more fractional digits than scale. | Configured rounding mode applied or rejected; consistent across layers. |
| Floating point | 0.1 + 0.2, NaN, Infinity, -0. | Approximate values never used for exact decisions; special values handled per policy. |
| Overflow | Addition, multiplication, accumulation, and casts at bounds. | Operations checked; operation fails safely when exceeding range. |
| Underflow | Values smaller than resolution or near 0. | Does not unintentionally become 0; explicit scale rules apply. |
| Parsing | Empty string, whitespace, wrong-locale decimal separator, trailing chars, unsupported exponent. | Full string parsed or rejected; no partial parsing. |
| Serialization | Large BIGINT, high-precision DECIMAL, JSON round-trip. | Zero precision/scale loss across database, server, and client. |
| Concurrency | Concurrent updates to the same total, balance, or quota. | Invariants hold after transactions commit. |
| Resource limits | Very long numeric strings or massive numeric arrays. | Bounded before excessive resource consumption. |

Rounding tests should cover values immediately below, right at, and immediately above midpoints—for both positive and negative numbers if the domain permits negatives. Calculation-chain tests should compare results across layers: application, database, API, and client. For financial domains, use reference cases verified against the product's accounting/currency policies.

## 10. Design and review checklist

1. What does this quantity represent, what is its unit, and where are the valid MIN/MAX bounds?
2. Do numeric types have sufficient range and precision for inputs, intermediate results, and accumulated totals?
3. What scale is required; does it differ across base prices, exchange rates, taxes, and settlement amounts?
4. Are float types used anywhere decimal exactness is required; can NaN or Infinity slip through?
5. Can addition, subtraction, multiplication, division, casting, or scale coercion overflow, underflow, or drop digits?
6. Are the rounding mode and rounding point specified, documented, and applied consistently?
7. Does the parser validate the entire string, length bounds, locale format, and digit counts?
8. Are database precision/scale, CHECK constraints, and strict modes properly configured?
9. Do drivers, JSON serializers, and clients preserve BIGINT/DECIMAL without converting to lossy types?
10. Are numeric values used to compute privileges, money, quotas, or resource sizes; are results verified before acting?
11. Do tests cover boundary values, round-trips, concurrency, and side effects when calculations fail?

For numeric data, safety begins by understanding the quantity and its unit, then choosing a representation with adequate precision, scale, and range. Every operation requires an explicit overflow and rounding policy; every data boundary must preserve numeric meaning. Only when these rules are enforced consistently from input to business logic, database, and API can a syntactically valid number be trusted in application decisions.
