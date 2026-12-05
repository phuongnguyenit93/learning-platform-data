# String or Numeric Date-Times and Legacy System Compatibility

Spring Data Neo4j (SDN) applications often need to read graphs created by multiple software versions. A legacy system might store timestamps as ISO-8601 strings, custom-formatted date-time strings, epoch milliseconds, or epoch seconds. The new application, on the other hand, wants to work with Instant, ZonedDateTime, LocalDate, or Neo4j's native temporal types.

To convert safely, you must first determine the meaning of the legacy data: whether it is a calendar date, a local time, or an absolute point in time; whether the string includes an offset; and whether an integer represents seconds or milliseconds. Then choose an appropriate converter, implement backward-compatible reading, and gradually migrate data to the standard format.

## 1. Why Is Legacy Date-Time Data Difficult to Keep Compatible?

Two values that look similar to dates and times can represent completely different meanings:

| Legacy Value | Storage Type | Meaning to Determine |
|---|---|---|
| 2025-03-15T09:30:00Z | ISO-8601 string with Z | UTC instant |
| 2025-03-15T16:30:00+07:00 | ISO-8601 string with offset | Same instant as the UTC example above |
| 2025-03-15T16:30:00 | String without offset | Local time; source timezone must be known |
| 15/03/2025 16:30:00 | Custom-formatted string | Pattern and timezone must be known |
| 1742031000000 | Epoch milliseconds number | Number of milliseconds since the Unix epoch |
| 1742031000 | Epoch seconds number | Number of seconds since the Unix epoch |
| 2025-03-15 | Date string | Calendar date, not an instant |

If all of the values above are treated as the same String or Long type, the application may read the wrong instant, shift timezones, or be off by a factor of one thousand. A common mistake is passing epoch seconds into a converter expecting epoch milliseconds. The numeric value is still valid, but the resulting point in time lands far off on the timeline.

A legacy system may also store the same property using different types across the graph: some nodes have strings, other nodes have integers, and newer nodes have native temporal values. In that case, you need a controlled compatibility strategy instead of assuming all data has already been normalized.

## 2. Choosing a Java Type Based on Temporal Semantics

Before writing a converter, select the Java type that accurately expresses the business semantics:

| Java Type | Meaning | Usage Examples |
|---|---|---|
| LocalDate | Calendar date, without time or timezone | Birth date, release date |
| LocalTime | Time of day, without date or timezone | Opening hours |
| LocalDateTime | Local date and time, without timezone | Scheduled appointment time at a location |
| OffsetDateTime | Date and time with a UTC offset | Timestamp with an offset such as +07:00 |
| ZonedDateTime | Date and time tied to a timezone or offset | Schedules needing to preserve the Asia/Ho_Chi_Minh region |
| Instant | An absolute point on the UTC timeline | createdAt, updatedAt, event timestamp |
| java.util.Date | An instant with millisecond precision | Compatibility with legacy Java APIs |

Do not convert a calendar date string like 2025-03-15 into an Instant if the business logic only needs a date. Conversely, do not use LocalDateTime for a global instant if the system needs accurate comparisons across multiple timezones.

Example:

```java
public class Event {

    private LocalDate businessDate;

    private LocalDateTime scheduledAtLocal;

    private Instant occurredAt;

    private ZonedDateTime venueTime;
}
```

occurredAt fits an event that happened at a specific point in time. scheduledAtLocal only makes sense when combined with the timezone rules of the venue or user. If you need to preserve both the instant and the timezone region name, use ZonedDateTime or store the timezone region as a separate property.

## 3. Preferring Neo4j Native Temporal Types

Neo4j supports temporal types such as DATE, LOCAL TIME, TIME, LOCAL DATETIME, and ZONED DATETIME. SDN maps common Java temporal types to the corresponding Cypher types:

| Java Type | Commonly Used Neo4j Temporal Type |
|---|---|
| LocalDate | DATE |
| LocalTime | LOCAL TIME |
| OffsetTime | TIME |
| LocalDateTime | LOCAL DATETIME |
| ZonedDateTime | ZONED DATETIME |
| Instant, OffsetDateTime | Converted by SDN to the appropriate DATETIME type |

In current default mappings, java.util.Date is stored as an ISO-8601 string in UTC; @DateLong changes storage to epoch milliseconds, while @DateString lets you declare an explicit string pattern. Check the conversion table for the exact SDN version in your project, as default rules and compatibility annotations can differ across versions.

