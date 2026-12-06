# Instant, LocalDate, LocalDateTime, OffsetDateTime, and Time Zone Policies in Hibernate

## 1. Why Are Temporal Types Part of Data Design?

In Hibernate applications, temporal handling is not just about choosing a Java type or formatting strings. A temporal value also involves **business semantics**, **time zones**, **SQL column types**, **JDBC conversions**, **runtime environments**, and **daylight saving time (DST)** rules.

Four common `java.time` types carry distinct meanings:

- `Instant`: an **absolute point in time** on the UTC timeline.
- `LocalDate`: a **calendar date**, carrying no time of day and no time zone.
- `LocalDateTime`: **date + wall-clock time**, without knowing which time zone it belongs to.
- `OffsetDateTime`: **date + time + UTC offset** (for example `+07:00`), identifying an absolute point in time without containing full regional time zone rules.

Choosing the wrong type can lead to subtle bugs: displayed times shifting by hours when changing servers, scheduled appointments becoming wrong across DST transitions, the same event stored under conflicting interpretations, or data changing meaning after a database migration.

Example: a meeting takes place in Ho Chi Minh City at **09:00 on November 15, 2026**.

```text
Wall-clock time in Vietnam:   2026-11-15 09:00
Regional time zone:           Asia/Ho_Chi_Minh
UTC offset on that date:      +07:00
OffsetDateTime:               2026-11-15T09:00:00+07:00
Corresponding Instant:        2026-11-15T02:00:00Z
```

`LocalDateTime.of(2026, 11, 15, 9, 0)` **is not enough** to determine an `Instant`; you must know which region 09:00 refers to, or at least what offset applies at that time.

## 2. Distinguishing the Four `java.time` Types

| Java Type | Example Representation | Has Date? | Has Time? | Has Offset/Zone? | Uniquely Identifies a UTC Point in Time? |
|---|---|---|---|---|---|
| `Instant` | `2026-11-15T02:00:00Z` | Yes, relative to UTC | Yes | UTC is the reference frame | **Yes** |
| `LocalDate` | `2026-11-15` | Yes | No | No | **No** |
| `LocalDateTime` | `2026-11-15T09:00:00` | Yes | Yes | No | **No** |
| `OffsetDateTime` | `2026-11-15T09:00:00+07:00` | Yes | Yes | Offset `+07:00` | **Yes** |

### 2.1. `Instant` — Absolute Point in Time

`Instant` represents a point on the timeline, commonly formatted in ISO-8601 with a `Z` (UTC) suffix. `Instant` itself does not store a time zone name like `Asia/Ho_Chi_Minh` or a user's display format.

```java
import java.time.Instant;

Instant eventTime = Instant.parse("2026-11-15T02:00:00Z");

System.out.println(eventTime);
// 2026-11-15T02:00:00Z
```

Suitable use cases:

- `createdAt`, `updatedAt`, `lastLoginAt`, `processedAt`.
- Transaction times, events, logs, token expirations.
- Actual start or completion timestamps of a job.
- Searching, sorting, and measuring durations between points in time.

Two people in different time zones may view **two different local times** from the same `Instant`, yet the value still identifies the exact same event.

### 2.2. `LocalDate` — Calendar Date

`LocalDate` holds only year, month, and day:

```java
import java.time.LocalDate;

LocalDate serviceDate = LocalDate.of(2026, 11, 15);
```

Suitable use cases:

- Birthdays, anniversaries.
- Contract start dates defined by calendar rules.
- Holidays, business days, service booking dates.
- Business values where **time of day has no meaning**.

Do not convert a `LocalDate` into an `Instant` at UTC midnight if the business concept is actually a **date in a local time zone**. For instance, the business day November 15 in Vietnam begins at `2026-11-14T17:00:00Z`, not `2026-11-15T00:00:00Z`.

### 2.3. `LocalDateTime` — Date and Time Without a Time Zone

`LocalDateTime` holds a calendar date and wall-clock time without specifying a time zone:

```java
import java.time.LocalDateTime;

LocalDateTime wallTime =
        LocalDateTime.of(2026, 11, 15, 9, 0);
```

This value could mean 09:00 in Hanoi, Tokyo, New York, or elsewhere. Thus, it **does not represent a single global instant**.

Valid use cases:

- Planned local store opening times when stored **alongside a time zone ID**.
- Appointments entered as "November 15, 09:00 at branch X."
- Historical data where the schema intentionally stores wall-clock values without requiring UTC correlation.

If the business truly needs to know "when globally did this event happen," storing only `LocalDateTime` lacks essential data. You must know the appropriate `ZoneId`/offset or use `Instant`.

### 2.4. `OffsetDateTime` — Date and Time Plus UTC Offset

`OffsetDateTime` combines `LocalDateTime` and `ZoneOffset`:

```java
import java.time.OffsetDateTime;

OffsetDateTime submittedAt =
        OffsetDateTime.parse("2026-11-15T09:00:00+07:00");

System.out.println(submittedAt.toInstant());
// 2026-11-15T02:00:00Z
```

