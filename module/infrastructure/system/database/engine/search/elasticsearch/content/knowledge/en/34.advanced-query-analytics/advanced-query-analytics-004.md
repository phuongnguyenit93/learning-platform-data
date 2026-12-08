# Comparing Query DSL, SQL, and ES|QL by Use Case

Elasticsearch offers multiple ways to express a search or analytics requirement. Query DSL expresses queries in JSON and provides deep control over search capabilities. Elasticsearch SQL uses syntax close to SQL to read data in rows and columns. ES|QL uses a pipeline-style chain of commands where the output of one step flows into the next to filter, compute, group, and sort.

These three approaches can solve several of the same problems, yet they differ in mental model, expressiveness, and result structure. Choosing the right language keeps queries readable, maintainable, and able to leverage the right Elasticsearch features.

This lesson belongs to the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module teaches indexing, full-text search, and document analytics—from mappings, analyzers, Query DSL, and relevance scoring to aggregations and vector search—alongside hands-on shard management, query optimization, security, backups, and Java or Spring Data Elasticsearch integration. Within the **Advanced Queries and Analytics** chapter, this lesson compares Query DSL, SQL, and ES|QL on the exact same problems and shows when to choose each.

## 1. Three Query Approaches and Their Design Goals

### Query DSL: Directly Expressing Elasticsearch Search Capabilities

Query DSL is a JSON-based query language sent via the Search API. A single request can combine:

- **Query context:** determines matching documents and can compute relevance scores.
- **Filter context:** filters documents by true/false conditions without computing scores for those conditions.
- **Sort and pagination:** ordering and paginating via `from`/`size` or `search_after`.
- **Aggregations:** grouping and computing metrics over matching documents.
- **Highlight, suggest, inner_hits:** enhancing search user experiences.
- **Nested, geo, vector, and specialized queries:** controlling advanced search features.

Query DSL is suited when applications need fine-grained control over search behavior, ranking, and response structure. In exchange, JSON requests can grow verbose and deeply nested, especially with multiple `bool` branches or aggregations.

### Elasticsearch SQL: Expressing Queries in Rows and Columns

Elasticsearch SQL provides familiar SQL-like syntax: `SELECT`, `FROM`, `WHERE`, `GROUP BY`, `ORDER BY`, and `LIMIT`. Users can read Elasticsearch data as a set of logical tables and receive column/row results.

SQL is useful for ad hoc queries, reports, simple tabular analytics, and integration via JDBC or ODBC. Elasticsearch SQL supports only a subset of SQL compatible with Elasticsearch's data model and capabilities. You should not assume every syntax construct from a relational database management system will run as-is.

### ES|QL: Processing Data as a Pipeline

ES|QL is a pipeline query language. Queries typically start with `FROM`, then chain commands with `|`. Each command takes the table from the previous step and produces a new table.

Common commands:

- `FROM`: selects an index or data source.
- `WHERE`: filters rows by condition.
- `KEEP`, `DROP`, `RENAME`: selects, removes, or renames columns.
- `EVAL`: creates or computes columns.
- `STATS`: groups and calculates aggregates.
- `SORT`, `LIMIT`: orders and limits results.
- `ENRICH`: adds information from an enrich policy.
- `LOOKUP JOIN`: joins lookup data where version and configuration support it.

ES|QL is useful when a problem requires sequential data-transformation steps, needs the processing flow clearly expressed, or combines filtering, column calculation, and aggregation in a single query. ES|QL capabilities evolve by version; verify supported commands, functions, and data types in your cluster's version.

## 2. Preparing a Shared Dataset for Comparison

To compare fairly, all three query methods must use the same index, mapping, data, and business conditions. The example uses an **orders** index with the following fields:

| Field | Mapping | Meaning |
|---|---|---|
| order_id | keyword | Order ID |
| customer_id | keyword | Customer ID |
| status | keyword | Order status |
| region | keyword | Region |
| created_at | date | Creation timestamp |
| total | double | Total order value |

Create the index with an explicit mapping:

~~~json
PUT orders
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
      "region": {
        "type": "keyword"
      },
      "created_at": {
        "type": "date"
      },
      "total": {
        "type": "double"
      }
    }
  }
}
~~~

Sample data:

~~~http
POST _bulk
{"index":{"_index":"orders","_id":"o-1001"}}
{"order_id":"o-1001","customer_id":"c-01","status":"PAID","region":"north","created_at":"2026-11-03T09:15:00Z","total":125.5}
{"index":{"_index":"orders","_id":"o-1002"}}
{"order_id":"o-1002","customer_id":"c-02","status":"PAID","region":"south","created_at":"2026-11-05T11:20:00Z","total":240.0}
{"index":{"_index":"orders","_id":"o-1003"}}
{"order_id":"o-1003","customer_id":"c-03","status":"PENDING","region":"north","created_at":"2026-11-07T08:00:00Z","total":80.0}
{"index":{"_index":"orders","_id":"o-1004"}}
{"order_id":"o-1004","customer_id":"c-01","status":"PAID","region":"north","created_at":"2026-11-12T14:45:00Z","total":310.0}
{"index":{"_index":"orders","_id":"o-1005"}}
{"order_id":"o-1005","customer_id":"c-04","status":"CANCELLED","region":"west","created_at":"2026-11-15T16:10:00Z","total":55.0}
~~~

Running example problem: **compute the number of paid orders and total revenue by region in November 2026, sorted by revenue descending, returning at most 10 regions**.

Identical business conditions across all three queries:

- `status` equals `PAID`.
- `created_at` from the start of November to before the start of December 2026.
- Group by `region`.
- Compute order count and sum of `total`.
- Sort by revenue descending, taking 10 groups.

Using an inclusive lower bound and exclusive upper bound for time intervals avoids guessing the final instant of a day or month.

## 3. The Same Problem in Query DSL

Query DSL uses `bool.filter` to apply status and date-range conditions. Because the problem only needs statistics, set `size: 0` to omit the hits list. A `terms` aggregation groups by `region`; sub-metrics compute total revenue and order count.

~~~json
POST orders/_search
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "status": "PAID"
          }
        },
        {
          "range": {
            "created_at": {
              "gte": "2026-11-01T00:00:00Z",
              "lt": "2026-12-01T00:00:00Z"
            }
          }
        }
      ]
    }
  },
  "aggs": {
    "revenue_by_region": {
      "terms": {
        "field": "region",
        "size": 10,
        "order": {
          "revenue": "desc"
        }
      },
      "aggs": {
        "revenue": {
          "sum": {
            "field": "total"
          }
        },
        "order_count": {
          "value_count": {
            "field": "order_id"
          }
        }
      }
    }
  }
}
~~~

Notable points:

- `term` suits `status` with a `keyword` mapping, because the condition requires an exact value match.
- `range` expresses the time window on a `date` field.
- `filter` does not compute relevance scores for the filter conditions.
- `size: 0` omits hits, shrinking the response when only aggregations are needed.
- `terms` creates buckets per `region`.
- `order` inside the `terms` aggregation orders buckets by the `revenue` metric.

Results sit in `aggregations.revenue_by_region.buckets`. Each bucket has `key`, `doc_count`, `revenue.value`, and `order_count.value`. This is a structured JSON response suited for direct application consumption.

Note when running across multiple shards: `terms` aggregation gathers candidate buckets from each shard and reduces them on the coordinating node. Ordering buckets by a metric like descending sum can miss a bucket with a large total if that bucket was not among the top candidates sent up from shards. The example above illustrates syntax on small data; for reports requiring completeness or exact top buckets, check distributed accuracy, adjust `shard_size` where appropriate, or use a `composite` aggregation to paginate through all buckets and sort after collection.

Query DSL also allows multi-level aggregations, filter aggregations, pipeline aggregations, and other advanced features. When a problem requires exact control over response structure or full access to search features, Query DSL is usually the most direct choice.

## 4. The Same Problem in Elasticsearch SQL

SQL expresses the same conditions in a style familiar to report authors:

~~~json
POST /_sql?format=txt
{
  "query": "SELECT region, COUNT(*) AS order_count, SUM(total) AS revenue FROM orders WHERE status = 'PAID' AND created_at >= '2026-11-01T00:00:00Z' AND created_at < '2026-12-01T00:00:00Z' GROUP BY region ORDER BY revenue DESC LIMIT 10"
}
~~~

Reading the query clauses in order:

- `SELECT` picks columns to return and aggregate expressions.
- `FROM orders` selects the source index.
- `WHERE` filters status and time.
- `GROUP BY region` groups by region.
- `ORDER BY revenue DESC` sorts by revenue descending.
- `LIMIT 10` caps the row count.

With `format=txt`, results are formatted as a text table. You can use `format=json` to receive JSON with `columns` and `rows`, convenient for applications or analytics tools.

SQL makes reporting queries shorter and easier to read for authors used to relational thinking. However, verify Elasticsearch SQL's support for the functions, field types, and syntax used. An SQL query valid in PostgreSQL or MySQL is not guaranteed to be accepted by Elasticsearch SQL.

### Using SQL Cursors for Large Results

When results span many rows, SQL can return a cursor so the client retrieves data in batches. Example:

~~~json
POST /_sql?format=json
{
  "query": "SELECT order_id, customer_id, created_at, total FROM orders ORDER BY created_at DESC",
  "fetch_size": 1000
}
~~~

If the response includes a `cursor` field, send that cursor in the next request to fetch the next batch:

~~~json
POST /_sql?format=json
{
  "cursor": "CURSOR_VALUE"
}
~~~

When finished, close the cursor:

~~~json
POST /_sql/close
{
  "cursor": "CURSOR_VALUE"
}
~~~

`CURSOR_VALUE` is the actual value received from the previous response, not a fixed string. The client should close the cursor once finished reading to free related resources.

## 5. The Same Problem in ES|QL

ES|QL expresses the problem as a sequence of steps:

~~~json
POST /_query?format=txt
{
  "query": "FROM orders\n| WHERE status == \"PAID\" AND created_at >= TO_DATETIME(\"2026-11-01T00:00:00Z\") AND created_at < TO_DATETIME(\"2026-12-01T00:00:00Z\")\n| STATS order_count = COUNT(*), revenue = SUM(total) BY region\n| SORT revenue DESC\n| LIMIT 10"
}
~~~

Reading the pipeline from top to bottom:

1. `FROM orders` reads data from the `orders` index.
2. `WHERE` keeps paid orders within the time window.
3. `STATS` groups by `region` and computes order count and revenue.
4. `SORT` sorts by revenue descending.
5. `LIMIT` keeps at most 10 rows.

The `|` symbol shows that the output of the preceding command flows into the next command. This style is helpful when adding transformation steps without nesting multiple JSON objects.

Example adding a column classifying order size before aggregation:

~~~json
POST /_query?format=txt
{
  "query": "FROM orders\n| EVAL order_size = CASE(total >= 200, \"LARGE\", total >= 100, \"MEDIUM\", \"SMALL\")\n| WHERE status == \"PAID\"\n| STATS order_count = COUNT(*), revenue = SUM(total) BY region, order_size\n| SORT revenue DESC\n| LIMIT 20"
}
~~~

Here `EVAL` creates the `order_size` column; `STATS` groups by both `region` and `order_size`. When chaining multiple steps like normalization, classification, filtering, and aggregation, pipelines generally express processing order clearly.

Supported function names, expression syntax, and data types depend on the Elasticsearch version. Check the ES|QL reference for your cluster version before using functions like `CASE`, `TO_DATETIME`, or advanced commands in production.

## 6. Comparing Results and Expressiveness

For the same problem, the three APIs return results in three shapes:

| Criterion | Query DSL | Elasticsearch SQL | ES|QL |
|---|---|---|---|
| Expressiveness | JSON queries and aggregations | SQL statements | Command pipelines |
| Filtering data | `query`, `bool.filter` | `WHERE` | `WHERE` |
| Aggregation | `aggs` | `GROUP BY` and aggregate functions | `STATS` |
| Sorting | `sort`, `terms.order` | `ORDER BY` | `SORT` |
| Limiting results | `size`, bucket size | `LIMIT`, `fetch_size` | `LIMIT` and version-specific query mechanisms |
| Results | Hits and aggregation JSON | Columns and rows | Result table from pipeline |
| Relevance scoring | Direct control via query context | More limited than Query DSL | Depends on ES|QL full-text and score capabilities |
| Search feature control | Very granular | Follows supported SQL subset | Follows ES|QL commands and functions |
| Common integrations | REST API and Elasticsearch clients | JDBC, ODBC, REST SQL API | REST ES|QL and ES|QL-capable tools |

When using `format=json`, both SQL and ES|QL can return JSON data, but the result structures still differ. Query DSL returns a search response object with `hits`, `aggregations`, and metadata. SQL/ES|QL lean toward tabular output, suited for display or passing to downstream analysis steps.

Do not compare performance simply by character count of the query. An SQL query may translate into search work similar to Query DSL; an ES|QL pipeline can likewise perform multiple processing stages. Actual performance depends on shard count, document count, mappings, filter selectivity, aggregations, sorting, caching, and cluster resources.

## 7. Choosing by Search Problem Type

### Full-Text Search and Relevance Ranking

When searching products by name/description, boosting one field, combining multiple queries, and tuning relevance scores, Query DSL is usually the best fit.

Example:

~~~json
POST products/_search
{
  "size": 20,
  "query": {
    "multi_match": {
      "query": "wireless mechanical keyboard",
      "fields": [
        "name^3",
        "description"
      ],
      "type": "best_fields"
    }
  },
  "highlight": {
    "fields": {
      "name": {},
      "description": {}
    }
  }
}
~~~

`name^3` boosts the `name` field relative to `description`. `highlight` returns matching text snippets for UI highlighting. Controls such as `bool` queries, `minimum_should_match`, `function_score`, `rescore`, or specialized queries fit naturally in Query DSL.

SQL and ES|QL support full-text capabilities through the functions and features available in their respective versions, but when deep control over scoring, highlighting, nested queries, or specialized search responses is needed, carefully verify expressiveness before choosing them.

### Reporting and Tabular Queries

For requirements like monthly revenue, order counts by status, top customers, or regional breakdowns, SQL can be an intuitive choice for teams comfortable with SQL.

ES|QL excels when reports need multiple transformation steps, such as filtering data, computing derived columns, multi-dimensional grouping, sorting, and limiting results. Query DSL can still perform these aggregations, though nested aggregation structures can become longer.

### Vector Queries and Hybrid Search

When kNN, semantic search, hybrid search, or combining lexical queries with vector queries is required, Query DSL provides detailed control over search requests per feature and version. Capabilities related to vector and semantic search continue expanding in ES|QL across versions; do not assume two interfaces support the exact same feature set.

Before choosing SQL or ES|QL for a vector query, check version documentation, vector field types, scoring mechanics, filtering, and candidate limits. If a search feature is not yet supported by that language, use Query DSL or the dedicated API.

## 8. Comparing the Same Problem Across Operational Criteria

| Decision Criterion | Query DSL fits when | SQL fits when | ES|QL fits when |
|---|---|---|---|
| Search complexity | Needs nested, scoring, highlight, suggest, geo, or vector | Filters and calculations are relatively standard | Has a multi-step transformation and analytics chain |
| Author | Developer integrating Elasticsearch | Analyst or developer familiar with SQL | Analyst/engineer who prefers pipelines |
| Output | Application needs hits, scores, highlights, and aggregation JSON | Row/column table or BI connector | Table after a processing pipeline |
| Integration | REST API and Elasticsearch clients | JDBC/ODBC and SQL REST API | REST ES|QL and supporting tools |
| Flexibility | High for search features | Bounded by supported SQL subset | Bounded by supported commands/functions |
| Maintainability | Needs JSON structure and builder conventions | Readable SQL for tabular queries | Pipeline clearly shows each step |

