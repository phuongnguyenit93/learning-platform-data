# Creating a Point, Assigning Tags and Fields, and Serializing Line Protocol

> **Chapter:** Java Client. **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. This lesson guides you through creating a time-series point in Java, attaching properly typed tags and fields, setting a timestamp with explicit precision, and serializing it to InfluxDB Line Protocol for inspection or writing. Primary examples use the Java client for InfluxDB 2.x; the final section contrasts the Point APIs of clients 1.x and 3.x to avoid mixing packages and call patterns across generations.

In a Java application, a Point should not be treated as a string to concatenate manually. A Point is a data structure consisting of a measurement, tag set, field set, and timestamp. The Java client keeps these components typed and serializes them according to Line Protocol syntax. Doing so prevents common errors: mis-escaping commas or spaces, writing integers as floats, erroneously quoting booleans, passing millisecond timestamps while declaring nanoseconds, or accidentally creating new series due to changing tags.

## 1. Learning Objectives

After this lesson, you can:

1. Explain the structure of a Point and the relationship between measurement, tags, fields, and timestamp.
2. Use `Point.measurement()` to create a point in the InfluxDB 2.x Java client.
3. Use `addTag()`, `addTags()`, `addField()`, and `addFields()` to attach metadata and measured values.
4. Choose Java types corresponding to Line Protocol float, integer, string, and boolean.
5. Set timestamps using `Instant` or epoch numbers with the right `WritePrecision`.
6. Use `toLineProtocol()` to inspect the serialized string and verify escaping.
7. Distinguish serialization from writing data into a bucket/database.
8. Avoid errors caused by field type conflicts, high cardinality, wrong timestamp precision, and sharing mutable `Point` instances across threads.
9. Recognize the differing Point APIs between Java client 2.x and 3.x.

## 2. What Components Make Up a Point?

Line Protocol represents a point with the structure:

~~~text
<measurement>[,<tag_key>=<tag_value>...] <field_key>=<field_value>[,...] [<timestamp>]
~~~

Example:

~~~text
air_quality,site=factory-01,sensor_id=aq-17 temperature_c=24.7,co_ppm=0.42,online=true,sample_count=1i 1700000000000000000
~~~

| Component | Example | Meaning |
| --- | --- | --- |
| Measurement | `air_quality` | Group of related data, analogous to a logical table name |
| Tag set | `site=factory-01,sensor_id=aq-17` | Classification labels, string values |
| Field set | `temperature_c=24.7,online=true` | Typed observed values |
| Timestamp | `1700000000000000000` | Point timestamp, in the chosen precision |

A point must have a measurement and at least one field. The tag set may be empty. The timestamp may be omitted; in that case the server assigns the receipt time. For telemetry, attach the event/measurement timestamp if known so data is not skewed when networks or agents experience delays.

In InfluxDB 1.x/2.x, a series is distinguished by its measurement and tag set. The timestamp identifies a point within the series; the field set holds the values at that timestamp. Thus, changing the `host` tag from `api-01` to `api-02` creates a different series, whereas changing the `temperature_c` field value merely updates measured data.

## 3. Choosing Tags and Fields Before Creating a Point

### 3.1. Tags Are Classification Metadata

Tag keys and tag values are always strings. Tags are suited for common filtering/grouping dimensions with a finite or controlled value set, such as:

- `site`: `factory-01`, `warehouse-02`.
- `host`: `api-01`, `api-02`.
- `device_type`: `thermometer`, `air-quality`.
- `region`: `north`, `south`.
- `sensor_id`: sensor identifier if device count is reasonably bounded.

Tags are typically indexed for fast filtering and grouping. However, each tag value combined with other tags creates a distinct series. Do not turn every request, UUID, session, or timestamp into a tag if they can generate virtually unbounded values. High cardinality increases index and memory overhead.

### 3.2. Fields Are Measured Values

Fields store actual data:
- `temperature_c`: floating-point number.
- `sample_count`: integer.
- `online`: boolean.
- `status`: string.
- `voltage_v`: floating-point number.

