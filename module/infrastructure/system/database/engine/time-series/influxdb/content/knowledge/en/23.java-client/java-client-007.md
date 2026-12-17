# Querying Flux with the InfluxDB 2.x Client and Reading Multiple Tables

> **Chapter:** Java Client. **Scope:** Use Java Client 2.x to send Flux queries to InfluxDB OSS 2.x, receive results consisting of multiple Flux tables, read group keys and records, and choose between synchronous or streaming consumption. Examples use `com.influxdb:influxdb-client-java:8.0.0` and Java 17+. This lesson focuses on the query API and result model; it does not cover writing data or bucket administration in depth.

## 1. Why Can One Query Return Multiple Tables?

Flux does not return a flat list of points by default. Flux data is organized as a **stream of tables**. Each table contains records sharing the same column structure and the same values for columns in the group key.

For example, bucket `telegraf` contains:

- Measurement `cpu`, fields such as `usage_user`, `usage_system`.
- Measurement `mem`, fields such as `used_percent`, `available`.
- Tag `host` distinguishing servers.

When querying multiple measurements and multiple hosts, Flux can produce a table for each group key combination. Thus, a single query can return multiple tables even when reading from a single bucket.

In the Java Client:

- `List<FluxTable>` is the entire set of result tables from a synchronous query.
- `FluxTable` is the metadata of one table, containing columns, group key, and records.
- `List<FluxRecord>` holds the rows/records belonging to a table.
- `FluxRecord` is one result row, typically representing a point after Flux transformations.

**A Flux table is not a measurement, bucket, or physical database table.** It is a grouping unit in the query result. One measurement can produce many Flux tables by host, tag, and field; conversely, `group()` can merge data from multiple measurements into a single Flux table if schemas match.

### Learning Objectives

After this lesson, you can:

- Install the right Java Client 2.x and create an `InfluxDBClient`.
- Write Flux queries returning multiple data groups.
- Use `QueryApi.query()` to receive `List<FluxTable>`.
- Iterate `FluxTable`, `FluxColumn`, `FluxRecord`, and read group keys.
- Distinguish group key columns from group key values in records.
- Use the streaming API for large results and handle error/completion callbacks.
- Adjust `group()`, `sort()`, and `pivot()` to shape the desired result structure.
- Handle tokens, organizations, buckets, timeouts, and query errors.

## 2. Java Client Versions and Compatibility

### 2.1. Choosing the Artifact for InfluxDB 2.x

The official Java Client for InfluxDB 2.x and Flux is `influxdb-client-java`. Examples in this lesson use release `8.0.0`:

**Maven**

```xml
<dependency>
    <groupId>com.influxdb</groupId>
    <artifactId>influxdb-client-java</artifactId>
    <version>8.0.0</version>
</dependency>
```

**Gradle**

```kotlin
dependencies {
    implementation("com.influxdb:influxdb-client-java:8.0.0")
}
```

Java Client 7.x and above require JDK 17. If the application still uses JDK 8 or 11, pick an older compatible client branch and review its changelog; do not take the 8.0.0 example expecting it to run on an older JDK.

### 2.2. Distinguishing Java Client 2.x from Java Client 3.x

`influxdb-client-java` is the client for InfluxDB 2.x, using the `/api/v2/` API and Flux. InfluxDB 3 has its own client. InfluxDB 3 Core does not support querying data via `/api/v2/query`, so Java Client 2.x is not an option for querying Core 3 data.

| Server | Appropriate client for queries |
|---|---|
| InfluxDB OSS 2.x | Java Client 2.x (`influxdb-client-java`) and Flux |
| InfluxDB 1.8 with compatible Flux endpoint enabled | Java Client 2.x with matching compatibility config |
| InfluxDB 3 Core/Enterprise | InfluxDB 3 client and protocols/query APIs supported by v3 |

Do not assume that because InfluxDB 3 supports some v2-compatible endpoints for writes, the v2 query endpoint also works. Core documentation explicitly states `/api/v2/query` and related v2 tools cannot query data stored in Core.

## 3. Flux Data Model: Stream, Table, Group Key, and Record

