# Dates, Times, Time Zones, and JSR-310 Converters

## 1. Being Able to Convert a Type Does Not Mean Preserving the Right Time

In the **Data Conversion** chapter of the **SPRING_DATA_COMMONS** module, date and time are an example showing the difference between changing representation and preserving business meaning.

An application might receive `2025-01-15T09:00`, convert it to `java.util.Date`, save it to the database, and read it back without throwing an exception. Yet if the writing machine and reading machine use different default time zones, the value the user sees could be off by several hours.

To design properly, three questions must be answered:

1. Does the value represent an instant on the timeline, a calendar date, or a local time?
2. If a time zone is needed, where does that time zone come from?
3. Do the converter, driver, and store preserve the required precision and information?

This lesson focuses on `java.time`, JSR-310 converters in Spring Data Commons, and how to apply them when building repositories, queries, pagination, and auditing. Registering converters into the persistence infrastructure still depends on the specific Spring Data module and store.

## 2. Choosing Types by Business Meaning

JSR-310 is the foundation of the `java.time` date and time API in Java. The name "JSR-310 converter" does not mean every type in `java.time` is automatically supported by every store.

| Type | Primary information | Business example | What not to infer automatically |
| --- | --- | --- | --- |
| `Instant` | A point on the timeline | Order creation time, event receipt time | Does not contain the user's display time zone |
| `LocalDate` | ISO calendar date, without time or zone | Date of birth, holiday | Not UTC midnight |
| `LocalTime` | Time of day, without date or zone | Opening hours | Does not identify a specific instant |
| `LocalDateTime` | Local date and time, without offset or zone | User-entered appointment time | Unknown which `Instant` it corresponds to |
| `OffsetDateTime` | Date and time with UTC offset | Exchange data with `+07:00` | An offset does not describe a region's rules |
| `ZonedDateTime` | Date and time with zone and resolved offset | Appointment tied to a region | Store is not guaranteed to retain all of this information |
| `ZoneId` | Region identifier and time zone rule set | `Asia/Ho_Chi_Minh` | Not a point in time |
| `Duration` | Time span in seconds and nanoseconds | Timeout, processing duration | Not synonymous with calendar days |
| `Period` | Span in calendar years, months, days | Monthly renewal cycle | Does not have a fixed length in seconds |

The core date/time types in `java.time` are immutable. This helps when sharing values across threads and writing stateless converters.

### 2.1. Instant Is for Points in Time, Not Every Date/Time Datum

An "order created" event needs to answer: when did it occur on the timeline?

~~~java
import java.time.Instant;

Instant createdAt = Instant.parse("2025-01-15T02:00:00Z");
~~~

That same instant can be displayed in multiple places:

~~~java
import java.time.ZoneId;
import java.time.ZonedDateTime;

ZonedDateTime vietnamTime =
        createdAt.atZone(ZoneId.of("Asia/Ho_Chi_Minh"));

ZonedDateTime utcTime =
        createdAt.atZone(ZoneId.of("UTC"));
~~~

Changing the display time zone does not create a new event. The values above still share the same `toInstant()`.

### 2.2. LocalDate Preserves Calendar Date Meaning

A birth date `1995-07-12` does not inherently mean "a point in time at the start of the day in UTC":

~~~java
import java.time.LocalDate;

LocalDate birthday = LocalDate.of(1995, 7, 12);
~~~

If this date is forced into a timestamp and displayed in another time zone, the date on screen could shift. For date-only data, use the store's calendar date capability or a clearly specified representation, rather than converting everything to `Instant` by default.

### 2.3. LocalDateTime Needs Additional Context

The following two values do not provide the same amount of information:

~~~text
2025-01-15T09:00
2025-01-15T09:00+07:00
~~~

The first line is a local date-time. The second line has an offset, so the corresponding instant can be determined.

A field name like `appointmentTime` cannot replace a data contract. You need to know which region the user entered the time in, whether that region needs to be preserved for the future, and how to handle ambiguous local times.

