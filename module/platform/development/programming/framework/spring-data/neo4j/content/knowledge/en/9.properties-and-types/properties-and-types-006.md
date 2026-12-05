# Dates, Times, Instants, Time Zones, and Durations

Neo4j supports date, time, and duration values as native data types. Spring Data Neo4j (SDN) can map the corresponding Java temporal types through the Neo4j Java Driver. When designing entities, it is important to choose the right type for the semantics of the data: a birth date is not the same as the instant an event occurred; opening hours are not the same as a timezone-aware instant; and a calendar duration is not always equivalent to a fixed number of seconds.

If everything is stored as strings, the application must parse and normalize data itself, and is prone to bugs when comparing, sorting, or calculating. Using native temporal types lets Neo4j understand whether a value is a date, time, instant, or duration and supports appropriate Cypher operations.

## 1. Temporal Concepts to Distinguish

Before choosing a Java type, identify what the data represents:

- **Calendar date:** a specific day without a time or time zone, such as a birth date or expiration date.
- **Time of day:** a time on a clock without a date, such as daily opening hours.
- **Local date and time:** date and time on a clock at a location, without specifying a time zone or offset.
- **Absolute instant:** a point on the timeline that can be converted to UTC and compared consistently across regions.
- **Time zone:** geographical rules such as `Asia/Ho_Chi_Minh`, including historical offset changes or daylight saving time rules for that region.
- **Duration:** a span of time. A span may represent elapsed seconds or a calendar interval such as one month.

Two values with the same date and time fields but different time zones can represent two different instants. Conversely, the same absolute instant can be displayed as different local times.

## 2. Temporal Types in Neo4j and Java

Neo4j has temporal types corresponding to Cypher functions such as `date()`, `localtime()`, `time()`, `localdatetime()`, `datetime()`, and `duration()`.

| Semantics | Common Java Type | Neo4j Temporal Type | Notes |
|---|---|---|---|
| Calendar date | `LocalDate` | `DATE` | No time or time zone |
| Local time | `LocalTime` | `LOCAL TIME` | No date or offset |
| Time with offset | `OffsetTime` | `TIME` | Has offset from UTC |
| Local date and time | `LocalDateTime` | `LOCAL DATETIME` | Cannot determine an absolute instant without a time zone |
| Date and time with offset or zone | `OffsetDateTime`, `ZonedDateTime` | `DATETIME` | Has offset info; `ZonedDateTime` also carries ZoneId |
| Duration | `org.neo4j.driver.types.IsoDuration` at the driver layer | `DURATION` | Can contain months, days, seconds, and nanoseconds |

The Java types in the table belong to `java.time`, except `IsoDuration` which is a Neo4j Java Driver type. In modern versions of SDN and the driver, supported Java temporal types can be mapped via the built-in conversion mechanism. Check your project version's compatibility matrix when using less common temporal types or custom duration types.

`Instant` represents an absolute point in time in UTC without carrying a ZoneId. If the domain model uses `Instant`, verify the converter provided by your SDN/driver version; you can explicitly convert to `OffsetDateTime` in UTC or register a custom converter to control how it is stored and read.

## 3. Choosing Java Types Based on Data Semantics

### Calendar Date: `LocalDate`

Use `LocalDate` for birth dates, contract signing dates, or due dates when time of day has no meaning.

```java
import java.time.LocalDate;

private LocalDate birthDate;
```

This value is mapped to Neo4j `DATE`. Do not use `LocalDateTime` and set the time to midnight just to store a date, as that introduces unnecessary time information into the model.

### Time of Day: `LocalTime`

Use `LocalTime` for opening hours, shift start times, or daily recurring reminder times not tied to a specific date.

```java
import java.time.LocalTime;

private LocalTime opensAt;
```

`LocalTime` does not state whether 09:00 in Hanoi matches 09:00 in London or represents the same absolute instant. If business logic needs an offset, consider `OffsetTime`; if date and geographic region are needed, store a timezone-aware datetime.

### Local Date and Time: `LocalDateTime`