### 3.1. Stream of Tables

A Flux query produces a stream of zero or more tables. Each table consists of:

- **Columns:** column names and data types.
- **Group key:** subset of columns defining the table's group.
- **Records:** rows sharing the same column set.

All records within a table have identical values for every column in the group key. For example, group key `[ _measurement, host, _field ]` can produce these groups:

| Table | `_measurement` | `host` | `_field` |
|---:|---|---|---|
| 0 | cpu | server-01 | usage_user |
| 1 | cpu | server-02 | usage_user |
| 2 | mem | server-01 | used_percent |
| 3 | mem | server-02 | used_percent |

Each group above is a Flux table. Each table can hold multiple records over time.

### 3.2. Group Key Is Not Just the Tag List

The group key is the column set defined by the Flux data model. It can include:

- Tags such as `host`, `region`, `sensor_id`.
- `_measurement` and `_field`.
- Time/window boundary columns such as `_start`, `_stop`, depending on the pipeline.
- Other columns explicitly placed into the group key by the query.

`FluxTable.getGroupKey()` returns a list of `FluxColumn` describing the group key columns. It does not return a direct map of the table's group key values. To read the actual values, take one record in the table and call `getValueByKey(column.getLabel())`; every record in the table shares the same values on the group key columns.

### 3.3. FluxRecord Is a Row

`FluxRecord` provides common accessors:

| Java method | Value |
|---|---|
| `getTime()` | Timestamp as `Instant` |
| `getValue()` | Value of `_value` |
| `getValueByKey("_value")` | Value by column name |
| `getValueByKey("host")` | Value of tag/column `host` |
| `getValues()` | Map of all columns and values in the record |
| `getMeasurement()` | Value of `_measurement` |
| `getField()` | Value of `_field` |
| `getTable()` | Index of the table containing the record in the Flux result |

`getValue()` and `getValueByKey()` return `Object`, not guaranteed to always be `Double`. Depending on the field type, the value can be `Double`, `Long`, `Boolean`, `String`, or corresponding types. For arithmetic, check `instanceof Number` before casting.

## 4. Writing Flux Queries Returning Multiple Tables

### 4.1. Querying Multiple Measurements and Hosts

Suppose bucket `telegraf` has measurements `cpu` and `mem` with tag `host`. We want to read user CPU and memory used percentage across all hosts:

```flux
from(bucket: "telegraf")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        (r._measurement == "cpu" and r._field == "usage_user") or
        (r._measurement == "mem" and r._field == "used_percent")
    )
    |> group(columns: ["_measurement", "host", "_field"])
    |> sort(columns: ["_time"])
```

`group()` sets the group key to the combination of `_measurement`, `host`, and `_field`. Each combination with data produces a table. `sort()` is placed after `group()` because `group()` does not preserve record order.

### 4.2. Querying Multiple Sensors in One Measurement

For example, bucket `iot` has measurement `environment`, tags `room`, `sensor_id`, and fields `temp`, `hum`:

```flux
from(bucket: "iot")
    |> range(start: -30m)
    |> filter(fn: (r) => r._measurement == "environment")
    |> filter(fn: (r) => r._field == "temp" or r._field == "hum")
    |> group(columns: ["room", "sensor_id", "_field"])
    |> sort(columns: ["_time"])
```

The result can include one table for temperature and one table for humidity per sensor. Do not assume one table equals one sensor; `_field` is also part of the group key, so the same sensor can yield multiple tables.

### 4.3. Predicting the Table Count

With a group key of `host`, `_measurement`, `_field`, the maximum actual table count is bounded by the number of combinations that have data:

\[
\text{table count} \leq
|\text{host}| \times |\text{measurement}| \times |\text{field}|
\]

This is an upper bound based on the product of cardinalities; not every combination necessarily exists. Adding tags to the group key can increase table count sharply. When reading results, inspect `tables.size()` and each table's record count rather than guessing from the number of measurements.

## 5. Connecting and Querying Synchronously with Java Client

### 5.1. Creating a Secure Client

The following example reads configuration from environment variables, avoiding hard-coding tokens in source code:

