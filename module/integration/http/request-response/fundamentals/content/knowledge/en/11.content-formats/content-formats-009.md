# Numeric Precision, Dates, Times, and Time Zones in Data Contracts

An API can return `200 OK` with a valid JSON body, yet the receiving system still calculates **the wrong monetary amount** or records an appointment **at the wrong hour**. The root cause is usually not the HTTP connection: it lies in how client and server agree on **the meaning of numbers, units, precision, instants, and time zones** on the wire.

This lesson belongs to the **Content and Formats** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. Along the HTTP request–response journey across URL, method, status code, headers, body, protocol version, and connection, we will learn how to define data contracts that exchange reliably between Java, JavaScript, and other systems. The content focuses on JSON numbers, decimal arithmetic, currency units, rounding, ISO 8601/RFC 3339 date-times, offsets, IANA time zones, DST transition rules, and handling integration errors.

## 1. HTTP Transports Bytes; Contracts Determine Numeric and Temporal Meaning

Example response:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "price": 19.99,
  "currency": "USD",
  "createdAt": "2026-11-29T09:00:00Z",
  "deliveryDate": "2026-12-01"
}
```

HTTP determines the status, headers, and how body bytes reach the client. `Content-Type: application/json` states that the body uses JSON syntax. However, **HTTP and JSON do not automatically determine**:

- Is `price` a single item's price or an order total? Does it include tax? How many decimal places are allowed?
- Which currency code standard does `currency` follow? Which field shows the price is **USD** rather than **VND**?
- Is `createdAt` an **absolute instant**, while `deliveryDate` is a **calendar date** in what time zone?
- If an integer is used, is the unit **dong**, **cents**, **milliseconds**, or **seconds**?
- If systems round or convert time zones, what rules are allowed?

The exact same JSON string may be parsed by Java into `BigDecimal`, by JavaScript into `Number`, and by another system into yet another numeric type. **Successful parsing does not prove business values were preserved.**

| Processing layer | Example | What that layer guarantees |
|---|---|---|
| HTTP | `200 OK`, `Content-Type: application/json` | Exchange outcome and body media type |
| JSON syntax | `19.99`, `"2026-11-29T09:00:00Z"` | JSON number and JSON string are syntactically valid |
| Receiver data type | Java `BigDecimal`, JS `Number`, Java `Instant` | How the program represents and manipulates values |
| **API contract** | USD unit, 2-decimal precision, UTC offset | **Business meaning** both sides must keep consistent |

## 2. JSON Numbers Do Not Guarantee Exact Decimal Arithmetic

JSON has a **number** syntax, for example:

```json
{
  "count": 3,
  "price": 19.99,
  "rate": 0.075,
  "largeId": 9007199254740993,
  "scientific": 1.25e3
}
```

Per RFC 8259, JSON syntax supports minus signs, fractional digits, and exponents. However, the JSON format **does not require every application to use the same in-memory numeric type**. Some libraries store numbers as exact decimals; many languages default to binary floating-point numbers.

### Why Can `0.1 + 0.2` Differ from `0.3`?

JavaScript `Number` typically uses IEEE 754 binary64. Many decimal fractions, such as `0.1` and `0.2`, cannot be represented exactly with a finite number of binary digits.

```javascript
console.log(0.1 + 0.2);        // 0.30000000000000004
console.log(0.1 + 0.2 === 0.3); // false
```

This is a limitation of **in-program numeric types**, not “JSON altering addition” and not HTTP sending wrong bytes. The JSON body `{"price":0.3}` has clear characters, yet subsequent parsing and calculation determine precision.

Do not perform `double`/`Number` addition and compare with `===` or `==` to drive operations requiring exact currency-unit accuracy.

### Large Integers Can Be Altered During Deserialization

The range of integers **exactly representable in JavaScript `Number`** is from `-(2^53 - 1)` to `2^53 - 1`, equivalent to `-9007199254740991` to `9007199254740991`.

```javascript
console.log(Number.MAX_SAFE_INTEGER); // 9007199254740991
console.log(9007199254740992 === 9007199254740993); // true
```

Both literals in that comparison become **the exact same `Number` value** due to binary rounding. If a server sends an ID as a JSON number outside the safe range, a JavaScript client can receive the wrong ID right at the parse step.

**Common practice:** if an ID must remain exact and can be very large, use a **JSON string** with clear formatting rules:

```json
{"orderId":"9007199254740993"}
```

IDs are **identifiers**, not quantities for arithmetic. Using strings also prevents dropping leading zeros when a system defines IDs like `"000123"`.

### Values Outside JSON Syntax

`NaN`, `Infinity`, and `-Infinity` **are not valid JSON numbers**. If an “undefined” value must be transmitted, choose a representation supported by the contract (such as `null` with documented semantics, or a dedicated status field).

```javascript
JSON.stringify({ value: Number.NaN }); // '{"value":null}'
JSON.stringify({ value: Infinity });   // '{"value":null}'
```

JavaScript turns non-finite numbers into JSON `null` when stringifying a property. If source data is genuinely abnormal, this conversion can mask bugs. Validate before serializing.

## 3. Three Ways to Represent Exact Decimals in APIs

Suppose the price to exchange is **19.99 USD**.

### Option A: JSON Number

```json
{"amount":19.99,"currency":"USD"}
```

Convenient for some APIs. However, clients using binary floating-point cannot perform exact decimal math without a decimal library. A schema stating `type: number` alone does not guarantee exact arithmetic across all languages.

### Option B: Integer in the Smallest Unit

```json
{"amountMinor":1999,"currency":"USD"}
```

In this example, the contract defines `amountMinor` in **cents**, so `1999` represents `19.99 USD`. Computing with **integers** avoids a whole class of decimal representation errors, provided overflow and safe integer ranges on each client are still checked.

Document the **minor unit** explicitly per currency and domain. Not every currency has two fractional digits: for instance, **VND** typically transacts without fractional decimals like USD. Never blindly apply `*100` to every currency.

### Option C: Decimal as a JSON String

```json
{"amount":"19.99","currency":"USD"}
```

The receiver parses the string with a decimal library like Java `BigDecimal` or an appropriate exact decimal implementation. The contract must specify accepted syntax (decimal point, number of fractional digits, negative sign, whether exponents are permitted), limits, and rounding rules.

| Approach | Strengths | What must be controlled |
|---|---|---|
| JSON number | Readable, natural numeric syntax | Binary floating-point, precision, range |
| Integer minor units | Exact in minor units if no overflow | Currency scale, integer range, unit conversion |
| Decimal string | Preserves agreed decimal digits | Decimal parser, validation, and scale |

No single choice fits every API. Choose one and **publish it stably in the contract**; switching from number to string is a **breaking change** for many clients.

## 4. Currency, Tax, and Rounding Rules Are Part of the Contract

Example order:

```json
{
  "unitPriceMinor": 1999,
  "quantity": 3,
  "currency": "USD",
  "taxRate": "0.075"
}
```

For two systems to compute the same total, price and rate alone are not enough. You must specify:

1. What unit is `unitPriceMinor`? In this example, **USD cents**, so 1999 cents = 19.99 USD.
2. `taxRate` is **0.075 as a ratio** (7.5%), not “7.5 percentage points” under another convention.
3. Is tax calculated **per unit**, **per line**, or **on the whole order**?
4. At which step does rounding occur: before or after summing totals?
5. Is the rounding rule `HALF_UP`, `HALF_EVEN`, round down, or a specific legal/industry rule?
6. For negative amounts (refunds), do symmetric rounding and tax rules change?

Two calculations can differ by several cents if rounding happens at different steps. Sender and receiver should agree on the **source of truth** for totals: recalculate from line items or trust the server's `totalMinor` field; if cross-checking is required, use **the exact documented algorithm**.

### Why Does Scale Also Matter?

The strings `"19.9"` and `"19.90"` have the same mathematical value, yet different **scales**: one fractional digit versus two fractional digits. If the contract requires exactly two decimal digits, the parser must validate scale rather than assuming every numerically equivalent string is valid.

Avoid using “always round to two decimals” as a blanket rule. For product prices, measurement quantities, interest rates, foreign exchange, or different currencies, **precision and scale** must be specified individually.

## 5. Java: Using `BigDecimal` Properly

Java provides `BigDecimal` for decimal calculations requiring controlled precision and rounding. Example:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

public class DecimalExample {
    public static void main(String[] args) {
        BigDecimal a = new BigDecimal("0.1");
        BigDecimal b = new BigDecimal("0.2");

        BigDecimal sum = a.add(b);
        System.out.println(sum.toPlainString()); // 0.3

        BigDecimal unitPrice = new BigDecimal("19.99");
        BigDecimal quantity = new BigDecimal("3");
        BigDecimal subtotal = unitPrice.multiply(quantity);
        System.out.println(subtotal.toPlainString()); // 59.97

        BigDecimal taxRate = new BigDecimal("0.075");
        BigDecimal tax = subtotal.multiply(taxRate)
            .setScale(2, RoundingMode.HALF_UP);
        System.out.println(tax.toPlainString()); // 4.50

        BigDecimal total = subtotal.add(tax);
        System.out.println(total.toPlainString()); // 64.47
    }
}
```

