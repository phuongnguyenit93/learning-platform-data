# Mapping Java Temporal Types and Storage Differences

In MYBATIS, the application proactively writes SQL and configures how parameters and results map to Java objects. With date and time values, choosing a TypeHandler that can convert data is not enough: the application must also determine whether the value represents a calendar date, a local time, or an absolute instant.

A `LocalDateTime` has no time zone, an `Instant` stores no zone name, and a column named `TIMESTAMP` does not carry the same meaning across every DBMS. Mixing these concepts can let data read back successfully yet be shifted by hours, lose its offset, or change meaning when the deployment environment changes configuration.

This lesson belongs to the **TypeHandler** chapter and focuses on the contract between Java types, JDBC drivers, and storage types. The content also connects Mappers, `resultMap`, time-range queries, and testing in Java or Spring Boot applications.

## 1. Objectives

After this lesson, you will be able to:

- Choose Java types based on the business temporal meaning.
- Distinguish calendar dates, local times, offsets, zone IDs, and absolute instants.
- Reconcile JDBC types with actual DBMS column types.
- Write Mappers that keep the difference between timestamps with and without time zone information clear.
- Verify precision, null handling, and write–read-back data.
- Build queries for a business day using an inclusive-start / exclusive-end range.

## 2. First Identify the Meaning of the Value

The following requirements are not the same kind of data:

| Requirement | Meaning to Preserve |
| --- | --- |
| Date of birth | A calendar date, not an instant at midnight |
| Opening hour 08:30 | Local time of day, in the store's context |
| Appointment 09:00 in a region | Local date–time paired with appropriate zone rules |
| When a transaction occurred | A specific point on the timeline |
| User-submitted timestamp with +07:00 | Instant and possibly the original offset if preserving the marker is needed |

Do not pick one type for all of them just because it has "date" or "timestamp" in its name. You must know which information is required to survive across the database boundary.

## 3. java.time Types and the Information They Carry

| Java Type | What Information Does It Contain? | What Does It Not Contain by Itself? |
| --- | --- | --- |
| `LocalDate` | Year, month, day | Hour, offset, zone id |
| `LocalTime` | Time of day and fractional seconds | Date, offset, zone id |
| `LocalDateTime` | Local date and time | Offset, zone id, a unique instant |
| `Instant` | A point on the timeline | Zone name or original local time |
| `OffsetTime` | Time of day with offset | Date and zone name |
| `OffsetDateTime` | Date–time with offset, determines an instant | Zone name with transition rules |
| `ZonedDateTime` | Date–time, zone id, and offset resolved per zone rules | An automatic SQL storage contract preserving every component |

### 3.1. Same instant can have different local representations

```java
java.time.OffsetDateTime local = java.time.OffsetDateTime.parse(
    "2026-01-15T09:30:00+07:00"
);

java.time.Instant instant = local.toInstant();
```

The corresponding instant is:

```text
2026-01-15T02:30:00Z
```

Two representations have different local hours yet represent the same point in time. If the column only keeps the instant, reading back with another offset can still satisfy the contract.

If the requirement is to preserve the exact offset the user submitted, checking only for the same instant is insufficient.

### 3.2. Offset is not zone id

`+07:00` is an offset at a given time value. `Asia/Ho_Chi_Minh` is a zone identifier with a set of rules over time.

Storing only an offset does not automatically preserve a region's rules for future appointments or historical data. If business logic needs the zone name, give it an explicit place to be stored and used.

## 4. JDBC Type Groups to Reconcile

Common conceptual pairings:

| Java per Contract | JDBC Group to Consider | Storage Type to Inspect |
| --- | --- | --- |
| `LocalDate` | `DATE` | Column genuinely meaning calendar date |
| `LocalTime` | `TIME` | Time without offset, precision |
| `LocalDateTime` | `TIMESTAMP` | Timestamp without offset per DB contract |
| `OffsetTime` | `TIME_WITH_TIMEZONE` when supported | Corresponding driver and DB semantics |
| `OffsetDateTime` | `TIMESTAMP_WITH_TIMEZONE` when supported | Column with specific instant/offset semantics |
| `Instant` | Depends on chosen strategy and handler | Column storing instant, timestamp by convention, or another representation |
| `ZonedDateTime` | Needs explicit strategy | Store zone id separately or only keep instant? |

JDBC has standard type names, but `setObject`/`getObject` support for date/time classes still depends on the driver and how MyBatis/TypeHandler uses them.

MyBatis supports common Java temporal types through their corresponding handlers. Even so, vendor temporal column types do not automatically share the same contract or retain every piece of information Java carries.

