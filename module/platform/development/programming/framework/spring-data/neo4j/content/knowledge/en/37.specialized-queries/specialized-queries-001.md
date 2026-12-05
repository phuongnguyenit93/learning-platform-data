# Querying Time and Time Ranges with Appropriate Data Types

Applications managing orders, appointments, reservations, and activity history frequently need to filter data by date, point in time, or time range. An accurate temporal query starts with choosing the right data type: calendar date, local time, point in time with a time zone, or an elapsed amount of time.

Neo4j Cypher has dedicated temporal types such as `DATE`, `LOCAL DATETIME`, `ZONED DATETIME`, and `DURATION`. Spring Data Neo4j (SDN) maps these types to `java.time` so that entities and query parameters preserve their exact semantics. Storing time as arbitrary strings or integers without clear conventions makes comparison, range filtering, and time zone handling difficult to get right.

After this lesson, you will be able to:

- Choose the appropriate temporal type for dates, times, points in time, and durations.
- Map `java.time` types to Neo4j temporal types.
- Pass temporal parameters safely through repositories, templates, and drivers.
- Write range queries with explicit inclusive/exclusive boundaries.
- Find events that overlap with a time range.
- Handle time zones, Daylight Saving Time (DST), and local dates.
- Use `DURATION` for calendar durations or elapsed time.
- Create range indexes and inspect temporal query plans.

## 1. Choosing the Right Data Type Before Writing Queries

Neo4j supports five types representing temporal instants and one type representing an amount of time:

| Cypher Type | Meaning | Common Java Type |
|---|---|---|
| `DATE` | Calendar date without time or time zone | `LocalDate` |
| `LOCAL TIME` | Time of day without date or time zone | `LocalTime` |
| `ZONED TIME` | Time of day with a time zone offset | `OffsetTime` |
| `LOCAL DATETIME` | Local date and time without a time zone | `LocalDateTime` |
| `ZONED DATETIME` | A point in time with date, time, and time zone | `ZonedDateTime` |
| `DURATION` | Amount of time between two points or an amount to add/subtract | `Duration`, `Period`, or `IsoDuration` |

Choose based on business semantics:

- Date of birth, expected delivery date, or holiday: use `LocalDate`/`DATE`.
- Daily opening hours: use `LocalTime`/`LOCAL TIME`; if the rule depends on geographic region, also store `ZoneId`.
- Timestamp when an order was created: use `ZonedDateTime` or `Instant` following a UTC convention.
- Appointment at 09:00 in a specific city: use a zoned type or store the local date/time together with the time zone ID.
- Processing time of 90 minutes: use `Duration` or `DURATION`.

Do not use `LocalDateTime` to represent a global point in time if the system has users across multiple time zones. For example, `2026-11-27T09:00` does not uniquely identify a point in time without time zone information.

## 2. Time Zones and How Neo4j Stores Temporal Instants

For `ZONED DATETIME`, Neo4j accepts a point in time along with an offset or a time zone name. Zone names such as `Asia/Ho_Chi_Minh` or `Europe/Berlin` are based on the IANA time zone database. Neo4j stores the instant internally in UTC and applies the time zone when representing the value.

This allows comparing two points in time in real chronological order, even if they were entered in different time zones. Two values representing the same UTC instant but carrying different time zones are not considered equal; the time zone is preserved for representation and distinguishing values.

For example:

~~~cypher
RETURN
    datetime('2026-11-27T09:00:00+07:00') AS hcmTime,
    datetime('2026-11-27T02:00:00Z') AS utcTime
~~~

The two values above represent the same point in time. When displayed, each value can retain the offset or time zone name that was provided.

### Using IANA Time Zone Names for Appointments

A fixed offset like `+07:00` is sufficient to represent an already determined instant. However, when scheduling future times in regions with DST, use an IANA zone name instead of hardcoding an offset:

~~~cypher
RETURN datetime({
    year: 2026,
    month: 11,
    day: 27,
    hour: 9,
    minute: 0,
    timezone: 'Europe/Berlin'
}) AS appointmentTime
~~~

Zone names allow DST rules to be applied for a specific date. Time zone rules can be updated in the IANA database; when rules change, how a future local time is displayed may change while the stored UTC instant remains unchanged.

If temporal functions are called without passing a time zone, Neo4j uses the database's default time zone, which can be configured via `db.temporal.timezone`. To keep results independent of environment configuration, pass the time zone explicitly when creating business timestamps.