## 3. ZoneId and ZoneOffset Solve Two Different Problems

`ZoneOffset` is a fixed offset from UTC, such as `+07:00`.

`ZoneId` such as `Europe/Berlin` points to time zone rules, including offset changes by date and time, when applicable for that region.

~~~java
import java.time.ZoneId;
import java.time.ZoneOffset;

ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");
ZoneOffset fixedOffset = ZoneOffset.ofHours(7);
~~~

Two objects may give the same offset at one point in time but are not the same concept.

For future appointments or recurring schedules, "09:00 in region X" may require keeping both the local date-time and the `ZoneId`. Storing only the offset active at schedule creation time can lose business intent.

For an event that has already occurred, `Instant` is usually the primary value for comparison and ordering. If the original time zone is needed for reconstruction or business purposes, the zone or offset can be stored as separate data.

Region rules come from the runtime's time zone database. For future schedules, runtime rule updates are a factor to account for in design, not something a single converter can decide on the application's behalf.

## 4. java.util.Date Is a Bridge, Not a Time Zone

The name `Date` is misleading. `java.util.Date` represents an instant with millisecond precision; it does not contain a business `ZoneId`.

~~~java
import java.time.Instant;
import java.util.Date;

Instant original = Instant.parse("2025-01-15T02:00:00Z");

Date legacy = Date.from(original);
Instant restored = legacy.toInstant();
~~~

In this example, `restored.equals(original)` is `true` because the initial value has no sub-millisecond fraction.

Conversely, `Date.toString()` formats the value using the environment's default time zone. Two machines may print different strings for the exact same epoch value.

When diagnosing, inspect all three together:

~~~java
System.out.println(legacy.getTime());
System.out.println(legacy.toInstant());
System.out.println(java.time.ZoneId.systemDefault());
~~~

The three lines show epoch milliseconds, the instant representation, and the default time zone respectively. They help distinguish a display change from an actual instant change.

The example here uses `java.util.Date`. Do not mechanically apply all these assumptions to `java.sql.Date`, `java.sql.Time`, or `java.sql.Timestamp`; JDBC types have their own contracts and driver interactions.

## 5. Role of Jsr310Converters in Spring Data Commons

`org.springframework.data.convert.Jsr310Converters` provides shared converters related to Java's date and time API.

An important group bridges `java.util.Date` and several `java.time` types. Two cases must be distinguished:

| Conversion pair | Need to choose a time zone? | Primary meaning |
| --- | --- | --- |
| `Instant` ↔ `Date` | No | Two representations of an instant, with a precision difference |
| `LocalDateTime` ↔ `Date` | Yes | Needs attaching or detaching local time context |
| `LocalDate` ↔ `Date` | Yes | Must establish a representative instant for the date; read side derives date by zone |
| `LocalTime` ↔ `Date` | Needs additional date and zone context | Cannot be considered a conversion that restores a full instant |

Standard Commons converters bridging `Date` with `LocalDateTime` or `LocalDate` use the system default time zone when interpreting local time. This differs from an application having an explicitly configured business time zone.

Converters for local types do not turn zone-less data into data that inherently carries a zone. They perform conversion according to a specific convention.

Do not treat the table above as a complete catalog of all converters or a guarantee of type support across every store. Available converters and how the store infrastructure chooses to use them must be checked against the project's actual version and configuration.

### 5.1. Observing the Converters in a Standalone ConversionService

The following example only illustrates the in-memory conversion mechanism:

~~~java
import java.time.Instant;
import java.util.Date;

import org.springframework.core.convert.converter.Converter;
import org.springframework.core.convert.support.GenericConversionService;
import org.springframework.data.convert.Jsr310Converters;

public final class Jsr310ConversionDemo {

