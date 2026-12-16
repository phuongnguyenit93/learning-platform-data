# Time, Currency, Units of Measurement, and Business Value Types

In **Data-Oriented Programming (DOP)**, data design does not stop at choosing `string`, `number`, or a class. We must specify **what a value means, which unit it uses, whether it is valid, and which other values it can combine with**. These rules form a *data contract* so processing functions behave clearly, are easy to test, and depend less on external mutable state.

A `number` could be 3 meters, 3 kilometers, 3 seconds, 3 VND, or a timestamp in milliseconds. A `string` could be a customer ID, calendar date, UTC timestamp, or currency code. If everything stays a bare primitive, programs easily accept operations that look syntactically valid yet are semantically wrong in the business domain.

Example:

```ts
const distance = 2500;         // 2500 meters or 2500 kilometers?
const amount = 1999;           // 1999 VND or 19.99 USD?
const deliveryDate = "2026-12-14"; // Which calendar, in which time zone?

// Syntactically valid yet semantically undefined without a contract:
const result = distance + amount;
```

This lesson belongs to the **Data Representation** chapter of the `DATA_ORIENTED_PROGRAMMING` module. We will design clear representations for **time, currency, quantities with units, and business value types**, and then examine how to preserve those semantics when converting to contiguous arrays, batch processing, ECS, or SIMD for performance optimization.

## 1. Start from Semantics Before Choosing Storage Types

For each data field, answer at least six questions:

1. **What** does the value represent: an instant in time, duration, monetary amount, length, mass, ratio, or identifier?
2. What are its **unit, reference frame, and precision**: VND, US cents, grams, meters, milliseconds, UTC, or local time zone?
3. What is the **valid domain**: can it be negative, zero, what is the maximum, is an absent state permitted?
4. Which **operations are meaningful**: addition, subtraction, comparison, scaling by a ratio, unit conversion, or chronological ordering?
5. How is the value **represented and exchanged**: ISO 8601 string, decimal string, smallest integer unit, or a record pairing value and unit?
6. Are **immutability and rounding rules** required: can the value change after creation, must rule versions or pricing timestamps be retained?

| Business Meaning | Ambiguous Representation | Clearer Contract |
| --- | --- | --- |
| Event occurrence time | `"14/12/2026 10:30"` | Standard UTC instant or epoch milliseconds with format convention. |
| Delivery date | `Date` with arbitrary time-of-day | `LocalDate` formatted `YYYY-MM-DD`, tied to business calendar and time zone. |
| Processing duration | `5000` | `durationMillis = 5000` or a `DurationMillis` type. |
| Monetary amount | `19.99` | `{ currency: "USD", amountMinor: "1999" }` when using cents. |
| Distance | `2.5` | `distanceMeters = 2500` or unit-tagged value. |
| Package weight | `1.2` | `weightGrams = 1200`. |
| Order status | `"done"` | Controlled set of values and explicit transition rules. |

**Principle:** express semantics in field names, types, and constraints; do not force every function to guess from context. Use simple data records for public contracts and select different physical structures in high-performance paths.

## 2. Representing Time: Distinguish Instants, Calendar Dates, and Durations

### 2.1. Three Kinds of Time Data That Must Not Be Conflated

| Kind | Example | Meaning and Usage |
| --- | --- | --- |
| **Instant** (absolute point in time) | `2026-12-13T08:15:00.000Z` | A specific point on the timeline; used for logging events, ordering before/after, and measuring elapsed time between instants. |
| **Local date** (calendar date) | `2026-12-14` | A day on a calendar without a specific instant; used for birthdays, due dates, business days. |
| **Local date-time** | `2026-12-14 09:00` in `Asia/Ho_Chi_Minh` | Wall-clock time in a region; requires time zone and ambiguity-resolution rules before deriving an Instant. |
| **Duration** (elapsed time) | `900000` milliseconds | Fixed 15-minute span; can be added to an Instant. |
| **Calendar period** | "1 month", "1 business day" | Depends on start date, calendar, and business rules; not always a fixed millisecond count. |

