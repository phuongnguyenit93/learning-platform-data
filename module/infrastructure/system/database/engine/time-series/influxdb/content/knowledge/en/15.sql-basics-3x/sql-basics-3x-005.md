# Quoted Identifiers, Aliases, and Special Column Names

> **Chapter: SQL Basics (3.x).** This lesson belongs to the `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` module on organizing and querying time-series data in InfluxDB. It focuses on **InfluxDB 3 Core** SQL syntax when database object, measurement/table, tag key, or field key names have mixed case, hyphens, spaces, dots, or collide with SQL keywords. The lesson also covers aliasing output columns, reading post-alias column names accurately, and avoiding confusion between SQL rules and InfluxQL or Line Protocol.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **identifiers** from **literals** (data values) in SQL queries.
2. Use double quotes `"..."` to reference tables/columns containing special characters, spaces, keywords, or requiring case sensitivity.
3. Explain why identifiers are not wrapped in single quotes like string literals.
4. Explain the difference between unquoted identifiers and quoted identifiers in InfluxDB 3 Core SQL.
5. Use aliases with `AS 'alias'` syntax or a string literal placed directly after an expression in `SELECT`.
6. Distinguish result column aliases from stored InfluxDB field/tag names.
7. Combine special column names with `WHERE`, arithmetic, aggregate functions, and `GROUP BY`.
8. Diagnose common errors from mismatched quotes, wrong casing, duplicate aliases, or missing column names.
9. Distinguish InfluxDB 3 Core SQL quoting rules from InfluxQL and Line Protocol escaping rules.

## 2. Identifiers and Literals Are Two Different Components

In SQL, a query uses identifiers to name data objects and literals to represent data values.

| Component | Meaning | Example |
|---|---|---|
| Table identifier | Measurement/table name | `"sensor-data"` |
| Column identifier | Field, tag, or time column name | `"temperature-c"`, `"site-name"` |
| Alias | Display name of a column in results | `'average temperature'` |
| String literal | String value used for comparison | `'hcm'`, `'Kitchen'` |
| Timestamp literal | Point-in-time value | `'2026-12-07T00:00:00Z'` |
| Numeric literal | Numeric value | `28.5`, `100` |

Example:

```sql
SELECT "temperature-c", "site-name"
FROM "sensor-data"
WHERE "site-name" = 'hcm'
  AND "temperature-c" >= 30.0
```

Read the statement according to each token's role:

- `"sensor-data"` is the table name.
- `"temperature-c"` and `"site-name"` are column names.
- `'hcm'` is a string tag value.
- `30.0` is a numeric field value.

Double quotes and single quotes cannot be swapped arbitrarily. In InfluxDB 3 Core SQL, **double quotes enclose identifiers; single quotes enclose string literals**.

## 3. Identifier Quoting Rules in InfluxDB 3 Core

InfluxDB 3 Core uses the Apache Arrow DataFusion SQL engine. The SQL reference recommends enclosing identifiers in double quotes even when names look simple.

### 3.1. Double Quotes for Table and Column Names

Example without special characters:

```sql
SELECT time, host, temperature_c
FROM sensor_environment
```

Example with hyphens:

```sql
SELECT "temperature-c", "site-name"
FROM "sensor-data"
```

Hyphens carry meaning in SQL expressions; without double quotes around the column name, the parser may interpret `-` as subtraction instead of part of an identifier.

Example with spaces:

```sql
SELECT "water temperature", "buoy location"
FROM buoy
```

Example with dots:

```sql
SELECT "cpu.usage", "memory.available"
FROM "host-metrics"
```

A dot inside a quoted identifier is part of the column name. Without quotes, a dot is typically parsed as a separator between a table qualifier and a column name.

### 3.2. Identifiers Starting with a Digit

If a column name starts with a number, quote it:

```sql
SELECT "1h", "2nd_sensor"
FROM "sensor-data"
```

This references an existing column. Query quoting rules do not authorize creating tables/databases whose names violate naming restrictions during data writes or database creation.

