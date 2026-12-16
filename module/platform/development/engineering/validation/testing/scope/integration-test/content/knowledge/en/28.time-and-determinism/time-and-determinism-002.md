# Managing Time Zones, Locales, and Timestamp Representations

## 1. Why Can an Integration Test Pass Locally Yet Fail in CI?

An API receives a delivery schedule `2026-11-01 01:30`, persists an event to PostgreSQL, publishes a message to Kafka, and displays it to a user in New York. That exact string can represent **two different instants** because New York transitions from daylight saving time to standard time on that day. If the API does not accept a time zone or offset, it cannot know which `01:30` the user meant.

Another case: code calls `LocalDateTime.now()`, PostgreSQL uses `CURRENT_TIMESTAMP`, the JSON serializer defaults to the JVM's time zone, and CI runs in UTC. A test comparing two timestamp strings may pass on a laptop in `Asia/Ho_Chi_Minh` yet fail on a runner using `UTC`. Another test parses the monetary string `1.234,50` under the `en-US` locale and gets the wrong number.

In the **Time and Determinism** chapter of the **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** module, the goal is to learn how to design integration tests that verify real interactions across **APIs, services, databases, messaging, and external dependencies**, practicing **JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation** to build a stable test suite in CI. With time, determinism requires knowing **which component owns the clock, time zone, locale, and data types**, rather than just setting a single `UTC` property.

A proper integration test must prove the chain:

```text
Client input (timestamp + offset/zone + locale context)
    -> HTTP parser / validation
    -> application domain representation
    -> PostgreSQL transaction and JDBC/ORM mapping
    -> event JSON / Kafka producer / consumer
    -> read model / API response
    -> user-visible presentation
```

**Core message:** an absolute point in time (*instant*), wall-clock time at a location (*local date-time*), regional time rules (*timezone*), and display conventions (*locale*) are **four distinct concepts**. Tests are only trustworthy when these are kept separate across every boundary.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish `Instant`, `LocalDate`, `LocalDateTime`, `OffsetDateTime`, `ZonedDateTime`, and `Duration`.
2. Choose standards for transmitting timestamps across REST, JSON, Kafka, and PostgreSQL without losing meaning.
3. Identify the distinct roles of `ZoneId`, UTC offset, DST, and the IANA time zone database.
4. Test **non-existent** hours (DST gap), **repeated** hours (DST overlap), day/month boundaries, and recurring schedules.
5. Distinguish `Locale` (language/formatting) from `ZoneId` (time zone rules).
6. Design APIs that accept valid timestamps, reject ambiguous inputs, and do not guess the server's time zone.
7. Verify PostgreSQL `TIMESTAMP WITH TIME ZONE` and `TIMESTAMP WITHOUT TIME ZONE` via real JDBC.
8. Use an injected `Clock`, `Clock.fixed`, and JUnit to test time independently of the host machine.
9. Verify Jackson JSON, date filtering, user time zones, Kafka event-time, and timestamp precision.
10. Configure CI with fixed time zones/locales or run a time zone matrix to expose hidden defaults.

## 2. Four Concepts That Must Be Separated

| Concept | Example | Question Answered |
|---|---|---|
| **Instant** | `2026-11-01T05:30:00Z` | At what absolute point on the timeline did the event happen? |
| **Local date-time** | `2026-11-01 01:30` | What numbers does a clock at a location show, **without** a place or offset attached? |
| **UTC offset** | `-04:00`, `+07:00` | By how much does local time differ from UTC **at a given instant**? |
| **Time zone (ZoneId)** | `America/New_York`, `Asia/Ho_Chi_Minh` | Under historical/future rules, what is the offset at that instant? |
| **Locale** | `vi-VN`, `en-US`, `de-DE` | How should date strings, month names, numbers, and language be displayed/parsed? |

Example: the same instant `2026-11-01T05:30:00Z` is represented as:

```text
UTC instant:       2026-11-01T05:30:00Z
New York:          2026-11-01 01:30 at -04:00
Ho Chi Minh City:  2026-11-01 12:30 at +07:00
```

All three representations describe **one** point in time, not three events.

### 2.1. An Offset Is Not a Time Zone

`-04:00` is just a fixed offset. `America/New_York` is a rule set that switches between `-05:00` and `-04:00` depending on the date, and has changed historically. You should not store `-05:00` to represent "an entire New York work schedule" because other dates have a different offset.

`Asia/Ho_Chi_Minh` currently uses `+07:00` without seasonal changes, yet you should still store the IANA zone name when the requirement is "a daily schedule in this city", because an offset does not carry the full identity and rules of the region.

### 2.2. Locale Does Not Mean Time Zone

The locale `vi-VN` does not guarantee the user is in Vietnam; a Vietnamese-speaking user could be in New York. `en-US` does not mean `America/New_York`. A customer might have:

```text
display locale = vi-VN
preferred zone = America/Los_Angeles
business currency = USD
```

These three attributes are independent and must be tested separately if the product supports them.

## 3. Choosing `java.time` Types Based on Data Semantics

| Type | Information Carried | Appropriate Use Cases | Risk When Misused |
|---|---|---|---|
| `Instant` | Absolute point on the timeline | `createdAt`, `processedAt`, audit, event occurrence | Does not describe user-facing display time by itself |
| `OffsetDateTime` | Local datetime + offset at that instant | API timestamps requiring an offset | Cannot capture full future zone rules |
| `ZonedDateTime` | Local datetime + IANA ZoneId + resolved offset | Regional schedules, displaying in a specific zone | Depends on tzdb rules when converting instants |
| `LocalDateTime` | Date + time, **no offset/zone** | Calendar input before resolution; SQL local TIMESTAMP | Ambiguous around DST; should not represent event occurrence |
| `LocalDate` | Calendar date | Date of birth, business date, booking date | Not an instant; depends on zone for day ranges |
| `LocalTime` | Time of day | Opening hours / daily schedule | May not exist or may repeat on DST days |
| `Duration` | Exact span in seconds/nanos | Timeouts, TTL, elapsed time | 24 hours does not always equal one local calendar day |
| `Period` | Calendar span in years/months/days | Monthly renewals, calendar dates | Does not correspond to a fixed number of seconds |
| `ZoneId` | Time zone rule set | Regional schedules, converting instants for display | tzdb can be updated |
| `ZoneOffset` | Fixed offset | Timestamps like `+07:00` | Not a full time zone definition |
| `Clock` | Time source + zone | Injected for deterministic tests | Does not alter DB, broker, or external provider clocks |

### Explicit Conversion Example

```java
import java.time.*;

Instant occurred = Instant.parse("2026-11-01T05:30:00Z");
ZoneId newYork = ZoneId.of("America/New_York");
ZoneId hcm = ZoneId.of("Asia/Ho_Chi_Minh");

ZonedDateTime nyTime = occurred.atZone(newYork);
ZonedDateTime hcmTime = occurred.atZone(hcm);

System.out.println(nyTime);
// 2026-11-01T01:30-04:00[America/New_York]

System.out.println(hcmTime);
// 2026-11-01T12:30+07:00[Asia/Ho_Chi_Minh]

assert occurred.equals(nyTime.toInstant());
assert occurred.equals(hcmTime.toInstant());
```

Java `assert` lines only run if JVM assertions (`-ea`) are enabled; real JUnit tests should use AssertJ/JUnit assertions. The example merely illustrates the conversion.

## 4. Timestamps on the Wire: Include Offset or UTC Explicitly

### 4.1. Representations to Distinguish

```text
2026-06-01T09:30:00Z               # explicit UTC
2026-06-01T16:30:00+07:00          # explicit offset; same instant
2026-06-01T09:30:00                 # NO zone/offset
2026-06-01 09:30:00                 # not the standard RFC3339 profile
2026-06-01                        # date only
1780306200                        # epoch number: which unit? seconds or millis?
```

For API event timestamps representing **an instant**, a clean contract typically selects ISO 8601/RFC 3339 with an offset, preferring UTC `Z` for simplicity. Example:

```json
{
  "orderId": "f6b39be8-0e7a-4fa2-a2a1-a21da7a0c8bd",
  "createdAt": "2026-06-01T09:30:00Z"
}
```

If an API accepts non-UTC offsets, the server must normalize to `Instant`:

```java
Instant a = OffsetDateTime
    .parse("2026-06-01T09:30:00Z")
    .toInstant();

Instant b = OffsetDateTime
    .parse("2026-06-01T16:30:00+07:00")
    .toInstant();

assert a.equals(b);
```