```java
import com.influxdb.client.InfluxDBClient;
import com.influxdb.client.InfluxDBClientFactory;
import com.influxdb.client.QueryApi;

public final class InfluxConnection {

    public static void main(String[] args) {
        String url = System.getenv("INFLUX_URL");
        String token = System.getenv("INFLUX_TOKEN");
        String org = System.getenv("INFLUX_ORG");

        if (url == null || token == null || org == null) {
            throw new IllegalStateException(
                "Set INFLUX_URL, INFLUX_TOKEN and INFLUX_ORG"
            );
        }

        try (InfluxDBClient client = InfluxDBClientFactory.create(
                url, token.toCharArray(), org)) {

            QueryApi queryApi = client.getQueryApi();
            System.out.println("InfluxDB reachable: " + client.ping());
        }
    }
}
```

`InfluxDBClient` implements `AutoCloseable`; use try-with-resources to close the HTTP client and associated resources. One client can be reused across many queries over the application's lifetime; do not create and close a new client per record.

### 5.2. QueryApi.query() Returns List<FluxTable>

Example querying and iterating all tables:

```java
import com.influxdb.client.InfluxDBClient;
import com.influxdb.client.InfluxDBClientFactory;
import com.influxdb.client.QueryApi;
import com.influxdb.query.FluxColumn;
import com.influxdb.query.FluxRecord;
import com.influxdb.query.FluxTable;

import java.util.List;

public final class ReadMultipleTables {

    public static void main(String[] args) {
        String url = System.getenv("INFLUX_URL");
        String token = System.getenv("INFLUX_TOKEN");
        String org = System.getenv("INFLUX_ORG");

        if (url == null || token == null || org == null) {
            throw new IllegalStateException(
                "Set INFLUX_URL, INFLUX_TOKEN and INFLUX_ORG"
            );
        }

        String flux = """
            from(bucket: "telegraf")
                |> range(start: -1h)
                |> filter(fn: (r) =>
                    (r._measurement == "cpu" and r._field == "usage_user") or
                    (r._measurement == "mem" and r._field == "used_percent")
                )
                |> group(columns: ["_measurement", "host", "_field"])
                |> sort(columns: ["_time"])
            """;

        try (InfluxDBClient client = InfluxDBClientFactory.create(
                url, token.toCharArray(), org)) {

            QueryApi queryApi = client.getQueryApi();
            List<FluxTable> tables = queryApi.query(flux, org);

            System.out.println("Number of Flux tables: " + tables.size());

            for (int tableIndex = 0; tableIndex < tables.size(); tableIndex++) {
                FluxTable table = tables.get(tableIndex);
                List<FluxColumn> groupKey = table.getGroupKey();
                List<FluxRecord> records = table.getRecords();

                System.out.println("Table #" + tableIndex);
                System.out.println("Group key columns:");
                groupKey.forEach(column ->
                    System.out.println("  " + column.getLabel())
                );

                if (!records.isEmpty()) {
                    FluxRecord first = records.get(0);
                    System.out.println("Group key values:");
                    for (FluxColumn column : groupKey) {
                        String label = column.getLabel();
                        System.out.println(
                            "  " + label + " = " + first.getValueByKey(label)
                        );
                    }
                }

                for (FluxRecord record : records) {
                    Object rawValue = record.getValueByKey("_value");
                    System.out.printf(
                        "  time=%s measurement=%s host=%s field=%s value=%s%n",
                        record.getTime(),
                        record.getMeasurement(),
                        record.getValueByKey("host"),
                        record.getField(),
                        rawValue
                    );
                }
            }
        }
    }
}
```

Processing flow:

1. `queryApi.query(flux, org)` sends Flux to InfluxDB and waits for results.
2. Results are mapped into `List<FluxTable>`.
3. Each `FluxTable` holds group key metadata and a list of records.
4. `getGroupKey()` gives the **column names** of the grouping.
5. The first record is used to read **group key values**; the remaining records in the table share those values on those columns.
6. `getValueByKey()` reads columns by name, avoiding dependence on CSV column order.