The date `2026-12-14` does not equal `2026-12-14T00:00:00Z`. In the `Asia/Ho_Chi_Minh` time zone (UTC+07:00 at the time of this example), the start of 2026-12-14 corresponds to **17:00 UTC on 2026-12-13**. Converting a calendar date to an Instant while ignoring time zone can shift delivery dates or payment deadlines.

Similarly, a calendar day is not always exactly 24 hours long in regions observing *daylight saving time*. "Add 24 hours" and "advance to the next calendar day" are two different operations. During DST transitions, a local clock time may not exist or may occur twice; contracts must state how to handle such cases.

### 2.2. UTC, UTC Offsets, and Time Zone Identifiers

- **UTC** is the reference standard for expressing a consistent instant across systems.
- **UTC offset**, such as `+07:00`, indicates the offset at one instant; it does not contain full historical or DST transition rules.
- **IANA time zone ID**, such as `Asia/Ho_Chi_Minh` or `America/Los_Angeles`, identifies the time zone rules for interpreting local wall time on specific dates.

When an API sends an Instant, require an ISO 8601 string with `Z` or an explicit UTC offset, or use epoch milliseconds with an exact unit specification. If an application schedules "9:00 AM daily in a city," store **local time together with the time zone ID and DST handling policy**; a fixed offset cannot substitute for all future dates.

### 2.3. Time Boundaries and Clock Sources

Rules that keep results deterministic:

- Distinguish **event time** (when the event actually occurred) from **processing time** (when the system received/processed it). Events can arrive late or out of order.
- For query time windows, prefer the half-open convention **`[startInclusive, endExclusive)`**. Adjacent windows never double-count an event falling exactly on the boundary.
- Use one consistent precision within each contract: seconds, milliseconds, or nanoseconds. Never accidentally add `epochSeconds` to `durationMillis`.
- For computations needing the current time, **read the clock at the I/O boundary and pass the Instant into functions**; this enables testing with fixed timestamps.
- When measuring execution duration, use the platform's *monotonic clock* rather than assuming wall-clock time never jumps.

Example: for two daily aggregation windows, use `[08:00, 09:00)` and `[09:00, 10:00)` in the same reference frame; an event at exactly `09:00` belongs only to the second window.

### 2.4. Time in JavaScript/TypeScript

JavaScript `Date` typically represents an Instant as milliseconds since the Unix epoch; time zones affect formatting rather than the underlying Instant value. `Date` does not inherently express calendar dates or business time zones. When receiving external date-time strings, use a strict decoder and **do not rely on runtime heuristics for strings lacking an offset**.

```ts
type InstantMillis = number & { readonly __unit: "epoch-millis" };

type ParseResult<T> =
  | { ok: true; value: T }
  | { ok: false; error: string };

function parseUtcInstant(value: unknown): ParseResult<InstantMillis> {
  // This contract accepts strictly UTC format with 3 millisecond digits.
  if (typeof value !== "string" ||
      !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$/.test(value)) {
    return { ok: false, error: "Thời điểm phải có dạng YYYY-MM-DDTHH:mm:ss.SSSZ" };
  }
  const millis = Date.parse(value);
  if (!Number.isFinite(millis) || new Date(millis).toISOString() !== value) {
    return { ok: false, error: "Thời điểm UTC không tồn tại hoặc không hợp lệ" };
  }
  return { ok: true, value: millis as InstantMillis };
}
```

The snippet uses `Date.parse()` yet re-checks the canonical output format after decoding to reject timestamps silently normalized by the parser (e.g., invalid calendar days). The branded type `InstantMillis` only aids differentiation at **compile time**; runtime validation still lives in `parseUtcInstant`. For data outside `Date`/millisecond range or requiring zoned local date-times, use platform-appropriate temporal types and libraries.

## 3. Representing Currency: Right Minor Unit, Right Operations

### 3.1. Avoid Binary Floating-Point for Arbitrary Monetary Math

A famous JavaScript pitfall:

```ts
0.1 + 0.2 === 0.3; // false
```

`number` uses binary floating-point representation; some decimal fractions cannot be stored with exact precision. When money is subject to rounding rules or reconciliation, **do not use arbitrary floating-point addition without a quantization policy**.