`+07:00` is the **UTC offset at that value**. It is not equivalent to a regional zone name such as `Asia/Ho_Chi_Minh`. Multiple locations share the same offset, and many regions change offsets seasonally.

`OffsetDateTime` fits when integrating with APIs sending offset timestamps, needing to know the offset supplied by the sender, or preserving the local clock time at submission. However, **the database and Hibernate's storage strategy determine whether the original offset is retained upon reading back**.

### 2.5. `ZonedDateTime` and `ZoneId` When Business Logic Is Region-Bound

Beyond the four main types, note:

- `ZoneId` describes a regional time zone, such as `Asia/Ho_Chi_Minh` or `America/New_York`.
- `ZonedDateTime` combines date/time, zone region, and the offset computed from time zone rules at that moment.

If an application sets up a **recurring schedule "09:00 daily in New York"**, an offset `-05:00` alone is insufficient because New York shifts to `-04:00` during DST. Store the local time rule alongside the zone region—such as `LocalTime`/`LocalDateTime` and `America/New_York`—and compute each occurrence according to time zone rules.

## 3. Conversion Example: One Point in Time, Multiple Representations

```java
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;

ZoneId vietnam = ZoneId.of("Asia/Ho_Chi_Minh");

Instant instant = Instant.parse("2026-11-15T02:00:00Z");

ZonedDateTime localView = instant.atZone(vietnam);
LocalDateTime wallClock = localView.toLocalDateTime();
OffsetDateTime withOffset = localView.toOffsetDateTime();

System.out.println(localView);
// 2026-11-15T09:00+07:00[Asia/Ho_Chi_Minh]

System.out.println(wallClock);
// 2026-11-15T09:00

System.out.println(withOffset);
// 2026-11-15T09:00+07:00

System.out.println(withOffset.toInstant().equals(instant));
// true
```

In the reverse direction:

```java
LocalDateTime userInput =
        LocalDateTime.of(2026, 11, 15, 9, 0);

Instant scheduledInstant =
        userInput.atZone(vietnam).toInstant();

System.out.println(scheduledInstant);
// 2026-11-15T02:00:00Z
```

Calling `atZone(vietnam)` is only semantically valid if you know the user entered **09:00 in Vietnam time**. Never apply `ZoneId.systemDefault()` casually, because the server may run in UTC or a different time zone.

Note: converting from `LocalDateTime` to `ZonedDateTime` via `atZone` applies default handling for non-existent or repeated DST times. When business rules require users to choose an exact hour on a DST transition day, perform explicit validation as shown in Section 7.

## 4. How Does Hibernate Map These Types to SQL?

Hibernate supports `java.time` via basic type mappings. In modern Hibernate, `Instant`, `LocalDate`, `LocalDateTime`, and `OffsetDateTime` can all be plain `@Entity` fields; **`@Temporal` is not needed**. The `@Temporal` annotation belongs to legacy date/time types such as `java.util.Date` or `Calendar` and is not used on these four `java.time` types.

Overview:

| Entity Attribute | Common SQL/JDBC Type | What Is Preserved? |
|---|---|---|
| `LocalDate` | `DATE` | Calendar date, no time zone added. |
| `LocalDateTime` | `TIMESTAMP` / `TIMESTAMP WITHOUT TIME ZONE` | Wall-clock date and time, no time zone identifier. |
| `Instant` | UTC-compatible timestamp type, typically via `TIMESTAMP_UTC` mapping in modern Hibernate | Preserves the **instant**; physical column type depends on dialect and configuration. |
| `OffsetDateTime` | `TIMESTAMP WITH TIME ZONE` or `TIMESTAMP` with a timezone storage strategy | Depends on Hibernate strategy and DB capability; original offset is not always kept. |

This table is a general overview. **Exact DDL cannot be deduced from the Java type name alone**: Hibernate version, SQL dialect, `@JdbcTypeCode`, `@TimeZoneStorage`, existing column design, and the specific database all influence the mapping.

### 4.1. Differences Between the Two Common TIMESTAMP Types

**`TIMESTAMP WITHOUT TIME ZONE`** stores year/month/day/time components with no time zone metadata. A value such as `2026-11-15 09:00:00` by itself does not indicate where 09:00 is.

**`TIMESTAMP WITH TIME ZONE`** carries timezone-aware temporal semantics per SQL/vendor conventions, but **storage and retrieval behavior vary across databases**.

PostgreSQL example:

- `timestamp without time zone` retains wall-clock components.
- `timestamp with time zone` (alias `timestamptz`) stores the point in time normalized to UTC; when queried, the database formats it in the PostgreSQL session's time zone.
- PostgreSQL `timestamptz` **does not store the original offset or zone name** present in the input string. If you insert `2026-11-15 09:00+07`, a client in UTC may read back `2026-11-15 02:00+00`.

Thus, a `WITH TIME ZONE` column name does not guarantee that reading an `OffsetDateTime` preserves the initial offset. If the application must **preserve the exact received offset**, test round-trip behavior on the real database or store the offset separately.

