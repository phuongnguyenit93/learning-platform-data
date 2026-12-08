# SQL API, Cursor Pagination, and Presentation Limits

In the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, you learn how to use Elasticsearch for indexing, full-text search, and document analytics—from mappings, analyzers, Query DSL, and relevance scoring to aggregations and vector search. This lesson belongs to the **Advanced Queries and Analytics** chapter, focusing on the Elasticsearch SQL REST API, retrieving multi-page results with cursors, and the limits to account for when displaying or exporting large datasets.

Elasticsearch SQL provides SQL syntax to query indices and data streams. The API translates SQL statements into search or aggregation operations suited to Elasticsearch. When results exceed a single response size, the API can return a cursor so the client can fetch subsequent pages. Good design distinguishes between total row limits, per-page row counts, cursor lifetimes, execution timeouts, and driver or UI presentation limits.

## 1. What Workloads Suit Elasticsearch SQL?

Elasticsearch SQL is a query and analytics interface using SQL syntax. It is useful when:

- Users are familiar with SELECT, WHERE, GROUP BY, ORDER BY, and aggregate functions.
- BI tools or applications need to connect over REST, JDBC, or ODBC.
- You want to view index data in tabular form, inspect mappings, or build summary reports.
- You want to write an easy-to-read query and let Elasticsearch execute it across shards.

The SQL API runs inside Elasticsearch; it does not turn Elasticsearch into a relational database management system with arbitrary transactions and joins. SQL capabilities depend on mappings and operations that Elasticsearch can execute efficiently. When full Query DSL, complex nested queries, or specialized search features are needed, the REST Search API remains the right choice.

### 1.1. SQL API and ES|QL

Elasticsearch has both Elasticsearch SQL and ES|QL. The two languages have separate syntax, APIs, and limits:

| Feature | Elasticsearch SQL | ES|QL |
|---|---|---|---|
| Syntax | Familiar SQL: SELECT ... FROM ... | Pipeline: FROM ... WHERE ... STATS ... |
| API | /_sql | /_query |
| Pagination | SQL cursor, typically backed by a scroll context | Mechanisms and limits per the ES|QL API; does not use SQL cursors |
| Connection tools | REST, JDBC, ODBC, CLI | REST and corresponding ES|QL experiences |
| Result limits | LIMIT, fetch_size, cursor, and per-operation limits | Dedicated row limits, with configurable defaults and maximums |

Do not apply ES|QL's default 1,000/10,000-row limits to the SQL API. When reading documentation or investigating errors, identify which endpoint and language are being used first.

## 2. Exploring the Schema Before Writing Queries

SQL works with indices and data streams. Before writing statements, inspect how Elasticsearch recognizes indices, fields, and data types.

Several metadata commands:

~~~sql
SHOW TABLES;

DESCRIBE orders;

SHOW COLUMNS IN orders;
~~~

These commands help identify table names, fields, corresponding SQL types, and mappings. Metadata can be queried via the REST API:

~~~http
POST /_sql?format=json
{
  "query": "DESCRIBE orders"
}
~~~

Example `orders` index fields:

| Field | Elasticsearch Mapping | SQL Usage |
|---|---|---|
| order_id | keyword | Filtering and grouping by order ID |
| customer_id | keyword | Filtering by customer |
| status | keyword | Filtering or grouping by status |
| amount | double | Sums, averages, comparisons |
| created_at | date | Time ranges and grouping by day |
| description | text with keyword multi-field | Full-text or exact comparison via multi-field |

### 2.1. Distinguishing text and keyword

`text` fields are tokenized into terms for full-text search. SQL requires exact values for comparisons, sorting, and aggregations. If a `text` field has a `keyword` multi-field, SQL can automatically select the appropriate multi-field for certain operations.

Example mapping:

~~~json
{
  "mappings": {
    "properties": {
      "customer_name": {
        "type": "text",
        "fields": {
          "raw": {
            "type": "keyword"
          }
        }
      },
      "status": {
        "type": "keyword"
      },
      "amount": {
        "type": "double"
      },
      "created_at": {
        "type": "date"
      }
    }
  }
}
~~~