The result is computed under **an illustrative convention**: tax calculated on the subtotal and rounded to two decimal places using `HALF_UP`. Do not treat this as the tax rule for every country or domain.

### Common Java Mistakes

```java
// Prefer constructing decimals from String when exact representation is needed:
BigDecimal good = new BigDecimal("0.1");

// Avoid constructing directly from a double literal if exact decimal 0.1 is needed:
BigDecimal fromDouble = new BigDecimal(0.1);
System.out.println(fromDouble.toPlainString());
// Exact decimal value of the binary double closest to 0.1,
// not exact 0.1.
```

APIs like `BigDecimal.valueOf(double)` use the double's string representation and can suit certain cases, yet when receiving monetary data from a **decimal string** contract, parse the source string directly rather than routing it through `double` first.

For divisions lacking a finite decimal representation, specify rounding explicitly:

```java
BigDecimal one = BigDecimal.ONE;
BigDecimal three = new BigDecimal("3");

BigDecimal result = one.divide(
    three, 4, RoundingMode.HALF_EVEN
);
System.out.println(result.toPlainString()); // 0.3333
```

`BigDecimal.equals` compares scale too (`2.0` differs from `2.00` under `equals`), whereas `compareTo` compares numeric value:

```java
BigDecimal x = new BigDecimal("2.0");
BigDecimal y = new BigDecimal("2.00");

System.out.println(x.equals(y));         // false
System.out.println(x.compareTo(y) == 0); // true
```