    public static void main(String[] args) {
        GenericConversionService service =
                new GenericConversionService();

        for (Converter<?, ?> converter
                : Jsr310Converters.getConvertersToRegister()) {
            service.addConverter(converter);
        }

        Instant source =
                Instant.parse("2025-01-15T02:00:00.123456789Z");

        Date stored = service.convert(source, Date.class);
        Instant restored = service.convert(stored, Instant.class);

        System.out.println(source);
        System.out.println(restored);
    }
}
~~~

With conversion through `Date` in the example, the sub-millisecond fraction is lost:

~~~text
2025-01-15T02:00:00.123456789Z
2025-01-15T02:00:00.123Z
~~~

This is a precision difference, not a time zone bug.

Creating a `GenericConversionService` and registering converters as above does not automatically configure MongoDB, JDBC, JPA, or any repository. To affect persistence, the converters must be used by the corresponding infrastructure.

## 6. Why Can the Default Time Zone Skew Data?

Consider the value:

~~~java
import java.time.LocalDateTime;

LocalDateTime value =
        LocalDateTime.of(2025, 1, 15, 9, 0);
~~~

When attaching a zone to create an instant, two choices yield two results:

| Interpretation | Corresponding instant |
| --- | --- |
| 09:00 in `UTC` | `2025-01-15T09:00:00Z` |
| 09:00 in `Asia/Ho_Chi_Minh` | `2025-01-15T02:00:00Z` |

If the converter uses `ZoneId.systemDefault()`, the runtime environment becomes an implicit part of the data contract.

A typical scenario:

1. Machine A uses Vietnam time, writing `LocalDateTime` 09:00 as instant 02:00Z.
2. Machine B uses UTC, reading that instant as `LocalDateTime` 02:00.
3. The application receives a local value different from the one entered.

There are two distinct levels of preservation:

- **Preserving the instant:** `Instant` before and after are identical within the agreed precision limit.
- **Preserving local meaning:** local date and time before and after retain the right meaning in the business zone.

A successful round trip on the same machine does not prove it behaves correctly when the environment changes.

Configuring every JVM to run in UTC can make the environment more consistent. However, the application still must attach the right zone when receiving a local time. If the input means "09:00 in Vietnam", interpreting it as "09:00 UTC" from the start still yields the wrong instant.

Do not use `TimeZone.setDefault(...)` inside a converter to handle individual requests. That is global JVM state and can affect other threads and components.

## 7. Information Loss When Turning Local Types into Instants

### 7.1. LocalDate Has No Unique Instant

A common conversion approach:

~~~java
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.Instant;

LocalDate date = LocalDate.of(2025, 1, 15);
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

Instant start = date.atStartOfDay(zone).toInstant();
~~~

The result is `2025-01-14T17:00:00Z`.

The UTC date of this instant is the 14th, even though the original business date is the 15th. There is no contradiction: the two values are being viewed in two different contexts.

`atStartOfDay(zone)` obtains the valid start-of-day instant according to the zone's rules; do not assume every day in every region begins with a normally existing 00:00 hour.

### 7.2. LocalTime Also Lacks a Date

Opening time `08:30` cannot determine an epoch. To turn it into a `Date` or `Instant`, both a date and a zone must be supplied.

If the date is implicitly taken from "today", the result can differ across runs. If the date is fixed arbitrarily, that is an encoding convention that must be documented and handled consistently.

For time-only data, use storage designed for time of day, or a dedicated representation with an explicit contract. Do not use a synthetic timestamp as a real point in time in queries or auditing.

### 7.3. Offset and Zone Can Be Lost When Stored as Date

Two `ZonedDateTime` values in two different regions can share the same `Instant`. When storing only the instant part, the original region information is gone.

Reading back `Instant` and attaching a chosen `ZoneId` only creates a new view of that instant. It cannot restore the zone the user selected if the zone was never persisted.

## 8. DST: A Local Time May Not Exist or May Have Two Interpretations

When seasonal clock changes occur, the mapping from `LocalDateTime` to `Instant` is not always one-to-one.

- **Gap:** the clock jumps forward; certain local times do not exist.
- **Overlap:** the clock falls back; the same local time occurs twice.