When exact string matching is needed, verify whether the field SQL uses is a `keyword` or an automatically selected multi-field. A `keyword` field with a normalizer is not supported by Elasticsearch SQL as a standard exact field in the cases noted in the SQL documentation; inspect the actual mapping and test queries before putting them into reports.

### 2.2. Data Types and Multi-Valued Fields

Elasticsearch allows a field to contain multiple values of the same type, but the mapping does not separately declare that the field is an array. Therefore, Elasticsearch SQL cannot always know in advance whether a field may return multiple values.

By default, if SQL encounters a field returning multiple values, the API may return an error. The `field_multi_value_leniency` parameter allows more lenient handling:

~~~http
POST /_sql?format=json
{
  "query": "SELECT order_id, tags FROM orders",
  "field_multi_value_leniency": true
}
~~~

When enabled, SQL takes the first value from the array. The documentation does not guarantee that this selection is consistent with business semantics. Use this only when you explicitly accept that behavior; for reports requiring all elements, adjust the data model or choose a different query approach.

## 3. Calling the SQL REST API

The SQL REST API uses the `/_sql` endpoint. You can send queries via POST with a JSON body or GET with appropriate parameters. POST is usually more convenient for long SQL statements, parameters, and pagination settings.

Example fetching paid orders:

~~~http
POST /_sql?format=json
{
  "query": "SELECT order_id, customer_id, amount, created_at FROM orders WHERE status = 'PAID' ORDER BY created_at DESC LIMIT 20"
}
~~~

The JSON response typically contains:

- `columns`: name and data type of each column.
- `rows`: result rows; each row is an array ordered by column.
- `cursor`: token to fetch the next page if more results remain.

Abbreviated example:

~~~json
{
  "columns": [
    {"name": "order_id", "type": "VARCHAR"},
    {"name": "customer_id", "type": "VARCHAR"},
    {"name": "amount", "type": "DOUBLE"}
  ],
  "rows": [
    ["ORD-1001", "CUS-01", 125000.0],
    ["ORD-1002", "CUS-07", 89000.0]
  ]
}
~~~

The sample response above illustrates structure only, not data from a real cluster.

### 3.1. Choosing the Response Format

You can select the format using the `format` query parameter or the HTTP `Accept` header. If both are sent, `format` in the URL takes precedence.

| Format | Content type | Use case |
|---|---|---|
| json | application/json | Applications needing structured parsing |
| csv | text/csv | Table exports and spreadsheet exchange |
| tsv | text/tab-separated-values | Tab-separated data |
| txt | text/plain | Quick inspection in terminal or Kibana Console |
| yaml | application/yaml | Internal tools using YAML |
| cbor | application/cbor | Compact binary exchange |
| smile | application/smile | Jackson binary format |

Example CSV export:

~~~http
POST /_sql?format=csv
{
  "query": "SELECT status, COUNT(*) AS total FROM orders GROUP BY status ORDER BY total DESC"
}
~~~

Text formats are well-suited for human reading. JSON or binary formats are usually better suited for programs needing access to `columns`, `rows`, and `cursor`.

### 3.2. Row-Oriented vs. Columnar Results

By default, JSON returns results row-by-row: each element in `rows` is a record. For analytical queries with many rows and few columns, you can try `columnar: true`:

~~~http
POST /_sql?format=json
{
  "query": "SELECT status, amount, created_at FROM orders LIMIT 100",
  "columnar": true
}
~~~

In columnar mode, each element represents all values of a single column in the current page. This mode can reduce per-row name/formatting overhead and is convenient for vectorized processing. `columnar` is only supported for json, yaml, cbor, and smile; it does not apply to CSV, TSV, or TXT.

## 4. Passing Parameters Safely

Never concatenate user-supplied values directly into an SQL string. Use question marks `?` as placeholders and pass the `params` list in exact order.

Example:

~~~http
POST /_sql?format=json
{
  "query": "SELECT order_id, amount FROM orders WHERE customer_id = ? AND amount >= ? AND status = ? ORDER BY created_at DESC",
  "params": ["CUS-01", 50000, "PAID"]
}
~~~

Placeholders separate the statement from data, reducing SQL injection risk and avoiding manual string escaping. Do not use placeholders to substitute index names, field names, or SQL keywords; those structural parts must be controlled via an application allowlist.