### 4.2. `Instant` Is Not "Local Time"

Attributes like `createdAt` and `expiresAt` should typically be `Instant`:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import java.time.Instant;

@Entity
public class LoginToken {
    @Id
    private Long id;

    @Column(nullable = false)
    private Instant issuedAt;

    @Column(nullable = false)
    private Instant expiresAt;

    protected LoginToken() { }
}
```

Hibernate/JDBC converts values for storage according to the dialect, while the Java semantics remain an absolute instant. **Never coerce an `Instant` into a `LocalDateTime` using the server's time zone before persisting**: that discards the reference frame and makes data environment-dependent.

### 4.3. `LocalDate` and Business Dates

If a booking has a check-in date, `LocalDate` represents a date on the hotel's calendar:

```java
@Column(name = "check_in_date", nullable = false)
private LocalDate checkInDate;
```

For example, a hotel in Vietnam has `checkInDate = 2026-11-15`. A server in UTC and a server in Tokyo must still treat that as the **same check-in date**, without shifting to another day due to offsets.

If you need the start instant of the check-in date to search logs or transactions, use the hotel's time zone to convert the date into an `Instant` range rather than using UTC midnight.

## 5. Time Zone Policy: Choose by **Meaning**, Not by Server

A consistent temporal policy should answer four questions:

1. Is the field an **instant**, a **calendar date**, or a **local time**?
2. If the user enters a wall-clock time, which **zone region** defines that time?
3. Does the database need to retain the **original offset or zone region** for auditing/display?
4. When computing and communicating over APIs, what standard is used and at which layer does conversion happen?

A policy commonly suited for multi-timezone applications:

- **Actual instants**: use `Instant` in entities/domain or ISO-8601 payloads with explicit offsets; normalize meaning to UTC.
- **Calendar dates**: use `LocalDate`, never shifting dates by server time zone.
- **Local times by location/user**: store `LocalDateTime` or `LocalTime` **alongside a `ZoneId`** (e.g., a string `zone_id` column). Convert to an instant when business rules require it.
- **Partner-supplied offset timestamps**: use `OffsetDateTime` at the API boundary; if proof of the original offset is needed, design separate offset storage or a verified Hibernate strategy.
- **Display**: convert `Instant` to `ZonedDateTime` in the user's/location's time zone at the presentation layer; avoid writing timezone-formatted values into general timestamp columns.

## 6. Configuring Hibernate Time Zone Storage

Hibernate 6.x supports timezone storage strategies for types like `OffsetDateTime` and `ZonedDateTime`. The annotations/enums below use Hibernate APIs; the policy options are described as of Hibernate **6.2 and newer**, since names and default behaviors changed across generations.

Key strategy groups:

| `TimeZoneStorageType` | Meaning | When to Use |
|---|---|---|
| `NATIVE` | Uses the SQL dialect's native timezone storage capability. | When the database/dialect supports the type and semantics are verified. |
| `NORMALIZE` | Normalizes to store in a timezone-less timestamp column; uses JDBC or JVM timezone per related settings. | Consider for legacy systems; prone to confusion due to dependency on configured time zone. |
| `NORMALIZE_UTC` | Normalizes timestamps to UTC on write and interprets accordingly on read; does not preserve original offset. | When preserving the **instant** is needed without keeping the input offset. |
| `COLUMN` | Stores the timestamp and associated offset/zone info in an extra column. | When timezone information must be retained and a single timestamp column cannot represent it. |
| `AUTO` | Prefers native storage if the dialect reports support; otherwise uses an extra column. | When you want Hibernate-supported timezone retention; verify behavior on the real database. |
| `DEFAULT` | Chooses a mechanism to preserve the instant, usually native if supported or normalized to UTC. | Default policy in many Hibernate 6.2+ setups; **does not promise to keep the original offset**. |

**Note on offset retention:** `NATIVE` relies on database capabilities; not every DBMS retains the original offset. With PostgreSQL `timestamptz`, the instant is preserved, but the input offset is not kept. Therefore, even when Hibernate chooses native storage, test writing and reading back on your target database/dialect before building business logic around offset round-tripping.

### 6.1. Application-Wide Default Configuration

A `persistence.xml` excerpt:

```xml
<persistence-unit name="appPU" transaction-type="RESOURCE_LOCAL">
    <provider>org.hibernate.jpa.HibernatePersistenceProvider</provider>

    <properties>
        <!-- JDBC/DataSource properties are configured appropriately. -->

        <property name="hibernate.timezone.default_storage"
                  value="NORMALIZE_UTC"/>

        <property name="hibernate.jdbc.time_zone"
                  value="UTC"/>
    </properties>