`jdbcType` in a Mapper is metadata for JDBC access. It does not alter DDL, add a missing time zone, or turn a non-offset column into one preserving zone id.

## 5. Physical Type Names Are Not Enough to Infer Meaning

Differences to remember across environments:

| DBMS / Type | Point to Reconcile |
| --- | --- |
| PostgreSQL `timestamp without time zone` | Represents date–time with no time zone information |
| PostgreSQL `timestamp with time zone` | Stores an instant; does not preserve zone name or input offset as separate original data |
| MySQL `DATETIME` and `TIMESTAMP` | Differ in storage/conversion semantics by time zone configuration and type range limits |
| Oracle `DATE` | Includes a time component, not just a calendar date as the name `DATE` might casually suggest |
| SQL Server `timestamp` | Is a rowversion-related type, not a date/time column |

This table highlights why you must read the actual schema and DBMS behavior. When switching databases, do not simply swap `JdbcType` names until queries stop throwing exceptions.

With PostgreSQL, an input `OffsetDateTime` with `+07:00` may be read back at a different offset via the driver while preserving the same instant. If the application needs the original offset or zone id, design additional data storage accordingly.

## 6. Complete Example with Three Different Meanings

### 6.1. PostgreSQL Schema

```sql
CREATE TABLE temporal_record (
    id BIGINT PRIMARY KEY,
    business_date DATE NOT NULL,
    local_start TIMESTAMP(6) WITHOUT TIME ZONE NOT NULL,
    occurred_at TIMESTAMP(6) WITH TIME ZONE NOT NULL,
    zone_id VARCHAR(64)
);
```

Example contract:

```text
business_date: chosen calendar business date.
local_start:   local date–time needing its date/time fields preserved as-is.
occurred_at:   time when it occurred, needing its instant preserved.
zone_id:       zone name if the business process needs to store it separately.
```

These columns illustrate three contracts; not every table must store all three forms at once. If they represent the same event in multiple forms, the application needs consistency rules across the columns to avoid conflicting sources of truth.

### 6.2. JavaBean at the data access layer

```java
package com.example.time;

import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.OffsetDateTime;

public class TemporalRecord {
    private Long id;
    private LocalDate businessDate;
    private LocalDateTime localStart;
    private OffsetDateTime occurredAt;
    private String zoneId;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }

    public LocalDate getBusinessDate() { return businessDate; }
    public void setBusinessDate(LocalDate businessDate) {
        this.businessDate = businessDate;
    }

    public LocalDateTime getLocalStart() { return localStart; }
    public void setLocalStart(LocalDateTime localStart) {
        this.localStart = localStart;
    }

    public OffsetDateTime getOccurredAt() { return occurredAt; }
    public void setOccurredAt(OffsetDateTime occurredAt) {
        this.occurredAt = occurredAt;
    }

    public String getZoneId() { return zoneId; }
    public void setZoneId(String zoneId) { this.zoneId = zoneId; }
}
```

This class uses `OffsetDateTime` at the JDBC boundary for the PostgreSQL time-zone-aware column. If the business model only needs `Instant`, it can explicitly convert with `getOccurredAt().toInstant()` at the appropriate boundary, or choose a direct handler/type with the matching contract.

Do not force every layer of the system to use the same type just because the data access layer chooses a representation suited to the driver.

### 6.3. Mapper interface

```java
package com.example.time;

import org.apache.ibatis.annotations.Param;

public interface TemporalMapper {
    int insert(TemporalRecord record);

    TemporalRecord findById(@Param("id") Long id);
}
```

### 6.4. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.time.TemporalMapper">

    <resultMap id="temporalRecordMap"
               type="com.example.time.TemporalRecord"
               autoMapping="false">
        <id property="id" column="id" />
        <result property="businessDate"
                column="business_date"
                javaType="java.time.LocalDate"
                jdbcType="DATE" />
        <result property="localStart"
                column="local_start"
                javaType="java.time.LocalDateTime"
                jdbcType="TIMESTAMP" />
        <result property="occurredAt"
                column="occurred_at"
                javaType="java.time.OffsetDateTime"
                jdbcType="TIMESTAMP_WITH_TIMEZONE" />
        <result property="zoneId" column="zone_id" />
    </resultMap>

    <insert id="insert">
        INSERT INTO temporal_record (
            id,
            business_date,
            local_start,
            occurred_at,
            zone_id
        )
        VALUES (
            #{id,jdbcType=BIGINT},
            #{businessDate,jdbcType=DATE},
            #{localStart,jdbcType=TIMESTAMP},
            #{occurredAt,jdbcType=TIMESTAMP_WITH_TIMEZONE},
            #{zoneId,jdbcType=VARCHAR}
        )
    </insert>

    <select id="findById" resultMap="temporalRecordMap">
        SELECT
            id,
            business_date,
            local_start,
            occurred_at,
            zone_id
        FROM temporal_record
        WHERE id = #{id,jdbcType=BIGINT}
    </select>