### 3.3. SQL Keywords Used as Column Names

Keywords such as `SELECT`, `FROM`, `WHERE`, `GROUP`, `ORDER`, `BY`, `LIMIT`, `CASE`, and `AS` have syntactic meaning. If an existing schema uses a keyword as a field/tag name, quote it:

```sql
SELECT "order", "group", "select"
FROM "application-metrics"
WHERE "group" = 'checkout'
```

Do not write:

```sql
-- Likely to be parsed as keywords or syntactic clauses.
SELECT order, group
FROM application-metrics
```

Avoid naming new fields/tags after keywords. Quoting is a workaround for querying schemas that already have such names, not a reason to create hard-to-read schemas intentionally.

### 3.4. Mixed-Case Names

InfluxDB 3 Core distinguishes quoted names from unquoted names:

- **Unquoted** identifiers are resolved case-insensitively.
- **Quoted** identifiers are resolved case-sensitively.
- If a measurement has two fields `ph` and `pH`, an unquoted identifier `pH` may match both.
- Use `"pH"` to reference field `pH` precisely; use `"ph"` to reference field `ph`.

Example:

```sql
-- Select exact field pH with uppercase H.
SELECT "pH"
FROM "Water"

-- Select exact field ph in lowercase.
SELECT "ph"
FROM "Water"
```

If you write `SELECT pH FROM Water`, the query may match multiple columns sharing the same letters in different cases. Quote identifiers when a schema has mixed-case names or to keep queries unambiguous as new fields are added.

### 3.5. Practical Rule: Quote Consistently

Some queries can run with unquoted identifiers if names are simple. However, InfluxDB 3 Core documentation recommends always quoting identifiers. A consistent style helps:

- Avoid errors when names contain hyphens, dots, or keywords.
- Preserve exact casing.
- Minimize surprises between queries written today and queries as schemas evolve.
- Make it visually clear to readers what is a column name versus a string value.

Consistent style example:

```sql
SELECT
    "time",
    "host",
    "usage_idle"
FROM "host-metrics"
WHERE "environment" = 'production'
  AND "time" >= '2026-12-07T00:00:00Z'
ORDER BY "time" DESC
LIMIT 100
```

## 4. Single Quotes: String Literals and Timestamp Literals

### 4.1. String Literals Are Always Values, Never Column Names

Example:

```sql
SELECT "temperature-c"
FROM "sensor-data"
WHERE "site-name" = 'hcm'
```

`'hcm'` is a tag value. Writing `"hcm"` tells SQL it is an identifier/column named `hcm`, not a text string.

Common incorrect query:

```sql
-- Wrong: 'temperature-c' is a string literal, not a column reference.
SELECT 'temperature-c'
FROM "sensor-data"
```

That query does not read the `temperature-c` field; it selects a constant string. Correct form:

```sql
SELECT "temperature-c"
FROM "sensor-data"
```

### 4.2. Timestamps Are Also Literals

RFC3339 or RFC3339-like timestamp values are enclosed in single quotes:

```sql
SELECT "time", "temperature-c"
FROM "sensor-data"
WHERE "time" >= '2026-12-07T00:00:00Z'
  AND "time" <  '2026-12-08T00:00:00Z'
```

Do not quote Unix epoch integers as strings. To convert an integer Unix nanosecond epoch into a timestamp, cast using supported SQL syntax, e.g.:

```sql
SELECT 1796601600000000000::TIMESTAMP
```

### 4.3. Distinguishing Tag Values from Tag Names

A tag key might be named `site-name`, and its tag value `hcm`. Write:

```sql
SELECT "site-name", "temperature-c"
FROM "sensor-data"
WHERE "site-name" = 'hcm'
```

Do not wrap tag values in double quotes expecting the parser to treat them as strings. Nor wrap tag keys in single quotes.

## 5. Special Column Names in Time-Series Data

In InfluxDB 3 Core, measurements are exposed as SQL tables; timestamps, tags, and fields appear as columns. Consequently, tag/field names in the schema become identifiers that must be accurately referenced in SQL queries.