Historical example with `Europe/Berlin`:

| Local value | Status |
| --- | --- |
| `2025-03-30T02:30` | Falls inside a gap |
| `2025-10-26T02:30` | Has two valid offsets |

`local.atZone(zone)` has default mechanisms to resolve these cases; it does not reject every ambiguous or non-existent value by default. Therefore, choose a business policy instead of expecting an exception to always be thrown.

### 8.1. Strict Resolution Example

The utility below rejects non-existent times and requires an offset when the time is ambiguous:

~~~java
import java.time.DateTimeException;
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;
import java.util.List;
import java.util.Objects;

public final class StrictLocalTimeResolver {

    private StrictLocalTimeResolver() {
    }

    public static Instant resolve(
            LocalDateTime local,
            ZoneId zone,
            ZoneOffset requestedOffset) {

        Objects.requireNonNull(local, "local");
        Objects.requireNonNull(zone, "zone");

        List<ZoneOffset> validOffsets =
                zone.getRules().getValidOffsets(local);

        if (validOffsets.isEmpty()) {
            throw new DateTimeException(
                    "Local time does not exist in zone " + zone);
        }

        if (requestedOffset != null
                && !validOffsets.contains(requestedOffset)) {
            throw new DateTimeException(
                    "Offset is not valid for this local time and zone");
        }

        if (requestedOffset == null && validOffsets.size() > 1) {
            throw new DateTimeException(
                    "Local time is ambiguous; an offset is required");
        }

        ZoneOffset selectedOffset = requestedOffset != null
                ? requestedOffset
                : validOffsets.get(0);

        return ZonedDateTime.ofStrict(
                local, selectedOffset, zone).toInstant();
    }
}
~~~

Usage:

~~~java
Instant selected = StrictLocalTimeResolver.resolve(
        LocalDateTime.of(2025, 10, 26, 2, 30),
        ZoneId.of("Europe/Berlin"),
        ZoneOffset.ofHours(1));
~~~

Under the corresponding rule set, the result is `2025-10-26T01:30:00Z`.

This is an illustrative policy. An application might also choose to shift the time, pick the earlier occurrence, or ask the user to choose. What matters is that the policy is clearly decided and kept consistent across writes, reads, and queries.

## 9. Writing Converters with an Explicit Zone

When a store actually uses `Date` as an intermediate type, the application may need a converter pair using the business zone.

The following examples use Spring's `Converter` and Spring Data Commons' direction annotations. Each public type is placed in its own Java file when applied to a project.

### 9.1. Write Direction: LocalDateTime to Date

~~~java
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.util.Date;
import java.util.Objects;

import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.WritingConverter;

@WritingConverter
public final class BusinessLocalDateTimeWriteConverter
        implements Converter<LocalDateTime, Date> {

    private final ZoneId zone;

    public BusinessLocalDateTimeWriteConverter(ZoneId zone) {
        this.zone = Objects.requireNonNull(zone, "zone");
    }

    @Override
    public Date convert(LocalDateTime source) {
        return Date.from(
                StrictLocalTimeResolver.resolve(source, zone, null));
    }
}
~~~

This converter uses the strict policy from the previous section. When encountering an ambiguous time, it rejects it because `LocalDateTime` does not carry an offset to choose between the two instants.

If business logic needs to accept both possibilities, accept an offset as well or change the input type. Do not let the converter guess using the server time zone.

### 9.2. Read Direction: Date to LocalDateTime

~~~java
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.util.Date;
import java.util.Objects;

import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.ReadingConverter;

@ReadingConverter
public final class BusinessLocalDateTimeReadConverter
        implements Converter<Date, LocalDateTime> {

    private final ZoneId zone;

    public BusinessLocalDateTimeReadConverter(ZoneId zone) {
        this.zone = Objects.requireNonNull(zone, "zone");
    }

    @Override
    public LocalDateTime convert(Date source) {
        return LocalDateTime.ofInstant(source.toInstant(), zone);
    }
}
~~~

