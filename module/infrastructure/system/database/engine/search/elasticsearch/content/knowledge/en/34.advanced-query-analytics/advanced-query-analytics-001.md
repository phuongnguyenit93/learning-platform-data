# Elasticsearch SQL and the Tabular Data Approach

Elasticsearch stores data as JSON documents inside an index or data stream. Elasticsearch's native query language is Query DSL, but many analytics, operations, and BI teams are accustomed to working with tables, columns, and `SELECT` statements. Elasticsearch SQL provides an SQL-like interface to read Elasticsearch data in rows and columns, as well as to filter, sort, group, and aggregate data.

Elasticsearch SQL runs inside the cluster and translates SQL statements into appropriate search or aggregation queries. You can send statements through the REST API, or use the SQL CLI, JDBC, or ODBC to connect analytics tools. SQL helps users familiar with relational databases access document data faster while still leveraging Elasticsearch's search and analytics capabilities.

It is important to understand the data model accurately: an index does not become a full relational database just because it can be queried with SQL. Elasticsearch SQL is a tabular read interface with its own syntax subset and limitations. It does not provide relational transactions, foreign keys, general-purpose joins, or write statements such as `INSERT`, `UPDATE`, or `DELETE`.

## 1. Thinking in Tabular Data in Elasticsearch

Elasticsearch SQL maps the document structure to familiar SQL concepts:

| SQL Concept | Elasticsearch Concept | Meaning |
|---|---|---|
| Database/catalog | Cluster | Holds the indices and data being queried |
| Table | Index, alias, or data stream | The document source read in the `FROM` clause |
| Row | Document | A JSON record in an index |
| Column | Field | An attribute in the mapping/document |
| Column type | Field type in mapping | Defines how values are stored, searched, and represented |
| Document identifier | Document `_id` | Identifies a document within an index; does not automatically become a relational primary key or a unique constraint across multiple indices |
| Aggregation | Elasticsearch aggregation | Computes bucketed statistics or metrics across a document set |

Example of an order document:

```json
{
  "order_id": "O-1001",
  "customer_id": "C-001",
  "status": "paid",
  "created_at": "2026-11-01T08:30:00Z",
  "total_amount": 1290000,
  "items_count": 2,
  "product_name": "Tai nghe Bluetooth chống ồn X200"
}
```

In the tabular view, this document corresponds to a row; `order_id`, `customer_id`, `status`, `created_at`, `total_amount`, and the other fields correspond to columns.

There are several important differences compared to an RDBMS:

- The mapping describes field types and search structure. A document can be missing fields or contain `null` values; Elasticsearch does not require every document to have all fields like a table with `NOT NULL`.
- An index can contain documents with different structures if the mapping allows dynamic fields. When querying multiple indices with a pattern, Elasticsearch SQL requires identical mappings to build a unified table schema.
- A field can contain multiple values. The mapping does not explicitly declare whether a field is scalar or an array, so Elasticsearch SQL has certain limitations when reading multi-valued fields.
- Object and nested are document structures, not directly equivalent to child tables with foreign keys.
- Elasticsearch SQL currently supports one table in the `FROM` clause of a `SELECT` statement. You should not expect multi-table joins as in relational database management systems.

## 2. How Does Elasticsearch SQL Differ from ES|QL?

Elasticsearch has multiple query languages serving different goals. Both Elasticsearch SQL and ES|QL can analyze data, but their syntax and pipeline organization differ.

| Criterion | Elasticsearch SQL | ES|QL |
|---|---|---|---|
| Syntax style | SQL-like: `SELECT ... FROM ... WHERE ...` | Pipeline with `FROM`, `WHERE`, `STATS` commands chained with pipe symbols |
| Approach | Tables, rows, columns, SQL expressions | Pipeline of data-transformation commands |
| Common queries | Filtering, sorting, grouping, aggregating, BI/JDBC/ODBC | Filtering, enriching, evaluating, stats, chained command processing |
| Interfaces | REST `_sql`, SQL CLI, JDBC, ODBC | REST `_query`, ES|QL editor, and supported clients |
| Learning goal | Use familiar SQL to read Elasticsearch data | Learn Elasticsearch's dedicated analytics language |

Example of the same idea—filtering paid orders:

```sql
SELECT order_id, total_amount
FROM "orders-sql-lab"
WHERE status = 'paid'
LIMIT 10
```

```text
FROM orders-sql-lab
| WHERE status == "paid"
| KEEP order_id, total_amount
| LIMIT 10
```

The two examples above belong to two different languages. Their endpoints, syntax, data types, and capabilities also differ. This lesson focuses on Elasticsearch SQL, specifically its tabular query interface and how to connect SQL tools.

## 3. Preparing Mappings Suitable for Tabular Queries

Elasticsearch SQL relies on the mapping to determine columns, data types, and the ability to filter, sort, or aggregate. Designing the mapping upfront helps SQL queries work properly and avoids queries that cannot execute on the chosen field type.