### 5.1. Field Keys with Hyphens

Line protocol can express field keys with hyphens without SQL-style quoting in write syntax:

```text
sensor-data,site-name=hcm temperature-c=28.4 1796601600000000000
```

When querying with SQL, use double quotes:

```sql
SELECT "temperature-c"
FROM "sensor-data"
WHERE "site-name" = 'hcm'
```

Do not confuse unquoted hyphenated keys in Line Protocol with SQL double quotes. Each syntax has its own rules.

### 5.2. Field Keys with Dots or Spaces

If an existing schema has fields like `cpu.usage` or `water temperature`, reference the exact name in double quotes:

```sql
SELECT
    "cpu.usage",
    "water temperature"
FROM "host-metrics"
WHERE "host-name" = 'web-01'
```

Do not write `cpu.usage` unquoted when referring to a single column. An unquoted dot can be interpreted as a qualifier separator.

### 5.3. Unicode Names

The SQL reference permits quoting identifiers containing Unicode. Documentation examples include column names with spaces; InfluxDB 3 naming restrictions also describe UTF-8 support in table/tag/field names depending on identifier kind.

Example querying a field with a Vietnamese name in an existing schema:

```sql
SELECT "nhiệt độ"
FROM "cam-bien"
WHERE "khu vực" = 'hcm'
```

When designing new schemas, prefer simple, stable names compatible across all clients/connectors. Unicode names may be convenient to read in some tools, but check encoding support across write clients, query clients, CSV/JSON consumers, and dashboards.

### 5.4. Caution with System Names and Reserved Prefixes

System columns like `time` have special meaning in InfluxDB. Do not create new tags or fields that collide with system columns. Naming restrictions also warn that prefixes such as `_` and `iox_` may be reserved for internal use.

If you encounter a column starting with an underscore, verify whether it is a system column or user data before aliasing, joining, or consuming it in an application. Do not arbitrarily rename or assume every `_`-prefixed column is an ordinary field.

## 6. Aliases: Renaming Columns in SELECT Results

Aliases assign readable names to expressions or fields in the **result set**. An alias does not rename fields/tags stored in InfluxDB.

### 6.1. InfluxDB 3 Core SQL Alias Syntax

InfluxDB 3 Core SQL documentation supports placing a string literal immediately after an identifier in `SELECT`, or using `AS`:

```sql
-- With AS:
SELECT
    temp AS 'temperature',
    hum AS 'humidity'
FROM home

-- Without AS:
SELECT
    temp 'temperature',
    hum 'humidity'
FROM home
```

Both forms are equivalent per InfluxDB 3 Core documentation. Using `AS` is usually easier to read when a query has many columns or expressions.

### 6.2. Aliasing Columns with Special Characters

You can double-quote the input identifier and assign a string-literal alias:

```sql
SELECT
    "temperature-c" AS 'temperature_c',
    "humidity (%)" AS 'humidity_pct',
    "site-name" AS 'site'
FROM "sensor-data"
```

- `"temperature-c"` is the stored field name.
- `'temperature_c'` is the display alias in the result.
- `"humidity (%)"` is an identifier with spaces and parentheses.
- `'humidity_pct'` is the new column label for clients.

Aliases help API consumers, dashboards, or file exports receive stable, cleaner column names than the raw names.

### 6.3. Aliasing Expressions and Aggregate Functions

Aliases are especially useful for calculated expressions:

```sql
SELECT
    AVG("temperature-c") AS 'avg_temperature_c',
    MAX("temperature-c") AS 'peak_temperature_c',
    MIN("temperature-c") AS 'lowest_temperature_c'
FROM "sensor-data"
WHERE "time" >= '2026-12-07T00:00:00Z'
  AND "time" <  '2026-12-08T00:00:00Z'
```

Without aliases, result column names may be auto-generated expression strings that are awkward to consume. Aliases give downstream code short, consistent labels.

### 6.4. Aliases with Spaces, Units, or Unicode