### 4.1. Using Query DSL for Additional Filtering

The SQL API supports a `filter` parameter containing Query DSL. This mechanism is useful when you want to keep the SQL presentation while adding an Elasticsearch condition such as a routing filter or a specific Query DSL clause.

~~~http
POST /_sql?format=json
{
  "query": "SELECT order_id, amount FROM orders ORDER BY amount DESC",
  "filter": {
    "range": {
      "amount": {
        "gte": 100000,
        "lte": 500000
      }
    }
  },
  "fetch_size": 100
}
~~~

The filter is combined into the underlying Elasticsearch query executed. Do not confuse this `filter` with a `WHERE` clause applied after SQL returns results; it is a search-layer filter condition.

### 4.2. Working with Time and Time Zones

The SQL API provides the `time_zone` parameter to evaluate date/time expressions in an ISO-8601 time zone. The default is UTC (`Z`). When reporting by local calendar day, set the time zone explicitly:

~~~http
POST /_sql?format=json
{
  "query": "SELECT DATE_TRUNC('day', created_at) AS order_day, COUNT(*) AS total FROM orders GROUP BY order_day ORDER BY order_day",
  "time_zone": "+07:00"
}
~~~

Choose the time zone matching reporting business logic. Otherwise, records near midnight may fall into a different day when displayed in local time.

## 5. Distinguishing LIMIT and fetch_size

These two parameters are easily confused:

| Mechanism | Meaning | Scope |
|---|---|---|
| SQL LIMIT | Caps the total number of rows the query asks to return | Entire query result set |
| fetch_size | Maximum number of rows in a single response/page | One data fetch |
| page_timeout | Minimum duration to keep the scroll cursor alive between page fetches | Pagination cursor lifecycle |
| request_timeout | Wait time before a request times out | One SQL request |
| keep_alive | Retention period for async or saved synchronous SQL search results | Async/saved query results |

Example:

~~~http
POST /_sql?format=json
{
  "query": "SELECT order_id, amount FROM orders ORDER BY order_id LIMIT 25000",
  "fetch_size": 1000
}
~~~

In the example, the query requests up to 25,000 rows. Each response returns up to 1,000 rows, and if data remains, the API issues a cursor. The client must keep sending the cursor until all pages are exhausted.

If you only set `fetch_size: 1000` without a cursor loop, the client only processes the first page and may miss the remaining rows. Conversely, setting `fetch_size` too large makes responses heavier, increasing client memory usage, serialization time, and network cost.

## 6. Paginating with Cursors

An SQL cursor is an opaque token generated by Elasticsearch to continue reading a queried result set. Cursors typically hold server-side state similar to the scroll mechanism. The client must not construct or modify cursor contents.

### 6.1. Fetching the First Page

Set an appropriate `fetch_size` and execute the query:

~~~http
POST /_sql?format=json
{
  "query": "SELECT order_id, customer_id, amount, created_at FROM orders WHERE status = 'PAID' ORDER BY created_at DESC LIMIT 12000",
  "fetch_size": 1000,
  "page_timeout": "2m"
}
~~~

The response may contain `columns`, `rows`, and `cursor`. `cursor` appears only when a next page exists. Illustrative example:

~~~json
{
  "columns": [
    {"name": "order_id", "type": "VARCHAR"},
    {"name": "customer_id", "type": "VARCHAR"},
    {"name": "amount", "type": "DOUBLE"}
  ],
  "rows": [
    ["ORD-1001", "CUS-01", 125000.0],
    ["ORD-1002", "CUS-07", 89000.0]
  ],
  "cursor": "opaque-cursor-token"
}
~~~

`opaque-cursor-token` is an illustrative string. In real applications, keep the exact cursor returned by the server.

### 6.2. Fetching the Next Page

Send the received cursor to the same endpoint:

~~~http
POST /_sql?format=json
{
  "cursor": "opaque-cursor-token"
}
~~~

The next response returns the next batch of rows and a new cursor if data still remains. `columns` appears only in the first page; the client should store column metadata from the first page and use it to interpret rows on subsequent pages.

When a request includes `cursor`, the API only uses the `columnar` and `time_zone` body parameters; other body parameters are ignored. Therefore, set `fetch_size`, `page_timeout`, and query options in the initial request. Do not expect to change page size by sending a new `fetch_size` in a subsequent request.

