# Designing Decimals, Currencies, Units of Measure, and Rounding Rules

> **Chapter:** Data Field Semantics and Edge Cases  
> **Module:** `INTEGRATION_API_FUNDAMENTALS`

## Learning Objectives

In an integration API, a field like `amount: 12.5` looks simple yet can lead to multiple interpretations: 12.5 of which currency, whether the price includes tax, whether the number is rounded or intermediate, and how consumers should sum or convert it. Likewise, `weight: 2.5` could be kilograms, grams, or pounds. A small discrepancy in decimals or units can turn into billing, reporting, shipping fee, inventory, or reconciliation errors across systems.

APIs in `INTEGRATION_API_FUNDAMENTALS` are treated as **communication contracts between systems**, spanning request–response, exchanged data, and HTTP through errors, versioning, and compatibility. For decimal numbers, the contract must state not only the **data type** but also the **quantity meaning**, **unit**, **precision**, **quantization/rounding point**, **summation rules**, **boundary values**, and **behavior when a result cannot be represented exactly**.

After this lesson, you will be able to:

1. Explain why decimal representation in financial and measurement calculations must be designed carefully, especially when clients use binary floating point.
2. Distinguish **precision**, **scale**, allowed decimal places, unit **resolution**, and display **formatting**.
3. Choose an API model for money (`amount + currency` or integer minor units per contract) and for measurements (`value + unit`).
4. Define unit conversions, FX rates, taxes, fees, and rounding points according to business rules.
5. Distinguish rounding modes such as `HALF_UP`, `HALF_EVEN`, `DOWN`, and `FLOOR`; recognize the difference between per-line rounding and total rounding.
6. Design schemas, validation, error codes, metadata, and tests for edge cases.
7. Explain impacts on security, reliability, performance, and compatibility when numeric field semantics change.

## 1. A Bare Number Lacks Sufficient Semantics for Integration

Compare three payloads:

```json
{ "price": 12.5 }
```

```json
{
  "unitPrice": {
    "amount": "12.50",
    "currency": "USD"
  }
}
```

```json
{
  "packageWeight": {
    "value": "2.500",
    "unit": "kg"
  }
}
```

The first payload does not indicate whether it is money or a measurement, which currency or unit is used, or whether it may be rounded. The next two payloads express part of the contract more clearly: `unitPrice` is monetary, `packageWeight` is mass. **Even so, they are not yet sufficient**: does the money include tax, to what resolution was the measurement weighed, and which calculations may retain extra digits before settling the result?

### 1.1. Classify the Quantity Before Choosing a Data Type

| Quantity | Examples | Must Specify |
| --- | --- | --- |
| **Money** | Product price, shipping fee, refund amount | Currency code, smallest unit, rounding rule, negative sign, tax/fee components. |
| **Physical quantity** | Mass, length, volume | Canonical unit, measurement precision, conversion units, valid range. |
| **Rate / ratio** | Tax rate, discount, interest rate | Representation (`0.075` vs `7.5`), base rate, limits, precision. |
| **Exchange rate (FX)** | Price of one unit of currency in another | Currency pair, quote direction, effective time, precision, and rounding policy. |
| **Dimensionless quantity** | Multiplier, probability, success rate | Value range, whether negative or >1 is allowed, precision. |
| **Count** | Number of parcels, whole product units | Integer or fractional allowed, range, maximum value. |

Do not reuse a single `number` field for every quantity merely because JSON has a `number` type.

### 1.2. Field Definitions Must Include Business Boundaries

Example of a solid description for `packageWeight.value`:

> Gross net weight of the package in `kg`, entered as a canonical decimal string with at most 3 digits after the decimal point; value must be greater than 0 and within published limits. The API does not infer units and does not silently round when input exceeds allowed precision.

And `shippingFee.amount` could be:

> Shipping fee amount in the ISO 4217 `currency` code of the shipment order, non-negative for incurred charges, represented as a decimal string; digit settlement and rounding rules follow the `shipping-fee-v2` policy.

These two examples are **illustrative contracts**, not rules mandated for every system. What matters is that every consumer can interpret the **exact same meaning**.

## 2. Why Can Binary Floating Point Cause Discrepancies?

Many programming environments use **binary floating point** such as IEEE 754 `float`/`double` or JavaScript's `Number` type. Most decimal fractions, such as `0.1` or `0.2`, **cannot be represented exactly with a finite number of binary digits**.

Example in JavaScript:

```js
const sum = 0.1 + 0.2;
console.log(sum);               // 0.30000000000000004
console.log(sum === 0.3);       // false
```

This does not mean every calculation using `double` is wrong or every JSON number loses precision. **A JSON number is a numeric representation string in exchanged data; actual precision depends on the parser and data type on the receiving side.** A consumer parsing into binary floating point can lose decimal accuracy or significant digits.

### 2.1. Errors Can Affect Comparisons and Decisions

If a system compares exact equality with `===`, sums multiple monetary amounts and reconciles totals, or converts across multiple services, errors can appear in:

- Results rounded right near a half-unit boundary.
- Line-item totals and invoice totals diverging.
- Threshold comparisons for free shipping or discounts.
- Verifying whether a re-sent value matches a signed/reconciled value.
- Data synchronization across Java/JavaScript/Python/DB using different numeric types.

If the data represents **money, FX rates, reconciliation calculations, or decimals requiring deterministic precision**, it is usually better to use **exact decimal** types (such as `BigDecimal`) or integers in a defined unit/resolution, rather than relying on direct binary floating-point addition and subtraction.

### 2.2. Two Intentional Representations

**Approach A – Canonical decimal string:**

```json
{
  "amount": "1250.75",
  "currency": "USD"
}
```

Both provider and consumer parse `amount` using an exact decimal library. This preserves the decimal value on the wire, even when the client is JavaScript; in exchange, it requires validation and cannot be added directly as a JSON number.

**Approach B – Integer in a defined smallest unit:**

```json
{
  "amountMinor": "125075",
  "currency": "USD",
  "minorUnitScale": 2
}
```

In the example, `125075 × 10^-2 = 1250.75 USD`. The `amountMinor` field uses an **integer string** to preserve large numbers through JavaScript; JSON integer may also be used **if** the contract bounds values and every consumer preserves exact integers. Approach B works well when monetary resolution is clear and values are stored solely in that unit; it is unsuitable for every intermediate price, FX rate, or unit price having finer precision than the settlement currency unit.