</persistence-unit>
```

The meanings of these two properties are **not identical**:

- `hibernate.timezone.default_storage`: policy controlling how Hibernate **stores timezone information for zoned/offset types**, such as `OffsetDateTime` and `ZonedDateTime`, when no field-level override exists.
- `hibernate.jdbc.time_zone`: specifies the time zone used for certain JDBC timestamp/time operations via the corresponding `Calendar`/JDBC mechanism. It can affect reads/writes when mappings use SQL types without timezone or legacy temporal types.

Do not treat `hibernate.jdbc.time_zone=UTC` as a "switch that turns every temporal field into UTC." `LocalDate` remains a calendar date; `LocalDateTime` does not suddenly gain a zone; and native `TIMESTAMP WITH TIME ZONE` retains its database-specific semantics.

**Versions and defaults:** Hibernate 5, pre-6.2 Hibernate 6, and newer releases may differ in JDBC types, annotations, timezone storage options, and defaults. When upgrading systems with legacy data, verify behavior for your exact version and plan migrations accordingly. Never assume old data reads correctly merely because a new property was enabled.

### 6.2. Field-Level Configuration

When a specific policy is needed for an `OffsetDateTime` field, Hibernate provides `@TimeZoneStorage`:

```java
import java.time.OffsetDateTime;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;

import org.hibernate.annotations.TimeZoneStorage;
import org.hibernate.annotations.TimeZoneStorageType;

@Entity
public class ExternalEvent {

    @Id
    private Long id;

    @TimeZoneStorage(TimeZoneStorageType.NORMALIZE_UTC)
    @Column(name = "received_at", nullable = false)
    private OffsetDateTime receivedAt;

    protected ExternalEvent() { }
}
```

With this configuration, the value read back may be normalized to the UTC offset rather than the input offset. The **instant** represented is identical, though `receivedAt.getOffset()` does not necessarily remain `+07:00`. If the business only cares "when did the event occur," using `Instant` as the domain type is usually clearer.

### 6.3. Storing the Original Offset in an Additional Column

Hibernate supports `COLUMN` configuration for timezone-aware types:

```java
import java.time.OffsetDateTime;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;

import org.hibernate.annotations.TimeZoneColumn;
import org.hibernate.annotations.TimeZoneStorage;
import org.hibernate.annotations.TimeZoneStorageType;

@Entity
public class IncomingMessage {

    @Id
    private Long id;

    @TimeZoneStorage(TimeZoneStorageType.COLUMN)
    @TimeZoneColumn(name = "received_at_offset")
    @Column(name = "received_at", nullable = false)
    private OffsetDateTime receivedAt;

    protected IncomingMessage() { }
}
```

Hibernate manages an extra column to store the associated offset/timezone info under this strategy. Check the exact column name and DDL type against your Hibernate version/dialect; when using migration tools, the physical schema must match the mapping.

Distinguish **offset `+07:00`** from **zone region `Asia/Ho_Chi_Minh`**. If business rules require storing the region for DST scheduling or future local display at that location, store `ZoneId.getId()` in an explicit field such as `timeZoneId`, rather than expecting `OffsetDateTime` to carry a region name.

## 7. DST: Non-Existent or Repeated Local Times

Some regions observe daylight saving time. For `America/New_York` in 2026, for example:

- **2026-03-08 02:30** is a local time that **does not exist** as clocks spring forward from 02:00 to 03:00.
- **2026-11-01 01:30** occurs **twice** as clocks fall back, with two different offsets.

`LocalDateTime` can represent both values without error because it has no time zone context:

```java
import java.time.LocalDateTime;

LocalDateTime gap =
        LocalDateTime.of(2026, 3, 8, 2, 30);

LocalDateTime overlap =
        LocalDateTime.of(2026, 11, 1, 1, 30);
```

When attaching a `ZoneId`, the application must have a **policy for handling** non-existent or ambiguous times.

### 7.1. Checking Valid Offsets with `ZoneRules`

```java
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.zone.ZoneRules;
import java.util.List;

ZoneId newYork = ZoneId.of("America/New_York");
ZoneRules rules = newYork.getRules();

LocalDateTime requested =
        LocalDateTime.of(2026, 11, 1, 1, 30);

List<ZoneOffset> validOffsets =
        rules.getValidOffsets(requested);