### 6.3. Recognizing the Last Page

When the response no longer includes a `cursor` field, the client has received the last page. With SQL cursors, receiving the last page is sufficient for Elasticsearch to release the pagination state. There is no need to send an extra close request after receiving the last page.

If the client stops early, encounters an error, or a user cancels the export before reaching the end, close the cursor explicitly:

~~~http
POST /_sql/close
{
  "cursor": "opaque-cursor-token"
}
~~~

A successful response looks like:

~~~json
{
  "succeeded": true
}
~~~

Releasing cursors early avoids holding scroll contexts and search resources longer than necessary.

### 6.4. Cursors in CSV, TSV, and TXT

For JSON, YAML, CBOR, and Smile formats, the cursor is located in the response body in the corresponding format. For CSV, TSV, and TXT, the cursor is returned in the HTTP `Cursor` header, not inside the tabular body.

A client downloading CSV must read this header after every page, retain the token, and send it back in the next request. If it only saves the response body and ignores headers, pagination stops after the first page.

### 6.5. Cursors Have an Expiration

The `page_timeout` parameter sets the minimum duration to keep the scroll cursor alive. The current default of the SQL API is 45 seconds. Subsequent fetches extend the scroll context by the configured cursor duration; send the next page request before this window expires.

If the application takes too long to process each page, the cursor may expire before the client fetches the next page. Choose a `page_timeout` suited to page processing time while keeping it as short as possible so resources are not held unnecessarily.

A cursor is transient server-side state, not a durable persisted checkpoint. If a cursor expires or is lost, the client typically must re-run the query from the beginning. For critical export jobs, track progress at the application layer or split queries into re-runnable data ranges.

## 7. Application-Side Pagination Loop

A client needs a loop to fetch pages, process data, update the cursor, and close the cursor upon cancellation. Pseudocode:

~~~text
response = execute_sql(
    query = sql,
    fetch_size = 1000,
    page_timeout = "2m"
)

columns = response.columns
cursor = response.cursor

process(response.rows, columns)

while cursor exists:
    response = fetch_sql_page(cursor)
    process(response.rows, columns)
    cursor = response.cursor

    if export_was_cancelled:
        close_sql_cursor(cursor)
        stop
~~~

The snippet above outlines the control flow. In a real implementation, store the latest cursor token immediately after each response and ensure the close call uses the most recent valid token. If processing a page can fail midway, implement idempotency or application checkpoints to avoid duplicate writes on retry.

### 7.1. Page-Processing Principles

- Process sequentially if result ordering must be preserved.
- Advance to the next cursor only after saving or finishing processing of the current page.
- Do not hold all results in RAM if the goal is a large export; stream each page to a file or sink.
- Save the `columns` metadata from the first page.
- Close the cursor in error branches, cancellations, or when the user navigates away.
- Set total duration and row-count limits on export jobs.
- Do not log cursors to public logs; treat them as query state tokens.

### 7.2. Choosing fetch_size Based on Row Size

There is no single optimal `fetch_size` for every query. One thousand rows is just the API default. If each row contains large text fields, 1,000 rows can produce a very heavy response. If there are only a few short numeric columns, you can increase page size to reduce round-trips.

To select a page size:

1. Benchmark with a small page size, such as 100 or 250.
2. Measure response bytes, request latency, serialization CPU, and client memory.
3. Gradually increase page size, e.g., 500, 1,000, 2,000.
4. Stop when page processing time or response size begins affecting stability.
5. Set the threshold below the saturation point to leave headroom for rows with unusually large payloads.

## 8. Asynchronous Queries for Long Reports

Cursors solve fetching multiple pages of a result set. They do not by themselves make a long-running query asynchronous. For SQL queries that may take a long time, use `wait_for_completion_timeout` so Elasticsearch waits for a set period; if unfinished, the query transitions to async.

Example:

~~~http
POST /_sql?format=json
{
  "query": "SELECT status, COUNT(*) AS total FROM orders GROUP BY status ORDER BY total DESC",
  "fetch_size": 100,
  "wait_for_completion_timeout": "2s",
  "keep_alive": "1h"
}
~~~