If `tables` is empty, the query matched no tables in that time range and filter. If a table exists but `getRecords()` is empty, do not assume the first record can be retrieved; always check before reading group key values.

### 5.3. Reading the Entire Record Map

When the full schema is unknown or for debugging:

```java
for (FluxTable table : tables) {
    for (FluxRecord record : table.getRecords()) {
        System.out.println(record.getValues());
    }
}
```

The map usually contains columns like `_start`, `_stop`, `_time`, `_measurement`, `_field`, `_value`, and tags. The exact column set depends on the Flux pipeline. Do not hard-code column positions in `getRow()` or `getValueByIndex()` if the query can alter schema; prefer `getValueByKey()`.

## 6. Understanding Group Keys When Reading Multiple Tables

### 6.1. Listing Group Key Column Names

`FluxTable.getGroupKey()` returns `List<FluxColumn>`. Each `FluxColumn` describes a column via `getLabel()`, `getDataType()`, `getIndex()`, and `isGroup()`.

Example:

```java
for (FluxColumn column : table.getGroupKey()) {
    System.out.printf(
        "label=%s, type=%s, index=%d, isGroup=%s%n",
        column.getLabel(),
        column.getDataType(),
        column.getIndex(),
        column.isGroup()
    );
}
```

Do not confuse `FluxColumn.getDefaultValue()` with a table's group key value. Actual group key values must be read from a record belonging to that table.

### 6.2. Using the First Record to Read Group Key Values

Because every record in a table shares identical group key values, reading the first record suffices:

```java
FluxRecord first = table.getRecords().get(0);

for (FluxColumn keyColumn : table.getGroupKey()) {
    String keyName = keyColumn.getLabel();
    Object keyValue = first.getValueByKey(keyName);
    System.out.println(keyName + " = " + keyValue);
}
```

This retrieves each group's metadata before processing its records. Check `getRecords().isEmpty()` before running the snippet above.

### 6.3. Do Not Treat Table Index as a Persistent ID

`FluxRecord.getTable()` returns the index of the table containing the record in the current query result. It can be used for debugging or distinguishing groups within one streaming query. Do not use this index as a business key or persist it long-term: table ordering and count can change when data, filters, or group keys change.

## 7. Reading Multiple Tables with the Streaming API

### 7.1. When Should You Stream?

`QueryApi.query(String, String)` maps the entire response into `List<FluxTable>`. The official Javadoc notes that this synchronous method is not intended for large results; for large results, use the streaming overload:

```java
queryApi.query(
    flux,
    org,
    (cancellable, record) -> {
        // Called for each FluxRecord.
    },
    error -> {
        // Called when the query fails.
    },
    () -> {
        // Called after successful completion.
    }
);
```

Streaming lets the application process each record as the response arrives instead of holding the full `List<FluxTable>` in memory. Inside the callback, records still expose methods like `getTable()`, `getTime()`, `getMeasurement()`, `getField()`, `getValue()`, and `getValues()`.

### 7.2. Streaming Example Waiting for Completion

The streaming API is asynchronous. If the client is closed right after calling `query()`, the program may exit before callbacks finish. Use `CountDownLatch` or an equivalent synchronization primitive when the calling thread must await completion:

```java
import com.influxdb.client.InfluxDBClient;
import com.influxdb.client.InfluxDBClientFactory;
import com.influxdb.client.QueryApi;
import com.influxdb.query.FluxRecord;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class StreamFluxRecords {

    public static void main(String[] args) throws InterruptedException, TimeoutException {
        String url = System.getenv("INFLUX_URL");
        String token = System.getenv("INFLUX_TOKEN");
        String org = System.getenv("INFLUX_ORG");

        if (url == null || token == null || org == null) {
            throw new IllegalStateException(
                "Set INFLUX_URL, INFLUX_TOKEN and INFLUX_ORG"
            );
        }

        String flux = """
            from(bucket: "telegraf")
                |> range(start: -24h)
                |> filter(fn: (r) => r._measurement == "cpu")
                |> filter(fn: (r) => r._field == "usage_user")
                |> group(columns: ["host", "_field"])
                |> sort(columns: ["_time"])
            """;

        CountDownLatch finished = new CountDownLatch(1);

        try (InfluxDBClient client = InfluxDBClientFactory.create(
                url, token.toCharArray(), org)) {

            QueryApi queryApi = client.getQueryApi();

            queryApi.query(
                flux,
                org,
                (cancellable, record) -> {
                    Object value = record.getValueByKey("_value");
                    System.out.printf(
                        "table=%d host=%s time=%s value=%s%n",
                        record.getTable(),
                        record.getValueByKey("host"),
                        record.getTime(),
                        value
                    );
                },
                error -> {
                    System.err.println("Flux query failed: " + error.getMessage());
                    finished.countDown();
                },
                () -> {
                    System.out.println("Flux query completed");
                    finished.countDown();
                }
            );

            if (!finished.await(2, TimeUnit.MINUTES)) {
                throw new TimeoutException("Flux query did not finish in time");
            }
        }
    }
}
```