### JSON and Jackson

When using Jackson, declare decimal fields on DTOs as `BigDecimal` or `String` according to the contract:

```java
import java.math.BigDecimal;

public record PaymentRequest(
    String currency,
    BigDecimal amount
) {}
```

This DTO fits if the contract uses **JSON numbers** and the mapper is configured/bound directly to `BigDecimal`. If the contract uses **JSON strings** for decimals, define the matching mapping and validation policy. Once a payload has been parsed through an intermediate layer as `double` and re-stringified, **`BigDecimal` at the final step cannot recover lost digits**.

## 6. JavaScript: Avoiding Precision Loss on the Client

An API sending large integers can alter values in JavaScript `Number`:

```javascript
const value = JSON.parse('{"id":9007199254740993}');
console.log(value.id);
// May print 9007199254740992 due to IEEE 754 rounding.

console.log(Number.isSafeInteger(value.id)); // false
```

If the ID is published as a **string**, the client preserves it intact:

```javascript
const data = JSON.parse('{"id":"9007199254740993"}');
console.log(data.id); // "9007199254740993"

const idAsBigInt = BigInt(data.id);
console.log(idAsBigInt > BigInt(Number.MAX_SAFE_INTEGER)); // true
```

**`BigInt` cannot be directly serialized by `JSON.stringify`** without a custom conversion:

```javascript
const id = 9007199254740993n;

// JSON.stringify({ id }); // TypeError on unconverted BigInt.
const json = JSON.stringify({ id: id.toString() });
console.log(json); // '{"id":"9007199254740993"}'
```

### Example: Converting a USD Decimal String to Cents Using BigInt

This is an example **fixed to two decimal places** under one sample contract, not applicable to every currency:

```javascript
function usdToCents(decimal) {
  const match = /^(0|[1-9]\d*)(?:\.(\d{1,2}))?$/.exec(decimal);
  if (!match) {
    throw new Error("Invalid currency format");
  }

  const whole = BigInt(match[1]);
  const fraction = (match[2] ?? "").padEnd(2, "0");
  return whole * 100n + BigInt(fraction);
}

console.log(usdToCents("19.99").toString()); // "1999"
console.log(usdToCents("19.9").toString());  // "1990"
console.log(usdToCents("0").toString());     // "0"
```

This function rejects negatives, commas, exponents, and more than two decimal digits **by design of the sample contract**. When refunds or multiple currencies are needed, expand the rules to match business requirements; never silently truncate excess digits.

## 7. Units of Measurement and Range Limits

Numbers do not just have precision issues; **units** also easily corrupt data. For example:

```json
{
  "distanceMeters": 1500,
  "durationMs": 2500,
  "temperatureCelsius": "36.5"
}
```

If the server sends `durationMs: 2500` yet the client treats it as **seconds** instead of **milliseconds**, the result is off by a factor of a thousand. Similarly, `temperatureCelsius` cannot magically become Fahrenheit simply because both are JSON numbers/strings.

The contract should state clearly:

| Field | Sample unit and convention |
|---|---|
| `amountMinor` | Smallest currency unit for the declared currency |
| `weightGrams` | Grams, appropriate non-negative numeric range |
| `durationMs` | Milliseconds, not seconds |
| `timestampEpochMs` | Milliseconds since Unix epoch |
| `interestRate` | Ratio `0`–`1` or percentage `0`–`100`, stated explicitly |
| `temperatureCelsius` | Degrees Celsius; separate unit conversion rules |

