# Controlling Responses with `pretty`, `human`, and `filter_path`

## 1. Context and Lesson Objectives

When working with Elasticsearch through the REST API, a request often returns quite long JSON: cluster metadata, shard info, total result counts, relevance scores, document lists, or multi-level statistics. Three common query parameters that help **control how data is formatted and how much is included in the response** are:

- `pretty`: formats JSON cleanly using indentation and line breaks.
- `human`: adds statistical values formatted in a human-friendly way.
- `filter_path`: includes or excludes desired branches within the response structure.

This content belongs to the **REST API** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. Throughout the journey of learning Elasticsearch—from mappings, analyzers, Query DSL, relevance scoring, aggregations, and vector search to shard administration, query tuning, security, backups, and Java/Spring Data Elasticsearch integration—reading responses accurately is a foundational skill. A concise response makes debugging and monitoring convenient; however, **response filtering does not replace data filtering, access control, or query execution optimization**.

After this lesson, you will be able to:

1. Use and distinguish `pretty=true`, `human=true`, and `filter_path=...` on the REST API.
2. Write filter paths using dot notation, multiple field combinations, `*` and `**` wildcards, and `-` exclusion filters.
3. Distinguish response filtering from `_source` filtering, query conditions, and other response-trimming options.
4. Use all three parameters in hands-on commands, verify outputs, and handle errors when required fields are hidden.
5. Apply them appropriately across development, monitoring, and application integration.

> **Scope:** Examples are based on the Elasticsearch JSON REST API. Values for `took`, `_score`, uptime, and node statistics in sample responses vary by data, cluster, and execution time.

## 2. Where Do the Three Parameters Take Effect?

A search request goes through these conceptual steps:

~~~mermaid
flowchart LR
    A["HTTP request<br/>endpoint + query + body"] --> B["Elasticsearch<br/>executes search / stats"]
    B --> C["Constructs response content"]
    C --> D["human: human-readable<br/>values when supported"]
    D --> E["filter_path: selects<br/>JSON branches to return"]
    E --> F["pretty: formats<br/>JSON for display"]
    F --> G["HTTP response<br/>status + body"]
~~~

The diagram illustrates **logical roles**, not a guaranteed internal execution order inside Elasticsearch. All three parameters are passed via the **URL query string**, not inside Query DSL in the JSON body.

| Parameter | Common values | Effect | Does not change |
|---|---|---|---|
| `pretty` | `true`, `false` | JSON line breaks/indentation | Which documents match or relevance scores |
| `human` | `true`, `false` | Adds/configures display of certain stats in readable units | Underlying raw statistical values |
| `filter_path` | Comma-separated paths | Includes/excludes branches in JSON response | Query, matching document set, access permissions |

General request syntax:

~~~http
GET /_cluster/health?pretty=true&human=true&filter_path=cluster_name,status,number_of_nodes
~~~

In this URL, `&` separates query parameters; `filter_path` takes **one string** containing multiple comma-separated expressions. In this example, `human=true` may not produce a visible difference because the selected fields do not have time/size unit representations. To observe the effect of `human`, use APIs that return appropriate statistics.

### Where to Call the Elasticsearch REST API?

You can try commands like `GET /_cluster/health?...` in **Kibana Dev Tools Console**. When calling directly from an application, terminal, or Java client, the URL needs scheme/host, credentials, and proper permissions. Some monitoring endpoints require cluster monitoring privileges; having permission to call `_search` does not automatically grant permission to read `_nodes/stats`.

Console may automatically indent JSON, so the difference made by `pretty` is clearer when viewing raw HTTP responses via an HTTP client or `curl`.

## 3. `pretty`: Easier-to-Read JSON While Debugging

### 3.1. Default and How to Enable

A standard request:

~~~http
GET /_cluster/health
~~~

The same request with pretty formatting:

~~~http
GET /_cluster/health?pretty=true
~~~

Both forms request **the exact same health information**. With `pretty=true`, JSON objects and arrays use indentation and newlines, making it convenient to inspect logs or compare visually. `pretty=false` produces a more compact JSON response. Official documentation recommends `pretty=true` **for debugging purposes**.