In the streaming callback, `record.getTable()` identifies the record's table index. If per-table group metadata is needed, collect tag/field values from `record.getValues()` keyed by application keys like `_measurement`, `host`, `_field`. The streaming callback does not directly supply a full `FluxTable` with `getGroupKey()` like the synchronous API.

### 7.3. Keep Callbacks Short and Controlled

Callbacks run on the response-processing thread. Avoid long blocking operations such as external HTTP calls, large file writes, or heavy computation directly inside `onNext`. If heavy processing is needed, push records onto a bounded queue processed by separate workers; enforce backpressure, error handling, and queue shutdown policies to avoid unbounded memory growth.

If only a subset of results is needed, the API passes `cancellable` so the application can cancel the query. When using cancellation, ensure exit paths and synchronization primitives are still released cleanly.

## 8. Controlling Flux Table Count with group() and pivot()

### 8.1. Keep Each Host/Measurement/Field Separate

For the application to handle each group separately, keep an explicit group key:

```flux
from(bucket: "telegraf")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "cpu")
    |> filter(fn: (r) => r._field == "usage_user" or r._field == "usage_system")
    |> group(columns: ["host", "_field"])
```

Each host and field forms its own group. Java can iterate tables and log or compute per group key.

### 8.2. Merge All Tables into One Table

If a single logical table is needed for the entire stream, use:

```flux
from(bucket: "telegraf")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "cpu")
    |> group()
    |> sort(columns: ["_time"])
```

`group()` without `columns` is equivalent to `group(columns: [])`; Flux merges input tables into one table with an empty group key. Ensure input tables have compatible schemas and consider the cost of merging large datasets. After `group()`, order is not guaranteed, so add `sort()` if chronological order is required.

### 8.3. Pivot Fields into Columns

InfluxDB typically returns fields in row form via `_field` and `_value`. If you want a time row containing `usage_user` and `usage_system` columns, use `pivot()`:

```flux
from(bucket: "telegraf")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "cpu")
    |> filter(fn: (r) =>
        r._field == "usage_user" or r._field == "usage_system"
    )
    |> pivot(
        rowKey: ["_time"],
        columnKey: ["_field"],
        valueColumn: "_value",
    )
    |> group(columns: ["host"])
    |> sort(columns: ["_time"])
```

After pivoting, each record can have individual field columns. Java reads them with `getValueByKey("usage_user")` and `getValueByKey("usage_system")`. A missing field value may be null; do not cast directly without null checks.

### 8.4. Union Does Not Mean Merging into One Table

`union()` combines input streams, but the group key still determines table partitioning. If you use `union()` to combine two measurements or two query branches, the result can still be multiple Flux tables. Apply `group()` after `union()` if you genuinely want to alter grouping structure; use `pivot()` to convert fields from rows to columns.

## 9. Converting Flux Values to Java Types

### 9.1. Safe Numeric Handling

Example:

```java
Object raw = record.getValueByKey("_value");

if (raw instanceof Number number) {
    double value = number.doubleValue();
    System.out.println("numeric value = " + value);
} else if (raw == null) {
    System.out.println("value is null");
} else {
    System.out.println("non-numeric value = " + raw);
}
```

