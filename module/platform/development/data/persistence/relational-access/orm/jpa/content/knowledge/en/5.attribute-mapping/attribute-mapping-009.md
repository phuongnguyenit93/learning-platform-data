# Mapping Date and Time According to Java and SQL Type Semantics

In Java applications using Jakarta Persistence (JPA), date and time data types determine far more than display formatting. They define **what a value means**, whether it pinpoints a unique instant on the timeline, and what information the database must store to read that exact value back accurately.

For example, a birth date **1998-11-15**, store opening time **08:30**, an appointment at **09:00 on June 20 in Hanoi**, and a recorded transaction timestamp **2026-11-15T02:00:00Z** all involve time, yet cannot be modeled with a single Java type while preserving accurate semantics.

In JPA, the choice typically spans three layers:

1. **Java type** semantics: a calendar date, time of day, local date-time, absolute instant, offset, or time zone region?
2. **SQL column type** storage: `DATE`, `TIME`, `TIMESTAMP`, `TIMESTAMP WITH TIME ZONE`, or a specialized format?
3. **JPA provider, JDBC driver, and DBMS** translation across the Java–SQL boundary, especially concerning time zones, precision, and daylight saving time (DST) rules.

Choose the type by business semantics first, and then decide on the JPA mapping and SQL schema. Looking only at type names and picking a similarly named column is rarely enough.

## 1. Classifying Temporal Values by Semantics

| Business Question | Example Value | Usually Suitable Java Type | What Must Be Preserved |
| --- | --- | --- | --- |
| What is the birth date or holiday? | 1998-11-15 | `LocalDate` | Calendar date, no time or time zone |
| What time does the store open daily? | 08:30 | `LocalTime` | Wall-clock time, not tied to a date |
| User enters an appointment by local clock? | 2027-04-20 09:00 | `LocalDateTime` | Local date and time |
| Exactly when did an event occur? | 2026-11-15T02:00:00Z | `Instant` | An absolute point on the timeline |
| What timestamp with UTC offset was entered? | 2026-11-15T09:00:00+07:00 | `OffsetDateTime` | Date, time, and specific offset |
| Schedule at 09:00 in which geographic region? | 09:00, Asia/Ho_Chi_Minh | `LocalDateTime` + `ZoneId` | Local time and regional time zone rules |
| Exactly how long is an interval? | 90 minutes | `Duration` | Length based on seconds/nanoseconds |
| How many months is a billing cycle? | 3 months | `Period` | Calendar-based span, not fixed seconds |

**Two most important categories:**

- **Local/civil time:** represents what appears on a calendar and clock at a place, not necessarily specifying a unique instant on the timeline.
- **Instant/absolute time:** represents a single point in time; can be rendered into many time zones for display without changing the actual event.

For instance, `LocalDateTime.of(2027, 4, 20, 9, 0)` on its own **does not specify** 09:00 in Vietnam, Japan, or Germany. Conversely, `Instant.parse("2027-04-20T02:00:00Z")` pinpoints one instant; rendered in Vietnam it is 09:00 if the time zone rules at that moment correspond to UTC+07:00.

## 2. Primary Types in `java.time`

Since Java 8, the `java.time` API provides **immutable**, semantically named types that are far safer than legacy handling based on `java.util.Date` and `Calendar`. These are normally the preferred choice for new Java code.

### 2.1. `LocalDate` — Calendar Date Only

~~~java
import java.time.LocalDate;

LocalDate birthday = LocalDate.of(1998, 11, 15);
LocalDate dueDate = LocalDate.parse("2027-03-31");

System.out.println(birthday);  // 1998-11-15
~~~

`LocalDate` holds year, month, and day. It **has no time, offset, or time zone**. Data like birth dates, contract effective dates, invoice dates, or holidays belong here.

Do not convert a birth date into an `Instant` just to store it. Choosing midnight in one time zone and displaying it in another can shift the date to the previous or next day.

### 2.2. `LocalTime` — Wall-Clock Time, No Date

~~~java
import java.time.LocalTime;

LocalTime openingTime = LocalTime.of(8, 30);
LocalTime closingTime = LocalTime.of(21, 0);
~~~

`LocalTime` suits opening hours, daily recurring shift start times, or rules like "until 17:00 every day". It is insufficient to pinpoint an absolute instant because it lacks a date and time zone.

For store hours at a specific location, the application may also need to store the store's `ZoneId` and applicable date rules to compute concrete instants.

### 2.3. `LocalDateTime` — Date and Time on a Local Clock

~~~java
import java.time.LocalDateTime;

LocalDateTime appointment =
        LocalDateTime.of(2027, 4, 20, 9, 0);
~~~

`LocalDateTime` holds year, month, day, hour, minute, and fractional seconds, yet **contains no offset or time zone**. Thus it suits local appointments, user-entered calendar items, or legacy system data whose time is defined in "local time".