</mapper>
```

The example requires a PostgreSQL driver that supports the corresponding type access methods and a MyBatis configuration with suitable handlers. Picking `TIMESTAMP_WITH_TIMEZONE` in XML does not replace that requirement.

IDs are supplied by the caller; the lesson does not configure generated keys. `NOT NULL` properties must be checked by the calling layer before writing.

## 7. Verifying Exactly What Must Be Preserved

Prepare a value with a non-UTC offset:

```java
TemporalRecord input = new TemporalRecord();
input.setId(10L);
input.setBusinessDate(java.time.LocalDate.of(2026, 1, 15));
input.setLocalStart(
    java.time.LocalDateTime.of(2026, 1, 15, 9, 30, 0, 123456000)
);
input.setOccurredAt(
    java.time.OffsetDateTime.parse("2026-01-15T09:30:00.123456+07:00")
);
input.setZoneId("Asia/Ho_Chi_Minh");
```

After a successful write, read it back through the real Mapper in an appropriate session/transaction lifecycle:

```java
TemporalRecord actual = mapper.findById(input.getId());

assertNotNull(actual);
assertEquals(input.getBusinessDate(), actual.getBusinessDate());
assertEquals(input.getLocalStart(), actual.getLocalStart());
assertEquals(
    input.getOccurredAt().toInstant(),
    actual.getOccurredAt().toInstant()
);
assertEquals("Asia/Ho_Chi_Minh", actual.getZoneId());
```

Assertions come from the test framework, assuming schema/fixtures are prepared. To confirm an actual JDBC read step took place, avoid merely inspecting the `input` object or an unintentionally cached result in the test case.

Each check has its own meaning:

- Business date preserves the exact date.
- Local date–time preserves local fields at the supported precision.
- Occurred time preserves the exact instant, without necessarily preserving the original offset in the chosen storage layer.
- Zone id is preserved because there is a dedicated column, not because `timestamptz` remembers it.

If the contract requires the original offset, store and verify that offset separately. Zone id does not necessarily replace the exact offset marker supplied by an external source.

## 8. Precision: Java and DB Columns Can Hold Different Digit Counts

Java supports fractional seconds down to nanoseconds. The sample column `TIMESTAMP(6)` declares only six fractional digits, so the test value `123456000` nanoseconds fits this precision.

If writing a value with finer fractional digits:

```text
09:30:00.123456789
```

the system must decide whether to accept rounding, normalize, reject, or use a column with different capability. Actual behavior depends on the database/driver and may not simply be naive truncation.

Do not use an overly wide tolerance window in all assertions just to make tests pass. That can hide an error of an entire second or a wrong time zone. Pick the contract precision, normalize intentionally, and assert the exact preserved part.

For time comparisons at query boundaries, rounding can also push a value across another boundary. Tests should include data right near boundaries at actual precision.

## 9. Time Zones Can Participate at Multiple Layers

There are distinct configuration layers:

```text
Business model and chosen ZoneId
    → Java conversion
    → TypeHandler / JDBC calls
    → driver and connection
    → DB session time zone if column/expression uses it
    → how results are returned and displayed
```

Not every access path uses all of the layers above. Identify the column type and how the driver/handler performs the conversion.

A timezone setting for JSON does not automatically change column types or the JDBC contract. Likewise, changing the JVM's default timezone does not retroactively fix legacy data written under a wrong assumption.

Prefer specifying `ZoneId` explicitly when business logic converts from local time to instant:

```java
java.time.ZoneId zone = java.time.ZoneId.of("Asia/Ho_Chi_Minh");
java.time.Instant instant = localStart.atZone(zone).toInstant();
```

`localStart` here is a `LocalDateTime` already confirmed to belong to that region. Do not pick the host machine's zone merely because it is easily accessible if business logic actually uses the customer's or location's zone.

## 10. Appointments and Potentially Ambiguous Local Times

In regions with time-rule transitions, a `LocalDateTime` can be in one of three states:

| State | Meaning |
| --- | --- |
| Has one valid offset | Unambiguously resolved per zone rules at that point |
| Has no valid offset | Falls inside a skipped hour gap |
| Has two valid offsets | A local hour occurs twice |

You can inspect:

```java
java.util.List<java.time.ZoneOffset> validOffsets =
    zone.getRules().getValidOffsets(localStart);