Do not assume every `_value` is a `Double`. Integer fields may map to `Long`; boolean/string fields map to their corresponding types.

### 9.2. Timestamps and Timezones

`FluxRecord.getTime()` returns `java.time.Instant`. This is an absolute UTC point in time, not a local time string of the Java machine. When displaying to users, convert to an appropriate `ZoneId` in the presentation layer:

```java
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;

String localTime = DateTimeFormatter.ISO_LOCAL_DATE_TIME
    .withZone(ZoneId.of("Asia/Ho_Chi_Minh"))
    .format(record.getTime());
```

Keep `Instant` in the processing layer to avoid timezone and daylight saving errors when comparing, sorting, or computing intervals.

### 9.3. Reading Tags and Fields

Tags are typically columns such as `host`, `region`, `sensor_id`; fields typically appear in `_field`/`_value`. When distinguishing data:

- `record.getMeasurement()` reads `_measurement`.
- `record.getField()` reads `_field`.
- `record.getValue()` reads `_value`.
- `record.getValueByKey("host")` reads tag `host`.

If the pipeline uses `pivot()` or `keep()`/`drop()`, the result structure changes. Read the exact column names remaining after transformations rather than assuming `_field` and `_value` are always present.

## 10. Parameters, Security, and Query Correctness

### 10.1. Do Not Concatenate User Input Directly into Flux

Do not build queries by arbitrarily concatenating strings from HTTP requests, forms, or user input:

```java
// Do not do this with unvalidated input.
String flux = "from(bucket: \"" + userBucket + "\") |> range(start: -1h)";
```

If `userBucket` contains double quotes or Flux expressions, the query can break or be altered unintentionally. Use an allowlist of valid buckets/measurements/tags, validate types, and bound value ranges before building queries.

### 10.2. Parameterized Flux in the Java Client

The Java Client provides the `query(query, org, params)` overload for parameterized Flux. However, current Javadoc explicitly states these query parameters are currently only supported on InfluxDB Cloud. Do not assume that API works on every InfluxDB OSS 2.x version.

If deploying OSS 2.x, check the documentation for your exact server/client version before using it. For dynamic configuration, prefer allowlisted values and a tested Flux literal builder; do not treat naive string replacement as parameter binding.

### 10.3. Tokens and Permissions

A token used for queries needs read permission on source buckets. Do not use an admin token for read-only applications. Recommendations:

- Store tokens in a secret manager or runtime environment variables.
- Do not commit tokens to Git or print tokens in logs.
- Use HTTPS/TLS over the network.
- Grant read permission only to necessary buckets.
- Create separate tokens per application/environment so they can be revoked independently.

## 11. Common Errors and Troubleshooting

| Symptom | Common cause | Resolution |
|---|---|---|
| `tables.size()` exceeds measurement count | Group key further partitions by host/tag/field | Inspect `getGroupKey()` and columns in `group()` |
| One measurement produces multiple Flux tables | Multiple series/tag combinations or field groups | Iterate each `FluxTable`; do not map one table 1:1 to one measurement |
| Result has only one table | Query used `group()` or group key was dropped | Check `group`, `keep`, `drop`, `pivot` |
| No records in a table | Empty table or filter produced no points | Check `getRecords().isEmpty()` and time range |
| Record lacks `host` | Query dropped the column or measurement lacks that tag | Inspect schema/Flux pipeline before reading columns |
| `ClassCastException` reading `_value` | Field is not `Double` | Check `instanceof Number`, Boolean, or String |
| Synchronous query consumes high memory | `query()` loaded entire `List<FluxTable>` | Switch to streaming API |
| Streaming does not finish | Client closed or program exited before callbacks | Await `onComplete`/`onError` using a latch or equivalent |
| Callback failed without stack trace | Missing `onError` or error not logged | Supply error callback and log full cause |
| Data appears out of order | `group()` does not guarantee sort order | Add `sort(columns: ["_time"])` after `group()` |
| 401 Unauthorized | Wrong/expired token or misconfigured | Check secret and token setup |
| 403 Forbidden | Token lacks read permission on bucket | Grant least-privilege read access on source bucket |
| Flux compile error | Wrong bucket/column name, missing parenthesis, or syntax error | Test query in Data Explorer/CLI before embedding in Java |
| Query API fails against InfluxDB 3 Core | Using Java Client 2.x `/api/v2/query` for Core | Use InfluxDB 3 client and v3 query API |