Do not treat every `LocalDateTime` as UTC. The convention "just store `LocalDateTime` and assume it means UTC" is only an **out-of-type convention**; if not enforced consistently, it easily causes bugs across multi-server, multi-region deployments.

### 2.4. `Instant` — A Point on the Timeline

~~~java
import java.time.Instant;

Instant createdAt = Instant.now();
Instant eventAt = Instant.parse("2026-11-15T02:00:00Z");
~~~

`Instant` represents an absolute point in time as seconds/nanoseconds from the epoch. It does not inherently carry a display time zone, though it can be projected into a zone's date and time:

~~~java
import java.time.ZoneId;
import java.time.ZonedDateTime;

ZonedDateTime localView =
        eventAt.atZone(ZoneId.of("Asia/Ho_Chi_Minh"));
~~~

For `createdAt`, `updatedAt`, transaction timestamps, or system markers, `Instant` usually expresses intent best. However, **direct mapping support for `Instant`** and its exact SQL type must be verified against the Jakarta Persistence version, provider, and DBMS used by the project; do not assume all JPA generations handle it identically.

### 2.5. `OffsetDateTime` and `OffsetTime` — Carrying a UTC Offset

~~~java
import java.time.OffsetDateTime;
import java.time.OffsetTime;

OffsetDateTime paidAt =
        OffsetDateTime.parse("2026-11-15T09:00:00+07:00");

OffsetTime callTime = OffsetTime.parse("09:00:00+07:00");
~~~

`OffsetDateTime` includes date-time and a **fixed offset from UTC**, such as `+07:00` or `-05:00`. Because it has both date and offset, it uniquely identifies an `Instant`:

~~~java
Instant sameInstant = paidAt.toInstant();
// 2026-11-15T02:00:00Z
~~~

`OffsetTime` has time and offset without a date. It cannot identify an `Instant`, nor does it represent full DST rules of a geographic region. `TIME WITH TIME ZONE` is also not uniformly supported across DBMSs, so evaluate portability before using it in mappings.

### 2.6. `ZonedDateTime` and `ZoneId` — Regional Rules

~~~java
import java.time.ZoneId;
import java.time.ZonedDateTime;

ZoneId zone = ZoneId.of("Europe/Berlin");
ZonedDateTime meeting = ZonedDateTime.of(
        2027, 1, 15, 10, 0, 0, 0, zone);
~~~

A `ZoneId` like `Europe/Berlin` or `Asia/Ho_Chi_Minh` points to **historical and future rules** for offsets and DST. By contrast, `+01:00` is merely an offset and does not say when a region switches to `+02:00`.

A SQL column named `TIMESTAMP WITH TIME ZONE` **does not guarantee preserving the original `ZoneId`**. Many DBMSs normalize values to an absolute instant or store offsets via their own mechanisms. If you need to know which zone the user picked for scheduling future events, store the **IANA `ZoneId` string in a separate column**.

## 3. SQL Types: Similar Names, Different Semantics

Common SQL types:

| SQL Column Type | Value to Represent | Suggested Java Type | Warning |
| --- | --- | --- | --- |
| `DATE` | Calendar date | `LocalDate` | No time or time zone attached |
| `TIME [WITHOUT TIME ZONE]` | Time of day | `LocalTime` | Does not identify an instant |
| `TIMESTAMP [WITHOUT TIME ZONE]` | Local date-time | `LocalDateTime` | Lacks information to determine UTC |
| `TIMESTAMP WITH TIME ZONE` | Date-time with instant/offset semantics per DBMS | `OffsetDateTime` or `Instant` if supported by provider | DBMS may normalize and discard original offset/ZoneId |
| `TIME WITH TIME ZONE` | Time and offset | `OffsetTime` if stack supports it | Limited portability, lacks date-based regional rules |
| `BIGINT` storing epoch | Seconds/milliseconds/nanoseconds per app convention | `Instant` via converter | Must standardize unit and precision; DB does not treat it as date/time |
| `VARCHAR` storing ZoneId | Region name like `Asia/Ho_Chi_Minh` | `String` or `ZoneId` via converter | Must validate zone IDs; not equivalent to an offset |

The mappings above reflect **design intent**, not a guarantee that the provider automatically chooses the right SQL type. Default mappings, dialects, Jakarta Persistence version, JDBC driver, and DBMS capabilities all influence the actual column type.

### Specifically: `TIMESTAMP` Does Not Imply "UTC" or "Local" Without Context

Consider two strings:

~~~text
2026-11-15 09:00:00
2026-11-15T09:00:00+07:00
~~~

The first has only date and time. The second specifies an instant of `2026-11-15T02:00:00Z`. If a column only keeps `2026-11-15 09:00:00`, the program cannot automatically infer the `+07:00` offset when reading it back.

Conversely, a timezone-aware timestamp column may preserve the **same absolute instant** yet format results in the database session's time zone. Thus, differing display output does not necessarily mean wrong storage; compare by instant when verifying instant data.

## 4. Differences Across Database Management Systems

