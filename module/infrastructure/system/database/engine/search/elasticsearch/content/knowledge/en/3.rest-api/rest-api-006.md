# NDJSON Format in the Bulk API and Multi Search API

## 1. Why Is NDJSON Needed When Working with Elasticsearch?

In the **REST API** chapter of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module, we saw that Elasticsearch exposes an HTTP API for indexing, storing documents, full-text search, and data analysis. When an application needs to **write multiple documents** or **execute multiple search queries** in a single HTTP request, passing one standalone JSON object is no longer convenient.

Elasticsearch uses **NDJSON (Newline Delimited JSON)** for two important API groups:

- **Bulk API (`_bulk`):** sends multiple index, create, update, or delete document operations in one HTTP request.
- **Multi Search API (`_msearch`):** sends multiple independent search queries in one HTTP request and receives results in matching order.

NDJSON lets the server read the request line by line and process pairs of entries without necessarily building one huge JSON parse tree for the entire payload. It is a **request transport format**, not an index data type or a new query language.

In the Elasticsearch learning path, NDJSON knowledge connects directly to **mappings, analyzers, Query DSL, relevance scoring, aggregations, vector search**, and error handling. For instance, `_bulk` can ingest thousands of documents to experiment with indexing; `_msearch` can fetch result lists, suggestions, and statistics in one round-trip from a search UI.

### Lesson Objectives

1. Accurately recognize NDJSON structure, how it differs from a JSON array, and the trailing newline requirement.
2. Construct `_bulk` requests containing `index`, `create`, `update`, and `delete` with the right line counts.
3. Construct `_msearch` requests using **header/body** pairs, including empty headers.
4. Analyze responses and errors **per operation** or **per sub-search**.
5. Send NDJSON files safely via `curl`, avoiding encoding, newline, or byte-corruption bugs during transmission.
6. Choose batch sizes, retry strategies, and resource limits suited to real applications.

## 2. What Is NDJSON?

NDJSON is a sequence of independent JSON values separated by newline characters. In these two APIs, each content line must be **one valid JSON object**, written on **one physical line**.

Valid example:

```ndjson
{"id":101,"name":"Tai nghe Bluetooth"}
{"id":102,"name":"Bàn phím cơ"}
{"id":103,"name":"Chuột không dây"}
```

These are **three JSON objects**, each on its own line. The entire payload is **not** a JSON array.

The JSON array below is valid JSON, yet **not the request format** required by `_bulk` and `_msearch`:

```json
[
  {"id":101,"name":"Tai nghe Bluetooth"},
  {"id":102,"name":"Bàn phím cơ"}
]
```

Likewise, a JSON object split across multiple lines via pretty-printing breaks NDJSON line boundaries:

```text
{
  "id": 101,
  "name": "Tai nghe Bluetooth"
}
```

With NDJSON, those four lines are not combined into one object when Elasticsearch reads line by line; the parser will misinterpret them or return an error.

### 2.1. Transmission Rules to Remember

| Rule | Explanation |
| --- | --- |
| Each line is one JSON object | Do not place commas between lines; do not wrap everything in `[ ]` |
| One object fits entirely on one line | Avoid pretty-printing and literal newlines inside an object |
| The final line **must end with a newline** | Both Bulk and Multi Search require the payload to terminate with `\n`; `\r\n` is also accepted |
| Use UTF-8 | Save files as UTF-8 **without BOM**, especially with Vietnamese text |
| Appropriate Content-Type | Send `Content-Type: application/x-ndjson`; APIs also accept `application/json`, though NDJSON is clearer |
| Preserve exact file bytes | Use `curl --data-binary @file.ndjson` instead of flags that may alter or strip newlines |
| Do not insert arbitrary blank lines | Blank lines can break action/source or header/body pairing |

A JSON string can represent a newline **inside a value** using the `\n` escape sequence; this escape does not split an NDJSON line. By contrast, a literal newline inside double quotes makes the JSON invalid.

### 2.2. How an NDJSON Request Is Parsed

You can visualize request parsing line by line:

```mermaid
flowchart LR
  A["HTTP request body"] --> B["Split by newline"]
  B --> C["Parse each line as JSON"]
  C --> D{"Which API?"}
  D -->|"Bulk"| E["Action metadata + operation data"]
  D -->|"Multi Search"| F["Search header + search body"]
  E --> G["Process write operations"]
  F --> H["Execute search queries"]
```