### 3.1. Choosing Field Types by Purpose

| Need | Commonly Used Field Type | Usage in SQL |
|---|---|---|
| Order ID, status, tenant, category | `keyword` | Exact comparison, `GROUP BY`, `ORDER BY` |
| Content requiring full-text search | `text` | Use `MATCH()` or `QUERY()` functions |
| Numeric values, quantities | `integer`, `long`, `double`, `scaled_float` | Range, sort, `SUM`, `AVG`, `MIN`, `MAX` |
| Timestamps | `date`, `date_nanos` | Range filtering, date/time functions, and histograms |
| Boolean flags | `boolean` | Conditions `= TRUE` or `= FALSE` |
| IP addresses | `ip` | Filtering and retrieving IP values in supported cases |
| Object | `object` | Accessing sub-fields by path |
| Nested object | `nested` | Accessing sub-fields within Elasticsearch SQL's supported limits |

In Elasticsearch SQL, an Elasticsearch `date` field is typically represented by the SQL `DATETIME` type. Types like `object` and `nested` are represented close to `STRUCT`; not every Elasticsearch field type has a corresponding SQL type.

### 3.2. Distinguishing `text` and `keyword`

A string typically has two usage patterns:

- Full-text search requires an analyzer to split the string into tokens. A `text` field serves this purpose.
- Exact comparison, sorting, and aggregation require intact values. A `keyword` field serves this purpose.

A mapping often uses multi-fields to index the same string both ways:

```http
PUT /products-sql-lab
{
  "mappings": {
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "product_name": {
        "type": "text",
        "fields": {
          "raw": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      },
      "brand": {
        "type": "keyword"
      },
      "price": {
        "type": "scaled_float",
        "scaling_factor": 100
      }
    }
  }
}
```

In Elasticsearch SQL, when an exact comparison on a `text` field is needed, the engine can automatically locate an appropriate `keyword` multi-field and use it. For example, the condition `product_name = 'Tai nghe Bluetooth X200'` can be translated into a query against `product_name.raw`.

For full-text queries, use `MATCH(product_name, 'tai nghe bluetooth')`. Do not use `fielddata` to turn `text` into a sortable/aggregatable field if the mapping can provide an appropriate `keyword` multi-field.

Note: SQL does not support `keyword` fields configured with a `normalizer` in certain contexts. If you need to run SQL queries on exact strings, check the mapping and field type limitations before designing.

### 3.3. Doc Values and `_source`

Sorting and aggregation require per-document access to field values. Elasticsearch typically uses `doc_values` for that purpose. `keyword`, numeric, date, and many other field types usually have doc values enabled by default.

If doc values are disabled on a field, SQL queries may be unable to sort or aggregate on that field. Similarly, SQL retrieves column values through the Search API `fields` parameter; if `_source` is disabled or a field lacks a supported retrieval method, results may not be readable as expected.

For SQL queries frequently used for reporting, verify the mapping, doc values, and source storage settings before putting the index into production.

## 4. Exploring Tables and Columns

Before writing queries, identify the index names, fields, and data types. Elasticsearch SQL provides familiar metadata commands:

```sql
SHOW CATALOGS;
SHOW TABLES;
SHOW FUNCTIONS;
DESCRIBE TABLE "orders-sql-lab";
SHOW COLUMNS FROM "orders-sql-lab";
```

| Command | Purpose |
|---|---|
| `SHOW CATALOGS` | List queryable catalogs/clusters |
| `SHOW TABLES` | List indices, aliases, or table sources visible to SQL |
| `SHOW COLUMNS` | List a table's columns and data types |
| `DESCRIBE TABLE` | Inspect detailed column structure of a table |
| `SHOW FUNCTIONS` | Discover supported SQL functions |

Index names containing hyphens, dots, or special characters should be enclosed in double quotes:

```sql
DESCRIBE TABLE "orders-sql-lab";
```

`FROM` can point to a specific index, alias, data stream, or pattern. For example:

```sql
SELECT order_id, status
FROM "orders-2026.*"
LIMIT 20;
```

When using a pattern across multiple indices, the matched concrete indices must have identical mappings so that SQL can build a unified table schema. If mappings differ—even differing types for a field with the same name—SQL may reject the query.

## 5. Creating a Practice Dataset

The hands-on section uses an orders index. The mapping explicitly declares data types so SQL statements can filter, sort, and aggregate.

```http
PUT /orders-sql-lab
{
  "mappings": {
    "properties": {
      "order_id": {
        "type": "keyword"
      },
      "customer_id": {
        "type": "keyword"
      },
      "status": {
        "type": "keyword"
      },
      "created_at": {
        "type": "date"
      },
      "total_amount": {
        "type": "scaled_float",
        "scaling_factor": 100
      },
      "items_count": {
        "type": "integer"
      },
      "product_name": {
        "type": "text",
        "fields": {
          "raw": {
            "type": "keyword",
            "ignore_above": 256
          }
        }
      }
    }
  }
}
```