Assuming the cluster returns the fields below, you can visualize the difference:

**Illustrative response without `pretty`:**

~~~json
{"cluster_name":"demo-cluster","status":"green","number_of_nodes":3}
~~~

**Illustrative response with `pretty=true`:**

~~~json
{
  "cluster_name": "demo-cluster",
  "status": "green",
  "number_of_nodes": 3
}
~~~

Only three fields are excerpted here for comparison; the actual `_cluster/health` endpoint returns many more fields unless `filter_path` is used.

### 3.2. When Should You Enable It?

- When learning the API or debugging manually: easier to read nested structures.
- When analyzing an individual error: easier to locate `error`, `root_cause`, `_shards`, or `hits` branches.
- When writing technical documentation: formatted output helps readers follow along.

In high-volume application API calls, do not enable `pretty` just to make data visually pleasing: indentation and newlines increase response size, network transfer cost, and serialization overhead. If you need readable JSON on a developer machine, format it on the client side without requiring the server to always emit pretty output.

**`pretty` does not mean "beautifying search results"**. It does not reorder documents, change `_score`, hide metadata, or automatically speed up queries.

### 3.3. `pretty` vs. `format=yaml`

Elasticsearch also supports `format=yaml` on appropriate REST APIs to receive output in YAML format. That changes the **output format**, whereas `pretty` only makes JSON more readable. Verify which format your program expects; a JSON parser should not receive YAML simply because a reader finds YAML more convenient.

## 4. `human`: Human-Readable Statistics Representation

### 4.1. Why Is `human` Needed?

Elasticsearch normally represents sizes and durations as raw numbers so applications can process them consistently:

- `heap_used_in_bytes: 1048576`
- `uptime_in_millis: 3600000`

With `human=true`, supporting statistics APIs can also return readable fields such as:

- `heap_used: "1mb"` (illustrative value; rounding/units depend on field and version).
- `uptime: "1h"`.

**Default is `human=false`.** With `human=false`, raw numeric data remains suitable for automated monitoring, threshold checks, and time-series storage. Not every endpoint or every field has a human-readable representation.

### 4.2. Example with JVM Statistics

Calling the JVM stats API:

~~~http
GET /_nodes/stats/jvm?human=true&pretty=true&filter_path=nodes.*.name,nodes.*.jvm.uptime,nodes.*.jvm.uptime_in_millis
~~~

Condensed illustrative response:

~~~json
{
  "nodes": {
    "node-a1": {
      "name": "es-data-01",
      "jvm": {
        "uptime": "1h",
        "uptime_in_millis": 3600000
      }
    }
  }
}
~~~

`node-a1` is a placeholder ID. Actual node names, counts, and uptimes will differ. The `_nodes/stats/jvm` endpoint requires appropriate cluster monitoring permissions.

Try disabling `human`:

~~~http
GET /_nodes/stats/jvm?human=false&filter_path=nodes.*.jvm.uptime,nodes.*.jvm.uptime_in_millis
~~~

The typical response retains only the numeric form:

~~~json
{
  "nodes": {
    "node-a1": {
      "jvm": {
        "uptime_in_millis": 3600000
      }
    }
  }
}
~~~

**Proper interpretation:** the text-formatted value does not alter the underlying raw millisecond count. Never build alerting rules comparing strings like `"10h" > "9h"` or `"2gb" > "900mb"`; use numeric fields such as `*_in_millis` or `*_in_bytes` and format them in the UI.

### 4.3. Appropriate Usage

| Context | Recommendation |
|---|---|
| Inspecting stats manually | `human=true&pretty=true` if the endpoint provides suitable fields |
| Resource collectors, monitoring pipelines | `human=false`, keep raw numeric formats |
| Dashboards needing both values and labels | Store numeric values; format at the display layer |
| Differences across Elasticsearch versions | Verify exact field names and units per actual API/version |

Do not mistake `human=true` for a unit conversion on stored data: it is purely a display option for **statistical responses**.

## 5. `filter_path`: Reducing Returned JSON

### 5.1. Including Only Needed Fields (Include)

When calling `/_search`, a response typically includes several metadata groups:

~~~json
{
  "took": 4,
  "timed_out": false,
  "_shards": {
    "total": 1,
    "successful": 1,
    "skipped": 0,
    "failed": 0
  },
  "hits": {
    "total": {
      "value": 2,
      "relation": "eq"
    },
    "max_score": 1.2,
    "hits": [
      {
        "_index": "lesson_response_demo",
        "_id": "p-001",
        "_score": 1.2,
        "_source": {
          "name": "Học Elasticsearch",
          "category": "book",
          "price": 250000
        }
      }
    ]
  }
}
~~~

This is a condensed example to show structure. If an application needs only execution time, total hits, IDs, and relevance scores:

~~~http
GET /lesson_response_demo/_search?filter_path=took,hits.total,hits.hits._id,hits.hits._score
~~~

Illustrative response:

~~~json
{
  "took": 4,
  "hits": {
    "total": {
      "value": 2,
      "relation": "eq"
    },
    "hits": [
      {
        "_id": "p-001",
        "_score": 1.2
      }
    ]
  }
}
~~~

Note: the sample response above illustrates **one hit** among available hits; actual hit count depends on `size` and data. In real requests, Elasticsearch does not limit hits just because `filter_path` keeps only two hit fields.

Syntax:

~~~text
filter_path=path.to.field1,path.to.field2,...
~~~

Path segments are joined by **dots**. For arrays like `hits.hits`, the path continues into each object element; you do not add array indices.

### 5.2. Keeping Specific Fields Inside `_source`

A common misconception is thinking `filter_path=hits.hits._source` limits the fields inside `_source`. That only keeps the `_source` branch itself, which may contain all fields of the document.

When the goal is to return only a few document fields, combine `_source` filtering with `filter_path`:

~~~http
GET /lesson_response_demo/_search?filter_path=hits.hits._source&_source=name,price
~~~

Illustrative response:

~~~json
{
  "hits": {
    "hits": [
      {
        "_source": {
          "name": "Học Elasticsearch",
          "price": 250000
        }
      }
    ]
  }
}
~~~

In this request:

- `_source=name,price` specifies which document fields are returned inside `_source`.
- `filter_path=hits.hits._source` retains only the `_source` branch in the **response envelope**.

With Query DSL in the body, you can use the equivalent syntax to limit `_source`:

~~~http
POST /lesson_response_demo/_search?filter_path=hits.hits._source
Content-Type: application/json

{
  "_source": ["name", "price"],
  "query": {
    "match_all": {}
  },
  "size": 2
}
~~~

Both filter mechanisms have distinct responsibilities:

| Mechanism | What does it select? | Example |
|---|---|---|
| `filter_path` | Branches of the **HTTP response** structure | `hits.total,hits.hits._id` |
| `_source` includes/excludes | Document content fields inside `_source` | `_source=name,price` |
| `query.bool.filter` | Which documents **qualify as matches** | `term: {category: "book"}` |
| `size` | Maximum number of hits in the result page | `size=2` |
| `sort` | Order of hits | `sort=price:asc` |

`filter_path` does not replace `size`, `sort`, `query`, `post_filter`, `_source`, or `search_after` pagination. It only changes **which parts of the JSON are emitted to the client**.

### 5.3. Wildcard `*`: Matching Field Names

The `*` character matches any field name pattern at that position. Example from the cluster state API:

~~~http
GET /_cluster/state?filter_path=metadata.indices.*.stat*
~~~

Meaning:

- `metadata.indices`: enters the index metadata section.
- `*`: matches each index name under `indices`.
- `stat*`: matches field names starting with `stat`, such as `state`.

Illustrative response:

~~~json
{
  "metadata": {
    "indices": {
      "products_v1": { "state": "open" },
      "orders_v1": { "state": "open" }
    }
  }
}
~~~

Because index names can vary, `*` saves you from writing every explicit path.

### 5.4. Wildcard `**`: Crossing Nested Levels

`**` is used for deeply nested structures when the exact depth is inconvenient to specify:

~~~http
GET /_cluster/state?filter_path=routing_table.indices.**.state
~~~

Illustrative response:

~~~json
{
  "routing_table": {
    "indices": {
      "products_v1": {
        "shards": {
          "0": [
            { "state": "STARTED" },
            { "state": "STARTED" }
          ]
        }
      }
    }
  }
}
~~~

`**` is helpful for deeply nested structures, but it can pull in more fields than intended if schemas change. Using more specific paths makes responses easier to control, especially on large metadata endpoints.

### 5.5. Exclusion Filter `-` (Exclude)

If you want to keep almost the entire response and omit just one part, prefix the expression with `-`:

~~~http
GET /lesson_response_demo/_count?filter_path=-_shards
~~~

Response when there are two documents:

~~~json
{
  "count": 2
}
~~~

`_shards` is no longer in the response body. This **does not mean Elasticsearch skipped shards when performing the count**.

Multiple exclusions can also be combined:

~~~http
GET /_cluster/state?filter_path=-routing_table,-nodes,-blocks
~~~

Do this only when you know clearly which details can be omitted. An overly broad exclusion filter can hide information needed to analyze cluster state.

### 5.6. Mixing Include and Exclude

Elasticsearch supports both include and exclude filters in one string:

~~~http
GET /_cluster/state?filter_path=metadata.indices.*.state,-metadata.indices.tmp-*
~~~

Assuming indices `products_v1`, `orders_v1`, and `tmp-import-01` exist, the filtered response becomes:

~~~json
{
  "metadata": {
    "indices": {
      "products_v1": { "state": "open" },
      "orders_v1": { "state": "open" }
    }
  }
}
~~~

**Rule:** Elasticsearch applies **exclude expressions first**, and then applies **include expressions** to the remaining result. Therefore, adding a branch to include cannot bring back a branch already removed by exclude.

### 5.7. Empty Results or Missing Fields: How to Interpret?

Example:

~~~http
GET /_cluster/health?filter_path=does_not_exist
~~~

If the path does not match any returned field, the response may be empty or omit the requested field. Before concluding the cluster has no data, rerun the request **without `filter_path`** to inspect the original structure.

For APIs whose response shape changes across success, failure, or restricted permissions, avoid relying on an overly narrow fixed path and inferring from a missing field that a business event did not occur.

## 6. Hands-On Lab: From Full Response to Minimal Response

The following commands use **Kibana Dev Tools Console** syntax. The examples assume Elasticsearch is running and the account has permissions to create indices, write documents, search, and read cluster health in a learning environment.

### Step 1 — Create a Test Index

~~~http
PUT /lesson_response_demo
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "name": { "type": "text" },
      "category": { "type": "keyword" },
      "price": { "type": "long" },
      "in_stock": { "type": "boolean" }
    }
  }
}
~~~

Note: creating an index with an existing name will fail, so this lab fits a fresh environment. Do not run these write operations on production indices.

### Step 2 — Add Sample Data

~~~http
PUT /lesson_response_demo/_doc/p-001?refresh=true
Content-Type: application/json

{
  "name": "Học Elasticsearch từ cơ bản",
  "category": "book",
  "price": 250000,
  "in_stock": true
}
~~~

~~~http
PUT /lesson_response_demo/_doc/p-002?refresh=true
Content-Type: application/json

{
  "name": "Thực hành Elasticsearch REST API",
  "category": "book",
  "price": 320000,
  "in_stock": true
}
~~~

~~~http
PUT /lesson_response_demo/_doc/p-003?refresh=true
Content-Type: application/json

{
  "name": "Sổ tay kiến trúc cơ sở dữ liệu",
  "category": "book",
  "price": 180000,
  "in_stock": false
}
~~~

`refresh=true` is used for demonstration purposes: after writing, documents can be found immediately by search. In high-throughput write pipelines, consider refresh intervals, bulk indexing, and near real-time requirements; do not automatically add `refresh=true` to every production request.

### Step 3 — Observe the Raw Query Response

~~~http
POST /lesson_response_demo/_search
Content-Type: application/json

{
  "query": {
    "match": {
      "name": "Elasticsearch"
    }
  },
  "size": 2
}
~~~

Look for these groups:

- `took`, `timed_out`: processing duration and timeout status.
- `_shards`: overview of participating shards.
- `hits.total`: total result count and `relation`.
- `hits.hits`: list of results; each hit may include `_id`, `_score`, and `_source`.

Normally documents `p-001` and `p-002` match. `_score` and ordering can vary depending on analyzer, version, data volume, and relevance factors.

### Step 4 — Receive Only Information Needed for a Search Listing

~~~http
POST /lesson_response_demo/_search?pretty=true&filter_path=took,hits.total,hits.hits._id,hits.hits._score,hits.hits._source
Content-Type: application/json

{
  "query": {
    "match": {
      "name": "Elasticsearch"
    }
  },
  "_source": ["name", "price"],
  "size": 2
}
~~~

Illustrative response:

~~~json
{
  "took": 3,
  "hits": {
    "total": {
      "value": 2,
      "relation": "eq"
    },
    "hits": [
      {
        "_id": "p-002",
        "_score": 0.65,
        "_source": {
          "name": "Thực hành Elasticsearch REST API",
          "price": 320000
        }
      },
      {
        "_id": "p-001",
        "_score": 0.62,
        "_source": {
          "name": "Học Elasticsearch từ cơ bản",
          "price": 250000
        }
      }
    ]
  }
}
~~~

This example illustrates the response shape; do not hardcode `took`, scores, or exact ordering when running against a live cluster.

In this request:

1. `query.match` determines **matching documents**.
2. `size=2` limits the **number of hits in the page**.
3. `_source` keeps **two fields** from the document content.
4. `filter_path` retains **essential metadata** and the `hits.hits._source` branch.
5. `pretty=true` makes **JSON easier to read**.

Each piece has a distinct responsibility and can be used independently.

### Step 5 — Try `human` with a Statistics API

~~~http
GET /_nodes/stats/jvm?human=true&filter_path=nodes.*.jvm.uptime,nodes.*.jvm.uptime_in_millis
~~~

Enable `pretty=true` if easier reading is helpful. Then change `human=true` to `human=false` to compare the JVM stats fields. If you encounter a 403 error, check the account's monitoring privileges rather than modifying Query DSL.

### Step 6 — Create a Compact Count Output

~~~http
GET /lesson_response_demo/_count?filter_path=count
~~~

Expected response after three successful writes:

~~~json
{
  "count": 3
}
~~~

For operational health checks, you can trim `_cluster/health`:

~~~http
GET /_cluster/health?pretty=true&filter_path=cluster_name,status,number_of_nodes,active_shards,unassigned_shards
~~~

The `status`, `active_shards`, and `unassigned_shards` fields can be helpful for a quick cluster overview. However, a trimmed set of health fields does not replace root-cause analysis when a cluster has an incident.

### Step 7 — Preserve Error Information During Testing

First, send a request with an invalid query parameter to observe the error response:

~~~http
GET /lesson_response_demo/_search?size=not_a_number
~~~

When debugging errors, prefer **omitting `filter_path`**, or ensure `error` and `status` branches remain visible. Selecting only `hits.hits._id` can hide the server's explanation of the failure.

For HTTP clients, always read the **HTTP status code** from the response, even when the body has been trimmed. A 4xx or 5xx status does not become a success simply because the JSON was filtered.

## 7. Using `curl` and Proper URL Encoding

From a terminal, query strings can contain `&`, `*`, commas, or `-`. Quote URLs properly for your shell and encode parameters when needed. Using `curl -G --data-urlencode` avoids manually assembling complex URL strings.

Illustrative example over HTTPS:

~~~bash
curl -sS -G 'https://es.example.invalid:9200/_cluster/health' \
  -H 'Authorization: ApiKey YOUR_API_KEY' \
  --data-urlencode 'pretty=true' \
  --data-urlencode 'filter_path=cluster_name,status,number_of_nodes'
~~~

`es.example.invalid` and `YOUR_API_KEY` are placeholder values; replace them with your authorized environment's endpoint and credentials. Never commit real API keys to repositories or logs. On Windows PowerShell, you can call `curl.exe` and write parameters on a single line or using PowerShell's line continuation syntax; the backslash line continuations above are Unix-style shell syntax.