The difference lies in the **semantics of the lines**, not the JSON syntax itself.

## 3. Preparing the Lab Environment

Examples assume Elasticsearch is running locally at `http://localhost:9200` with direct HTTP allowed (a pre-configured lab). In secured environments, use **HTTPS and your assigned authentication method**; do not disable security just to run examples.

You can use a Linux/macOS terminal with `curl` or Windows PowerShell with `curl.exe`. On Windows PowerShell 5.1, calling `curl.exe` avoids colliding with the `curl` alias for `Invoke-WebRequest`.

Verify connectivity:

```powershell
curl.exe "http://localhost:9200/"
curl.exe "http://localhost:9200/_cluster/health?pretty"
```

To ensure consistent search and aggregation results with the examples, create the `products` index first:

```http
PUT /products
{
  "mappings": {
    "properties": {
      "name":        { "type": "text" },
      "description": { "type": "text" },
      "category":    { "type": "keyword" },
      "price":       { "type": "long" },
      "stock":       { "type": "integer" }
    }
  }
}
```

Here, `name` and `description` use `text` for full-text search; `category` uses `keyword` for filtering/aggregations; `price` and `stock` use numeric types. If a `products` index already exists with a different mapping, pick a new test index or inspect its mapping before proceeding.

Equivalent HTTP command in PowerShell:

```powershell
$indexJson = '{"mappings":{"properties":{"name":{"type":"text"},"description":{"type":"text"},"category":{"type":"keyword"},"price":{"type":"long"},"stock":{"type":"integer"}}}}'
Invoke-RestMethod -Method Put -Uri "http://localhost:9200/products" -ContentType "application/json" -Body $indexJson
```

`http` blocks in this lesson illustrate REST API syntax in Kibana Dev Tools style; `powershell` and `bash` blocks show terminal commands.

## 4. Bulk API: How NDJSON Lines Represent Write Operations

Common endpoint:

```http
POST /_bulk
```

You can specify a default index in the path:

```http
POST /products/_bulk
```

A Bulk request is a sequence of **actions**. Depending on the action type, Elasticsearch reads an additional data line immediately after the metadata line.

| Action | First line | Second line | Meaning |
| --- | --- | --- | --- |
| `index` | `{"index":{"_index":"products","_id":"101"}}` | Full document `_source` | Create or replace document by ID |
| `create` | `{"create":{"_index":"products","_id":"102"}}` | Full document `_source` | Create only if ID does not exist; duplicates typically return conflict |
| `update` | `{"update":{"_index":"products","_id":"101"}}` | Object with `doc`, `script`, `upsert`, etc. | Update existing document as specified |
| `delete` | `{"delete":{"_index":"products","_id":"102"}}` | **None** | Delete document by ID |

Note that `_index` is the index containing the document and `_id` is the document identifier. When using the `/products/_bulk` path, `_index` can be omitted from each metadata line if all actions target `products`.

### 4.1. Bulk Line Layout Diagram

```text
Line 1: {"index":{...}}     ← action metadata
Line 2: {"name":"...",...}  ← document source
Line 3: {"update":{...}}    ← action metadata
Line 4: {"doc":{...}}       ← update body
Line 5: {"delete":{...}}    ← action metadata; no data line
Line 6: {"create":{...}}    ← action metadata
Line 7: {"name":"...",...}  ← document source
Final line ends with newline
```

**You cannot deduce the number of Bulk operations merely by dividing the line count by two**, because `delete` occupies only one line. This is an important difference from `_msearch`.

### 4.2. Invalid Examples to Recognize

Invalid because there is a comma between objects and an outer array:

```json
[
  {"index":{"_id":"101"}},
  {"name":"Tai nghe Bluetooth"}
]
```

Invalid because `delete` has an extra data line attached:

```ndjson
{"delete":{"_index":"products","_id":"101"}}
{"name":"This line does not belong to delete"}
```

Elasticsearch will attempt to parse the second line as the next action metadata, causing an error. To avoid mistakes, list your actions and check each line pair before sending.

## 5. Hands-On: Loading Documents via the Bulk API

Create a file `bulk-products.ndjson` with the **exact** content below; make sure there is a newline after the closing `}` on the last line:

```ndjson
{"index":{"_index":"products","_id":"101"}}
{"name":"Tai nghe Bluetooth chống ồn","description":"Tai nghe không dây cho công việc","category":"audio","price":1490000,"stock":12}
{"create":{"_index":"products","_id":"102"}}
{"name":"Bàn phím cơ","description":"Bàn phím dùng cho lập trình","category":"accessories","price":890000,"stock":5}
{"index":{"_index":"products","_id":"103"}}
{"name":"Tai nghe chụp tai","description":"Micro chống ồn, âm thanh rõ","category":"audio","price":990000,"stock":8}
```

This payload has **six content lines and three actions**: two `index` actions and one `create` action.

### 5.1. Sending the File with cURL

On Linux/macOS:

```bash
curl -sS \
  -H 'Content-Type: application/x-ndjson' \
  --data-binary '@bulk-products.ndjson' \
  'http://localhost:9200/_bulk?refresh=wait_for'
```

On Windows PowerShell, to avoid line-continuation issues, write it on one line:

```powershell
curl.exe -sS -H "Content-Type: application/x-ndjson" --data-binary "@bulk-products.ndjson" "http://localhost:9200/_bulk?refresh=wait_for"
```

The `@` prefix in `--data-binary` instructs cURL to read content from the file. Do not use standard JSON string flags if they alter line boundaries.

The `refresh=wait_for` parameter is for **hands-on practice**: it waits for a relevant refresh so completed writes become visible in search. It is not a directive to force an immediate refresh in every situation. For large ingestion workloads, evaluate refresh policies carefully to avoid hurting throughput.

### 5.2. Analyzing the Bulk Response

Illustrative response (condensed; actual fields/timings may differ):

```json
{
  "took": 18,
  "errors": false,
  "items": [
    {
      "index": {
        "_index": "products",
        "_id": "101",
        "status": 201,
        "result": "created"
      }
    },
    {
      "create": {
        "_index": "products",
        "_id": "102",
        "status": 201,
        "result": "created"
      }
    },
    {
      "index": {
        "_index": "products",
        "_id": "103",
        "status": 201,
        "result": "created"
      }
    }
  ]
}
```

- `took` represents server-side Elasticsearch processing time in milliseconds.
- `errors` indicates whether at least one action failed; if `false`, the actions in the request reported no processing errors.
- `items` returns results **in the exact order of actions in the request**, making it easy to map errors back to source documents.
- Each item includes `status`, and on failure typically includes `error` details.

**Critically important:** A Bulk HTTP request can return a successful HTTP status code even when **some internal operations fail**. Never treat HTTP 200 as proof that every document was saved; always read `errors` and inspect each element of `items` as needed.

### 5.3. Verifying Documents After Ingestion

```powershell
curl.exe "http://localhost:9200/products/_count?pretty"
curl.exe "http://localhost:9200/products/_search?q=category:audio&pretty"
```

If this is a fresh index containing only the three sample documents and all three actions succeeded, `_count` is expected to be **3**, while the `category:audio` query matches the two products `101` and `103`. Using Query DSL is clearer when building applications:

```http
GET /products/_search
{
  "query": {
    "term": {
      "category": "audio"
    }
  }
}
```

## 6. Bulk Update and Delete: Line Count Is No Longer Always Paired

Create a second file named `bulk-changes.ndjson`:

```ndjson
{"update":{"_index":"products","_id":"101"}}
{"doc":{"stock":10}}
{"delete":{"_index":"products","_id":"102"}}
```

Line 1 requests updating document `101`; line 2 supplies the fields to modify, here `stock`. Line 3 deletes document `102` and **has no subsequent line for delete**.

Send the request:

```bash
curl -sS -H 'Content-Type: application/x-ndjson' \
  --data-binary '@bulk-changes.ndjson' \
  'http://localhost:9200/_bulk?refresh=wait_for'
```

Upon success, document `101` has `stock=10`, document `102` is deleted, and document `103` still exists. Deleting a non-existent ID can return `404/not_found` for that `delete` item; applications should distinguish that from system errors.

A `script` can be used inside an `update` body for operations like incrementing counters. However, repeating an increment on retry can increment **twice**. Understand operation repeatability before designing retry logic.

## 7. Bulk Is Not an All-or-Nothing Transaction: Error Handling and Retries

A Bulk request is optimized to reduce HTTP round-trip overhead and coordinate dispatching operations, yet **it does not guarantee atomicity across the entire request** in an “all succeed or all roll back” sense. Part of a batch can succeed while other parts fail.