Common options:

| Representation | When Appropriate | Known Limitations |
| --- | --- | --- |
| **Integer minor currency units** | Currencies with fixed decimal conventions, e.g., VND in đồng or USD in cents | Must define exact minor unit; `number` is exact only within safe integers. |
| **`bigint` minor units** | Preserving arbitrarily large integer amounts exactly | JSON cannot serialize `bigint` directly; must convert to string. |
| **Exact decimal** | Taxes, interest, exchange rates, or math needing many decimal places | Requires decimal type/library and explicit precision, scale, and rounding policies. |
| **Decimal string at boundaries** | APIs, storage, or input needing exact digit preservation | Must parse and validate before computing; never add strings as numbers. |

In this example, **1 minor unit of VND is 1 đồng**; for USD, **1 minor unit is commonly 1 cent**. The same number `1999` carries different meanings depending on `currency` and `amountMinor` conventions.

```json
{
  "currency": "USD",
  "amountMinor": "1999"
}
```

The record above means **19.99 USD**, not 1,999 USD. The string `"1999"` is used to exchange a potentially large integer losslessly; the receiver must validate format and bounds before arithmetic.

### 3.2. Currency Is Part of the Value

Never directly add `100000 VND` and `20 USD`. A variable named `amount` with an integer type is not enough to prevent that bug. A monetary contract should specify at least:

- **Currency code** (`currency`), such as `VND` or `USD`.
- **Amount in minor units** (`amountMinor`) or decimal with explicit scale.
- **Rounding rules** for operations producing fractional minor units.
- **Exchange-rate source and effective timestamp** if currency conversion occurs.

```ts
type Currency = "VND" | "USD";
type Money = Readonly<{ currency: Currency; amountMinor: bigint }>;

function addMoney(a: Money, b: Money): ParseResult<Money> {
  if (a.currency !== b.currency) {
    return { ok: false, error: "Không thể cộng hai loại tiền khác nhau" };
  }
  return {
    ok: true,
    value: { currency: a.currency, amountMinor: a.amountMinor + b.amountMinor },
  };
}

const usd1: Money = { currency: "USD", amountMinor: 1999n };
const usd2: Money = { currency: "USD", amountMinor: 101n };
// addMoney(usd1, usd2) yields 2100 cents = 21.00 USD.
```

For foreign exchange, model **exchange rates and rounding rules as explicit input data**, such as integer fractions or decimals paired with source/target currency codes and effective time. Convert first, then add amounts of the same currency. For taxes or discounts, document whether **rounding applies per line or on the total invoice**: the two approaches can yield different totals.

A helpful business rule example: when fees are in VND and chargeable kilometers round **up to whole kilometers**, fees can be computed entirely in integers. Distinguish this as **rounding the chargeable quantity**, not a monetary rounding rule.

## 4. Units of Measurement: Right Number with Wrong Unit Is Still a Bug

### 4.1. Normalize Units at the Boundary

A shipping system might accept weight in kg from the UI yet process and store in **grams**, while receiving distance in km and processing in **meters**. Choosing one canonical unit per quantity prevents the core from guessing or repeatedly converting units.

| Quantity | Canonical Unit in Example | Conversion Rule |
| --- | --- | --- |
| Length / distance | Meters (`m`) | `1 km = 1000 m`. |
| Mass / weight | Grams (`g`) | `1 kg = 1000 g`. |
| Duration | Milliseconds (`ms`) | `1 s = 1000 ms`. |
| Speed | Meters/second (`m/s`) | Derived from distance and duration after unifying units. |
| Shipping fee | Vietnamese Dong (`VND`) | Whole đồng per published contract. |

Do not merely rename `weightKg` to `weightGrams`: the numeric value must also be converted accurately. If a user enters `1.25 kg`, the ingestion layer must produce `1250 g` according to rounding and range rules. If sub-gram precision is required, pick a smaller canonical unit or suitable decimal type rather than silently losing information.

### 4.2. Unit-Branded Types at the TypeScript Level