Do not treat SQL type names as strictly equivalent across every database.

### PostgreSQL

PostgreSQL has two easily confused types:

- `timestamp without time zone`: retains date and time components; does not automatically record a time zone.
- `timestamp with time zone` (alias `timestamptz`): represents an instant in time and renders it in the session's time zone; **does not preserve the original IANA zone name or original offset as separate data**.

For example, the two representations below indicate the exact same instant:

~~~text
2026-11-15T09:00:00+07:00
2026-11-15T02:00:00Z
~~~

Stored into `timestamptz`, they are equivalent instants. You cannot ask that column to remember that the user entered `+07:00`.

### MySQL

MySQL provides `DATE`, `TIME`, `DATETIME`, and `TIMESTAMP`. `DATETIME` suits date-time without a time zone; `TIMESTAMP` performs conversion according to the session time zone on write/read. Value range limits, precision, and conversion rules depend on version and configuration. Do not assume `DATETIME` equals PostgreSQL's `timestamptz`.

### SQL Server, Oracle, and Other Systems

SQL Server has `datetimeoffset` which can store an offset, whereas Oracle has `TIMESTAMP WITH TIME ZONE` and `TIMESTAMP WITH LOCAL TIME ZONE` with distinct behaviors. Some systems use strings or numbers instead of rich timestamp types. Therefore, **preserving local date/time, preserving instant, preserving offset, and preserving `ZoneId`** are four requirements that must be evaluated separately.

In projects targeting multiple DBMSs or planning database switches, check exact compatibility via dialect docs, provider mappings, and corresponding schema migrations.

## 5. JPA Mapping Example: Each Attribute with Its Own Semantics

Suppose a service appointment booking system stores:

- Price effective date (calendar date).
- Daily registration cutoff time on the branch's wall clock.
- Local start date and time seen by the user locally.
- Branch time zone ID.
- Actual start instant for comparisons, sorting, and sending notifications.

An entity can be designed as follows:

~~~java
package com.example.persistence;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.LocalTime;
import java.time.OffsetDateTime;

@Entity
@Table(name = "service_appointments")
public class ServiceAppointment {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    // Calendar date: no time zone attached.
    @Column(name = "price_effective_date", nullable = false)
    private LocalDate priceEffectiveDate;

    // Recurring time on branch clock.
    @Column(name = "daily_cutoff", nullable = false)
    private LocalTime dailyCutoff;

    // Local date and time selected by customer.
    @Column(name = "start_local", nullable = false)
    private LocalDateTime startLocal;

    // Geographic zone used to interpret startLocal.
    @Column(name = "zone_id", nullable = false, length = 64)
    private String zoneId;

    // Instant for system-wide comparison, normalized to UTC.
    @Column(name = "starts_at", nullable = false)
    private OffsetDateTime startsAt;

    protected ServiceAppointment() {
    }

    public ServiceAppointment(
            LocalDate priceEffectiveDate,
            LocalTime dailyCutoff,
            LocalDateTime startLocal,
            String zoneId,
            OffsetDateTime startsAt) {
        this.priceEffectiveDate = priceEffectiveDate;
        this.dailyCutoff = dailyCutoff;
        this.startLocal = startLocal;
        this.zoneId = zoneId;
        this.startsAt = startsAt;
    }

    public Long getId() {
        return id;
    }

    public LocalDateTime getStartLocal() {
        return startLocal;
    }

    public String getZoneId() {
        return zoneId;
    }

    public OffsetDateTime getStartsAt() {
        return startsAt;
    }
}
~~~

All mapping annotations are placed on fields, matching JPA **field access** since `@Id` is on a field. Fields `LocalDate`, `LocalTime`, and `LocalDateTime` carry their corresponding semantics. `OffsetDateTime` expresses an instant with offset; the program chooses the UTC offset to standardize writes.

Example DDL in **PostgreSQL**:

~~~sql
CREATE TABLE service_appointments (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    price_effective_date DATE NOT NULL,
    daily_cutoff TIME WITHOUT TIME ZONE NOT NULL,
    start_local TIMESTAMP WITHOUT TIME ZONE NOT NULL,
    zone_id VARCHAR(64) NOT NULL,
    starts_at TIMESTAMP WITH TIME ZONE NOT NULL
);

CREATE INDEX idx_service_appointments_starts_at
    ON service_appointments(starts_at);
~~~

**DDL is part of the design decision.** Merely writing `@Column(name = "starts_at")` does not guarantee the provider automatically creates a `TIMESTAMP WITH TIME ZONE` column across every DBMS. Projects should manage schemas via migrations and verify actual mappings/dialects. If the provider does not support mapping `OffsetDateTime` as desired, configure or write a converter suited to the stack in use.

### Creating Appointments with Controlled Conversion

For a local date-time, a time zone is required to determine the instant:

~~~java
import java.time.LocalDateTime;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.List;