Multiple languages can be used within the same system. For example:

- Product search pages use Query DSL for ranking and highlighting.
- Revenue dashboards use SQL for grouping and calculations.
- Log investigations or multi-step data analytics use ES|QL.
- A backend application can call different APIs per endpoint, provided mappings, permissions, and data semantics remain consistent.

## 9. Translating and Inspecting Queries

### Translating SQL to Query DSL

Elasticsearch SQL provides the Translate API to see how an SQL statement translates into Query DSL:

~~~json
POST /_sql/translate
{
  "query": "SELECT order_id, total FROM orders WHERE status = 'PAID' ORDER BY total DESC LIMIT 10"
}
~~~

The API returns the corresponding query representation if the SQL statement is supported. This is useful for learning how Elasticsearch executes an SQL query or investigating behavioral differences. Translation does not mean every SQL feature is strictly equivalent to a Search API request crafted by an application.

### Validating Query DSL

You can use the Validate Query API to check syntax and request explanations:

~~~json
POST orders/_validate/query?explain=true
{
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "status": "PAID"
          }
        }
      ]
    }
  }
}
~~~

When investigating query cost, the Profile API can provide timing details across execution phases. Profiling introduces overhead, so enable it only during diagnostics and re-measure with normal requests.

### Inspecting ES|QL

ES|QL has its own syntax and data types. When a query fails, check in sequence: data source, field names, field types, expressions, functions, and command order. A column created with `EVAL` exists in the pipeline only from the point of creation onward; it cannot be referenced in an earlier step.

You can start with a minimal pipeline:

~~~json
POST /_query?format=txt
{
  "query": "FROM orders\n| LIMIT 5"
}
~~~

Then add `WHERE`, `EVAL`, `STATS`, or `SORT` one command at a time to isolate errors. This technique is particularly helpful when a pipeline contains many expressions and functions.

## 10. Performance and Key Differences to Note

### Filtering and Scoring

In Query DSL, `bool.filter` expresses non-scoring filter conditions, while `must` and `should` can contribute to relevance. When matching exact status, IDs, or date ranges, filter context is usually appropriate. When searching text that needs ranking, query context is essential.

SQL `WHERE` and ES|QL `WHERE` primarily express conditions to keep or discard rows. They do not offer the same level of scoring control as Query DSL constructs. If scoring is part of product logic, verify exactly how the chosen API supports it.

### Aggregations and STATS

Query DSL has many aggregation types: bucket, metric, pipeline, and nested structures. SQL provides familiar aggregate functions and `GROUP BY`. ES|QL uses `STATS` to group and compute metrics.

A `terms` aggregation in Query DSL has dedicated options such as `size`, `shard_size`, `order`, and bucket handling. `GROUP BY` or `STATS BY` do not necessarily share identical semantics or control knobs. When results require exactness in cardinality, bucket ordering, or bucket pagination, check the limits and calculation behavior of each API.

### Pagination and Large Results

- Query DSL has `from`/`size` for shallow pagination. For deep pagination, consider `search_after` and Point in Time (PIT) when a consistent view is needed.
- SQL supports `fetch_size` and cursors to retrieve results in batches.
- ES|QL has `LIMIT` and version-specific query/pagination mechanisms. Check API and cluster response limits for large results.

Do not load large datasets into application memory just to process them further if filtering and aggregation can happen close to storage. Choose fetch sizes, limits, and pagination strategies according to data volume, API limits, and client resources.

### Measure Instead of Guessing

When comparing the three query approaches:

1. Use the same index, mapping, data, and time window.
2. Use the same filter conditions and calculation logic.
3. Run multiple iterations to account for caching and background load.
4. Record p50/p95 latency, response size, and returned row/bucket counts.
5. Observe CPU, heap, disk I/O, search thread pools, and shard load.
6. Measure on both the Elasticsearch side and the client side.
7. Test under concurrency close to production.

Do not leave profiling enabled throughout benchmarks because its overhead can skew results. Measure normal requests first, then use diagnostic tools to pinpoint causes when significant differences appear.