Ingest several documents using the Bulk API:

```http
POST /orders-sql-lab/_bulk?refresh=true
{"index":{"_id":"O-1001"}}
{"order_id":"O-1001","customer_id":"C-001","status":"paid","created_at":"2026-11-01T08:30:00Z","total_amount":1290000,"items_count":2,"product_name":"Tai nghe Bluetooth chống ồn X200"}
{"index":{"_id":"O-1002"}}
{"order_id":"O-1002","customer_id":"C-002","status":"pending","created_at":"2026-11-02T10:15:00Z","total_amount":450000,"items_count":1,"product_name":"Sạc USB-C 65W"}
{"index":{"_id":"O-1003"}}
{"order_id":"O-1003","customer_id":"C-001","status":"paid","created_at":"2026-11-02T14:20:00Z","total_amount":2490000,"items_count":1,"product_name":"Tai nghe Bluetooth chống ồn X300"}
{"index":{"_id":"O-1004"}}
{"order_id":"O-1004","customer_id":"C-003","status":"cancelled","created_at":"2026-11-03T09:00:00Z","total_amount":199000,"items_count":3,"product_name":"Cáp sạc USB-C"}
{"index":{"_id":"O-1005"}}
{"order_id":"O-1005","customer_id":"C-002","status":"paid","created_at":"2026-11-04T11:45:00Z","total_amount":890000,"items_count":1,"product_name":"Bàn phím cơ"}
{"index":{"_id":"O-1006"}}
{"order_id":"O-1006","customer_id":"C-004","status":"paid","created_at":"2026-11-05T16:10:00Z","total_amount":1750000,"items_count":2,"product_name":"Tai nghe Bluetooth chống ồn X200"}
```

Verify the mapping before querying:

```http
GET /orders-sql-lab/_mapping
```

## 6. Writing Basic SELECT Statements

### 6.1. Selecting Required Columns

`SELECT` retrieves the columns to display. Avoid `SELECT *` in reporting queries because it may read more fields than necessary.

```sql
SELECT order_id, customer_id, status, total_amount
FROM "orders-sql-lab"
LIMIT 10;
```

Assign aliases to expressions so result column names are easy to read:

```sql
SELECT
  order_id,
  total_amount AS amount_vnd,
  items_count AS quantity
FROM "orders-sql-lab"
ORDER BY amount_vnd DESC
LIMIT 5;
```

Elasticsearch SQL also supports expressions in the `SELECT` list, for example:

```sql
SELECT
  order_id,
  total_amount,
  total_amount * 0.1 AS estimated_tax
FROM "orders-sql-lab"
LIMIT 10;
```

### 6.2. Filtering with WHERE

`WHERE` filters individual documents before aggregation:

```sql
SELECT order_id, status, total_amount
FROM "orders-sql-lab"
WHERE status = 'paid'
  AND total_amount >= 1000000
ORDER BY total_amount DESC;
```

Commonly used conditions:

```sql
SELECT order_id, created_at, total_amount
FROM "orders-sql-lab"
WHERE created_at >= '2026-11-01'
  AND created_at < '2026-12-01'
  AND status IN ('paid', 'pending')
  AND total_amount BETWEEN 400000 AND 2000000
ORDER BY created_at DESC;
```

Elasticsearch SQL supports comparison operators, logical operators, `IN`, `BETWEEN`, `IS NULL`, `IS NOT NULL`, and the expressions listed in the SQL documentation. Check data types and conversions before comparing dates, numbers, or strings.

### 6.3. String Filtering with LIKE

`LIKE` uses string patterns where `%` represents zero or more characters and `_` represents a single character:

```sql
SELECT order_id, product_name
FROM "orders-sql-lab"
WHERE product_name LIKE 'Tai nghe%';
```

`LIKE` operates on exact values (typically `keyword` or a keyword multi-field). If a field only has `text` without an appropriate exact sub-field, the query may fail to execute.

`RLIKE` supports regular expressions, but complex patterns can be resource-intensive. For content search, prefer full-text predicates `MATCH()` or `QUERY()` instead of trying to emulate full-text search with `LIKE`/`RLIKE`.

## 7. Full-Text Search and Relevance in SQL

Elasticsearch SQL does not only filter by exact values. It also provides full-text search functions to leverage Elasticsearch's analyzers and relevance scoring.

### 7.1. MATCH

`MATCH(field, text)` performs a match-style search on a field:

```sql
SELECT order_id, product_name
FROM "orders-sql-lab"
WHERE MATCH(product_name, 'tai nghe chống ồn');
```

You can search across multiple text fields and apply boosts. The example below assumes an `articles` index has two fields, `title` and `summary`, both mapped for full-text search:

```sql
SELECT article_id, title, SCORE() AS relevance
FROM articles
WHERE MATCH('title^3,summary', 'distributed systems')
ORDER BY SCORE() DESC
LIMIT 10;
```