**Do not** call `LocalDateTime.parse("...")` and attach `ZoneId.systemDefault()` to "guess" a client's timestamp. That makes behavior depend on the server/JVM/CI rather than user intent.

### 4.2. Formats That Lose Information

| Form | What Is Lost | Solution |
|---|---|---|
| `2026-06-01T16:30:00` | Unknown region/offset | Require `zoneId` + resolution policy, or require an offset |
| `06/01/2026` | Day/month ambiguity across locales | Standardize on `yyyy-MM-dd` on the wire |
| `01/06/26 16:30` | Ambiguous year, format, and zone | Never use as a machine-to-machine timestamp |
| Unitless epoch number | Seconds/millis/micros/nanos confusion | Name it `epochMillis` and validate range |
| Server local timestamp | Hides default zone | Normalize to `Instant` and test under multiple JVM time zones |

### 4.3. Precision on the Wire

`2026-06-01T09:30:00Z` and `2026-06-01T09:30:00.000Z` represent the same instant. `Instant.parse`/`Instant.equals` proves that; literal string comparison will fail unnecessarily if the contract does not mandate a fixed number of fractional digits.

If the schema specifies fixed microseconds or milliseconds, test the formatter against that explicit rule. Otherwise, assert semantic equality of the instant and test the canonical string format at **a single** serialization boundary.

## 5. DST: "Non-Existent Local Time" (Gap)

In `America/New_York`, on **2026-03-08**, clocks jump from `01:59:59` to `03:00:00`. Consequently, `2026-03-08 02:30` **does not exist** locally.

```text
Local wall clock (New York, 2026-03-08)
01:59:59 -05:00
03:00:00 -04:00
          ^ 02:00–02:59 skipped
```

### 5.1. Java's Default Gap Resolution Can Silently Push the Hour Forward

```java
import java.time.*;

ZoneId zone = ZoneId.of("America/New_York");
LocalDateTime requested = LocalDateTime.of(
    2026, 3, 8, 2, 30
);

ZonedDateTime lenient = requested.atZone(zone);

System.out.println(lenient);
// 2026-03-08T03:30-04:00[America/New_York]
```

`LocalDateTime.atZone` resolves gaps by shifting forward to the valid time after the gap. That might be right for some products, but it is **not automatically right for scheduling**: a user entering 02:30 may expect the API to return 422 because that time does not exist.

### 5.2. Detecting Gaps with ZoneRules

```java
import java.time.*;
import java.time.zone.ZoneRules;
import java.util.List;

ZoneId zone = ZoneId.of("America/New_York");
LocalDateTime local = LocalDateTime.of(2026, 3, 8, 2, 30);

ZoneRules rules = zone.getRules();
List<ZoneOffset> offsets = rules.getValidOffsets(local);

// 0 offsets => local time falls in a gap.
if (offsets.isEmpty()) {
    throw new IllegalArgumentException(
        "Local date-time does not exist in this zone"
    );
}
```

Depending on business rules, you can:

1. **Reject gaps** (suitable for appointments requiring the exact time selected by the user).
2. **Shift forward** per a published rule (e.g., job runs at 03:30).
3. **Skip the occurrence** in a daily schedule (the 02:30 job does not run that day).

Each policy must be tested at the application and schedule boundaries rather than trusting library defaults.

## 6. DST: "Repeated Local Time" (Overlap)

In `America/New_York` on **2026-11-01**, clocks fall back from `02:00` at offset `-04:00` to `01:00` at offset `-05:00`. Thus `2026-11-01 01:30` has **two** valid instants.

```text
First  01:30 -04:00 = 2026-11-01T05:30:00Z
Second 01:30 -05:00 = 2026-11-01T06:30:00Z
Difference = 1 hour
```

### 6.1. Do Not Pick Which `01:30` Arbitrarily

```java
ZoneId zone = ZoneId.of("America/New_York");
LocalDateTime local = LocalDateTime.of(2026, 11, 1, 1, 30);

List<ZoneOffset> possible =
    zone.getRules().getValidOffsets(local);

assert possible.size() == 2;

Instant first = local.atOffset(possible.get(0)).toInstant();
Instant second = local.atOffset(possible.get(1)).toInstant();

assert Duration.between(first, second)
    .equals(Duration.ofHours(1));
```

The application should ask the user to choose the offset/occurrence, or publish an **earlier/later offset** policy. Never let the list order of offsets accidentally become an untested, undocumented business policy.

### 6.2. ISO Timestamps with Offsets Resolve Overlaps

The following two strings are unambiguous:

```text
2026-11-01T01:30:00-04:00  -> 05:30Z
2026-11-01T01:30:00-05:00  -> 06:30Z
```

If the client also sends `zoneId=America/New_York`, validate **whether the offset is valid for that zone at that local time**. A bogus offset like `+07:00` paired with New York must be rejected if the contract requires consistency between the two fields.

## 7. When You Need an Instant vs. a Business Local Date-Time

### Event Occurrence

`createdAt`, `paidAt`, `processedAt`, and `messageReceivedAt` represent **when something already happened** -> prefer `Instant` (or `OffsetDateTime` with an explicit offset at the API boundary).

### Future Schedules

`appointment = 09:00 every Monday in Europe/Berlin` cannot be stored solely as a single `Instant` for all future dates. You need:

```json
{
  "localTime": "09:00:00",
  "daysOfWeek": ["MONDAY"],
  "zoneId": "Europe/Berlin",
  "dstPolicy": "STRICT_OR_SKIP"
}
```

When materializing a concrete occurrence, resolve `LocalDate` + `LocalTime` against `ZoneId` using tzdb rules, and only then convert to `Instant` for enqueueing/sending.

### Date-Only

Birthdates, contract calendar due dates, and business settlement dates should normally use `LocalDate` (potentially alongside a business zone). If you coerce a `LocalDate` to UTC midnight and then display it in a negative-offset region, the date can shift to the previous day.

### 7.1. Why Are `Instant` and `LocalDateTime` Not Interchangeable?

`Instant` cannot tell you "9 AM New York" for a future event whose date is not yet fixed. `LocalDateTime` cannot tell you the absolute instant of a completed transaction. Bugs arise when a single type is used for both **scheduling** and **auditing**.

## 8. Filtering Data by "User's Day" Requires Zone-Based Boundaries

Suppose `GET /orders?date=2026-11-01` must return orders created on **November 1, 2026 in New York**. That day is **25 hours** long due to the DST overlap.

### The Right Way: Half-Open `[start, end)`

```java
LocalDate date = LocalDate.of(2026, 11, 1);
ZoneId zone = ZoneId.of("America/New_York");

Instant start = date.atStartOfDay(zone).toInstant();
Instant end = date.plusDays(1)
    .atStartOfDay(zone)
    .toInstant();

long hours = Duration.between(start, end).toHours();
assert hours == 25;
```

PostgreSQL query:

```sql
SELECT order_id, created_at
FROM orders
WHERE created_at >= :startInstant
  AND created_at <  :endInstant
ORDER BY created_at;
```

Use `created_at >= start AND created_at < end` (a half-open interval) instead of an inclusive-on-both-ends `BETWEEN`. A record at exact `end` belongs to the next day and must not appear on both days.

### 8.1. Why Adding 24 Hours Is Wrong

```java
Instant wrongEnd = start.plus(Duration.ofHours(24));
```

A spring-forward DST day can be **23 hours** and a fall-back day **25 hours**; `start + 24h` misses records or pulls in extra ones.

| Date in New York | Instant Length |
|---|---|
| 2026-03-08 (daylight saving begins) | 23 hours |
| 2026-11-01 (daylight saving ends) | 25 hours |
| Normal day | 24 hours |

A date-filtering test should seed records **just before start**, **at exact start**, **just before end**, and **at exact end** to verify boundaries. Depending on DB precision, choose boundary-adjacent values in supported units (e.g., 1 microsecond before `end` for PostgreSQL).

## 9. `Duration` vs. `Period` and Recurring Schedules

In Java:

```java
ZonedDateTime beforeDst = ZonedDateTime.of(
    2026, 3, 7, 12, 0, 0, 0,
    ZoneId.of("America/New_York")
);

ZonedDateTime nextCalendarDay =
    beforeDst.plusDays(1);

ZonedDateTime after24Hours =
    beforeDst.plus(Duration.ofHours(24));
```