**Do not send both `amount` and `amountMinor` and allow them to diverge.** If both are needed, the contract must designate the authoritative source and enforce equivalence checks.

## 3. Precision, Scale, Smallest Unit, and Display Formatting

Four concepts that are easily confused:

| Concept | Meaning | Example |
| --- | --- | --- |
| **Precision** | Number of significant digits in a decimal representation (DBMSs have their own conventions). | `123.450` has 6 digits in a scale-preserving decimal representation. |
| **Scale** | Number of digits after the decimal point in a decimal representation. | `123.450` has scale 3; `123.45` has scale 2. |
| **Business resolution** | Smallest step the system permits recording/settling. | A weight field may allow increments of `0.001 kg`. |
| **Display format** | User-facing presentation according to locale. | `1,234.50` in one locale; `1.234,50` in another. |

**Scale is not precision.** Nor does writing `12.500` imply a device measured accurately to 0.001 units. Measurement accuracy and measurement error are separate from the number of stored digits.

### 3.1. Does `12.50` Equal `12.5`?

Mathematically, `12.50 = 12.5`. However, different textual representations can carry meaning regarding **quoting, resolution, or formatting** under the contract. Some decimal libraries also distinguish scale in certain structural comparisons. Therefore, specify clearly:

- Compare **mathematical value** or string/representation?
- Are `12.5` and `12.50` both allowed to represent the same value?
- Do responses always normalize to 2 digits?
- Are request signing, idempotency, or auditing computed over **raw bytes** or normalized values?

**Do not silently normalize and alter digital signatures or idempotency keys** unless the contract defines that normalization.

### 3.2. Do Not Use Locale Formatting as a Wire Protocol

On the wire, use a canonical decimal format, such as dot `.` as the decimal separator, no thousands grouping separators, and explicit negative-sign rules:

```text
Valid under illustrative contract: "1234.50", "0.125", "-12.75"
Invalid under that contract: "1,234.50", "1.234,50", "12 345,00", "₫1000"
```

The user interface may render values according to language/region, but the API must have **one agreed exchange format**, never guessing locale from strings.

## 4. Designing Money: Value and Currency Must Travel Together

A monetary amount is not just a scalar. **Money** typically consists of at least a value and a currency code:

```json
{
  "total": {
    "amount": "249.90",
    "currency": "USD"
  }
}
```

Must define:

1. Which standard code does `currency` use, and is it case-sensitive?
2. Is `amount` a decimal string or integer minor units?
3. Are negative, zero, or `null` values valid?
4. Does the price already include taxes, fees, and discounts?
5. By which policy and at which step are decimal digits settled?
6. Are intermediate monetary values allowed more digits than the settlement amount?
7. If converting currencies, which rate, direction, and effective time apply?

### 4.1. Do Not Assume Every Currency Has Two Decimal Places

Standard minor units **are not uniform** across currency codes. Common examples: `USD` has 2 minor-unit digits, `JPY` has 0, `KWD` has 3 per standard minor-unit definitions. **Do not hardcode “money always has 2 decimals”** if the API supports multiple currencies.

Illustration table of minor-unit integer interpretation:

| Currency | Illustrative Minor-Unit Scale | Value of `amountMinor = 1500` |
| --- | ---: | ---: |
| `USD` | 2 | `15.00 USD` |
| `JPY` | 0 | `1500 JPY` |
| `KWD` | 3 | `1.500 KWD` |

Systems must maintain reliable currency metadata and an update policy. **Standard minor units, cash rounding rules, settlement rules, and unit-price precision can differ.** For instance, a payment method may have its own cash rounding step; one should not derive every transaction or legal rule across all countries from a currency scale table.

### 4.2. Intermediate Money Differs from Settled Payment Money

A unit price may have more than 2 decimal places even if a USD payment total must be settled at a defined step. Example:

```json
{
  "unitPrice": {
    "amount": "0.335",
    "currency": "USD"
  },
  "quantity": {
    "value": "3",
    "unit": "item"
  }
}
```

If rounding the **unit price** first and then multiplying: `0.335 → 0.34` (`HALF_UP`), `0.34 × 3 = 1.02 USD`.

If **multiplying first and then rounding the line total**: `0.335 × 3 = 1.005`, which with `HALF_UP` at 2 decimals becomes `1.01 USD`.

Both differing results **can be valid under some policy**, but the system must not pick differently in different places. The contract must state the **rounding point** and **rounding mode**.

### 4.3. Base Currency, Display Currency, and Settlement Currency

A system may store product prices in USD, quote customers in VND, and settle in another currency. A single shared `currency` field across all values is not enough.

Design pattern:

```json
{
  "basePrice": {
    "amount": "12.34",
    "currency": "USD"
  },
  "displayPrice": {
    "amount": "308503",
    "currency": "VND"
  },
  "conversion": {
    "rate": "25000.25",
    "baseCurrency": "USD",
    "quoteCurrency": "VND",
    "rateId": "fx-20261127-01",
    "roundingPolicyId": "money-v2"
  }
}
```

This is a **hypothetical FX rate example**, not a market rate. Using `rate = 25000.25 VND per 1 USD`, `12.34 × 25000.25 = 308503.085 VND`; rounding to whole VND with `HALF_UP` yields `308503 VND`. In practice, specify the rate source, effective window, fees, spread, conversion direction, and rounding policy in the contract.

## 5. Rounding Is a Testable Business Decision

Rounding converts a higher-precision value to a **target increment/scale**. Distinguish **rounding mode** and **rounding point**:

- **Rounding mode:** when there is a discarded remainder, which value is chosen?
- **Rounding point:** applied at unit price, line total, individual tax, invoice total, after FX conversion, or before display?
- **Rounding increment:** round to `0.01`, to an integer, or to another increment like `0.05` when business rules require it.
- **Intermediate precision:** how many digits are retained prior to the settlement step?

### 5.1. Common Rounding Modes