Use `LocalDateTime` when data is a local clock reading without yet needing to determine an absolute instant, such as a time written on a form not tied to a location or a scheduled time before a time zone is chosen.

```java
import java.time.LocalDateTime;

private LocalDateTime importedAt;
```

`LocalDateTime` contains neither an offset nor a ZoneId. From `2026-11-26T09:00` alone, you cannot determine whether an event occurred before or after another instant in a different time zone. If the data actually represents an event that already occurred, store a type with an offset or normalize the timestamp to UTC.

### Timezone-Aware Instant: `ZonedDateTime` or `OffsetDateTime`

Use `OffsetDateTime` when you need a date and time with a specific offset like `+07:00`. Use `ZonedDateTime` when you need to preserve the geographic time zone such as `Asia/Ho_Chi_Minh`, especially for future appointments affected by time zone rules.

```java
import java.time.OffsetDateTime;
import java.time.ZonedDateTime;

private OffsetDateTime receivedAt;
private ZonedDateTime scheduledAt;
```

Neo4j `DATETIME` can store offset information or a time zone name. When business logic needs to display local time accurately according to a region's rules, preserving ZoneId is meaningful. A fixed offset like `+07:00` does not capture historical rules or seasonal changes of a geographic region.

## 4. Entity Example Containing Multiple Temporal Types

Suppose an application manages events. The event date, doors-open time, start instant, and import timestamp have different semantics:

```java
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.LocalTime;
import java.time.ZonedDateTime;

import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Event")
public class Event {

    @Id
    @GeneratedValue
    private Long id;

    private String name;
    private LocalDate eventDate;
    private LocalTime doorsOpenAt;
    private ZonedDateTime startsAt;
    private LocalDateTime importedAt;

    protected Event() {
    }

    public Event(String name, LocalDate eventDate,
                 LocalTime doorsOpenAt, ZonedDateTime startsAt) {
        this.name = name;
        this.eventDate = eventDate;
        this.doorsOpenAt = doorsOpenAt;
        this.startsAt = startsAt;
    }

    public Long getId() {
        return id;
    }

    public ZonedDateTime getStartsAt() {
        return startsAt;
    }
}
```

In this entity, `eventDate` is a calendar date, `doorsOpenAt` is a wall-clock time, `startsAt` is a timezone-aware start instant, and `importedAt` is a local date-time according to the meaning assigned by the application. If `importedAt` is actually an audit timestamp of an event that already occurred, consider `OffsetDateTime` or `ZonedDateTime` instead of `LocalDateTime`.

Temporal types are mapped by value and do not need to be converted to strings before saving. If display formatting is required, format at the UI or API layer; do not turn display strings into the primary storage type.

## 5. Creating Timezone-Aware Date-Time Values in Java

When constructing an instant from a local date and time, you must supply a time zone for the conversion to be meaningful:

```java
import java.time.LocalDate;
import java.time.LocalTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;

ZonedDateTime scheduledAt = ZonedDateTime.of(
    LocalDate.of(2026, 11, 26),
    LocalTime.of(9, 30),
    ZoneId.of("Asia/Ho_Chi_Minh")
);
```

If you want to normalize an instant to UTC while preserving the same absolute point in time, use `withZoneSameInstant`:

```java
import java.time.ZoneOffset;

ZonedDateTime utcTime = scheduledAt.withZoneSameInstant(ZoneOffset.UTC);
```

`withZoneSameInstant` keeps the exact instant on the timeline and changes its representation. In contrast, `withZoneSameLocal` keeps the local time fields and reinterprets them in the new zone, which can produce a different absolute instant. These two operations are not interchangeable.

If you need to restore the original local time after storing UTC, store the ZoneId such as `Asia/Ho_Chi_Minh` in a separate property or keep a `ZonedDateTime` with the appropriate zone. Storing only the `+07:00` offset is insufficient to reconstruct all regional rules when time zone transitions occur.

## 6. Storing and Querying Temporal Types with Cypher

Cypher provides functions to construct native temporal types. Example:

```cypher
CREATE (:Event {
    eventDate: date('2026-11-26'),
    doorsOpenAt: localtime('09:00:00'),
    reminderAt: time('09:00:00+07:00'),
    importedAt: localdatetime('2026-11-26T08:45:00'),
    startsAt: datetime('2026-11-26T09:30:00+07:00[Asia/Ho_Chi_Minh]'),
    duration: duration('PT90M')
});
```

These functions create temporal values rather than text strings. When querying, you can directly compare values of the same type:

```cypher
MATCH (e:Event)
WHERE e.startsAt >= datetime('2026-11-26T00:00:00Z')
  AND e.startsAt < datetime('2026-11-27T00:00:00Z')
RETURN e
ORDER BY e.startsAt;
```

The range condition uses an inclusive lower bound and an exclusive upper bound. This style cleanly partitions consecutive time intervals without double-counting events falling right on the boundary.

## 7. Passing Temporal Parameters to Repositories

For application queries, bind typed temporal parameters instead of concatenating date-time strings into Cypher. For example, a repository finding events within a `ZonedDateTime` range:

```java
import java.time.ZonedDateTime;
import java.util.List;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface EventRepository extends Neo4jRepository<Event, Long> {

    @Query("""
        MATCH (e:Event)
        WHERE e.startsAt >= $from AND e.startsAt < $until
        RETURN e
        ORDER BY e.startsAt
        """)
    List<Event> findStartingBetween(
        @Param("from") ZonedDateTime from,
        @Param("until") ZonedDateTime until
    );
}
```

SDN and the driver convert supported Java temporal values into corresponding values in Neo4j. The `$from` and `$until` parameters retain their date-time types, so Neo4j can compare them using temporal semantics rather than string comparison.

When querying by calendar date, use `LocalDate` and conditions on a `DATE` property. When querying by absolute instant, use an offset/zone-aware type and standardize the time zone convention of both bounds. Do not mix `LocalDateTime` with `ZonedDateTime` simply because both contain a date and time.

## 8. Duration: Calendar Spans and Elapsed Time

Neo4j `DURATION` has four components: months, days, seconds, and nanoseconds. This structure matters because a month does not have a fixed number of days, and a calendar day may not always equal 24 hours in regions observing daylight saving time transitions.

Cypher example:

```cypher
RETURN duration('P1M') AS oneCalendarMonth,
       duration('P2DT3H') AS twoDaysAndThreeHours,
       duration('PT90M') AS ninetyMinutes;
```

Representations to distinguish:

- `P1M`: one calendar month.
- `P2D`: two calendar days.
- `PT24H`: twenty-four elapsed hours.
- `PT90M`: ninety minutes.

In Java, `java.time.Duration` represents an amount of time in seconds and nanoseconds; it fits elapsed time spans. `java.time.Period` represents calendar years, months, and days. Do not assume `Duration.ofDays(1)` always means the same as one calendar day when added to an instant in a region with time zone rules.

At the Neo4j Java Driver layer, `org.neo4j.driver.types.IsoDuration` represents Neo4j's full duration components. If an entity needs to use `java.time.Duration`, `Period`, or a custom domain type, check the converters provided by your SDN/driver version; if you need to preserve all of months, days, seconds, and nanoseconds, configure explicit conversion to `IsoDuration` rather than losing components.

## 9. Time Zones and Daylight Saving Time (DST)

A `LocalDateTime` such as `2026-11-26T09:30` cannot identify an absolute instant without a time zone. When handling appointments, event schedules, or deadlines tied to a location, store enough information to resolve the exact instant.

Time zones are identified by IANA names such as `Asia/Ho_Chi_Minh`, `Europe/Paris`, or `America/New_York`. Some regions change offsets seasonally or by administrative decision. A fixed offset such as `+07:00` only describes the difference at a point in time and does not carry rules for changes over dates.

When converting local time to `ZonedDateTime`, you may encounter non-existent times or ambiguous/repeated times during DST transitions. For example, when clocks spring forward from 01:59 to 03:00, certain local times do not exist; when clocks fall back, an hour can occur twice. The application should define a policy for handling these cases instead of letting input data be interpreted unexpectedly.