Because aliases are string literals, you can use human-readable labels:

```sql
SELECT
    AVG("temperature-c") AS 'Nhiệt độ trung bình (°C)',
    MAX("temperature-c") AS 'Nhiệt độ cao nhất (°C)'
FROM "sensor-data"
WHERE "time" >= now() - INTERVAL '1 day'
```

For dashboards or UIs, aliases with units help readers understand values immediately. However, if aliases are accessed as keys in code, labels with spaces/Unicode can be harder to handle. You can choose machine-friendly aliases like `avg_temperature_c` in the API and let the presentation layer render localized labels.

### 6.5. Aliases Do Not Alter the Source Schema

Example:

```sql
SELECT
    "temperature-c" AS 'temperature_c'
FROM "sensor-data"
```

The returned result has a column named `temperature_c`. However, the `sensor-data` table still has field key `temperature-c`. Subsequent queries reading the source table must still reference `"temperature-c"` unless data is rewritten into a new schema via a separate operation.

Do not treat aliasing as a schema migration, field rename, or mutation of stored data.

### 6.6. Choosing Stable, Unique Aliases

When aliasing multiple columns:

- Follow a consistent convention, e.g., snake_case for APIs.
- Avoid giving two expressions the same alias.
- Include units when names could be ambiguous.
- Do not pick an alias that collides with another column name in the same result if clients need unambiguous access.
- Verify exact output column names in CSV/JSON before updating dashboards.

Example:

```sql
SELECT
    "host-name" AS 'host',
    "cpu-usage" AS 'cpu_usage_pct',
    "memory-used" AS 'memory_used_bytes'
FROM "host-metrics"
WHERE "time" >= now() - INTERVAL '15 minutes'
```

## 7. Qualified Table and Column Names

When querying multiple tables or joining, qualifiers specify which source a column belongs to. DataFusion SQL supports table aliases using standard SQL syntax.

Example:

```sql
SELECT
    m."cpu-usage" AS 'cpu_usage_pct',
    m."host-name" AS 'host'
FROM "host-metrics" AS m
WHERE m."time" >= now() - INTERVAL '15 minutes'
```

Here `m` is a table alias; `m."cpu-usage"` is a quoted column in that table. If a column name contains dots, hyphens, or matches a keyword, still quote the column identifier part.

Do not confuse a table alias with an output column alias:

| Component | Example | Role |
|---|---|---|
| Table alias | `FROM "host-metrics" AS m` | Short name to reference a table within the query. |
| Column alias | `m."cpu-usage" AS 'cpu_usage_pct'` | Column name in the result set. |

If a query reads only a single table and needs no qualifier, you can omit the table alias for brevity.

## 8. Combining Special Identifiers with WHERE, GROUP BY, and ORDER BY

Column names must be quoted consistently everywhere they appear, not only in `SELECT`.

### 8.1. WHERE

```sql
SELECT
    "time",
    "temperature-c" AS 'temperature_c'
FROM "sensor-data"
WHERE "site-name" = 'hcm'
  AND "temperature-c" >= 30.0
  AND "time" >= now() - INTERVAL '6 hours'
```

In `WHERE`:

- `"site-name"` is an identifier.
- `'hcm'` is a string literal.
- `"temperature-c"` is an identifier.
- `30.0` is a numeric literal.
- `"time"` is the timestamp column; `now() - INTERVAL '6 hours'` is a time expression.

### 8.2. GROUP BY

```sql
SELECT
    "site-name",
    AVG("temperature-c") AS 'avg_temperature_c'
FROM "sensor-data"
WHERE "time" >= now() - INTERVAL '1 day'
GROUP BY "site-name"
```

Identifiers are quoted in `GROUP BY` just as in `SELECT`. Aliases in `SELECT` name outputs; in this example, `GROUP BY` references the original column `"site-name"`.

### 8.3. ORDER BY