The `^3` boost gives the `title` field a higher weight than `summary` in the multi-field query. Additional options such as `operator`, `fuzziness`, and `minimum_should_match` can be passed according to the supported `MATCH` variants.

### 7.2. QUERY

`QUERY()` accepts Elasticsearch's `query_string` syntax. It is useful when you need to specify fields explicitly or use advanced query syntax:

```sql
SELECT order_id, product_name, SCORE() AS relevance
FROM "orders-sql-lab"
WHERE QUERY('product_name.raw:Tai* OR product_name:bluetooth')
ORDER BY SCORE() DESC;
```

`QUERY()` is powerful and flexible, but query string input must be controlled. If passing user-supplied input directly into a query string, handle escaping and restrict allowed syntax and queryable fields. Do not broaden search permissions simply because users can write their own query strings.

### 7.3. SCORE

`SCORE()` returns the `_score` of results in a full-text search context:

```sql
SELECT
  SCORE() AS relevance,
  order_id,
  product_name
FROM "orders-sql-lab"
WHERE MATCH(product_name, 'tai nghe bluetooth')
ORDER BY SCORE() DESC;
```

The `_score` value serves to rank relevance within that query. You should not treat it as a probability score or compare it directly across two different queries to draw conclusions about search quality.

## 8. Aggregating Data with GROUP BY and HAVING

Elasticsearch SQL translates aggregate operations into Elasticsearch aggregations. Common aggregate functions include:

- `COUNT(*)`: number of documents.
- `COUNT(field)`: number of values counted according to the function's rules.
- `SUM(field)`: sum.
- `AVG(field)`: average.
- `MIN(field)` and `MAX(field)`: minimum/maximum value.
- Other statistical functions such as `STDDEV_POP`, `VAR_POP`, `PERCENTILE`, and those listed in `SHOW FUNCTIONS`.

### 8.1. Counting Orders by Status

```sql
SELECT
  status,
  COUNT(*) AS order_count
FROM "orders-sql-lab"
GROUP BY status
ORDER BY order_count DESC;
```

### 8.2. Total Revenue by Customer

```sql
SELECT
  customer_id,
  COUNT(*) AS order_count,
  SUM(total_amount) AS total_revenue,
  AVG(total_amount) AS average_order_value
FROM "orders-sql-lab"
WHERE status = 'paid'
GROUP BY customer_id
ORDER BY total_revenue DESC;
```

### 8.3. Filtering Groups with HAVING

`WHERE` filters documents before grouping; `HAVING` filters groups after aggregates are computed:

```sql
SELECT
  customer_id,
  COUNT(*) AS paid_orders,
  SUM(total_amount) AS total_revenue
FROM "orders-sql-lab"
WHERE status = 'paid'
GROUP BY customer_id
HAVING COUNT(*) >= 2
ORDER BY total_revenue DESC;
```

If an aggregate condition is placed in `WHERE`, the query is invalid because group results do not yet exist for comparison at that stage.

### 8.4. Time Histograms

The `HISTOGRAM()` function groups values into fixed buckets. For dates/times, `INTERVAL` can be used:

```sql
SELECT
  HISTOGRAM(created_at, INTERVAL 1 DAY) AS day_bucket,
  COUNT(*) AS order_count,
  SUM(total_amount) AS revenue
FROM "orders-sql-lab"
WHERE status = 'paid'
GROUP BY day_bucket
ORDER BY day_bucket ASC;
```

SQL histograms only return buckets that contain data and a `null` group when values are missing; they do not automatically generate empty buckets like some traditional histogram displays. For calendar intervals, distinguish between calendar intervals and fixed intervals to avoid misunderstanding day/month boundaries.

### 8.5. PIVOT for Cross-Tabulation

`PIVOT` rotates values of a column into result columns, useful when a cross-tabulated report is needed. Syntax example:

```sql
SELECT *
FROM (
  SELECT status, customer_id, total_amount
  FROM "orders-sql-lab"
)
PIVOT (
  SUM(total_amount)
  FOR status IN ('paid' AS paid_amount, 'pending' AS pending_amount)
)
ORDER BY customer_id;
```

Elasticsearch SQL currently supports only one aggregate expression in a `PIVOT`; the value list in `IN` must be provided directly as literals. Check this limitation when designing multi-dimensional reports.

## 9. Sending SQL via the REST API

The SQL Search API accepts an SQL statement in JSON and returns results in the requested format. Example:

```http
POST /_sql?format=json
Content-Type: application/json

{
  "query": "SELECT order_id, status, total_amount FROM \"orders-sql-lab\" WHERE status = 'paid' ORDER BY total_amount DESC LIMIT 10",
  "fetch_size": 100,
  "time_zone": "Asia/Ho_Chi_Minh"
}
```

When condition values come from users or applications, pass them through `params` instead of concatenating them directly into the SQL string:

```http
POST /_sql?format=json
Content-Type: application/json

{
  "query": "SELECT order_id, total_amount FROM \"orders-sql-lab\" WHERE customer_id = ? AND status = ?",
  "params": ["C-001", "paid"]
}
```