Across a DST transition day, the two results differ in **wall-clock hour**:

- `plusDays(1)` preserves calendar-day semantics, typically remaining 12:00 local.
- `plus(Duration.ofHours(24))` preserves 24 elapsed hours, which can become 13:00 local.

A **timeout** is normally a `Duration` based on elapsed time. A **calendar due date** requires `LocalDate`/`Period` and a business `ZoneId`. A **daily job at 08:00** requires a timezone + DST policy, not simply scheduling every 86,400 seconds.

### 9.1. Cron and Schedulers

A job scheduled at `02:30` in New York has a day with no 02:30. A job at `01:30` has a day where 01:30 occurs twice. A scheduler may skip, shift, run once, or run twice depending on the engine, version, and configuration.

Do not assume cron "runs on time every day" without testing transitions. Tests should inject a scheduler clock or provide an independent schedule evaluation component to verify **expected next execution instants** across DST days. If using Spring `@Scheduled`, verify the timezone property and the behavior of the specific cron implementation version.

## 10. Locale Is a Display/Parsing Rule, Not a Storage Schema

The same date can render as:

```text
vi-VN:  01/06/2026 (per application pattern)
en-US:  06/01/2026 (if using MM/dd/yyyy)
de-DE:  01.06.2026 (if using dd.MM.yyyy)
Wire:   2026-06-01
```

**Do not treat the strings above as guaranteed JDK defaults**: localized patterns depend on `DateTimeFormatter`, CLDR data, JDK version, and application configuration. If a product requires an exact format, use an explicit formatter pattern/locale and test exact output. If only semantic interpretation is required, test date round-trips.

### 10.1. Java Locale

```java
Locale vi = Locale.forLanguageTag("vi-VN");
Locale en = Locale.forLanguageTag("en-US");

LocalDate date = LocalDate.of(2026, 6, 1);

DateTimeFormatter uiFormatter =
    DateTimeFormatter.ofLocalizedDate(FormatStyle.LONG)
        .withLocale(vi);

String display = uiFormatter.format(date);

assert date.equals(LocalDate.parse(
    date.toString(), DateTimeFormatter.ISO_LOCAL_DATE
));
```

`Locale.forLanguageTag("vi-VN")` follows BCP 47. Java `Locale` does not inherently contain a `ZoneId`. When both are needed, accept separate configuration:

```java
record UserPresentationSettings(
    Locale locale,
    ZoneId zoneId
) {}
```

### 10.2. Decimal Separators and Monetary Amounts

`1,234.50` can mean one thousand two hundred thirty-four point five zero in `en-US`; `1.234,50` is typical in `de-DE`. Never parse money on the wire using `Double.parseDouble` after manually replacing punctuation.

```java
Locale german = Locale.forLanguageTag("de-DE");

NumberFormat format = NumberFormat.getNumberInstance(german);
Number parsed = format.parse("1.234,50");

BigDecimal amount = new BigDecimal(parsed.toString());
```

**Note:** some `NumberFormat` implementations return a `Double` and can lose precision. For money, parse per contract using `DecimalFormat#setParseBigDecimal(true)` or accept explicit canonical JSON numeric/decimal strings:

```java
DecimalFormat df = (DecimalFormat)
    NumberFormat.getNumberInstance(german);
df.setParseBigDecimal(true);

BigDecimal amount =
    (BigDecimal) df.parse("1.234,50");
```

Inside services/APIs, preserve numeric schemas and `BigDecimal`; locale belongs at contracted presentation/ingress boundaries. Avoid asserting formatted grouping whitespace in tests unless CLDR/JDK versions are pinned; some locales use non-breaking spaces or narrow no-break spaces.

## 11. Locale in HTTP: Accept-Language Does Not Select Time Zone

Header:

```http
GET /api/orders/42 HTTP/1.1
Accept-Language: vi-VN,vi;q=0.9,en;q=0.5
```

It can select the language and message formatting; **it should not be used as the time zone**. Users can log in across countries or switch browser language while their business deadline remains anchored to their billing zone.

### Policies Should Be Clear

- `Accept-Language` selects display locale if the user profile has no preference set.
- `zoneId` comes from account/user settings or validated input.
- Machine-readable APIs use ISO dates/timestamps on the wire, independent of `Accept-Language`.
- Error messages may be localized; **error codes** remain machine-stable (`INVALID_TIME_ZONE`, `AMBIGUOUS_LOCAL_TIME`).
- Never use `Locale.getDefault()` to parse client input without a contract.
- Locale falls back against supported locales; do not assume every language tag is supported.

### Test Case

Call the same endpoint with `Accept-Language: vi-VN` and `en-US`; assert that the `createdAt` ISO timestamp or `eventId` remains unchanged, while only localized labels/user-visible formatted fields change per defined formatters.

## 12. Case Conversion and `Locale.ROOT`

In systems handling payloads, enums, headers, and identifiers, default-locale case conversion can cause hard-to-reproduce bugs. A classic example is the Turkish locale with `I/i`.

```java
Locale tr = Locale.forLanguageTag("tr-TR");

String raw = "IDENTIFIER";
String userText = raw.toLowerCase(tr);
String machineValue = raw.toLowerCase(Locale.ROOT);
```

Do not call parameterless `String.toLowerCase()` to normalize enums, currency codes, SQL identifiers, or protocol tokens when doing so depends on the default locale. Use `Locale.ROOT` for case normalization **that carries no user-language meaning**. For security-sensitive canonicalization, lowercasing alone may be insufficient: apply identifier-standard validation and normalization.

Testing under `tr-TR` is very effective at catching hidden locale assumptions.

## 13. Jackson and Spring Boot: Serializing Instants per Contract

An event DTO should model an event timestamp as an instant:

```java
import java.time.Instant;
import java.util.UUID;

public record OrderCreatedResponse(
    UUID orderId,
    Instant createdAt
) {}
```

Expected JSON:

```json
{
  "orderId": "f6b39be8-0e7a-4fa2-a2a1-a21da7a0c8bd",
  "createdAt": "2026-06-01T09:30:00Z"
}
```

Spring Boot typically configures Jackson for Java Time when the appropriate dependency is present, but **do not rely on version defaults** for a public API contract. Test the actual output.

### 13.1. Illustrative Standalone Jackson

```java
ObjectMapper mapper = new ObjectMapper()
    .registerModule(new JavaTimeModule())
    .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);

OrderCreatedResponse dto = new OrderCreatedResponse(
    UUID.fromString("f6b39be8-0e7a-4fa2-a2a1-a21da7a0c8bd"),
    Instant.parse("2026-06-01T09:30:00Z")
);

String json = mapper.writeValueAsString(dto);
JsonNode root = mapper.readTree(json);

assert root.get("createdAt").asText()
    .equals("2026-06-01T09:30:00Z");
```

When using Spring Boot, test the actual `ObjectMapper` injected by Spring, because custom modules, mixins, property naming, and profiles can differ from a standalone mapper.

### 13.2. Reference Configuration Properties

```yaml
spring:
  jackson:
    serialization:
      write-dates-as-timestamps: false
```

This configuration does not turn a `LocalDateTime` field into an instant. It primarily controls how serializers write date-time values; **the DTO type still dictates semantics**. For `OffsetDateTime`, test offset preservation or normalization per contract. For `ZonedDateTime`, whether both zone ID and offset serialize completely depends on serializer settings; do not assume an ISO string with an offset restores a zone ID upon deserialization.

### 13.3. Test HTTP Responses Rather Than Only `ObjectMapper`

A `@JsonTest` validates JSON mapping quickly, but when the real contract flows over HTTP, `@SpringBootTest(RANDOM_PORT)` or `MockMvc` through Spring MVC verifies controllers, content negotiation, authentication, and Jackson configuration as wired in the app. When real servers/HTTP sockets are needed, pick `RANDOM_PORT`.

## 14. Input Timestamps Without Offsets: Failing Explicitly Beats Guessing

If an appointment-creation endpoint accepts:

```json
{
  "localDateTime": "2026-11-01T01:30:00",
  "zoneId": "America/New_York"
}
```

that is **not enough** to determine an instant on a DST overlap day. You should also require `preferredOffset`/`occurrence` or define an explicit policy.

### 14.1. An Illustrative Strict Resolver

