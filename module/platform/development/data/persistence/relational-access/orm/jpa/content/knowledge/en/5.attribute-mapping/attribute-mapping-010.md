# Working with Legacy Temporal Types and `@Temporal` When Needed

In JPA/Hibernate, a temporal entity attribute can carry the meaning of **date only**, **time only**, or **date and time**. In legacy Java code using `java.util.Date` or `java.util.Calendar`, the `@Temporal` annotation tells JPA which SQL form to map that attribute to: `DATE`, `TIME`, or `TIMESTAMP`. Understanding this choice accurately prevents losing time components when saving dates, storing wrong dates due to time zones, and getting incorrect results when querying by time ranges.

In new applications, prefer semantically explicit `java.time` types such as `LocalDate`, `LocalTime`, `LocalDateTime`, and `Instant`. However, when maintaining legacy systems, you still need to understand `Date`, `Calendar`, `java.sql.*`, and how to use `@Temporal` intentionally.

## 1. Classifying Temporal Data from a Business Perspective

Before writing annotations, ask: what is the value the application actually needs to store?

| Information | Nature | Modern Java | Typical SQL |
|---|---|---|---|
| Birth date | A calendar date, no time | `LocalDate` | `DATE` |
| Daily store opening time | Time of day, no date | `LocalTime` | `TIME` |
| Appointment at 09:00 on Nov 15 at a location | Regional date and time; needs venue's time zone when converting to global instant | `LocalDateTime` + `ZoneId`, or `ZonedDateTime` per domain | Timestamp and, when needed, a zone ID |
| Timestamp when an order was created | Point in time that occurred, comparable across systems | `Instant` | Timestamp with an explicit instant-storage policy |
| Local time of a recurring work schedule | Wall-clock time tied to geographic region rules | `LocalTime` and `ZoneId` | `TIME` and, when needed, a zone column |
| End-of-day deadline | Date boundary per business time zone | `LocalDate`, converted to time boundaries when querying | `DATE` or timestamp depending on model |

Three foundational SQL concepts:

- **`DATE`** stores year, month, and day; contains no time.
- **`TIME`** stores hour, minute, second, and fractional seconds if supported by the DBMS; contains no date.
- **`TIMESTAMP`** stores both date and time. How offsets/time zones are stored, interpreted, or normalized depends on the DBMS timestamp type and data binding process.

Do not equate a string `2026-11-15 09:00` with an instant. Without knowing the zone or interpretation rule, it does not uniquely determine a global point in time.

## 2. Legacy Temporal Types in Java

### 2.1. `java.util.Date`

`java.util.Date` represents an instant in time as milliseconds since the Unix epoch; it **does not hold its own `ZoneId` or `TimeZone`**. Its `toString()` method formats using the JVM's default time zone, easily misleading readers into thinking `Date` carries a time zone.

~~~java
import java.util.Date;

Date now = new Date();
long millis = now.getTime();

System.out.println(millis);
System.out.println(now);
~~~

Key characteristics:

1. `Date` can hold a full instant down to milliseconds, not just a date part as its name suggests.
2. `Date` is mutable; anyone holding a reference can call `setTime(...)` to alter the object.
3. Many legacy constructors and individual date/time field methods on `Date` are deprecated.
4. When reading the same instant in different time zones, **the displayed date and time can differ** even though epoch milliseconds remain unchanged.

Thus, using `Date` to represent a birth date is a legacy-compatibility concession, not the best way to express the domain.

### 2.2. `java.util.Calendar`

`Calendar` is an older calendar API holding year, month, day, time fields, and a `TimeZone` used for calculations.

~~~java
import java.util.Calendar;
import java.util.TimeZone;

Calendar meeting = Calendar.getInstance(
    TimeZone.getTimeZone("Asia/Ho_Chi_Minh")
);
meeting.set(2026, Calendar.NOVEMBER, 15, 9, 30, 0);
meeting.set(Calendar.MILLISECOND, 0);

Date pointInTime = meeting.getTime();
~~~

Do not hard-code month number 10 to mean November when readers might not realize `Calendar` indexes months from 0; using the `Calendar.NOVEMBER` constant is much clearer.