Example response with an item error:

```json
{
  "errors": true,
  "items": [
    {
      "index": {
        "_index": "products",
        "_id": "101",
        "status": 200,
        "result": "updated"
      }
    },
    {
      "create": {
        "_index": "products",
        "_id": "102",
        "status": 409,
        "error": {
          "type": "version_conflict_engine_exception",
          "reason": "document already exists"
        }
      }
    }
  ]
}
```

This example shows how a duplicate-ID `create` can fail while another `index` operation succeeds. Exact messages and extra fields depend on the Elasticsearch version.

### 7.1. Status Codes to Distinguish

| Code / symptom | Example cause | Typical handling |
| --- | --- | --- |
| `200`, `201` per item | Update, delete, or create succeeded | Record per-item success |
| `400` | Wrong mapping/type, invalid document or payload | Fix data or mapping; do not retry indefinitely |
| `404` | Updating/deleting non-existent document or missing index | Check business rules and ID; separate not-found from service error |
| `409` | `create` duplicate ID or version conflict | Check duplicates, concurrency, and upsert/ID strategy |
| `429` | Rejected due to resource overload or queue saturation | Bounded retry with exponential backoff and jitter |
| `503` or transient error | Node/shard not ready, service disruption | Check cluster health, then perform controlled retry |
| Request returns `413` | Payload exceeds HTTP request limit | Reduce batch size |
| Timeout or dropped connection | Unclear whether operations executed | Verify state and apply idempotent write strategy before retrying |

Request-level errors differ from item-level errors. If the HTTP request is rejected before processing, `items` may be absent; if some items fail during processing, iterate `items` to identify the exact failures.

### 7.2. Practical Retry Workflow

1. Assign each action an application correlation key to map back to its original payload and position in `items`.
2. Parse the response; enqueue only the retry-eligible items into a new batch with their corresponding action and source.
3. Separate **transient** errors (like `429`, infrastructure errors) from **permanent** errors (like invalid mappings); enforce max retry limits, increasing delays, and logging.
4. For timeouts where write completion is uncertain, evaluate action **idempotency**. Re-sending `index` with the same `_id` and data converges `_source` to the same state, whereas `create` may return `409`, and a script `update` incrementing a value may apply a second side effect.
5. Route persistently failing items to a separate stream (such as a dead-letter queue or ingestion report) to avoid losing data or blocking the entire pipeline.

**Never blindly retry an entire Bulk batch** after seeing partial errors. Pay particular attention to scripted updates, version conflicts, and concurrent modifications from other applications.

### 7.3. Choosing Batch Size

There is no single document count “right for every system.” Too small a batch increases HTTP overhead; too large a batch consumes excessive memory, increases latency, complicates retries, and risks exceeding request size limits. Start with a moderate batch size and measure **document count**, **byte size**, indexing throughput, CPU/heap, latency, and `429` rates, then tune accordingly.

Running multiple concurrent Bulk requests can improve throughput until the cluster saturates. Always apply **backpressure**, bound concurrency, and watch shard and heap metrics. Even when using the Java Elasticsearch Client or Spring Data Elasticsearch for ingestion, inspect per-item responses and apply the same retry principles.

## 8. Multi Search API: One Request Containing Multiple Independent Queries

Bulk handles **write operations**; Multi Search (`msearch`) handles **read queries**. That is the key distinction in purpose, even though both use NDJSON.

Common endpoint:

```http
POST /_msearch
```

Or specify a default index in the path:

```http
POST /products/_msearch
```

Msearch reads **two-line pairs**:

1. **Header line:** a JSON object describing query context, e.g., `{"index":"products"}`; if a default index is already provided in the path, an empty header `{}` can be used.
2. **Body line:** a JSON object containing the search request body—Query DSL, `size`, `sort`, `aggs`, and other valid search body fields.

```text
Line 1: {"index":"products"}     ← search 1 header
Line 2: {"query":{...}}           ← search 1 body
Line 3: {"index":"products"}     ← search 2 header
Line 4: {"query":{...}}           ← search 2 body
...
Final line ends with newline
```

If no custom header options are needed and the path already specifies the index, **you must still keep the header line**:

```ndjson
{}
{"query":{"match":{"name":"tai nghe"}}}
{}
{"query":{"term":{"category":"audio"}}}
```