ZoneId branchZone = ZoneId.of("Asia/Ho_Chi_Minh");
LocalDateTime localStart =
        LocalDateTime.of(2027, 4, 20, 9, 0);

List<ZoneOffset> validOffsets =
        branchZone.getRules().getValidOffsets(localStart);

if (validOffsets.size() != 1) {
    throw new IllegalArgumentException(
            "Local time is invalid or ambiguous due to DST");
}

OffsetDateTime startAtUtc = OffsetDateTime
        .of(localStart, validOffsets.get(0))
        .withOffsetSameInstant(ZoneOffset.UTC);

System.out.println(startAtUtc);
// 2027-04-20T02:00Z (under current Asia/Ho_Chi_Minh rules)
~~~

For locations whose offset does not change in the example timeframe, the result is straightforward. Yet checking `validOffsets` becomes essential when the product expands to regions with DST. If the list has 0 elements, the local time falls inside a skipped gap when clocks spring forward. If it has 2 offsets, the local time occurs twice when clocks fall back. The application must have an explicit policy for those cases.

Do not use `ZoneId.systemDefault()` to implicitly guess a customer's or location's time zone, because server time zones can differ between development, containers, and production.

## 6. Timezone Semantics: Offset vs. Time Zone Region

Suppose a store in a DST region offers a daily schedule at 09:00. In winter the offset may be `+01:00`, while in summer it is `+02:00`.

If you only store:

~~~text
09:00 +01:00
~~~

the application has no idea when to switch to `+02:00`. You must store the region identifier, e.g.:

~~~text
local_time = 09:00
zone_id    = Europe/Berlin
~~~

When computing a session on a specific date, combine `LocalDate`, `LocalTime`, and `ZoneId` to determine the right offset for that date:

~~~java
import java.time.LocalDate;
import java.time.LocalTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;

LocalDate serviceDate = LocalDate.of(2027, 7, 10);
LocalTime localTime = LocalTime.of(9, 0);
ZoneId zone = ZoneId.of("Europe/Berlin");

ZonedDateTime scheduled =
        ZonedDateTime.of(serviceDate, localTime, zone);

System.out.println(scheduled.toInstant());
~~~

A record may need to retain **both forms**:

- `start_local` + `zone_id` to preserve the intent "09:00 local time in Berlin".
- `starts_at` (instant) to sort jobs, trigger notifications, or compare events across regions.

Storing both introduces an **invariant synchronization** requirement: whenever the user updates the time or zone, the instant must be recalculated. Moreover, if a government changes time zone rules in the future for distant scheduled appointments, the application must decide whether to recompute the instant under new rules or keep the locked instant. That is a **business rule**, not something JPA decides on its own.

## 7. DST: Non-Existent Times and Duplicate Times

In regions with daylight saving time, clocks can jump from 01:59 to 03:00 or fall back from 02:59 to 02:00. Consequently:

- **Gap:** local time 02:30 may not exist at all.
- **Overlap:** local time 02:30 may occur twice with two different offsets.

Thus, converting `LocalDateTime` to `Instant` is not always a uniquely deterministic operation given only an IANA zone. The snippet below expresses a policy **accepting only unambiguous times**:

~~~java
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.List;

public static Instant resolveUnambiguous(
        LocalDateTime local,
        ZoneId zone) {
    List<ZoneOffset> offsets =
            zone.getRules().getValidOffsets(local);

    if (offsets.isEmpty()) {
        throw new IllegalArgumentException(
                "Time does not exist in the selected zone");
    }
    if (offsets.size() > 1) {
        throw new IllegalArgumentException(
                "Ambiguous time: an explicit offset must be chosen");
    }
    return local.toInstant(offsets.get(0));
}
~~~

If business rules want to push gap times forward to a valid instant or prefer the earlier/later offset during an overlap, document that policy explicitly and communicate it to users. `LocalDateTime.atZone(zone)` has its own gap/overlap resolution rules; using it without understanding those rules can schedule appointments differently from what users expect.

**A calendar day is not always exactly 24 hours in instant duration.** Days in DST zones can last 23 or 25 hours. That impacts "for this day" report queries and day addition.

## 8. Filtering Events by Local Calendar Day

Suppose a table stores absolute instants in `starts_at`, yet users want to view all appointments for **2027-04-20 in the branch's local time**.

Do not convert to UTC and always add 24 hours. Instead, compute the **start of this day and the start of the next day in the same time zone**:

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

LocalDate selectedDate = LocalDate.of(2027, 4, 20);
ZoneId branchZone = ZoneId.of("Asia/Ho_Chi_Minh");

Instant fromInclusive =
        selectedDate.atStartOfDay(branchZone).toInstant();

Instant toExclusive =
        selectedDate.plusDays(1)
                .atStartOfDay(branchZone)
                .toInstant();
~~~

Use a **half-open range** condition (closed start, open end):

~~~sql
SELECT *
FROM service_appointments
WHERE starts_at >= :from_inclusive
  AND starts_at <  :to_exclusive