`Calendar` is also mutable; having timezone info on the Java object does not guarantee that timezone field is preserved intact in a SQL column.

### 2.3. `java.sql.Date`, `Time`, `Timestamp` Types

JDBC provides dedicated legacy classes:

| Type | Primarily Related To | Notes |
|---|---|---|
| `java.sql.Date` | `DATE` | Date-only semantics; `toInstant()` is not supported |
| `java.sql.Time` | `TIME` | Time-of-day semantics, not a full instant |
| `java.sql.Timestamp` | `TIMESTAMP` | Supports nanoseconds; legacy API and comparison contract have historical quirks |

`java.sql.*` classes support JDBC interaction. Do not confuse `java.sql.Date` with `java.util.Date` just because they share the same simple class name. When using both in one file, qualify package names when needed.

**Important rule:** `@Temporal` is for `java.util.Date` and `java.util.Calendar`, not a tool to turn a `java.sql.Date` or `java.time.LocalDate` field into another type.

## 3. `@Temporal`: Specifying Which Time Component to Persist

With Jakarta Persistence, import:

~~~java
import jakarta.persistence.Temporal;
import jakarta.persistence.TemporalType;
~~~

Older JPA projects may use `javax.persistence.Temporal` and `javax.persistence.TemporalType`. These packages belong to different API generations; use them consistently with your application and provider versions.

There are three options:

| Declaration | Meaning When Mapping Legacy Date/Calendar | Common Corresponding SQL Column |
|---|---|---|
| `@Temporal(TemporalType.DATE)` | Store the **date** portion | `DATE` |
| `@Temporal(TemporalType.TIME)` | Store the **time** portion | `TIME` |
| `@Temporal(TemporalType.TIMESTAMP)` | Store **date and time** | `TIMESTAMP` |

Example:

~~~java
@Entity
public class LegacyEvent {
    @Id
    private Long id;

    @Temporal(TemporalType.DATE)
    private Date eventDate;

    @Temporal(TemporalType.TIME)
    private Date openingTime;

    @Temporal(TemporalType.TIMESTAMP)
    private Date recordedAt;
}
~~~

Even though all three attributes are `Date` at runtime, the stored data carries **different meanings**. When maintaining entities containing `Date`/`Calendar`, declare `@Temporal` explicitly to avoid relying on reader assumptions or differences in how providers handle legacy mappings.

### 3.1. `@Temporal` Does Not Turn `java.util.Date` into `LocalDate`

~~~java
@Temporal(TemporalType.DATE)
private Date birthday;
~~~

After loading, the getter still returns `java.util.Date`. Because `DATE` only stores a date, JPA/JDBC has to convert that date into a `Date` object representing an instant. Any time component visible when printing the object is merely an artifact of conversion and time zone; **it is not time data stored in the DATE column**.

Likewise, with `@Temporal(TIME)`, the assumed date part in the `Date` object is not business data preserved by the `TIME` column.

### 3.2. `TIMESTAMP` Does Not Mean Automatically Storing a Timezone

~~~java
@Temporal(TemporalType.TIMESTAMP)
private Date createdAt;
~~~

The annotation above selects date plus time. It does not mean "forces UTC", "automatically knows user's local time", or "preserves the original timezone name". Those rules are determined by domain design, schema, and how the provider/JDBC driver translates values.

For example, on PostgreSQL:

- `TIMESTAMP WITHOUT TIME ZONE` stores date/time without carrying an offset.
- `TIMESTAMP WITH TIME ZONE` represents an instant per PostgreSQL semantics, normalized, without storing the original zone name like `Asia/Ho_Chi_Minh`.

Other DBMSs may treat `DATETIME`, `TIMESTAMP`, and time zones differently. Hence, verify the actual column type before deciding on read/write strategies.

### 3.3. Field Access or Property Access?

If the entity places `@Id` on a field, place `@Temporal` on the corresponding field:

~~~java
@Id
private Long id;

@Temporal(TemporalType.DATE)
private Date startDate;
~~~

If the entity uses property access with `@Id` on a getter, place mapping annotations on the getter:

~~~java
@Id
public Long getId() {
    return id;
}

