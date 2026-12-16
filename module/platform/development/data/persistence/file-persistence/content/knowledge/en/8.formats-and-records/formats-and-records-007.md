# Preserving Decimals, Dates/Times, and Long Identifiers

A record stored in a file can look completely valid yet still alter data meaning when written, read, or exchanged across systems. Monetary amounts can drift from binary floating-point rounding; timestamps can shift hours when timezones are dropped; long identifiers can be rounded when passing through JSON parsers backed by IEEE 754 numbers.

For durable storage, a Java application must specify the representation for each value category, define precision and units, and verify that serialization and parsing preserve semantics. This lesson focuses on three error-prone categories: decimals, dates/times, and long identifiers.

## 1. Why Data Representation Matters

An in-memory Java object has concrete types and arithmetic rules. When writing that object to JSON, CSV, or a binary format, the application converts each field into a storable representation. On read, the program interprets that representation back into Java types.

~~~mermaid
flowchart LR
    A["Java Object"] --> B["Serialize"]
    B --> C["Bytes in File"]
    C --> D["Parse / Decode"]
    D --> E["New Java Object"]
    E --> F["Verify Value & Semantics"]
~~~

A valid round-trip must preserve the properties required by the domain:

- Decimal values do not change due to unintended rounding.
- Significant decimal places are preserved when required by the data contract.
- Timestamps represent the same instant on the timeline.
- Timezone offsets or zone IDs are preserved when local context matters.
- Identifiers preserve every character, including leading zeros.
- Large numbers do not overflow or lose precision.

No single Java type fits every field. Choose types based on domain semantics, not just visual appearance.

## 2. Preserving Decimals with BigDecimal

### Why Not Use `double` for Money?

The **float** and **double** types use IEEE 754 binary floating-point representation. Many finite decimal fractions have no exact finite binary representation. As a result, arithmetic can introduce small errors:

~~~java
double total = 0.1 + 0.2;
System.out.println(total); // often prints 0.30000000000000004
~~~

Such error may be acceptable in scientific calculations with tolerances, but it is dangerous when exact values must match—such as money, balances, taxes, rates, or measurements defined to fixed decimal places.

Java provides **BigDecimal** to represent decimal numbers with arbitrary precision and explicit rounding rules. BigDecimal stores an unscaled integer value and a scale: conceptually, the value equals `unscaledValue * 10^(-scale)`. For example, `123.45` has unscaled value `12345` and scale `2`.

### Constructing BigDecimal Properly

Prefer constructing from a decimal string or an exact integer:

~~~java
import java.math.BigDecimal;

BigDecimal price = new BigDecimal("19.95");
BigDecimal taxRate = new BigDecimal("0.10");

BigDecimal total = price.multiply(BigDecimal.ONE.add(taxRate));

System.out.println(total); // 21.9450
~~~

Avoid calling the **double** constructor directly:

~~~java
BigDecimal unsafe = new BigDecimal(0.1);
BigDecimal safe = new BigDecimal("0.1");
BigDecimal alsoSafe = BigDecimal.valueOf(0.1);
~~~

- **new BigDecimal("0.1")** creates the exact decimal value described by the string.
- **BigDecimal.valueOf(0.1)** uses the canonical decimal string representation of the double value; usually preferable to the direct double constructor.
- **new BigDecimal(0.1)** preserves the exact binary approximation of the double, producing unexpected extra digits.

When reading from files, parse the original string directly into BigDecimal instead of converting through `double` first.

### Addition, Subtraction, Multiplication, and Division

BigDecimal addition, subtraction, and multiplication do not round automatically. Division can yield non-terminating decimals (such as 1 divided by 3), so scale and **RoundingMode** must be specified:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal amount = new BigDecimal("10.00");
BigDecimal divisor = new BigDecimal("3");

BigDecimal share = amount.divide(
    divisor,
    2,
    RoundingMode.HALF_UP
);

System.out.println(share); // 3.33
~~~

Common rounding modes:

| RoundingMode | General Meaning |
|---|---|
| **UP** | Round away from zero if digits are discarded |
| **DOWN** | Truncate remainder toward zero |
| **CEILING** | Round toward positive infinity |
| **FLOOR** | Round toward negative infinity |
| **HALF_UP** | Ties round away from zero |
| **HALF_DOWN** | Ties round toward zero |
| **HALF_EVEN** | Ties round toward the nearest even last digit |
| **UNNECESSARY** | Throw an error if rounding is required |

Do not pick a rounding mode merely out of habit. The rule must come from the business contract or applicable accounting, tax, and measurement standards.

### Scale and Precision Are Distinct Concepts

- **Scale** is the number of digits to the right of the decimal point.
- **Precision** is the total number of significant digits in the unscaled value.

Example:

~~~java
BigDecimal a = new BigDecimal("123.4500");

System.out.println(a.scale());     // 4
System.out.println(a.precision()); // 7
~~~

Scale can carry business meaning. `123.4500` has the same numerical value as `123.45`, yet indicates the source system supplied four decimal places of precision.

**equals** compares both value and scale, whereas **compareTo** compares numerical value only:

~~~java
BigDecimal first = new BigDecimal("1.0");
BigDecimal second = new BigDecimal("1.00");

System.out.println(first.equals(second));         // false
System.out.println(first.compareTo(second) == 0); // true
~~~

If the domain cares only about numerical value, compare with **compareTo**. If scale is part of the data contract, check and preserve scale intentionally.

### Do Not Lose Scale When Formatting

**toString()** may emit scientific notation for certain values. When a file format needs standard decimal notation, use **toPlainString()**:

~~~java
BigDecimal amount = new BigDecimal("12345678901234567890.2300");

String stored = amount.toPlainString();
BigDecimal restored = new BigDecimal(stored);

System.out.println(stored); // 12345678901234567890.2300
System.out.println(restored.scale()); // 4
~~~

Avoid calling **stripTrailingZeros()** if trailing zeros are significant in the data contract. That method can alter scale and representation.

## 3. Choosing How to Store Decimals in Files

Two approaches are common in text formats.

### Storing as a JSON Number

~~~json
{
  "amount": 1250.30,
  "taxRate": 0.08
}
~~~

This is idiomatic JSON. However, read precision depends on the library and numeric type chosen by the consumer. If a parser reads all numbers as `double`, fractional digits or huge numbers can lose precision. Configure the parser to read into BigDecimal or an exact decimal type.

### Storing as a JSON String

~~~json
{
  "amount": "1250.30",
  "taxRate": "0.0800"
}
~~~

This makes clear the application needs exact decimal digits and preserves scale. Consumers must know the field is decimal and parse it as BigDecimal. Never silently switch schema between number in one version and string in another.

| Storage Choice | Advantage | What Must Be Specified |
|---|---|---|
| JSON number | Idiomatic for JSON tools and readable as numbers | Parser must preserve precision; agree on scale and rounding |
| JSON string | Preserves exact digits and scale | Schema must declare string as decimal; consumer must parse properly |

If using JSON numbers, verify that the JSON library can deserialize decimals directly to BigDecimal. When exchanging across multiple languages or preserving literal scale, decimal strings are often easier to control.

### Java Code for Parsing and Formatting Numbers

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

static BigDecimal parseAmount(String text) {
    if (text == null || text.isBlank()) {
        throw new IllegalArgumentException("Missing amount value");
    }

    return new BigDecimal(text);
}

static String formatAmount(BigDecimal amount) {
    return amount.toPlainString();
}

static BigDecimal amountForCurrency(
        BigDecimal amount,
        int fractionDigits) {
    return amount.setScale(fractionDigits, RoundingMode.UNNECESSARY);
}
~~~

**RoundingMode.UNNECESSARY** fails if non-zero digits would be dropped to achieve the requested scale; trailing zeros can be removed without changing value. If rounding is permitted, substitute the contracted rounding mode at the proper business step.

For currency, always store the currency code such as **USD**, **EUR**, or **VND**. The number `100.00` alone does not state its unit. Fractional digits depend on currency and business rules; never assume all currencies use two decimal places.

### When to Store Integers in Minor Units

Another option for money is storing an integer in minor units, e.g., cents for USD:

~~~json
{
  "amountMinor": 125030,
  "currency": "USD"
}
~~~

With a two-decimal currency, `125030` cents equals `1250.30` USD. This simplifies integer addition/subtraction and avoids floating-point error. However, the application must track scale per currency, handle currencies with differing minor units, and check for integer overflow. Use **Math.addExact** or **Math.multiplyExact** to detect overflow:

~~~java
long nextBalance = Math.addExact(currentBalance, delta);
~~~

If values exceed `long`, use BigInteger or BigDecimal depending on data semantics.

## 4. Preserving Dates and Times with `java.time`

Date/time is more than a sequence of digits. Clarify whether a field represents a calendar date, local wall-clock time, an absolute instant, or a time bound to a time zone.

Java provides a modern API in **java.time**:

| Type | Meaning | When to Use |
|---|---|---|
| **LocalDate** | Calendar date without time or zone | Birthdays, invoice dates, holidays |
| **LocalTime** | Time of day without date or zone | Opening hours, local appointment times |
| **LocalDateTime** | Local date and time without offset or zone | Wall-clock time when zone context is tracked separately |
| **Instant** | An exact point on the UTC timeline | Record creation, transactions, event timestamps |
| **OffsetDateTime** | Date/time with a concrete UTC offset | Data preserving the offset supplied by a source |
| **ZonedDateTime** | Date/time with a zone ID and its rules | Appointments or schedules tied to a zone like `Asia/Ho_Chi_Minh` |

Never use **LocalDateTime** to represent a global instant without storing timezone information. The same `LocalDateTime` corresponds to different instants in different time zones.

### Storing Absolute Instants with `Instant`

For event timestamps, **Instant** is usually the right choice. It represents seconds and nanoseconds since the UTC epoch. It serializes cleanly as an ISO-8601 string:

~~~java
import java.time.Instant;

Instant occurredAt = Instant.parse("2026-12-09T03:05:00Z");
String stored = occurredAt.toString();

Instant restored = Instant.parse(stored);

System.out.println(stored); // 2026-12-09T03:05:00Z
System.out.println(occurredAt.equals(restored)); // true
~~~

Corresponding JSON:

~~~json
{
  "occurredAt": "2026-12-09T03:05:00Z"
}
~~~

The **Z** suffix denotes UTC. Explicit ISO-8601 offsets let consumers interpret the instant without guessing the server's timezone.

### Offsets and Time Zones Are Not Identical

An offset like **+07:00** gives only the difference from UTC at that moment. A time zone like **Asia/Ho_Chi_Minh** also carries local rules maintained by the timezone database.

~~~java
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;

OffsetDateTime supplied =
    OffsetDateTime.parse("2026-12-09T10:05:00+07:00");

ZonedDateTime local =
    supplied.atZoneSameInstant(ZoneId.of("Asia/Ho_Chi_Minh"));

System.out.println(supplied.toInstant().equals(local.toInstant())); // true
~~~

An offset suffices to pin down the instant at that time, but does not identify the zone name or historical rules. If the domain needs to reconstruct local wall-clock time by zone, store both `Instant` and `ZoneId`.

Example event record:

~~~json
{
  "occurredAt": "2026-12-09T03:05:00Z",
  "eventZone": "Asia/Ho_Chi_Minh"
}
~~~

`occurredAt` is the absolute instant; `eventZone` preserves local context. Never store bare strings like **2026-12-09 10:05:00** without an accompanying zone contract.

### When to Use `LocalDate` and `LocalDateTime`

An invoice date can be a calendar date rather than midnight UTC:

~~~java
import java.time.LocalDate;
import java.time.LocalDateTime;

LocalDate invoiceDate = LocalDate.parse("2026-12-09");
LocalDateTime appointment =
    LocalDateTime.parse("2026-12-09T10:30:00");
~~~

Stored representation:

~~~json
{
  "invoiceDate": "2026-12-09",
  "appointmentLocal": "2026-12-09T10:30:00",
  "appointmentZone": "Asia/Ho_Chi_Minh"
}
~~~