```java
import java.time.*;
import java.util.List;

public final class StrictScheduleResolver {

    private StrictScheduleResolver() {}

    public static Instant resolve(
            LocalDateTime local,
            ZoneId zone,
            ZoneOffset selectedOffset) {

        List<ZoneOffset> valid =
            zone.getRules().getValidOffsets(local);

        if (valid.isEmpty()) {
            throw new IllegalArgumentException("DST_GAP");
        }
        if (valid.size() > 1 && selectedOffset == null) {
            throw new IllegalArgumentException("DST_AMBIGUOUS");
        }

        ZoneOffset chosen =
            selectedOffset != null ? selectedOffset : valid.get(0);

        if (!valid.contains(chosen)) {
            throw new IllegalArgumentException("OFFSET_ZONE_MISMATCH");
        }

        return local.atOffset(chosen).toInstant();
    }
}
```

This makes three test cases explicit:

1. Normal local time -> exactly one valid offset.
2. Gap -> rejects with `DST_GAP`.
3. Overlap -> requires an explicit offset and verifies it belongs to `ZoneRules`.

If business rules automatically shift or pick earlier/later, adjust the resolver accordingly and write assertions for that policy. There is no universal answer across all use cases.

### 14.2. Invalid Zone IDs

`ZoneId.of("Not/A_Zone")` throws `DateTimeException`/`ZoneRulesException`. The API should return 400/422 per contract with a stable error code, not a stack trace. IANA zone IDs can change with database updates; expose a supported zone list via a server API if the product requires it.

## 15. PostgreSQL: `TIMESTAMP WITH TIME ZONE` and `WITHOUT TIME ZONE`

SQL type names can be misleading:

| PostgreSQL Type | Storage / Interpretation | Common Java Counterpart |
|---|---|---|
| `TIMESTAMPTZ` / `TIMESTAMP WITH TIME ZONE` | Stores an instant, normalized internally to UTC; does not store original zone ID | `OffsetDateTime` via JDBC, convertible to `Instant` |
| `TIMESTAMP WITHOUT TIME ZONE` | Stores date/time fields with no zone attached | `LocalDateTime` |
| `DATE` | Calendar date | `LocalDate` |
| `TIME WITHOUT TIME ZONE` | Time of day without zone | `LocalTime` |

**PostgreSQL `timestamptz` does not store the input's `America/New_York` name.** When querying a textual representation, PostgreSQL formats it using the session `TimeZone`, even though the underlying instant never changes. If you need to preserve the user-chosen timezone, store a separate `zone_id VARCHAR(...)` column or equivalent model.

### 15.1. Schema Suited for Both Kinds of Semantics

```sql
CREATE TABLE delivery_schedule (
    schedule_id UUID PRIMARY KEY,
    requested_local_time TIMESTAMP WITHOUT TIME ZONE NOT NULL,
    requested_zone_id VARCHAR(100) NOT NULL,
    resolved_instant TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE order_event (
    event_id UUID PRIMARY KEY,
    occurred_at TIMESTAMPTZ NOT NULL,
    business_date DATE NOT NULL,
    business_zone_id VARCHAR(100) NOT NULL
);
```

- `requested_local_time` preserves "the user requested 09:00 on day X".
- `requested_zone_id` preserves the regional rules.
- `resolved_instant` records the concrete resolved occurrence.
- `created_at` records the audit instant, not the user's local zone.
- `business_date` is the business calendar date, not an instant.

Real migrations should add indexes, unique/FK constraints, and check constraints per use case.

### 15.2. Do Not Attach UTC Arbitrarily to a Local `TIMESTAMP` Audit Column

If a legacy column holds `2026-06-01 09:30:00` without storing zone/offset, a migration cannot know for sure whether it meant 09:30 UTC or 09:30 +07. Never bulk-convert with a hidden assumption. Document data provenance, historical time zones, migration policy, and reconcile before/after records.

## 16. PostgreSQL Session Time Zone: Text Changes, Instant Does Not

Suppose we insert:

```sql
INSERT INTO order_event (
    event_id, occurred_at, business_date, business_zone_id
)
VALUES (
    'f6b39be8-0e7a-4fa2-a2a1-a21da7a0c8bd',
    TIMESTAMPTZ '2026-06-01 16:30:00+07',
    DATE '2026-06-01',
    'Asia/Ho_Chi_Minh'
);
```

Same row, changing session time zone:

```sql
SET TIME ZONE 'UTC';
SELECT occurred_at FROM order_event;
-- 2026-06-01 09:30:00+00

SET TIME ZONE 'Asia/Ho_Chi_Minh';
SELECT occurred_at FROM order_event;
-- 2026-06-01 16:30:00+07
```

These output lines illustrate appropriate session timezone/formatting; the same instant renders differently. Therefore, tests should not compare text strings from `SELECT occurred_at` without controlling session zone. Read typed JDBC values and compare instants instead.

### 16.1. `TIMESTAMP WITHOUT TIME ZONE` Is Different

```sql
SELECT TIMESTAMP '2026-06-01 16:30:00';
```

This value **has no idea about `+07:00`**. Changing the session timezone does not derive an instant from it. When casting to `timestamptz`, PostgreSQL needs a timezone to interpret it. Keep casts and comparisons between the two column types explicit to avoid depending on session defaults.

### 16.2. JDBC Mapping

With PostgreSQL JDBC, `OffsetDateTime` is the standard mapping for `TIMESTAMPTZ`, and `LocalDateTime` for `TIMESTAMP`. The driver may return `OffsetDateTime` with a UTC offset instead of the input offset: do not use `equals` if your goal is comparing the same instant across changed offsets; compare `toInstant()`.

`Instant` support varies across ORMs, drivers, and versions. With `JdbcTemplate` and PostgreSQL, explicit `OffsetDateTime` mapping reduces ambiguity from `setTimestamp` and default timezones. Test the exact mapping used by your application.

## 17. Testcontainers PostgreSQL: Reading Back Timestamps via JDBC

This is an illustrative integration test. It assumes the application runs Flyway/Liquibase to create the `order_event` table from section 15.

```java
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest
class TimestampPersistenceIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("time_it");

    @DynamicPropertySource
    static void datasource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired JdbcTemplate jdbc;

    @Test
    void sameInstantSurvivesTimestampWithTimeZoneRoundTrip() {
        UUID eventId = UUID.randomUUID();
        OffsetDateTime input =
            OffsetDateTime.parse("2026-06-01T16:30:00+07:00");

        jdbc.update(
            """
            INSERT INTO order_event (
                event_id, occurred_at,
                business_date, business_zone_id
            ) VALUES (?, ?, DATE '2026-06-01',
                      'Asia/Ho_Chi_Minh')
            """,
            eventId, input
        );

        OffsetDateTime actual = jdbc.queryForObject(
            """
            SELECT occurred_at FROM order_event
            WHERE event_id = ?
            """,
            (rs, rowNum) -> rs.getObject(
                "occurred_at", OffsetDateTime.class
            ),
            eventId
        );

        assertThat(actual).isNotNull();
        assertThat(actual.toInstant())
            .isEqualTo(
                Instant.parse("2026-06-01T09:30:00Z")
            );
    }
}
```

**What this test proves:** inserting into real PostgreSQL via a Spring datasource, reading back typed `TIMESTAMPTZ`, and comparing the **instant** independent of JVM default timezone or display offset.

**What this test does not yet prove:** Web/API JSON mapping, DST scheduling, Kafka serializers, DB commits after HTTP requests on another thread, or nanosecond precision beyond the example value.

### 17.1. Conditionally Testing Session Time Zones

You can use `SET LOCAL TIME ZONE` **within the same transaction/connection** when testing different SQL representations, and then query typed instants. Never run `SET TIME ZONE` arbitrarily on a pooled connection and let state leak to other tests; manage connection/transaction lifecycles carefully. With Testcontainers, `withEnv("TZ",...)` only changes certain container environment settings and does not guarantee every PostgreSQL session uses that zone.

## 18. Precision: Nano, Micro, Milli, and Rounding

Java `Instant` supports nanoseconds. PostgreSQL timestamps typically have **microsecond** precision. JSON serializers may preserve differing fractional seconds; Kafka record timestamp APIs typically operate in **milliseconds**.

| Boundary | Typical Precision | Pitfall |
|---|---|---|
| Java `Instant` | Nanoseconds | Test asserts exact equality against a rounded/truncated DB value |
| PostgreSQL timestamp | Microseconds (depends on column typmod) | Nanosecond input gets rounded/adjusted |
| Unix epoch millis | Milliseconds | Truncates the last 6 sub-millisecond digits |
| Kafka record timestamp | Milliseconds | Does not capture nanosecond precision of payload |
| External JSON API | Per contract, may be seconds/millis/micros | String equality becomes brittle if fractional formatting varies |