ORDER BY starts_at;
~~~

In JPQL, if the entity stores instants as `OffsetDateTime`, construct boundaries with the matching type:

~~~java
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.List;

OffsetDateTime from = fromInclusive.atOffset(ZoneOffset.UTC);
OffsetDateTime to = toExclusive.atOffset(ZoneOffset.UTC);

List<ServiceAppointment> items = em.createQuery(
        "SELECT a FROM ServiceAppointment a "
      + "WHERE a.startsAt >= :from AND a.startsAt < :to "
      + "ORDER BY a.startsAt",
        ServiceAppointment.class)
    .setParameter("from", from)
    .setParameter("to", to)
    .getResultList();
~~~

This query avoids depending on fractional-second precision at end-of-day and can utilize an index on `starts_at`. It also handles 23- or 25-hour DST days accurately when day boundaries are computed in `ZoneId` before converting to instants.

Queries like `DATE(starts_at) = ...` can force the database to convert every row or prevent normal index usage. When local-day rules are required, specify the zone explicitly and query with an instant range.

## 9. Legacy Mapping: `java.util.Date`, `Calendar`, and `@Temporal`

Older JPA projects often use `java.util.Date` or `java.util.Calendar`. In legacy code, the `@Temporal` annotation tells JPA the intended SQL mapping:

~~~java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Temporal;
import jakarta.persistence.TemporalType;
import java.util.Date;

@Entity
public class LegacyRecord {
    @Id
    private Long id;

    @Temporal(TemporalType.DATE)
    @Column(name = "business_date")
    private Date businessDate;

    @Temporal(TemporalType.TIME)
    @Column(name = "cutoff_time")
    private Date cutoffTime;

    @Temporal(TemporalType.TIMESTAMP)
    @Column(name = "created_at")
    private Date createdAt;

    protected LegacyRecord() {
    }
}
~~~

Meaning of values:

| `TemporalType` | Time Kind to Map | Common Corresponding SQL Type |
| --- | --- | --- |
| `DATE` | Date portion | `DATE` |
| `TIME` | Time portion | `TIME` |
| `TIMESTAMP` | Date and time | `TIMESTAMP` |

`java.util.Date` fundamentally represents an epoch instant, yet with `@Temporal(DATE)` or `@Temporal(TIME)` only one part of the information is represented in the column. Conversions can be affected by time zones and JDBC, making legacy types much easier to confuse than `LocalDate` / `LocalTime`.

**Do not apply `@Temporal` to `LocalDate`, `LocalTime`, `LocalDateTime`, or `OffsetDateTime`.** `java.time` types already carry temporal semantics in their own names and structures; mapping is handled by JPA/the provider per data type. Using `@Temporal` with `java.time` is misuse and may be rejected by the provider.

Classes like `java.sql.Date`, `java.sql.Time`, and `java.sql.Timestamp` may still appear in JDBC or legacy codebases. For new JPA code, generally prefer `java.time` and convert to legacy types only at integration boundaries when truly necessary.

## 10. Converting Between `java.time` and SQL Types

### 10.1. Converting `LocalDateTime` to `Instant` Requires a Timezone Rule

Semantically invalid without zone information:

~~~java
LocalDateTime local = LocalDateTime.of(2027, 4, 20, 9, 0);
// Cannot uniquely determine an Instant from local alone.
~~~

Valid when given a `ZoneId` and DST resolution policy:

~~~java
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
Instant instant = local.atZone(zone).toInstant();
~~~

The second snippet suits local data in regions without ambiguous DST at the chosen time; for regions with DST, apply the policy explained in section 7.

### 10.2. Converting `Instant` to Display Time Must Specify a Zone

~~~java
Instant eventAt = Instant.parse("2026-11-15T02:00:00Z");

LocalDateTime inVietnam = LocalDateTime.ofInstant(
        eventAt, ZoneId.of("Asia/Ho_Chi_Minh"));

LocalDateTime inTokyo = LocalDateTime.ofInstant(
        eventAt, ZoneId.of("Asia/Tokyo"));
~~~

The two `LocalDateTime` values differ yet represent display views of the **same event**. Do not overwrite an instant with a local time and discard the display zone.

### 10.3. Avoid Implicit Casting via Server Timezone

Some legacy code uses `Timestamp.valueOf(localDateTime)`, `Date.from(instant)`, or converts via `Calendar`. Each conversion makes its own assumptions and interpretations, especially across the Java/JDBC boundary. When converting temporal data:

1. Determine whether the value contains an instant.
2. Specify an explicit time zone whenever translating between local time and instant.
3. Avoid letting the JVM default time zone act as an invisible business rule.
4. Ensure JDBC binders/readers and the provider use compatible rules.

## 11. Storing `ZoneId` with `AttributeConverter`

IANA regions must be persisted as business data when schedules are tied to locations. A simple and portable way across DBMSs is using a `VARCHAR` column for strings like `Asia/Ho_Chi_Minh`.