When converting an appointment to an instant, combine `LocalDateTime` with `ZoneId` under an explicit policy. Never call **ZoneId.systemDefault()** everywhere as if it were source data; a server may run in a different timezone from the event's location.

## 5. Daylight Saving Time and Non-Existent or Ambiguous Local Times

Some time zones observe Daylight Saving Time (DST). When clocks spring forward, a local hour gap does not exist. When clocks fall back, a local hour repeats twice.

Consequently, combining a `LocalDateTime` with a `ZoneId` sometimes requires a policy to select the right offset. Java provides an API to inspect valid offsets:

~~~java
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.List;

LocalDateTime localTime = LocalDateTime.parse("2026-10-25T02:30:00");
ZoneId zone = ZoneId.of("Europe/Paris");

List<ZoneOffset> validOffsets = zone.getRules().getValidOffsets(localTime);

if (validOffsets.isEmpty()) {
    throw new IllegalArgumentException("Local time does not exist");
}

if (validOffsets.size() > 1) {
    // Two valid offsets exist: domain rules must explicitly pick one.
}
~~~

This example uses a DST-observing zone to illustrate the general rule; not all regions use DST. For appointments, recurring schedules, or legal deadlines, explicitly define how gaps or overlaps are resolved. Never let an offset be chosen implicitly without documenting the policy.

## 6. Choosing Time Precision and Epoch Units

A Java **Instant** has nanosecond resolution. However, storage formats or downstream consumers may support only milliseconds or seconds. If lowering precision, do so intentionally:

~~~java
import java.time.Instant;
import java.time.temporal.ChronoUnit;

Instant precise = Instant.parse("2026-12-09T03:05:00.123456789Z");
Instant milliseconds = precise.truncatedTo(ChronoUnit.MILLIS);

System.out.println(precise);       // .123456789
System.out.println(milliseconds); // .123Z
~~~

**truncatedTo** drops sub-unit precision. If rounding is required rather than truncation, implement an explicit rounding rule and test boundary cases.

When storing epoch timestamps, always state the unit:

| Form | Meaning |
|---|---|
| Epoch seconds | Seconds since `1970-01-01T00:00:00Z` |
| Epoch milliseconds | Milliseconds since epoch |
| Epoch microseconds | Microseconds since epoch |
| Epoch nanoseconds | Nanoseconds since epoch |

Never name a field generically like **timestamp** and leave consumers to guess the unit. Use explicit names like **createdAtEpochMillis** or store ISO-8601 strings.

~~~java
import java.time.Instant;

Instant now = Instant.now();

long epochMillis = now.toEpochMilli();
Instant restored = Instant.ofEpochMilli(epochMillis);
~~~

Epoch milliseconds preserve precision only to the millisecond; discarded nanoseconds cannot be recovered.

Be cautious storing epoch nanoseconds in a **long**: nanoseconds since epoch overflow a 64-bit signed `long` after a finite span of roughly a few hundred years. If a wider time span and high precision are needed, store epoch seconds and nano adjustments separately, or use ISO-8601 strings.

## 7. Preserving Long Identifiers

An identifier identifies an entity—such as customer code, transaction ID, internal account number, event ID, or external system ID. An identifier may look numeric without being a quantity meant for addition, subtraction, or numeric comparison.

### Limits of `long`

Java **long** is a 64-bit signed integer ranging from **-9,223,372,036,854,775,808** to **9,223,372,036,854,775,807**. If an ID is a true integer within that range, it can be stored as `long`. However, when exchanging JSON with JavaScript, another problem arises: standard JavaScript **Number** uses IEEE 754 double and represents integers exactly only between **-9,007,199,254,740,991** and **9,007,199,254,740,991**.

Larger values can be rounded. For instance, a 64-bit ID can turn into a different number when a consumer parses it into a JavaScript Number.

### Storing Long IDs as Strings

For cross-language JSON interchange, a common safe practice is storing long IDs as strings:

~~~json
{
  "recordId": "9223372036854775807",
  "customerCode": "00004217"
}
~~~

This preserves all digits as well as leading zeros. Consumers will not automatically coerce identifiers into floating-point numbers.

In Java:

~~~java
long numericId = Long.parseLong("9223372036854775807");
String storedId = Long.toString(numericId);