If the business logic needs to preserve the original scheduling intent—for example, an appointment created at 09:00 local time—you can also store `localDateTime` and `zoneId` alongside the `ZONED DATETIME` `startsAt` property. This is useful when you need to explain or recalculate a schedule after time zone rules change.

### Local Time Is Not an Instant

`LOCAL TIME` only has hours, minutes, seconds, and fractional seconds; it has no date. `ZONED TIME` adds an offset but still has no date. These two types are suitable for time-of-day values, such as opening hours or daily recurring times. They are not sufficient to identify an absolute point in time when sorting events across multiple days.

## 3. Mapping Java Time with Spring Data Neo4j

SDN provides built-in conversion for many Java temporal types to Cypher types:

| Java Type | Cypher Type | Native Driver Mapping |
|---|---|---|
| `LocalDate` | `DATE` | Yes |
| `LocalTime` | `LOCAL TIME` | Yes |
| `OffsetTime` | `ZONED TIME` | Yes |
| `LocalDateTime` | `LOCAL DATETIME` | Yes |
| `ZonedDateTime` | `ZONED DATETIME` | Yes |
| `OffsetDateTime` | `ZONED DATETIME` | Yes |
| `Instant` | `ZONED DATETIME` | Via SDN converter |
| `Period` | `DURATION` | Conditional: no seconds/nanoseconds |
| `Duration` | `DURATION` | Conditional: no months/days |

The Neo4j Java Driver directly accepts supported Java temporal types when passing query parameters. Specifically, `ZonedDateTime` and `OffsetDateTime` are the Java types for `ZONED DATETIME`. `Instant` does not have its own time zone for native driver mapping; SDN provides a converter for this type. The driver also supports `Period` when the duration only has calendar components and `Duration` when the duration only has seconds/nanoseconds components. SDN has dedicated converters for both of these types.

When reading results directly with the Driver, values are wrapped in a `Value`. You can use `asLocalDate()`, `asZonedDateTime()`, `asLocalDateTime()`, or the corresponding method to retrieve the Java type.

### When to Use Instant vs. ZonedDateTime?

- Use `Instant` when the business only needs an absolute UTC timestamp, such as a log timestamp or payment timestamp. SDN converts it to `ZONED DATETIME` in UTC.
- Use `ZonedDateTime` when you need to preserve both the instant and the time zone, such as an appointment at a specific location.
- Use `LocalDateTime` when the value truly represents a date/time on a local wall clock and the time zone is managed separately.

For code using the Neo4j Java Driver directly, if you have an `Instant`, convert it to a UTC `ZonedDateTime` or UTC `OffsetDateTime` before binding the parameter.

### Period and Duration in Java

`Period` represents a calendar-based amount of time such as years, months, and days. `Duration` represents an amount of time in seconds and nanoseconds. For example:

~~~java
Period oneCalendarMonth = Period.ofMonths(1);
Period oneCalendarDay = Period.ofDays(1);

Duration ninetyMinutes = Duration.ofMinutes(90);
Duration twentyFourHours = Duration.ofHours(24);
~~~

Neo4j `DURATION` has months, days, seconds, and nanoseconds components. When using the Driver directly, `Period` is supported if it has no seconds/nanoseconds components; `Duration` is supported if it has no months/days components. If you need a duration combining both component groups, use `org.neo4j.driver.types.IsoDuration`.

SDN provides converters for both `Period` and `Duration` to `DURATION`. Choose the Java type according to business meaning, and avoid assuming a calendar month is always 30 days or a calendar day is always exactly 24 hours.

## 4. Modeling an Entity with Dates and Instants

Consider an appointment management system. Each appointment has a service date, a start time, and an end time:

~~~java
package com.acme.graph.domain;

import java.time.LocalDate;
import java.time.ZonedDateTime;

import org.springframework.data.annotation.Id;
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Appointment")
public class Appointment {

    @Id
    @GeneratedValue
    private Long id;

    private String appointmentCode;
    private LocalDate serviceDate;
    private ZonedDateTime startsAt;
    private ZonedDateTime endsAt;

    public Long getId() {
        return id;
    }

    public String getAppointmentCode() {
        return appointmentCode;
    }

    public LocalDate getServiceDate() {
        return serviceDate;
    }