Each `?` receives the next value in the `params` array. This separates the statement from input data and reduces the risk of SQL injection. If table names or column names need to change dynamically, validate them against an application allowlist; value placeholders do not replace identifier validation.

Common properties:

| Property | Meaning |
|---|---|
| `query` | The SQL statement to execute |
| `fetch_size` | Maximum number of rows returned in one page |
| `time_zone` | Time zone used when interpreting date/time expressions |
| `filter` | Additional Query DSL to filter data on the Elasticsearch side |
| `allow_partial_search_results` | Allow or reject partial results on shard timeout/failure |
| `columnar` | Return data in columnar orientation for supported formats |

`format` can be specified in the URL or via the HTTP `Accept` header. Common formats:

| Format | Content |
|---|---|
| `json` | JSON with `columns` metadata and `rows` data |
| `csv` | Comma-separated values |
| `tsv` | Tab-separated values |
| `txt` | Human-readable text table for CLI |
| `yaml` | YAML |
| `cbor`, `smile` | Binary formats |

Example exporting CSV for file-processing tools:

```http
POST /_sql?format=csv
Content-Type: application/json

{
  "query": "SELECT status, COUNT(*) AS order_count FROM \"orders-sql-lab\" GROUP BY status",
  "fetch_size": 1000
}
```

With `format=json`, the response typically looks like:

```json
{
  "columns": [
    { "name": "order_id", "type": "keyword" },
    { "name": "status", "type": "keyword" },
    { "name": "total_amount", "type": "double" }
  ],
  "rows": [
    ["O-1001", "paid", 1290000.0],
    ["O-1003", "paid", 2490000.0]
  ]
}
```

`columns` describes column names and types; `rows` is the list of rows, where value order matches column order. For CSV/TSV/TXT formats, the cursor may be returned in an HTTP header instead of the JSON body.

## 10. Paginating Large Results with Cursors

`fetch_size` limits the number of rows in a single response. If more data remains, the response returns a `cursor`. Send that cursor in the next request to retrieve the next page:

```http
POST /_sql?format=json
Content-Type: application/json

{
  "query": "SELECT order_id, customer_id, created_at FROM \"orders-sql-lab\" ORDER BY created_at DESC",
  "fetch_size": 2
}
```

The next request uses the cursor from the previous response:

```http
POST /_sql?format=json
Content-Type: application/json

{
  "cursor": "<cursor-from-previous-response>"
}
```

Repeat until the response no longer includes the `cursor` field. The `columns` metadata only appears in the first page; the client should retain that metadata to interpret rows on subsequent pages.

A cursor can hold search state on the Elasticsearch side, similar to the scroll mechanism. If you stop reading before fetching all data, close the cursor to free resources:

```http
POST /_sql/close
Content-Type: application/json

{
  "cursor": "<cursor-to-close>"
}
```

When the last page is retrieved, Elasticsearch automatically frees the cursor state. Do not keep cursors open longer than necessary and do not share cursors across user sessions.

For large queries or frozen data that may take a long time, SQL supports asynchronous execution via `wait_for_completion_timeout`. When the synchronous wait expires, the API returns a search ID along with `is_partial` and `is_running` statuses; the client can check results using the async SQL search API. Delete stored searches when no longer needed and configure an appropriate result retention period.

## 11. Using the Translate API to Understand SQL to Query DSL Translation

Elasticsearch SQL translates an SQL statement into a search or aggregation request. The Translate API lets you inspect the Query DSL request the SQL engine intends to execute:

```http
POST /_sql/translate
Content-Type: application/json

{
  "query": "SELECT order_id, total_amount FROM \"orders-sql-lab\" WHERE status = 'paid' ORDER BY total_amount DESC LIMIT 10",
  "fetch_size": 10
}
```

The API returns the corresponding Query DSL, which may include `query`, `sort`, `fields`, `size`, `aggregations`, and other properties depending on the SQL statement. This is a useful tool when you:

- Need to understand what query the SQL translates into.
- Want to verify whether filters and sorts are pushed down to Elasticsearch.
- Need to compare SQL against a hand-written Query DSL request.
- Want to find why a query is not meeting performance expectations.

The Translate API does not execute the query to return data; it only translates the SQL statement into the corresponding search request. The Translate API request body is similar to the SQL Search API, except it does not accept `cursor`.

## 12. Connecting via JDBC from Java

Elasticsearch's JDBC driver is a Type 4 driver written in Java that translates JDBC calls into Elasticsearch SQL. It is suitable when a Java application or BI tool needs to use `java.sql.Connection`, `Statement`, and `ResultSet`.

### 12.1. Adding the Dependency

Add the JDBC driver with a version compatible with the Elasticsearch server. Do not use a driver newer than the server; check version compatibility before deploying.

```xml
<dependency>
    <groupId>org.elasticsearch.plugin</groupId>
    <artifactId>x-pack-sql-jdbc</artifactId>
    <version>${elasticsearch.version}</version>
</dependency>
```