Both directions must use the same zone and the same precision contract:

~~~java
ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");

BusinessLocalDateTimeWriteConverter writer =
        new BusinessLocalDateTimeWriteConverter(businessZone);

BusinessLocalDateTimeReadConverter reader =
        new BusinessLocalDateTimeReadConverter(businessZone);

LocalDateTime source =
        LocalDateTime.of(2025, 1, 15, 9, 0);

Date stored = writer.convert(source);
LocalDateTime restored = reader.convert(stored);

System.out.println(stored.toInstant());
// 2025-01-15T02:00:00Z

System.out.println(restored);
// 2025-01-15T09:00
~~~

This code snippet shows calling the converters directly, before registering them with a store.

### 9.3. Limits to Keep Clear

The converter pair above has intentional limits:

- Does not preserve sub-millisecond nanoseconds when writing through `Date`.
- Does not store `ZoneId` inside the `Date` value; the zone resides in converter configuration.
- The read direction only preserves local date-time, not offset.
- An instant read during a DST overlap can become an ambiguous local time; writing that local time back with the strict writer will be rejected.
- If registered for the entire `LocalDateTime` ↔ `Date` pair, the impact can be broader than a single property.

Therefore, this pair is suitable when the entire scope of application shares a single zone contract and corresponding time policy. It is not a lossless bidirectional conversion for every value.

If fields have different meanings, consider using `Instant` for instants, dedicated domain types for business data, or per-property conversion mechanisms if supported by the store.

Converters should focus on value conversion, not querying repositories or performing I/O to look up each record's zone. If the zone depends on the user or record, put that context into the model and handle it at the appropriate layer.

## 10. Registering Converters Properly with Persistence Infrastructure

`@ReadingConverter` and `@WritingConverter` help Spring Data identify the converter's usage direction. They do not automatically register the object with all stores.

When integrating, follow the mechanism of the active module:

1. Determine which types the store treats as storage types or simple types.
2. Create the converters and add them to that store's custom conversions configuration.
3. Verify that the converters are actually used by the mapping converter or persistence pipeline.
4. Test saving entities, reading entities, and converting required query parameters.

Do not infer priority order solely from a converter being created as a Spring bean. The relationship between default converters, custom converters, and driver codecs depends on the active infrastructure.

| Infrastructure | Boundary to watch |
| --- | --- |
| Spring Data Commons | Provides shared abstractions and converters; does not dictate a single common storage format across all stores |
| Spring Data MongoDB | Mapping converter, custom conversions, and driver codecs may participate in different conversion paths |
| Spring Data JDBC | Must consider column types, driver, dialect, and the module's conversion mechanism |
| Spring Data JPA | Date/time mapping typically goes through the JPA provider and JDBC; Spring `Converter` does not replace JPA's `AttributeConverter` |
| HTTP/JSON | Serializers and deserializers have separate configuration; JSON format does not determine database format |

In particular, do not assume a driver's native date/time codecs use the same zone rules as Commons converters bridging `Date` and local types.

If migrating from one mechanism to another, inspect existing stored data and field semantics before changing configuration. A converter change can alter how legacy records are read even when the schema is unchanged.

## 11. Precision Is Part of the Contract

`Instant` and `LocalDateTime` can hold nanosecond fractions. That does not mean the store can also persist the entire fraction.

For example:

~~~text
Input value:          2025-01-15T02:00:00.123456789Z
After Date.from(...): 2025-01-15T02:00:00.123Z
~~~

Beyond the converter, column types and drivers may truncate or round fractional seconds according to their own rules.

Decide:

- What precision the API accepts.
- What precision persistence preserves.
- How to normalize before comparisons and queries.
- Whether precision loss during a round trip is acceptable.

If the storage contract uses milliseconds, the following example shows the corresponding comparison for an `Instant` value:

~~~java
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Date;

Instant source =
        Instant.parse("2025-01-15T02:00:00.123456789Z");

Instant restored = Date.from(source).toInstant();