Example with wildcards:

~~~bash
curl -sS -G 'https://es.example.invalid:9200/_cluster/state' \
  -H 'Authorization: ApiKey YOUR_API_KEY' \
  --data-urlencode 'filter_path=metadata.indices.*.state,-metadata.indices.tmp-*'
~~~

For requests with a JSON body, continue using `-H 'Content-Type: application/json'` and `--data-binary @request.json` when reading the body from an appropriate file. `pretty`, `human`, and `filter_path` remain URL query parameters.

## 8. Common Mistakes and How to Fix Them

### 8.1. Assuming `filter_path` Reduces the Number of Queried Documents

Wrong:

~~~http
GET /lesson_response_demo/_search?filter_path=hits.hits._id
~~~

This request still runs the default search logic and merely returns the ID branch of each hit. To filter by category and reduce hit count, specify the query and `size` accordingly:

~~~http
POST /lesson_response_demo/_search?filter_path=hits.hits._id
Content-Type: application/json

{
  "query": {
    "term": {
      "category": "book"
    }
  },
  "size": 5
}
~~~

Do not confuse **response filtering** with **document filtering**.

### 8.2. Stripping Metrics Needed by the Application

For example, a UI computes total results from `hits.total.value`. If the client requests only `hits.hits._source`, the JSON no longer contains `hits.total`. The search still executes, yet pagination calculation code may fail or display incorrect numbers.

**Fix:** identify the exact response schema the client actually consumes before attempting to trim it. For instance, retain:

~~~text
filter_path=took,hits.total,hits.hits._id,hits.hits._source
~~~

If an exact hit count is needed on a large dataset, also evaluate the search API's `track_total_hits` setting; merely keeping `hits.total` does not make counting more exact.

### 8.3. Enabling `human=true` and Treating Strings as Numbers

Do not compute RAM thresholds from the string `"1gb"`, or compare durations like `"2h"` lexicographically as text. Use `*_in_bytes`, `*_in_millis`, and corresponding quantitative numeric fields.

### 8.4. Over-Relying on Broad Wildcards

`filter_path=**.name` can match multiple `name` fields at different nesting levels. When the response schema changes, the returned fields may be broader than originally intended.

**Fix:** prefer explicit paths when defining long-lived API contracts, such as `hits.hits._source.name` if the API structure fits, or combine `_source=name` with `filter_path=hits.hits._source`.

### 8.5. Using `filter_path` as a Security Mechanism

`filter_path` is **not an authorization or data protection mechanism**. Clients can modify query strings if permitted to call the endpoint. Application APIs and Elasticsearch permissions must be designed separately: index only necessary data, enforce role/tenant authorization, filter in a trusted tier, and restrict direct cluster access.

`_source` filtering is likewise a per-request field selection option; it does not replace access control over sensitive data.

### 8.6. Hiding Error Signals in the Bulk API

A Bulk API response can include `errors`, `items`, and per-operation errors even when the HTTP request succeeds at the protocol level. Choosing an overly narrow `filter_path` to “keep output tidy” can cause operators to miss failed documents.

A useful expression when inspecting bulk results:

~~~text
filter_path=errors,items.*.status,items.*.error
~~~

You still must inspect individual item statuses according to business rules. `errors` is an overall indicator, while per-item errors provide the context needed for retry handling. Do not strip error structures before the system has extracted and recorded necessary details.

### 8.7. Confusing JSON Statistics APIs with CAT APIs

CAT APIs are designed primarily for **humans reading text tables**; some endpoints offer `format=json` and specific column-selection parameters. Do not assume all CAT table formatting options behave identically to `pretty/human/filter_path` on JSON APIs.

For applications and automated collectors, prefer JSON REST APIs with well-defined schemas and filter responses according to clear data contracts.

### 8.8. Looking Only at `took` and Ignoring Network Latency

`took` measures search processing time reported by Elasticsearch. It is not a full measurement of every hop from browser to server and back. Reducing response size with `filter_path` can lower bytes transferred and client parse cost, but does not by itself prove reduced Query DSL, shard fan-out, or relevance scoring cost.