## 12. Lab: Reading Multiple Flux Tables from CPU and Memory

Lab assumptions:

- InfluxDB OSS 2.x is running at `http://localhost:8086`.
- Organization is `operations`.
- Bucket `telegraf` contains CPU and memory data.
- Tag `host` identifies machines.
- CPU field `usage_user`, memory field `used_percent`.
- Token has read permission on bucket `telegraf`.

### Step 1 — Set Environment Variables

PowerShell:

```powershell
$env:INFLUX_URL = "http://localhost:8086"
$env:INFLUX_ORG = "operations"
$env:INFLUX_TOKEN = "<READ_TOKEN>"
```

Replace `<READ_TOKEN>` with an actual token in your personal terminal. Do not store this token in Java files or the repository.

### Step 2 — Run the Flux Query Standalone First

In Data Explorer or `influx query`:

```flux
from(bucket: "telegraf")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        (r._measurement == "cpu" and r._field == "usage_user") or
        (r._measurement == "mem" and r._field == "used_percent")
    )
    |> group(columns: ["_measurement", "host", "_field"])
    |> sort(columns: ["_time"])
```

Verify the query returns data before moving to Java. If a measurement is missing from the bucket, the result will not include its corresponding groups.

### Step 3 — Create the Java Class

Save the `ReadMultipleTables.java` code from Section 5.2 into a Maven/Gradle project with dependency 8.0.0 added.

### Step 4 — Run the Program

Run the class from the IDE or build tool. The program should:

1. Connect using URL/token/org.
2. Print the number of Flux tables.
3. Print group key column names and group key values.
4. Print timestamp, measurement, host, field, and value of each record.
5. Close the client upon completion.

### Step 5 — Change Grouping

Test the query with:

```flux
|> group(columns: ["host"])
```

Then test:

```flux
|> group()
```

Compare `tables.size()` and group key columns in Java. Explain why different group keys change the table count even though the underlying data is unchanged.

### Step 6 — Try Streaming

Replace the `List<FluxTable>` section with the streaming example in Section 7.2. Observe records arriving via callbacks and verify the program closes the client only after callbacks finish.

## 13. Reinforcement Exercises

### Exercise 1 — Distinguishing FluxTable and Measurement

A query filters only the `cpu` measurement, yet returns 12 `FluxTable`s. Is this necessarily an error?

**Answer:** No. Tables may be partitioned by host, field, and tag combinations in the group key. Measurement is not equivalent to a Flux table.

### Exercise 2 — Reading the Group Key

`table.getGroupKey()` returns columns `host`, `_field`, `_measurement`. To find which host the current table belongs to, where do you read?

**Answer:** Take the table's first record after verifying the list is non-empty, then call `getValueByKey("host")`. Group key metadata only gives column names.

### Exercise 3 — Choosing the Query API

A query returns millions of records. Should you use `query(flux, org)` or the streaming overload?

**Answer:** Use the streaming overload with `onNext`, `onError`, and `onComplete`; the synchronous query retains the entire `List<FluxTable>` and is not designed for large results.

### Exercise 4 — Merging Tables

To merge tables into a single logical table with an empty group key, which function is used?

**Answer:** `group()` or `group(columns: [])`. After grouping, add `sort()` if ordering is required.

### Exercise 5 — Safe Numeric Reading

`record.getValueByKey("_value")` returns `Object`. Can you cast it directly to `Double`?

**Answer:** No. The field might be `Long`, `Double`, Boolean, or String. Check the type before converting.

### Exercise 6 — Client Version

Can Java Client 2.x be used to query InfluxDB 3 Core data via `/api/v2/query`?

**Answer:** No. Use the InfluxDB 3 client and the query API supported by v3.

### Exercise 7 — Sorting After Grouping