Check **minimum/maximum bounds, precision, and overflow** in every language. When passing numeric types from Java `long` to JavaScript `Number`, evaluate the safe integer range, not just `long` bounds.

## 8. Four Time Concepts: Date, Local Time, Offset, and Time Zone

A data contract must distinguish at least these concepts:

| Concept | Example | Meaning |
|---|---|---|
| **Calendar date** | `2026-12-01` | December 1, 2026, not tied to an absolute instant |
| **Wall-clock time** | `09:30:00` | Time of day, without date or time zone |
| **Instant** | `2026-11-29T09:00:00Z` | An absolute point on the timeline |
| **Offset date-time** | `2026-11-29T16:00:00+07:00` | Same absolute instant as 09:00 UTC |
| **Regional time zone** | `Asia/Ho_Chi_Minh`, `America/New_York` | Historical/future rule set determining offsets |

A conversion example:

```text
2026-11-29T09:00:00Z
          = same instant as
2026-11-29T16:00:00+07:00
```

Here `Z` indicates UTC offset `+00:00`, while `+07:00` indicates local time **7 hours ahead of UTC**. Two different literal strings represent the exact same instant.

### An Offset Is Not a Time Zone

`+07:00` is a **specific offset** from UTC. `Asia/Ho_Chi_Minh` is a **time zone region ID** in the IANA database; regional rules can change over history or policy updates.

Nor is `-05:00` synonymous with `America/New_York`: New York uses `-05:00` in some periods and `-04:00` in others due to daylight saving time (DST). Storing only the current offset is **not enough** to determine the offset of a recurring appointment in future months.

### “Local Time” May Not Uniquely Identify an Instant

The string:

```text
2026-11-29T16:00:00
```

contains a date and time but **no offset or time zone**. It does not identify a unique global instant. If a server in Vietnam and a client in the US interpret it using their own machine time zones, the two sides can resolve it to different instants.

For timestamps of logs, past events, order creation times, or token expirations, exchange **UTC instants or timestamps with explicit offsets**.

## 9. ISO 8601 and RFC 3339 in JSON APIs

JSON has no native date/time type: dates and times are usually transmitted as **JSON strings**. APIs should mandate a specific syntax, commonly an ISO 8601 profile like **RFC 3339** for timestamps.

Example:

```json
{
  "createdAt": "2026-11-29T09:00:00Z",
  "updatedAt": "2026-11-29T16:00:00+07:00",
  "bookingDate": "2026-12-01"
}
```

- `createdAt` and `updatedAt` above represent the same instant.
- `bookingDate` is a **calendar date**; it is not a timestamp. Turning it into “UTC midnight” without a business rule can shift the date in certain time zones.
- `T` separates date and time, `Z` denotes UTC, and `+07:00` is the offset.
- If fractional seconds are needed, `2026-11-29T09:00:00.123Z` can be used for **milliseconds** (3 digits) or another contract-specified precision.

### Strings to Avoid When Representing Instants

| String | Issue |
|---|---|
| `2026-11-29 16:00:00` | No offset, ambiguous time zone; does not follow RFC 3339 date-time with `T` |
| `29/11/2026 16:00` | Depends on day/month reading order and locale |
| `2026-11-29T16:00:00` | Local datetime, no unique instant |
| `2026-11-29T16:00:00+07:00` | Identifies an instant; does not state the IANA rule region |
| `2026-11-29T09:00:00Z` | Unambiguous UTC instant |

**RFC 3339 specifies more syntax details than the common examples**, including offset formatting, fractional seconds, and leap seconds. For interoperability, use standard time parsers and publish the accepted profile rather than slicing strings by index or validating with a naive regex.

### Avoid Mixing Locale with Timestamps

The string `01/02/2026` can be read as **February 1** or **January 2**. Locale should govern only **display formatting** for end users, while wire data should use unambiguous syntax such as `2026-02-01` for calendar dates.

## 10. IANA Time Zones and Daylight Saving Time: Gaps and Overlaps

Where DST applies, some wall-clock times **do not exist** or **occur twice**.

Example for `America/New_York` in 2026:

- **On March 8, 2026**, clocks jump from around `01:59:59` to `03:00:00`. Local datetime `2026-03-08T02:30:00` **does not exist** in this zone.
- **On November 1, 2026**, clocks fall back from around `01:59:59` to `01:00:00`. Local datetime `2026-11-01T01:30:00` occurs **twice**, with two different offsets.