    public ZonedDateTime getStartsAt() {
        return startsAt;
    }

    public ZonedDateTime getEndsAt() {
        return endsAt;
    }
}
~~~

`serviceDate` is suitable for filtering by business date. `startsAt` and `endsAt` define the actual instants with time zone. Storing both the service date and the start time may be redundant from a pure data standpoint, but it is useful when the business date differs from the UTC date or when reporting queries need to run by local calendar date.

## 5. Querying by Date with DATE

If a property is stored as `LocalDate`/`DATE`, querying by date is straightforward:

~~~java
import java.time.LocalDate;
import java.time.ZonedDateTime;
import java.util.List;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface AppointmentRepository
        extends Neo4jRepository<Appointment, Long> {

    @Query("""
        MATCH (a:Appointment)
        WHERE a.serviceDate = $serviceDate
        RETURN a
        ORDER BY a.startsAt
        """)
    List<Appointment> findForServiceDate(
        @Param("serviceDate") LocalDate serviceDate
    );
}
~~~

The `LocalDate` parameter is converted by the Driver/SDN into a Cypher `DATE`. There is no need to convert the date to a string and concatenate it into the Cypher query.

If you need to find a range of dates, use two date parameters of the same type:

~~~cypher
MATCH (a:Appointment)
WHERE a.serviceDate >= $fromDate
  AND a.serviceDate < $untilDate
RETURN a
ORDER BY a.serviceDate, a.startsAt
~~~

For example, a range from day 1 to before day 8 includes days 1–7. This avoids having to calculate the last day based on time precision.

## 6. Querying Instants with Half-Open Intervals

For `ZONED DATETIME` properties, represent intervals using two boundaries:

- `fromInclusive`: the start boundary, included in the results.
- `untilExclusive`: the end boundary, excluded from the results.

This interval is commonly written as `[from, until)`. An event occurring exactly at the end boundary belongs to the next interval and will not be counted twice across consecutive queries.

Method in `AppointmentRepository`:

~~~java
@Query("""
    MATCH (a:Appointment)
    WHERE a.startsAt >= $fromInclusive
      AND a.startsAt < $untilExclusive
    RETURN a
    ORDER BY a.startsAt
    """)
List<Appointment> findStartingInRange(
    @Param("fromInclusive") ZonedDateTime fromInclusive,
    @Param("untilExclusive") ZonedDateTime untilExclusive
);
~~~

The service calls the repository with two boundaries of the same type:

~~~java
ZonedDateTime from = ZonedDateTime.parse(
    "2026-11-27T00:00:00+07:00[Asia/Ho_Chi_Minh]"
);
ZonedDateTime until = ZonedDateTime.parse(
    "2026-11-28T00:00:00+07:00[Asia/Ho_Chi_Minh]"
);

List<Appointment> appointments =
    appointmentRepository.findStartingInRange(from, until);
~~~

Avoid writing `a.startsAt >= $from AND a.startsAt <= $until` if two consecutive intervals share a boundary. An exclusive upper bound prevents an event at exact midnight from being returned for both the previous day and the next day.

### Finding All Events on a Local Day

If the user selects a day in a specific time zone, compute the start of that day and the start of the next day in that exact zone:

~~~java
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZonedDateTime;

LocalDate day = LocalDate.of(2026, 11, 27);
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

ZonedDateTime from = day.atStartOfDay(zone);
ZonedDateTime until = day.plusDays(1).atStartOfDay(zone);

List<Appointment> appointments =
    appointmentRepository.findStartingInRange(from, until);
~~~

Use `plusDays(1).atStartOfDay(zone)` instead of adding a fixed 24 hours. In regions with DST, a local day can be 23 or 25 hours long. Constructing boundaries by calendar date ensures the query reflects the exact local day selected by the user.

## 7. Finding Overlapping Time Ranges

An appointment or booking typically occupies an interval `[startsAt, endsAt)`. To find all appointments that overlap with a requested interval `[requestedFrom, requestedUntil)`, use the condition:

~~~cypher
MATCH (a:Appointment)
WHERE a.startsAt < $requestedUntil
  AND a.endsAt > $requestedFrom
RETURN a
ORDER BY a.startsAt
~~~

This condition excludes the two non-overlapping cases:

- An appointment that ends exactly when the requested interval starts.
- An appointment that starts exactly when the requested interval ends.

