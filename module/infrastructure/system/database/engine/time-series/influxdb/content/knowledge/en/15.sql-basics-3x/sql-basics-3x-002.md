# Exploring Tables, Columns, and System Metadata

> **Chapter:** SQL Basics (3.x). **Scope:** exploring data structures in InfluxDB 3 with SQL: listing tables, inspecting columns, reading **information_schema** views, and identifying system tables. Examples use InfluxDB 3 Core/Enterprise, database **telemetry**, table **env_sensor**, tags **site**/**device_id**, and fields **temperature_c**/**humidity_pct**.

In InfluxDB 3, schema discovery follows the familiar SQL model: databases contain tables, and tables contain columns. A measurement in previous generations corresponds to a table; time, tags, and fields are exposed as columns. To understand your data before writing analytical queries, start with **SHOW TABLES**, continue with **SHOW COLUMNS**, and then use **information_schema** when you need to filter, sort, or automate metadata inspection.

## 1. Learning Objectives

After this lesson, you can:

1. Describe the relationship between databases, tables, and columns in InfluxDB 3.
2. Use **SHOW TABLES** to list tables in a database and distinguish user tables from system objects.
3. Use **SHOW COLUMNS** to inspect column names, data types, and nullability.
4. Query **information_schema.tables**, **information_schema.columns**, and related metadata views.
5. Recognize the roles of the **iox**, **system**, and **information_schema** schemas.
6. Distinguish application-written time-series data from server-provided operational metadata.
7. Use **SHOW ALL** and **information_schema.df_settings** to view the configuration of the current query session.
8. Combine metadata queries with regular SQL queries to verify schemas before analysis.
9. Identify key differences between InfluxDB 3 SQL metadata and legacy InfluxQL discovery commands.
10. Build a safe, repeatable schema discovery workflow across CLI, HTTP API, and applications.

## 2. The InfluxDB 3 Data Model

InfluxDB 3 organizes data in three levels:

```mermaid
flowchart TD
    DB["Database: telemetry"] --> USER["Schema: iox"]
    DB --> SYS["Schema: system"]
    DB --> META["Schema: information_schema"]
    USER --> T["Table: env_sensor"]
    T --> C1["time"]
    T --> C2["site, device_id"]
    T --> C3["temperature_c, humidity_pct"]
    SYS --> S1["queries / parquet_files / caches"]
    META --> M1["tables / columns / views / df_settings"]
```

| InfluxDB 3 Concept | Familiar Concept in InfluxDB 1.x/2.x | Meaning |
|---|---|---|
| Database | v2 bucket; close to v1 database + retention policy in data containment scope | Namespace holding tables |
| Table | Measurement | Group of data sharing a schema |
| Column | Time, tag key, or field key | Attribute of each row |
| Schema | Logical grouping of tables within a catalog | Separates user data from system metadata |

A time-series table typically has:

- **time**: data point timestamp, with nanosecond precision.
- **Tag columns**: string metadata describing source or context, such as site and device_id.
- **Field columns**: measured values, such as temperature, humidity, status, or counters.

Sensor table example:

| time | site | device_id | temperature_c | humidity_pct |
|---|---|---|---:|---:|
| 2026-12-07 10:00:00 UTC | hcm | s-01 | 28.4 | 65.2 |
| 2026-12-07 10:00:10 UTC | hcm | s-01 | 28.7 | 64.9 |
| 2026-12-07 10:00:00 UTC | hn | s-03 | 27.8 | 58.4 |

In InfluxDB 3, both tags and fields appear as columns when querying with SQL. Data type metadata helps reveal how values are stored; do not assume every string-typed column is a tag, because string-typed fields can also exist.

## 3. Selecting a Database Before Exploring

Metadata commands execute within the context of a specific database. With the CLI, specify the database using **--database**; with the HTTP API, pass the **db** parameter.

Example:

```bash
influxdb3 query --database telemetry --token "$INFLUX_TOKEN" "SHOW TABLES"
```

When using the HTTP Query API, the request also requires the database:

```bash
curl --get "http://localhost:8181/api/v3/query_sql" --header "Authorization: Bearer $INFLUX_TOKEN" --data-urlencode "db=telemetry" --data-urlencode "q=SHOW TABLES" --data-urlencode "format=jsonl"
```