### Example Prone to Failing

```java
Instant expected = Instant.parse(
    "2026-06-01T09:30:00.123456789Z"
);

// PostgreSQL round-trip may return an instant at microsecond precision,
// which does not equal the original nanosecond expected value.
```

If the contract stores microseconds, tests should use microsecond-precision inputs or compare per actual rounding/precision rules. Do not blindly call `truncatedTo(MICROS)` in tests if the production DB **rounds** rather than truncates; determine the strategy and assert accurately.

### 18.1. Dangerous Epoch Unit Mismatches

```java
Instant fromSeconds = Instant.ofEpochSecond(1_780_306_200L);
Instant fromMillis = Instant.ofEpochMilli(1_780_306_200L);
```

Same integer, yet one is in **seconds** and the other in **milliseconds**—wildly different points in time. If a JSON schema uses numeric epochs, name fields `epochMillis`/`epochSeconds`, validate ranges, and test round-trips with concrete timestamps. Avoid auto-guessing based on digit count because historical and future dates can break such heuristics.

### 18.2. Time Zones Do Not Fix Precision

Setting the JVM to `UTC` does not make milliseconds equal nanoseconds. When a test fails, distinguish **timezone conversion** bugs from **precision loss** bugs—they are two different issues.

## 19. Injecting `Clock` So Tests Do Not Depend on Run Time

Hard-to-test code:

```java
@Service
class BadOrderService {
    Order create(CreateOrderRequest request) {
        return new Order(
            UUID.randomUUID(),
            Instant.now()
        );
    }
}
```

If a test records `before = Instant.now()`, calls the service, and then records `after = Instant.now()`, asserting `before <= createdAt <= after` can flake under clock skew if the application runs in a different process, and fails to verify exact-day boundaries.

### Testable Design

```java
@Configuration(proxyBeanMethods = false)
class ClockConfiguration {

    @Bean
    Clock applicationClock() {
        return Clock.systemUTC();
    }
}

@Service
class OrderTimestampService {

    private final Clock clock;

    OrderTimestampService(Clock clock) {
        this.clock = clock;
    }

    Instant timestampNow() {
        return clock.instant();
    }
}
```

**Rule:** the application uses a `Clock` abstraction for time in the domain layer. Runtime defaults to `Clock.systemUTC()`; tests replace it with `Clock.fixed(...)` or a controllable clock as needed.

### 19.1. `Clock.fixed` in Spring TestContext

```java
@SpringBootTest
@Import(FixedClockTestConfig.class)
class OrderTimestampIT {

    @TestConfiguration
    static class FixedClockTestConfig {

        @Bean
        @Primary
        Clock fixedClock() {
            return Clock.fixed(
                Instant.parse("2026-06-01T23:59:59Z"),
                ZoneOffset.UTC
            );
        }
    }

    @Autowired OrderTimestampService service;

    @Test
    void usesInjectedClockInsteadOfHostTime() {
        assertThat(service.timestampNow()).isEqualTo(
            Instant.parse("2026-06-01T23:59:59Z")
        );
    }
}
```

Assuming the production `Clock` bean is still registered, `@Primary` directs injection to the test bean. If the application uses `@Qualifier`, override matching that qualifier. A context with a different fixed clock is a **different test configuration**; never share a cached context across classes while mutating an uncontrolled global static clock.

### 19.2. A Fixed Clock Does Not Change the DB Clock

`Clock.fixed` only controls code that **reads the Clock bean**. It does not freeze:

- PostgreSQL `CURRENT_TIMESTAMP` or `now()`.
- Kafka broker append time.
- The clock of WireMock or external provider services.
- HTTP server/library code calling `Instant.now()` directly.
- Schedulers not injected with that Clock.
- TTLs managed by Redis on its server clock.

When testing domain `createdAt` values that should come from the app clock, pass the timestamp as a SQL parameter instead of letting the DB apply `DEFAULT now()`. If business rules require **DB-generated timestamps**, the test must identify that source explicitly and test accordingly rather than pretending `Clock.fixed` controls the DB.

## 20. Clock Time and Elapsed Time Are Two Different Clocks

`Instant.now()` and `System.currentTimeMillis()` rely on the wall clock; NTP adjustments can jump forwards or backwards. To measure **elapsed time** within a process, Java offers `System.nanoTime()`, which is monotonic-relative per the JVM contract; its absolute origin is meaningless.

| Purpose | Appropriate API | Avoid Using |
|---|---|---|
| Audit event occurrence | `Clock.instant()`/`Instant` | `System.nanoTime()` as a timestamp |
| Request elapsed latency | `System.nanoTime()` or metrics timer | Subtracting two `LocalDateTime.now()` calls |
| Business schedule | `LocalDate` + `ZoneId` + rules | Adding 86,400 seconds per day |
| In-service TTL deadline | `Duration` + monotonic timer/clock abstraction | Locale-formatted timestamps |
| Cross-service ordering | Logical sequence/version or broker ordering per contract | Comparing unsynchronized wall clocks |

A server and a DB can drift by milliseconds or seconds. Do not treat `serviceOccurredAt <= dbOccurredAt` as an absolute invariant unless clock synchronization or a single source is guaranteed. In distributed systems, timestamps are just one piece of evidence; for strict ordering, use versions, sequences, or causation IDs.

## 21. Spring MVC: Testing Dates and Time Zones over HTTP

Suppose an endpoint accepts a delivery time in the customer's local time:

```json
{
  "localDateTime": "2026-11-01T01:30:00",
  "zoneId": "America/New_York",
  "offset": "-05:00"
}
```

The application uses `StrictScheduleResolver` and stores:

- `requested_local_time` = 01:30.
- `requested_zone_id` = America/New_York.
- `resolved_instant` = `2026-11-01T06:30:00Z`.
- Returns `resolvedAt` as ISO UTC along with business identifiers.

### A Sound HTTP Integration Test

```java
@Test
void overlapRequiresSelectedOffsetAndStoresCorrectInstant() {
    String body = """
        {
          "localDateTime":"2026-11-01T01:30:00",
          "zoneId":"America/New_York",
          "offset":"-05:00"
        }
        """;

    ResponseEntity<ScheduleResponse> response =
        http.postForEntity(
            "/api/delivery-schedules",
            new HttpEntity<>(body, jsonHeaders()),
            ScheduleResponse.class
        );

    assertThat(response.getStatusCode())
        .isEqualTo(HttpStatus.CREATED);

    assertThat(response.getBody()).isNotNull();
    assertThat(response.getBody().resolvedAt())
        .isEqualTo(
            Instant.parse("2026-11-01T06:30:00Z")
        );

    // Then read PostgreSQL by scheduleId to verify the commit.
}
```

This is **JUnit pseudocode** assuming `http` is `TestRestTemplate` from `@SpringBootTest(RANDOM_PORT)` and `ScheduleResponse`, `jsonHeaders()`, the controller, datasource, and migrations are already defined in the application. It is not a complete standalone project. The key point is traversing the HTTP parser + domain resolver + JDBC readback against a real DB rather than calling `StrictScheduleResolver` directly and claiming end-to-end integration coverage.

### Essential Negative Tests

- Missing offset during overlap -> 422 `DST_AMBIGUOUS`.
- Local time in a gap -> 422 `DST_GAP`.
- Offset incompatible with zone -> 422 `OFFSET_ZONE_MISMATCH`.
- Invalid ZoneId -> 400 `INVALID_TIME_ZONE`.
- Date/time violating ISO contract -> 400 `INVALID_TIMESTAMP_FORMAT`.
- Wire timestamps with offsets denoting the same instant -> identical `resolvedAt` semantics.
- Never replace an error by silently assigning `ZoneId.systemDefault()`.

## 22. Jackson Parse and Serialize: Round-Trip vs. String Snapshots

A useful test:

```java
@Test
void jsonTimestampRoundTripPreservesInstant() throws Exception {
    Instant expected = Instant.parse(
        "2026-06-01T09:30:00.123Z"
    );

    OrderCreatedResponse payload =
        new OrderCreatedResponse(UUID.randomUUID(), expected);

    String json = objectMapper.writeValueAsString(payload);

    OrderCreatedResponse decoded = objectMapper.readValue(
        json, OrderCreatedResponse.class
    );

    assertThat(decoded.createdAt()).isEqualTo(expected);
}
```