```sql
SELECT
    "host-name" AS 'host',
    MAX("cpu-usage") AS 'peak_cpu_pct'
FROM "host-metrics"
WHERE "time" >= now() - INTERVAL '1 hour'
GROUP BY "host-name"
ORDER BY peak_cpu_pct DESC
LIMIT 10
```

The example above sorts by the `peak_cpu_pct` alias in the result. If an alias or identifier contains special characters, prefer simple output names or reference the expression/column per supported SQL engine syntax. When high client compatibility is needed, pick machine-friendly aliases and verify the query on your exact Core version.

## 9. Distinguishing SQL Quoting from InfluxQL and Line Protocol

InfluxDB 3 Core supports both SQL and InfluxQL, but alias rules between the two languages are not identical.

### 9.1. InfluxDB 3 Core SQL vs. InfluxDB 3 Core InfluxQL

| Component | SQL 3 Core | InfluxQL 3 Core |
|---|---|---|
| Identifier | Uses `"identifier"` | Uses `"identifier"` |
| String literal | Uses `'value'` | Uses `'value'` |
| Alias | `AS 'alias'` or string literal after expression | `AS alias`, quote alias as identifier if needed |
| Case sensitivity | Unquoted: insensitive; quoted: sensitive | Identifiers follow InfluxQL rules, case-sensitive |
| Query engine | Apache Arrow DataFusion SQL | InfluxQL engine |

SQL example:

```sql
SELECT temp AS 'temperature label'
FROM home
```

InfluxQL example:

```sql
SELECT temp AS "temperature label"
FROM home
```

Do not copy alias syntax from InfluxQL into SQL just because both query InfluxDB 3 Core. Verify the endpoint and query language.

### 9.2. SQL Quoting Is Not Line Protocol Escaping

When writing data with Line Protocol, character escaping rules differ from SQL:

```text
sensor-data,site-name=hcm temperature-c=28.4 1796601600000000000
```

In Line Protocol, certain characters such as commas, equals signs, and spaces require backslash escaping depending on position (table, tag key/value, field key). When querying with SQL, table/column names are wrapped in double quotes.

Do not add SQL quotes inside Line Protocol when trying to write an identifier. Line Protocol has its own rules; writing literal quote characters as part of a name can make quotes part of the stored name rather than query syntax.

### 9.3. Naming Restrictions Still Apply When Quoting

Quoting identifiers helps the parser recognize existing names; it does not bypass restrictions when creating databases/tables or writing tags/fields. For example:

- Database names have their own character restrictions and do not accept spaces or dots by default.
- Table, tag key, and field key names have system naming rules and limits.
- Prefixes such as `_` or `iox_` may be reserved for system use.
- Seeing spaces or dots in query examples does not mean every write form is valid for new writes.

Before designing a new schema, check naming restrictions for your InfluxDB 3 Core version and verify Line Protocol rules. For existing data or data ingested from compatible sources, use double quotes properly to query it.

## 10. Complete Example: Querying Sensors with Special Column Names

Suppose the `sensor-data` table has columns:

| Column Name | Role | Illustrative Type |
|---|---|---|
| `time` | Timestamp | Timestamp |
| `site-name` | Tag | String |
| `device-id` | Tag | String |
| `temperature-c` | Field | Float |
| `humidity_pct` | Field | Float |
| `pH` | Field | Float |

Goal: retrieve the 100 latest points at site HCM and rename outputs for a dashboard:

```sql
SELECT
    "time" AS 'timestamp',
    "site-name" AS 'site',
    "device-id" AS 'device',
    "temperature-c" AS 'temperature_c',
    "humidity_pct" AS 'humidity_pct',
    "pH" AS 'ph_value'
FROM "sensor-data"
WHERE "site-name" = 'hcm'
  AND "time" >= now() - INTERVAL '24 hours'
ORDER BY "time" DESC
LIMIT 100
```

The query uses:

- Double quotes for table and column identifiers.
- Single quotes for tag value `'hcm'`.
- Machine-friendly aliases for output names.
- A timestamp range to bound the data.
- `ORDER BY` and `LIMIT` to sort and cap results.