@Temporal(TemporalType.DATE)
public Date getStartDate() {
    return startDate;
}
~~~

Do not mix field/getter mappings arbitrarily; use `@Access` intentionally if you want to override the default strategy.

## 4. Practical Example: Mapping a Legacy Schedule Table

Suppose the `legacy_schedules` table needs to store an effective date, work start time, and record update timestamp. The legacy program uses `Date` for all three.

~~~java
package com.example.legacy;

import jakarta.persistence.*;
import java.util.Date;
import java.util.Objects;

@Entity
@Table(name = "legacy_schedules")
public class LegacySchedule {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Temporal(TemporalType.DATE)
    @Column(name = "effective_date", nullable = false)
    private Date effectiveDate;

    @Temporal(TemporalType.TIME)
    @Column(name = "start_time", nullable = false)
    private Date startTime;

    @Temporal(TemporalType.TIMESTAMP)
    @Column(name = "updated_at", nullable = false)
    private Date updatedAt;

    protected LegacySchedule() {
        // No-arg constructor for JPA.
    }

    public LegacySchedule(Date effectiveDate, Date startTime) {
        this.effectiveDate = copy(effectiveDate);
        this.startTime = copy(startTime);
        this.updatedAt = new Date();
    }

    public Long getId() {
        return id;
    }

    public Date getEffectiveDate() {
        return copy(effectiveDate);
    }

    public Date getStartTime() {
        return copy(startTime);
    }

    public Date getUpdatedAt() {
        return copy(updatedAt);
    }

    public void changeStartTime(Date newStartTime) {
        this.startTime = copy(newStartTime);
        this.updatedAt = new Date();
    }

    private static Date copy(Date input) {
        return new Date(Objects.requireNonNull(input).getTime());
    }
}
~~~

Each attribute has a different mapping:

- `effectiveDate` → calendar date; the time portion of the `Date` object is not persisted.
- `startTime` → time of day; the date portion of the `Date` object is not persisted.
- `updatedAt` → date and time of the update instant, with the system's timezone policy clearly defined.

### 4.1. Basic Schema

PostgreSQL DDL example:

~~~sql
CREATE TABLE legacy_schedules (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    effective_date DATE NOT NULL,
    start_time TIME NOT NULL,
    updated_at TIMESTAMP(3) WITHOUT TIME ZONE NOT NULL
);
~~~

The `updated_at` column is a timestamp **without time zone**, so when treating it as an absolute instant, establish a clear convention: are values written in UTC or a specific local time? If the environment spans multiple time zones and needs to store absolute events, design matching column types/conversions. Do not assume every DBMS uses the same syntax or precision as PostgreSQL.

### 4.2. Protecting Mutable `Date` with Defensive Copies

If the entity retains an external `Date` reference directly, the caller can mutate the passed object:

~~~java
Date supplied = new Date();
LegacySchedule schedule = new LegacySchedule(supplied, supplied);

supplied.setTime(0L); // Must not accidentally mutate internal data.
~~~

The example entity uses `new Date(input.getTime())` and returns copies from getters to prevent callers from mutating objects held inside the entity. An API allowing callers to invoke `entity.getUpdatedAt().setTime(...)` directly leads to hard-to-track state. With immutable types like `Instant`, this problem diminishes significantly.

### 4.3. What About `Calendar`?

If the legacy application uses `Calendar`:

~~~java
import java.util.Calendar;

@Temporal(TemporalType.TIMESTAMP)
@Column(name = "scheduled_at")
private Calendar scheduledAt;
~~~

`Calendar` holds a `TimeZone` in memory, yet a standard SQL timestamp column does not automatically save the region name; if exact appointment venue reconstruction is needed, design explicit timezone storage. `Calendar` is also mutable, so getters/setters may require cloning or migrating to `java.time`.

## 5. Saving and Reading Data with `EntityManager`

Suppose `EntityManagerFactory` is configured and a Java SE application uses a `RESOURCE_LOCAL` transaction:

~~~java
EntityManager em = entityManagerFactory.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    Date effective = java.sql.Date.valueOf("2026-11-15");
    Date start = java.sql.Time.valueOf("09:00:00");

    LegacySchedule row = new LegacySchedule(effective, start);
    em.persist(row);

    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
} finally {
    em.close();
}
~~~