If not completed after 2 seconds, the response returns `id`, `is_running`, and `is_partial`. When both `is_running` and `is_partial` are `false`, the query has completed with full results. If `is_partial` remains `true`, the data must not be treated as a complete report.

Check status:

~~~http
GET /_sql/async/status/ASYNC_SEARCH_ID
~~~

Retrieve results:

~~~http
GET /_sql/async/ASYNC_SEARCH_ID?format=json&wait_for_completion_timeout=2s
~~~

When you need to change result retention, you can send `keep_alive` in the initial request or the get-results request. The current default is 5 days for async or saved synchronous searches. When results are no longer needed, delete the search:

~~~http
DELETE /_sql/async/delete/ASYNC_SEARCH_ID
~~~

If the query is still running, the delete operation cancels it. Async search and cursors are two different mechanisms:

| Need | Mechanism |
|---|---|
| Fetch the next page of the same result set | SQL cursor |
| Avoid keeping the initial HTTP request waiting on a long query | Async SQL search |
| Retain saved async/synchronous results for a duration | keep_alive |
| Keep scroll state alive between cursor fetches | page_timeout |

Do not use `keep_alive` as a substitute for `page_timeout`. The two parameters manage two different types of state.

## 9. Result and Presentation Limits

The SQL API has multiple limits across different layers. You must identify whether a limit originates from the query, SQL engine, Elasticsearch, REST response, or presentation driver.

### 9.1. Total Row Limit

SQL `LIMIT` is the explicit way to cap total rows returned:

~~~sql
SELECT order_id, amount
FROM orders
WHERE status = 'PAID'
ORDER BY created_at DESC
LIMIT 500;
~~~

If business logic only needs top N, use `LIMIT` instead of querying everything and truncating in the UI. Cursors read a result set in pages; they do not remove SQL operation limits or make the underlying query lighter.

### 9.2. Query Length Limit

The SQL parser enforces a query length limit. The `xpack.sql.max_query_length` setting currently defaults to 1,000,000 characters. Longer queries are rejected prior to parsing. This limit prevents the parser from holding excessive memory when processing SQL input.

Do not raise the setting just to stuff thousands of literal values into `IN (...)`. Use `params`, split datasets, or store filter criteria as data that can be queried efficiently.

### 9.3. Sorting Aggregation Results

When SQL uses `GROUP BY`, Elasticsearch SQL uses a composite aggregation to paginate buckets. Composite aggregations have sorting constraints: natural order is tied to bucket keys. If `ORDER BY` on an aggregate value is required, SQL may have to sort on the client side.

Sorting by aggregate enforces safety limits on the number of groups to control memory; the SQL documentation notes a 10,000-entry limit for ordering by aggregation and recommends using `LIMIT` or `TOP` to retrieve top N. The documentation also describes a higher safeguard threshold for client-side sorting. Design reports with an explicit `LIMIT` rather than relying on these internal thresholds.

Example:

~~~sql
SELECT status, COUNT(*) AS total
FROM orders
GROUP BY status
ORDER BY total DESC
LIMIT 20;
~~~

`ORDER BY` on an aggregate supports only simple aggregate expressions within SQL's defined scope. Scalar expressions or arithmetic combining multiple aggregates may not be accepted as sort keys.

### 9.4. Aggregation Bucket Limit

If a query creates many buckets, Elasticsearch's bucket limit can also affect results. The cluster setting `search.max_buckets` caps the maximum aggregation buckets in a single response; the current default is 65,536. Exceeding this threshold causes Elasticsearch to return an error.

Do not raise `search.max_buckets` as a default fix. Reduce cardinality, narrow time ranges, use composite aggregation/cursors when appropriate, and return only the groups actually needed.

### 9.5. Driver Presentation Limits

SQL JDBC/ODBC drivers have their own settings such as page size, page length (MB), query timeout, or varchar limit. These limits are not necessarily limits of the SQL REST API.

For example, ODBC may reject an oversized HTTP page due to its page length (MB) limit; this is a per-page body limit, not the total data size of the entire query. Varchar limits may truncate long strings per driver configuration. Therefore, when the REST API returns complete data but a BI tool displays only a subset, check driver and application settings before changing cluster settings.