```

The application needs a policy for zero or two valid offsets: reject, require disambiguation, or adjust by business rules. Do not assume an `atZone` call with default behavior is always the right business decision for appointments.

When storing a recurring schedule "09:00 in a region", a fixed offset may be insufficient to generate future occurrences. Conversely, an event that already happened usually needs a stable instant rather than re-deriving it from local time and zone rules that may later be updated.

Storage design should reflect whether it is a local schedule yet to be resolved or a point in time already determined.

## 11. Querying "Within One Day" Using Explicit Ranges

The requirement "events on the 15th in the store's zone" is not necessarily equivalent to a UTC day.

Build both boundaries from the business date and zone:

```java
java.time.LocalDate day = java.time.LocalDate.of(2026, 1, 15);
java.time.ZoneId zone = java.time.ZoneId.of("Asia/Ho_Chi_Minh");

java.time.OffsetDateTime fromInclusive =
    day.atStartOfDay(zone).toOffsetDateTime();

java.time.OffsetDateTime toExclusive =
    day.plusDays(1).atStartOfDay(zone).toOffsetDateTime();
```

In regions with time changes, a calendar day does not always equal exactly 24 hours on the timeline. Computing the start of the next day in that zone usually captures the meaning more accurately than merely adding 24 hours to the day's starting instant.

An extended Mapper method:

```java
java.util.List<TemporalRecord> findOccurredInRange(
    @org.apache.ibatis.annotations.Param("fromInclusive")
    java.time.OffsetDateTime fromInclusive,

    @org.apache.ibatis.annotations.Param("toExclusive")
    java.time.OffsetDateTime toExclusive
);
```

Corresponding statement, reusing the example's `resultMap`:

```xml
<select id="findOccurredInRange" resultMap="temporalRecordMap">
    SELECT
        id,
        business_date,
        local_start,
        occurred_at,
        zone_id
    FROM temporal_record
    WHERE occurred_at &gt;= #{fromInclusive,jdbcType=TIMESTAMP_WITH_TIMEZONE}
      AND occurred_at &lt; #{toExclusive,jdbcType=TIMESTAMP_WITH_TIMEZONE}
    ORDER BY occurred_at, id