`java.sql.Date` and `java.sql.Time` are subclasses of `java.util.Date`, so they can be passed to the constructor. The snippet above only uses them to construct legacy-compatible values; in new code, use `LocalDate` and `LocalTime`.

Reading back in another context:

~~~java
EntityManager em = entityManagerFactory.createEntityManager();
try {
    LegacySchedule loaded = em.find(LegacySchedule.class, rowId);
    if (loaded != null) {
        Date day = loaded.getEffectiveDate();
        Date hour = loaded.getStartTime();
        Date timestamp = loaded.getUpdatedAt();
    }
} finally {
    em.close();
}
~~~

**Do not infer full timestamps from `day` or `hour`**, even though both are represented by `Date` in Java. The database only stores the component matching the column.

## 6. Binding Temporal Parameters in JPQL

Beyond entity annotations, JPA provides overloads accepting `Date` or `Calendar` along with `TemporalType` when binding query parameters:

~~~java
query.setParameter("day", dateValue, TemporalType.DATE);
query.setParameter("from", timestampValue, TemporalType.TIMESTAMP);
~~~

This is a separate mechanism from `@Temporal` on a field: it tells JPA how to interpret a legacy **query parameter**.

### 6.1. Finding Records by a `DATE` Column

~~~java
Date requestedDay = java.sql.Date.valueOf("2026-11-15");

List<LegacySchedule> rows = em.createQuery(
        """
        SELECT s FROM LegacySchedule s
        WHERE s.effectiveDate = :day
        """,
        LegacySchedule.class
    )
    .setParameter("day", requestedDay, TemporalType.DATE)
    .getResultList();
~~~

Because `effectiveDate` maps to SQL `DATE`, using `TemporalType.DATE` for the parameter is the right choice.

### 6.2. Finding Timestamp Records Within One Day

If the data is a timestamp, do not compare directly against a single `Date` representing start of day. Instead, determine the range `[startOfDay, nextStartOfDay)` in the business time zone:

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.Date;

ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
LocalDate targetDay = LocalDate.of(2026, 11, 15);

Instant start = targetDay
    .atStartOfDay(zone)
    .toInstant();

Instant endExclusive = targetDay
    .plusDays(1)
    .atStartOfDay(zone)
    .toInstant();

List<LegacySchedule> rows = em.createQuery(
        """
        SELECT s FROM LegacySchedule s
        WHERE s.updatedAt >= :start
          AND s.updatedAt < :end
        ORDER BY s.updatedAt
        """,
        LegacySchedule.class
    )
    .setParameter("start", Date.from(start), TemporalType.TIMESTAMP)
    .setParameter("end", Date.from(endExclusive), TemporalType.TIMESTAMP)
    .getResultList();
~~~

A **start-inclusive, end-exclusive** range avoids guessing "end of day" at `23:59:59.999`. It also works cleanly with databases having precision lower or higher than milliseconds and avoids double-counting day boundaries.

**Essential note:** how `Date` is bound and the `updated_at` column type must follow the exact same timezone convention. If `TIMESTAMP WITHOUT TIME ZONE` data was written in local time, passing UTC instant boundaries without consistent conversion configuration can yield wrong results. Know which convention the stored data follows before applying the query.

For time zones with daylight saving time, the span between consecutive day starts may be 23 or 25 hours; therefore compute each boundary via `atStartOfDay(zone)`, never by adding a fixed 24 hours.

### 6.3. `Calendar` as a Query Parameter

~~~java
Calendar cutoff = Calendar.getInstance(
    java.util.TimeZone.getTimeZone("UTC")
);
cutoff.set(2026, Calendar.NOVEMBER, 15, 0, 0, 0);
cutoff.set(Calendar.MILLISECOND, 0);

List<LegacySchedule> rows = em.createQuery(
        "SELECT s FROM LegacySchedule s WHERE s.updatedAt >= :cutoff",
        LegacySchedule.class
    )
    .setParameter("cutoff", cutoff, TemporalType.TIMESTAMP)
    .getResultList();
~~~