## 10. Mapping and Data Semantics Limitations

Elasticsearch SQL supports many data types, but it cannot represent every Elasticsearch structure as a standard relational table.

### 10.1. Multi-Valued Fields

As noted, a field can hold multiple values without the mapping explicitly declaring an array. By default, SQL errors when a returned value has multiple elements. `field_multi_value_leniency: true` picks the first element without guaranteeing consistency.

Do not use leniency when metrics must reflect all elements completely, such as tags, product lists, or multiple email addresses.

### 10.2. Nested Fields

SQL can reference sub-fields inside a nested field by path:

~~~sql
SELECT department.name.keyword
FROM employees;
~~~

However, SQL has limitations with multiple nested fields at once, deeply nested structures, and scalar functions on nested fields in `WHERE` or `ORDER BY`. When complex nested relationships are needed, use a Query DSL nested query or design an appropriate projection.

When selecting nested fields, pagination may return at least as many rows as the page size because pagination occurs on root nested documents, not on individual inner hits. Do not assume the returned row count always equals `fetch_size` in this scenario.

### 10.3. Normalized Keywords

`keyword` fields with a normalizer are not supported as standard exact fields in Elasticsearch SQL. If queries need case-insensitive or normalized string comparisons, review the mapping and consider creating an SQL-compatible `keyword` multi-field.

## 11. Inspecting SQL Translated to Query DSL

When an SQL query runs slowly or returns unexpected results, use the SQL Translate API to inspect the Query DSL produced by the SQL engine:

~~~http
POST /_sql/translate
{
  "query": "SELECT status, COUNT(*) AS total FROM orders WHERE amount >= 100000 GROUP BY status ORDER BY total DESC LIMIT 10",
  "fetch_size": 10
}
~~~

The API returns the corresponding Query DSL request. You can check:

- Which fields are selected and how SQL maps multi-fields.
- Which query/filter the `WHERE` conditions translate into.
- Which aggregation `GROUP BY` becomes.
- How `ORDER BY` and `LIMIT` take effect.
- Whether any scripts, runtime fields, or expensive sorts appear.

The Translate API helps explain how SQL is executed, but the translated response is not actual data output. Nor does it replace benchmarking the query on a real cluster.

## 12. Timeouts, Partial Results, and Completeness

The SQL API has parameters related to timeouts:

| Parameter | Meaning |
|---|---|
| request_timeout | Maximum time an SQL request waits before failing; current default is 90 seconds |
| page_timeout | Time to keep the scroll cursor alive between fetches; current default is 45 seconds |
| wait_for_completion_timeout | Synchronous wait duration before switching a long query to async |
| keep_alive | Duration to retain async or saved synchronous search results |

`allow_partial_search_results` defaults to `false`. If set to `true`, the SQL API may return partial results upon shard timeout or shard failure. This is useful for dashboards that tolerate temporary missing data, whereas financial or reconciliation reports require verifying complete results.

With async SQL, check both `is_running` and `is_partial`. A search that has finished running with `is_partial: true` is still incomplete due to errors or timeouts.

Do not raise every timeout at once. First inspect the query plan, shard count, mappings, filter selectivity, aggregation cardinality, and node resources. Longer timeouts only make requests hold resources longer if the root cause remains.

## 13. Optimizing Queries and Responses

### 13.1. Select Only Needed Columns

Avoid `SELECT *` in large exports when only a few columns are needed. Selecting columns explicitly reduces data read, serialization, network transfer, and client storage.

~~~sql
SELECT order_id, status, amount, created_at
FROM orders
WHERE created_at >= '2026-01-01'
  AND created_at < '2026-02-01'
LIMIT 10000;
~~~

### 13.2. Filter Early and Narrow Scope

Put time, status, or tenant conditions in `WHERE`. If a Query DSL condition is needed, use `filter` to restrict documents before SQL handles presentation and aggregation.

### 13.3. Aggregate in Elasticsearch

If the goal is merely summarizing by status or day, use `GROUP BY` and aggregates in SQL instead of downloading millions of documents to the client and computing them there.

~~~sql
SELECT status, COUNT(*) AS order_count, SUM(amount) AS revenue
FROM orders
WHERE created_at >= '2026-01-01'
GROUP BY status
ORDER BY revenue DESC
LIMIT 20;
~~~