Fields are not indexed classification dimensions like tags. If you frequently filter by an attribute with few values that is genuinely a dimension of the data, consider a tag. If the value varies widely or is a measurement reading, keep it as a field.

### 3.3. Avoid Storing the Same Concept as Both Tag and Field

If both tag `region=north` and field `region="north"` exist in the same measurement, queries can become confusing and result columns may be renamed to disambiguate them. Choose a single role for each attribute in the measurement schema.

Do not use the key `time` as a tag or field. Avoid reserved keys such as `_field` and `_measurement`; InfluxDB may reject or drop points containing these reserved keys.

## 4. Choosing the Right Java Client Generation

InfluxDB's Java libraries have different packages and Point models:

| Target server | Client | Point package | API style |
| --- | --- | --- | --- |
| InfluxDB 1.x | Legacy v1 Java client | `org.influxdb.dto.Point` | Legacy builder style |
| InfluxDB 2.x / Cloud TSM | `influxdb-client-java` | `com.influxdb.client.write.Point` | `measurement()`, `addTag()`, `addField()`, `time()` |
| InfluxDB 3 Core/Enterprise | `influxdb3-java` | `com.influxdb.v3.client.Point` | `measurement()`, `setTag()`, `setField()`, `setTimestamp()` |

Do not accidentally import the wrong `Point` class with the same name. `influxdb-client-java` is the JVM client for InfluxDB 2.x; the official repository directs InfluxDB 1.x users to the v1 client and 3.x users to the separate v3 library.

### 4.1. Dependency for Java Client 2.x

Maven example matching version 8.0.0 of the Java client repository:

~~~xml
<dependency>
    <groupId>com.influxdb</groupId>
    <artifactId>influxdb-client-java</artifactId>
    <version>8.0.0</version>
</dependency>
~~~

Gradle example:

~~~kotlin
implementation("com.influxdb:influxdb-client-java:8.0.0")
~~~

The 8.x client line requires Java 17 or higher. If the application still uses an older JDK, the repository directs you to the 6.x client line. Do not upgrade the library version merely by changing the number in the dependency without verifying JDK, release notes, and application compatibility.

Main imports used in this lesson:

~~~java
import com.influxdb.client.domain.WritePrecision;
import com.influxdb.client.write.Point;
import com.influxdb.client.write.PointSettings;

import java.time.Instant;
import java.util.HashMap;
import java.util.Map;
~~~

## 5. Creating a Point and Assigning Tags

### 5.1. Creating a Point by Measurement

Use the `Point.measurement()` factory:

~~~java
Point point = Point.measurement("air_quality");
~~~

`measurement` is the name of the measurement that will receive the data. Use stable names representing the data type, such as `cpu`, `temperature`, `air_quality`, or `http_request`.

### 5.2. Adding a Single Tag

~~~java
point.addTag("site", "factory-01");
point.addTag("sensor_id", "aq-17");
~~~

`addTag(key, value)` takes both key and value as `String`. Calling it again with the same tag key replaces the previous tag value in the current Point rather than creating two duplicate tag keys.

### 5.3. Adding Multiple Tags with a Map

~~~java
Map<String, String> tags = new HashMap<>();
tags.put("site", "factory-01");
tags.put("sensor_id", "aq-17");
tags.put("device_type", "air-quality");

point.addTags(tags);
~~~

`addTags()` is convenient when tags are gathered from configuration or device metadata. Validate the map before adding:
- Keys are non-empty.
- Values are not unintentionally null or empty.
- No duplicate keys with conflicting meanings.
- Do not put per-request unique IDs into tags unless querying by that ID is necessary.

### 5.4. Default Tags

The Java client supports configuring default tags through `PointSettings` or client options. Default tags suit shared metadata for every point from a writer, such as `service`, `environment`, or `region`. Default tags should not override a point-specific dimension; standardize tag precedence and ownership across the application.