## 11. Access Permissions and Data Safety

Query DSL, SQL, and ES|QL all access data inside the cluster, so permissions should be granted according to the actual indices and tasks. Do not grant reporting users cluster admin privileges merely because they need to run queries.

Principles:

- Grant `read` privileges on the specific indices or data streams.
- Separate permissions for managing templates, ingest pipelines, and cluster settings from query permissions.
- Restrict field-level or document-level access if data is sensitive and your version supports it.
- Do not include personal data, tokens, or secrets inside queries, logs, or unprotected dashboards.
- Bound query size, execution duration, and result counts at the application layer.
- Validate user-generated queries to prevent overly broad queries or abnormal load.

Different syntax does not alter data-protection responsibilities. More readable SQL or ES|QL does not mean a query is automatically safer than Query DSL.

## 12. Workflow for Selecting a Query Method

When starting a new requirement, follow this sequence:

1. **Define the output:** do you need a list of documents, relevance scores, highlights, bucket aggregations, or a tabular result?
2. **Identify the problem type:** interactive search, reporting, multi-step analysis, or vector queries?
3. **Check mappings:** do fields have appropriate types for exact match, full-text, range, sort, and aggregation?
4. **Choose the interface:** Query DSL for deep search control; SQL for familiar tabular queries; ES|QL for transformation and analytics pipelines.
5. **Write a minimal query:** start from the filter or source, then add scoring, grouping, or transformations.
6. **Compare semantics:** confirm all approaches filter the same dataset and compute the same metric.
7. **Benchmark performance:** use representative data and production-like load.
8. **Package into the application:** standardize query builders, parameters, timeouts, permissions, and error handling.
9. **Monitor operations:** track latency, errors, response size, and result counts without logging sensitive payloads.

## 13. Common Misconceptions

- **Treating SQL as full relational SQL:** Elasticsearch SQL has a specific syntax subset and capabilities; check its limits.
- **Treating ES|QL as merely alternative syntax for Query DSL:** ES|QL is a data-processing pipeline with its own commands and semantics.
- **Comparing queries by line count or JSON length:** you must compare identical semantics over identical data.
- **Using `term` on a `text` field to find phrases:** exact match needs a `keyword` field or appropriate sub-field; full-text typically uses a `match` query.
- **Using scoring queries for pure filter conditions:** filter context is more suitable when relevance scores are not needed.
- **Assuming `GROUP BY`, `terms`, and `STATS` are completely equivalent:** each API has distinct semantics and limits.
- **Using `LIMIT` instead of a large-pagination strategy:** consider cursors, `search_after`, PIT, and version-specific limits.
- **Assuming the same query runs on every version:** syntax, functions, and features change across versions.
- **Skipping permission checks:** a syntactically valid query can still be rejected for lacking privileges.
- **Choosing a language by preference while ignoring product requirements:** ranking, highlighting, nested, and vector search may dictate a specific interface.

## 14. Pre-Production Checklist

- [ ] Defined outputs and business semantics.
- [ ] Mappings support the required filtering, search, sorting, and aggregations.
- [ ] Selected Query DSL, SQL, or ES|QL based on actual capabilities.
- [ ] Verified examples and syntax on the target cluster version.
- [ ] Cross-checked results using identical data and conditions.
- [ ] Bounded returned hits, buckets, or rows.
- [ ] Selected a pagination strategy for large results.
- [ ] Checked timeouts, concurrency, and resource limits.
- [ ] Measured latency and response size under representative load.
- [ ] Granted least-privilege read permissions.
- [ ] Logs and metrics do not expose sensitive data.
- [ ] Regression tests in place when mappings, templates, or Elasticsearch versions change.

Query DSL, Elasticsearch SQL, and ES|QL are three interfaces serving different workflows on the same data platform. Choose Query DSL when you need deep control over search behavior, choose SQL when you need familiar tabular queries, and choose ES|QL when you need an explicit data-transformation pipeline. What matters most is keeping semantics consistent, verifying version capabilities, and benchmarking performance against the same real-world problem.