Native types have the advantage that Neo4j understands temporal semantics. The application can compare, sort, filter ranges, and extract date/time components without parsing strings in every query.

Example of a new entity:

```java
@Node("Event")
public class Event {

    @Id
    private String id;

    private Instant occurredAt;

    private LocalDate businessDate;
}
```

With Instant, the application can write and read an absolute instant. With LocalDate, the database stores a calendar date without interpreting it as midnight in an arbitrary timezone.

Do not continue storing dates and times as strings just because a legacy system did so. Strings may still be required for a specific compatibility contract, but native temporal types are usually the better choice for new data that needs temporal querying.

## 4. Built-In Support for Strings and Epochs in SDN

SDN has compatibility annotations for legacy date-time storage formats:

- @DateString: stores java.util.Date or Instant as a string following a pattern. The default pattern is ISO-8601 with an offset; format and zoneId can be configured.
- @DateLong: stores java.util.Date or Instant as an epoch milliseconds number.

Example using an ISO-8601 string:

```java
@Node("LegacyEvent")
public class LegacyEvent {

    @Id
    private String id;

    @DateString
    private Instant occurredAt;
}
```

Example using a legacy system's custom format:

```java
@Node("ImportedEvent")
public class ImportedEvent {

    @Id
    private String id;

    @DateString(
            format = "dd/MM/yyyy HH:mm:ss",
            zoneId = "Asia/Ho_Chi_Minh")
    private Instant importedAt;
}
```

Example using epoch milliseconds:

```java
@Node("LegacyEvent")
public class LegacyEvent {

    @Id
    private String id;

    @DateLong
    private Instant occurredAt;
}
```

@DateLong represents milliseconds, not seconds. If the legacy source stores epoch seconds, do not attach @DateLong and expect SDN to automatically multiply by a thousand. You need a custom converter or must convert the data to milliseconds before using the annotation.

These annotations are useful when a property has a consistent legacy format. If the same property contains a mix of ISO strings, custom-formatted strings, seconds, milliseconds, and native temporal values, use a custom converter with explicit reading logic or normalize the data first.

## 5. Distinguishing Epoch Seconds and Epoch Milliseconds

The Unix epoch measures time from 1970-01-01T00:00:00Z. Two common units are:

- Epoch seconds: number of seconds since the epoch.
- Epoch milliseconds: number of milliseconds since the epoch.

Example:

```java
Instant fromSeconds = Instant.ofEpochSecond(1_742_031_000L);

Instant fromMilliseconds = Instant.ofEpochMilli(1_742_031_000_000L);
```

You cannot replace ofEpochSecond with ofEpochMilli and still get the same instant. Millisecond values typically have about three more digits than second values, but you should never guess the unit solely from digit length. Data prior to 1970 can be negative; test data or timestamps in other ranges can break heuristic guessing.

Obtain the contract from the source system or migration documentation. If the unit is unknown, preserve the raw value, flag the record for investigation, and do not convert it blindly.

For epoch seconds:

```java
Instant instant = Instant.ofEpochSecond(epochSeconds);
```

For epoch milliseconds:

```java
Instant instant = Instant.ofEpochMilli(epochMillis);
```

If using @DateLong, the property must hold milliseconds according to the annotation's contract. If the legacy system stores seconds, you can use Instant.ofEpochSecond(...) inside a converter to convert the unit properly and then write a native temporal value.

## 6. Per-Property Converter Using @ConvertWith

When a specific field has a special legacy format, @ConvertWith allows specifying a Neo4jPersistentPropertyConverter for that exact property. This avoids changing conversion behavior for all Instant fields in the application.

Suppose createdAt from a legacy system could be:

- An ISO-8601 string with an offset.
- A local string in the format dd/MM/yyyy HH:mm:ss, known to be in the Asia/Ho_Chi_Minh timezone.
- An epoch milliseconds number.
- A Neo4j native ZONED DATETIME after data has been normalized.

A converter can read the legacy formats and write the new standard format:

```java
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;

import org.neo4j.driver.Value;
import org.neo4j.driver.Values;
import org.springframework.data.neo4j.core.convert.Neo4jPersistentPropertyConverter;

public final class LegacyInstantConverter
        implements Neo4jPersistentPropertyConverter<Instant> {

    private static final ZoneId LEGACY_ZONE =
            ZoneId.of("Asia/Ho_Chi_Minh");

    private static final DateTimeFormatter LEGACY_FORMAT =
            DateTimeFormatter.ofPattern("dd/MM/yyyy HH:mm:ss");

    @Override
    public Value write(Instant source) {
        if (source == null) {
            return Values.NULL;
        }

        return Values.value(source.atZone(ZoneOffset.UTC));
    }

    @Override
    public Instant read(Value source) {
        if (source == null || source.isNull()) {
            return null;
        }

        Object raw = source.asObject();

        if (raw instanceof String text) {
            try {
                return Instant.parse(text);
            } catch (DateTimeParseException ignored) {
                LocalDateTime local =
                        LocalDateTime.parse(text, LEGACY_FORMAT);
                return local.atZone(LEGACY_ZONE).toInstant();
            }
        }

        if (raw instanceof Number epochMillis) {
            // Only valid when the data contract confirms the unit is milliseconds.
            return Instant.ofEpochMilli(epochMillis.longValue());
        }

        if (raw instanceof ZonedDateTime zonedDateTime) {
            return zonedDateTime.toInstant();
        }

        if (raw instanceof OffsetDateTime offsetDateTime) {
            return offsetDateTime.toInstant();
        }

        throw new IllegalArgumentException(
                "Unsupported legacy timestamp value: " + raw.getClass());
    }
}
```

Attach the converter to the property:

```java
@Node("Event")
public class Event {

    @Id
    private String id;

    @ConvertWith(converter = LegacyInstantConverter.class)
    private Instant createdAt;
}
```

In this example, the converter reads multiple legacy data formats but always writes ZONED DATETIME in UTC. Once an entity is saved back, that property has transitioned to the standard format. Values.NULL is used when writing null values; when reading, the converter checks Value.isNull() before casting.

The example above assumes all numeric values are epoch milliseconds. If the legacy source uses seconds, replace the numeric branch with Instant.ofEpochSecond(...) or create a dedicated converter for that source. If the same property mixes both seconds and milliseconds without metadata identifying the unit, you cannot distinguish them reliably from the INTEGER type alone.

This converter illustrates data with a known contract. When a local string lacks an offset, LEGACY_ZONE must be the actual timezone of the source system. Do not use the application host machine's default timezone for implicit parsing.

## 7. Global Converter with Neo4jConversions

If every attribute of a Java type needs the same conversion rule, you can register a global converter via a Neo4jConversions bean. A custom GenericConverter can declare conversion pairs between the domain type and org.neo4j.driver.Value.

Configuration example:

```java
@Configuration
public class Neo4jConversionConfiguration {

    @Bean
    Neo4jConversions neo4jConversions() {
        Set<GenericConverter> converters =
                Set.of(new DomainTimestampConverter());
        return new Neo4jConversions(converters);
    }
}
```

DomainTimestampConverter is an application-implemented converter. For entity properties, a global converter needs to support both Java to Driver Value and Value to Java. If it is only used to bind parameters for certain custom queries, only the write direction required by the queries may be needed.

Be cautious when registering global converters for String, Long, Date, or Instant: it can affect many unrelated properties. For a specific legacy field, @ConvertWith is usually safer and easier to understand. Do not register a global converter just to fix a single timestamp column on one node type.

## 8. Handling Timezones and Offset-Less Data

A string with an offset like 2025-03-15T16:30:00+07:00 already pinpoints an instant. A string without an offset like 2025-03-15T16:30:00 only indicates wall-clock local time. To convert it to an Instant, you must know the source timezone.

For example, the same local time in two different timezones produces two different UTC instants:

```java
LocalDateTime local =
        LocalDateTime.of(2025, 3, 15, 16, 30);

Instant vietnamTime = local
        .atZone(ZoneId.of("Asia/Ho_Chi_Minh"))
        .toInstant();

Instant utcTime = local
        .atZone(ZoneOffset.UTC)
        .toInstant();
```

You cannot recover a timezone region name such as Asia/Ho_Chi_Minh from a string containing only the +07:00 offset. An offset specifies the displacement at that moment; a region name also carries historical rules and transition rules over time. If the business logic needs the timezone region, store ZoneId separately or use ZonedDateTime with a zone ID.