`Point` is mutable and the API marks the class `@NotThreadSafe`. Create a new `Point` for each record; do not share the same instance across threads concurrently adding tags, fields, or timestamps. Once passed to a writer, do not mutate it further.

## 6. Assigning Fields and Preserving Data Types

### 6.1. Overloads of addField

`Point.addField()` provides overloads for common types:

| Java type | Call | Line Protocol type |
| --- | --- | --- |
| `double` | `addField("temperature_c", 24.7D)` | Float |
| `long` | `addField("sample_count", 12L)` | Integer with `i` suffix |
| `boolean` | `addField("online", true)` | Unquoted boolean |
| `String` | `addField("status", "normal")` | Double-quoted string |
| `Number` | `addField("value", number)` | Numeric type provided by the `Number` value |

Example:

~~~java
point.addField("temperature_c", 24.7D);
point.addField("co_ppm", 0.42D);
point.addField("sample_count", 1L);
point.addField("online", true);
point.addField("status", "normal");
~~~

In Line Protocol:
- Floats have no `i` suffix.
- Integers have an `i` suffix, e.g., `1i`.
- Booleans are `true` or `false`, not enclosed in double quotes.
- Strings are enclosed in double quotes, e.g., `"normal"`.

Do not pass the string `"true"` when a boolean is meant. `"true"` is a string field; `true` is a boolean. Similarly, `1.0D` is a float, whereas `1L` is an integer.

### 6.2. Adding Multiple Fields with a Map

~~~java
Map<String, Object> fields = new HashMap<>();
fields.put("temperature_c", 24.7D);
fields.put("sample_count", 1L);
fields.put("online", true);
fields.put("status", "normal");

point.addFields(fields);
~~~

`addFields()` adds or replaces fields sharing the same key. Avoid passing maps containing `null` or types unsupported by the client. Normalize input data before building the Point.

### 6.3. Keep Field Types Stable

In InfluxDB 1.x/2.x TSM, a field's type within the same shard cannot change arbitrarily. For instance, if `temperature_c` is initially written as a float and the application later sends the string `"24.7"` to the same field in the same shard, the write can fail with a field type conflict.

Data type conventions should be standardized at the application level:
- Use `double` for continuous measurements.
- Use `long` for integer counters.
- Use `boolean` for true/false states.
- Use `String` for short text labels.

If meaning or data type changes, consider a new field key and a planned migration rather than silently changing the type.

### 6.4. A Key Should Not Be Both a Tag and a Field

Tags and fields can share a name in the schema, but doing so makes queries hard to read and can introduce `_1`-suffixed columns in results. Pick a single place for each attribute—for example, `site` as a tag and `temperature_c` as a field.

## 7. Setting Timestamps and WritePrecision

### 7.1. Use Instant to Avoid Unit Confusion

Java `Instant` represents an absolute point in time, independent of display timezone. In Java client 2.x:

~~~java
point.time(
    Instant.parse("2023-11-14T22:13:20Z"),
    WritePrecision.NS
);
~~~

`WritePrecision.NS` indicates the timestamp is serialized at nanosecond precision. If the data source is only accurate to milliseconds, you can use `WritePrecision.MS` to avoid fabricated precision.

### 7.2. Epoch Numbers Must Declare Matching Precision

Example of an epoch millisecond value:

~~~java
long epochMillis = 1700000000000L;

point.time(epochMillis, WritePrecision.MS);
~~~

Do not pass epoch milliseconds while declaring `NS`. Doing so makes the server interpret the value as a million times smaller in time, placing the point at an incorrect historical timestamp.

| Java value | Precision to use |
| --- | --- |
| `Instant` | Pick `NS`, `US`, `MS`, or `S` according to desired write precision |
| `System.currentTimeMillis()` | `MS` |
| `Instant.toEpochMilli()` | `MS` |
| `Instant.getEpochSecond()` | `S` |
| Computed epoch nanoseconds | `NS` |

If the chosen precision is too coarse, two events on the same series occurring within the same millisecond or second can get the same timestamp and be treated as duplicate points. Choose the coarsest precision that still preserves the actually needed time resolution.