if (validOffsets.isEmpty()) {
    throw new IllegalArgumentException(
            "Local time does not exist due to DST transition"
    );
} else if (validOffsets.size() > 1) {
    // Two valid instants exist: ask the user to choose
    // the earlier or later occurrence, or apply an explicit policy.
    System.out.println("Ambiguous local time: " + validOffsets);
} else {
    System.out.println(
            requested.atOffset(validOffsets.get(0)).toInstant()
    );
}
```

When appointments cannot silently shift times, reject gaps and force a choice on overlaps. If the system defines automatic adjustment to the next valid hour, document that rule in business logic, log the result, and test it.

`LocalDateTime.atZone(zone)` uses Java Time's default gap/overlap resolution; do not rely on it implicitly if the user expects an **exact local time**.

### 7.2. Why Storing `ZoneId` Matters for Future Schedules

If a schedule rule is "09:00 every Monday in New York," the offset can change from `-05:00` to `-04:00`. Storing only the first `OffsetDateTime` and adding `Duration.ofDays(7)` preserves **168 absolute hours**, which shifts the wall-clock schedule after a DST transition.

For recurring schedules, represent the **rule in local date/time plus `ZoneId`**, then calculate the instant for each occurrence using current time zone rules and DST policy.

## 8. Entity Example Combining All Four Temporal Types

Suppose an application manages service appointments. We want to store:

- `createdAt`: when the record was created, independent of time zone.
- `serviceDate`: the date the service is provided.
- `requestedLocalStart`: appointment time on the local clock at the service location.
- `timeZoneId`: the region defining the appointment time, e.g., `Asia/Ho_Chi_Minh`.
- `submittedAt`: timestamp sent by a partner with an offset, illustrating offset retention.

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.OffsetDateTime;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

import org.hibernate.annotations.TimeZoneColumn;
import org.hibernate.annotations.TimeZoneStorage;
import org.hibernate.annotations.TimeZoneStorageType;

@Entity
@Table(name = "appointments")
public class Appointment {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Column(name = "service_date", nullable = false)
    private LocalDate serviceDate;

    @Column(name = "requested_local_start", nullable = false)
    private LocalDateTime requestedLocalStart;

    @Column(name = "time_zone_id", nullable = false, length = 64)
    private String timeZoneId;

    @TimeZoneStorage(TimeZoneStorageType.COLUMN)
    @TimeZoneColumn(name = "submitted_at_offset")
    @Column(name = "submitted_at")
    private OffsetDateTime submittedAt;

    protected Appointment() {
    }

    public Appointment(
            Instant createdAt,
            LocalDate serviceDate,
            LocalDateTime requestedLocalStart,
            String timeZoneId,
            OffsetDateTime submittedAt) {

        this.createdAt = createdAt;
        this.serviceDate = serviceDate;
        this.requestedLocalStart = requestedLocalStart;
        this.timeZoneId = timeZoneId;
        this.submittedAt = submittedAt;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }

    public LocalDate getServiceDate() {
        return serviceDate;
    }

    public LocalDateTime getRequestedLocalStart() {
        return requestedLocalStart;
    }

    public String getTimeZoneId() {
        return timeZoneId;
    }

    public OffsetDateTime getSubmittedAt() {
        return submittedAt;
    }
}
```

The mapping in this example assumes Hibernate 6.2+ with `@TimeZoneStorage` / `@TimeZoneColumn`. If you do not need to retain the partner's original offset, you can replace `submittedAt` with `Instant` or use a simpler timezone storage strategy.

In the database, `service_date` and `requested_local_start` represent **calendar/wall-clock semantics**, whereas `created_at` represents an **instant**. The `time_zone_id` column must be read together with `requested_local_start` when converting the appointment time into an `Instant`.

### 8.1. Creating and Persisting the Entity

```java
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.OffsetDateTime;

import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;

public class AppointmentService {

    private final EntityManagerFactory emf;
    private final Clock clock;

    public AppointmentService(EntityManagerFactory emf, Clock clock) {
        this.emf = emf;
        this.clock = clock;
    }

    public void create() {
        Instant now = clock.instant();

        Appointment appointment = new Appointment(
                now,
                LocalDate.of(2026, 11, 15),
                LocalDateTime.of(2026, 11, 15, 9, 0),
                "Asia/Ho_Chi_Minh",
                OffsetDateTime.parse("2026-11-15T09:00:00+07:00")
        );

        EntityManager em = emf.createEntityManager();
        try {
            EntityTransaction tx = em.getTransaction();
            try {
                tx.begin();
                em.persist(appointment);
                tx.commit();
            } catch (RuntimeException ex) {
                if (tx.isActive()) {
                    tx.rollback();
                }
                throw ex;
            }
        } finally {
            em.close();
        }
    }
}
```

The example uses `Clock` for testability of creation timestamps. In production, pass `Clock.systemUTC()`; in tests, pass `Clock.fixed(...)` to avoid tying tests to the system clock.

Note that the `EntityTransaction` example applies only to persistence units using `RESOURCE_LOCAL` transactions. If the application uses JTA or Spring container-managed transactions, transaction boundaries are handled by the framework/container.

### 8.2. Converting a Local Appointment Time to an Instant

```java
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;

LocalDateTime localStart = appointment.getRequestedLocalStart();
ZoneId appointmentZone = ZoneId.of(appointment.getTimeZoneId());

// Accepts atZone's default gap/overlap resolution.
// For scheduling apps, check DST first as shown in Section 7.
Instant actualStart = localStart.atZone(appointmentZone).toInstant();
```

Never convert `requestedLocalStart` to an `Instant` using `ZoneOffset.UTC` merely because the server or database uses UTC. Local times require **the business-defined time zone of the location or user**, not the system time zone.

## 9. Querying Time Ranges in the Right Time Zone

Problem: find all orders created **on November 15, 2026 in Vietnam time**, while the entity stores `createdAt` as an `Instant`.

Semantically wrong:

```java
Instant start = Instant.parse("2026-11-15T00:00:00Z");
Instant end = Instant.parse("2026-11-16T00:00:00Z");
```

That represents the UTC day, not the calendar day in `Asia/Ho_Chi_Minh`.