You can declare the entity field as `String` and parse `ZoneId` when used. If you want the domain model to hold `ZoneId` directly, define a converter:

~~~java
package com.example.persistence;

import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Converter;
import java.time.ZoneId;

@Converter
public class ZoneIdConverter
        implements AttributeConverter<ZoneId, String> {

    @Override
    public String convertToDatabaseColumn(ZoneId zone) {
        return zone == null ? null : zone.getId();
    }

    @Override
    public ZoneId convertToEntityAttribute(String dbValue) {
        return dbValue == null ? null : ZoneId.of(dbValue);
    }
}
~~~

Usage in an entity:

~~~java
import jakarta.persistence.Column;
import jakarta.persistence.Convert;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import java.time.ZoneId;

@Entity
public class Branch {
    @Id
    private Long id;

    @Convert(converter = ZoneIdConverter.class)
    @Column(name = "zone_id", nullable = false, length = 64)
    private ZoneId zoneId;

    protected Branch() {
    }
}
~~~

A converter alters the **representation when writing/reading the column**; it does not turn a `VARCHAR` column into a DBMS timezone type nor automatically validate location business rules. If you need to preserve the exact offset entered by a user, store that information **separately** from `ZoneId`, since multiple offset or zone strings can map to the same instant.

### Case When Storing `Instant` as a Number

Some systems do not use timestamp columns for absolute instants, instead storing epoch milliseconds in `BIGINT`. You can implement a converter for `Instant`:

~~~java
import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Converter;
import java.time.Instant;

@Converter
public class InstantEpochMillisConverter
        implements AttributeConverter<Instant, Long> {

    @Override
    public Long convertToDatabaseColumn(Instant instant) {
        return instant == null ? null : instant.toEpochMilli();
    }

    @Override
    public Instant convertToEntityAttribute(Long value) {
        return value == null ? null : Instant.ofEpochMilli(value);
    }
}
~~~

Apply it explicitly with `@Convert(converter = InstantEpochMillisConverter.class)` on the target field. This is a **specific architectural decision** with trade-offs:

- Easy to represent timezone-independent instants.
- Must standardize on milliseconds; never mix with seconds.
- Loses sub-millisecond precision; `Instant` values with nanoseconds cannot round-trip intact.
- SQL time functions and human inspection/debugging of the column become less natural than native timestamps.
- Epoch values in a `BIGINT` column carry no inherent timezone or format semantics.

If the database offers a suitable timestamp type and the provider supports it consistently, using the native type is usually easier to operate.

## 12. Precision: Java Nanoseconds, SQL May Only Have Microseconds

Many `java.time` classes have nanosecond precision (9 digits), yet SQL columns and drivers may support lower precision:

~~~java
import java.time.Instant;

Instant value =
        Instant.parse("2026-11-15T02:00:00.123456789Z");
~~~

If the database stores at most microseconds, the value read back may only correspond to `.123456` or be rounded according to DBMS policy. **Do not assume all nine digits are preserved**.

For instance, PostgreSQL allows specifying timestamp precision:

~~~sql
CREATE TABLE processing_events (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    occurred_at TIMESTAMP(6) WITH TIME ZONE NOT NULL
);
~~~

`TIMESTAMP(6)` expresses fractional-second precision down to microseconds; Java mappings must tolerate this limit. If a use case genuinely requires nanosecond precision, verify DBMS capability or pick a different storage model.

Avoid comparing newly written and reloaded timestamps with strict equality if the storage path can alter precision. For timestamps used as business keys, uniqueness conditions, or pagination cursors, standardize precision across schema and application layers from the start.

## 13. Temporal Data Types and JPQL Queries

JPA allows temporal fields in entity queries. Suppose `ServiceAppointment.startsAt` is `OffsetDateTime`:

~~~java
OffsetDateTime begin =
        OffsetDateTime.parse("2026-11-15T00:00:00Z");
OffsetDateTime end =
        OffsetDateTime.parse("2026-11-16T00:00:00Z");

List<ServiceAppointment> result = em.createQuery(
        "SELECT a FROM ServiceAppointment a "
      + "WHERE a.startsAt >= :begin AND a.startsAt < :end",
        ServiceAppointment.class)
    .setParameter("begin", begin)
    .setParameter("end", end)
    .getResultList();
~~~

In this example, `begin` and `end` are **UTC instant boundaries**. If the real goal is a day in a local time zone, recalculate boundaries by zone as in section 8.

For effective dates without time, use `LocalDate`:

~~~java
LocalDate targetDay = LocalDate.of(2027, 1, 1);

List<ServiceAppointment> matches = em.createQuery(
        "SELECT a FROM ServiceAppointment a "
      + "WHERE a.priceEffectiveDate = :day",
        ServiceAppointment.class)
    .setParameter("day", targetDay)
    .getResultList();
~~~

Do not manually concatenate ISO strings into JPQL. Use bound parameters so the provider/driver applies the right data types, avoiding manual date formatting and format mismatches.