```ts
type Brand<T, Unit extends string> = T & { readonly __unit: Unit };

type Meters = Brand<number, "meters">;
type Grams = Brand<number, "grams">;

function metersFromInteger(value: number): ParseResult<Meters> {
  return Number.isSafeInteger(value) && value > 0
    ? { ok: true, value: value as Meters }
    : { ok: false, error: "Khoảng cách phải là số nguyên mét dương" };
}

function gramsFromInteger(value: number): ParseResult<Grams> {
  return Number.isSafeInteger(value) && value > 0
    ? { ok: true, value: value as Grams }
    : { ok: false, error: "Khối lượng phải là số nguyên gam dương" };
}
```

*Branded types* reduce the chance of accidentally passing grams into a function expecting meters within TypeScript code, yet **provide no runtime guard**. When data arrives from JSON, CSV, or databases, validate types, bounds, and units at real boundaries. Anyone casting with `as` can bypass the contract; therefore keep validated constructors in controlled modules.

### 4.3. Operations Requiring Special Care

- **Addition/subtraction:** only add quantities of the same dimension normalized to the same unit, e.g., `500 m + 750 m = 1250 m`.
- **Multiplication/division:** the resulting dimension can change; for instance, `meters / seconds` yields **speed** (`m/s`), no longer distance.
- **Bounds:** length, weight, and duration are usually non-negative; however, Celsius temperature and temperature deltas follow different rules. Do not apply identical conversions to every quantity.
- **Rounding:** physical measured units and billing units may differ. A `1201 g` parcel may be billed as **2 started kilograms**, yet its actual weight must remain `1201 g`.
- **Non-integer conversions:** if unit conversion produces fractions, define precision and rounding explicitly; avoid rounding ad hoc across multiple steps.

## 5. Business Value Types and Invariants

A *value type* is defined by its **value and validity rules**, rather than needing a separate identity or long-lived mutable state. Examples: `Money`, `Distance`, `LocalDate`, `DateRange`, `EmailAddress`, `OrderStatus`, `ShippingQuote`.

### 5.1. Characteristics of a Good Value Type

- Has **specific meaning**: `InstantMillis` differs from `DurationMillis`; `WeightGrams` differs from `DistanceMeters`.
- Has a **valid domain**: valid calendar dates, safely representable money, time ranges with start before end.
- Has **meaningful operations**: adding two amounts of the same currency, finding elapsed time between two Instants, converting meters to kilometers.
- Supports **value-based comparison** when domain rules require it; independent of whether two records share a memory address.
- Has a **stable interchange format** and version compatibility rules for persistence or API transfer.

```ts
type TimeRange = Readonly<{
  startInclusive: InstantMillis;
  endExclusive: InstantMillis;
}>;

function makeTimeRange(
  start: InstantMillis,
  end: InstantMillis,
): ParseResult<TimeRange> {
  if (end <= start) {
    return { ok: false, error: "Thời điểm kết thúc phải sau bắt đầu" };
  }
  return { ok: true, value: { startInclusive: start, endExclusive: end } };
}

function containsInstant(range: TimeRange, point: InstantMillis): boolean {
  return range.startInclusive <= point && point < range.endExclusive;
}
```

Instead of burying every rule inside getters/setters of a stateful object, use clearly named data records with separate constructors/transformations. `Readonly` expresses immutability intent in TypeScript; when multiple components hold references, establish ownership, copying, or runtime freezing conventions if immutability must be enforced at runtime.

### 5.2. Using Sum Types Instead of Free-Form Status Strings

For business states, a *discriminated union* exposes fields that exist only in their corresponding states:

```ts
type DeliveryState =
  | { status: "CREATED"; createdAt: InstantMillis }
  | { status: "DISPATCHED"; dispatchedAt: InstantMillis; courierId: string }
  | { status: "DELIVERED"; deliveredAt: InstantMillis; receiverId: string }
  | { status: "CANCELLED"; cancelledAt: InstantMillis; reason: string };
```

This prevents a record from having `status: "DELIVERED"` without `deliveredAt` at compile time. Still, **valid state transitions** (e.g., forbidding `DELIVERED` back to `CREATED`) must be enforced by business functions or runtime validation policies; TypeScript does not enforce transition rules automatically.