An appointment stating “1:30 AM on Nov 1 in New York” **is not enough to uniquely identify an instant**. The contract must specify how to handle overlapped hours: pick the earlier or later occurrence, require an explicit offset, or reject ambiguous values.

Conversely, if a client sends a **UTC instant**, the server can display local time in a chosen time zone. Yet for **recurring schedules** like “9:00 AM every Monday in New York,” storing a fixed offset `-05:00` breaks when DST shifts; you must store **local time + time zone ID + DST handling rules**.

### Choosing Data Types by Business Need

| Need | How to model it |
|---|---|
| When a payment occurred | Instant/UTC timestamp |
| Birth date, calendar due date | LocalDate/calendar date |
| Opening hour “09:00” at a venue | LocalTime + ZoneId (and date/rules) |
| One-time local appointment | Local datetime + ZoneId + gap/overlap policy, or a concrete instant |
| Recurring event “every Monday at 09:00” | Schedule rule + ZoneId; compute each occurrence's instant |
| TTL, timeout | Duration in exact time units, not calendar days |
| Adding “one month” | Calendar period per calendar rules, not hardcoded 30 days |

**A calendar day is not always 24 hours** across time zones with DST. Adding `24 hours` to an instant and adding `1 calendar day` in a time zone can yield different local wall times.

## 11. Java: Use `java.time` Instead of Ambiguous Date-Time Strings

Java provides essential types in the `java.time` package:

| Java type | When to use |
|---|---|
| `LocalDate` | Calendar date only |
| `LocalTime` | Time of day only |
| `LocalDateTime` | Local date and time, **without time zone/offset** |
| `OffsetDateTime` | Date and time with a specific offset |
| `ZonedDateTime` | Date and time with a `ZoneId` and regional rules |
| `Instant` | Absolute point on the timeline |
| `Duration` | Time span in seconds/nanoseconds |
| `Period` | Span in calendar days/months/years |

### Converting an Offset Date-Time to Instant

```java
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;

public class TimeConversionExample {
    public static void main(String[] args) {
        OffsetDateTime vietnam = OffsetDateTime.parse(
            "2026-11-29T16:00:00+07:00"
        );

        Instant instant = vietnam.toInstant();
        System.out.println(instant); // 2026-11-29T09:00:00Z

        ZonedDateTime inNewYork = instant.atZone(
            ZoneId.of("America/New_York")
        );
        System.out.println(inNewYork.toOffsetDateTime());
        // New York time per regional rules for that instant.
    }
}
```

`Instant` compares two real points in time, whereas `ZonedDateTime` formats or schedules within a region. **Do not implicitly use the server's default time zone** for API timestamps.

### Detecting Nonexistent or Overlapped Local Datetimes

```java
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.List;

public class DstExample {
    public static void main(String[] args) {
        ZoneId zone = ZoneId.of("America/New_York");

        LocalDateTime gap = LocalDateTime.parse(
            "2026-03-08T02:30:00"
        );
        List<ZoneOffset> gapOffsets =
            zone.getRules().getValidOffsets(gap);
        System.out.println(gapOffsets.size()); // 0: does not exist

        LocalDateTime overlap = LocalDateTime.parse(
            "2026-11-01T01:30:00"
        );
        List<ZoneOffset> overlapOffsets =
            zone.getRules().getValidOffsets(overlap);
        System.out.println(overlapOffsets.size()); // 2: two valid offsets
    }
}
```

With New York's 2026 time zone rules, the expected outputs are `0` and `2`. Time zone rules can be updated via the runtime's **tzdb** version; systems should keep timezone data updated and have an explicit policy if future regional rules change.

`LocalDateTime.atZone(zone)` applies Java's default gap/overlap resolution. In domains requiring scheduling precision, **do not silently accept default resolution**; check the valid offset count and decide per contract.

## 12. Epoch Timestamp Conversion: Seconds or Milliseconds?

Unix timestamps commonly count **seconds since 1970-01-01T00:00:00Z** (Unix epoch). Many APIs use **milliseconds**, so an integer alone does not specify the unit.

```java
import java.time.Instant;

public class EpochExample {
    public static void main(String[] args) {
        Instant instant = Instant.parse("2026-11-29T09:00:00Z");

        long epochSeconds = instant.getEpochSecond();
        long epochMillis = instant.toEpochMilli();

        System.out.println(epochSeconds);
        System.out.println(epochMillis);

        // Two ways to reconstruct the same instant:
        Instant a = Instant.ofEpochSecond(epochSeconds);
        Instant b = Instant.ofEpochMilli(epochMillis);
        System.out.println(a.equals(b)); // true for whole-second example
    }
}
```