### Filtering by Date When the Column Stores a Timestamp

If the column stores an instant, do not simply extract the date after converting to the database's default time zone and compare it with a user-selected date. Both sides may be using different zones.

A clear solution is converting the target date into a two-instant range and using range comparisons. This also avoids relying on vendor-specific SQL date functions across DBMSs.

## 14. Who Is the Time Source: JVM or DBMS?

There are at least two ways to assign record creation time:

~~~java
Instant createdAt = Instant.now();   // JVM clock.
~~~

or:

~~~sql
created_at TIMESTAMP WITH TIME ZONE
    DEFAULT CURRENT_TIMESTAMP
~~~

The first reads time from the machine running the application; the second follows the semantics of the DBMS time function. They can differ due to:

- System clock skew or synchronization drift.
- Execution timing within the transaction.
- Precision and rounding rules.
- Semantics of DBMS functions like `CURRENT_TIMESTAMP` versus wall time per statement.

The application must choose the time source explicitly per use case. For auditing and ordering, synchronize infrastructure clocks and distinguish **request time**, **write time**, and **commit time**. JPA cannot guarantee those values always coincide.

A JPA annotation or callback filling time, such as `@PrePersist`, only triggers along the corresponding entity lifecycle; it is not proof of exact commit time. Database triggers and defaults must also be accounted for if data can be written outside the JPA application.

## 15. When Must Local Time, Instant, and Timezone All Be Stored?

You do not always need all three values. Look at the business commitment:

| Problem | Primary Storage Choice | Is Time Zone Needed? |
| --- | --- | --- |
| Birth date | `LocalDate` / `DATE` | No |
| Fixed daily store opening time | `LocalTime` / `TIME` | Yes if computing actual instants across multiple zones |
| Date-time customer books at a branch | `LocalDateTime` + `ZoneId` code | Yes |
| Creation timestamp for auditing | `Instant` or UTC-normalized `OffsetDateTime` | No need to store original ZoneId if only instant matters |
| Transaction time requiring original input offset | Instant and original offset in separate columns, or verified DBMS-supported model | May need both offset and instant |
| Weekly 09:00 meeting in regional time | Recurrence rule, local time, `ZoneId` | Yes; compute each occurrence on the calendar |
| Payment deadline "end of day at branch" | `LocalDate` + `ZoneId`; cutoff rule | Yes to compute expiration instant |

**Future schedules** are especially sensitive to time zone rule changes. Keeping only a precomputed instant from booking time means a future DST law change can shift the displayed time away from 09:00 local time. Keeping only local time without `ZoneId` leaves the application unable to reconstruct a stable instant. The right model stems from the requirement: **preserve the exact instant or preserve the exact wall-clock time in that region?**

## 16. Common Mapping Mistakes

### Mistake 1: Using `LocalDateTime` for Audit Timestamps While Assuming It Means UTC

`LocalDateTime` carries no UTC marker. If application instances run in different time zones or JDBC configurations differ, conversions can become inconsistent.

**Resolution:** use `Instant` or `OffsetDateTime` per provider/DBMS capability, normalize to UTC at system boundaries, and define suitable SQL types.

### Mistake 2: Using `Instant` for Birthdays

A birth date is a calendar value, not a moment in time. The same instant can fall on two different dates depending on time zone.

**Resolution:** `LocalDate` and `DATE` column.

### Mistake 3: Believing `TIMESTAMP WITH TIME ZONE` Automatically Saves User Zone Names

On several DBMSs, the value is normalized to an instant; the original `ZoneId` and input offset may be lost.

**Resolution:** store `ZoneId` or the original offset in a separate column when business rules require it.

### Mistake 4: Using the Server's Timezone to Convert Appointments

The application runtime might be in UTC while customers are in Vietnam. A 09:00 appointment can shift to 16:00 or another unintended value.

**Resolution:** pass `ZoneId` from the branch/user rather than relying on `systemDefault`.

### Mistake 5: Adding 24 Hours to Find Local End-of-Day

A day with DST can have 23 or 25 hours. When filtering a single day, adding 24 hours can drop or include extra events.

**Resolution:** compute start-of-day and start-of-next-day in the same zone.

### Mistake 6: Putting `@Temporal` on `java.time` Types

`@Temporal` belongs to the legacy `Date`/`Calendar` model, not for choosing DATE/TIME/TIMESTAMP on `LocalDate`/`LocalTime`/`LocalDateTime`.

**Resolution:** use semantically matching `java.time` types and verify JPA/provider mappings.

### Mistake 7: Treating `@Column(columnDefinition = "...")` as a Portability Guarantee

`columnDefinition` contains database-specific SQL DDL, which can vary across PostgreSQL, MySQL, SQL Server, and Oracle.

**Resolution:** manage schemas via DBMS-specific migrations, using `columnDefinition` only when intentionally accepting dialect dependency.

### Mistake 8: Storing Epoch Values Without Documenting Units