The original `pH` field name is accurately referenced via quoting; output alias `ph_value` saves the application from handling mixed casing.

## 11. Complete Example: System Metrics and Expression Aliases

Suppose the `host-metrics` table contains `host-name`, `cpu-usage[%]`, and `memory.used[bytes]` (special column names already present in the schema and queryable).

```sql
SELECT
    "host-name" AS 'host',
    AVG("cpu-usage[%]") AS 'avg_cpu_usage_pct',
    MAX("memory.used[bytes]") AS 'peak_memory_bytes'
FROM "host-metrics"
WHERE "time" >= now() - INTERVAL '1 hour'
GROUP BY "host-name"
ORDER BY avg_cpu_usage_pct DESC
LIMIT 20
```

This example shows:

- Identifiers containing hyphens, square brackets, and dots are quoted.
- Aliases do not need to retain the special characters of field names.
- `GROUP BY` references the original tag key.
- `ORDER BY` uses a simple output alias for sorting.

If your actual schema does not permit or does not contain these field names, replace them with names verified from your schema. The example only demonstrates syntax for querying special column names; quoting does not create nonexistent columns.

## 12. Reading and Processing Results in Applications

Aliases affect column names in the result set, so downstream code must read the declared aliases.

Example:

```sql
SELECT
    "temperature-c" AS 'temperature_c',
    "site-name" AS 'site'
FROM "sensor-data"
WHERE "time" >= now() - INTERVAL '15 minutes'
```

If the response is CSV, the header may be:

```csv
temperature_c,site
28.4,hcm
28.7,hcm
```

If the response is JSON, object keys are also based on output column names/aliases per the response format. Clients should not assume keys match raw field names when a query aliases them.

Application checklist:

1. Synchronize alias names between SQL and client DTOs/models.
2. When changing an alias, update dashboards, CSV parsers, and contract tests.
3. Avoid duplicate aliases in the same SELECT.
4. Use stable aliases instead of relying on auto-generated expression names.
5. Verify UTF-8 encoding if aliases contain Vietnamese or Unicode characters.
6. Verify exact output column names against the endpoint and response format in use.

## 13. Building Dynamic SQL Without Breaking Identifiers

If a dashboard lets users pick a metric, never concatenate user-supplied strings directly as column names. Identifiers are part of query syntax; parameter binding is generally for predicate **values**, not arbitrary table/column substitution.

Use a backend mapping:

```python
FIELD_MAP = {
    "temperature": '"temperature-c"',
    "humidity": '"humidity_pct"',
    "ph": '"pH"',
}

requested_metric = request.args.get("metric", "")
column = FIELD_MAP.get(requested_metric)

if column is None:
    raise ValueError("Unsupported metric")

# column can only be an identifier from the server-managed allowlist.
query = (
    f"SELECT {column} AS 'metric_value' "
    'FROM "sensor-data" '
    'WHERE "site-name" = $site '
    'AND "time" >= $start_time'
)
```

Here:

- `column` comes from a constant server allowlist, not raw input.
- `$site` and `$start_time` are data values; use parameter binding where supported by the API.
- Alias `'metric_value'` is a server-controlled output label.

This combines an identifier allowlist with parameterized queries. Never write a helper that blindly quotes arbitrary user input and assume it is safe; validate that the name belongs to the allowed schema and user permissions.

## 14. Common Errors and Troubleshooting