Use clear names like `createdAtEpochSeconds` or `createdAtEpochMillis` instead of a vague `timestamp`. When exchanging large millisecond integers, verify numeric type bounds and how JavaScript parses/serializes them. Nanosecond or microsecond timestamps require even stricter conventions on **precision**, units, and rounding during conversion.

In JavaScript:

```javascript
const epochMs = Date.parse("2026-11-29T09:00:00Z");
console.log(new Date(epochMs).toISOString());
// "2026-11-29T09:00:00.000Z"
```

JavaScript's `Date` object stores instants with millisecond precision. If an API sends nanoseconds or requires preserving every fractional second digit, `Date` may be **unsuitable for preserving full precision**; keep the original string or use an appropriate type/library.

## 13. HTTP-Date in Headers Differs from JSON Body Timestamps

HTTP has a dedicated format for certain date/time headers, commonly called **HTTP-date** (IMF-fixdate), for example:

```http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 09:00:00 GMT
Last-Modified: Sat, 28 Nov 2026 12:00:00 GMT
Content-Type: application/json

{"createdAt":"2026-11-29T09:00:00Z"}
```

Read each component accurately:

- `Date` is metadata about when the HTTP message was originated per protocol rules.
- `Last-Modified` is representation metadata, often paired with conditional requests/caching.
- `createdAt` **in the JSON body** is an API-defined business field; it may be when a record was created, not necessarily equal to `Date` or `Last-Modified`.
- `GMT` in HTTP-date is a notation in HTTP syntax; it is not an IANA `ZoneId` for appointments.

**Do not put an RFC 3339 timestamp directly into the HTTP `Date` header** expecting every client to understand it: HTTP-Date headers have their own syntax. Conversely, do not force an API to write `"Sun, 29 Nov 2026 09:00:00 GMT"` in JSON if the contract chose RFC 3339.

### `If-Modified-Since` and Cache Granularity

Example:

```http
GET /reports/42 HTTP/1.1
Host: api.example.test
If-Modified-Since: Sat, 28 Nov 2026 12:00:00 GMT
Accept: application/json
```

The server may reply `304 Not Modified` when conditions apply and comply with HTTP rules. `304` has no response body; client/cache reuses the stored representation if valid. HTTP-date has one-second resolution, so for data changing multiple times per second, **`ETag` often validates representation versions more precisely**, depending on how the server generates validators.

Do not confuse `Last-Modified` with a business creation timestamp, nor treat `ETag` by default as a security hash or timestamp.

## 14. Content Negotiation, Locale, Time Zone, and Caching

`Accept: application/json` specifies which media type the client wants for the response; **it does not ask the server to localize numbers or switch time zones**. `Accept-Language: vi` concerns natural language preference; it is not a request to convert all instants in JSON into Vietnam time.

For example, an API may intentionally return all instants in UTC:

```http
GET /events/42 HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"startsAt":"2026-11-29T09:00:00Z"}
```

The client formats it as `16:00` in `Asia/Ho_Chi_Minh` when context calls for it. The exchanged data remains uniformly UTC, independent of the caller's machine locale.

Another API might genuinely use a request header (such as a custom time zone header) to tailor responses. If a response is **cacheable** and the same URL returns variants based on that header, the server must manage cache keys/`Vary` appropriately so a client in one time zone does not accidentally receive a cached variant for another time zone. Personal data also requires dedicated cache policies.

When transmitting numeric values for machine consumption, use the contract-defined syntax (such as a decimal dot in JSON), **never sending `"19,99"` just because of locale `vi`**, unless that string format is explicitly documented by the API. User display formatting is a separate layer.

## 15. Validation: Catching Errors Before and After Deserialization

Given the request:

```http
POST /payments HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json

{
  "amount": "19.99",
  "currency": "USD",
  "scheduledAt": "2026-11-29T09:00:00Z"
}
```

The server should validate layer by layer:

1. **HTTP:** route, method, authentication, `Content-Type`, and body size.
2. **JSON syntax:** body is a valid JSON document, untruncated and properly encoded.
3. **Schema:** `amount` and `currency` are strings; `scheduledAt` matches the agreed timestamp format; required fields are present.
4. **Decimal:** `amount` parses per contract syntax and scale; within bounds, no `NaN`/`Infinity`.
5. **Currency and units:** currency is supported; minor-unit calculations and rounding are consistent.
6. **Time:** timestamp has an explicit offset/instant; if creating a local schedule, zone ID is valid and gap/overlap follows policy.
7. **Business rules and authorization:** caller is permitted to create a payment; date-time and amount satisfy rules.
8. **Response:** return status, `Content-Type`, and payload reflecting the true outcome; never mask validation failures as success data.

A successful JSON parse can still produce `amount="-1"` or a disallowed date. Deserialization **does not replace validation**.

### Null, Missing Fields, and Zero Values