The `{}` line has no properties, yet **must not be omitted**: omitting it shifts and breaks every pair alignment.

### 8.1. Header and Body Are Separate JSON Objects

| Where parameter goes | Example | Meaning |
| --- | --- | --- |
| Header | `{"index":"products"}` | Selects the index for that query |
| Header | `{"index":"products","search_type":"query_then_fetch"}` | Configures certain search execution options |
| Body | `{"query":{"match":{"name":"tai nghe"}}}` | Full-text query |
| Body | `{"size":0,"aggs":{"by_category":{"terms":{"field":"category"}}}}` | Returns aggregations without hits |
| Body | `{"sort":[{"price":"asc"}],"size":5}` | Sorts and limits results |

Do not nest all queries under a `searches` key inside one JSON object, and do not place `index` as an arbitrary field inside `query`. Elasticsearch parses each header before processing its accompanying body.

## 9. Hands-On: Two Queries in One Multi Search Request

Assume `products` was loaded from the Bulk section and document `102` was removed in the update/delete example. Create `product-searches.ndjson` with these four lines:

```ndjson
{"index":"products"}
{"query":{"match":{"name":"tai nghe"}},"size":5}
{"index":"products"}
{"query":{"bool":{"filter":[{"term":{"category":"audio"}},{"range":{"price":{"lte":2000000}}}]}},"size":0,"aggs":{"avg_audio_price":{"avg":{"field":"price"}}}}
```

**Query 1** performs a full-text search for “tai nghe” on `name` and returns up to five hits. Elasticsearch applies the analyzer configured by the mapping for the `text` field; ranking depends on content and relevance scoring configuration.

**Query 2** selects documents in category `audio` priced at most 2,000,000, then computes the average price via an `avg` aggregation. `size:0` omits hit lists while still returning aggregate results. Because `category` is mapped as `keyword`, `term` is used for exact matching.

Send the request:

```bash
curl -sS \
  -H 'Content-Type: application/x-ndjson' \
  --data-binary '@product-searches.ndjson' \
  'http://localhost:9200/_msearch'
```

Or in PowerShell:

```powershell
curl.exe -sS -H "Content-Type: application/x-ndjson" --data-binary "@product-searches.ndjson" "http://localhost:9200/_msearch"
```

### 9.1. Reading Responses in Order

Msearch returns an object with a `responses` array. Each element corresponds **in submission order** to one header/body pair; the first request is `responses[0]`, and the second is `responses[1]`.

Illustrative example condensed for structural clarity, not verbatim Elasticsearch output:

```json
{
  "responses": [
    {
      "status": 200,
      "hits": {
        "hits": [
          {"_id": "101", "_source": {"name": "Tai nghe Bluetooth chống ồn"}},
          {"_id": "103", "_source": {"name": "Tai nghe chụp tai"}}
        ]
      }
    },
    {
      "status": 200,
      "hits": {"hits": []},
      "aggregations": {
        "avg_audio_price": {"value": 1240000.0}
      }
    }
  ]
}
```

If the index contains only the two `audio` products from the example with unchanged prices, the average price is **(1,490,000 + 990,000) / 2 = 1,240,000**. Hit ordering in full-text queries can vary by relevance score, so never hardcode ID order.

### 9.2. How Is Msearch Different from a `bool` Query?

- A `bool` query produces **one** result set by combining clauses; clauses contribute to a single filtering/ranking pass.
- An `_msearch` request executes **multiple** independent queries with their own configurations, filters, sorts, and aggregations; the response contains multiple separate results.
- E-commerce example: Query A retrieves 10 products matching keywords; Query B fetches newest products; Query C returns brand counts. Msearch batches them in one HTTP round-trip.
- Msearch can save HTTP request overhead, but does not make individual queries cheaper. Expensive queries still consume resources and may execute concurrently subject to cluster settings/quotas.

## 10. Multi Search Errors and Query Independence

Just like Bulk, do not rely solely on the outer HTTP status code to assume every sub-query succeeded. One query can fail due to a missing index, invalid field or query syntax, resource exhaustion, or timeout while another succeeds.

Illustrative **structural example** of a response containing one failed query:

```json
{
  "responses": [
    {
      "status": 200,
      "hits": {"hits": []}
    },
    {
      "status": 404,
      "error": {
        "type": "index_not_found_exception",
        "reason": "no such index"
      }
    }
  ]
}
```