The names below correspond to naming in some decimal libraries (such as Java's `RoundingMode`); state the mathematical rule explicitly rather than relying solely on translated names.

| Mode | Basic Rule | Example Rounding `2.345` to 2 Decimals |
| --- | --- | --- |
| `HALF_UP` | At exact half-step, round **away from 0**. | `2.35` |
| `HALF_EVEN` | At exact half-step, choose the **even** last retained digit. | `2.34` |
| `UP` | Whenever discarded remainder exists, round **away from 0**. | `2.35` |
| `DOWN` | Whenever discarded remainder exists, round **toward 0**. | `2.34` |
| `CEILING` | Round toward `+∞`. | `2.35` |
| `FLOOR` | Round toward `-∞`. | `2.34` |
| `UNNECESSARY` | Disallow precision loss; throw/error if rounding would be needed. | Error for `2.345` at scale 2. |

Common pitfall: `HALF_EVEN` gives `2.345 → 2.34`, yet `2.355 → 2.36`; both sit at an exact midpoint, and the outcome depends on whether the last retained digit is even or odd. Meanwhile `HALF_UP` gives `2.345 → 2.35` and `2.355 → 2.36`.

### 5.2. Negative Numbers Are Mandatory Test Cases

Example rounding `-2.345` to 2 decimals:

| Mode | Result |
| --- | --- |
| `DOWN` (toward 0) | `-2.34` |
| `UP` (away from 0) | `-2.35` |
| `CEILING` (toward `+∞`) | `-2.34` |
| `FLOOR` (toward `-∞`) | `-2.35` |
| `HALF_UP` | `-2.35` |
| `HALF_EVEN` | `-2.34` |

Therefore “round down” is an **ambiguous** description: one team may understand toward `0`, another toward `-∞`. For refunds, negative adjustments, or deductions, this difference can create accounting discrepancies.

### 5.3. Rounding for Display Differs from Rounding for Recording

If a system computes `10.005` and the UI displays `10.01`, that alone does not prove the stored/charged amount is `10.01`. Separate:

- **Internal calculation value:** may retain higher precision.
- **Business-settled value:** after quantization per policy.
- **UI representation:** decimal digits and currency symbol per locale.

Do not use UI string formatting as the business settlement step if the backend continues computing with a different value.

## 6. Rounding Order Changes Monetary Totals

### 6.1. Round Per Unit Price or Per Line?

Example with unit price `0.335 USD`, quantity `3`:

| Policy | Calculation | Total |
| --- | --- | ---: |
| Round unit price `HALF_UP` at 2 decimals, then multiply | `0.34 × 3` | `1.02 USD` |
| Multiply first, round line total `HALF_UP` at 2 decimals | `0.335 × 3 = 1.005 → 1.01` | `1.01 USD` |
| Multiply first, round line total `HALF_EVEN` at 2 decimals | `0.335 × 3 = 1.005 → 1.00` | `1.00 USD` |

A field `roundingMode: "HALF_UP"` **is still insufficient**, as it omits when it is applied. State explicitly: “Compute `unitPrice × quantity` exactly, quantize each `lineAmount` to currency scale using `HALF_UP`; `totalAmount` equals the sum of settled `lineAmount` values.”

### 6.2. Round Tax Per Line or on the Total

Example **illustrating arithmetic only**, not any country's tax regulations:

- Two lines, each with taxable amount `0.05 USD`.
- Tax rate is `10% = 0.10`.
- Exact tax per line is `0.005 USD`.

| Hypothetical Policy | Calculation | Tax to Display |
| --- | --- | ---: |
| `HALF_UP` per line, then sum | `0.005 → 0.01` each line; `0.01 + 0.01` | `0.02 USD` |
| Sum exact tax, then `HALF_UP` once | `0.005 + 0.005 = 0.010 → 0.01` | `0.01 USD` |

**One cannot pick an approach just because the result “looks right”.** Applicable laws, payment providers, tax policies, and accounting rules may mandate a specific order. When building integration APIs, parties must agree on or cite authoritative rules rather than inferring them from data types.

### 6.3. When Settled Components Do Not Sum to the Total

Sometimes business rules require rounding the total after summing exact values, while individual lines are displayed rounded. Then the displayed total may **not equal** the direct sum of displayed lines. Do not silently alter a line's amount to “make it match”.

The contract can choose an explicit solution:

1. Define `total` as the sum of settled lines.
2. Define `total` as settled independently from exact values, while returning a `roundingAdjustment` field for reconciliation.
3. Define a **remainder allocation** algorithm across lines using deterministic, published criteria.

For instance, if using a rounding adjustment, define its unit, sign, range, and purpose. Any option must have a **reconciliation invariant** so systems do not interpret it differently.

## 7. Decimal Arithmetic in Code

In Java, `BigDecimal` enables exact decimal representation when constructed from a **string**:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal unitPrice = new BigDecimal("0.335");
BigDecimal quantity = new BigDecimal("3");

// Multiply exactly first, round at the defined business point:
BigDecimal rawLineAmount = unitPrice.multiply(quantity); // 1.005
BigDecimal settledLine = rawLineAmount.setScale(2, RoundingMode.HALF_UP);
System.out.println(settledLine); // 1.01

// HALF_EVEN at the same scale and point:
System.out.println(rawLineAmount.setScale(2, RoundingMode.HALF_EVEN)); // 1.00

// Do not use new BigDecimal(0.1) if you want exact decimal 0.1:
BigDecimal exact = new BigDecimal("0.1");
```

In some cases `BigDecimal.valueOf(double)` goes through the `double`'s string representation and behaves less surprisingly than the direct `double` constructor, yet **an input already rounded by binary floating point beforehand may be unable to recover the original source value**. For money, it is best to parse from a **validated original string** or from a defined integer representation.

### 7.1. Division May Have No Finite Decimal Representation

`1 ÷ 3` cannot be represented as a finite decimal string. In Java `BigDecimal.divide`, divisions without terminating decimal results require specifying scale/precision and rounding mode.

```java
BigDecimal one = new BigDecimal("1");
BigDecimal three = new BigDecimal("3");

// Settle at a specific rounding point:
BigDecimal quotient = one.divide(three, 6, RoundingMode.HALF_EVEN);
System.out.println(quotient); // 0.333333
```

You cannot have a rule “never round any calculation” if the API involves division, FX, or proportional allocation. Retain high enough precision at intermediate steps and **define where quantization is mandatory**.

### 7.2. Decimals Are Not Immune to Overflow or Resource Exhaustion

An arbitrary-precision library still has memory and CPU limits. An `amount` string millions of digits long, a huge exponent, or an unbounded division can exhaust resources. The contract must bound **input length, significant digits, scale, value range**, and calculation volume.

In databases, types like `DECIMAL(p,s)` have specific precision/scale bounds. Check how the DB/driver rounds or rejects values exceeding scale; do not let the DB silently decide in place of business policy.

## 8. Modeling Measurements: Quantity = Value + Unit + Semantics

A weight of `2.5` cannot be used to compute shipping fees without knowing its unit. One can design:

```json
{
  "grossWeight": {
    "value": "2.500",
    "unit": "kg"
  },
  "boxDimensions": {
    "length": "40.0",
    "width": "30.0",
    "height": "20.0",
    "unit": "cm"
  }
}
```

The contract must explicitly define:

- `grossWeight` is the full package weight including packaging, not net weight.
- Which codes `unit` accepts (e.g., canonical list per contract: `kg`, `g`).
- Whether a default unit exists; if unit is missing, is it an error or inferred?
- Valid range and resolution: e.g., weight > 0, at most 3 decimal places when measured in kg.
- Are dimensions **actual measured length**, carrier-rounded billable length, or nominal size?
- If conversion is needed, which factor is used and at what point is rounding applied?

### 8.1. Normalize Units While Preserving Meaning

Examples:

\[
1\ \mathrm{kg}=1000\ \mathrm{g},\qquad
1\ \mathrm{m}=100\ \mathrm{cm}=1000\ \mathrm{mm}
\]

If a source sends `2500 g`, the consumer can convert **exactly** to `2.5 kg` using decimal arithmetic. No rounding is needed when dividing by 1000 has a finite representation and the contract allows the resulting precision.

Some conversions have factors that are non-terminating at the target resolution or use published rounding factors. In those cases, retain the **source unit**, conversion method, and rounding point, rather than taking a rounded display value and converting back and forth repeatedly.

### 8.2. Be Careful When Quantities Have Offsets or Different Semantics

Not all unit conversions are simple multiplicative scaling. For example, temperature conversion:

\[
T_{\mathrm{K}} = T_{{}^\circ\mathrm{C}} + 273.15
\]

Going from 0°C to Kelvin requires adding an offset, not just multiplying by a factor. Similarly, there is a difference between **absolute temperature** and **temperature difference**. For time intervals, distinguish **duration** (e.g., seconds) from **timestamp** (an instant) because they follow different rules.

General lesson: a `unit` field must be bound to a **quantity with well-defined semantics**, not just a label string.

### 8.3. Design Consistent Unit Codes

You can select unit codes from a standard such as **UCUM** or a published API convention list, provided there is a clear code table, bounds, and compatibility rules. Do not allow `kg`, `KG`, `kgs`, `kilogram`, and `公斤` to appear uncontrolled if consumers must reconcile automatically.

Even if an API mandates `kg` for every request, **state it explicitly** rather than guessing from a field named `weight`. If multiple units are supported, specify the internal canonical unit, returned unit, and conversion rules.

## 9. Measurement-Based Fees and Multi-Step Rounding Error

A shipping service may calculate **volumetric weight** from dimensions and compare it against actual weight. Illustrative example (the divisor is not universal across carriers):

\[
W_{\mathrm{volumetric}}=\frac{L_{\mathrm{cm}}\times W_{\mathrm{cm}}\times H_{\mathrm{cm}}}{5000}\ \mathrm{kg}
\]

Suppose a parcel is `40 cm` long, `30 cm` wide, and `20 cm` high:

\[
W_{\mathrm{volumetric}}=\frac{40\times30\times20}{5000}=4.8\ \mathrm{kg}
\]

If the actual weight is `3.25 kg`, the hypothetical policy picks the **greater value**, `4.8 kg`. If the rate card charges per `0.5 kg` **rounded up**, the billable weight could be `5.0 kg`. However, this must be explicitly stated: rounding up in 0.5 kg increments differs from rounding to 2 decimal places.

Example schema reflecting each milestone:

```json
{
  "measuredWeight": { "value": "3.25", "unit": "kg" },
  "volumetricWeight": { "value": "4.8", "unit": "kg" },
  "billableWeight": { "value": "5.0", "unit": "kg" },
  "billableIncrement": { "value": "0.5", "unit": "kg" },
  "calculationPolicyId": "shipping-weight-v2"
}
```

If you only return `weight: 5`, consumers may assume it is the actual measured weight, leading to disputes. Thus, **field names and business roles** matter as much as units.

### 9.1. Avoid “Round-Trip Conversions” That Cause Drift

Suppose system A sends weight in pounds and system B stores it in kg, after which B sends rounded kg back to A. If A uses the new number as the source of truth, multiple round-trips can cause numeric drift.

Keep the **authoritative source value** and convert only at necessary boundaries using deterministic rules. If a business flow needs the settled figure, also return metadata such as `sourceUnit`, `conversionPolicyId`, or `measurementPrecision` per contract.

## 10. Modeling Ratios and Percentages to Avoid Confusing 0.15 with 15

An API might send:

```json
{
  "discountRate": "0.15",
  "taxRate": "0.10"
}
```

The contract should state that `rate` is a **decimal ratio**: `0.15 = 15%`, `0.10 = 10%`. If another system sends `15` to mean 15%, the two sides will be off by a factor of 100.

Other representation options:

| Representation | Meaning If Published |
| --- | --- |
| `"0.15"` | Unit ratio: `15%`. |
| `"15"` with `unit: "percent"` | 15 percent. |
| `1500` with `unit: "basis_point"` | 1500 basis points = 15%. |

There is no single optimal choice for every product, but **do not mix** representations without explicit indicators. Valid bounds must be specified: probabilities usually lie in `[0,1]`, whereas discount rates or growth rates might allow values outside that range depending on business logic.

### 10.1. Do Not Default Missing Fields to 100% or Zero Without Rules

A missing `discountRate` is not synonymous with `0`, and `null` is not synonymous with “not applicable” in all cases. The API must document clearly:
- **Absent field**: not provided or keep previous value?
- **`null` field**: clear value, unknown, or not applicable?
- **`"0"` field**: an explicit zero rate?

Especially with `PATCH`, this distinction prevents unintended value resets.

## 11. FX Rates and Division: Preserving Currency Pair, Direction, and Time

An exchange rate is not just a number; it needs a **currency pair**, **quote direction**, **source**, **effective time**, and **precision**. Example:

```json
{
  "fxRate": {
    "baseCurrency": "USD",
    "quoteCurrency": "VND",
    "quotePerBase": "25000.25",
    "effectiveAt": "2026-11-27T00:00:00Z",
    "sourceId": "fx-provider-a",
    "rateId": "fx-20261127-01"
  }
}
```

`quotePerBase: "25000.25"` is defined as **1 USD = 25000.25 VND**. To convert VND to USD, do not merely swap currency labels—you must **invert the calculation** and specify the division's precision and rounding.

Example:

\[
A_{\mathrm{VND}}=A_{\mathrm{USD}}\times R_{\mathrm{VND/USD}}
\]

Points to lock down:

1. Does the FX rate apply at order placement, payment capture, or refund time?
2. Are there conversion fees, spreads, or different buying/selling rates?
3. Is conversion computed on unrounded amounts or settled source-currency amounts?
4. Is rounding applied per line or after summing totals?
5. Are `rateId` and an FX rate snapshot saved for future reconciliation?
6. If a currency has no minor units in standard tables or payment uses specific cash increments, how is rounding done?

**Do not use the “current” FX rate to recompute a settled historical transaction** unless business rules explicitly call for an adjustment under a published rule.

## 12. Designing HTTP/JSON Contracts for Monetary Amounts and Measurements

Suppose a commerce platform calls an API to calculate shipping fees. The hypothetical contract accepts **weight**, **dimensions**, **declared value**, and currency. Request:

```http
POST /v1/shipping-quotes HTTP/1.1
Host: shipping.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: quote-order-8245-v1

{
  "package": {
    "weight": { "value": "2.500", "unit": "kg" },
    "dimensions": {
      "length": "40.0",
      "width": "30.0",
      "height": "20.0",
      "unit": "cm"
    }
  },
  "declaredValue": {
    "amount": "150.00",
    "currency": "USD"
  },
  "quoteCurrency": "USD"
}
```

Illustrative response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
X-Request-Id: req-8245-01

{
  "quoteId": "qt_8245",
  "billableWeight": { "value": "5.0", "unit": "kg" },
  "price": {
    "baseFee": { "amount": "8.25", "currency": "USD" },
    "surcharge": { "amount": "0.35", "currency": "USD" },
    "total": { "amount": "8.60", "currency": "USD" }
  },
  "calculationPolicyId": "shipping-price-v3",
  "roundingPolicyId": "money-half-even-v2"
}
```

All monetary amounts are **hypothetical**. They illustrate separating components and total, retaining currency codes, providing units for billable weight, and including policy IDs for traceability.

### 12.1. Must Money and Measurements Use the Same Schema?

Not necessarily. There can be two conceptual types:

- **Money**: `amount`, `currency`; plus calculation components and needed metadata.
- **Quantity**: `value`, `unit`; optionally with resolution or measurement semantics.

A `Money` type must not allow directly adding different currencies. A `Quantity` type must not allow adding `kg` and `m`. These invariants must be enforced in the domain layer, not solely by a JSON validator.

## 13. Data Validation: Syntax First, Semantics Second

A schema can check decimal **format**, but **business validity** requires additional conditions.

Example OpenAPI 3.1/JSON Schema for a decimal string without `+`, without exponents, without leading zeros (except `0`), allowing a negative sign:

```yaml
type: object
required: [amount, currency]
properties:
  amount:
    type: string
    pattern: '^-?(0|[1-9][0-9]*)(\.[0-9]+)?$'
    maxLength: 40
    description: "Canonical decimal string; scale and range limits are validated by currency and purpose."
  currency:
    type: string
    pattern: '^[A-Z]{3}$'
    description: "API-supported currency code; not every three-letter code is valid."
additionalProperties: false
```

**Limitations of this schema:** `pattern` only validates syntax; it does not check supported currency codes, per-currency precision/scale, value ranges, or cross-field relationships. `-0` can match the regex above and should be normalized or rejected per contract. To permit scientific notation like `1e-3` or a `+` sign, publish a different rule and test every consumer's parser.

### 13.1. Validation Across Layers

| Layer | Validation Examples | Appropriate Reaction |
| --- | --- | --- |
| **JSON syntax** | Malformed JSON, wrong object/array type. | `400 Bad Request` when request cannot be understood under contract. |
| **Decimal string format** | `"1,25"`, `"NaN"`, `"Infinity"`, empty string. | Validation error identifying field and expected format. |
| **Arithmetic bounds** | Too many digits, too large, unsupported scale. | Reject or apply rounding rule **only when explicitly agreed**. |
| **Currency / unit** | Unsupported `currency: "ZZZ"`, disallowed `unit: "stone"`. | Currency/unit error; never guess. |
| **Business relationships** | Total does not match lines under policy; refund exceeds paid amount. | Appropriate business/conflict error. |
| **State / authorization** | Not authorized to modify a settled transaction amount. | `403`, `409`, or appropriate error response by failure category. |

For syntactically valid payloads whose values violate semantics, the API may choose `422 Unprocessable Content` when appropriate. There is no single universal mapping for every case; document stable application error codes, field locations, and consumer remediation steps.

### 13.2. Example Error Rejecting Overscaled Decimal Input

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://shipping.example.test/problems/decimal-scale",
  "title": "Invalid decimal precision",
  "status": 422,
  "code": "AMOUNT_SCALE_EXCEEDED",
  "errors": [
    {
      "field": "declaredValue.amount",
      "reason": "Value exceeds the number of decimal places permitted by the contract."
    }
  ]
}
```

This response is an example of an application using Problem Details with `code` and `errors` extensions; not every API is required to have those extension fields. **Do not silently truncate numbers** when input has higher precision than the allowed scale, unless the contract explicitly defines that quantization rule.

## 14. Edge Cases That Must Be Planned Upfront

| Case | Risk | Behavior to Lock Down |
| --- | --- | --- |
| **`0` or `0.00`** | Ambiguity between free, missing data, or invalid measurement. | Explicit rules for `price`, `weight`, `refund`. |
| **Negative numbers** | Valid for refunds/adjustments, invalid for incurred fees. | Allowed sign scope and rounding behavior for negatives. |
| **`-0` / `-0.00`** | Numeric/string types may treat representations differently. | Normalize or reject negative zero forms. |
| **Extremely large values** | Integer overflow, `DECIMAL(p,s)` overflow, digit loss in JS. | Bound digits/range; use strings when needed. |
| **Excessive scale** | Higher CPU/memory usage or silent DB rounding. | Limit scale and define behavior when exceeded. |
| **Extremely small numbers** | Early rounding to 0 erases meaningful money/weight. | Intermediate precision and business thresholds. |
| **Half-step boundaries** | `HALF_UP` and `HALF_EVEN` give different answers. | Test `x.005`, negatives, and values on both sides of midpoint. |
| **Many small lines** | Per-line rounding diverges from total rounding. | Lock stage and variance allocation policy. |
| **Currency mismatch** | Adding USD and VND as the same unit. | Reject or convert using a specified rate. |
| **Unit mismatch** | Confusing `g` with `kg`, `cm` with `mm`. | Standardized field names, units, and factors. |
| **FX rate timing** | Reconciling historical transactions with new rates. | Store `rateId`/snapshot and effective time. |
| **Missing vs `null` vs zero** | Data reset or wrong default values. | Define clearly for POST/PUT/PATCH. |
| **NaN / Infinity** | Not valid finite money/measurements; standard JSON lacks these literals. | Reject non-finite forms. |
| **Locale grouping characters** | Locale-dependent parsing errors. | Canonical decimal format on the wire. |
| **Precision changes across versions** | Older consumers/DBs fail on new values. | Compatibility, versioning, and test policies. |

### 14.1. Zero Can Carry Critical Meaning

- `shippingFee.amount = "0.00"` may mean promotional free shipping.
- `refundAmount.amount = "0.00"` may mean a zero-refund request—check whether business rules permit it.
- `packageWeight.value = "0"` is typically invalid for a physical package.
- `discountRate = "0"` may be an explicitly confirmed 0% discount.

A blanket validation rule “all numbers must be greater than 0” will be wrong in many cases.

### 14.2. Missing, `null`, and Zero in PATCH

Suppose a resource has `discountRate = "0.10"`. If a PATCH sends:

```json
{}
```

it may mean **no change**. If it sends:

```json
{ "discountRate": null }
```

it may mean **clear the value** or “not applicable”, depending on media type and contract. If it sends:

```json
{ "discountRate": "0" }
```

it typically means **set the rate to 0**. This example depends on the API's PATCH semantics and does not apply automatically to every patch format.

## 15. Reliability, Concurrency, and Monetary Reconciliation

Correct amounts in a single request are insufficient when a transaction spans multiple systems. Identify the **authoritative source** for settled totals, FX rates, source measurements, and refund/cancellation states.

### 15.1. Do Not Let Consumers Recompute Totals Using Unaligned Rules

If both a sales system and a payment gateway compute totals, both must use the exact same policy: order of discounts/taxes/fees, intermediate precision, stage, and rounding mode. Otherwise, the payment system might arrive at `100.01` while the sales system believes `100.00`.

A generally useful design is for the authoritative provider to return **settled components and the settled total**, along with `calculationPolicyId`/`roundingPolicyId`. Consumers can reconcile, but should not overwrite totals with a calculation using a different policy.

### 15.2. Idempotency and Decimal Representations

Two payloads:

```json
{ "amount": "12.5", "currency": "USD" }
```

```json
{ "amount": "12.50", "currency": "USD" }
```

may be mathematically equal. Yet with an API checking **exact payload match** per idempotency key, resending a payload with a different representation can be rejected for not matching the original data. The contract must state whether comparison runs over raw bytes, canonical JSON form, or normalized decimal value. Never guess.

### 15.3. Calculation Policy Changes Must Be Versioned

If an API switches from per-line rounding to total rounding, or from `HALF_UP` to `HALF_EVEN`, the **JSON structure may remain identical** while monetary amounts change. This is a **contract semantics change** requiring policy versioning, a consumer migration plan, and historical transaction records.

Metadata can be recorded such as:

```json
{
  "quoteId": "qt_8245",
  "total": { "amount": "8.60", "currency": "USD" },
  "calculationPolicyId": "shipping-price-v3",
  "roundingPolicyId": "money-half-even-v2",
  "calculatedAt": "2026-11-27T03:00:00Z"
}
```

Do not use `calculatedAt` in place of `rateId` or calculation parameters when FX rates are decisive. To recompute and audit, you need the **exact inputs, policy, and version** applied, not just a timestamp.

## 16. Performance and Security When Handling Exact Numbers

Decimal arithmetic generally has a different cost profile from binary floating point. Yet in domains requiring exactness, **optimizing into wrong math is not a valid optimization**.

Key points to watch:

- **Bound payload size** and digit count of decimal strings to prevent extreme computation requests.
- **Validate ranges** before multiplying large numbers, converting units, or summing long lists.
- **Choose DB and library precision** sufficient for inputs and intermediate results, not only the settled value's scale.
- **Avoid repeated parse/format cycles** that drop info or burn CPU; standardize on a decimal type in the domain layer.
- **Do not log sensitive payment or customer data** solely to debug rounding differences; log controlled IDs, currencies, policies, and deltas.
- **Authenticate/authorize** pricing, refund, and FX endpoints; never allow unauthorized clients to supply FX rates or settlement policies.
- **Protect payload integrity** in transit via TLS and signing/authentication mechanisms per contract.
- **Control concurrency** when multiple requests compute/write against a balance or credit limit, preventing numerically accurate calculations from failing due to race conditions.

A transaction ID plus an exact `total` **is not enough** if two concurrent flows spend the same balance; protect business invariants at the authoritative source using appropriate transactions, locking, or conditional updates.

## 17. Testing Decimals with a Golden Reference Table

A solid test suite needs **independently calculated expected values**, rather than comparing two systems that might share the same buggy function.

| Case | Input | Rule | Expected Result |
| --- | --- | --- | --- |
| Decimal addition | `0.1 + 0.2` | Exact decimal | `0.3` |
| `HALF_UP` at midpoint | `2.345` | Scale 2 | `2.35` |
| `HALF_EVEN` at midpoint | `2.345` | Scale 2 | `2.34` |
| `HALF_EVEN` with odd kept digit | `2.355` | Scale 2 | `2.36` |
| `DOWN` with negative | `-2.345` | Scale 2 | `-2.34` |
| `FLOOR` with negative | `-2.345` | Scale 2 | `-2.35` |
| Multiply then `HALF_UP` | `0.335 × 3` | Scale 2 on line total | `1.01` |
| Unit price `HALF_UP` then multiply | `0.335 × 3` | Scale 2 on unit price first | `1.02` |
| Per-line `HALF_UP` tax | 2 lines `0.05`, tax `0.10` | Scale 2 each line | `0.02` |
| Total `HALF_UP` tax | 2 lines `0.05`, tax `0.10` | Scale 2 after sum | `0.01` |
| Mass conversion | `2500 g` | `1000 g = 1 kg` | `2.5 kg` |
| Illustrative VND conversion | `12.34 USD × 25000.25` | `HALF_UP` scale 0 | `308503 VND` |

These outcomes are **calculations under the rules stated in the table**, not real-world tax, fee, or FX rates.

### 17.1. Always Test “Just Below, At, and Just Above” Rounding Boundaries

For example, with step `0.01`, test `1.004`, `1.005`, `1.006`, plus corresponding negative numbers. For physical quantities, test values right below and right above the `0.5 kg` billing increment. Do not test only clean numbers like `1.00` or `2.50`.

### 17.2. Cross-Language Testing

If the backend uses Java `BigDecimal` while clients use JavaScript `Number`, tests should compare values **before and after serialization/parsing**. Also test very large integer strings (exceeding JS safe integers), high-scale numbers, negatives, and locale-formatted inputs. Messages in events, webhooks, and HTTP responses must share identical field semantics across channels.

## 18. Given–When–Then Acceptance Criteria

### AC-01 — Decimals Preserve Exact Value on the Wire

```gherkin
Given the API publishes amount as a canonical decimal string
When the consumer sends amount "0.30" and currency "USD"
Then the server parses the value as an exact decimal
And does not perform arithmetic on an unintendedly rounded binary float
And mathematical reconciliation checks produce results matching the contract
```

### AC-02 — Do Not Auto-Round Overscaled Input

```gherkin
Given declaredValue.amount permits at most 2 decimal places
And the contract specifies rejecting overscaled input
When the client sends amount "12.345"
Then the API returns a validation error per published schema
And does not silently turn the value into "12.34" or "12.35"
```

### AC-03 — Round Accurately at Line Total

```gherkin
Given unit price is 0.335 USD and quantity is 3
And policy is multiply first, round line total HALF_UP at scale 2
When the system calculates lineAmount
Then lineAmount is 1.01 USD
And does not use 1.02 USD from rounding the unit price first
```

### AC-04 — Currencies Have Different Smallest Units

```gherkin
Given the API supports USD with minorUnitScale 2 and JPY with minorUnitScale 0
When the provider converts amountMinor "1500" into a monetary amount
Then USD is interpreted as 15.00 USD
And JPY is interpreted as 1500 JPY
And the consumer does not assume every currency has scale 2
```

### AC-05 — Missing Units Are Not Guessed

```gherkin
Given the endpoint accepts packageWeight with unit from a published set
When the client sends value "2.5" without unit
And the contract defines no default unit
Then the API returns a validation error
And does not guess "kg" or "g"
```

### AC-06 — Negative Numbers and Rounding Midpoints Are Controlled

```gherkin
Given the policy uses RoundingMode.HALF_EVEN at scale 2
When the system rounds 2.345 and -2.345
Then the results are 2.34 and -2.34 respectively
And the system does not change rounding mode based on negative sign
```

### AC-07 — Do Not Add Amounts of Different Currencies

```gherkin
Given the order total has currency USD
When a consumer attempts to directly add a VND amount to the USD total
Then the domain layer rejects the invalid addition
And allows it only after conversion using a settled rate, currency pair, and policy
```

### AC-08 — Policy Changes Preserve Reconciliation for Old Transactions

```gherkin
Given an older quote was settled using calculationPolicyId shipping-price-v2
And the system currently uses policy shipping-price-v3
When operations looks up the older transaction
Then the record still identifies the policy used at settlement time
And does not recompute the old total under the new policy without an adjustment process
```

### AC-09 — Large Values Do Not Lose Digits

```gherkin
Given the API allows amountMinor as an integer string longer than JavaScript's safe integer limit
When the consumer receives and sends back that value
Then the consumer does not pass it through Number and lose digits
And the API preserves the value or returns an error if it exceeds published business limits
```

## 19. Practical Exercise: Pricing a Multi-Currency Order

**Scenario:** An e-commerce platform calls a shipping fee calculation API. An order contains multiple items with USD unit prices, quantities that may be decimals for goods sold by weight in kg, shipping fees based on billable weight, and a customer wanting to view the total in VND. The payment system needs to store settled amounts, while customer support needs to explain why line totals and the invoice total sometimes differ after rounding.

**Tasks:**

1. Propose schemas for `unitPrice`, `quantity`, `lineAmount`, `shippingFee`, `total`, and `fxRate`; identify which are `Money` and which are `Quantity`.
2. Lock down a published scale rule for intermediate unit prices, `lineAmount`, and settlement totals. Explain why the same rule cannot be used for every quantity.
3. With `unitPrice = 0.335 USD`, `quantity = 3`, calculate results under `HALF_UP` and `HALF_EVEN` when settling after multiplication.
4. With two taxable lines of `0.05 USD` and a 10% tax rate, compute both per-line rounding and total rounding, then pick **one hypothetical policy** to document in the contract.
5. Convert `12.34 USD` to VND at an illustrative rate of `25000.25 VND/USD` with `HALF_UP` scale 0; record `rateId` and `effectiveAt` in the response.
6. Propose how to return `roundingAdjustment` or allocate remainders when the sum of displayed lines does not match the settled total.
7. Write a validation table for `amount = "-0.00"`, `"NaN"`, `"1,234.50"`, `"0.00001"`, `null`, and missing field under a contract of your choice.
8. Write at least three acceptance criteria for wrong unit, wrong currency, and retrying a quote request with a differently formatted `amount` of equal mathematical value.

### 19.1. Solution Hints

One possible structure:

```json
{
  "items": [
    {
      "unitPrice": { "amount": "0.335", "currency": "USD" },
      "quantity": { "value": "3", "unit": "item" },
      "lineAmount": { "amount": "1.01", "currency": "USD" }
    }
  ],
  "summary": {
    "roundingPolicyId": "half-up-line-total-v1",
    "sourceTotal": { "amount": "12.34", "currency": "USD" },
    "settlementTotal": { "amount": "308503", "currency": "VND" },
    "fx": {
      "baseCurrency": "USD",
      "quoteCurrency": "VND",
      "quotePerBase": "25000.25",
      "rateId": "fx-20261127-01"
    }
  }
}
```

**Data illustrates format only**, not a full invoice whose components all add up: `sourceTotal = 12.34 USD` is not derived from the single example line `1.01 USD` because the exercise omits the remaining lines. In real implementations, the API must return **all reconcilable components** or clearly indicate omitted parts to avoid a self-contradictory response.

Calculation reference:

- `0.335 × 3 = 1.005 USD`; `HALF_UP` scale 2 → `1.01 USD`; `HALF_EVEN` scale 2 → `1.00 USD`.
- 10% tax on two `0.05` lines: `HALF_UP` per line → `0.02 USD`; sum exact tax then `HALF_UP` → `0.01 USD`.
- `12.34 × 25000.25 = 308503.085 VND`; `HALF_UP` scale 0 → `308503 VND`.

Results are meaningful only once **calculation order, rounding point, FX rate, and policy have been specified**.

## 20. Common Misconceptions

| Misconception | Consequence | Fix |
| --- | --- | --- |
| “JSON number always preserves every decimal accurately.” | Binary-float clients can corrupt values. | Choose decimal string or integer units per contract. |
| “Using `double` and formatting to 2 decimals is enough.” | Errors can occur before formatting. | Compute with exact decimals and settle per policy. |
| “Every currency has 2 decimal places.” | Wrong for many currencies and settlement rules. | Manage currency metadata and rounding policies. |
| “Specifying rounding mode means rounding point isn't needed.” | Line totals and invoice totals diverge. | Publish **rounding mode + rounding point + increment**. |
| “Round down always means toward 0.” | For negative numbers, `FLOOR` and `DOWN` differ. | Use explicit mode names and mathematical definitions. |
| “Display value is the authoritative calculated value.” | UI and backend reconcile differently. | Separate intermediate, settled, and display representations. |
| “`2500` is just a measurement, no unit needed.” | Confusing g with kg or VND with USD. | Use `Money`/`Quantity` with units. |
| “One order-level `currency` suffices for all amounts.” | Base prices and FX/refund items may differ in currency. | Place `currency` on each `Money` field and define relationships. |
| “An FX rate only needs a single number.” | Wrong conversion direction or wrong effective time. | Publish base/quote, `effectiveAt`, source, and `rateId`. |
| “Scale equals measurement accuracy.” | Reports measurements with false precision. | Distinguish data resolution from measurement accuracy. |
| “Sending `null` is like sending `0`.” | Deletes or corrupts data. | Define missing/`null`/zero per operation. |
| “Letting the DB round is fine.” | Driver/DB may round differently from backend. | Validate and quantize intentionally before storage. |
| “Switching `HALF_UP` to `HALF_EVEN` doesn't alter the JSON contract.” | Monetary amounts change despite identical schema. | Version policies and keep audit trails of past transactions. |
| “Idempotency compares numeric values by default.” | `"12.5"` and `"12.50"` may be treated as different payloads. | Publish comparison and canonicalization rules. |
| “Letting users send any FX rate is fine.” | Vulnerable to amount manipulation. | Authorize rate sources and authoritative data. |

## 21. Pre-Release Checklist for Numeric Data Contracts

- [ ] Every numeric field has clear business meaning, range, and authoritative source.
- [ ] Money uses `Money` with value and currency code; measurements use `Quantity` with unit.
- [ ] Decimal string, integer units, or another numeric type is chosen based on required precision and consumer capabilities.
- [ ] Precision, scale, resolution, measurement error, and UI formatting are clearly distinguished.
- [ ] No assumption that every currency has scale 2; currency metadata is properly managed.
- [ ] Policies define rounding mode, rounding point, increment, and intermediate calculation precision.
- [ ] Rules specify summing lines, taxes, fees, refunds, remainder allocation, or rounding adjustments.
- [ ] FX rates include base/quote, direction, source, effective time, policy, and reconciliation method.
- [ ] Units of measure have code tables, conversion factors/offsets when needed, and settlement points.
- [ ] Schemas specify syntax, range, length, and scale; business validation checks additional constraints.
- [ ] Zero, negative numbers, `-0`, `null`, missing, and extreme values are explicitly defined.
- [ ] `NaN`/`Infinity` and non-contract locale formats are rejected.
- [ ] Input limits prevent numeric overflow and excessive compute resource consumption.
- [ ] Tests cover half-step boundaries, negatives, multiple small lines, FX, and unit conversions.
- [ ] Tests verify serialization/parsing across JavaScript, Java, databases, and event/webhook channels.
- [ ] Responses return reconcilable components and totals, or adjustment metadata.
- [ ] Rounding/calculation policies are versioned and traceable for historical transactions.
- [ ] Operations on prices, refunds, and FX sources are authorized, and logs/sensitive data are protected.
- [ ] When changing settlement behavior, impacts on consumers and compatibility are evaluated.

**Takeaway:** decimal numbers in APIs **are not just the `number` type**. A reliable contract describes **what the value is, in which unit, to what precision it is kept, at which step and by which rule it is rounded, and how systems reconcile to the same result**. Explicitly designing `Money`, `Quantity`, FX rates, validation, and versioning policies prevents cumulative drift, handles edge cases accurately, and preserves security, reliability, performance, and compatibility across integrated systems.