```json
{}
```

```json
{"amount":null}
```

```json
{"amount":"0.00"}
```

These three requests carry different meanings: **absent field**, **null**, and **numeric zero**. With `PATCH`, semantics depend on the media type and contract—for example, JSON Merge Patch interprets null differently from ordinary JSON. Never collapse all three cases into a single default Java value before running business logic.

## 16. HTTP Error Codes and Diagnostics

| Symptom | Possible cause | What to check |
|---|---|---|
| Total amount off by a few cents | Binary floating-point, rounding at different steps | Compare decimal/minor units, scale, rounding |
| Large ID changes after passing through JavaScript | Number exceeds safe integer range | Switch ID to string or a properly supported type |
| Instant shifted by 7 hours | Local time interpreted as UTC or vice versa | Check offset, instant, ZoneId, and default time zone |
| Appointment shifts 1 hour seasonally | Fixed offset stored instead of regional time zone | Check IANA ZoneId, DST, and schedule rules |
| Timestamp off by ~1000x | Confused epoch seconds with milliseconds | Verify field unit and conversion |
| `400 Bad Request` | Malformed JSON, invalid timestamp format, missing body | Inspect `Content-Type`, body bytes, and parse error |
| `422 Unprocessable Content` | Syntactically valid data violating API business rules | Check schema, amount/timestamp bounds, permissions |
| `415 Unsupported Media Type` | Endpoint does not support request format, e.g., form instead of JSON | Check request `Content-Type` and contract |
| `406 Not Acceptable` | Server rejects due to incompatible `Accept` | Check supported response media types |
| JSON parser reports HTML | Proxy/redirect returned login or error page | Check status, final URL, actual `Content-Type` |
| `304 Not Modified` has no JSON body | Conditional request/cache validator | Reuse cached representation per rules |
| Parser error while downloading response | Body truncated by network/timeout | Check framing, stream, Content-Length, and logs |

`400` and `422` have no rigid universal boundary across all frameworks: APIs must publish how errors are classified. An error body may use `application/problem+json`, though servers/proxies can also return `text/html`. Clients must inspect **the actual response** and status rather than calling the JSON parser blindly simply because `Accept: application/json` was sent.

If the response is `204 No Content` or `304 Not Modified`, there is no message body to deserialize. A number or timestamp in a cached representation must not be treated as a freshly generated value merely because `304` arrived.

## 17. Testing Requests with curl and Inspecting the Contract

Example creating a payment with `amount` as a decimal string and a UTC timestamp:

```bash
curl -i 'https://api.example.test/payments' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data-binary '{"amount":"19.99","currency":"USD","scheduledAt":"2026-11-29T09:00:00Z"}'
```

`--data-binary` sends the provided JSON bytes; **it does not validate** that the amount string has valid decimal syntax or that `scheduledAt` is permitted. `Content-Type` describes the request body; `Accept` states the desired response.

When debugging a live system:

1. Check the **status code** and any redirects.
2. Read the response `Content-Type`; do not assume JSON solely from `Accept`.
3. Inspect **raw JSON** and value types: `"19.99"` differs from `19.99`; `"9007199254740993"` differs from a number with the same digits.
4. Check the timestamp's offset and the time zone the program uses for display.
5. Verify rounding, units, and conversion rules using **agreed test fixtures** on both client and server.
6. Check `Date`, `Last-Modified`, and `ETag` separately if investigating caching; they serve a different purpose from business time fields.
7. If the body is missing or malformed, inspect transport, content coding, and parser errors before concluding numbers/times were serialized wrongly.

The host `api.example.test` in this lesson is an illustrative address, not a live API to call.

## 18. Sample API Contract for Numbers and Time