In this example, the default InfluxDB 3 Core endpoint is localhost on port 8181. Deployment environments may use different hosts, TLS, ports, or tokens. The token must have query permission for the selected database; do not put real tokens into source code or logs.

## 4. SHOW TABLES: Listing Tables in a Database

### 4.1 Basic Syntax

```sql
SHOW TABLES
```

**SHOW TABLES** returns the list of tables and metadata objects exposed by the catalog within the database. The output typically contains these columns:

| Column | Meaning |
|---|---|
| table_catalog | Catalog containing the object |
| table_schema | Logical schema of the object |
| table_name | Name of the table or view |
| table_type | Object type, e.g., BASE TABLE or VIEW |

Abbreviated example output:

```text
table_catalog | table_schema       | table_name       | table_type
public        | iox                | env_sensor       | BASE TABLE
public        | iox                | device_status    | BASE TABLE
public        | system             | queries          | BASE TABLE
public        | system             | parquet_files    | BASE TABLE
public        | information_schema | tables           | VIEW
public        | information_schema | columns          | VIEW
public        | information_schema | views            | VIEW
public        | information_schema | df_settings      | VIEW
```

This is an illustrative example. The exact list of system tables and views depends on the version, product, and server configuration.

### 4.2 Distinguishing Data Tables from Metadata Objects

The **table_schema** column indicates which group an object belongs to:

| table_schema | Role |
|---|---|
| **iox** | Tables created by users or generated from ingested data |
| **system** | Tables providing server operational information |
| **information_schema** | Views describing SQL schemas and metadata |

Typically, sensor/metrics data tables reside in the **iox** schema. **system** holds information about the server or query execution. **information_schema** holds views for inspecting catalog structure. The **table_type** column helps separate base tables from metadata views.

Do not treat every row returned by **SHOW TABLES** as a measurement created by Telegraf. Filter by **table_schema** and **table_type** before building a list of business tables.

### 4.3 Filtering the Table List via information_schema

When you need to filter, sort, or combine metadata, query the **information_schema.tables** view:

```sql
SELECT table_catalog, table_schema, table_name, table_type
FROM information_schema.tables
WHERE table_schema = 'iox'
ORDER BY table_name;
```

This example lists only data tables in the **iox** schema, excluding metadata views and system tables. If you need to audit all objects, omit the **table_schema** condition.

### 4.4 Do Not Confuse SHOW TABLES with InfluxQL SHOW MEASUREMENTS

In InfluxDB 3, **SHOW TABLES** is a SQL statement. When invoking the CLI in InfluxQL mode, **SHOW MEASUREMENTS** is the corresponding syntax to list measurements. **SHOW TABLES** is not an InfluxQL statement.

Example:

```bash
influxdb3 query --language influxql --database telemetry --token "$INFLUX_TOKEN" "SHOW MEASUREMENTS"
```

When working with SQL 3.x, use **SHOW TABLES** and **information_schema.tables**. Do not mix syntax from the two query languages in the same statement.

## 5. SHOW COLUMNS: Inspecting a Table's Structure

### 5.1 Syntax

To view the schema of the **env_sensor** table:

```sql
SHOW COLUMNS IN env_sensor
```

InfluxDB 3 documentation also illustrates the **SHOW COLUMNS FROM table** form. Use the syntax supported by your deployed version; both forms specify the table to introspect in InfluxDB 3 SQL documentation.

The output typically includes:

| Column | Meaning |
|---|---|
| table_catalog | Catalog of the table |
| table_schema | Schema of the table |
| table_name | Table name |
| column_name | Column name |
| data_type | Data type per SQL/DataFusion |
| is_nullable | Whether the column can accept NULL |

Example:

```text
table_schema | table_name | column_name   | data_type                  | is_nullable
iox          | env_sensor | device_id     | Dictionary(Int32, Utf8)    | YES
iox          | env_sensor | humidity_pct  | Float64                    | YES
iox          | env_sensor | site          | Dictionary(Int32, Utf8)    | YES
iox          | env_sensor | temperature_c | Float64                    | YES
iox          | env_sensor | time          | Timestamp(Nanosecond,None) | NO
```