Replace `${elasticsearch.version}` with a driver version compatible with the cluster in use. Do not automatically upgrade the driver independently of Elasticsearch without checking the compatibility matrix.

### 12.2. Opening a Connection and Reading ResultSet

```java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.ResultSet;
import java.sql.Statement;
import java.util.Properties;

public class ElasticsearchSqlExample {

    public static void main(String[] args) throws Exception {
        String url = "jdbc:es://https://es.example.internal:9200";

        Properties properties = new Properties();
        properties.put("user", System.getenv("ES_SQL_USER"));
        properties.put("password", System.getenv("ES_SQL_PASSWORD"));
        properties.put("timezone", "UTC");

        String sql = "SELECT status, COUNT(*) AS order_count "
            + "FROM \"orders-sql-lab\" "
            + "GROUP BY status ORDER BY order_count DESC";

        try (Connection connection =
                 DriverManager.getConnection(url, properties);
             Statement statement = connection.createStatement();
             ResultSet resultSet = statement.executeQuery(sql)) {

            while (resultSet.next()) {
                String status = resultSet.getString("status");
                long count = resultSet.getLong("order_count");
                System.out.printf("%s: %d%n", status, count);
            }
        }
    }
}
```

The example uses environment variables for credentials to avoid hardcoding passwords in source code. For HTTPS, configure an appropriate truststore/certificate to verify server identity; do not disable TLS verification in production.

The JDBC driver does not provide a built-in connection pool. If the application needs pooling, configure an external pool and test how the pool opens and closes connections with the driver. For paginated queries, JDBC has properties such as `page.size`, `page.timeout`, `query.timeout`, and `timezone`; review the defaults and set them to match client processing speed.

### 12.3. When Should You Use JDBC?

- A Java application needs a standard `java.sql` API to run read queries.
- A BI tool or SQL client supports JDBC.
- You want to receive column metadata and read results via `ResultSet`.
- You want to reuse a JDBC data access pattern in a reporting application.

JDBC SQL does not replace the Elasticsearch Java API Client for all operations. If an application needs to write documents, perform bulk indexing, manage indices, or use advanced Query DSL features, use the corresponding Elasticsearch API.

## 13. Connecting ODBC and BI Tools

ODBC provides a standard interface for desktop and BI applications. Tools can connect through the ODBC driver to run SQL queries, such as Power BI Desktop, Tableau, or other analytics tools that support ODBC.

General workflow:

1. Download the right ODBC driver for your Elasticsearch version and operating system.
2. Install the driver matching the application architecture (32-bit or 64-bit).
3. Create a Data Source Name (DSN) with hostname, port, authentication credentials, and TLS configuration.
4. Test the connection using the ODBC administrator tool.
5. Select the DSN in the BI tool, explore tables, and run queries.

The Elasticsearch SQL REST API and CLI can be used with a Basic subscription. The JDBC and ODBC drivers currently require Platinum or Trial according to Elastic's driver download page; verify the cluster license before choosing a connection method. The driver must also be compatible with the Elasticsearch server version.

ODBC/JDBC lets BI tools view data as tables, but does not turn Elasticsearch into a relational database management system. When building reports, select only the needed columns, set `LIMIT` when appropriate, control page size, and avoid querying all data unnecessarily.

## 14. Securing SQL Queries

The SQL API uses index read privileges. For users who only need to run queries against a set of indices, grant permissions scoped to the exact index pattern instead of cluster admin privileges.

Example role restricting queries to order indices:

```http
POST /_security/role/orders_sql_reader
{
  "indices": [
    {
      "names": ["orders-*"],
      "privileges": ["read"]
    }
  ]
}
```

Some metadata discovery operations via JDBC/CLI may require additional metadata privileges, such as `indices:admin/get` on indices and `cluster:monitor/main` at the cluster level per the SQL Security documentation. Grant only the privileges needed for the connection method in use.

Principles to apply:

- Use a user/API key with only `read` privilege on the indices to be queried.
- Enable HTTPS and verify certificates/hostnames.
- Do not write credentials inside SQL queries, notebooks, dashboard exports, or logs.
- Control who is allowed to submit arbitrary SQL; never concatenate untrusted input into an SQL statement.
- Limit index patterns, returned row counts, and data access by tenant.
- Test document-level security and field-level security if your environment uses them; verify SQL behavior against your exact version and license.
- Monitor expensive queries, wildcard queries, and long-running reporting queries.

## 15. Important Limitations of Elasticsearch SQL

Elasticsearch's SQL has familiar syntax, but it does not support full ANSI SQL or RDBMS behavior.