In reality, the error object may include additional fields. When processing responses:

1. Index each query when assembling the payload, tracking its query type or target UI widget.
2. Iterate `responses[i]` and inspect `status`/`error` for every query.
3. Render successful data in corresponding UI sections; one failed stat widget need not break the entire results page.
4. For transient errors, apply controlled retries; for config or syntax errors, fix the query.
5. Do not assume all results come from **a single consistent transactional snapshot** when data is continuously changing. Msearch batches requests over HTTP; it does not turn multiple reads into an ACID transaction.

If an application requires point-in-time consistency across multiple queries, evaluate mechanisms such as point-in-time APIs where supported, refresh management, and business rules. Never assume a single Msearch call guarantees strict cross-query snapshot isolation.

## 11. Quick Comparison: Bulk vs. Multi Search

| Criterion | Bulk API (`_bulk`) | Multi Search API (`_msearch`) |
| --- | --- | --- |
| Goal | Write, update, delete multiple documents | Execute multiple search queries |
| Operation types | `index`, `create`, `update`, `delete` | Multiple search bodies with Query DSL/aggregations |
| Line structure | Action metadata; followed by source/body except for `delete` | Always header + body pairs |
| Empty header line | No equivalent concept | `{}` can serve as an empty header |
| Main result fields | `items` and `errors` | `responses` |
| What to check | `status`/`error` of **each action** | `status`/`error` of **each search** |
| Atomicity | Not atomic across the batch | No shared transactional snapshot merely from batching |
| Optimization | Reduces ingestion overhead, boosts throughput with control | Reduces overhead of multiple search calls |
| Common pitfalls | Missing source line, adding source after `delete`, retrying entire batch blindly | Forgetting `{}` header, misaligned lines, assuming every sub-search succeeded |

Both APIs require **the final line to end with a newline** and commonly use `Content-Type: application/x-ndjson`.

## 12. Common Mistakes When Creating and Sending NDJSON

### 12.1. Missing Trailing Newline

Editors may save the final line without adding `\n`. Requests may be rejected by Elasticsearch with errors referencing the end of NDJSON input. Enable “insert final newline” in your editor and verify the last byte.

In PowerShell:

```powershell
$path = (Resolve-Path ".\bulk-products.ndjson").Path
$bytes = [System.IO.File]::ReadAllBytes($path)
($bytes.Length -gt 0) -and ($bytes[$bytes.Length - 1] -eq 10)
```

Returning `True` means the final byte is LF (code 10). If the file uses CRLF, the last byte is still LF. This check **only verifies the trailing newline**; it does not validate syntax across the entire payload.

### 12.2. Saving Files with UTF-8 BOM or Wrong Encoding

With Vietnamese text, save NDJSON as **UTF-8 without BOM**. A leading BOM can prevent the parser from recognizing the first JSON line as expected. Note that Windows PowerShell 5.1 and newer PowerShell versions have different default file-writing encodings. When editing files in an IDE/editor, check the encoding indicator in the status bar and save as UTF-8 without BOM.

### 12.3. Pretty-Printing or Incorrect Serialization

If a serializer formats JSON with indentation, an object spans multiple lines in NDJSON. Serialize **each object** as **one compact JSON line**, join lines with `\n`, and append a trailing `\n`.

Pseudocode to build an Msearch payload:

```text
lines = []
for each search:
    lines.add(serializeCompact(search.header))
    lines.add(serializeCompact(search.body))
payload = join(lines, "\n") + "\n"
```

For Bulk, the algorithm must check whether each action takes a source/body line; never assume a fixed rule of “every action is always two lines.”

### 12.4. Using `-d @file` Instead of `--data-binary @file`

When sending files to Elasticsearch, use `--data-binary` to preserve exact content including newlines:

```bash
curl -H 'Content-Type: application/x-ndjson' \
  --data-binary '@bulk-products.ndjson' \
  'http://localhost:9200/_bulk'
```

Form or text data flags can strip or alter payload bytes. Having the right Content-Type **cannot fix** a payload whose delimiter characters were corrupted.

### 12.5. Mismatched Header/Body Line Counts in Msearch

For `_msearch`, each query requires two lines. A quick sanity check after stripping the trailing newline is that the line count must be even and every line must be a valid JSON object. For `_bulk`, checking even/odd line counts is **insufficient** because `delete` has only one line.