When optimizing performance, measure end-to-end latency, `took`, payload size, hit counts, and cluster load separately on a representative workload.

## 9. Choosing Parameters for Real-World Scenarios

| Scenario | Recommended setup | Reason |
|---|---|---|
| Reading responses while learning the API | `pretty=true` | Easy to inspect JSON branches |
| Viewing node uptime and memory | `human=true&pretty=true` | Provides readable statistical representations |
| Collectors gathering quantitative stats | `human=false` | Keeps numeric fields and standard units |
| Search UI needing only ID, name, price | `filter_path=hits.hits._id,hits.hits._source` + `_source=name,price` | Reduces metadata and document field payload |
| Pagination relying on total hits | Add `hits.total` to `filter_path` | Preserves pagination information |
| Quick cluster health check | `filter_path=cluster_name,status,number_of_nodes` | Condenses displayed metadata |
| Investigating 4xx/5xx | Omit `filter_path` or keep `error,status` | Avoids hiding error causes |
| Inspecting bulk results | Keep `errors` and item status/error | Detects per-operation failures |
| Optimizing slow queries | Use Query DSL, mappings, profiling, and benchmarks | These three parameters do not change search logic |

With Java or Spring Data Elasticsearch applications, the same principles apply as with the REST API: requests are sent via the appropriate HTTP/client layer, and the response types your program maps to must match the fields actually returned. If the Java client deserializes into a response object expecting mandatory fields, do not strip required fields with `filter_path`. Exact option names and query-parameter support depend on your Java client or Spring Data Elasticsearch version.

## 10. Practice Exercises

**Exercise 1 — Compare Formatting:** Call `GET /_cluster/health` before and after adding `pretty=true`. Use an HTTP client that shows the raw body and compare byte size/indentation. Explain why the cluster status does not change.

**Exercise 2 — Explore `human`:** Run `GET /_nodes/stats/jvm?human=true` and then `human=false`. Find a pair of `uptime` and `uptime_in_millis` fields. If you lack permissions, record the error and identify the privilege needed in a lab environment.

**Exercise 3 — Return Exact UI Data:** On the `lesson_response_demo` index, search for `"Elasticsearch"`. Design a request returning only `_id`, `name`, `price`, total hits, and `took`; exclude `_shards`, `max_score`, and `_index`. Use both Query DSL `_source` and `filter_path`.

**Exercise 4 — Include/Exclude:** Query `_cluster/state` with `metadata.indices.*.state`; then exclude indices starting with `tmp-`. Observe the output and explain the order in which exclude and include are evaluated. Run this only in a lab cluster if your account has permission to view state.

**Exercise 5 — Error Responses:** Intentionally send `size=not_a_number` to the search API. Compare HTTP status and error JSON with and without `filter_path=hits.hits._id`. Explain why logging HTTP status codes is critical for automated monitoring.

### Solution Hint for Exercise 3

~~~http
POST /lesson_response_demo/_search?filter_path=took,hits.total,hits.hits._id,hits.hits._source
Content-Type: application/json

{
  "_source": ["name", "price"],
  "query": {
    "match": {
      "name": "Elasticsearch"
    }
  },
  "size": 10
}
~~~

After running, inspect `hits.total.value` and `hits.total.relation` to understand the hit total rather than assuming every total value is an exact count in all cases.

## 11. Summary and References

Remember three questions before adding query parameters:

1. **Want more readable JSON?** Enable `pretty=true`.
2. **Want statistics in human-friendly units?** Enable `human=true` on supporting APIs; automated systems should still rely on raw numbers.
3. **Want responses containing only needed fields?** Use `filter_path`; to trim document content fields as well, combine it with `_source`.

In production integrations, prioritize schema contracts and error observability ahead of response trimming. `filter_path` helps reduce payloads and focus output, but does not govern access permissions, replace Query DSL, or replace application error handling.

Official references:

- [Elasticsearch API common options — pretty, human readable output, response filtering](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/common-options)
- [Elasticsearch REST APIs — API groups and CAT API notes](https://www.elastic.co/docs/reference/elasticsearch/rest-apis)
- [Elasticsearch Get node statistics API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-nodes-stats)