The value `1731655200` may be epoch seconds, whereas `1731655200000` is milliseconds. Mixing up the two units causes huge discrepancies.

**Resolution:** name columns like `created_at_epoch_ms`, document precision, and write a consistent converter.

### Mistake 9: Truncating Precision Yet Comparing Raw Nanoseconds

Writing to a precision-6 timestamp and reading back does not preserve all 9 Java digits.

**Resolution:** align precision across API, database, and comparison logic.

### Mistake 10: Updating Local Time Without Updating Instant

If an entity holds `start_local`, `zone_id`, and `starts_at`, changing one value without recalculating the dependent ones creates inconsistent data.

**Resolution:** encapsulate updates in a single business method with clear transaction boundaries; consider computing derived fields rather than duplicating storage if query performance does not demand it.

## 17. Temporal Mapping Design Workflow

When adding a new temporal attribute to an entity, follow this sequence:

1. **Restate business meaning.** Is the value a calendar date, wall-clock time, local timestamp, instant, or recurring schedule?
2. **Identify the timezone owner.** User's zone, branch's zone, organization's zone, or system zone?
3. **Select Java type.** Prefer `LocalDate`, `LocalTime`, `LocalDateTime`, `Instant`, or `OffsetDateTime` per semantics; add `ZoneId` when needed.
4. **Select actual SQL column.** Explicitly specify DATE/TIME/TIMESTAMP and DBMS `WITH TIME ZONE` behavior; specify precision.
5. **Verify JPA/provider/JDBC support.** Different Jakarta Persistence versions and dialects may map advanced types differently.
6. **Design DST and conversion rules.** Do not let the server's time zone decide on behalf of business logic.
7. **Define query patterns.** For instants within a local day, use `[startOfDay, nextStartOfDay)` ranges.
8. **Define display and API transport.** Use ISO 8601 and include explicit offsets or `ZoneId` when needed.
9. **Manage schemas and migrations.** Do not expect annotations to fix every column and constraint.
10. **Define edge cases.** DST transitions, non-existent/ambiguous times, precision, session time zone shifts, and legacy data.

In real development, these edge cases should be captured as integration tests against the exact target provider and database. This lesson describes mapping principles; detailed runtime behavior must be verified on the concrete stack.

## 18. Self-Practice Questions

**Question 1.** An HR system stores employee birth dates. Choose `Instant` or `LocalDate`?

**Hint:** a birth date is a calendar date, not an instant. Choose `LocalDate` paired with a `DATE` column.

**Question 2.** An API receives `2026-11-15T09:00:00+07:00`. Can the UTC instant be determined?

**Hint:** yes. Date-time plus offset suffices to convert to `2026-11-15T02:00:00Z`; `OffsetDateTime` represents this information accurately.

**Question 3.** An appointment is displayed as 09:00 in Berlin on a future date. Is storing `LocalDateTime` alone sufficient?

**Hint:** not sufficient to determine the instant; an IANA zone and gap/overlap handling rules are required where applicable.

**Question 4.** A PostgreSQL `timestamptz` column stores `09:00+07:00`. When queried in a UTC session it shows `02:00`. Is the data wrong?

**Hint:** both representations denote the same instant; `timestamptz` does not separately preserve the original offset.

**Question 5.** Why should data within a local day be queried with `>= startOfDay` and `< nextStartOfDay`?

**Hint:** avoids computing precision-dependent "end of day" values; the range also works cleanly on DST days that are not 24 hours long.

**Question 6.** Should `@Temporal(TemporalType.TIMESTAMP)` be placed on `LocalDateTime`?

**Hint:** no. `@Temporal` is for legacy `Date`/`Calendar` types in JPA, not for `java.time`.

**Question 7.** If a program stores `Instant` into `BIGINT`, what must be documented clearly?

**Hint:** epoch unit (seconds/milliseconds/...), precision, converter, and how every component reads it back.

**Question 8.** An order is created at 15:00 by the JVM clock yet the database default sets 15:00:01. Is this definitely a JPA bug?

**Hint:** no. The two time sources are captured at different moments, with clock drift and differing precision/semantics; decide on the authoritative time source and business meaning.

## Conclusion

**Proper date and time mapping starts with semantics, and only then moves to annotations and SQL column names.** `LocalDate` expresses a calendar date, `LocalTime` is wall-clock time, `LocalDateTime` is date-time without a zone, `Instant` is an absolute instant, and `OffsetDateTime` carries date-time plus offset. `ZoneId` carries geographic region rules that a fixed offset cannot replace.

JPA and providers connect Java types to SQL data, while the **DBMS, driver, and timezone configuration** govern critical read/write details. Pick matching column types, standardize precision, establish clear UTC and DST rules, store `ZoneId` when schedules belong to a location, and avoid implicit conversion through the server's time zone. That is the foundation for storing, querying, and displaying temporal data accurately across multi-user, multi-timezone, and multi-environment systems.