In PowerShell, validate JSON format line by line in a test file:

```powershell
$path = (Resolve-Path ".\product-searches.ndjson").Path
$lines = [System.IO.File]::ReadAllLines($path, [System.Text.Encoding]::UTF8)
$lines.Count % 2 -eq 0
foreach ($line in $lines) { $null = $line | ConvertFrom-Json }
```

This check does not validate whether headers contain valid properties or bodies contain valid Query DSL; that is handled by separate validation and Elasticsearch's response.

### 12.6. Oversized Payloads or Excessive Concurrent Searches

Every request consumes resources on the coordinating node and involved shards. Oversized Bulk requests can be rejected or create heap pressure; Multi Search requests packed with expensive queries can cause queuing and timeouts. Benchmark on realistic data, bound concurrency, and do not treat batching as an unconditional default optimization in every scenario.

## 13. Applying in Java and Spring Data Elasticsearch

At the application layer, you generally do not need to assemble raw NDJSON manually when **your client supports Bulk/Msearch**. The Java API Client provides builders and request types for bulk and msearch; Spring Data Elasticsearch also provides document, search, and bulk APIs depending on the version. Always verify the exact API for your library and Elasticsearch server versions.

Even when the client handles serialization, the core principles remain:

- `Bulk`: size batches by operation count and byte size; inspect item errors, retry safely, and enforce deterministic document IDs.
- `Msearch`: map result positions back to original queries; check errors on every response and bound heavy queries.
- `Mapping`: standardize field types up front so bulk ingestion does not fail on type mismatches and searches/aggregations behave correctly.
- `Analyzers and relevance scoring`: govern how `match` tokenizes keywords and scores hits; NDJSON merely wraps each search body.
- `Vector search`: if your Elasticsearch version and mapping support it, valid vector/kNN queries can be placed inside individual Msearch search bodies. Verify limits and syntax against your actual client/server.

**Security note:** Do not embed API keys, passwords, personal data, or sensitive documents in public examples, full request logs, or repositories. In production, protect HTTP connections with HTTPS and grant least-privilege access to write/search accounts.

## 14. Practice Exercises and Self-Check Criteria

**Exercise A — Bulk with Mixed Action Types.** Using the `products` index, create an NDJSON request to: create document `104`, update `stock` of `101`, and delete `103`. Count the required content lines and explain why it is not necessarily six lines. After executing, inspect `errors` and each element of `items` to confirm which actions succeeded.

**Exercise B — Msearch for a Category Page.** Create a file with three header/body pairs to retrieve: (1) five products matching “tai nghe”; (2) `category=audio` products sorted by ascending `price`; (3) product counts per `category` using a `terms` aggregation. Verify that `responses` has three elements, each matching its original query.

**Exercise C — Spot the NDJSON Bugs.** Given the following payload, identify everything preventing it from running properly:

```text
{"index":{"_id":"105"}}
{
  "name":"Chuột Bluetooth",
  "price":350000
}
{"delete":{"_id":"104"}}
{"name":"Extra line"}
```

Hint: one object is pretty-printed, a body line must not follow a `delete` action, a default index must be supplied in the path if metadata omits `_index`, and a trailing newline is required.

**Exercise D — Retries.** Imagine a Bulk batch of 50 actions: 47 succeed, 2 return `429`, and 1 returns `400` due to an invalid `price` type. Describe how to maintain the link between actions and errors, which actions can be retried, which must be routed to a data-correction pipeline, and why you should not resend all 50 operations.

### Review Questions

1. Why do `_bulk` and `_msearch` use NDJSON instead of a standard JSON array?
2. Why does `delete` in Bulk take only one line while a query in Msearch always takes two lines?
3. Why must `--data-binary` be used when sending an NDJSON file with cURL?
4. Why is HTTP 200 insufficient to conclude that all Bulk actions or all Msearch queries succeeded?
5. When can `create` fail if the same payload is re-sent, even though `index` with the same `_id` overwrites?
6. Does batching three search queries in one `_msearch` cause them to read from a single transactional snapshot?

**Core takeaway:** NDJSON is the **one-object-per-line** convention. In `_bulk`, metadata lines specify actions and may be paired with data lines; in `_msearch`, each search is represented by a header/body pair. Valid formatting is only the first step; reliable operation also requires inspecting per-item results, handling errors properly, and throttling load to match cluster capacity.