## 6. Complete Example: Computing Shipping Quotes with Unit-Typed Values

Suppose a delivery system accepts three inputs: distance in **meters**, weight in **grams**, and pickup time in **UTC**. Quotes may only be issued for pickup times in the future.

Example rules:

- Base fee: **15,000 VND**.
- Distance fee: **1,000 VND per started kilometer**; `2,501 m` bills as `3 km`.
- Weight fee: **2,000 VND per started kilogram**; `1,201 g` bills as `2 kg`.
- Quote expires after **15 minutes** or at pickup time, whichever comes first.
- Current time is **passed in** by the orchestrator, not read via `Date.now()` inside the calculation function.

### 6.1. Decoding at the System Boundary

The snippet below reuses `ParseResult<T>`, `InstantMillis`, `Meters`, `Grams`, and the constructors defined above.

```ts
type ShippingInput = Readonly<{
  distanceMeters: Meters;
  weightGrams: Grams;
  pickupAt: InstantMillis;
}>;

function parseShippingInput(raw: unknown): ParseResult<ShippingInput> {
  if (typeof raw !== "object" || raw === null || Array.isArray(raw)) {
    return { ok: false, error: "Dữ liệu giao hàng phải là một bản ghi" };
  }
  const record = raw as Record<string, unknown>;
  if (typeof record.distanceMeters !== "number" ||
      typeof record.weightGrams !== "number") {
    return { ok: false, error: "Khoảng cách và khối lượng phải là số" };
  }

  const distance = metersFromInteger(record.distanceMeters);
  if (!distance.ok) return { ok: false, error: distance.error };

  const weight = gramsFromInteger(record.weightGrams);
  if (!weight.ok) return { ok: false, error: weight.error };

  const pickup = parseUtcInstant(record.pickupAtUtc);
  if (!pickup.ok) return { ok: false, error: pickup.error };

  return {
    ok: true,
    value: {
      distanceMeters: distance.value,
      weightGrams: weight.value,
      pickupAt: pickup.value,
    },
  };
}
```

This function only takes untrusted input and constructs a **validated new record**. It accesses no external services and does not convert meters into billable kilometers itself; billing rounding belongs to the next business rule step.

### 6.2. Pricing Function Using Only Passed-In Data

```ts
type MoneyVnd = Readonly<{ currency: "VND"; amountMinor: bigint }>;

type ShippingQuote = Readonly<{
  total: MoneyVnd;
  billedKilometers: bigint;
  billedKilograms: bigint;
  pickupAt: InstantMillis;
  validUntil: InstantMillis;
}>;

function calculateShippingQuote(
  input: ShippingInput,
  quotedAt: InstantMillis,
): ParseResult<ShippingQuote> {
  // Guard even timestamps supplied by the orchestration layer.
  if (!Number.isSafeInteger(quotedAt) ||
      !Number.isFinite(new Date(quotedAt).getTime())) {
    return { ok: false, error: "Thời điểm lập báo giá không hợp lệ" };
  }
  if (input.pickupAt <= quotedAt) {
    return { ok: false, error: "Thời điểm lấy hàng phải ở tương lai" };
  }

  // Integers + BigInt keep ceiling division exact across valid ranges.
  const billedKilometers = (BigInt(input.distanceMeters) + 999n) / 1000n;
  const billedKilograms = (BigInt(input.weightGrams) + 999n) / 1000n;
  const amountMinor = 15000n + 1000n * billedKilometers
                    + 2000n * billedKilograms;

  const fifteenMinutes = 15 * 60 * 1000;
  const expiresAt = quotedAt + fifteenMinutes;
  if (!Number.isSafeInteger(expiresAt) ||
      !Number.isFinite(new Date(expiresAt).getTime())) {
    return { ok: false, error: "Thời điểm hết hạn vượt giới hạn biểu diễn" };
  }

  return {
    ok: true,
    value: {
      total: { currency: "VND", amountMinor },
      billedKilometers,
      billedKilograms,
      pickupAt: input.pickupAt,
      validUntil: Math.min(expiresAt, input.pickupAt) as InstantMillis,
    },
  };
}

function quoteToApi(value: ShippingQuote) {
  return {
    currency: value.total.currency,
    amountMinor: value.total.amountMinor.toString(),
    billedKilometers: value.billedKilometers.toString(),
    billedKilograms: value.billedKilograms.toString(),
    pickupAtUtc: new Date(value.pickupAt).toISOString(),
    validUntilUtc: new Date(value.validUntil).toISOString(),
  };
}
```