Here `objectMapper` must be the real Spring-injected bean or a mapper with `JavaTimeModule`. Simply asserting `json.contains("2026-06-01")` can pass even if the offset was altered or the time zone stripped erroneously.

### How to Compare Snapshots

- Contract requires canonical UTC `Z`: test the exact string at a single serialization boundary.
- Contract allows any ISO offset: parse into `OffsetDateTime`/`Instant` and compare semantically.
- Contract preserves original `ZoneId`: store and verify `zoneId` separately.
- UI locale contract: if formatters use explicit locale/pattern, test exact output against pinned rules; use tolerant assertions across CLDR/JDK versions where allowed.

## 23. Date/Time in Kafka and Event-Driven Integration

An `OrderCreated` message may carry at least three concepts:

```json
{
  "eventId": "89cd1991-82ad-4e13-8d8a-cfa03c2a2f11",
  "orderId": "d4e8570f-f3ce-4b6b-a389-67eadc2cb1b5",
  "occurredAt": "2026-06-01T09:30:00Z",
  "businessDate": "2026-06-01",
  "businessZoneId": "Asia/Ho_Chi_Minh"
}
```

- `occurredAt`: domain-emitted event time.
- `businessDate`: business calendar date computed in the domain's zone, not necessarily the UTC date of `occurredAt`.
- `businessZoneId`: the zone used to interpret `businessDate` and calendar rules.

Kafka record metadata also carries its own timestamp depending on topic/broker configuration (`CreateTime` or `LogAppendTime`). **Never assume Kafka metadata timestamp equals the JSON `occurredAt` field**, and never substitute the Kafka broker clock for domain event time when business logic requires a specific time source.

### 23.1. Event Time, Ingestion Time, Processing Time

| Concept | Source | Why Do They Differ? |
|---|---|---|
| Event time | Domain occurrence timestamp | Event happened before it was published |
| Ingestion time | Broker/stream processor receives record | Network retries, batching, delays |
| Processing time | Consumer processes record | Backlog/rebalance/DLT can cause large skew |

If an event is created at 23:59 in Ho Chi Minh City but processed after midnight UTC, reporting by `businessDate` can differ from grouping by `consumerProcessedAt`. Tests should emit an event with a fixed `occurredAt`, introduce a controlled consumer delay, and verify the projection uses **the exact time type** specified by the contract.

### 23.2. Consumer Deduplication and Ordering

Do not deduplicate by timestamp: two distinct events can land in the same millisecond, and a replayed event may be republished with a new Kafka metadata timestamp. Use `eventId`, version/sequence, or the appropriate domain key.

### 23.3. Testcontainers Kafka Must Test the Right Boundaries

A real Kafka test can:

1. Start a Testcontainers broker with isolated topic/group IDs.
2. Wait for listener partition assignment, not merely the listener container "running".
3. Publish JSON with a fixed `occurredAt`.
4. Await the consumer writing the PostgreSQL projection with Awaitility.
5. Query the typed `occurred_at` instant and local `business_date`.
6. Verify group offsets per contract if commit semantics are in scope.
7. Test duplicates/replays so audit timestamps are not overwritten erroneously.

Only unit-testing a Kafka serializer does not prove network, listener, DB, or transaction behavior. Only asserting a broker ACK does not prove the consumer applied the right time zone.

## 24. Database-Generated Time, Application Time, and Transaction Boundaries

In Spring/JPA, you may encounter:

- `@CreationTimestamp` managed by Hibernate depending on version/source configuration.
- `@ColumnDefault("CURRENT_TIMESTAMP")` or DB defaults.
- `@PrePersist` calling `Instant.now()`.
- Domain services calling `Clock.instant()`.
- Event producers using Kafka timestamps.

These sources can diverge. An integration test must know the **source of truth** for each field.

### Pattern to Avoid Hidden Clock Dependencies

```java
@Transactional
public Order create(CreateOrderCommand command) {
    Instant now = clock.instant();

    Order order = new Order(
        UUID.randomUUID(),
        command.customerId(),
        now
    );

    orderRepository.save(order);
    outboxRepository.save(
        OrderCreatedEvent.from(order, now)
    );
    return order;
}
```

If `created_at` and `event.occurredAt` share the same domain instant, reusing a single `now` variable prevents microsecond discrepancies from breaking assertions. However, if business rules require event time = **commit time**, reading `now` before commit is not commit time. Document the exact definition rather than treating the two terms as synonymous.

### DB Transaction Test with `Clock.fixed`

Verify that the DB transaction commits and the outbox row contains the fixed timestamp. After commit, read back typed instants via JDBC; if an event is published asynchronously afterwards, verify the event payload. Do not assert host-local string representations of the timestamp.

## 25. Testing Under Two JVM Default Time Zones

A codebase can appear correct when run with `-Duser.timezone=UTC`, yet hide a `LocalDateTime.now()` or un-zoned `DateTimeFormatter`.

### Matrix Strategy

Run the same test suite in **two separate JVM processes**:

```text
JVM A: -Duser.timezone=UTC
JVM B: -Duser.timezone=America/New_York

Optional locale matrix:
JVM A: -Duser.language=en -Duser.country=US
JVM B: -Duser.language=tr -Duser.country=TR
```

Goals:

- API `createdAt` instants remain identical.
- PostgreSQL round-trips remain identical.
- Queries by business zone return accurate results.
- Machine identifiers remain unchanged across locales.
- Localized UI output changes **only according to the requested locale**.
- Tests never depend on the runner's time zone or locale.

### 25.1. Why Not Mutate Global Defaults Inside Parallel JUnit Tests?

`TimeZone.setDefault(...)` and `Locale.setDefault(...)` alter **JVM-wide** state. Two tests running in parallel can overwrite each other, unexpectedly flipping another test's zone or locale. Libraries can also cache formatters or default time zones, making post-test restoration difficult to guarantee.

**Prefer** explicit `Clock`, `ZoneId`, and `Locale` in code, and use **forked JVMs** to expose hidden defaults. If a test must mutate global state, isolate it in its own fork/process, disable parallelism for that group, and restore in `finally`; even then, it does not replace explicit boundary design.

### 25.2. Setting JVM Time Zone Does Not Set Container Time Zones

PostgreSQL, Kafka brokers, browsers, WireMock, and external APIs each have their own configuration and clocks. Verify every boundary with real data. Setting `TZ=UTC` on a CI runner does not guarantee a Docker container uses UTC or that every DB session executes `SET TIME ZONE UTC`.

## 26. tzdb and CLDR: Why "Deterministic" Also Means Pinning the Environment

The IANA time zone database (tzdb) holds offset transition rules and gets updated when laws change. Java runtimes/JDKs ship with bundled tzdb versions. CLDR/localization data can also change month names, patterns, scripts, and number grouping separators across JDK versions.

### Implications for Tests

| Assertion Type | Version-Change Risk | Recommendation |
|---|---|---|
| Explicit UTC `Instant.parse(...)` | Low | Test semantic equality |
| Future DST transitions for a zone | tzdb may change due to laws | Pin JDK/tzdb for regression; update tests when official rules change |
| Month text via `FormatStyle.LONG` | CLDR may change | Exact snapshot only when data versions are pinned |
| `NumberFormat` grouping separator | Whitespace characters may differ | Test parse/format policies, normalize per contract |
| Full `ZoneId.getAvailableZoneIds()` | List can expand | Do not snapshot the full list as a hard-coded invariant |

When testing DST, pick concrete dates with business significance and document the time zone rule version used. If a product stores multi-year schedules, support recalculating/reconciling schedules when tzdb updates rather than promising that future instants resolved today will always match future laws.

### 26.1. Safely Storing Future Schedules

Store **original local date/time + IANA ZoneId + DST policy**, and optionally `resolvedInstant`/`tzdbRuleVersion` or audit data as required. When laws change, future occurrences can be recomputed per policy. Storing only an instant loses the intent of "9 AM local time".

## 27. Fixtures and Time in Testcontainers/JUnit

A deterministic test avoids using runner-dependent `LocalDate.now()` to build fixtures:

**Unstable:**

```java
LocalDate startDate = LocalDate.now();
Instant createdAt = Instant.now();
assertThat(saved.getCreatedAt())
    .isBefore(Instant.now());
```

**More Stable:**