### 7.3. Timestamps May Be Omitted

If `time()` is not called, Line Protocol may omit the timestamp; InfluxDB assigns the timestamp at server receipt time. This works when ingest time is the time to record. For sensor data that may be backfilled or sent over unstable networks, use the source event timestamp to preserve the true timeline.

Synchronize producer machine clocks with NTP. Clock skew causes points to appear at the wrong time even when Points are constructed and serialized accurately.

## 8. Serializing a Point to Line Protocol

### 8.1. Using toLineProtocol()

Java client 2.x provides:

~~~java
String line = point.toLineProtocol();
~~~

Or specify settings and precision explicitly:

~~~java
String line = point.toLineProtocol(null, WritePrecision.NS);
~~~

This returns a Line Protocol string without sending data to the server. This distinction is critical: serialization converts a `Point` structure to text; writing sends text/Points through the HTTP client to a bucket.

You can print the string in development environments to inspect it:

~~~java
System.out.println(line);
~~~

Do not log sensitive data or payloads containing personally identifiable information in production.

### 8.2. Equivalent Line Protocol Example

With measurement `air_quality`, tags `site`, `sensor_id`, the fields from the earlier example, and nanosecond timestamp, a line looks like:

~~~text
air_quality,site=factory-01,sensor_id=aq-17 co_ppm=0.42,online=true,sample_count=1i,status="normal",temperature_c=24.7 1700000000000000000
~~~

Tag and field order in serialized output may vary by implementation; what matters is valid structure and data types. Do not put units inside field values if you want numeric queries—for example, store `temperature_c=24.7` and convey the unit in the field name rather than storing the string `"24.7 °C"`.

### 8.3. Serializing with Default Tags

When default tags are needed during serialization, use `PointSettings`:

~~~java
PointSettings settings = new PointSettings()
    .addDefaultTag("service", "sensor-gateway")
    .addDefaultTag("environment", "production");

String line = point.toLineProtocol(settings, WritePrecision.NS);
~~~

Default tags are applied when generating Line Protocol. If the tag is already present on the `Point`, confirm which value should take precedence per your API's behavior and test the actual output; do not rely on implicit ordering across configuration layers.

## 9. Line Protocol Escaping and Data Type Rules

### 9.1. Special Characters in Names and Tags

Line Protocol uses whitespace to separate tag sets and field sets. In a measurement name, escape commas and spaces. In tag keys, tag values, and field keys, escape:
- Commas `,`.
- Equals signs `=`.
- Spaces.

Example input:

~~~java
Point point = Point.measurement("sensor room")
    .addTag("site name", "north,west")
    .addField("door state", "door \"open\"");
~~~

Equivalent Line Protocol form:

~~~text
sensor\ room,site\ name=north\,west door\ state="door \"open\""
~~~

When serializing a `Point`, the Java client handles escaping per Line Protocol rules. Do not manually concatenate strings with `+` if input data may contain commas, equals signs, spaces, or quotes.

### 9.2. String Field Values Have Their Own Rules

String field values must be enclosed in double quotes. Inside a string value:
- Escape double quotes with `\"`.
- Escape backslashes with `\\`.
- Do not put newlines `\n` in tag values or field values.

Example:

~~~java
point.addField("message", "sensor reported \"overheat\"");
point.addField("path", "C:\\sensors\\zone-a");
~~~

The serializer must produce valid string fields without letting embedded quotes terminate the string early.

### 9.3. Do Not Mistakenly Quote Numbers and Booleans

Correct:

~~~text
temperature=24.7,attempts=3i,online=true,status="normal"
~~~

Wrong types if numeric/boolean data is intended:

~~~text
temperature="24.7",attempts="3",online="true"
~~~

The wrong form yields string fields that cannot be used directly as numbers or booleans in aggregations.

### 9.4. Do Not Quote Measurement, Tag Key, Tag Value, or Field Key

Do not wrap measurement names, keys, or tag values in double quotes in Line Protocol. Quotes become part of the identifier name rather than protecting spaces. Let the serializer escape special characters; never wrap identifiers in quotes manually.