Column names and types in this example illustrate a sensor schema. Actual output depends on the Line Protocol written, schema mode, and server version.

### 5.2 Reading Data Types

Some common types:

| Displayed Type | Common Interpretation |
|---|---|
| **Timestamp(Nanosecond, None)** | Nanosecond-precision timestamp |
| **Dictionary(Int32, Utf8)** | String represented via dictionary encoding; common for tag columns |
| **Float64** | 64-bit floating-point number |
| **Int64** | 64-bit signed integer |
| **UInt64** | 64-bit unsigned integer |
| **Boolean** | True/false value |
| **Utf8** or equivalent string type | String data |

InfluxDB 3 uses column types defined by the DataFusion/Arrow query engine. Dictionary encoding is an efficient string representation, commonly seen on tags. However, do not classify tags/fields merely by guessing from column names or string types; cross-check ingest schemas and table definitions when exact distinction is required.

### 5.3 Reading is_nullable

**is_nullable** indicates whether a column can contain NULL values:

- **NO**: the schema does not allow NULL in that column.
- **YES**: the column may have no value in a row.

In the example, **time** is **NO** because every time-series row requires a timestamp. Other tags or fields may be **YES** depending on schema and data. When writing queries, use **IS NULL**/**IS NOT NULL** to check for missing values; do not substitute NULL with 0 or an empty string unless business rules require it.

## 6. information_schema.columns: Querying Detailed Metadata

**SHOW COLUMNS** is convenient for quickly inspecting a single table. When you need to filter across multiple tables or retrieve metadata for automated tooling, query the **information_schema.columns** view.

```sql
SELECT table_catalog, table_schema, table_name, column_name, data_type, is_nullable
FROM information_schema.columns
WHERE table_schema = 'iox'
  AND table_name = 'env_sensor'
ORDER BY ordinal_position;
```

Metadata columns may include **ordinal_position**, **numeric_precision**, and additional attributes depending on the view/version. To see all available metadata, use **SELECT *** during exploration; in applications, explicitly select only needed columns to reduce coupling to schema changes.

### 6.1 Listing Columns Across Multiple Tables

```sql
SELECT table_name, column_name, data_type, is_nullable
FROM information_schema.columns
WHERE table_schema = 'iox'
ORDER BY table_name, ordinal_position;
```

This query generates a schema report for the entire database. Results are ordered by table and then by column position. Use this report to detect tables missing expected columns, differing data types, or schema drift between ingest runs.

### 6.2 Searching for a Column by Name

```sql
SELECT table_name, column_name, data_type
FROM information_schema.columns
WHERE table_schema = 'iox'
  AND column_name = 'temperature_c'
ORDER BY table_name;
```

This query finds which tables contain the **temperature_c** column. It is useful when a system has many measurements/tables and an operator only knows the field name under investigation.

## 7. Schemas, Catalogs, and Other Metadata Views

Beyond **tables** and **columns**, InfluxDB 3 may expose other views in the **information_schema** schema, such as:

| View | Purpose |
|---|---|
| **information_schema.tables** | List of tables/views and schemas |
| **information_schema.columns** | Column metadata and data types |
| **information_schema.views** | Information about views |
| **information_schema.schemata** | List of schemas in the catalog |
| **information_schema.df_settings** | DataFusion session settings |

Available views may vary by version and product. Use **SHOW TABLES** to verify which objects are actually exposed in your database rather than assuming every installation shares the same list.

Example listing schemas:

```sql
SELECT *
FROM information_schema.schemata
ORDER BY schema_name;
```

Example viewing view metadata:

```sql
SELECT *
FROM information_schema.views
ORDER BY table_name;
```

When looking up specific metadata, query the corresponding view rather than scanning time-series data. **information_schema** is designed for introspection; it does not replace **iox** data tables.

## 8. System Tables: Server Operational Metadata

The **system** schema provides internal tables for viewing operational information. Depending on the InfluxDB 3 release, you may see tables such as:

| System Table | Typical Information |
|---|---|
| **system.queries** | Status and details of executed/running queries |
| **system.parquet_files** | Metadata about Parquet files storing data |
| **system.distinct_caches** | Distinct cache information |
| **system.last_caches** | Last-value cache information |
| **system.processing_engine_plugins** | Processing engine plugin metadata |
| **system.processing_engine_triggers** | Processing engine trigger metadata |

These are system metadata, not tables populated by sensors. Do not assume every system table exists in every product or version; check **SHOW TABLES** before querying.

### 8.1 Viewing Query History/Status

Example reading recent queries:

```sql
SELECT id, phase, issue_time, query_type, query_text,
       plan_duration, execute_duration, end2end_duration,
       success, running
FROM system.queries
LIMIT 10;
```

**system.queries** can provide details on query text, planning/execution durations, success status, and running state. The exact schema depends on the version. This is transient operational data; do not rely on it as a durable audit log or long-term history source.

Some distributed deployment environments may only display the state of the node/pod serving the request; results do not necessarily provide a cluster-wide view. For incident investigation, combine this metadata with logs and your environment's official monitoring tools.

### 8.2 Reading Parquet Metadata

**system.parquet_files** exposes metadata about Parquet files managed by the engine. Depending on the version, columns may describe table, size, row counts, or file info. Before writing specific queries, inspect its schema:

```sql
SELECT column_name, data_type, is_nullable, ordinal_position
FROM information_schema.columns
WHERE table_schema = 'system'
  AND table_name = 'parquet_files'
ORDER BY ordinal_position;
```

This query explicitly specifies the **system** schema, avoiding confusion between system tables and user tables in **iox**. Then select only the columns provided by the running version. Do not rely on column names from another version without verifying via metadata.

## 9. SHOW ALL and Session Configuration

**SHOW ALL** returns the options of the **current query session**:

```sql
SHOW ALL
```

You can query the corresponding view:

```sql
SELECT name, setting
FROM information_schema.df_settings
ORDER BY name;
```

Examples of DataFusion settings that may appear:

| Setting | General Meaning |
|---|---|
| **datafusion.catalog.default_catalog** | Default catalog |
| **datafusion.catalog.default_schema** | Default schema |
| **datafusion.catalog.information_schema** | Enabled/disabled state of information_schema |
| **datafusion.execution.batch_size** | Processing batch size |
| **datafusion.execution.target_partitions** | Target number of partitions for execution |
| **datafusion.execution.time_zone** | Session time zone |

Specific values depend on the version, configuration, and session. **SHOW ALL** is not a dump of the entire server configuration, not a user permission list, and does not replace administrative endpoints. Use it to understand the SQL execution environment used by the current query.

## 10. Combining Schema Discovery with Data Queries

Once you know the tables and columns, you can write SQL to read data with verified names and types:

```sql
SELECT time, site, device_id, temperature_c, humidity_pct
FROM env_sensor
WHERE time >= now() - INTERVAL '1 hour'
  AND site = 'hcm'
ORDER BY time DESC
LIMIT 100;
```

The workflow should be:

1. **SHOW TABLES** to confirm the table exists.
2. **SHOW COLUMNS IN env_sensor** to verify columns and types.
3. **information_schema.columns** for automated metadata checks if needed.
4. Only then write **SELECT** against the data table.

This approach prevents errors caused by wrong table/column names or incorrect data type assumptions. Do not treat **information_schema.columns** as containing temperature points; it only describes schemas.

## 11. Differences Between Tag, Field, and Time Seen from SQL

In InfluxDB 3, tags, fields, and time all appear as columns, yet their roles remain distinct:

| Kind | Representation in Table | Purpose |
|---|---|---|
| Time | Column **time**, nanosecond timestamp | Point timestamp and data ordering |
| Tag | String/dictionary column | Identifies source or context, e.g., site/device |
| Field | Value column | Metric, sensor reading, status, or measured attribute |

Data type metadata helps reveal actual types, though a string column could be either a tag or a string field. To verify true origin, cross-check Line Protocol write configurations or table definitions. Do not infer every string is a tag.

In InfluxDB 3 Core, a row's primary key is formed from the timestamp and tag set. Tag ordering when defining the primary key matters for the table schema; therefore, when exploring schemas, record all tag columns rather than looking only at numeric fields.

## 12. Implicit Schema vs. Explicit Schema

InfluxDB 3 Core uses **implicit schema** by default: tables and columns can be created automatically when data is first written. Hence, **SHOW TABLES** and **SHOW COLUMNS** are very useful for inspecting the actual schema after ingest.

InfluxDB 3 Enterprise supports **explicit schema** via database configuration: tables and columns are declared upfront; writes referencing undeclared tables/columns can be rejected. With explicit schemas, metadata becomes a way to verify the schema contract enforced by the system.

| Mode | General Behavior |
|---|---|
| Implicit | Tables/columns are created from written data |
| Explicit | Tables/columns must be declared per schema; writes must conform to the definition |

Do not assume every InfluxDB 3 deployment allows the same schema creation/modification workflow. Declaring or modifying schemas is an administrative task; this lesson focuses on reading and verifying existing metadata.

## 13. Schema Discovery Workflow for a New Table

Suppose Telegraf begins writing metrics into the **telemetry** database, creating the **host_metrics** table.

### Step 1 — List Tables

```sql
SHOW TABLES;
```

Confirm that **host_metrics** appears in the **iox** schema.

### Step 2 — Inspect Columns

```sql
SHOW COLUMNS IN host_metrics;
```

Note columns such as **time**, **host**, **cpu_usage**, **memory_used**. Check timestamp type, tag types, and field types.

### Step 3 — Verify with information_schema

```sql
SELECT column_name, data_type, is_nullable, ordinal_position
FROM information_schema.columns
WHERE table_schema = 'iox'
  AND table_name = 'host_metrics'
ORDER BY ordinal_position;
```

This query form can be integrated into automated schema checks.

### Step 4 — Compare Against Expectations

Example expected schema:

| Column | Expected Role | Expected Type |
|---|---|---|
| time | Timestamp | Nanosecond timestamp |
| host | Tag | String/dictionary |
| cpu_usage | Field | Float64 |
| memory_used | Field | Integer or unsigned integer |

If types differ from expectations, inspect the Line Protocol and submitted data. Do not silently cast types in queries to mask ingest mismatches before understanding the root cause.

### Step 5 — Run a Test Query

```sql
SELECT time, host, cpu_usage, memory_used
FROM host_metrics
WHERE time >= now() - INTERVAL '15 minutes'
ORDER BY time DESC
LIMIT 20;
```

If the query reports a missing column, return to Steps 2 and 3 to verify names. If no rows return, check the time range and ingest pipeline; existing metadata does not prove the table has recent data.

## 14. Metadata Discovery via CLI and HTTP API

### 14.1 CLI

List tables:

```bash
influxdb3 query --database telemetry --token "$INFLUX_TOKEN" "SHOW TABLES"
```

Inspect columns:

```bash
influxdb3 query --database telemetry --token "$INFLUX_TOKEN" "SHOW COLUMNS IN env_sensor"
```

The CLI enables quick inspection in a terminal. Use a token with appropriate query permissions and specify the right database.

### 14.2 HTTP Query API

Query metadata with SQL via **/api/v3/query_sql**:

```bash
curl --get "http://localhost:8181/api/v3/query_sql" --header "Authorization: Bearer $INFLUX_TOKEN" --data-urlencode "db=telemetry" --data-urlencode "q=SELECT table_name, column_name, data_type FROM information_schema.columns WHERE table_schema = 'iox' AND table_name = 'env_sensor' ORDER BY ordinal_position" --data-urlencode "format=jsonl"
```

**jsonl** is suitable for streaming results one JSON object per line. The Query API also supports other formats such as JSON, CSV, pretty, and Parquet depending on version. For manual inspection, pretty or JSON may be easier to read; for large datasets, choose a format suited to the client.

## 15. Troubleshooting Schema Discovery Errors

| Symptom | Possible Cause | How to Check |
|---|---|---|
| **SHOW TABLES** does not show expected table | Wrong database selected or data not yet written | Confirm **--database**/**db**, check ingest |
| Table appears but expected column is missing | Different field/tag name or schema not created yet | Run **SHOW COLUMNS**, inspect Line Protocol |
| **information_schema.columns** returns empty | Wrong **table_schema**, **table_name**, or database context | Run **SHOW TABLES**, filter with the right schema |
| Confusing **system** with data tables | Not checking **table_schema** | Distinguish **iox**, **system**, **information_schema** |
| **SHOW TABLES** fails in InfluxQL mode | Using a SQL command in InfluxQL | Switch to SQL; InfluxQL uses **SHOW MEASUREMENTS** |
| String column with unclear tag/field role | Data type alone is insufficient to determine origin | Cross-check ingest/schema configuration |
| **SHOW ALL** differs from server config | It shows query engine session settings | Use appropriate admin/config tools for server scope |
| **system.queries** lacks old history | Transient data or node-scoped | Use logs/monitoring for durable history |
| A system table does not exist | Version/product differences | Check current **SHOW TABLES** list |

## 16. Self-Check Exercises

### Exercise A — List Tables

Task: list user-created tables in the current database.

**Answer:**

```sql
SELECT table_name
FROM information_schema.tables
WHERE table_schema = 'iox'
ORDER BY table_name;
```

### Exercise B — Inspect Columns

Task: inspect the structure of the **env_sensor** table.

**Answer:**

```sql
SHOW COLUMNS IN env_sensor;
```

### Exercise C — Find a Field by Name

Task: find tables containing the **temperature_c** column.

**Answer:**

```sql
SELECT table_name, column_name, data_type
FROM information_schema.columns
WHERE table_schema = 'iox'
  AND column_name = 'temperature_c';
```

### Exercise D — Distinguish Schemas

In **SHOW TABLES** output, is a table with **table_schema = 'system'** a metrics table written by Telegraf?

**Answer:** Not by default. **system** holds server metadata/operational info; user-created tables normally reside in **iox**. Always read both schema and table type.

### Exercise E — Metadata or Data?

Does **information_schema.columns** return temperature data points or column descriptions?

**Answer:** It describes schemas: column names, data types, tables, and metadata attributes. Temperature data resides in business tables such as **iox.env_sensor**.

### Exercise F — SQL or InfluxQL?

Why does **SHOW TABLES** error when running the CLI in InfluxQL mode?

**Answer:** **SHOW TABLES** is SQL. In InfluxQL, use **SHOW MEASUREMENTS** to list measurements.

## 17. Schema Discovery Checklist

- [ ] Selected the right database before running metadata commands.
- [ ] Used **SHOW TABLES** to verify table existence.
- [ ] Checked **table_schema** and **table_type**.
- [ ] Used **SHOW COLUMNS** to inspect columns and data types.
- [ ] Used **information_schema.columns** when filtering or automation is needed.
- [ ] Distinguished **iox**, **system**, and **information_schema**.
- [ ] Checked NULLability and timestamp types before building queries.
- [ ] Did not infer tag vs. field solely from column names or string types.
- [ ] Did not confuse SQL **SHOW TABLES** with InfluxQL **SHOW MEASUREMENTS**.
- [ ] Checked the running version before relying on a specific system table.
- [ ] Did not treat **SHOW ALL** or **system.queries** as an audit log or full server configuration.
- [ ] Tokens and credentials are not written to source code or logs.

## 18. Conclusion

Schema discovery in InfluxDB 3 starts with **SHOW TABLES** to see which tables exist, followed by **SHOW COLUMNS** to inspect columns and data types. When filtering or automation is required, **information_schema.tables** and **information_schema.columns** provide SQL-queryable metadata. The **iox** schema holds user data tables, **system** provides operational server info, and **information_schema** describes catalogs and schemas. Clearly separating these three groups helps applications target the right tables, verify data contracts, and avoid confusing metadata with time-series points.

### Official Documentation

- [InfluxDB 3 Core — Explore your schema with SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/explore-schema/).
- [InfluxDB 3 Core — Information schema](https://docs.influxdata.com/influxdb3/core/reference/sql/information-schema/).
- [InfluxDB 3 Core — Use the HTTP query API](https://docs.influxdata.com/influxdb3/core/query-data/execute-queries/influxdb-v3-api/).
- [InfluxDB 3 Core — List tables](https://docs.influxdata.com/influxdb3/core/admin/tables/list/).
- [InfluxDB 3 Core — Query system data](https://docs.influxdata.com/influxdb3/core/admin/query-system-data/).
- [InfluxDB 3 Core — Get started and data model](https://docs.influxdata.com/influxdb3/core/get-started/).
- [InfluxDB 3 Core — SQL reference](https://docs.influxdata.com/influxdb3/core/reference/sql/).