For data in regions with daylight saving time rules, a local time may not exist or may occur twice during clock transitions. The migration process needs an explicit policy for these cases; do not let LocalDateTime.atZone(...) decide implicitly without understanding its default behavior.

## 9. Auditing Legacy Data Before Conversion

Before updating the graph, you need to inventory existing types and formats. If your Neo4j version supports the valueType() function, you can summarize property data types:

```cypher
MATCH (e:Event)
WHERE e.createdAt IS NOT NULL
RETURN valueType(e.createdAt) AS storedType,
       count(*) AS records
ORDER BY records DESC;
```

Sample records to inspect formats:

```cypher
MATCH (e:Event)
WHERE e.createdAt IS NOT NULL
RETURN e.id AS id,
       e.createdAt AS rawValue,
       valueType(e.createdAt) AS storedType
LIMIT 30;
```

Do not stop at counting STRING or INTEGER. Inspect sample values to distinguish ISO strings with offsets, local strings, date strings, epoch seconds, and epoch milliseconds. If a property has multiple string formats, group them by source or data generation rule.

A useful inventory table:

| Data Group | Count | Format | Timezone/Unit | Conversion Strategy |
|---|---:|---|---|---|
| ISO string with offset | Record actual count | ISO-8601 | Offset in string | Parse to temporal |
| Local datetime string | Record actual count | Known pattern | Source zone | Parse then attach zone |
| Integer milliseconds | Record actual count | Epoch milliseconds | UTC | datetime({epochMillis: ...}) |
| Integer seconds | Record actual count | Epoch seconds | UTC | datetime({epochSeconds: ...}) |
| Calendar date | Record actual count | yyyy-MM-dd | No zone | Convert to DATE |
| Invalid values | Record actual count | Unknown | Unclear | Quarantine and handle separately |

If valueType() is unavailable in your Neo4j version, inspect the data by sampling through the application or querying groups based on existing source metadata. Do not infer the actual type from the property name.

## 10. Converting Strings or Numbers to Native Temporal Values in Cypher

Neo4j provides temporal functions to construct native values from strings or epochs. Choose the right function and unit.

**ISO-8601 string with offset:**

```cypher
MATCH (e:Event {id: $id})
SET e.createdAt = datetime(e.createdAt)
RETURN e.createdAt;
```

datetime(string) parses valid date-time strings in temporal formats supported by Neo4j. Strings with Z or an offset preserve the exact instant semantics.

**Epoch milliseconds:**

```cypher
MATCH (e:Event {id: $id})
SET e.createdAt = datetime({epochMillis: e.createdAt})
RETURN e.createdAt;
```

**Epoch seconds:**

```cypher
MATCH (e:Event {id: $id})
SET e.createdAt = datetime({epochSeconds: e.createdAt})
RETURN e.createdAt;
```

Never swap epochMillis with epochSeconds or vice versa. Both accept integers, but the results differ by a factor of one thousand.

**Date-only string:**

```cypher
MATCH (e:Event {id: $id})
SET e.businessDate = date(e.businessDate)
RETURN e.businessDate;
```

**Local date-time string without offset:**

If source data is confirmed to be in the Asia/Ho_Chi_Minh timezone, you can parse it as LOCAL DATETIME and then attach the timezone:

```cypher
MATCH (e:Event {id: $id})
WITH e, localdatetime(e.createdAt) AS localValue
SET e.createdAt = datetime({
    datetime: localValue,
    timezone: 'Asia/Ho_Chi_Minh'
})
RETURN e.createdAt;
```

For strings with custom patterns such as dd/MM/yyyy HH:mm:ss, some Neo4j versions support a pattern argument for datetime(input, pattern). Check the documentation for your exact server version before using it. If the server does not support that pattern or source rules are complex, parse using a Java converter and write the normalized temporal value.

## 11. Batched and Idempotent Migration

For large graphs, do not update all nodes in a single huge transaction. Split the work into small batches, processing a limited number of nodes at a time:

```cypher
MATCH (e:Event)
WHERE e.createdAt IS NOT NULL
  AND valueType(e.createdAt) STARTS WITH 'STRING'
WITH e
LIMIT $batchSize
SET e.createdAt = datetime(e.createdAt)
RETURN count(e) AS migrated;
```

The query above only suits the group of ISO strings that Neo4j can parse directly. After each run, nodes already converted to a temporal type no longer match the string type condition, so it can be re-run to process the next batch. Repeat until migrated equals 0.