</select>
```

Inclusive start and exclusive end prevent adjacent ranges from both matching a value right on the boundary. Avoid manually building "end of day 23:59:59.999..." because precision may differ between Java and the DB.

If querying a `DATE` column containing an already resolved business date, comparing `LocalDate` directly against that column can be a simpler contract. Choose according to the column's meaning rather than applying instant ranges to every temporal type.

## 12. Legacy Types, Epochs, and Strings Do Not Eliminate the Need for a Contract

### 12.1. Legacy date/time classes

`java.util.Date` represents epoch-based time to millisecond precision, without storing a separate zone id for the event. `java.sql.Date`, `Time`, and `Timestamp` are legacy JDBC types with distinct roles; `Timestamp` also carries fractional second handling.

Do not rely on class names or inheritance hierarchies to treat all of them as having the same business contract. When migrating to `java.time`, confirm what information was actually present and what was never recorded, rather than only swapping field types.

### 12.2. BIGINT epoch

Storing an epoch in `BIGINT` requires declaring the unit:

```text
epoch second
epoch millisecond
another representation per custom contract
```

Reading the same number with the wrong unit produces vastly incorrect times. Converting `Instant` to milliseconds can also discard sub-millisecond parts.

Names such as `occurred_at_epoch_ms` express the unit better than overly generic names, though value range and conversion logic must still be verified.

### 12.3. ISO strings

Strings can hold a complete representation given clear formatting and validation. However, they do not natively provide DB temporal type behavior, and sorting strings with differing offsets/formats is not automatically equivalent to sorting by instant.

If choosing strings for a specific requirement, define format, offset/zone, precision, nullability, and comparison rules. Do not convert every temporal column to `String` merely to avoid an unexplained TypeHandler error.

## 13. Null and Time-Generation Sources

### 13.1. Null carries its own meaning

A nullable `completed_at` column can represent not yet completed. Do not substitute epoch, current time, or a sentinel date just to avoid null.

When writing null, declaring the right `JdbcType` on the placeholder may be required by the driver:

```xml
#{completedAt,jdbcType=TIMESTAMP_WITH_TIMEZONE}
```

The example assumes the corresponding column and Java type are supported. Choosing the null type does not change business meaning or schema constraints.

### 13.2. Java now and DB time are not the same measurement

`Instant.now()`, a `DEFAULT` column, and a DB-side time expression may use different clock sources and evaluation instants. Some expressions also have transaction- or statement-scoped semantics depending on the DBMS.

Do not write on the DB and then check against a new `now` call expecting exact equality. If time is supplied by the application, keep the input value to compare at the supported precision. If the DB generates the value, verify according to the source's contract and an expected range.

Injecting a `Clock` helps control time in the Java layer during tests, but does not automatically control the database's clock.

## 14. Date/Time Test Matrix

These are integration testing guidelines for the application, not a guarantee that all DBs support the exact same mappings.

| Case | What to Confirm |
| --- | --- |
| Normal `LocalDate`, month end, leap year | Preserves exact calendar date |
| `LocalDateTime` without fractional part | Does not introduce uncontracted zone conversion |
| Fractional part matching precision | Preserves the declared value |
| Fractional part exceeding precision | Clear normalization/rounding/rejection policy |
| Non-UTC `OffsetDateTime` | Same instant on read-back if that is the column contract |
| Original offset or zone id required | That data is actually stored and checked separately |
| Null on optional column | Preserves the unset time state |
| Range query | Includes start boundary, excludes end boundary |
| Day in region with time change | Both boundaries reflect the exact business day |
| Different environment time zone | Behavior conforms to contract without hidden host dependency |
| Different driver/DB | Type conversion and precision confirmed separately |

Timezone-related tests must control the relevant configuration layers. Do not mutate the JVM-wide timezone across parallel tests without isolation, since it is shared state that can interfere with other cases.

Mocking a Mapper does not confirm JDBC behavior or storage types. At least some test cases must run through a DBMS/driver compatible with the deployment environment.

## 15. Diagnosis Workflow When Read-Back Dates/Times Differ from Expectations

1. Write down the requirement: preserve local fields, instant, original offset, or zone id.
2. Check the actual Java type, including fractional seconds.
3. Inspect the actual column DDL and precision, not just the Java property name.
4. Check the TypeHandler, `JdbcType`, and driver calls used.
5. Identify where zone/offset conversions occur, including Java, DB session, and display layers.
6. Compare the right quantity: local equality vs. same instant.
7. Try a fixed value with a non-UTC offset and clear fractional digits.
8. Check whether queries, `CAST`, or temporal functions alter meaning/type.

Common signs:

| Symptom | What to Inspect |
| --- | --- |
| Hour changed yet instant is identical | Offset/zone representation may have shifted per contract |
| `LocalDate` off by one day | Passed through instant/zone conversion beyond calendar-date meaning |
| Original offset lost | Storage type only keeps instant or handler does not preserve offset |
| Zone id lost | No separate zone-storage strategy in place |
| Fractional seconds differ | Column/driver precision and rounding rule |
| Fails only on another machine | Undeclared dependency on default timezone |
| Missing end-of-day rows | Query boundaries constructed with wrong precision or zone |
| SQL receives incompatible type | Driver/handler/column do not share the same contract |

Do not add or subtract a fixed number of hours until the result looks right. That easily breaks other values and leaves unexplained where the conversion actually happened.

## 16. Practice Exercises

### Exercise 1: choose the right types

Design Java types and columns for birth date, opening hours, zoned appointment, and payment timestamp. Indicate which data must be stored separately if zone id or original offset is required.

### Exercise 2: verify same instant

Write an `OffsetDateTime` with `+07:00` into a PostgreSQL `timestamp with time zone` column. Read it back and distinguish a same-instant check from checking preservation of the input offset.

### Exercise 3: precision

With a `TIMESTAMP(6)` column, prepare one value with six fractional digits and one with nine digits. Define application policy and expectations instead of automatically demanding identical round-trips for both.

### Exercise 4: day in a zone

From a `LocalDate` and `ZoneId`, build the interval `[start of day, start of next day)`. Write the MyBatis query and test data right at both boundaries to verify inclusion/exclusion.

### Exercise 5: legacy data with unclear convention

A non-offset column stores local datetimes, yet no one knows which zone was used when writing them. Identify what evidence to look for before migration and explain why a unique instant cannot be deduced solely from those date/time fields.

## 17. Key Takeaways

Accurate date/time mapping starts from the meaning to preserve: calendar date, local time, instant, offset, or zone id. Java types, JDBC, and DB columns must all satisfy that contract, including precision and nullability.

Assert the right quantity after write–read-back and use business-zone intervals when querying. A TypeHandler capable of converting values is a necessary condition; consistency in temporal meaning determines whether the data is genuinely preserved.
