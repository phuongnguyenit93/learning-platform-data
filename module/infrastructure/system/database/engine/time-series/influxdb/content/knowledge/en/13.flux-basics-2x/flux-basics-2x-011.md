# Reading Annotated CSV and Handling Multiple Result Tables

> **Chapter:** Flux Basics (2.x). **Scope:** understand the **annotated CSV** format returned by Flux, read annotations describing data types and group keys, distinguish one result from multiple tables, and structure client-side handling of multi-table outputs. Examples use InfluxDB OSS 2.x, bucket **telemetry**, measurement **env_sensor**, tags **site**/**device_id**, and field **temperature_c**.

A Flux query does not necessarily return a single table. Data is partitioned into tables by group key; a single query can also emit multiple results via **yield()** calls. InfluxDB 2.x commonly streams Flux responses over HTTP as **annotated CSV**: standard CSV augmented with metadata rows describing column types, group key membership, and default values. To process responses accurately, clients must read both metadata and data, preserve table boundaries, and distinguish result names from table indices.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why Flux returns a stream of tables and how one query can produce multiple tables.
2. Recognize annotated CSV structure: annotation rows, headers, data rows, and table blocks.
3. Read the meaning of **#datatype**, **#group**, and **#default**.
4. Distinguish the **result** column (result name) from the **table** column (table identifier in the response).
5. Understand the relationship between **yield()**, group keys, and multiple tables in one query.
6. Read common data types and handle timestamps, empty values, and default values.
7. Write Flux queries that intentionally emit multiple results/tables.
8. Design a parser that does not rely on column order, does not confuse annotations with data rows, and does not drop tables.
9. Diagnose common bugs when clients read only the first table or coerce every value to strings.

## 2. Why Does Flux Return Multiple Tables?

Flux operates on a **stream of tables**. Each table holds rows sharing the same schema and group key. A group key is the set of columns determining which rows belong together in one table; group key column values remain constant within a table.

When reading data from a bucket, InfluxDB typically keeps series separated by measurement, field, and tag set. Consequently, a single query can return multiple tables even when reading just one measurement.

Example measurement **env_sensor** with three devices:

| site | device_id | field | Samples |
|---|---|---|---|
| hcm | s-01 | temperature_c | 28.4, 28.7 |
| hcm | s-02 | temperature_c | 29.1, 29.3 |
| hn | s-03 | temperature_c | 27.8, 28.0 |

When the group key retains **site**, **device_id**, **_measurement**, and **_field**, each corresponding combination can be represented as its own table. The result is not a single matrix containing every device together.

### 2.1 Group Keys Determine Table Boundaries

A group key is not a database table name. It is metadata describing how rows are grouped within the stream. In annotated CSV, the **#group** line indicates which columns belong to the group key.

Example:

```flux
from(bucket: "telemetry")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c"
  )
```

This query retains tags in the group key. With multiple sites and devices, the client receives multiple tables. To change how tables are partitioned, Flux can use **group()**:

```flux
from(bucket: "telemetry")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c"
  )
  |> group(columns: ["site"])
```

After **group(columns: ["site"])**, only the **site** column remains in the group key. Points from the same site are combined into the same table, even if they previously belonged to separate device series. To keep device separation intact, use **group(columns: ["site", "device_id"])**. Changing group keys alters downstream aggregate behavior, so merge tables only when analytical semantics allow.

### 2.2 One Result Can Contain Multiple Tables

This distinction is essential:

- **Result** is a result set emitted by a Flux expression; its name is typically assigned via **yield(name: "...")**.
- **Table** is an individual table inside a result, defined by a group key.
- One result can contain one table or many tables.
- One query can emit multiple results, each containing one or more tables.

Do not infer the number of results from the number of tables. Three devices can produce three tables inside the single **_result** result; two **yield()** calls can produce two differently named results, each holding multiple tables.

## 3. What Is Annotated CSV?

Annotated CSV is CSV format prepended with annotation rows before data headers. These annotations tell clients each column's data type, whether it belongs to the group key, and default values for empty cells.

Three common annotations:

| Annotation | Content | Purpose |
|---|---|---|
| **#datatype** | Data types matching column order | Cast CSV values to appropriate types |
| **#group** | true/false flags matching column order | Identify columns forming the group key |
| **#default** | Default values matching column order | Fill defaults for empty cells when declared |

An annotated CSV block typically looks like:

```csv
#datatype,string,long,dateTime:RFC3339,dateTime:RFC3339,dateTime:RFC3339,double,string,string,string
#group,false,false,true,true,false,false,true,true,true
#default,_result,,,,,,,,
,result,table,_start,_stop,_time,_value,_field,_measurement,site
,_result,0,2026-12-07T10:00:00Z,2026-12-07T11:00:00Z,2026-12-07T10:05:00Z,28.4,temperature_c,env_sensor,hcm
```

This illustrates one block containing a single data row. When multiple tables exist, annotations/headers can repeat for subsequent blocks. Clients must read CSV record by record and block by block, never assuming the entire payload has only one header row.

### 3.1 The First Column Is Empty

In the header:

```csv
,result,table,_start,_stop,_time,_value,_field,_measurement,site
```

The empty leading cell reserves the position for annotation labels. Annotation lines use the first position to write **#datatype**, **#group**, or **#default**. Data rows also leave the first cell empty. Therefore, never strip the leading column or treat every comma-leading line as blank.

Actual columns start at **result**. A parser must preserve exact column count and order in headers; never discard the first column before identifying the record kind.

### 3.2 The #datatype Annotation

**#datatype** describes the type of each column in exact header order. In the block above:

| Column | Datatype | Meaning |
|---|---|---|
| result | string | Result name |
| table | long | Table identifier in response |
| _start | dateTime:RFC3339 | Range/window start |
| _stop | dateTime:RFC3339 | Range/window stop |
| _time | dateTime:RFC3339 | Timestamp of point/result |
| _value | double | Measured value |
| _field | string | Field name |
| _measurement | string | Measurement name |
| site | string | Site tag |

Common types:

- **string**: character string.
- **long**: signed integer.
- **unsignedLong**: unsigned integer.
- **double**: floating-point number.
- **boolean**: true/false value.
- **dateTime:RFC3339**: RFC3339 timestamp.
- **dateTime:RFC3339Nano**: RFC3339 timestamp with nanosecond precision.
- **dateTime:number**: numeric timestamp formatted as specified in the response.
- **duration**: duration value.
- **base64Binary**: Base64-encoded binary data.

Exact available types depend on the schema and Flux/API version. Clients should rely on received annotations rather than guessing types from column names or a few sample rows.

Do not coerce everything to numbers or strings. For example, **28.4** in a double column is floating-point; **28** in a long column is integer; timestamps must be parsed respecting the annotation's timezone and format. Coercing everything to string can cause lexicographical comparisons instead of numeric ones or strip time precision.

### 3.3 The #group Annotation

**#group** has one boolean flag per column:

- **true**: the column is part of the group key.
- **false**: the column is not part of the group key.

In the example, **_start**, **_stop**, **_field**, **_measurement**, and **site** are group key columns. Within one table, their values do not change between rows. **_time** and **_value** vary per point; they are not in the group key.

The **#group** line is how clients discover table structure. Do not infer group keys solely from tag names: a **group()** call can alter group keys before serialization.

### 3.4 The #default Annotation

**#default** supplies per-column default values. Example:

```csv
#datatype,string,long,double,string
#group,false,false,false,true
#default,_result,,,
,result,table,_value,_field
,_result,0,28.4,temperature_c
```

In this example, the **result** column has default **_result**. If the `result` cell in a data row is empty, the client can apply that default value. Columns with an empty default represent missing/null values according to format semantics; never automatically replace empty cells with 0.

When parsing, keep default metadata per block and apply it by position. Never carry defaults from an earlier block into a later block if the later block provides different annotations.

## 4. Reading Headers and Data Rows Properly

### 4.1 Header Defines the Schema

A header is a row beginning with an empty cell followed by column names:

```csv
,result,table,_time,_value,_field,_measurement,site
```

Use the header to map positions to column names. Never assume **_time** is always column four or **_value** is always column five; schemas can add/drop columns or change ordering.

### 4.2 A Data Row Is a CSV Record

Example:

```csv
,_result,0,2026-12-07T10:05:00Z,28.4,temperature_c,env_sensor,hcm
```

Mapping by header:

| Column | Value |
|---|---|
| result | _result |
| table | 0 |
| _time | 2026-12-07T10:05:00Z |
| _value | 28.4 |
| _field | temperature_c |
| _measurement | env_sensor |
| site | hcm |

The first cell is not a point field. It is the annotation column and remains empty in data rows.

### 4.3 Commas and Quotes in CSV

CSV has quoting rules. A string value may contain commas or quotes and be escaped per standard CSV rules. Therefore:

- Never use **split(",")** to split rows.
- Use your programming language's standard CSV library.
- Preserve empty cells; never filter out empty fields within a row.
- Read logical CSV records rather than assuming one record always spans one physical line; quoted CSV fields may contain newlines.
- Handle CRLF/LF and encoding as supported by the CSV parser.

A standard CSV parser handles commas inside quoted strings, doubled quotes, and embedded newlines far more reliably than manual string splitting.

## 5. Multiple Tables in One Annotated CSV

A single response can contain multiple tables. When group keys differ, Flux serializes each table as a block with corresponding metadata/headers. For instance, two different sites produce two tables under **_result**:

```csv
#datatype,string,long,dateTime:RFC3339,dateTime:RFC3339,dateTime:RFC3339,double,string,string,string
#group,false,false,true,true,false,false,true,true,true
#default,_result,,,,,,,,
,result,table,_start,_stop,_time,_value,_field,_measurement,site
,_result,0,2026-12-07T10:00:00Z,2026-12-07T11:00:00Z,2026-12-07T10:05:00Z,28.4,temperature_c,env_sensor,hcm
,_result,0,2026-12-07T10:00:00Z,2026-12-07T11:00:00Z,2026-12-07T10:10:00Z,28.7,temperature_c,env_sensor,hcm
#datatype,string,long,dateTime:RFC3339,dateTime:RFC3339,dateTime:RFC3339,double,string,string,string
#group,false,false,true,true,false,false,true,true,true
#default,_result,,,,,,,,
,result,table,_start,_stop,_time,_value,_field,_measurement,site
,_result,1,2026-12-07T10:00:00Z,2026-12-07T11:00:00Z,2026-12-07T10:05:00Z,27.8,temperature_c,env_sensor,hn
,_result,1,2026-12-07T10:00:00Z,2026-12-07T11:00:00Z,2026-12-07T10:10:00Z,28.0,temperature_c,env_sensor,hn
```

In this example:

- Both tables belong to result **_result**.
- **table=0** and **table=1** distinguish the two tables in the illustrative response.
- The **site** column is in the group key, so each table holds one site value.
- Rows sharing a group key sit inside the same table.
- Each block includes annotations/headers describing its table schema and group key.

Never treat **table=0** as a device ID or a stable identifier across queries. It is merely a response-scoped table identifier. For business identifiers, use actual data columns such as **site**, **device_id**, measurement, and timestamp.

### 5.1 Multiple Tables Do Not Mean Multiple Yields

A Flux query:

```flux
from(bucket: "telemetry")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c"
  )
```

can return many tables due to group keys even without an explicit **yield()** call. The default result is typically named **_result**.

With multiple devices, clients see multiple tables within the same result. To emit an additional analytical output, add another pipeline branch ending with **yield(name: "...")**.

## 6. Multiple Results via yield()

### 6.1 Naming Results

**yield()** emits a branch's output and assigns a result name:

```flux
from(bucket: "telemetry")
  |> range(start: -1h)
  |> filter(fn: (r) => r._field == "temperature_c")
  |> yield(name: "temperature_samples")
```

In annotated CSV, this name appears in the **result** column. Without an explicit name, the default result is typically **_result**. Result names help clients distinguish outputs with different semantics, such as raw samples, hourly means, or alerts.

### 6.2 Two Results, Each Potentially Having Multiple Tables

Example using one data source to emit two different groupings:

```flux
base =
  from(bucket: "telemetry")
    |> range(start: -6h)
    |> filter(fn: (r) =>
      r._measurement == "env_sensor" and
      r._field == "temperature_c"
    )

base
  |> group(columns: ["site"])
  |> yield(name: "by_site")

base
  |> group(columns: ["site", "device_id"])
  |> yield(name: "by_device")
```

The output has two results:

| result | Group Key After group() | Meaning |
|---|---|---|
| by_site | site | One table per site |
| by_device | site, device_id | One table per site and device combination |

With 3 sites, result **by_site** can contain 3 tables. If each site has 20 devices, result **by_device** can contain 60 tables. Table counts depend on actual data and group keys, never hard-coded in the client.

### 6.3 Example Response with Multiple Results

The illustrative excerpt below shows one table from **by_site** and one table from **by_device**. In actual responses, each table can have multiple rows and full metadata:

```csv
#datatype,string,long,dateTime:RFC3339,double,string,string,string
#group,false,false,false,false,false,false,true
#default,by_site,,,,,,
,result,table,_time,_value,_field,_measurement,site
,by_site,0,2026-12-07T10:05:00Z,28.4,temperature_c,env_sensor,hcm
#datatype,string,long,dateTime:RFC3339,double,string,string,string,string
#group,false,false,false,false,false,false,true,true
#default,by_device,,,,,,,
,result,table,_time,_value,_field,_measurement,site,device_id
,by_device,1,2026-12-07T10:05:00Z,28.4,temperature_c,env_sensor,hcm,s-01
```

The **result** column distinguishes **by_site** from **by_device**; the **table** column distinguishes tables within the response. In **by_site**, only **site** belongs to the group key; in **by_device**, both **site** and **device_id** belong to the group key. This example is abbreviated for clarity; actual queries may retain additional tag columns depending on group keys.

## 7. Safely Parsing Annotated CSV

### 7.1 Block-Stateful Processing

Never parse an entire response using a single fixed header. Use a standard CSV parser and track block state:

1. Read the next CSV record.
2. If column 0 is **#datatype**, store the datatype list for the upcoming block.
3. If column 0 is **#group**, store the group key flag list.
4. If column 0 is **#default**, store the default value list.
5. If the record is a header (column 0 empty, followed by **result**, **table**), finalize the previous block and start a new schema.
6. If the record is a data row, map values according to the active header.
7. Upon encountering a new block or end of stream, finalize the current block with its matching annotations.

Annotations must stay bound to their matching header/table block. Whenever schema changes across tables, the parser must update metadata before mapping subsequent rows.

### 7.2 Parser Pseudocode

This is illustrative pseudocode, not a complete production parser:

```text
annotations = {}
columns = []
current_table = none

for row in csv_reader(response_stream):
    if not row:
        continue

    if row[0] == "#datatype":
        finish(current_table)
        current_table = none
        annotations = {"datatype": row[1:]}
    elif row[0] == "#group":
        annotations["group"] = row[1:]
    elif row[0] == "#default":
        annotations["default"] = row[1:]
    elif row[0] == "" and row[1:3] == ["result", "table"]:
        columns = row[1:]
        current_table = new_table(
            columns,
            copy(annotations)
        )
    elif current_table exists and row[0] == "":
        values = row[1:]
        add_row(current_table, zip(columns, values))

finish(current_table)
```

In real implementations, add column-count validation, CSV error checks, schema-mismatch guards, default application, type casting per **#datatype**, unexpected EOF handling, and memory cleanup. Never use a parser assuming every table has identical column counts.

### 7.3 Mapping Columns by Name

Suppose the header is:

```csv
,result,table,_time,_value,_field,_measurement,site,device_id
```

Map each row into a record by column name instead of indexing fixed positions such as **row[4]** for `_value` across every response. When schemas add columns, column order can shift; mapping by header name keeps clients resilient.

### 7.4 Applying Datatype and Default

For each column:

- Look up the datatype at the matching index in **#datatype**.
- Look up the default at the matching index in **#default**, if any.
- If the cell is empty and a non-empty default exists, apply the default per format rules.
- If the cell is empty and no default exists, preserve a null/missing representation per the client's data contract.
- Cast according to datatype, e.g., `long` to integer, `double` to float, `boolean` to boolean, `dateTime` to timezone-aware datetime.
- Do not treat **result** or **table** as sensor data; they are response metadata.

In particular, RFC3339 timestamps must preserve their timezone. Never parse a UTC timestamp and strip timezone info so the client misinterprets it as local time.

## 8. Handling Group Keys and Multiple Tables in Applications

### 8.1 Iterating Every Table

Clients must process every table in the response:

```text
for result in response.results:
    for table in result.tables:
        process(result.name, table.group_key, table.rows)
```

This is how application-layer processing is structured: iterate results first, then tables. Exact object names and structures depend on the SDK; when reading raw annotated CSV, your parser should construct an equivalent representation.

### 8.2 Do Not Merge Tables Without Checking Group Keys

Two tables may share measurement and field while differing by site or device. Merging rows while discarding group keys can cause dashboards to mix devices together, rendering indistinguishable series. Retain tag columns and result/table info until business logic determines how to aggregate.

If the goal is a site-wide total, run **group()** intentionally in Flux and recognize that the new group key changes aggregate meaning. Do not merely strip tag columns on the client and pretend the data was grouped.

### 8.3 Do Not Depend on Table Index

The **table** column is useful for maintaining table boundaries within a single response. However, that index is not a durable ID for a series, device, or site. Table ordering can change as data or group keys change. Use group keys and business tags as identifiers; use **result + table** strictly to identify blocks within the current response.

### 8.4 Handling Empty Results

A result may contain no data rows when filters match nothing. Clients should distinguish:

- Valid response where a result has no tables/data rows.
- Table/header present with zero rows.
- HTTP error or Flux execution error.
- Parser error due to invalid schema/annotations.

Never synthesize a row with **_value=0** to substitute for an empty result. Having no temperature samples does not mean temperature equals 0.

## 9. Calling the Query API and Receiving Annotated CSV

The InfluxDB OSS 2.x Query API accepts Flux scripts and can return annotated CSV. Example sending a query from a file:

```bash
curl --request POST "http://localhost:8086/api/v2/query?org=plant-ops" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: application/vnd.flux" \
  --header "Accept: application/csv" \
  --data-binary @query.flux
```

In this example:

- **POST /api/v2/query** is the InfluxDB 2.x query endpoint.
- **Content-Type: application/vnd.flux** specifies that the body is a Flux script.
- **Accept: application/csv** requests CSV output.
- **Authorization: Token** uses a token with read access to the queried bucket.
- The response contains annotations and table blocks for client parsing.

This example simply illustrates where annotated CSV appears in the client flow. Annotation and table structures are described above; never treat the response as a flat single-header CSV.

## 10. Choosing a Processing Approach: Raw CSV vs. SDK

| Approach | When Suitable | Things to Watch |
|---|---|---|
| Raw annotated CSV | Custom HTTP integrations, interchange file storage, protocol debugging | Must parse annotations, repeated headers, datatypes, defaults, and all tables |
| InfluxDB client SDK | Applications in languages with official SDK support | Verify SDK preserves `result`/`table`/group keys and required types |
| CSV export for users | Downloading reports or manual inspection | May need flattening to a single table; must decide how multiple tables are handled |
| DataFrame/analytics layer | Analysis with data tooling | Keep `result`/group key columns or attach metadata before concatenating tables |

When using an SDK, do not assume the SDK always returns a single DataFrame. Check the SDK API to see how to iterate `FluxTable`, `FluxRecord`, result names, and group keys. Some SDKs expose per-table or per-record callbacks; clients must keep reading until the stream finishes.

## 11. When Multiple Tables Must Be Flattened into One Table

Sometimes downstream consumers only accept a single table. Before flattening, verify schemas are compatible and identify which identifying columns must be retained.

Safe procedure:

1. Keep the **result** column to distinguish `yield` branches.
2. Keep group key columns or materialize them explicitly as data columns.
3. Verify each table's schema; never blindly concatenate tables with different column sets without rules.
4. Normalize data types according to annotations.
5. Fill null/default values according to semantics.
6. Add source columns such as result name or group label if flattening erases table boundaries.
7. Only then concatenate rows and sort by timestamp.

For example, concatenating per-site tables into a DataFrame with columns **result**, **site**, **_time**, **_value**. Dropping **site** leaves you unable to tell which location a temperature came from. Dropping **result** risks mixing raw data with aggregated data.

Never flatten results with different meanings (such as raw samples and hourly means) into the same **_value** column without keeping the result label or a distinguishing classification column.

## 12. Common Mistakes When Handling Annotated CSV

| Symptom | Cause | Fix |
|---|---|---|
| Only the first table appears | Parser stops after the first header/data block | Read until stream end and recognize repeated headers |
| Columns are shifted | Stripped empty leading column or split on commas | Use a CSV parser and preserve empty fields |
| All values become strings | Ignored `#datatype` | Cast types per annotation |
| Timestamps shifted by timezone | Parsed RFC3339 and dropped timezone | Preserve timezone/UTC in datetime objects |
| Empty cells turn into 0 | Parser defaults every null to zero | Apply `#default`; otherwise preserve null |
| Two devices accidentally merged | Stripped group key/tags when flattening | Retain tags and group keys downstream |
| Confusing table count with result count | Treating each table as a separate `yield` | Group by `result` first, then `table` |
| Only reading one `yield` branch | Client reads only the first result | Iterate through all results |
| Later tables have wrong schema | Used one fixed header for all blocks | Read annotations/headers per block |
| Table ID changes between queries | Used table index as business key | Use tags/group keys as stable identifiers |

## 13. Practice: Generating and Reading Multiple Tables

**Context:** Bucket **telemetry** holds 6 hours of temperature data. Produce two views: results by site and results by device.

### Step 1 — Create Two Results from One Source

```flux
base =
  from(bucket: "telemetry")
    |> range(start: -6h)
    |> filter(fn: (r) =>
      r._measurement == "env_sensor" and
      r._field == "temperature_c"
    )

base
  |> group(columns: ["site"])
  |> yield(name: "by_site")

base
  |> group(columns: ["site", "device_id"])
  |> yield(name: "by_device")
```

### Step 2 — Inspect Annotated CSV

When running the query with **Accept: application/csv**, look for:

- Annotation blocks **#datatype**, **#group**, **#default**.
- Headers containing **result** and **table** columns.
- Rows carrying result name **by_site** or **by_device**.
- Group key flags on **site** and **device_id** changing between the two branches.

### Step 3 — Count Tables Per Result

Iterate the entire response, group by **result**, and count distinct tables. Expected output:

| Result | Expected Table Count | Meaning |
|---|---|---|
| by_site | One table per site with data | Compare across locations |
| by_device | One table per site/device pair with data | Compare devices within sites |

Exact table counts depend on actual data in the 6-hour window. Never hard-code table count to 2 just because the query has two **yield()** calls.

### Step 4 — Verify Types and Timestamps

For each block, confirm:

- **_time** is parsed from **dateTime:RFC3339** preserving timezone.
- **_value** is parsed as **double** or the block's actual datatype.
- **result** is kept to distinguish the two branches.
- **table** is used strictly to identify tables within the response.
- **site** and **device_id** remain intact when matching devices.

### Step 5 — Export Report

If the report requires one flat table, keep columns **result**, **site**, **device_id**, **_time**, **_value** and concatenate only schema-compatible tables. If the report needs two separate sheets, export **by_site** and **by_device** into separate datasets to preserve analytical meaning.

## 14. Self-Check Exercises

### Exercise A — Reading Annotations

In annotated CSV, what does **#datatype** describe?

**Answer:** the data type of each column in header order; clients use it to cast values to proper types.

### Exercise B — Group Keys

If **#group** marks the **site** column as `true`, what does that indicate?

**Answer:** `site` is part of the group key; all rows within the same table share the same `site` value.

### Exercise C — Results and Tables

A query has result **_result** and table IDs 0, 1, 2. Can you conclude the query has three yields?

**Answer:** No. This can be a single result containing three tables created by the group key.

### Exercise D — Multiple Yields

A query has **yield(name: "by_site")** and **yield(name: "by_device")**. What must the client do?

**Answer:** read all results, distinguish them by result name, and iterate every table inside each result.

### Exercise E — Empty Cells

If a CSV cell is empty, can you automatically convert it to 0?

**Answer:** No. Check the column's **#default**; if there is no default, preserve a null/missing state per the client contract.

### Exercise F — Parsers

Why should you not use **split(",")** to parse an annotated CSV line?

**Answer:** quoted values can contain commas, quotes, or newlines; a standard CSV parser handles quoting and preserves exact field boundaries.

### Exercise G — Table Index

Should you use **table=0** as a long-term stored device ID?

**Answer:** No. The table index identifies a table only within a response; use tags such as `site`/`device_id` or stable business keys.

## 15. Client Implementation Checklist

- [ ] Use a standard CSV parser instead of splitting lines on commas.
- [ ] Detect annotations and headers for every block.
- [ ] Store **#datatype**, **#group**, and **#default** per block.
- [ ] Map values by column name rather than fixed positional indices.
- [ ] Apply datatypes and defaults; preserve nulls accurately.
- [ ] Parse timestamps with appropriate timezone and precision.
- [ ] Iterate all results and tables through the end of the response stream.
- [ ] Distinguish result names from table indices.
- [ ] Preserve group keys/tags when merging or exporting data.
- [ ] Never use table indices as long-term business identifiers.
- [ ] Validate schemas before flattening multiple tables.
- [ ] Handle empty responses, HTTP errors, Flux errors, and parser errors separately.

## 16. Conclusion

Annotated CSV carries both data and the metadata required to interpret Flux output: **#datatype** describes column types, **#group** describes group keys, and **#default** specifies default values. The **result** column distinguishes outputs emitted via **yield()**, while **table** identifies tables within the response. One result can hold many tables due to group keys; one query can produce multiple results, each with multiple tables. Clients must read block by block, use a standard CSV parser, cast types per annotations, and preserve tags/group keys during processing. Following these practices prevents missing tables, accidental merging of devices, and corrupted timestamps or null values.

### Official Documentation

- [InfluxDB OSS 2.x — Annotated CSV](https://docs.influxdata.com/influxdb/v2/reference/syntax/annotated-csv/).
- [InfluxDB OSS 2.x — Query data with Flux](https://docs.influxdata.com/influxdb/v2/query-data/).
- [InfluxDB OSS 2.x — Query API](https://docs.influxdata.com/influxdb/v2/api/query-data/).
- [Flux — Group keys](https://docs.influxdata.com/flux/v0/get-started/data-model/).
- [Flux — yield()](https://docs.influxdata.com/flux/v0/stdlib/universe/yield/).
- [Flux — group()](https://docs.influxdata.com/flux/v0/stdlib/universe/group/).