## 10. Sending a Point or Serialized Line

After creating a `Point`, it can be sent directly using `WriteApiBlocking`:

~~~java
WriteApiBlocking writeApi = client.getWriteApiBlocking();
writeApi.writePoint(point);
~~~

If the application needs to send a pre-serialized Line Protocol string, the Java client provides `writeRecord()`:

~~~java
String line = point.toLineProtocol(null, WritePrecision.NS);
writeApi.writeRecord(WritePrecision.NS, line);
~~~

Choose one write path per point. Do not call both `writePoint(point)` and `writeRecord(..., line)` for the same data unless intentionally writing a duplicate point. Writing the same measurement, tag set, and timestamp in InfluxDB 1.x/2.x can merge field sets and overwrite duplicate field keys with new values; older fields absent from the new write may still remain.

### 10.1. Complete Java 2.x Example

The following example builds a `Point`, serializes it for inspection, and writes it via the client. The token is read from an environment variable; do not hard-code tokens in source or commit them to Git:

~~~java
import com.influxdb.client.InfluxDBClient;
import com.influxdb.client.InfluxDBClientFactory;
import com.influxdb.client.WriteApiBlocking;
import com.influxdb.client.domain.WritePrecision;
import com.influxdb.client.write.Point;

import java.time.Instant;

public class CreatePointExample {

    public static void main(String[] args) {
        String url = System.getenv("INFLUX_URL");
        char[] token = System.getenv("INFLUX_TOKEN").toCharArray();
        String org = System.getenv("INFLUX_ORG");
        String bucket = System.getenv("INFLUX_BUCKET");

        Point point = Point.measurement("air_quality")
            .addTag("site", "factory-01")
            .addTag("sensor_id", "aq-17")
            .addField("temperature_c", 24.7D)
            .addField("co_ppm", 0.42D)
            .addField("sample_count", 1L)
            .addField("online", true)
            .addField("status", "normal")
            .time(
                Instant.parse("2023-11-14T22:13:20Z"),
                WritePrecision.NS
            );

        String lineProtocol =
            point.toLineProtocol(null, WritePrecision.NS);

        System.out.println("Serialized point: " + lineProtocol);

        try (InfluxDBClient client =
                 InfluxDBClientFactory.create(url, token, org, bucket)) {

            WriteApiBlocking writeApi = client.getWriteApiBlocking();
            writeApi.writePoint(point);

            System.out.println("Point written.");
        }
    }
}
~~~

If you only want to test serialization without a server, run up to `toLineProtocol()` and print the string. When testing writes, verify the token has write permission on the bucket, and the organization and URL point to the right instance.

## 11. InfluxDB 3 Point API Differs from Java Client 2.x

InfluxDB 3 has a separate library `influxdb3-java`, Maven artifact `com.influxdb:influxdb3-java`. The Point package is `com.influxdb.v3.client.Point`, not `com.influxdb.client.write.Point`.

Example 3.x API:

~~~java
import com.influxdb.v3.client.Point;

import java.time.Instant;

Point point = Point.measurement("temperature")
    .setTag("location", "London")
    .setField("value", 30.01)
    .setTimestamp(Instant.now());

String lineProtocol = point.toLineProtocol();
~~~

Method names differ:

| Task | Java client 2.x | Java client 3.x |
| --- | --- | --- |
| Create point | `Point.measurement("temperature")` | `Point.measurement("temperature")` |
| Add tag | `addTag(key, value)` | `setTag(key, value)` |
| Add field | `addField(key, value)` | `setField(key, value)` |
| Set timestamp | `time(Instant, WritePrecision)` | `setTimestamp(Instant)` |
| Serialize | `toLineProtocol(...)` | `toLineProtocol(...)` |
| Package | `com.influxdb.client.write` | `com.influxdb.v3.client` |