### 13.4. Choose the Right Format

- Use JSON for applications needing structured parsing and body cursors.
- Use CSV for file exports, remembering to read the cursor from the HTTP header.
- Use `columnar: true` when the client processes column-wise and the format supports it.
- Use CBOR or Smile when both ends support binary formats and want to reduce text overhead.

### 13.5. Control Export Load

A dashboard can trigger multiple large queries simultaneously. Enforce concurrency limits at the application layer, along with limits on export row count, page size, execution time, and retry counts. Use queues or background jobs for long export tasks; avoid keeping user HTTP requests open for several minutes.

## 14. Securing the SQL API

The SQL API requires `read` privileges on the queried indices. Accounts intended for reporting should only be allowed to read the necessary indices.

Principles:

- Use read-only roles scoped to specific index patterns.
- Use dedicated API keys or users per integrating application.
- Use bind parameters instead of SQL string concatenation.
- Allowlist indices, fields, and query types at the application layer.
- Do not allow untrusted users to enter arbitrary index names or arbitrary SQL statements.
- Limit page size, row counts, timeouts, and concurrent queries.
- Check DLS/FLS if the application needs to restrict data by tenant or role.
- Protect cursors and async search IDs from public logs or URLs.

SQL is a query interface; actual permissions still rely on Elasticsearch security. Never grant broad cluster privileges just so an application can run a `SELECT` statement.

## 15. Integrating with JDBC and ODBC

Beyond the REST API, Elasticsearch provides JDBC and ODBC drivers so BI tools can connect using familiar SQL protocols.

Points to check during configuration:

- Driver version must be compatible with the Elasticsearch version.
- Endpoint and TLS certificates must be configured correctly.
- User/API key needs `read` privilege on the indices.
- Query timeout matches report execution duration.
- Page size matches row payload size.
- Page length (MB) is large enough for large responses without being excessive.
- Varchar limit does not truncate important strings.

If a report is missing rows, distinguish among errors in the SQL REST API, the driver, and the BI UI. Test the same query via REST with JSON and cursors to pinpoint where the limit originates.

## 16. Hands-On Lab: Exporting an Order Report Using Cursors

### Objective

Run an SQL query returning multiple pages, save each page's results, handle the final cursor, and verify behavior when cancelling an export midway.

### Prerequisites

- Elasticsearch with an `orders` index containing `order_id`, `customer_id`, `status`, `amount`, and `created_at`.
- An account with read-only privileges on the `orders` index.
- A tool for calling the REST API, such as Kibana Console or curl.
- A dataset larger than one result page.

### Steps

1. Use `DESCRIBE orders` to inspect fields and data types.
2. Run a status summary query with `GROUP BY` and `LIMIT`.
3. Run a detail query with a sufficiently large `LIMIT` and a small `fetch_size`, such as 100.
4. Save `columns` from the first response.
5. Send the `cursor` to fetch the second and subsequent pages.
6. Write each page to a file or sink instead of holding all results in RAM.
7. Continue until the response no longer contains a `cursor`.
8. Repeat the test and close the cursor midway using `/_sql/close`.
9. Try the CSV format and read the cursor from the HTTP header.
10. Measure latency, request count, response bytes, and client memory across different `fetch_size` values.

### Sample Query

~~~http
POST /_sql?format=json
{
  "query": "SELECT order_id, customer_id, amount, created_at FROM orders WHERE status = ? ORDER BY created_at DESC LIMIT 2500",
  "params": ["PAID"],
  "fetch_size": 100,
  "page_timeout": "2m"
}
~~~

### Verification Criteria

- The client correctly receives column metadata on the first page.
- Each subsequent page is fetched using the latest cursor.
- Total processed rows match the query result under the same conditions.
- The last page contains no cursor.
- When cancelled midway, the cursor is closed.
- The CSV cursor is read from the header rather than the body.
- Larger page sizes reduce request count while increasing bytes per response.