Compute the range from `LocalDate` plus `ZoneId`:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

LocalDate businessDate = LocalDate.of(2026, 11, 15);
ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");

Instant startInclusive =
        businessDate.atStartOfDay(businessZone).toInstant();

Instant endExclusive =
        businessDate.plusDays(1).atStartOfDay(businessZone).toInstant();

// In Vietnam time (UTC+7):
// startInclusive = 2026-11-14T17:00:00Z
// endExclusive   = 2026-11-15T17:00:00Z
```

Use a **half-open** interval `[startInclusive, endExclusive)` to avoid microsecond/nanosecond precision mismatches at the end of the day:

```java
List<Appointment> appointments = em.createQuery(
        """
        select a
        from Appointment a
        where a.createdAt >= :from
          and a.createdAt < :until
        order by a.createdAt
        """,
        Appointment.class
    )
    .setParameter("from", startInclusive)
    .setParameter("until", endExclusive)
    .getResultList();
```

This pattern handles 23-hour and 25-hour DST days cleanly. Never blindly add `Duration.ofHours(24)` to the start-of-day instant when you want **the next local calendar day**; compute the next day in `ZoneId` first, then convert to `Instant`.

If the queried field is genuinely a `LocalDate` such as `serviceDate`, query it directly:

```java
List<Appointment> appointments = em.createQuery(
        "select a from Appointment a where a.serviceDate = :date",
        Appointment.class
    )
    .setParameter("date", businessDate)
    .getResultList();
```

Querying calendar dates by `LocalDate` does not need to go through UTC.

## 10. Storage and Display Policies Across Multiple Regions

An application serving multiple regions typically has these layers:

```mermaid
flowchart LR
    U["User enters local time + region"]
    V["Validation: ZoneId, DST policy"]
    D["Domain: LocalDateTime + ZoneId or Instant"]
    O["Hibernate ORM"]
    DB["Database: DATE / TIMESTAMP / timezone policy"]
    UI["Display in viewer's ZoneId"]

    U --> V --> D --> O --> DB
    DB --> O --> D --> UI
```

Recommended policies by use case:

| Requirement | Storage Type in Domain/Entity | Handling Approach |
|---|---|---|
| Event logs, created/updated timestamps | `Instant` | Store instant; convert to target zone for display. |
| Birthdays, calendar effective dates | `LocalDate` | Do not apply offsets when comparing dates alone. |
| Branch appointments | `LocalDateTime` + `ZoneId`, optionally `Instant` once confirmed | Check gaps/overlaps and compute occurrences in the right region. |
| Recurring schedules in local time | `LocalTime` or schedule rule + `ZoneId` | Compute instants per occurrence; never blindly add absolute hours. |
| Partner API timestamps with offset | `OffsetDateTime` at integration boundary; `Instant` for instant queries | If original offset is required, store it separately or use a round-trip-verified storage mode. |
| Deadlines at a specific instant | `Instant` | Compare directly with `Clock.instant()`; format individually per user. |

### 10.1. API Policy

When an API describes a specific point in time, transmit ISO-8601 with an explicit offset, for example:

```json
{
  "createdAt": "2026-11-15T02:00:00Z",
  "submittedAt": "2026-11-15T09:00:00+07:00"
}
```

When an API describes a local appointment, transmit both time and zone explicitly:

```json
{
  "serviceDate": "2026-11-15",
  "localStart": "2026-11-15T09:00:00",
  "timeZoneId": "Asia/Ho_Chi_Minh"
}
```

Never send `"2026-11-15T09:00:00"` and expect every client to guess the time zone from its own machine. Sending only an offset gives the client the instant at that moment, but lacks sufficient data to apply DST rules for recurring schedules.

### 10.2. JVM and Database Session Time Zones

Values to keep distinct:

- `ZoneId.systemDefault()` or `TZ` environment variable: default time zone of the Java process.
- `hibernate.jdbc.time_zone`: time zone Hibernate uses in certain JDBC conversions.
- Database session time zone, such as PostgreSQL's `TimeZone` setting: can influence how timestamp values are displayed/cast.
- User, business, or location time zone: **a business rule**, never inferred from server settings.

Configuring the JVM and database to UTC improves operational consistency, but **does not eliminate the need to store business zones for local schedules**. Standardizing environments reduces silent drift; it does not replace choosing the right data types.

## 11. Millisecond, Microsecond, or Nanosecond Precision

`Instant`, `LocalDateTime`, and `OffsetDateTime` in Java can hold nanosecond precision, whereas database/JDBC timestamp types may only preserve microsecond or millisecond precision depending on the DBMS and configuration.

Example Java value:

```text
2026-11-15T02:00:00.123456789Z
```

After round-tripping through a database column with six fractional second digits, the value may become:

```text
2026-11-15T02:00:00.123457Z
```

Exact rounding or truncation behavior depends on the database and driver. Never assume an `Instant` always passes exact equality checks after saving and reading back.

If data contracts require specific precision, align both schema and application:

- Choose column precision matching the dialect.
- Write round-trip tests at that precision rather than asserting nanosecond equality when storage keeps only microseconds.
- Check fractional digits during migrations or multi-database synchronization.
- When filtering time ranges, prefer half-open bounds `>= start` and `< end` rather than constructing `"23:59:59.999999999"` as an end-of-day boundary.

## 12. Common Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Using `LocalDateTime.now()` to store `createdAt` without a zone | Data means something else if JVM/server timezone changes. | Use `Instant.now(clock)` for real events. |
| Storing birthdays as UTC timestamps | Can display off by one day across time zones. | Use `LocalDate` and SQL `DATE`. |
| Treating `LocalDateTime` as implicit UTC | Missing metadata; readers do not know the convention. | If it is an instant, use `Instant`; if a local schedule, store the zone alongside it. |
| Using `OffsetDateTime` and assuming `WITH TIME ZONE` preserves original offset | Databases like PostgreSQL normalize and discard the input offset. | Test round-tripping and use a separate column when original offset matters. |
| Storing zone as `+07:00` for schedules in DST regions | Loses regional history and offset transition rules. | Store region `ZoneId` such as `America/New_York`. |
| Using `ZoneId.systemDefault()` to convert appointment times | Behavior depends on the machine running the code. | Use the explicitly defined business zone. |
| Adding 24 hours to get the next local day | Wrong on 23-hour or 25-hour DST days. | Use `LocalDate.plusDays(1).atStartOfDay(zone)`. |
| Setting `hibernate.jdbc.time_zone=UTC` and assuming all mappings are UTC | Breaks calendar date, wall-clock time, and native timezone semantics. | Choose the right Java type and define storage policies separately. |
| Converting `Instant` to `LocalDateTime` before persisting | Loses the absolute reference point. | Persist `Instant` directly with proper mapping. |
| Using `@Temporal` on `java.time` types | Wrong annotation purpose; mapping may be rejected. | Use `java.time` directly. |
| Relying on schema generation to fix legacy temporal data | May change column type without recovering unrecorded time zones. | Plan a migration with explicit rules for interpreting legacy data. |
| Assuming nanoseconds always survive DB round-trips | Tests fail or values get rounded. | Align column precision and test round-trips. |

## 13. Testing Temporal Policies in Hibernate

Effective tests should separate **Java Time conversion tests** from **real-database round-trip tests**.

### 13.1. Testing Conversions with `Clock.fixed`

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock clock = Clock.fixed(
        Instant.parse("2026-11-15T02:00:00Z"),
        ZoneOffset.UTC
);

Instant now = clock.instant();
// 2026-11-15T02:00:00Z
```