Why does a query need `sort(columns: ["_time"])` after `group()`?

**Answer:** `group()` does not preserve data order. If the application depends on chronological order, sort explicitly after regrouping.

### Exercise 8 — Streaming Table Index

Should `record.getTable()` be stored as a long-term host ID?

**Answer:** No. It is only the table index within a single query response; group keys/tags serve as much more stable business keys.

## 14. Production Checklist

- [ ] Using the right Java Client 2.x for InfluxDB 2.x.
- [ ] Compatible dependency and JDK; the 8.0.0 example uses JDK 17+.
- [ ] URL, org, and token sourced from secure configuration.
- [ ] Token holds read-only permission on buckets being queried.
- [ ] Flux query verified in Data Explorer/CLI.
- [ ] Understood group keys and expected Flux table count.
- [ ] Using `getValueByKey()` instead of relying on column index.
- [ ] Checking for empty tables/records before reading the first record.
- [ ] Checking `Object` runtime types before casting numbers.
- [ ] Using streaming API for large queries.
- [ ] Streaming includes `onError` and `onComplete`; client closes only after processing completes.
- [ ] Adding `sort()` after `group()` if ordering is required.
- [ ] Never concatenating untrusted input directly into Flux.
- [ ] Not using Java Client 2.x to query InfluxDB 3 Core.
- [ ] Closing `InfluxDBClient` via try-with-resources.

## 15. Takeaways and References

- InfluxDB Java Client 2.x uses the v2 API and Flux; examples here pin `com.influxdb:influxdb-client-java:8.0.0`, requiring Java 17+.
- `QueryApi.query(flux, org)` returns `List<FluxTable>` synchronously; Javadoc recommends streaming for large results.
- `FluxTable` represents one table in a Flux response; `getGroupKey()` returns group key column metadata and `getRecords()` returns the table's records.
- Every record in a table shares the same values on group key columns. Read values from a record, without confusing column names with column values.
- `FluxRecord` offers `getTime()`, `getValue()`, `getValueByKey()`, `getValues()`, `getMeasurement()`, `getField()`, and `getTable()`.
- `group()` changes table partitioning; `group(columns: [])` merges the stream into one logical table. `group()` does not guarantee sort order.
- The streaming API emits each `FluxRecord` via callback along with error/completion callbacks; keep the client alive until the stream ends.
- Java Client 2.x does not query InfluxDB 3 Core data via `/api/v2/query`; use the v3 client.
- Java Client Javadoc notes parameterized Flux `Map` APIs are currently supported only on InfluxDB Cloud; check your exact server/client edition before using them.

Official references:

1. [InfluxDB Java Client — GitHub](https://github.com/influxdata/influxdb-client-java) — artifact, versions, Java requirements, and query examples.
2. [Maven Central — influxdb-client-java](https://central.sonatype.com/artifact/com.influxdb/influxdb-client-java) — Maven coordinates and published versions.
3. [QueryApi Javadoc](https://influxdata.github.io/influxdb-client-java/influxdb-client-java/apidocs/com/influxdb/client/QueryApi.html) — synchronous, streaming, and parameterized Flux signatures.
4. [FluxTable Javadoc](https://influxdata.github.io/influxdb-client-java/apidocs/com/influxdb/query/FluxTable.html) — columns, group key, and records.
5. [FluxRecord Javadoc](https://influxdata.github.io/influxdb-client-java/influxdb-client-core/apidocs/com/influxdb/query/FluxRecord.html) — reading timestamp, field, measurement, table index, and values.
6. [InfluxDB OSS 2 — Java client library](https://docs.influxdata.com/influxdb/v2/api-guide/client-libraries/java/) — Java client guide for InfluxDB 2.x.
7. [Flux data model](https://docs.influxdata.com/flux/v0/spec/data-model/) — streams, tables, records, columns, and group keys.
8. [Flux group() function](https://docs.influxdata.com/flux/v0/stdlib/universe/group/) — regrouping, merging tables, and sort-order notes.
9. [InfluxDB 3 Core — Java client library](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v2/java/) — v2 query API limitations and the client required for InfluxDB 3 Core.