This `Calendar` parameter binding uses `TemporalType.TIMESTAMP`. Having a timezone on `Calendar` itself does not guarantee the database preserves a `ZoneId`.

### 6.4. Distinguishing JPA `@Temporal` from Spring Data JPA `@Temporal`

Some versions of Spring Data JPA support `org.springframework.data.jpa.repository.Temporal` on repository method parameters of type `Date` to select temporal binding. That is **not** `jakarta.persistence.Temporal` placed on entity attributes.

| Location | Mechanism | Purpose |
|---|---|---|
| Entity field/getter using Date/Calendar | `jakarta.persistence.Temporal` | How the attribute maps to SQL |
| JPQL `Query#setParameter` | `TemporalType` in `setParameter` overload | How `Date`/`Calendar` query parameters bind |
| Spring Data JPA repository parameter | `org.springframework.data.jpa.repository.Temporal` when version supports it | Assists binding `Date` parameters at the repository layer |

If you see two annotations both named `Temporal`, check the imports and placement before editing.

## 7. Common Misuses

### 7.1. Putting `@Temporal` on `java.time` Types

~~~java
// Do not write:
@Temporal(TemporalType.DATE)
private LocalDate birthDate;

@Temporal(TemporalType.TIMESTAMP)
private LocalDateTime updatedAt;
~~~

`@Temporal` is strictly for `java.util.Date` and `java.util.Calendar`. For `java.time` types supported by JPA/the provider, use regular mappings **without `@Temporal`**:

~~~java
@Column(name = "birth_date")
private LocalDate birthDate;

@Column(name = "updated_at")
private LocalDateTime updatedAt;
~~~

When using `Instant` or `ZonedDateTime`, know how your provider, Jakarta Persistence version, and dialect map them. Do not assume Hibernate-specific capabilities are portable across all JPA providers.

### 7.2. Storing an Event Timestamp with `TemporalType.DATE`

~~~java
@Temporal(TemporalType.DATE)
private Date paymentAt;
~~~

If `paymentAt` needs hours/minutes/seconds, `DATE` does not hold enough information. The time portion can be lost on round-trip through the database. For legacy `Date` representing an instant, `TIMESTAMP` is appropriate, paired with a defined timezone policy. In new code, `Instant` expresses this intent much more clearly.

### 7.3. Storing a Birth Date as a Timestamp

Calendar birth dates should not silently "shift hours" based on the viewer's time zone. Storing a timestamp representing midnight in one zone can cause viewers in another zone to see the previous day. Data like birth dates should use `LocalDate`/SQL `DATE`; with legacy `Date`, use `@Temporal(DATE)` and watch timezone interpretation during conversions.

### 7.4. Assuming `Date` Holds a Timezone

~~~java
Date when = new Date();
// There is no ZoneId attribute inside java.util.Date.
~~~

Keep the instant value and convert it to a zone on display:

~~~java
String text = when.toInstant()
    .atZone(ZoneId.of("Asia/Ho_Chi_Minh"))
    .format(java.time.format.DateTimeFormatter.ISO_ZONED_DATE_TIME);
~~~

Never manually add or subtract hours on epoch milliseconds just to "fix timezone offsets". Use `ZoneId` and proper conversion APIs.

### 7.5. Comparing Timestamps with a `DATE` String

~~~sql
-- The query below may compare only against the start of the day:
SELECT * FROM legacy_schedules
WHERE updated_at = '2026-11-15';
~~~

To find all records on a given day, query with a range from start of day to start of the next day. How SQL literals are implicitly cast depends on the DBMS, so binding strongly typed parameters is best.

### 7.6. Assuming `Date` Precision Matches Database Precision

`java.util.Date` holds millisecond resolution, while many DBMSs hold fractional seconds to microseconds; `java.sql.Timestamp` and `java.time` types can represent nanoseconds. Providers and JDBC drivers may round or truncate, so do not rely on reading back exact nanoseconds when the schema does not support them.

### 7.7. Using Mutable `Date` in `equals`/`hashCode`

A mutable `Date` participating in an entity's `equals()`/`hashCode()` can cause its hash value to change when the object is mutated. If the entity is already inside a `HashSet`, lookup behavior becomes unpredictable. With `Date`/`Calendar`, restrict mutation and keep entity identity independent of volatile temporal values.