Injecting `Clock` makes timestamp generation deterministic in tests instead of depending on wall-clock runtime.

### 13.2. Testing Displays by User Time Zone

Example expected output:

```java
Instant instant = Instant.parse("2026-11-15T02:00:00Z");

var vietnamTime = instant.atZone(
        ZoneId.of("Asia/Ho_Chi_Minh")
);

var newYorkTime = instant.atZone(
        ZoneId.of("America/New_York")
);

System.out.println(vietnamTime);
// 2026-11-15T09:00+07:00[Asia/Ho_Chi_Minh]

System.out.println(newYorkTime);
// 2026-11-14T21:00-05:00[America/New_York]
```

Both local views have different dates and hours, yet represent the same `instant`.

### 13.3. Round-Trip Testing with `OffsetDateTime`

Create an `OffsetDateTime` with an explicit offset:

```java
OffsetDateTime original =
        OffsetDateTime.parse("2026-11-15T09:00:00+07:00");
```

Persist to the database, close the persistence context, open a new context, and read it back. Assert two **distinct** properties:

```java
boolean sameInstant =
        loaded.toInstant().equals(original.toInstant());

boolean sameOffset =
        loaded.getOffset().equals(original.getOffset());
```

Depending on the storage policy, `sameInstant` may be true while `sameOffset` is false. That is not necessarily a bug if the mapping is designed to normalize to UTC. If business rules require retaining the offset, the test must assert both and run against **the real production DB, dialect, and schema**, not just an embedded unit-test database.

### 13.4. Testing DST and Environment Time Zones

For scheduling workflows, test at least:

1. Normal local time with one valid offset.
2. Non-existent local time during a DST gap.
3. Repeated local time during a DST overlap.
4. 23-hour and 25-hour days when filtering by `Instant`.
5. Identical data when the JVM starts with different time zones.
6. JDBC/database round-trips when the session time zone changes (if permitted by the system).

You do not need to call `TimeZone.setDefault(...)` globally in every test. Pass `ZoneId` and `Clock` explicitly into domain code, and use isolated integration tests to verify Hibernate/JDBC/database behavior.

## 14. Migrating Temporal Data Stored Under the Wrong Convention

A common scenario: a legacy system has a `created_at TIMESTAMP WITHOUT TIME ZONE` column containing:

```text
2026-11-15 09:00:00
```

Later, the team wants to migrate to `Instant` and UTC. **The exact instant cannot be determined from this column without knowing the original time zone**.