String externalCode = "00004217";
~~~

If values exceed `long`, use **BigInteger** or keep them as `String` depending on domain semantics:

~~~java
import java.math.BigInteger;

BigInteger largerId =
    new BigInteger("123456789012345678901234567890");
~~~

If codes come from external systems and may contain letters, hyphens, or leading zeros, keep them as `String` end to end. Never parse and reformat them as numbers, as doing so strips identifying information.

### Identifiers Are Not Measurements

Do not perform arithmetic or rounding on an ID just because it consists of digits. For instance, **000123** and **123** may be two distinct codes in a domain. Treat identifiers as opaque values: compare according to the issuing system's rules rather than arithmetic equivalence unless the contract explicitly states otherwise.

For UUIDs, store in canonical string form or 16-byte binary form per published schema. Do not strip hyphens or alter casing if consumers depend on canonical formatting.

## 8. Example Record Preserving All Three Value Categories

A transaction record might be represented as:

~~~json
{
  "schemaVersion": 1,
  "recordId": "9223372036854775807",
  "amount": "1250.30",
  "currency": "USD",
  "occurredAt": "2026-12-09T03:05:00Z",
  "eventZone": "Asia/Ho_Chi_Minh"
}
~~~

This design specifies:

- **schemaVersion** identifies the record structure version.
- **recordId** is a string to avoid precision loss in JavaScript or other systems.
- **amount** is a decimal string preserving digits and scale; Java reads it as `BigDecimal`.
- **currency** identifies the monetary unit.
- **occurredAt** is an ISO-8601 UTC instant.
- **eventZone** records the local time zone if the domain needs to reconstruct local context.

Java code demonstrating creating and reading these fields:

~~~java
import java.math.BigDecimal;
import java.time.Instant;

record TransactionRecord(
    String recordId,
    BigDecimal amount,
    String currency,
    Instant occurredAt,
    String eventZone
) {}

String idText = "9223372036854775807";
String amountText = "1250.30";
String timestampText = "2026-12-09T03:05:00Z";

TransactionRecord record = new TransactionRecord(
    idText,
    new BigDecimal(amountText),
    "USD",
    Instant.parse(timestampText),
    "Asia/Ho_Chi_Minh"
);

String amountForStorage = record.amount().toPlainString();
String timeForStorage = record.occurredAt().toString();
~~~

This illustrates type conversion only. In real applications, a JSON library maps fields into the record and writes file content. Configure the library so `amount` is never routed through `double` and `recordId` is not converted to a numeric type.

## 9. Differences Across JSON, CSV, and Binary Formats

| Format | Decimals | Dates/Times | Long Identifiers |
|---|---|---|---|
| JSON | Number with exact parser, or string per schema | ISO-8601 string or epoch with explicit unit | String to avoid consumer numeric limits |
| CSV | Text field; needs schema or column convention | ISO-8601 string or epoch with explicit column name | String; guard against spreadsheet type coercion |
| Binary | Explicit decimal encoding or unscaled integer + scale | Explicit epoch unit, precision, and timezone | Explicit 64-bit long, BigInteger, or length-prefixed string |

### CSV and Spreadsheet Tools

CSV is delimiter-separated text; the format itself carries no data types. A field like **00001234567890123456** can be turned into a number by spreadsheet tools, stripping leading zeros or switching to scientific notation. A date like **03/04/2026** can be interpreted differently depending on locale.

When exchanging CSV:

- Publish column schemas, charset, delimiters, quoting rules, and time units.
- Use ISO dates like **2026-12-09** or timestamps with offsets.
- Read ID columns as text; never infer types from the first few rows.
- Validate decimals directly into `BigDecimal` from the raw string.
- If users open CSV in spreadsheets, instruct them to import ID columns as Text. CSV double quotes alone do not force every spreadsheet tool to keep text formatting.

Do not prepend single quotes to stored canonical data just to force spreadsheet text display unless the export schema explicitly specifies it. A literal single quote can become part of the data when other consumers read the CSV.

### Binary Formats

Binary formats must explicitly define field widths, byte order, scale, and version. **DataOutputStream** can write primitives—for example `writeLong` writes 8 bytes in big-endian order:

~~~java
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

Path file = Path.of("data", "record.bin");

try (DataOutputStream output =
         new DataOutputStream(Files.newOutputStream(file))) {
    output.writeInt(1); // schema version
    output.writeLong(9223372036854775807L);
}

try (DataInputStream input =
         new DataInputStream(Files.newInputStream(file))) {
    int version = input.readInt();
    long id = input.readLong();
}
~~~

If an ID exceeds `long`, `writeLong` cannot be used. Write a length-prefixed UTF-8 string or a well-defined `BigInteger` encoding. For arbitrary strings, specify byte length and charset; never assume every string-writing API emits standard UTF-8. In particular, **DataOutputStream.writeUTF** uses Modified UTF-8 with a 16-bit length prefix capped at 65,535 encoded bytes, not general-purpose UTF-8.

For `BigDecimal` in binary, one representation stores **scale** and **unscaledValue**. Define the `BigInteger` byte length and encoding, sign handling, byte order, and schema version. Otherwise, two implementations can interpret the same bytes differently.

## 10. Validating Data on Read

Data on disk can originate from older application versions, other processes, or external sources. Never assume successful parsing implies valid data.

A read validation workflow might include:

1. Verify schema version.
2. Verify required fields exist and match expected types.
3. Parse decimals into `BigDecimal` from strings or exact parsers.
4. Check scale, precision, and business bounds.
5. Parse dates/times using the contracted formatter; verify offset or `ZoneId`.
6. Validate IDs against pattern, length, and valid domain bounds.
7. Reject or quarantine invalid records; log diagnostic details without exposing sensitive data.

Example monetary validation:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

static BigDecimal validateAmount(String text, int allowedScale) {
    BigDecimal amount = new BigDecimal(text);

    if (amount.signum() < 0) {
        throw new IllegalArgumentException("Amount must not be negative");
    }

    return amount.setScale(allowedScale, RoundingMode.UNNECESSARY);
}
~~~

If negative values or variable scales are allowed, adjust rules per domain. Never reuse the exact same constraints across unrelated decimal quantities.

Example 64-bit integer ID validation:

~~~java
static long parseLongIdentifier(String text) {
    if (text == null || !text.matches("[0-9]+")) {
        throw new IllegalArgumentException("ID must be a digit string");
    }

    return Long.parseLong(text);
}
~~~

This applies only to IDs defined as non-negative numbers within `long` range. If an ID has leading zeros or is opaque, never parse it to `long`; keep it as `String` and validate under its own schema.

## 11. Round-Trip and Boundary Testing

A test that merely checks whether a file exists is insufficient. Verify that values read back match the data contract.

Cases to include:

| Category | Test Data | What to Verify |
|---|---|---|
| Decimal | **0.10**, **1.00**, **-0.01**, high-digit numbers | Value, scale, and rounding rules |
| Decimal boundary | Huge values, non-terminating division, scale overflow | No lost digits or silent rounding |
| Date/time | Instants with nanoseconds, offset timestamps | Identical instant after round-trip |
| Date/time boundary | Missing or ambiguous DST local times | Zone policy explicitly enforced |
| Identifier | **0**, leading zeros, **2^53-1**, **2^53**, `Long.MAX_VALUE` | Every digit preserved |
| Large identifier | `BigInteger` beyond `long` | No overflow or coercion to double |
| Schema | Missing fields, wrong types, unsupported version | Controlled rejection |

JUnit example for decimals, timestamps, and IDs:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.io.IOException;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Instant;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class RecordValueRoundTripTest {
    @TempDir
    Path temporaryDirectory;

    @Test
    void preservesDecimalTimestampAndLongIdentifier() throws IOException {
        String idText = "9223372036854775807";
        String amountText = "1250.30";
        String timestampText = "2026-12-09T03:05:00Z";
        Path file = temporaryDirectory.resolve("record.txt");

        String serialized = String.join("\n",
            idText,
            new BigDecimal(amountText).toPlainString(),
            Instant.parse(timestampText).toString()
        );
        Files.writeString(file, serialized, StandardCharsets.UTF_8);

        List<String> fields = Files.readAllLines(file, StandardCharsets.UTF_8);
        String restoredId = fields.get(0);
        BigDecimal restoredAmount = new BigDecimal(fields.get(1));
        Instant restoredTime = Instant.parse(fields.get(2));

        assertEquals(idText, restoredId);
        assertEquals(0, new BigDecimal(amountText).compareTo(restoredAmount));
        assertEquals(2, restoredAmount.scale());
        assertEquals(Instant.parse(timestampText), restoredTime);
    }
}
~~~