## 8. Moving to `java.time` in New Designs

`java.time` types clearly separate domain meanings:

| Java Type | Semantics | Common Mapping |
|---|---|---|
| `LocalDate` | Calendar date | SQL `DATE` |
| `LocalTime` | Time of day | SQL `TIME` |
| `LocalDateTime` | Local date and time without offset | SQL `TIMESTAMP` without time zone |
| `Instant` | Point in time on UTC timeline | Timestamp per explicit provider/schema mechanism |
| `OffsetDateTime` | Date-time with UTC offset | Matching timestamp type if provider/DBMS supports; original offset not always kept |
| `ZonedDateTime` | Date-time bound to region and timezone rules | Requires provider mapping mechanism or extra zone ID column |

JPA 2.2 already standardized common Java 8 types such as `LocalDate`, `LocalTime`, `LocalDateTime`, `OffsetTime`, and `OffsetDateTime`. Others like `Instant` or `ZonedDateTime` depend on the spec/provider version in use; modern Hibernate ORM provides built-in support for many of them.

### 8.1. Modern Entity Equivalent to the Legacy Example

~~~java
package com.example.modern;

import jakarta.persistence.*;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;

@Entity
@Table(name = "opening_schedules")
public class OpeningSchedule {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "effective_date", nullable = false)
    private LocalDate effectiveDate;

    @Column(name = "start_time", nullable = false)
    private LocalTime startTime;

    @Column(name = "updated_at", nullable = false)
    private Instant updatedAt;

    protected OpeningSchedule() {}

    public OpeningSchedule(
        LocalDate effectiveDate,
        LocalTime startTime,
        Instant updatedAt
    ) {
        this.effectiveDate = effectiveDate;
        this.startTime = startTime;
        this.updatedAt = updatedAt;
    }

    public LocalDate getEffectiveDate() {
        return effectiveDate;
    }

    public LocalTime getStartTime() {
        return startTime;
    }

    public Instant getUpdatedAt() {
        return updatedAt;
    }
}
~~~

This example assumes the JPA provider supports `Instant` with a database-compatible mapping configured. There is no `@Temporal` because the Java types already express each field's semantics clearly.

An important benefit: `LocalDate`, `LocalTime`, and `Instant` are immutable. Operations like `date.plusDays(1)` return a new value without mutating the old object, sparing entity APIs from many bugs caused by mutable `Date`/`Calendar`.

### 8.2. `LocalDateTime` Is Not `Instant`

`LocalDateTime.of(2026, 11, 15, 9, 0)` only states "9 AM on Nov 15", without saying whether it is 9 AM in Hanoi, Tokyo, or New York. To produce an instant, you must supply a zone or offset:

~~~java
LocalDateTime local = LocalDateTime.of(2026, 11, 15, 9, 0);
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

Instant instant = local.atZone(zone).toInstant();
~~~

Combining a local date-time with a zone also requires handling missing or overlapping hours in regions with daylight saving time. When scheduling for such locations, define business rules for non-existent or ambiguous times.

## 9. Common Legacy Conversions

### 9.1. `Date` ↔ `Instant`

~~~java
Date legacy = new Date();

Instant instant = legacy.toInstant();
Date again = Date.from(instant);
~~~

This conversion fits when `Date` genuinely represents an instant. `Date` only retains milliseconds, so converting an `Instant` with nanoseconds to `Date` can lose sub-millisecond precision.

### 9.2. `Date` → `LocalDate`

You must specify a zone, because one instant can fall on two different calendar dates in two places:

~~~java
Date legacy = new Date();
ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");

LocalDate date = legacy.toInstant()
    .atZone(businessZone)
    .toLocalDate();
~~~

Reverse direction:

~~~java
LocalDate date = LocalDate.of(2026, 11, 15);

Date legacyAtDayStart = Date.from(
    date.atStartOfDay(businessZone).toInstant()
);
~~~

Using an instant to stand in for a `LocalDate` is a **representation convention**, not a claim that calendar dates inherently carry a time zone or hour.

For `java.sql.Date` obtained directly from JDBC:

~~~java
java.sql.Date sqlDate = resultSet.getDate("effective_date");
LocalDate localDate = sqlDate.toLocalDate();
~~~

Never call `sqlDate.toInstant()`; that method is unsupported on `java.sql.Date`.

### 9.3. `Calendar` → `ZonedDateTime`

~~~java
Calendar legacyCalendar = Calendar.getInstance(
    java.util.TimeZone.getTimeZone("Asia/Ho_Chi_Minh")
);

ZonedDateTime zoned = legacyCalendar.toInstant()
    .atZone(legacyCalendar.getTimeZone().toZoneId());
~~~

This preserves the held instant and interprets it in the `Calendar`'s `TimeZone`. If the `Calendar` was created with the wrong timezone initially, the conversion cannot guess the right zone retroactively.

### 9.4. `Timestamp` → `Instant`

~~~java
java.sql.Timestamp legacyTimestamp = java.sql.Timestamp.from(
    Instant.parse("2026-11-15T02:00:00Z")
);
Instant instant = legacyTimestamp.toInstant();
~~~

Preserving nanoseconds depends on the SQL column and JDBC driver. Going through `java.util.Date` can lose precision.

## 10. Timezone: Choosing a Consistent Storage Strategy

### 10.1. Global Event Timestamps

Values like `createdAt`, `paidAt`, and `updatedAt` are events that occurred. In the domain, `Instant` usually fits. When displaying to users, convert to their zone. Never mix up **storing instants** and **displaying local time**.

### 10.2. Recurring Times by Location

For example, "the store opens at 09:00 every day in Hanoi." That is not a single fixed instant, but `LocalTime 09:00` paired with `ZoneId Asia/Ho_Chi_Minh` when computing concrete date instants. Storing a single `Instant` will not accurately represent a recurring schedule.

### 10.3. Hibernate Timezone Configuration

A familiar setting:

~~~properties
hibernate.jdbc.time_zone=UTC
~~~

Depending on provider/version and JDBC types, this option can affect how Hibernate binds/extracts temporal values. It **does not make a `TIMESTAMP WITHOUT TIME ZONE` column store a zone ID**; nor does it fix legacy data previously written in another timezone.

To use it properly, know all four elements: Java type, actual SQL type, existing data conventions, and how the provider/JDBC driver converts values. Do not just add a UTC property and assume every timestamp is now right.

## 11. Migrating Data from `Date`/`Calendar` to `java.time`

Changing the Java declaration can look simple:

~~~java
// Legacy
@Temporal(TemporalType.DATE)
private Date birthday;

// Modern
private LocalDate birthday;
~~~

If the schema is already SQL `DATE` and the business meaning truly is a calendar date, this change is usually straightforward. Yet if the schema is `TIMESTAMP`, changing only the Java type can **lose information** or **shift dates**.

Examples of cases needing clarification:

| Legacy Data | What Must Be Clarified Before Migrating |
|---|---|
| `birthday TIMESTAMP` | In which zone was the date entered, and does the time portion carry real meaning? |
| `created_at TIMESTAMP WITHOUT TIME ZONE` | Was data saved in UTC or local time? Did multiple services use different rules? |
| `daily_start TIMESTAMP` | Is the date part a real date or a dummy date used just to hold a time? |
| `expiration_date DATE` | Does it expire at start or end of day? In whose timezone? |
| `schedule_at TIMESTAMP` | Where is the appointment venue? Must the zone ID and DST rules be preserved? |

When migrating schemas, use controlled migrations such as Flyway/Liquibase, establish rules before updating data, and ensure concurrently running application versions do not write in two different time zones.

**No annotation can recover a lost timezone** or a time portion already truncated by saving into SQL `DATE`. Do not expect changing `TemporalType.DATE` to `TIMESTAMP` to retroactively enrich old data.

### 11.1. Choosing the Source for `createdAt`

You can supply the value from a service with an injected `Clock`, from `Instant.now()` in code, from a `@PrePersist` callback, or via a database default/trigger. Pick one explicit policy so creation timestamps are not recorded using inconsistent clocks/time zones.

Example:

~~~java
@PrePersist
void assignCreationTime() {
    if (createdAt == null) {
        createdAt = Instant.now();
    }
}
~~~