The v3 client provides `toLineProtocol()` and overloads accepting `WritePrecision`, default tags, and tag order. Check the API reference for your exact release before using those options. Do not pass a 2.x `Point` into a v3 `InfluxDBClient` or vice versa just because both classes are named `Point`.

## 12. Common Errors When Creating and Serializing Points

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Timestamp lands in 1970 or far in the future | Epoch milliseconds declared as nanoseconds or vice versa | Pair `time()` with matching `WritePrecision` |
| Numeric field queried as string | Passed string `"24.7"` instead of `24.7D` | Choose the matching numeric overload |
| Boolean cannot be filtered as boolean | Sent quoted `"true"` | Use `true` or `false` |
| Field type conflict | Same field key written with a different type in the same shard | Standardize types at the application layer |
| Point rejected | Point has no fields or uses a reserved key | Ensure at least one field; avoid `time`, `_field`, `_measurement` as keys |
| Measurement/tag split wrongly | Manually concatenated Line Protocol and missed escaping | Use Point serializer or escape per grammar |
| Two distinct samples merged | Overly coarse timestamp precision created duplicate timestamps | Choose precision fine enough to distinguish events |
| Series count grows rapidly | Put request IDs, UUIDs, or unique values in tags | Move high-cardinality values to fields if tag filtering isn't needed |
| Default tags missing | Serialized without passing `PointSettings` or client options unconfigured | Check default tag configuration and output string |
| Multi-threaded writes corrupt data | Shared a mutable `Point` across threads | Create a separate `Point` per record; do not mutate after sending |
| Same point written twice | Called both `writePoint()` and `writeRecord()` on the same string | Use only one write path per point |
| Line Protocol string has newline in value | Multi-line text in tag/field | Normalize or encode content before building the point |

## 13. Lab: Building and Inspecting a Sensor Point

### 13.1. Data Requirements

An air sensor emits:
- Temperature in Celsius.
- CO concentration in ppm.
- Aggregated sample count.
- Connection status.
- Status label read from the device.

Design:
- Measurement: `air_quality`.
- Tags: `site`, `sensor_id`, `device_type`.
- Fields: `temperature_c`, `co_ppm`, `sample_count`, `online`, `status`.
- Timestamp: sensor measurement time.

### 13.2. Create the Point

~~~java
Point point = Point.measurement("air_quality")
    .addTag("site", "factory-01")
    .addTag("sensor_id", "aq-17")
    .addTag("device_type", "air-quality")
    .addField("temperature_c", 24.7D)
    .addField("co_ppm", 0.42D)
    .addField("sample_count", 1L)
    .addField("online", true)
    .addField("status", "normal")
    .time(Instant.parse("2023-11-14T22:13:20Z"), WritePrecision.NS);
~~~

### 13.3. Serialize and Verify

~~~java
String lp = point.toLineProtocol(null, WritePrecision.NS);
System.out.println(lp);
~~~

Verify:
- There is one measurement `air_quality`.
- All three tags are present.
- All five fields are present.
- `sample_count` is serialized as an integer.
- `online` is serialized as a boolean.
- `status` is quoted as a string.
- Timestamp is epoch nanoseconds corresponding to `2023-11-14T22:13:20Z`.

### 13.4. Test Error Cases

Create variants and predict the outcomes:
1. Change `sample_count` from `1L` to `"1"`.
2. Change `online` from `true` to `"true"`.
3. Remove all `addField()` calls.
4. Change timestamp to epoch milliseconds while still declaring `WritePrecision.NS`.
5. Add a unique `request_id` per point as a tag.
6. Call both `writePoint(point)` and `writeRecord(..., lp)`.

Expected outcome: the first three cases alter types or render the point invalid; the timestamp case skews the time point; the request ID tag inflates cardinality; writing twice creates duplicate writes.

## 14. Self-Check Exercises

### Exercise 1 — Distinguishing Tag and Field

How should `host=api-01` and `cpu_usage=63.5` be represented?

**Answer:** `host` is a string tag; `cpu_usage` is a floating-point field.

### Exercise 2 — Integer vs. Float