boolean preservedAtMillis =
        restored.equals(source.truncatedTo(ChronoUnit.MILLIS));
~~~

Do not use this normalization to hide bugs if the business logic genuinely requires higher precision.

Precision also affects ordering. When multiple events share the same persisted timestamp, pagination needs a stable tie-breaker key, such as an ID aligned with the application's sorting contract.

## 12. Querying by Date Must Convert the Full Time Range

Suppose a user wants to view orders on `2025-01-15` in Vietnam time, while the system stores instants using `Instant`.

Compute a half-open interval:

~~~text
[startInclusive, endExclusive)
~~~

Example:

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

LocalDate requestedDate = LocalDate.of(2025, 1, 15);
ZoneId userZone = ZoneId.of("Asia/Ho_Chi_Minh");

Instant startInclusive =
        requestedDate.atStartOfDay(userZone).toInstant();

Instant endExclusive =
        requestedDate.plusDays(1).atStartOfDay(userZone).toInstant();
~~~

The two corresponding bounds:

~~~text
startInclusive = 2025-01-14T17:00:00Z
endExclusive   = 2025-01-15T17:00:00Z
~~~

Desired query condition:

~~~text
createdAt >= startInclusive
AND createdAt < endExclusive
~~~

Do not build the end-of-day bound using `23:59:59.999`. That ties query logic to a specific precision and easily misses records when precision changes.

Nor should you always compute `endExclusive` as `startInclusive` plus 24 hours. A calendar day in a region with offset transitions may not be exactly 24 hours long. Computing the start of the next day in the same zone accurately expresses "which local date it belongs to."

For derived queries, choose operators that accurately express `>=` and `<` as supported by the store. Do not assume a method containing `Between` shares the exact boundary contract of the required half-open interval.

After constructing the interval, still verify that the store's pipeline converts parameters under the same rules as the stored data.

## 13. Relationship with Repositories, Sorting, Projections, and Auditing

### 13.1. Repositories and Sorting

If ordering by actual points in time is required, the sort field should carry consistent instant semantics.

Comparing date/time strings with inconsistent formats or mixed offsets may not yield the same order as comparing `Instant`.

`Pageable` and `Sort` only describe the request. They cannot fix data that was interpreted with the wrong zone before being saved.

When timestamps can tie, specify a stable secondary sort order so pagination does not depend on arbitrary ordering among records sharing the same timestamp value.

### 13.2. Projections

A DTO with `LocalDateTime` while the entity has `Instant` needs an explicit zone convention for the conversion step.

Do not assume persistence converters will automatically apply to every projection constructor or every DTO mapping step. Depending on the projection type and store, the processing path may differ.

You can keep `Instant` in the data DTO and convert to a zone at the presentation boundary, or build the DTO in the user's zone using an explicitly configured mapper.

### 13.3. Auditing

Fields such as `createdAt` and `updatedAt` usually represent instants. `Instant` is a clear choice when the store supports the corresponding storage format.

Example declaration:

~~~java
import java.time.Instant;

import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedDate;

public class AuditedRecord {

    @CreatedDate
    private Instant createdAt;

    @LastModifiedDate
    private Instant updatedAt;
}
~~~

Annotations do not automatically enable all of auditing. You must configure the store's auditing infrastructure, time source, and related callbacks or listeners.

The time source should be controllable in tests:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock fixedClock = Clock.fixed(
        Instant.parse("2025-01-15T02:00:00Z"),
        ZoneOffset.UTC);

Instant now = fixedClock.instant();
~~~

If using Spring Data's `DateTimeProvider`, build the time source from `Clock` and configure that provider according to the module's auditing mechanism.

A fixed `Clock` controls "now." It does not automatically change `ZoneId.systemDefault()` inside another converter. Time source and zone interpretation remain two separate decisions.

### 13.4. Query by Example

Query by Example does not automatically interpret "within the user's day" as a time range.