If old values were recorded in `Asia/Ho_Chi_Minh`:

```text
2026-11-15 09:00 local Vietnam
=> 2026-11-15T02:00:00Z
```

If old values were already UTC:

```text
2026-11-15 09:00 UTC
=> 2026-11-15T09:00:00Z
```

The two results differ by seven hours. Guessing a time zone in a migration can corrupt historical data.

A migration plan should include:

1. Auditing the code that wrote historical records, JVM/database time zones, and operational history.
2. Identifying conventions per data source, tenant, or era if they changed over time.
3. Flagging ambiguous cases, especially DST overlaps.
4. Creating a new column or verifiable migration before switching the entity type.
5. Validating against real datasets and comparing sample records in business time zones.
6. Updating Hibernate mappings, schema, and APIs together so new values are not written inconsistently.

Renaming a Java field from `LocalDateTime` to `Instant` **does not fix** the temporal semantics of existing data.

## 15. Scenarios for Selecting Types in Applications

**Scenario A — Payment Completion Timestamp**

You need to know exactly when the transaction completed and compare it against an expiration time. Use `Instant paidAt` and `Instant expiresAt`. When displaying to a customer, convert using the customer's `ZoneId`.

**Scenario B — Contract Effective Start Date**

A contract takes effect "starting December 1" on the business location's calendar. If business logic only compares dates, use `LocalDate effectiveDate`. If an exact start instant is needed, combine it with the business time zone to determine the `Instant`.

**Scenario C — Booking a Consultation at 09:00 in New York**

Use `LocalDateTime localStart` and `ZoneId.of("America/New_York")`; check DST rules before confirming. You may also store `Instant confirmedStart` for reminders, provided you define a policy if time zone rules change in the future.

**Scenario D — Partner API Sends Offset Timestamps**

Input `"2026-11-15T09:00:00+07:00"` fits `OffsetDateTime`. If the system only needs to filter by point in time, convert to `Instant`. If auditing the original offset is required, persist the original offset/timestamp with an intentional schema.

**Scenario E — Activity Report "By Local Day"**

Determine the report's `LocalDate` and `ZoneId`. Convert start and end of day into two `Instant` values and filter `>= start` and `< end`. Do not group by UTC date if user reports are based on local days.

## 16. Self-Check Questions

**Question 1.** Does `LocalDateTime.of(2026, 11, 15, 9, 0)` uniquely identify an `Instant`?

**No.** You need an offset or a valid regional `ZoneId` at that moment.

**Question 2.** Can `Instant` and `OffsetDateTime` describe the same point in time?

**Yes.** `OffsetDateTime.toInstant()` yields the corresponding absolute instant; different offsets can represent the same `Instant`.

**Question 3.** With PostgreSQL `timestamptz`, does reading back an `OffsetDateTime` preserve the original `+07:00`?

**No.** PostgreSQL normalizes the instant and does not store the input offset as an independent field.

**Question 4.** Why should birthdays use `LocalDate`?

Because a birthday is a **calendar date**, not a timestamp that shifts across time zones.

**Question 5.** Should `hibernate.jdbc.time_zone=UTC` replace choosing the right Java type?

**No.** That property affects certain JDBC interactions; it does not alter the meaning of `LocalDate`, `LocalDateTime`, or the requirement to store zones for local schedules.

**Question 6.** How do you filter events belonging to a calendar day in New York?

Take the `LocalDate`, convert `atStartOfDay(ZoneId.of("America/New_York"))` and the following day into two `Instant` values, and query the half-open interval.

**Question 7.** For a recurring schedule every day at 09:00 in a DST region, is storing only the offset at creation time sufficient?

**No.** You need the regional `ZoneId` to compute the correct offset for future occurrences.

---

## 17. Takeaways

- **`Instant`:** absolute point in time; typically suited for technical timestamps and past events.
- **`LocalDate`:** calendar date; suited when time of day and time zone are irrelevant.
- **`LocalDateTime`:** wall-clock time without a time zone; when scheduling at a location, store `ZoneId` alongside it.
- **`OffsetDateTime`:** date/time with an offset, convertible to `Instant` but not a substitute for regional `ZoneId`; offsets can be lost on database round-trips depending on mapping.
- **Hibernate timezone policy:** select storage strategies based on database behavior and instant/offset retention requirements. `hibernate.jdbc.time_zone` does not solve every case.
- **DST and precision:** handle gaps/overlaps, query day boundaries in the business time zone, and test round-trips against the real database.

### References

- [Java SE `java.time` API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/package-summary.html)
- [Hibernate ORM User Guide — Basic types and timezone storage](https://docs.jboss.org/hibernate/orm/6.6/userguide/html_single/Hibernate_User_Guide.html)
- [Hibernate ORM JavaDoc — `TimeZoneStorageType`](https://docs.jboss.org/hibernate/orm/6.6/javadocs/org/hibernate/annotations/TimeZoneStorageType.html)
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1)
- [PostgreSQL Documentation — Date/Time Types](https://www.postgresql.org/docs/current/datatype-datetime.html)