For example, appointment A from 09:00 to 10:00 and appointment B from 10:00 to 11:00 are not considered overlapping when using half-open intervals. This is a useful convention for room bookings, scheduling, and shift assignments.

The same query can be used in the repository:

~~~java
// Add to AppointmentRepository.
@Query("""
    MATCH (a:Appointment)
    WHERE a.startsAt < $requestedUntil
      AND a.endsAt > $requestedFrom
    RETURN a
    ORDER BY a.startsAt
    """)
List<Appointment> findOverlapping(
    @Param("requestedFrom") ZonedDateTime requestedFrom,
    @Param("requestedUntil") ZonedDateTime requestedUntil
);
~~~

Before querying, the service should validate `requestedFrom.isBefore(requestedUntil)`. An empty or inverted interval is usually a business input error.

## 8. Passing Temporal Parameters with Neo4jTemplate and Neo4jClient

Java Time types can be passed directly through the parameter map of `Neo4jTemplate`:

~~~java
import java.util.List;
import java.util.Map;

Map<String, Object> parameters = Map.of(
    "from", fromInclusive,
    "until", untilExclusive
);

List<Appointment> results = neo4jTemplate.findAll(
    """
    MATCH (a:Appointment)
    WHERE a.startsAt >= $from
      AND a.startsAt < $until
    RETURN a
    ORDER BY a.startsAt
    """,
    parameters,
    Appointment.class
);
~~~

With `Neo4jClient`, bind the same temporal types:

~~~java
import java.time.ZonedDateTime;
import java.util.List;

import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Service;

record AppointmentSummary(String code, ZonedDateTime startsAt) {}

@Service
public class AppointmentQueryService {

    private final Neo4jClient neo4jClient;