**Why this approach?** The function receives values with clear semantics, does not mutate inputs, does not read the system clock or database, and returns a new result record. Local variables are fine for calculations; what we minimize is **shared mutable state** across calls. `BigInt` keeps integer monetary multiplication and addition exact in this example, while the serialization step converts them to strings for JSON exchange.

### 6.3. Sample Input and Output

JSON input:

```json
{
  "distanceMeters": 2501,
  "weightGrams": 1201,
  "pickupAtUtc": "2026-12-14T08:00:00.000Z"
}
```

Assume the orchestrator read the clock once and passed `quotedAt = 2026-12-13T08:15:00.000Z`. Output:

\[
\begin{aligned}
\text{Billed distance} &= \lceil 2501/1000 \rceil = 3\ \text{km},\\
\text{Billed weight} &= \lceil 1201/1000 \rceil = 2\ \text{kg},\\
\text{Total fee} &= 15000 + 1000 \times 3 + 2000 \times 2\\
                  &= 22000\ \text{VND}.
\end{aligned}
\]

Value after `quoteToApi`:

```json
{
  "currency": "VND",
  "amountMinor": "22000",
  "billedKilometers": "3",
  "billedKilograms": "2",
  "pickupAtUtc": "2026-12-14T08:00:00.000Z",
  "validUntilUtc": "2026-12-13T08:30:00.000Z"
}
```

This is an illustrative formula only. In a real product, billing units, rate tables, taxes/surcharges, weight caps, and effective dates must be **explicitly versioned contracts or policy data**. This example omits those factors.

## 7. Preserving Semantics When Changing Memory Layout and Optimizing Performance

DOP encourages separating **logical data models** from **how data is arranged in memory**. An API may send `Shipment` records, while an algorithm processing millions of deliveries can use columnar numeric arrays to improve *cache locality*.

| Representation | Example | Strengths | Risks to Control |
| --- | --- | --- | --- |
| Row-oriented records (AoS) | `[{distanceMeters, weightGrams, ...}, ...]` | Easy to read and manipulate one shipment | Touching whole objects when needing only a few fields can waste memory and cache. |
| Columnar arrays (SoA) | `distanceMeters[]`, `weightGrams[]` | Helpful when running the same calculation over many shipments | Must keep columns index-aligned and units exact. |
| Typed arrays | `Float64Array`, `Int32Array`, `BigInt64Array` | Contiguous layout, can reduce object overhead | Different representation bounds; `Int32Array` and `BigInt64Array` truncate/wrap on unchecked writes. |
| ECS | `Position`, `Velocity`, `DeliveryStatus` by component group | Iterates only over entities with required components | Never let components drop unit info or bypass sync/lifecycle rules. |
| Batch / SIMD | Applying one transformation across many values | Reduces orchestration overhead; can leverage vectors on capable platforms | Requires measurement; ordering and float rounding can affect results. |

For example, if a core step processes integer weights within a suitable range, an `Int32Array` holding **grams** can be passed in. However, `Int32Array` only represents signed 32-bit integers, whereas JavaScript `Number` supports far larger safe integers. Never replace `number` or `bigint` with `Int32Array` just to optimize without checking data bounds.