| Limitation | Impact | Workaround |
|---|---|---|
| Single table in `FROM` | No general-purpose joins across multiple indices/tables | Denormalize data, enrich at ingest time, or use an appropriate language/tool for the combination step |
| No DML such as `INSERT`, `UPDATE`, `DELETE` | Cannot write documents using SQL statements | Use Index API, Bulk API, Update API, or Delete API |
| Array fields are not explicitly declared in mapping | SQL cannot always tell if a field is scalar or multi-valued | Design scalar data for reporting or use `field_multi_value_leniency` after understanding the output |
| Nested support is limited | Cannot arbitrarily query multiple nested paths simultaneously | Review mapping, query with Query DSL, or transform data for reporting |
| Normalized `keyword` is not supported in some SQL queries | May fail to filter/sort by the field as expected | Create a non-normalized exact keyword field suitable for SQL |
| Text requires an exact sub-field for comparison/sort/aggregation | Cannot use analyzed text as an arbitrary exact value | Use a keyword multi-field; use `MATCH` for full-text |
| Sub-selects are only partially supported | Cannot use every nested query like an SQL database | Rewrite as a flat query or use Query DSL/ES|QL |
| Sorting aggregate results has limits | Sorting by aggregate is capped at 10,000 groups in some execution paths; complex sort expressions are unsupported | Use `LIMIT`, reduce group count, or choose another analysis approach |
| Long queries and wildcards can be resource-intensive | Parser or query engine can consume significant memory/CPU | Limit query length, index scope, and input patterns |

Specifically for multi-valued fields, the REST API has `field_multi_value_leniency` to control behavior (default `false`). The JDBC driver has the `field.multi.value.leniency` property defaulting to `true`. When leniency is enabled, SQL may return one value out of several with no guarantee on which value is chosen; this can cause business-logic inaccuracies in reports. Do not enable this option to hide improperly modeled data.

Elasticsearch SQL accepts one command per request. Do not combine multiple SQL statements separated by semicolons into a single request.

## 16. Optimizing Queries and Reporting Results

Elasticsearch SQL leverages the Search API and aggregations. Query DSL optimization principles still apply when writing SQL.

### 16.1. Select Only Required Columns

Prefer:

```sql
SELECT order_id, status, total_amount
FROM "orders-sql-lab"
WHERE status = 'paid'
LIMIT 100;
```

Instead of:

```sql
SELECT *
FROM "orders-sql-lab";
```

Fetch only the fields the report actually uses to reduce data read and transmitted back to the client.

### 16.2. Filter Early and Narrow Index Scope

Put conditions in `WHERE` and use a narrow index pattern. When only a specific time range is needed, avoid querying a pattern spanning all years unnecessarily.

```sql
SELECT status, COUNT(*) AS total
FROM "orders-2026.11.*"
WHERE created_at >= '2026-11-01'
  AND created_at < '2026-12-01'
GROUP BY status;
```

Appropriate filter conditions help Elasticsearch reduce the number of documents it must process. Check the Translate API to see how conditions are converted into Query DSL.

### 16.3. Use LIMIT and fetch_size for Their Intended Purpose

`LIMIT` bounds the number of rows returned by the query. `fetch_size` bounds the number of rows in a single response/page. These two parameters solve different problems:

- `LIMIT` determines the maximum row count of the logical result set.
- `fetch_size` controls the size of each data transfer batch.

For top-N reports, use `ORDER BY ... LIMIT N`. For large exports, paginate with a cursor and close the cursor if stopping early.

### 16.4. Optimize GROUP BY

Aggregations incur costs proportional to bucket count and field cardinality. Avoid `GROUP BY` on fields with millions of unique values if the report only needs grouping by category, status, or date.

When sorting results by an aggregate, set an appropriate `LIMIT`. Elasticsearch SQL limits how many results it keeps and sorts on the SQL side; you should not ask it to sort all groups with very high cardinality.

### 16.5. Use the Translate API to Inspect Queries

When SQL is slow, inspect the generated DSL request. You can then test the same request via the Search API, add profiling, or see which shard/aggregation causes high cost. SQL is a syntax layer; final optimization still requires understanding the underlying Elasticsearch request executed.

## 17. Workflow for Choosing a Query Interface

| Need | Suitable Choice |
|---|---|
| Users familiar with SQL wanting to filter and aggregate indices | Elasticsearch SQL REST API or SQL CLI |
| Java applications needing standard JDBC reads | Elasticsearch SQL JDBC driver |
| BI tools needing standard ODBC connectivity | Elasticsearch SQL ODBC driver |
| Need to inspect how SQL translates to Query DSL | SQL Translate API |
| Complex Query DSL queries or deep full-text ranking | Elasticsearch Search API / Query DSL |
| Analytical pipeline with chained commands | ES|QL |
| Need to write or update documents | Index, Bulk, Update, or Delete API |

Do not choose JDBC/ODBC merely because a tool has a "Connect to database" button. Verify subscription, driver compatibility, TLS, access privileges, schema/mapping, and SQL limitations before building production reports.

## 18. Practice Exercises

You are tasked with building an order report for the operations team. The `orders-sql-lab` index was created and populated with sample data in Section 5.

Complete the following tasks:

1. Use `SHOW TABLES` and `DESCRIBE TABLE` to explore the table and columns.
2. Write a query to retrieve the 10 latest orders, selecting only `order_id`, `customer_id`, `status`, and `total_amount`.
3. Filter `paid` orders with `total_amount` greater than or equal to 1,000,000 and sort by amount descending.
4. Find orders whose `product_name` matches `tai nghe chống ồn` using `MATCH()`.
5. Return `SCORE()` and sort by relevance.
6. Use `GROUP BY` to count orders by `status` and compute total revenue.
7. Use `HAVING` to keep only customers with at least two paid orders.
8. Use `HISTOGRAM()` to summarize order count and revenue by day.
9. Send an SQL query via the REST API in JSON format with a small `fetch_size`; fetch the next page using the cursor and close the cursor early before finishing.
10. Call `_sql/translate` on the query from Task 3 and explain the generated Query DSL components.
11. If you have a JDBC driver and appropriate license, connect from Java, read results using `ResultSet`, and close resources with try-with-resources.
12. Write a query that is unsupported due to SQL limitations, explain why, and propose an alternative using Query DSL or ES|QL.

**Self-Check Questions**

1. How is an index mapped to a table in Elasticsearch SQL?
2. Why does Elasticsearch SQL not turn Elasticsearch into an RDBMS?
3. When should you use `MATCH()` instead of `LIKE`?
4. Why does a `text` field often need a `keyword` multi-field for sorting and aggregation?
5. What is the difference between `WHERE` and `HAVING`?
6. How does `fetch_size` differ from `LIMIT`?
7. When should you send a `/_sql/close` request?
8. How does the SQL Translate API help when optimizing queries?
9. Why can array fields cause errors or non-deterministic results in SQL?
10. When should you use JDBC/ODBC versus Query DSL or ES|QL?
11. Can Elasticsearch SQL write documents with `INSERT` or `UPDATE`? If you need to write, which API should you use?
12. Why should you check mapping compatibility when querying an index pattern spanning multiple indices?

## 19. References

- [Elasticsearch SQL overview](https://www.elastic.co/docs/reference/query-languages/sql) — architecture, usage, and SQL interfaces.
- [Getting started with Elasticsearch SQL](https://www.elastic.co/docs/reference/query-languages/sql/sql-getting-started) — creating sample data and running your first SQL query.
- [SQL commands](https://www.elastic.co/docs/reference/query-languages/sql/sql-commands) — `SELECT`, `SHOW`, `DESCRIBE`, and supported commands.
- [SELECT syntax](https://www.elastic.co/docs/reference/query-languages/sql/sql-syntax-select) — `FROM`, `WHERE`, `GROUP BY`, `HAVING`, `ORDER BY`, `LIMIT`, and `PIVOT`.
- [SQL data types](https://www.elastic.co/docs/reference/query-languages/sql/sql-data-types) — mapping Elasticsearch field types to SQL types and handling multi-fields.
- [SQL REST API](https://www.elastic.co/docs/reference/query-languages/sql/sql-rest-overview) — sending SQL statements over HTTP.
- [SQL response formats](https://www.elastic.co/docs/reference/query-languages/sql/sql-rest-format) — JSON, CSV, TSV, TXT, and other formats.
- [SQL pagination](https://www.elastic.co/docs/reference/query-languages/sql/sql-pagination) — cursor pagination and closing cursors.
- [SQL Translate API](https://www.elastic.co/docs/reference/query-languages/sql/sql-translate) — translating SQL to Query DSL.
- [SQL full-text search functions](https://www.elastic.co/docs/reference/query-languages/sql/sql-functions-search) — `MATCH`, `QUERY`, and `SCORE`.
- [SQL grouping functions](https://www.elastic.co/docs/reference/query-languages/sql/sql-functions-grouping) — `HISTOGRAM` and grouping methods.
- [SQL limitations](https://www.elastic.co/docs/reference/query-languages/sql/sql-limitations) — limitations regarding nested, arrays, sub-selects, and aggregation sorting.
- [SQL security](https://www.elastic.co/docs/reference/query-languages/sql/sql-security) — required privileges for REST, JDBC, and CLI.
- [SQL JDBC driver](https://www.elastic.co/docs/reference/query-languages/sql/sql-jdbc) — URL configuration, authentication, TLS, and driver properties.
- [SQL ODBC driver](https://www.elastic.co/docs/reference/query-languages/sql/sql-odbc) — connecting BI tools via ODBC.
- [Passing parameters to a SQL query](https://www.elastic.co/docs/reference/query-languages/sql/sql-rest-params) — using `?` placeholders and the `params` array to pass values safely.
- [Elastic subscriptions](https://www.elastic.co/subscriptions) — feature matrix and subscription tiers.
- [JDBC driver download](https://www.elastic.co/downloads/jdbc-client) and [ODBC driver download](https://www.elastic.co/downloads/odbc-client) — current driver versions and subscription requirements.