A probe containing a specific timestamp or date-time still must follow the store's matcher and query capabilities. For date range requirements, choose a query API that supports explicit boundary conditions rather than expecting a converter to infer business intent.

## 14. Verifying Against the Data Contract

Verification must cover semantics, precision, and the actual persistence path.

| Scenario | What to verify |
| --- | --- |
| `Instant` going through `Date` | Preserves the instant at the specified millisecond precision |
| Writing and reading on two environments with different default zones | No out-of-contract shift in meaning occurs |
| `LocalDate` such as birth date | Date does not shift when display zone changes |
| Local time in a DST gap | Rejected or adjusted according to policy |
| Local time in a DST overlap | Explicit offset chosen or ambiguity reported |
| Writing an entity then reading back via repository | Store infrastructure actually uses the intended configuration |
| Querying by date | Correct zone and correct `>=`, `<` boundaries |
| Two timestamps colliding after precision reduction | Ordering and pagination remain stable per contract |
| Legacy records after changing converter | Read path remains valid or a data migration plan exists |
| JSON and database | Distinguish display formatting bugs from storage bugs |

A test that only calls `converter.convert(...)` does not prove the driver, mapping converter, and repository all work properly.

Conversely, if results only differ in the display string while epoch and `Instant` are identical, review the presentation layer before modifying stored data.

The code snippets in this lesson are illustrative examples to integrate into a project. They are not test execution reports or confirmations of a specific database configuration.

## 15. Diagnosing Common Issues

| Symptom | Possibilities to check | Direction to resolve |
| --- | --- | --- |
| Off by an exact number of hours between local machine and server | Default zone used when converting local types | Identify the business zone and actual converter path used |
| Birth date shifts backward or forward by one day | Calendar date encoded as timestamp then viewed in another zone | Restore calendar date contract and inspect store mapping |
| Nanosecond fraction lost | Went through `Date` or lower-precision storage type | Define precision and check actual persisted value |
| Some appointment times shift to another hour | DST gap resolution policy | Check zone rules and input acceptance policy |
| Two appointments have the same local time | DST overlap or missing offset | Store enough information to distinguish instants |
| Custom converter is not called | Not registered in right store or using another codec path | Check custom conversions config and mapping path |
| JSON is right but query is wrong | JSON layer and persistence use different rules | Separately inspect parameter conversion and stored data |
| Legacy records change display after deployment | Zone, converter, or read rule changed | Analyze legacy representation before fixing or migrating data |

Do not bulk-modify data based solely on an observation of "seven hours off." First determine whether the data currently stores the right instant displayed differently, or had the wrong zone attached at write time.

If zone semantics were never saved and no reliable source of truth remains, a new converter cannot recover the lost information automatically.

## 16. Knowledge Self-Check

**Why cannot LocalDateTime alone determine an Instant?**

Because it lacks a zone or offset. In regions with clock changes, even adding a zone still requires a policy for non-existent times or times with multiple valid offsets.

**Does Date store the user's time zone?**

No. `java.util.Date` holds an instant at millisecond precision. Printing the value may use the default zone without turning that zone into data stored inside `Date`.

**Does registering a converter in a ConversionService automatically change repositories?**

No. The persistence infrastructure must actually use that converter via the module and store's mechanism.

**Why must both the read direction and write direction be tested?**

Because the two directions may use different zones, lose precision, or drop offset and zone information. Having two converters does not mean every value is restored intact.

**Should every date/time value be stored in UTC?**

Choose based on meaning. Instants can be represented consistently with `Instant`. Birth dates, opening hours, and regional appointments carry different business information and require corresponding types and storage approaches.

**Why should date queries use the start of the next day instead of adding 24 hours?**

Because the question is based on a calendar date in a zone. The length of a day on the timeline can change when offsets change.

**How does this lesson apply to Spring Data Commons?**

Use shared converters to understand and control value transformations; use store configuration to connect those conversions to persistence. Before relying on repositories, sorting, projections, or auditing, clearly define the temporal semantics, zone source, and precision preserved across the entire data path.