For epoch milliseconds:

```cypher
MATCH (e:Event)
WHERE e.createdAt IS NOT NULL
  AND valueType(e.createdAt) STARTS WITH 'INTEGER'
WITH e
LIMIT $batchSize
SET e.createdAt = datetime({epochMillis: e.createdAt})
RETURN count(e) AS migrated;
```

Use the second query only if the entire INTEGER group is confirmed to be milliseconds. If both seconds and milliseconds exist, separate them by identifiable source or metadata. Never run the same conversion for both groups.

A safe migration should include these steps:

1. Back up or verify data recovery capability.
2. Inventory types, formats, units, and timezones of existing data.
3. Deploy an application capable of reading both old and new formats.
4. Switch new writers to write native temporal types.
5. Backfill legacy data by group and in batches.
6. Re-count data types, inspect invalid values, and compare before/after samples.
7. Only retire legacy format support after confirming no records remain that need to be read in that format.

If you need to keep the original source value for reconciliation, write to a new property such as createdAtNative instead of overwriting immediately:

```cypher
MATCH (e:Event)
WHERE e.createdAtLegacy IS NOT NULL
  AND e.createdAtNative IS NULL
WITH e
LIMIT $batchSize
SET e.createdAtNative =
    datetime({epochMillis: e.createdAtLegacy})
RETURN count(e) AS migrated;
```

After the new application reads and writes stably, callers can switch to the standard property. Delete the legacy property only after a verification period and when retention policies permit.

## 12. Backward-Compatible Read and Standardized Write Strategy

When multiple application versions run concurrently during rollout, you can apply an expand-and-contract strategy:

| Phase | Reading Strategy | Writing Strategy |
|---|---|---|
| Before migration | Read legacy format | Write legacy format |
| Compatible application deployed | Read both legacy and new | Write new standard format |
| Backfill in progress | Read both legacy and new | Write new standard format |
| Data verified | Read only standard format | Write standard format |

If using a converter that reads multiple types, ensure the write direction produces only one standard type. Do not let converters continue writing legacy strings or numbers after migration begins, or the number of legacy records may grow again.

If an older application version that does not understand native temporal types must run in parallel, consider a new property or dual-write for a short period. Dual-write requires transactions ensuring the two properties do not drift out of sync; it also needs a cut-off date to avoid maintaining two models forever.

## 13. Querying and Sorting After Normalization

Once the property is a native temporal type, you can compare directly by time:

```cypher
MATCH (e:Event)
WHERE e.createdAt >= datetime($from)
  AND e.createdAt < datetime($to)
RETURN e
ORDER BY e.createdAt;
```

With Java parameters, pass the appropriate temporal value from the Driver/SDN instead of manually formatting it into a string and concatenating into Cypher. A half-open interval [from, to) is useful when filtering by month or day: the lower bound is inclusive, and the upper bound is exclusive.

Do not use string comparisons as a substitute for temporal comparisons. Strings with different offsets can represent chronological orders different from lexicographical character order; inconsistent formats also make results unpredictable. Native temporal types allow Neo4j to compare using temporal semantics.

During the period when a property still mixes STRING, INTEGER, and DATETIME, avoid writing a query that directly compares all those types as if they were uniform. Convert the data first or create a separate standardized property for querying.

## 14. Testing Converters and Migrations

Date-time converters must be tested for both read and write directions. Important cases include:

- ISO strings with Z.
- ISO strings with positive or negative offsets.
- Local datetime strings with a known source timezone.
- Epoch milliseconds and epoch seconds.
- Pre-1970 values if the system has historical data.
- null or missing properties.
- Invalid dates or strings that do not match the pattern.
- Native temporal values after backfill.
- Millisecond and nanosecond precision as required.

Example unit test for epoch rules:

```java
@Test
void convertsEpochMillisecondsToInstant() {
    long epochMillis = 1_742_031_000_000L;

    Instant result = Instant.ofEpochMilli(epochMillis);

    assertThat(result.toEpochMilli()).isEqualTo(epochMillis);
}

@Test
void convertsEpochSecondsToInstant() {
    long epochSeconds = 1_742_031_000L;

    Instant result = Instant.ofEpochSecond(epochSeconds);

    assertThat(result.getEpochSecond()).isEqualTo(epochSeconds);
}
```