    public AppointmentQueryService(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    public List<AppointmentSummary> findBetween(
            ZonedDateTime fromInclusive,
            ZonedDateTime untilExclusive) {

        return neo4jClient.query("""
                MATCH (a:Appointment)
                WHERE a.startsAt >= $from
                  AND a.startsAt < $until
                RETURN a.appointmentCode AS code,
                       a.startsAt AS startsAt
                ORDER BY startsAt
                """)
            .bind(fromInclusive).to("from")
            .bind(untilExclusive).to("until")
            .fetchAs(AppointmentSummary.class)
            .mappedBy((typeSystem, record) ->
                new AppointmentSummary(
                    record.get("code").asString(),
                    record.get("startsAt").asZonedDateTime()
                )
            )
            .all();
    }
}
~~~

The temporal parameter must have a type compatible with the property being compared. For example, if `serviceDate` is `DATE`, use `LocalDate`; if `startsAt` is `ZONED DATETIME`, use `ZonedDateTime` or a corresponding type supported by an SDN converter.

## 9. Using DURATION to Compute Durations

`DURATION` represents an amount of time, not a start or end instant. You can construct a duration using an ISO-8601 string:

~~~cypher
RETURN
    duration('PT90M') AS ninetyMinutes,
    duration('P1M') AS oneCalendarMonth,
    duration('P1D') AS oneCalendarDay
~~~

Important designators:

| Symbol | Meaning |
|---|---|
| `P` | Starts a duration |
| `Y` | Years |
| `M` before `T` | Months |
| `W` | Weeks |
| `D` | Days |
| `T` | Starts the time part |
| `H` | Hours |
| `M` after `T` | Minutes |
| `S` | Seconds |

Examples:

- `P1M`: one calendar month.
- `P7D`: seven calendar days.
- `PT24H`: twenty-four hours.
- `PT90M`: ninety minutes.
- `P1DT2H30M`: one day, two hours, and thirty minutes.

### Adding a Duration to a Temporal Instant

~~~cypher
WITH datetime('2026-11-27T09:00:00+07:00') AS startsAt
RETURN
    startsAt + duration('PT90M') AS endsAt
~~~

A parameterized duration can also be used:

~~~cypher
MATCH (a:Appointment {appointmentCode: $code})
RETURN a.startsAt + $duration AS estimatedEnd
~~~

In Java, `Duration.ofMinutes(90)` fits a 90-minute duration. If you need to add one calendar month, use `Period.ofMonths(1)` to preserve calendar semantics.

### Computing the Difference Between Two Instants

Cypher provides `duration.between(from, to)` to calculate a duration using calendar components:

~~~cypher
MATCH (a:Appointment {appointmentCode: $code})
RETURN duration.between(a.startsAt, a.endsAt) AS elapsed
~~~

If you need the whole-number difference in seconds, use `duration.inSeconds(from, to)` and read the `seconds` component:

~~~cypher
MATCH (a:Appointment {appointmentCode: $code})
RETURN duration.inSeconds(a.startsAt, a.endsAt).seconds AS elapsedSeconds
~~~

If you need sub-second precision, also read the `nanoseconds` component and add it in seconds. The `duration.inDays` and `duration.inMonths` functions truncate fractional differences smaller than one whole unit. Therefore, choose the function based on the reporting meaning: actual elapsed seconds, calendar days, or calendar months.

Do not compare two `DURATION` values directly with `<` or `>` to decide which duration is longer. Months and years have variable lengths; Cypher does not define a total ordering for two durations, and the comparison can return `null`. If the business logic needs to compare elapsed time, normalize to seconds/nanoseconds or compare two instants under the same convention.

## 10. Distinguishing Elapsed Time from Calendar Time

A calendar day is not always equivalent to 24 actual hours. When DST begins or ends, the local clock can jump forward or backward.

In Java:

- `ZonedDateTime.plusDays(1)` advances by one calendar day in that time zone.
- `ZonedDateTime.plusHours(24)` adds 24 elapsed hours.
- `LocalDate.plusDays(1)` advances the calendar date without considering time zones.
- `Duration.ofHours(24)` represents 24 hours.
- `Period.ofDays(1)` represents one calendar day.

For work schedules, holidays, or recurring appointments, prefer calendar- and time-zone-aware operations. For timeouts, processing times, or rental durations billed by the second, prefer elapsed-time durations.

## 11. Optimizing Temporal Queries with Range Indexes

Neo4j supports indexes for temporal values. An index on a temporal instant supports exact lookups and range lookups. For example, creating a range index on appointment start times:

~~~cypher
CREATE RANGE INDEX appointment_starts_at IF NOT EXISTS
FOR (a:Appointment)
ON (a.startsAt)
~~~

A query of the form:

~~~cypher
MATCH (a:Appointment)
WHERE a.startsAt >= $from
  AND a.startsAt < $until
RETURN a
ORDER BY a.startsAt
~~~

can leverage the index to find appointments within the time range.

Avoid transforming the indexed property directly inside the filter condition:

~~~cypher
// Avoid when you need the range index on a.startsAt.
MATCH (a:Appointment)
WHERE date(a.startsAt) = $serviceDate
RETURN a
~~~

Instead, compute the two time boundaries in Java and pass them into a range query. This keeps the property directly in the predicate:

~~~cypher
MATCH (a:Appointment)
WHERE a.startsAt >= $from
  AND a.startsAt < $until
RETURN a
~~~

After creating the index, use `EXPLAIN` to inspect the plan and `PROFILE` on representative data to confirm operators, row counts, and database hits. An index does not guarantee a fast query if the filter is not selective or if the query expands too many relationships.

## 12. Parameterization and Type Checking

Always pass temporal values through parameters:

~~~java
Map<String, Object> parameters = Map.of(
    "serviceDate", LocalDate.of(2026, 11, 27)
);
~~~

Avoid concatenating date/time strings directly into Cypher:

~~~java
// Avoid: input data is concatenated into the query string.
String cypher =
    "MATCH (a:Appointment) WHERE a.startsAt >= datetime('" + input + "') RETURN a";
~~~

Parameters allow the Driver to send the proper data type and separate values from the query structure. If receiving date/time strings from an HTTP request, parse and validate them at the application boundary:

~~~java
ZonedDateTime startsAt = ZonedDateTime.parse(input);
~~~

If the input string lacks an offset or zone but the business logic requires an instant, either require the client to send a time zone or apply a clearly defined business time zone. Do not silently rely on the server's default time zone without an explicit convention.

When comparing temporal instants, keep both sides in the same Cypher type—for example, `ZONED DATETIME` with `ZONED DATETIME`, or `DATE` with `DATE`. Cypher does not automatically interpret a `DATE` as the start of day of a `ZONED DATETIME`; construct explicit time boundaries in the application.

You can inspect property types using Cypher:

~~~cypher
MATCH (a:Appointment)
RETURN valueType(a.startsAt) AS startsAtType,
       valueType(a.serviceDate) AS serviceDateType
LIMIT 5
~~~

This helps detect legacy data that was written as `STRING` instead of native temporal types.

## 13. Common Pitfalls

**Using STRING for dates and times.** ISO strings may sort correctly in some cases, but they lack native temporal types, time zone semantics, and temporal operators. Use `DATE`, `LOCAL DATETIME`, or `ZONED DATETIME`.

**Using LocalDateTime for global instants.** `LocalDateTime` has no time zone, so it becomes ambiguous when data comes from multiple regions. Use `ZonedDateTime` or `Instant` with a UTC convention.

**Confusing Duration with an instant.** Duration is an amount of time with no start/end point. Store start/end as temporal instants and use duration to compute differences.

**Adding 24 hours to get the next day in every time zone.** DST can make a day 23 or 25 hours long. Compute the start of the next day using `date.plusDays(1).atStartOfDay(zone)`.

**Using an inclusive upper bound for adjacent intervals.** A `<= until` condition can cause an event on the exact boundary to appear twice. Use half-open intervals `[from, until)`.

**Comparing durations directly.** Cypher has no total ordering for two durations because months and years vary in length. Normalize to a business unit before comparing.

**Using a Java type that mismatches the property.** Comparing `LocalDate` against `ZONED DATETIME` does not automatically turn into the intended date query. Use a parameter whose type matches the property.

**Wrapping the property in a function during range filtering.** `date(a.startsAt)` can prevent the planner from using the range index on `startsAt` as expected. Compute boundaries in Java and filter the property directly.

**Forgetting nanoseconds.** Temporal values and Java Time support nanosecond precision. Do not assume data only has millisecond precision when comparing or testing boundaries.

## 14. Self-Check

1. How do `DATE`, `LOCAL DATETIME`, and `ZONED DATETIME` differ?
2. Why is `LocalDateTime` insufficient to represent a global point in time?
3. How does Neo4j handle time zones and internal UTC storage?
4. Which Cypher types does SDN map `LocalDate`, `ZonedDateTime`, `Instant`, `Period`, and `Duration` to?
5. Why should you use half-open intervals `[from, until)` for temporal queries?
6. Which Cypher condition finds appointments overlapping a requested interval?
7. How does `Period.ofDays(1)` differ from `Duration.ofHours(24)` when handling DST?
8. Why should you avoid comparing two `DURATION` values directly with `<` or `>`?
9. Which temporal queries does a range index support?
10. Why should you compute time boundaries in Java instead of calling `date()` on a property in the filter condition?

**Hands-on Exercise:** Create an `Appointment` entity with `serviceDate: LocalDate`, `startsAt: ZonedDateTime`, and `endsAt: ZonedDateTime`. Write a repository method to find appointments starting within a day using `[from, until)` and computing day boundaries with a passed `ZoneId`. Also write a query to find appointments overlapping a new booking interval. Create a range index on `startsAt` and inspect it with `EXPLAIN`/`PROFILE`. Finally, compute appointment duration using `duration.between()` and seconds using `duration.inSeconds()`, then test across a DST transition day to distinguish a calendar day from 24 elapsed hours.

## References

- [Neo4j Cypher Manual — Temporal values and time zones](https://neo4j.com/docs/cypher-manual/current/values-and-types/temporal/)
- [Neo4j Cypher Manual — Temporal functions](https://neo4j.com/docs/cypher-manual/current/functions/temporal/)
- [Neo4j Cypher Manual — Duration functions](https://neo4j.com/docs/cypher-manual/current/functions/temporal/duration/)
- [Neo4j Cypher Manual — Temporal operators](https://neo4j.com/docs/cypher-manual/current/expressions/temporal-operators/)
- [Neo4j Cypher Manual — Equality, ordering and comparison](https://neo4j.com/docs/cypher-manual/current/values-and-types/ordering-equality-comparison/)
- [Neo4j Cypher Manual — Indexes and temporal range lookups](https://neo4j.com/docs/cypher-manual/current/indexes/)
- [Neo4j Java Driver Manual — Data types and mapping to Cypher types](https://neo4j.com/docs/java-manual/current/data-types/)
- [Spring Data Neo4j — Conversions](https://docs.spring.io/spring-data/neo4j/reference/appendix/conversions.html)