```java
Instant fixed = Instant.parse(
    "2026-06-01T09:30:00Z"
);
LocalDate businessDay = LocalDate.of(2026, 6, 1);

String eventId = UUID.randomUUID().toString();
// Inject fixed Clock into app; insert/check exact businessDay.
```

### 27.1. Fixtures Should Separate Time and Identity

- Use fixed `Instant` values for temporal assertions.
- Use unique `eventId`/`requestId`/`orderId` values to isolate rows between tests.
- Never rely on the absolute order of auto-generated DB IDs or Kafka offsets.
- Never truncate the DB while async consumers are still running.
- Avoid comparing current DB timestamps against a fixed app clock unless both share the same time semantics.
- Deliberately seed records immediately before and after DST/day boundaries in the business zone.
- Use real migrations instead of H2 when verifying PostgreSQL timestamp behavior.
- Clean up by test IDs/namespace or ephemeral databases; do not rely on JUnit `@Transactional` rollback for HTTP/Kafka worker threads.

### 27.2. Freezing Clock Does Not Pause Event Loops

A fixed Clock makes `clock.instant()` return one constant point in time, yet `ScheduledExecutorService`, Reactor scheduling, Kafka retries, and Awaitility still run on their own real-time timers. If a test needs to control scheduler time, use the appropriate framework scheduler/clock abstraction (such as Reactor virtual time for pipelines built for it); never assume `Clock.fixed` controls thread timers.

## 28. Minimum Integration Test Matrix

| Scenario | Input / Condition | Boundary Verified | Evidence |
|---|---|---|---|
| UTC vs equivalent offset | `09:30Z` and `16:30+07:00` | HTTP parser/domain | Same `Instant` |
| Timestamp missing offset | `2026-06-01T09:30:00` | API validation | Rejected or clear policy |
| DST gap | NY `2026-03-08 02:30` | ZoneRules/domain | Rejected/shifted/skipped per policy |
| DST overlap | NY `2026-11-01 01:30` | API + domain | Clear earlier/later offset choice |
| Offset-zone mismatch | NY local time with `+07:00` | Validation | Stable error, nothing written to DB |
| 23h date filter | NY `2026-03-08` | Service + PostgreSQL | Half-open covers exact 23h |
| 25h date filter | NY `2026-11-01` | Service + PostgreSQL | Does not drop second occurrence |
| PostgreSQL TIMESTAMPTZ | `16:30+07:00` | JDBC/Testcontainers | Reads back `09:30Z` |
| PostgreSQL local TIMESTAMP | `09:00` + ZoneId | DB/domain | Does not silently attach UTC |
| Nano->micro precision | `.123456789` | DB/JDBC | Explicit precision rule |
| Jackson ISO | Fixed Instant | Spring JSON mapper | ISO timestamp matches contract |
| `vi-VN`/`en-US` locales | Same Instant | Presentation layer | Machine fields unchanged |
| Turkish locale | Case-normalize ID | Java service | `Locale.ROOT` for machine tokens |
| JVM timezone matrix | UTC vs New York | Full test run | Business results unchanged |
| Fixed Clock | Fixed clock input | Spring service | Exact `createdAt` |
| Kafka event timestamp | Fixed `occurredAt` | Broker + consumer + DB | Projection does not use wrong processing time |
| Future recurring schedule | Local 09:00 + ZoneId | Scheduler | Next occurrence follows DST rules |
| Invalid ZoneId | Non-existent zone | API validation | 400/422 per contract |
| Malformed timestamp | Invalid string | HTTP converter/advice | Clear error, no side effects |

Test selection depends on requirements; not every application needs DST appointments, localized decimal input, and Kafka at the same time. However, whenever an application performs work across any of these boundaries, you must know whether tests actually prove that boundary.

## 29. End-to-End Integration Practice: API -> PostgreSQL -> Kafka -> Read Model

### Context

An ordering system has:

- Endpoint `POST /api/orders` accepting `requestedAt` as an ISO timestamp with an offset.
- Domain service normalizing to `Instant` and computing `businessDate` using the account's `ZoneId`.
- PostgreSQL table `orders` with `created_at TIMESTAMPTZ`, `business_date DATE`, and `business_zone_id`.
- Transactional outbox emitting `OrderCreated` with UTC `occurredAt` and `businessDate`.
- Kafka consumer updating a read model without using `LocalDateTime.now()` to overwrite event time.
- JUnit `@SpringBootTest(RANDOM_PORT)` + PostgreSQL/Kafka Testcontainers; consumers use dedicated group IDs.

### Task A — Offset Normalization

**Given:** account timezone `Asia/Ho_Chi_Minh` and fixed clock `2026-06-01T09:30:00Z`.

**When:** client sends `requestedAt="2026-06-01T16:30:00+07:00"`.

**Then:** API stores the equivalent instant `09:30Z`; JSON response is canonical; PostgreSQL JDBC readback returns the same instant; independent of the runner's timezone.

### Task B — Filtering a 25-Hour DST Day

**Given:** customer timezone New York, business date `2026-11-01`.

**When:** seed events at `2026-11-01T05:30:00Z` and `2026-11-01T06:30:00Z` (both occurrences of 01:30).

**Then:** both belong to local date 2026-11-01; an event at the exact start instant of the next day is excluded; query uses `[start, end)`.

### Task C — Appointment DST Overlap

**Given:** `local=2026-11-01T01:30`, `zoneId=America/New_York`.

**When:** offset is omitted.

**Then:** API returns error `DST_AMBIGUOUS` and saves no schedule. When offset `-05:00` is selected, resolved instant must be `2026-11-01T06:30Z`.

### Task D — Locale Negotiation

**Given:** an order with a fixed `createdAt`.

**When:** call GET with `Accept-Language=vi-VN`, then `en-US`.

**Then:** the machine-readable JSON `createdAt` field stays unchanged; localized labels/formatting change per published formatters; timezone still comes from user settings rather than changing with locale.

### Task E — PostgreSQL Precision

**Given:** a timestamp with nanoseconds.

**When:** insert into `TIMESTAMPTZ`, query via JDBC.

**Then:** compare at the defined precision; if the DB stores microseconds, the test must not assert that nanoseconds are preserved intact.

### Task F — Kafka Event-Time and Processing Delay

**Given:** an `OrderCreated` event with a fixed `occurredAt`, while the consumer is paused and processes it later.

**When:** the consumer resumes.

**Then:** the projection's `occurredAt` comes from the event payload rather than the consumer's `Instant.now()`; `processedAt` is a separate field if needed. `businessDate` is calculated per the zone contract.

### Evidence Sheet to Submit

| Boundary | Input | Assertion |
|---|---|---|
| HTTP | ISO timestamp + offset | Validated, normalized `Instant` |
| Authentication/account | Business zone | `ZoneId` matches user/account, not derived from locale |
| Domain Clock | Fixed `Instant` | Audit `createdAt` matches chosen source |
| PostgreSQL | `TIMESTAMPTZ`, `DATE`, `zone_id` | JDBC readback matches instant/date |
| Jackson | `Instant`/`LocalDate` DTO | ISO JSON matches contract |
| Kafka payload | `occurredAt`, `businessDate` | Event schema preserves timezone semantics |
| Consumer DB | Projection readback | Event-time preserved, not replaced by process-time |
| DST boundaries | Gap/overlap fixtures | Strict/shift/earlier/later policy explicit |
| Locale | `vi-VN`/`en-US` | Machine fields stable, presentation accurate |
| CI | Different JVM TZ/locale | No flakiness or altered business outcomes |

**Passing Criteria:** at least one integration test traversing HTTP and real PostgreSQL, one DST gap/overlap test, and one locale or JVM timezone matrix test; if the service publishes to Kafka, include an event-time test through the consumer and projection. Every assertion must match **the published time-type semantics**, without comparing host-dependent local timestamp strings.

## 30. Common Mistakes and Fixes

### Mistake 1 — Storing Event Occurrence Timestamps as `LocalDateTime`

Without an offset/zone, the instant cannot be determined when read in another environment. **Fix:** use `Instant`/`OffsetDateTime` with `TIMESTAMPTZ`, plus a separate `zone_id` if needed.

### Mistake 2 — Treating `+07:00` as a Time Zone Name

A fixed offset contains no historical or future transition rules. **Fix:** use `Asia/Ho_Chi_Minh` or the appropriate IANA `ZoneId` for regional schedules.

### Mistake 3 — Inferring Time Zone from `Locale`

User language does not determine geography. **Fix:** explicit user/account `ZoneId`.