Unit tests verify Java logic, but do not verify SDN/Driver mapping. Integration tests with real Neo4j or Testcontainers are needed to:

1. Write an entity with the converter.
2. Read the entity back and verify the instants match.
3. Verify the property type in Neo4j is native temporal when that is the standard write format.
4. Read legacy nodes with strings or numbers and verify the converter produces the right Instant.
5. Run the migration twice to ensure the query does not re-convert already normalized records.
6. Verify malformed records raise errors or are routed to separate handling rather than silently being replaced by the current timestamp.

Do not just check display strings. Compare Instant, epoch values, or temporal values after reloading to confirm the exact instant.

## 15. Common Mistakes

| Mistake | Consequence | How to Fix |
|---|---|---|
| Using epoch seconds with @DateLong | Timestamp is off by a factor of one thousand | Use a seconds converter or convert properly to milliseconds |
| Treating strings without offsets as UTC | Timestamps may be shifted relative to the source system | Determine the source timezone before converting |
| Using LocalDateTime for a global instant | Cannot identify a unique instant | Use Instant, OffsetDateTime, or ZonedDateTime |
| Using Instant for a calendar date | Date may shift when a timezone is applied | Use LocalDate |
| Using one DateTimeFormatter for multiple formats | Some records fail to parse or parse to the wrong date | Group data by format and converter |
| Guessing seconds vs. milliseconds by digit count | May misclassify historical data | Verify the source contract or metadata |
| Global converter for a single legacy property | Affects other fields of the same Java type | Use @ConvertWith for the specific property |
| Converting the entire graph in one large transaction | High memory and time cost, hard to roll back | Split into batches and track progress |
| Writing new data in legacy format during backfill | Legacy record count grows back | Switch writers to standard format first or use controlled dual-write |
| Deleting original values before verification | Difficult to investigate and recover bad data | Retain raw values or backups until verification completes |

## 16. Date-Time Compatibility Checklist

1. Does the property represent a calendar date, a local time, or an absolute instant?
2. Is the source data an ISO string, custom-formatted string, epoch seconds, or epoch milliseconds?
3. Does the string include an offset or zone ID? If not, what is the source timezone?
4. Are there multiple data types or multiple formats in the same property?
5. Can native LocalDate, Instant, or ZonedDateTime be used instead of strings?
6. Does @DateLong or @DateString match the source format exactly?
7. If using @ConvertWith, does the converter read all supported forms and write a single standard form?
8. Is the migration idempotent, batched, and does it report the count of migrated records?
9. Are source values retained and invalid records handled separately?
10. Do integration tests verify round-trip behavior, timezones, epoch units, and temporal types in Neo4j?

## 17. Self-Check

1. What is the difference between LocalDateTime, OffsetDateTime, ZonedDateTime, and Instant?
2. Which unit does @DateLong store epoch numbers in?
3. When should @DateString be used instead of a native temporal type?
4. Why cannot a string without an offset be unambiguously resolved to an Instant?
5. How does @ConvertWith differ from a global converter registered via Neo4jConversions?
6. Why cannot epoch seconds and milliseconds be reliably distinguished solely by the Long type?
7. Which Cypher function converts an ISO string to ZONED DATETIME?
8. What is the difference between datetime({epochSeconds: value}) and datetime({epochMillis: value})?
9. Why should data be migrated in batches and raw values kept during the verification phase?
10. How does a backward-compatible read and standardized write strategy make migration safer?

By understanding the semantics of each temporal type and storage unit, learners can configure converters for legacy data, read old formats during the transition phase, and standardize the graph onto native temporal types for more accurate querying, sorting, and time management in Spring Data Neo4j.

## References

- [Spring Data Neo4j — Conversions](https://docs.spring.io/spring-data/neo4j/reference/appendix/conversions.html)
- [Spring Data Neo4j API — DateLong](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/support/DateLong.html)
- [Spring Data Neo4j API — DateString](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/support/DateString.html)
- [Spring Data Neo4j API — Neo4jPersistentPropertyConverter](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/convert/Neo4jPersistentPropertyConverter.html)
- [Neo4j Cypher Manual — Temporal functions](https://neo4j.com/docs/cypher-manual/current/functions/temporal/)
- [Neo4j Cypher Manual — Temporal values](https://neo4j.com/docs/cypher-manual/current/values-and-types/temporal/)