To store retry count 4 as an integer, which overload should be called?

**Answer:** `addField("retry_count", 4L)`. Line Protocol serializes integers with the `i` suffix.

### Exercise 3 — Boolean

Does `addField("online", "true")` create a boolean?

**Answer:** No. It creates a string field. Use `addField("online", true)`.

### Exercise 4 — Millisecond Timestamps

Which precision must accompany `System.currentTimeMillis()`?

**Answer:** `WritePrecision.MS`.

### Exercise 5 — Serialize vs. Write

Does `point.toLineProtocol()` send data to InfluxDB?

**Answer:** No. It only returns the Line Protocol string. Use `writePoint()` or `writeRecord()` to send it.

### Exercise 6 — Point Without Fields

Can a point with only a measurement and tags be written?

**Answer:** No. A point must contain at least one field.

### Exercise 7 — Escaping Tags

How must the tag value `north,west` be represented in Line Protocol?

**Answer:** The comma must be escaped: `north\,west`. The Java Point serializer produces the corresponding escape.

### Exercise 8 — Field Type Conflict

A field is initially written as a float, and later the application sends a string to the same field in the same shard. What is the risk?

**Answer:** InfluxDB 1.x/2.x TSM may return a field type conflict. Standardize field types before writing.

### Exercise 9 — Cardinality

Should a per-request UUID be used as a tag on metrics measurements?

**Answer:** Generally no. UUIDs create very high cardinality; if needed for lookup, consider a field or an appropriate logging/tracing system.

### Exercise 10 — 2.x vs. 3.x Differences

In Java client 2.x, the method to add a tag is `addTag()`. Can it be called as-is on `com.influxdb.v3.client.Point`?

**Answer:** No. Client 3.x uses `setTag()` and `setField()`; the two libraries have distinct packages and APIs.

## 15. Takeaways

- A Point consists of a measurement, tag set, field set, and timestamp.
- A measurement and at least one field are mandatory; tags and timestamp are optional.
- Tags are always strings used as dimensions; fields hold typed measured values.
- Use `Point.measurement()`, `addTag()`/`addTags()`, and `addField()`/`addFields()` in Java client 2.x.
- Choose `double`, `long`, `boolean`, and `String` matching intent so the serializer emits the right Line Protocol types.
- Use `time(Instant, WritePrecision)` or an epoch number with matching precision.
- `toLineProtocol()` only serializes; `writePoint()` or `writeRecord()` actually sends data.
- The serializer handles escaping; do not manually concatenate strings when special characters may appear.
- Keep tag cardinality and field types stable; avoid reserved keys.
- Java clients 1.x, 2.x, and 3.x have distinct Point packages and APIs. Choose the right artifact before writing code.

## Official References

1. [InfluxDB 2.x Java client — Repository, installation, Java version requirements, and examples](https://github.com/influxdata/influxdb-client-java)
2. [InfluxDB 2.x Java client — Point API: addTag, addField, time, and toLineProtocol](https://influxdata.github.io/influxdb-client-java/apidocs/com/influxdb/client/write/Point.html)
3. [InfluxDB 2.x Java client — WriteApiBlocking and Line Protocol example](https://github.com/influxdata/influxdb-client-java/blob/master/README.md)
4. [InfluxDB Line Protocol reference — syntax, field types, timestamp, and precision](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/)
5. [InfluxDB 3 Core — Java client library and Point example](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/java/)
6. [InfluxDB 3 Core — Java Point API](https://influxcommunity.github.io/influxdb3-java/apidocs/com/influxdb/v3/client/Point.html)
7. [InfluxDB 3 Core — Write data and line protocol](https://docs.influxdata.com/influxdb3/core/write-data/)

*This document focuses on Point and serialization and does not replace guides on client configuration, token management, batching, or querying. Dependency and API examples are based on Java client 2.x 8.0.0 and InfluxDB 3 Java client 1.11.0; check the JDK, artifact, and API reference for your exact version when deploying. This lesson has not undergone STEP 6 NEW subject-matter Content QA.*