This test uses a three-line text record to exercise file write and read-back. In real formats, replace the line convention with your published JSON, CSV, or binary schema. Decimals are compared with `compareTo` alongside a separate scale check: `equals` alone couples test behavior to scale, whereas `compareTo` alone skips verifying that fractional digits were preserved.

## 12. Schema Design Rules for Long-Lived Data

A file format may be read by many application versions over many years. Document data rules explicitly rather than relying on assumptions in current code.

A schema should specify:

- Field names, data types, and required fields.
- Whether decimals are JSON numbers or strings; precision, scale, and rounding mode.
- Currency or measurement units attached to values.
- Whether dates/times are calendar dates, local date-times, or instants; charset and format.
- Whether timestamps use UTC ISO-8601 or epoch; if epoch, exact units.
- Whether original `ZoneId` must be stored or only instant.
- Whether IDs are strings, `long`, or `BigInteger`; whether leading zeros are preserved.
- Schema version and compatibility policies for adding, removing, or changing field types.

When evolving schemas, avoid changing an active field's type without a migration step. For instance, moving **recordId** from a JSON number to a JSON string may require reading both forms during a transition period before writing strictly in the canonical new form. Test every transition against legacy fixtures.

When computing checksums or signatures over record content, specify canonical serialization before hashing. Two JSON documents can share identical meaning yet differ in whitespace, field order, or number formatting. Never assume re-serializing produces identical bytes across serializers or versions.

## 13. Key Principles to Remember

- Use **BigDecimal** for exact decimals; construct from strings and specify scale and `RoundingMode`.
- Never convert decimals through `double` before saving.
- Preserve scale when significant; distinguish **equals** from **compareTo**.
- Attach units or currency to all measurements and monetary values.
- Use **Instant** for absolute moments; use `LocalDate`/`LocalDateTime` when the domain genuinely models calendar dates or local wall-clock times.
- Store offsets or `ZoneId` when local context must be reconstructed; never treat a bare `LocalDateTime` as an instant.
- Explicitly state time precision and epoch units; never force consumers to guess seconds, milliseconds, or nanoseconds.
- Use `String` for long IDs in cross-language JSON interchange, especially above JavaScript's safe integer range.
- Keep opaque IDs opaque; never strip leading zeros or apply arithmetic.
- For CSV and binary, publish schema, charset, byte order, scale, length, and version.
- Test round-trips, boundary values, legacy data, and cross-language consumers.

## Self-Check Exercises

1. Why can **new BigDecimal(0.1)** produce a different value from **new BigDecimal("0.1")**?
2. How do **BigDecimal.equals** and **compareTo** behave differently on `1.0` and `1.00`?
3. When should decimals be stored as JSON strings rather than JSON numbers?
4. Why do monetary amounts require both currency codes and scale rules?
5. What distinct information do **Instant**, **OffsetDateTime**, and **ZonedDateTime** capture?
6. Why is a bare `LocalDateTime` insufficient to identify a global point in time?
7. What precision is lost when storing epoch milliseconds compared to `Instant`?
8. Why can a `long` ID be corrupted when parsed as a JavaScript `Number`?
9. When should an ID remain a `String` rather than being parsed into `long`?
10. Does CSV guarantee an ID column stays text when opened in a spreadsheet?
11. When writing `BigDecimal` to a binary format, why must scale be stored too?
12. Which boundary values should be tested to prove round-trip fidelity?

When designing durable records, specify the semantics and precision of every field before picking a storage type. Numbers, timestamps, and digit strings can only be restored faithfully when the schema unambiguously defines how to interpret them.