### Mistake 4 — Parsing Offset-Free Timestamps with the Server Default Zone

The same request behaves differently on a laptop vs. CI. **Fix:** reject or require explicit zone/offset, using a policy-driven resolver.

### Mistake 5 — Adding 24 Hours to Filter a Calendar Day

DST days can be 23 or 25 hours long. **Fix:** compute start/end via `LocalDate.atStartOfDay(ZoneId)` and use `[start, end)`.

### Mistake 6 — Comparing PostgreSQL `TIMESTAMPTZ` as Strings

Session timezone changes text rendering even for the same instant. **Fix:** use JDBC typed values and `toInstant()`.

### Mistake 7 — Assuming `TIMESTAMPTZ` Stores the IANA Zone ID

PostgreSQL stores the instant, not the original zone name. **Fix:** store a separate `zone_id` column when needed.

### Mistake 8 — Comparing Nanoseconds After PostgreSQL Microsecond Precision

Precision mismatch causes false failures. **Fix:** test per precision contract rather than truncating arbitrarily.

### Mistake 9 — Calling `Instant.now()` Directly in Every Service

Cannot freeze deterministically; `createdAt` differs between calls. **Fix:** inject `Clock` and capture a single `Instant now` at the business boundary.

### Mistake 10 — Assuming `Clock.fixed` Freezes DB/Kafka Clocks

Databases and brokers have their own time sources. **Fix:** make sources explicit, pass timestamps to DB/events, or test each source independently.

### Mistake 11 — Calling `TimeZone.setDefault` Between Parallel JUnit Tests

Global mutable state causes races and context pollution. **Fix:** explicit `ZoneId` or a forked-JVM test matrix.

### Mistake 12 — Treating `DateTimeFormatter.ofLocalizedDate` as an Immutable Snapshot

JDK/CLDR updates can change formatting rules. **Fix:** pin versions/patterns or test semantics.

### Mistake 13 — Calling `String.toLowerCase()` on Machine Identifiers

Turkish locale alters casing behavior. **Fix:** use `Locale.ROOT` or appropriate identifier canonicalization.

### Mistake 14 — Using Kafka Record Metadata Timestamp as Event Time

Broker/ingestion time differs from domain event occurrence. **Fix:** put `occurredAt` in the payload and keep `processedAt` separate.

### Mistake 15 — Using `@Transactional` on JUnit to Roll Back HTTP/Kafka

Servers and listeners run on separate transactions and threads. **Fix:** dedicated fixture IDs and ordered cleanup after async terminal states.

## 31. Pre-Merge Review Checklist

- [ ] Are event instant, local datetime, `ZoneId`, offset, and locale clearly distinguished?
- [ ] Do API timestamps include offset/UTC or an explicit policy for missing offsets?
- [ ] Is `Instant` used for audit/event occurrences and `LocalDate` for business calendars where appropriate?
- [ ] Do future schedules store IANA `ZoneId` and DST policy rather than only the current offset?
- [ ] Are DST gaps rejected/shifted/skipped per a tested contract?
- [ ] Do DST overlaps have an explicit earlier/later offset choice?
- [ ] Does the API reject offset-zone mismatches and invalid `ZoneId` values?
- [ ] Do local-date queries use `[start, end)` with a zone instead of adding 24h?
- [ ] Are `Duration` and `Period` used for the right kinds of time spans?
- [ ] Is `Locale` avoided when selecting an account's time zone?
- [ ] Is locale parsing/formatting confined to designated boundaries?
- [ ] Do machine identifiers use `Locale.ROOT` or safe canonicalization?
- [ ] Are Jackson ISO timestamp semantics asserted on a real mapper/controller?
- [ ] Do PostgreSQL `TIMESTAMPTZ`/`TIMESTAMP` columns match domain semantics?
- [ ] Does JDBC readback compare `Instant` instead of session-dependent text timestamps?
- [ ] Is the IANA zone ID stored separately when reconstructing future schedules?
- [ ] Are DB/API/Kafka timestamp precisions contracted and tested?
- [ ] Do Unix epochs specify seconds/millis explicitly rather than guessing units?
- [ ] Is `Clock` injected, with a fixed Clock for business timestamps in tests?
- [ ] Are DB-generated and app-generated timestamps kept distinct?
- [ ] Are event time, processing time, and broker timestamps distinguished?
- [ ] Are tests run under UTC and at least one other time zone to expose hidden defaults?
- [ ] Is global locale/timezone mutation avoided in parallel JUnit tests?
- [ ] Are JDK/tzdb/CLDR versions pinned or test update policies documented?
- [ ] Are real Postgres/Kafka Testcontainers, migrations, and consumer assignment used when required?
- [ ] Are test fixtures isolated and never cleaned up while listeners are still processing?
- [ ] Are green builds verified to have actually discovered and executed required ITs?
- [ ] Do CI logs retain necessary `eventId`/zone diagnostics without exposing sensitive data?

## 32. Self-Check Questions

**1. Are `2026-06-01T16:30:00+07:00` and `2026-06-01T09:30:00Z` two different points in time?** No. They represent the exact same instant.

**2. Does `LocalDateTime` specify an absolute point in time?** No. It needs an offset or a zone plus a resolution policy when DST applies.

**3. How do `ZoneOffset` and `ZoneId` differ?** An offset is a fixed shift from UTC; a `ZoneId` contains regional rules that can change across history and dates.

**4. Does `Locale.forLanguageTag("vi-VN")` mean the user is in the +07 time zone?** No. Locale does not determine time zone.

**5. Does `2026-03-08 02:30` exist in New York?** Not under the current DST rules in the example; it is a gap.

**6. Is `2026-11-01 01:30` unique in New York?** No. It occurs twice, at `-04:00` and `-05:00`.

**7. Why must a query for November 1 in New York not simply add 24 hours?** That day is 25 hours long on the timeline due to the DST overlap.

**8. Does PostgreSQL `TIMESTAMPTZ` store `America/New_York`?** No. It stores the instant; the zone name needs a separate column.

**9. Why does querying `TIMESTAMPTZ` output a different string after `SET TIME ZONE`?** The session time zone changes the text representation, not the instant.

**10. What data is `TIMESTAMP WITHOUT TIME ZONE` suited for?** Local wall-clock date-time when the zone is unresolved or stored separately; it should not be used alone as an audit instant.

**11. Why does `Clock.fixed` not control PostgreSQL `CURRENT_TIMESTAMP`?** Because the DB uses its own time source.

**12. Do Java `Instant` and PostgreSQL timestamps share nanosecond precision?** Not by default; PostgreSQL typically limits precision to microseconds.

**13. Are `Duration.ofHours(24)` and `plusDays(1)` always equivalent?** No, not in zones with DST.

**14. Is using `Locale.getDefault()` to parse monetary amounts reliable in CI?** No, because runner locales can differ; use an explicit locale/schema.

**15. Why is `Locale.ROOT` needed for certain machine identifiers?** To avoid language-specific casing rules such as Turkish I.

**16. Is a Kafka record timestamp the same as `occurredAt` in the event payload?** Not necessarily. One is broker/producer record metadata; the other is the domain event time.

**17. If JUnit mutates the global default time zone for a test and restores it, is the risk gone?** Not entirely when running parallel tests or when libraries cache defaults; isolating JVM test processes is better.

**18. Why can a localized long-date string snapshot change between JDK versions?** Localization data such as CLDR can be updated.

**19. When a user changes their time zone, should stored past event instants change?** No. Past instants do not change; only presentation or zone-based date grouping changes. Future schedules require their own policy.

**20. What is the single most important question when a temporal integration test fails?** **Does the value represent an instant, a local date-time, or a date-only; which component owns the zone, locale, and precision; and which boundary altered or lost those semantics?**

**Conclusion:** A timestamp is more than a date-time string. `Instant` represents past occurrences; `LocalDate`/`LocalDateTime` and `ZoneId` describe local calendars; UTC offsets disambiguate specific occurrences; and `Locale` governs human formatting and parsing. Determinism comes from explicit contracts, injected `Clock`, offset-aware JSON, typed PostgreSQL timestamps/readback, DST gap/overlap policies, precision checks, and stable fixtures—not merely setting every machine to UTC. Using JUnit, Spring TestContext, PostgreSQL/Kafka Testcontainers, and time zone/locale matrices, we can verify that temporal data keeps its meaning across APIs, services, databases, messaging, and CI even when components run under different time zones or locales.