| Symptom | Common Cause | Resolution |
|---|---|---|
| `column not found` | Misspelling or wrong casing of a quoted identifier | Check schema, match exact spelling and quotes. |
| `syntax error near - ` | Hyphenated field name left unquoted | Use `"temperature-c"`. |
| Result contains a constant string instead of field values | Single quotes used around column name | Change `'temperature-c'` to `"temperature-c"`. |
| Query matches multiple similarly named fields | Unquoted identifier resolved case-insensitively | Use `"pH"` or `"ph"`. |
| `expected identifier` or parser error on `order` | Reserved keyword used as column without quotes | Use `"order"`. |
| Dotted column name parsed as qualifier | Dot left unquoted | Use `"cpu.usage"`. |
| Alias missing from response | Incorrect alias syntax or client reading raw column name | Use `AS 'alias'`, verify response header/schema. |
| Alias with spaces unreadable by code | Client accesses key with wrong name | Use machine-friendly aliases or access exact key. |
| InfluxQL-style alias fails in SQL | Copied `AS "alias"` from InfluxQL | In Core SQL, use `AS 'alias'` per SQL docs. |
| Identifier quoted properly but write still fails | Name violates ingest/creation naming restrictions | Check naming restrictions and Line Protocol, not just query quoting. |
| JSON request fails after adding double quotes | Query string not JSON-escaped | Use a JSON serializer or client library. |
| Dynamic query broken or injection risk | Raw identifier concatenated from request | Use allowlists for identifiers and bind parameters for values. |

### 14.1. Small Test Suite for Identifiers

On a test schema containing `temperature-c`, `pH`, `order`, and `site-name`, test one by one:

```sql
-- 1. Hyphenated name.
SELECT "temperature-c" FROM "sensor-data"

-- 2. Mixed-case name.
SELECT "pH" FROM "sensor-data"

-- 3. Name colliding with keyword.
SELECT "order" FROM "sensor-data"

-- 4. Special tag key and string literal.
SELECT "site-name" FROM "sensor-data"
WHERE "site-name" = 'hcm'

-- 5. Output alias.
SELECT "temperature-c" AS 'temperature_c'
FROM "sensor-data"
```

Compare each query's output against the actual schema. Do not guess column names solely from measurement names or documentation examples.

## 15. Naming Principles for New Schemas

Even though SQL can quote many identifiers, new schemas should still be easy to query and broadly compatible.

1. Use lowercase and underscores, e.g., `temperature_c`, `device_id`.
2. Avoid spaces, dots, quotes, and SQL keywords in new names.
3. Avoid distinguishing names solely by case such as `ph` and `pH`.
4. Do not reuse system column names like `time` for tags/fields.
5. Avoid system-reserved prefixes like `_` or `iox_`.
6. Choose tag/field names with clear units, e.g., `temperature_c`, `latency_ms`, `bytes_sent`.
7. Maintain consistent conventions across Telegraf, applications, and dashboards.
8. Use aliases for presentation labels rather than altering schemas just to look pretty on one report.

Quoting is a necessary skill for reading existing schemas, while good naming conventions keep most queries free of special-case workarounds.

## 16. Practice Exercises with Solutions

### Exercise 1 — Choose the Right Quotes

Schema has table `sensor-data`, field `temperature-c`, tag `site-name`, and tag value `hcm`.

**Question:** write a query retrieving temperature at site HCM.

**Solution:**

```sql
SELECT "temperature-c"
FROM "sensor-data"
WHERE "site-name" = 'hcm'
```

Identifiers use double quotes; tag values use single quotes.

### Exercise 2 — Querying a Mixed-Case Field

Measurement has both `ph` and `pH` fields. You want only the `pH` field.

**Solution:**

```sql
SELECT "pH"
FROM "Water"
```

Unquoted identifiers may match names differing by case; quote to select accurately.

### Exercise 3 — Aliasing an Expression

Compute average `temperature-c` and name the output `avg_temperature_c`.

**Solution:**

```sql
SELECT AVG("temperature-c") AS 'avg_temperature_c'
FROM "sensor-data"
WHERE "time" >= now() - INTERVAL '1 day'
```

Aliases rename columns only in the result set, not the original field.

### Exercise 4 — Reserved Keyword as Field Name

Schema has field `order`. What is wrong with this query?

```sql
SELECT order FROM "application-metrics"
```

**Answer:** `order` may be parsed as a keyword. Quote the identifier:

```sql
SELECT "order"
FROM "application-metrics"
```

### Exercise 5 — SQL vs. InfluxQL Aliasing

You are writing SQL for InfluxDB 3 Core and write:

```sql
SELECT temp AS "temperature label"
FROM home
```

**Answer:** this is identifier/InfluxQL-style alias quoting, not the alias syntax documented for Core SQL. Use:

```sql
SELECT temp AS 'temperature label'
FROM home
```

### Exercise 6 — Identifier or Literal?

Query:

```sql
SELECT 'site-name', "temperature-c"
FROM "sensor-data"
```

**Question:** does the first column read the `site-name` tag?

**Answer:** no. `'site-name'` is a string literal. To read the tag, use `"site-name"`.

### Exercise 7 — Does an Alias Rename the Stored Field?

Query:

```sql
SELECT "temperature-c" AS 'temperature_c'
FROM "sensor-data"
```

**Answer:** no. `temperature_c` is only the column name in the result. The underlying field in the table remains `temperature-c`.

## 17. Pre-Application Query Checklist

- [ ] Confirmed the query runs as InfluxDB 3 Core SQL.
- [ ] Distinguished identifiers from string/numeric/timestamp literals.
- [ ] Table and column identifiers are double-quoted where needed.
- [ ] Did not wrap table or column names in single quotes.
- [ ] Mixed-case names are quoted accurately.
- [ ] Names with hyphens, spaces, dots, or special characters are quoted.
- [ ] Reserved keywords are quoted or renamed in the schema.
- [ ] Special column names are verified to exist in the schema.
- [ ] Aliases use `AS 'alias'` per Core SQL.
- [ ] Aliases are unique, stable, and client-friendly.
- [ ] Clients read output names by alias rather than assuming original field names.
- [ ] Did not confuse aliases with schema renames/migrations.
- [ ] Did not copy InfluxQL alias syntax into SQL.
- [ ] Did not confuse SQL quoting with Line Protocol escaping.
- [ ] Dynamic identifiers are mapped via allowlist; dynamic values are parameterized when supported by the API.
- [ ] Verified CSV/JSON responses and UTF-8 encoding on the target Core version.

## 18. Conclusion

In InfluxDB 3 Core SQL, double quotes `"..."` specify identifiers, while single quotes `'...'` represent string literals. This distinction is vital for fields/tags containing hyphens, dots, spaces, SQL keywords, or mixed case. Proper quoting helps the parser resolve exact object names and avoids mistaking column names for expressions or string values.

Aliases use `AS 'alias'` to give result columns readable names; aliases do not rename stored fields/tags. Always distinguish SQL from InfluxQL and Line Protocol since each language has its own quoting/escaping rules. For new schemas, favor short, consistent, lowercase-and-underscore names; use quoting to query existing special names accurately and aliases to deliver clean result sets to applications.

## Official InfluxData References

1. InfluxDB 3 Core — *SQL reference documentation*, identifiers, quoting, literals, and reserved keywords: https://docs.influxdata.com/influxdb3/core/reference/sql/
2. InfluxDB 3 Core — *Perform a basic SQL query*, special column names and alias fields/tags: https://docs.influxdata.com/influxdb3/core/query-data/sql/basic-query/
3. InfluxDB 3 Core — *Naming restrictions and conventions*, table/tag/field names, case sensitivity, and reserved prefixes: https://docs.influxdata.com/influxdb3/core/reference/naming-restrictions/
4. InfluxDB 3 Core — *Line protocol reference*, escaping special characters when writing data: https://docs.influxdata.com/influxdb3/core/reference/line-protocol/
5. InfluxDB 3 Core — *InfluxQL basic query*, InfluxQL alias syntax: https://docs.influxdata.com/influxdb3/core/query-data/influxql/basic-query/
6. InfluxDB 3 Core — *InfluxQL quotation*, identifiers and string literals in InfluxQL: https://docs.influxdata.com/influxdb3/core/reference/influxql/quoting/
7. InfluxDB 3 Core — *Troubleshoot InfluxQL errors*, errors from single-quoting identifiers and reserved keywords: https://docs.influxdata.com/influxdb3/core/query-data/influxql/troubleshoot/