```ts
// Two index-aligned columns: shipment i uses distanceMeters[i], weightGrams[i].
const distanceMeters = new Int32Array([2501, 800]);
const weightGrams = new Int32Array([1201, 650]);

// Batch calculation using the integer formula already checked at boundaries.
function totalVndForBatch(distances: Int32Array, weights: Int32Array): bigint[] {
  if (distances.length !== weights.length) {
    throw new Error("Các cột dữ liệu không cùng độ dài");
  }
  const totals: bigint[] = [];
  for (let i = 0; i < distances.length; i++) {
    if (distances[i] <= 0 || weights[i] <= 0) {
      throw new Error(`Giá trị ở dòng ${i} phải dương`);
    }
    const km = (BigInt(distances[i]) + 999n) / 1000n;
    const kg = (BigInt(weights[i]) + 999n) / 1000n;
    totals.push(15000n + 1000n * km + 2000n * kg);
  }
  return totals;
}
```

The batch function uses the same units and pricing formula as the single-shipment function. It does not guarantee SIMD: `BigInt` operations and this array layout have runtime-dependent performance. For many workloads, effective optimization may mean reducing allocations, sequential access, batching, or keeping data normalized. **Unit and currency correctness must never be traded off for speed**.

One way to guard boundaries is having an adapter convert `Shipment` from the API into validated buffers, having the core process buffers only, and converting outputs back into records with explicit `currency`, `amountMinor`, and units before returning externally. This also avoids leaking `Date`, ORM objects, or ECS-specific internals into interchange contracts.

## 8. Common Mistakes and How to Catch Them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `Date` to store birthdays or date-only appointments | Time zone conversions can shift the displayed day | Use calendar date types; convert to Instant only with calendar and time zone. |
| Accepting local time without a time zone | Target Instant is undefined or ambiguous | Require IANA time zone or offset matching business needs. |
| Adding "1 day" as `24 × 60 × 60 × 1000` in every context | Fails across DST transitions or calendar deadlines | Distinguish fixed Duration from calendar days. |
| Mixing seconds and milliseconds | Values off by a factor of a thousand | Put units in field names and types; validate at boundaries. |
| Using floating-point directly for all money math | Rounding and reconciliation errors | Use integer minor units or exact decimals with explicit rounding rules. |
| Adding different currencies | Meaningless total | Check currency codes; convert using explicit rate and effective timestamp. |
| Calling `JSON.stringify` directly on `bigint` | Serialization error | Convert `bigint` to strings with a symmetric parse contract. |
| Failing to distinguish actual weight from billable weight | Wrong quotes or lost measurement data | Preserve raw measurement; round only during fee calculation. |
| Assuming branded types or `Readonly` check at runtime | Invalid external data and reference mutations slip through | Validate, define ownership, and create snapshots when needed. |
| Using narrow numeric buffers without range checks | Overflow, truncation, or sign flip | Validate min/max before converting; measure cost and correctness. |

## 9. Business Value Contract Template

Use this template to prepare before writing processing functions:

```text
Value name and business meaning:
Data source, required fields, and validity conditions:
Unit and precision (VND, cents, m, g, ms, calendar date...):
Reference frame (UTC, time zone, currency code, measurement standard):
Allowed values: negative / zero / min / max / null / missing:
Internal representation and external interchange format:
Validated constructor/decoder:
Valid operations, unit conversion, and rounding rules:
Effective timestamp or rule version applied:
Ownership, immutability, and reference sharing:
Error handling and edge cases:
Impact on memory layout, batching, and numeric types when optimizing:
```

**Applied Exercise.** Extend the delivery example so customers can schedule pickups using `localDate = "2026-12-14"`, `localTime = "09:00"`, and `timeZone = "Asia/Ho_Chi_Minh"`. Specify how to derive a unique Instant, how to handle time zones with nonexistent or repeated local hours, and how to persist scheduling info when time zone rules update. Then add a USD price schedule in cents: compute a separate USD quote, serialize the result as an integer string at the JSON boundary, and explain why it cannot be added directly to a VND quote. Write tests covering boundary cases `1000 m`, `1001 m`, `1000 g`, `1001 g`, past pickup times, and wrong-unit inputs.

Representing data by **meaning, units, valid domains, and transformation rules** helps programs avoid subtle bugs that arise when everything is a bare `string` or `number`. Once contracts are explicit, functions can process data independently of I/O with minimal shared state; later changes to memory layout, ECS, batching, or SIMD must preserve those exact business invariants.