## 17. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Only 1,000 rows received | Client did not continue with cursor or `fetch_size` is at default | Read the cursor and loop until the last page |
| CSV response has no cursor in body | Cursor is in the HTTP `Cursor` header | Read the header and send the cursor in the next request |
| Cursor expired | Client processed a page too slowly or missed `page_timeout` | Reduce page processing time, raise `page_timeout` reasonably, or split the query |
| No cursor found or invalid cursor | Stale, expired, or modified token | Re-run the query and preserve the latest cursor intact |
| Multi-valued field causes error | SQL does not handle arrays the way the app expects | Check mapping; enable leniency only if taking the first element is acceptable |
| GROUP BY ... ORDER BY aggregate fails | Exceeded group/sort threshold or used unsupported expression | Add `LIMIT`, reduce cardinality, and simplify expressions |
| Report missing some shards | Shard timeout/failure and partial results | Check `allow_partial_search_results`, shard health, and `is_partial` |
| Query times out | Broad filter, huge aggregation, or under-resourced cluster | Use Translate API, narrow conditions, and optimize mappings |
| App shows fewer rows than REST API | Driver page size, page length, or UI has limits | Check JDBC/ODBC and application configuration |
| Strings truncated via ODBC | Low driver varchar limit | Adjust driver limit and verify response size |
| Async search fails to retrieve results | Expired ID or wrong user querying | Check `keep_alive`, identity, and async status |

## 18. Production Readiness Checklist

- [ ] Identified whether Elasticsearch SQL or ES|QL is being used.
- [ ] Verified mappings and data types via metadata APIs.
- [ ] SQL queries use bind parameters for input values.
- [ ] Selects only required fields, with appropriate filters and `LIMIT`.
- [ ] `fetch_size` chosen based on actual response sizes.
- [ ] Client handles cursors until all pages are exhausted.
- [ ] Cursor is closed when tasks are cancelled or fail.
- [ ] CSV/TSV/TXT clients read the cursor from the HTTP header.
- [ ] `page_timeout`, `request_timeout`, and `keep_alive` are properly understood.
- [ ] Async searches check both `is_running` and `is_partial`.
- [ ] Aggregation, nested, array, and query length limits have been evaluated.
- [ ] JDBC/ODBC page size and page length suit the workload.
- [ ] Role/API key has only necessary read privileges.
- [ ] Limits set on concurrent exports, execution duration, and total rows.
- [ ] Dashboard monitors errors, timeouts, response size, and query latency.

## 19. References

- [Elasticsearch SQL overview](https://www.elastic.co/docs/reference/query-languages/sql) — overview of SQL, REST, JDBC, ODBC, and the language.
- [SQL REST API overview](https://www.elastic.co/docs/reference/query-languages/sql/sql-rest-overview) — sending SQL queries via REST.
- [Paginating through a large response](https://www.elastic.co/docs/reference/query-languages/sql/sql-pagination) — fetching next pages with cursors and closing cursors.
- [SQL response data formats](https://www.elastic.co/docs/reference/query-languages/sql/sql-rest-format) — JSON, CSV, TSV, TXT, YAML, and binary formats.
- [Passing parameters to a query](https://www.elastic.co/docs/reference/query-languages/sql/sql-rest-params) — placeholders and bind parameters.
- [Filtering using Elasticsearch Query DSL](https://www.elastic.co/docs/reference/query-languages/sql/sql-rest-filtering) — combining Query DSL filters.
- [Run an async SQL search](https://www.elastic.co/docs/reference/query-languages/sql/sql-async) — asynchronous queries and saving results.
- [SQL limitations](https://www.elastic.co/docs/reference/query-languages/sql/sql-limitations) — nested, array, aggregation, and query limits.
- [Get SQL search results API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-sql-query) — REST parameters, fetch size, timeouts, and responses.
- [Clear an SQL search cursor API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-sql-clear-cursor) — releasing cursors.
- [SQL Translate API](https://www.elastic.co/docs/reference/query-languages/sql/sql-translate) — inspecting Query DSL generated from SQL.
- [SQL JDBC driver](https://www.elastic.co/docs/reference/query-languages/sql/sql-jdbc) — connecting via JDBC.
- [SQL ODBC setup](https://www.elastic.co/docs/reference/query-languages/sql/sql-odbc-setup) — configuring ODBC and page limits.

APIs and limits may change across Elasticsearch or driver versions. Before changing production settings, check the documentation for your exact version and re-benchmark with representative data sizes.