In systems requiring deterministic time testing, using a `Clock` provided by the service simplifies controlling the time source.

## 12. Frequently Asked Questions

### Does Every Temporal Field Need `@Temporal`?

No. `@Temporal` is for JPA mapping of legacy `java.util.Date`/`java.util.Calendar`. For `java.time` types supported by the provider, use standard mappings without this annotation.

### Does `@Temporal(TIMESTAMP)` Always Store UTC?

No. It specifies date + time, not all timezone aspects. You must verify the DB column type and how the provider/JDBC driver interprets values.

### Why Does a `@Temporal(DATE)` Field Still Print a Time When Read Back?

Because in Java it is still a `Date`, an object representing an instant. The provider must turn a SQL date-only value into a `Date` instance somehow. The displayed time is not business time data persisted in the `DATE` column.

### Can `TemporalType.TIME` Be Used with `Date`?

Yes in legacy mappings, when business logic only requires time of day. However, `LocalTime` expresses that intent much better in new code.

### Does `Calendar` Save Its Timezone into a `TIMESTAMP` Column?

Not automatically. The `Calendar` object has a `TimeZone`, yet regular SQL timestamp columns do not save the original zone ID. If the domain must retain regional zones, design separate mappings/schema.

### If Two Servers Are in Different Timezones, Will `Date` Values Be Equal?

If they represent the same instant, epoch milliseconds can match. Yet formatted strings and how a timezone-less SQL timestamp is written/read can differ depending on conversion settings.

### Why Not Query `created_at` Using Equality for a Whole Day?

Because a SQL timestamp contains time. Equality may match only a single midnight instant; to fetch an entire day, use a `[start, end)` range based on business timezone and actual schema.

## 13. Practice Exercises

**Exercise 1:** A legacy system has:

~~~java
private Date birthDate;
private Date officeOpenTime;
private Date lastLoginAt;
~~~

Choose the appropriate `@Temporal` for each field and explain which part of the data is not saved. Hint: `DATE`, `TIME`, and `TIMESTAMP` correspond to calendar date, time of day, and date-time instant.

**Exercise 2:** Convert the three fields above to appropriate `java.time` types. Explain why `@Temporal` is not needed for the new types and which field requires specifying a time zone.

**Exercise 3:** Write a JPQL query to find all records whose `createdAt` falls on November 15, 2026 in the `Asia/Ho_Chi_Minh` zone. Use two timestamp parameters with an exclusive upper bound, and identify what must be known about the column type and storage rules.

**Exercise 4:** A table stores `birthday TIMESTAMP`; most rows have time `00:00` while some rows have `07:00`. Before switching to `LocalDate` and `DATE`, which timezone and input rules must be inspected to avoid shifting dates?

**Exercise 5:** Suppose an appointment occurs at 09:00 in a country with daylight saving time. Why might storing only `LocalDateTime` or a fixed offset be insufficient to compute the correct future appointment instant?

## 14. Key Rules to Remember

- **`@Temporal` is for `java.util.Date` and `java.util.Calendar`**: choose `DATE`, `TIME`, or `TIMESTAMP` per business semantics.
- `DATE` drops time, `TIME` drops date; `TIMESTAMP` has both date and time yet does not guarantee saving a zone ID.
- When binding JPQL `Date`/`Calendar` parameters, you can use the `setParameter(..., TemporalType.XXX)` overload.
- On timestamp columns, filter a single day using a half-open range derived from the business timezone, avoiding comparing a timestamp against a date.
- `Date`/`Calendar` are mutable; protect entity state and avoid putting mutable objects into uncontrolled equality/hashing.
- **New code should prefer `java.time`**. `LocalDate`, `LocalTime`, `LocalDateTime`, and `Instant` carry distinct semantics and do not use `@Temporal`.
- Time zones, precision, SQL dialects, and JDBC drivers are all part of storage design; a single annotation does not replace defining and controlling them.

When working with legacy JPA applications, read the data semantics first, verify the actual column types, and only then choose or adjust `@Temporal`. In new development, model with domain-accurate `java.time` types instead of forcing an ambiguous `Date` to represent every kind of temporal information.