Example order response:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "orderId": "9007199254740993",
  "currency": "USD",
  "amountMinor": 1999,
  "createdAt": "2026-11-29T09:00:00Z",
  "deliveryDate": "2026-12-01",
  "storeTimeZone": "Asia/Ho_Chi_Minh"
}
```

The contract should state:

| Field | Wire type | Mandatory rules |
|---|---|---|
| `orderId` | JSON string | Identifier; do not parse as floating-point |
| `currency` | JSON string | Currency code supported by the API |
| `amountMinor` | JSON integer | Currency minor unit, bounded range |
| `createdAt` | RFC 3339 date-time string | UTC instant, `Z`; second precision in example |
| `deliveryDate` | ISO calendar-date string | Calendar date; do not auto-convert to UTC midnight |
| `storeTimeZone` | JSON string | IANA zone ID; used when applying local-time rules |

If a client needs to display `$19.99` or Vietnam time `16:00`, it can format per locale/ZoneId **at the UI layer**, keeping wire values untouched for calculations and reconciliation.

Do not infer that because `storeTimeZone` is `Asia/Ho_Chi_Minh`, `createdAt` has already been converted to local time. `createdAt` remains a UTC instant, while `storeTimeZone` describes the store's regional context per contract.

### Managing Contract Changes

The following changes can affect older clients:

- Switching `amountMinor` to `amount` without stating the unit.
- Switching `"19.99"` to JSON number `19.99`.
- Switching a `Z` timestamp to a local datetime without offset.
- Switching from epoch seconds to epoch milliseconds while keeping the same field name.
- Increasing precision from milliseconds to nanoseconds when clients only store milliseconds.
- Switching a regional time zone to a current offset, breaking scheduling across DST transitions.

Version or coordinate changes per API compatibility rules; never rely on “it's still JSON so it'll be fine.”

## 19. Self-Check Scenarios

**Question 1.** Two clients receive `{"amount":0.1}`. One uses Java `BigDecimal`, the other uses JavaScript `Number`. Are they guaranteed to compute all decimal arithmetic identically?

**Answer:** No. Identical JSON syntax does not guarantee identical in-program numeric types or precision. For money, agree on decimals or minor units and rounding.

**Question 2.** Why is sending ID `9007199254740993` as a JSON number risky when the client is JavaScript?

**Answer:** The value exceeds `Number.MAX_SAFE_INTEGER`, so it can be rounded. A JSON string preserving exact digits is the appropriate contract choice for large IDs.

**Question 3.** Does `{"amountMinor":1999,"currency":"USD"}` mean 1999 USD?

**Answer:** No, if the contract defines `amountMinor` as USD cents. The value is 19.99 USD. Units must be documented explicitly in the API specification.

**Question 4.** Are `2026-11-29T09:00:00Z` and `2026-11-29T16:00:00+07:00` equal?

**Answer:** Yes, as an **instant**. They represent the same point in time, though their strings and local hours differ.

**Question 5.** Does `2026-11-29T16:00:00` identify a global instant?

**Answer:** Not yet. It lacks an offset/zone; additional information is required to map a local datetime to an instant.

**Question 6.** Can a recurring appointment at 09:00 in New York store only a `-05:00` offset?

**Answer:** Not safely across seasons, because New York changes offsets due to DST. A `ZoneId` and calendar rules are required.

**Question 7.** Is Java's `new BigDecimal(0.1)` identical to `new BigDecimal("0.1")`?

**Answer:** No. The first takes an approximated binary floating-point value; the second parses the exact intended decimal string.

**Question 8.** Must `Date: Sun, 29 Nov 2026 09:00:00 GMT` equal JSON `createdAt`?

**Answer:** No. `Date` is HTTP metadata; `createdAt` is an API-defined business field.

**Question 9.** Why distinguish epoch seconds from epoch milliseconds?

**Answer:** The same integer would be interpreted as two vastly different instants; field names/contracts must state the unit explicitly.

**Question 10.** An API returns `304 Not Modified`. Can a new timestamp be read from the `304` body?

**Answer:** No. `304` has no response body. Client/cache handles validators and stored representations per HTTP caching rules.

## Key Takeaways

- **HTTP sends bytes and JSON has number/string syntax**; precision, units, scale, and rounding belong to **the contract between systems**.
- When exact money is required, consider **integer minor units** or **decimal strings/`BigDecimal`**. Check JavaScript's `Number.MAX_SAFE_INTEGER` range for large integers.
- **Instant, local date, local datetime, offset, and IANA time zone are distinct concepts.** Event timestamps should carry explicit UTC/offset; local schedules and recurrences require `ZoneId` and DST rules.
- **HTTP-Date** in `Date`/`Last-Modified` differs from **JSON timestamps**. Cache validators do not replace business time fields.
- When encountering rounding discrepancies or time shifts, inspect **actual representation, parser, units, precision, time zone, DST, HTTP status, and transport** layer by layer; never patch only display formatting.

### References

- [RFC 8259 — The JavaScript Object Notation (JSON) Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259.html)
- [RFC 3339 — Date and Time on the Internet: Timestamps](https://www.rfc-editor.org/rfc/rfc3339.html)
- [RFC 9110 — HTTP Semantics: Date, Last-Modified, Content-Type, and status](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 9111 — HTTP Caching: validators and conditional requests](https://www.rfc-editor.org/rfc/rfc9111.html)
- [IANA Time Zone Database](https://www.iana.org/time-zones)
- [Java SE — BigDecimal](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/math/BigDecimal.html)
- [Java SE — java.time](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/package-summary.html)
- [MDN — Number.MAX_SAFE_INTEGER](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Number/MAX_SAFE_INTEGER)
- [MDN — Date](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Date)