For systems scheduling future appointments in local time, keep the ZoneId alongside the appointment. For logs or timestamps of past events, store an absolute instant and typically normalize to UTC for comparison, sorting, and synchronization across systems.

## 10. Indexes and Optimizing Temporal Queries

If the application frequently searches events by start time, you can create an index on the temporal property:

```cypher
CREATE INDEX event_starts_at IF NOT EXISTS
FOR (e:Event)
ON (e.startsAt);
```

Then use a range predicate on the same property:

```cypher
MATCH (e:Event)
WHERE e.startsAt >= $from AND e.startsAt < $until
RETURN e
ORDER BY e.startsAt;
```

An index is only beneficial when it matches actual query patterns and data. Use `EXPLAIN` or `PROFILE` to inspect the execution plan and confirm Neo4j can leverage the index. Avoid wrapping the property in conversion functions inside predicates unless necessary, as expressions can reduce index usability.

Storing temporal values as ISO 8601 strings can be convenient for text integration, but it does not fully replace native temporal types. Strings do not provide type semantics for date/time operations, and string sorting can be wrong if formats or offsets are not uniformly normalized.

## 11. Common Mistakes

| Mistake | Consequence | Solution |
|---|---|---|
| Using `LocalDateTime` for events needing an absolute instant | Unknown which time zone the event occurred in | Use `OffsetDateTime` or `ZonedDateTime` |
| Storing opening hours as `ZonedDateTime` when no date is needed | Model carries redundant and confusing information | Use `LocalTime` or `OffsetTime` as required |
| Treating `+07:00` as a geographic time zone name | Loses historical rules and seasonal changes | Use an IANA ZoneId when regional rules are needed |
| Using `Duration` for a calendar month | A month does not have a fixed length | Use `Period` or Neo4j `DURATION` with calendar components |
| Storing all dates and times as strings | Difficult to compare and compute with temporal semantics | Use native temporal types |
| Querying two bounds with different time zones without aligning semantics | Search range may shift relative to the intended local day | Convert both bounds to the same time convention before querying |
| Assuming `Instant` is always auto-mapped in every version | May encounter conversion errors when saving or reading | Check version support and configure explicit converters if needed |

## 12. Temporal Selection and Testing Workflow

1. Identify whether the data is a calendar date, time of day, local date-time, absolute instant, or duration.
2. Choose the appropriate Java type: `LocalDate`, `LocalTime`, `OffsetTime`, `LocalDateTime`, `OffsetDateTime`, `ZonedDateTime`, or an appropriate duration type.
3. Determine whether ZoneId must be retained or only an offset is needed; standardize UTC normalization for past event data.
4. Check conversion behavior of your SDN and Neo4j Java Driver version, especially for `Instant`, `Duration`, `Period`, and custom domain types.
5. Save a test entity and read it back, verifying that types and values are not converted to strings or losing time zone information.
6. Test range queries at boundaries, including instants equal to the lower and upper bounds.
7. Test DST scenarios if the application handles schedules in regions observing daylight saving time.
8. Use `EXPLAIN` or `PROFILE` to verify the temporal index matches real queries.

## 13. Self-Check

1. When should you use `LocalDate` instead of `LocalDateTime`?
2. Why is `LocalDateTime` insufficient to determine an absolute instant?
3. What is the difference between `OffsetDateTime` and `ZonedDateTime`?
4. Why is the `+07:00` offset not equivalent to the `Asia/Ho_Chi_Minh` ZoneId?
5. How does `java.time.Duration` differ from a calendar duration such as `P1M`?
6. When should you use the Neo4j Java Driver's `IsoDuration` type or a custom converter?
7. Why should range conditions use an exclusive upper bound when querying events by day?

Choosing the right temporal type keeps data in Neo4j true to its meaning: dates remain dates, times remain times, timezone-aware instants denote exact points on the timeline, and durations preserve span semantics. This forms the foundation for accurate entity mapping, range queries, and synchronizing time data across services.
