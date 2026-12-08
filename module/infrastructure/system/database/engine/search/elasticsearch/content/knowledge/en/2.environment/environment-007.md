# Using Kibana Dev Tools and curl to Send Requests to Elasticsearch

## 1. Objectives and Lesson Context

In the **Environment** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, we practice sending requests directly to Elasticsearch using **Kibana Dev Tools Console** and **curl**. These are the two foundational tools for checking connectivity, creating indices, indexing documents, testing Query DSL, viewing aggregations, and troubleshooting errors before integrating Java or Spring Data Elasticsearch.

The Elasticsearch learning path also covers mappings, analyzers, relevance scoring, vector search, query optimization, shard administration, security, and backups. Once you know how to send and read an HTTP request, you can reuse the exact same workflow in later lessons without writing a Java application for every small experiment.

After this lesson, you will be able to:

1. Distinguish the **Kibana** entry point from the **Elasticsearch REST API** endpoint.
2. Send `GET`, `PUT`, `POST`, and `DELETE` requests using Console and curl.
3. Write JSON request bodies, supply authentication, and handle HTTPS/TLS verification when calling Elasticsearch.
4. Read HTTP status codes, response payloads, and resolve common configuration errors.
5. Execute a complete mini-workflow: create index → write documents → search → aggregate → verify results.

## 2. Understanding the Roles of Kibana, Console, and curl

**Elasticsearch** exposes HTTP REST APIs, typically through an endpoint such as `https://localhost:9200` in direct installations. **Kibana** is a web application that connects to Elasticsearch and may be accessed at its own address, such as `http://localhost:5601` in development environments. These addresses and ports are only common examples; always use the actual endpoints provided for your environment.

**Dev Tools Console** is an interface inside Kibana for writing and executing API requests using a concise HTTP syntax. **curl** is a command-line tool that sends HTTP requests directly to the Elasticsearch endpoint and is commonly used in terminals, scripts, or automated checks.

| Criterion | Kibana Dev Tools Console | curl |
|---|---|---|
| Where used | Web browser, inside Kibana. | Terminal on Linux, macOS, Windows, or script runners. |
| Primary syntax | `GET /_cluster/health` | `curl -X GET "https://...:9200/_cluster/health"` |
| URL | Usually takes **relative API paths** because Console already knows how to reach the cluster. | Requires the **full URL** including protocol, host, port, and path. |
| Authentication | Handled via your Kibana session and user privileges. | Supplied explicitly via credentials or API key per Elasticsearch configuration. |
| Body and headers | Editor provides JSON formatting, syntax hints, and autocomplete. | Passed with `-H` and `--data-binary`, or read from file/STDIN. |
| Strengths | Fast API experimentation, JSON editing, and response inspection. | Easy CLI invocation, reproducible docs, scripting, and headless environments without Kibana. |

```mermaid
flowchart LR
    B["Browser"] --> K["Kibana / Dev Tools Console"]
    K --> E["Elasticsearch REST API"]
    T["Terminal / curl"] --> E
    E --> I["Indices and shards"]
```

Requests in Console such as `GET /_search` target the **Elasticsearch API** by default. Console can also invoke **Kibana APIs** via the `kbn:` prefix, e.g., `GET kbn:/api/...`; Kibana APIs and Elasticsearch APIs are two separate endpoint sets. Do not copy Kibana's web URL on port `5601` in place of Elasticsearch's API URL on port `9200` when converting Elasticsearch requests to curl.

## 3. Preparing the Environment and Connection

### 3.1. Practice Prerequisites

You need:

- A running Elasticsearch cluster with an HTTP(S) endpoint reachable from your practice machine.
- Kibana connected to that cluster if practicing with Console, plus an account authorized to use Dev Tools and call the corresponding APIs.
- `curl` in your terminal if practicing CLI commands. Verify with `curl --version` (on Windows PowerShell, use `curl.exe --version`).
- Appropriate credentials, such as username/password or an API key; if Elasticsearch uses HTTPS with a private CA, you need a trusted **CA certificate**.
- Privileges to create indices and write documents if running examples that modify data.

In many self-managed Elasticsearch installations starting from version 8, automatic security setup at initial startup enables authentication and HTTP TLS, generates an initial password, and creates a CA certificate typically named `http_ca.crt`. Other install methods or configurations may differ, so always verify the **actual** endpoint, credentials, and CA of the cluster you are studying.

| Component | Example | Meaning |
|---|---|---|
| Elasticsearch URL | `https://localhost:9200` | Target Elasticsearch REST API. |
| Kibana URL | `http://localhost:5601` | Web interface where Dev Tools is opened. |
| CA certificate | `./http_ca.crt` | File allowing curl to verify HTTPS certificates signed by the cluster's CA. |
| User | `elastic` | Admin account commonly created in fresh lab installs; use least-privilege accounts for real apps. |
| Practice index | `lab-env-007-products` | Dedicated index for this lesson to avoid modifying real data. |

**Note:** `localhost` refers only to the machine running the command. When `curl` runs inside a container, VM, or separate machine from Elasticsearch, `localhost:9200` may be the wrong address; replace it with the properly exposed DNS/IP and port.

### 3.2. Checking Connectivity with Kibana Dev Tools

1. Open Kibana and log in.
2. Locate **Dev Tools** in the navigation menu or global search bar, and open **Console**.
3. Type a simple request and click the run icon or press `Ctrl + Enter` (`Cmd + Enter` on macOS) with the cursor inside the request.

```http
GET /

GET /_cluster/health?pretty
```

Console accepts multiple requests in the same editor; make sure your cursor or selection sits on the request you want to execute. `GET /` normally returns the node name, cluster name, and Elasticsearch version. `GET /_cluster/health` returns cluster health details including `status` (`green`, `yellow`, or `red`) and shard counts by state.

An **abbreviated** illustrative response (exact values will vary):

```json
{
  "cluster_name": "search-lab",
  "status": "yellow",
  "number_of_nodes": 1,
  "active_primary_shards": 2,
  "unassigned_shards": 1
}
```

`yellow` does not automatically mean the service is broken: in a single-data-node cluster, replicas normally remain unassigned because Elasticsearch will not place a replica on the same node as its primary. Always read the real status from **your cluster's** response.

### 3.3. Checking Connectivity with curl over HTTPS

Example for **Bash, Zsh, Git Bash, or WSL**, assuming the endpoint and CA file match these paths:

```bash
ES_URL='https://localhost:9200'
ES_CA='./http_ca.crt'

# curl prompts for the elastic user's password instead of placing it directly in the command.
curl --cacert "$ES_CA" --user elastic "$ES_URL/"

curl --cacert "$ES_CA" --user elastic \
  "$ES_URL/_cluster/health?pretty"
```

`--cacert` tells curl to trust the CA that signed Elasticsearch's HTTP certificate; `--user elastic` uses Basic authentication and normally prompts for the password if omitted. Depending on the environment, `--cacert` may be unnecessary if the CA is already in the system truststore used by curl.

For clusters configured with unencrypted HTTP strictly for an isolated internal lab where TLS was intentionally disabled, the URL may be `http://...`. Never switch `https` to `http` blindly when a connection fails—verify the actual configuration. Never use `-k`/`--insecure` as a default workaround for certificate errors.

## 4. Request Syntax in Kibana Console

A Console request has the form:

```http
METHOD /api-path?query_parameter=value
{
  "field": "value"
}
```

- `METHOD` is the HTTP verb such as `GET`, `PUT`, `POST`, or `DELETE`.
- `/api-path` is the endpoint path, e.g., `/_search`, `/_cluster/health`, `/index-name/_doc/id`.
- `?query_parameter=value` is a URL query parameter, not part of the JSON body.
- The JSON body appears immediately beneath the method/path line whenever the API accepts content.
- In Console, you can add comments using `#` or `//`. When copying JSON literally into curl or a `.json` file, remove comments because standard JSON does not allow them.

Examples:

```http
# Check cluster health
GET /_cluster/health?pretty

# List indices and document counts
GET /_cat/indices?v

# Run search with JSON body
GET /_search
{
  "query": {
    "match_all": {}
  },
  "size": 3
}
```

Console supports API autocomplete, auto-formatting, request history, and viewing responses alongside **HTTP status**, JSON payload, and execution time. **Copy as → cURL** exports a request into a curl command; when running the copied command outside Kibana, you will still typically need to add authentication, the full URL, and the appropriate CA option for your environment.

## 5. End-to-End Practice in Dev Tools

Scenario: a store wants to index products, search by title, filter by category, and aggregate product counts by brand. We use the `lab-env-007-products` index to stay isolated from real data. Each block below is a request you can run in Console.

### Step 1: Create Index and Mapping

```http
PUT /lab-env-007-products
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "title": { "type": "text" },
      "brand": { "type": "keyword" },
      "category": { "type": "keyword" },
      "price_vnd": { "type": "long" },
      "in_stock": { "type": "boolean" }
    }
  }
}
```

Explanation:

- `PUT /lab-env-007-products` creates a new index; a successful response typically contains `acknowledged: true` and `index` with the created name.
- `title` as `text` supports full-text search; `brand` and `category` as `keyword` support exact filtering and aggregations.
- `number_of_shards: 1` creates one primary shard; `number_of_replicas: 0` is appropriate **only for a single-data-node lab** so no replica sits unassigned. Fault-tolerant systems must design replicas, nodes, and snapshots appropriately.

If the index already exists, Elasticsearch may return `resource_already_exists_exception`; use a new index name or inspect existing indices deliberately rather than blindly deleting data to rerun an example.

### Step 2: Write Two Documents with Explicit IDs

```http
PUT /lab-env-007-products/_doc/p001
{
  "title": "Tai nghe Bluetooth khong day",
  "brand": "Acme Audio",
  "category": "audio",
  "price_vnd": 1299000,
  "in_stock": true
}

PUT /lab-env-007-products/_doc/p002
{
  "title": "Loa Bluetooth mini",
  "brand": "Acme Audio",
  "category": "audio",
  "price_vnd": 690000,
  "in_stock": false
}
```

Here `_doc` is the Document API endpoint and `p001`/`p002` are application-assigned IDs. Sending `PUT` again with the same ID overwrites the document at that ID. A successful response typically includes `_index`, `_id`, `_version`, and `result` (`created` or `updated`).

Retrieve a specific document:

```http
GET /lab-env-007-products/_doc/p001
```

The response includes `_source` with the submitted JSON if `_source` storage is enabled. Reading by ID and full-text searching have different visibility timing: Elasticsearch is a **near real-time search** engine.

### Step 3: Refresh and Search

To make newly written documents visible to search immediately in this lab without waiting for automatic refresh:

```http
POST /lab-env-007-products/_refresh
```

Only trigger manual refreshes intentionally during learning or when business requirements strictly demand it; refreshing after every write consumes heavy resources. Search for documents containing `Bluetooth` in the title:

```http
GET /lab-env-007-products/_search
{
  "query": {
    "match": {
      "title": "Bluetooth"
    }
  }
}
```

With the two sample documents, you should receive **two hits** in `hits.hits` with `_id` values `p001` and `p002`. The `title` field is analyzed by its analyzer; `match` is a full-text query, unlike exact matching with `term` on `keyword`.

Filter by category and aggregate by brand:

```http
GET /lab-env-007-products/_search
{
  "size": 0,
  "query": {
    "term": {
      "category": "audio"
    }
  },
  "aggs": {
    "by_brand": {
      "terms": {
        "field": "brand"
      }
    }
  }
}
```

With the created documents, the `Acme Audio` bucket inside `aggregations.by_brand.buckets` reports `doc_count: 2`. `size: 0` omits the hit list from the response without skipping aggregation computation.

### Step 4: Inspect Index and Shard Metadata

```http
GET /lab-env-007-products/_mapping
GET /lab-env-007-products/_settings
GET /_cat/indices/lab-env-007-products?v
GET /_cat/shards/lab-env-007-products?v
```

`_mapping` shows field types; `_settings` shows index settings; `_cat/indices` and `_cat/shards` help inspect document counts, shards, replicas, and allocation status. CAT APIs are primarily meant for human inspection; automated programs should prefer structured JSON APIs where appropriate.

## 6. Sending Equivalent Requests with curl

In curl, you must specify the HTTP method, full URL, authentication, TLS settings, and headers explicitly. The commands below target **Bash/Zsh/Git Bash/WSL**, assuming `ES_URL` and `ES_CA` are set as in Section 3 and the lab index already exists.

### 6.1. Reading Cluster Status and a Document

```bash
# GET is the default, so -X GET is not required.
curl --cacert "$ES_CA" --user elastic \
  "$ES_URL/_cluster/health?pretty"

curl --cacert "$ES_CA" --user elastic \
  "$ES_URL/lab-env-007-products/_doc/p001?pretty"
```

`?pretty` merely formats the JSON response for readability without changing behavior. Before comparing outputs across tools, verify that Console and curl point to the **exact same cluster** and use accounts with matching permissions.

### 6.2. Writing a Document with PUT and a JSON Body

The following command adds document `p003` to the practice index:

```bash
curl --cacert "$ES_CA" --user elastic \
  --request PUT \
  "$ES_URL/lab-env-007-products/_doc/p003?refresh=wait_for" \
  --header 'Content-Type: application/json' \
  --data-binary '{
    "title": "Bluetooth headset for travel",
    "brand": "Demo Brand",
    "category": "audio",
    "price_vnd": 899000,
    "in_stock": true
  }'
```

Breakdown of options:

| Flag / Part | Role |
|---|---|
| `--request PUT` / `-X PUT` | Selects the HTTP method. |
| `--header 'Content-Type: application/json'` / `-H ...` | Declares that the request payload is JSON. |
| `--data-binary '...'` | Sends the exact payload string or file unmodified; ideal for preserving JSON formatting. |
| `--cacert "$ES_CA"` | Verifies the server TLS certificate against the cluster's trusted CA. |
| `--user elastic` / `-u elastic` | Uses Basic authentication; prompts for password when omitted. |
| `?refresh=wait_for` | Waits for a suitable refresh so the written document is searchable before the write request returns. |

JSON payloads must use **UTF-8** encoding. Single-quote wrapping around JSON in this example is written for Bash/Zsh; **do not assume identical quoting works in Windows PowerShell**.

### 6.3. Sending a Query DSL Request

Console permits `GET` with a body. With curl, you can use `POST /_search` (the search API accepts both `GET` and `POST`) to pass a JSON body cleanly:

```bash
curl --cacert "$ES_CA" --user elastic \
  --request POST \
  "$ES_URL/lab-env-007-products/_search?pretty" \
  --header 'Content-Type: application/json' \
  --data-binary '{
    "query": {
      "match": { "title": "Bluetooth" }
    }
  }'
```

With `p003` added, this query is expected to return **three hits** (`p001`, `p002`, `p003`) once previous documents have refreshed. Passing `--data-binary` or `--data` to curl without specifying `--request` makes curl default to **POST** in many cases; always confirm which HTTP method the target endpoint allows.

For larger payloads, save the JSON body to a file on the machine running curl and send it via `--data-binary @request.json`. This eliminates quoting errors on long commands:

```bash
curl --cacert "$ES_CA" --user elastic \
  --request POST \
  "$ES_URL/lab-env-007-products/_search" \
  --header 'Content-Type: application/json' \
  --data-binary @request.json
```

In this last example, you must create `request.json` beforehand with a valid JSON body similar to the query above; it is not a pre-existing file in the module.

### 6.4. Using an API Key

If your environment provides an appropriately scoped API key, Elasticsearch accepts the `Authorization: ApiKey ...` header. Example using an `ES_API_KEY` environment variable loaded securely beforehand containing the **encoded API key**:

```bash
curl --cacert "$ES_CA" \
  --header "Authorization: ApiKey $ES_API_KEY" \
  "$ES_URL/_cluster/health?pretty"
```

Never place real API keys into course notes, Git commits, terminal logs, or screenshots. Do not confuse the **encoded API key** with the separate `id` and `api_key` fields in the key creation response. Ensure the key holds the right permissions for the endpoint being called; many cluster admin APIs require different privileges than reading an index.

## 7. Using curl on Windows PowerShell

In **Windows PowerShell 5.1**, `curl` may be an alias for `Invoke-WebRequest` rather than the actual curl binary. Invoke **`curl.exe`** to guarantee running real curl with the flags shown here. In PowerShell, variables use `$env:...` or `$varName`, and Bash's line-continuation backslash (`\`) is not PowerShell syntax.

Example checking cluster health in PowerShell (on a machine with `curl.exe`):

```powershell
$esUrl = 'https://localhost:9200'
$esCa = '.\http_ca.crt'

curl.exe --cacert $esCa --user elastic "$esUrl/_cluster/health?pretty"
```

When sending JSON bodies with nested quotes and Vietnamese characters, the approach least sensitive to PowerShell version quoting quirks is writing the body to a **UTF-8 without BOM** file and passing `--data-binary @file`:

```powershell
$json = @'
{
  "query": {
    "match": { "title": "Bluetooth" }
  }
}
'@

$bodyPath = Join-Path (Get-Location) 'es-search-request.json'
$utf8NoBom = New-Object System.Text.UTF8Encoding($false)
[System.IO.File]::WriteAllText($bodyPath, $json, $utf8NoBom)

curl.exe --cacert $esCa --user elastic --request POST "$esUrl/lab-env-007-products/_search" --header 'Content-Type: application/json' --data-binary '@es-search-request.json'
```

This creates `es-search-request.json` **on your machine** in the current PowerShell directory; you can remove the scratch file afterward. PowerShell 7 has different UTF-8 defaults than PowerShell 5.1, yet explicitly writing UTF-8 without BOM works reliably across both.

## 8. Reading Responses and Diagnosing Errors

An HTTP response consists of a **status code**, **headers**, and a **body**. Elasticsearch usually responds with structured JSON describing success or error details, such as:

```json
{
  "error": {
    "type": "index_not_found_exception",
    "reason": "no such index [unknown-index]"
  },
  "status": 404
}
```

This is a simplified illustration, not the complete error structure across every version.

In Console, check the status shown beside the response pane. With curl, include response headers with `-i`, print headers only with `-I` **when the endpoint supports HEAD**, or append `-w` to display the HTTP code:

```bash
curl --cacert "$ES_CA" --user elastic \
  --silent --show-error \
  --write-out '\nHTTP status: %{http_code}\n' \
  "$ES_URL/_cluster/health?pretty"
```

`--silent --show-error` suppresses progress bars while still displaying network errors; it does not automatically cause curl to return a non-zero exit code on every HTTP 4xx/5xx. In automation, check the HTTP status code or choose appropriate failure flags for your curl version.

| Symptom | Common Cause | How to Check |
|---|---|---|
| `curl: (7) Failed to connect` / connection refused | Elasticsearch is not running, wrong host/port, port not exposed. | Check service status, URL, network, or container port mapping. |
| `curl: (60) SSL certificate problem` | CA not trusted, missing CA, or invalid certificate/hostname. | Provide the right CA, check certificate hostname and TLS config. |
| HTTP/HTTPS error, e.g. server rejects plaintext | Calling `http://` against an HTTPS-only endpoint, or vice versa. | Verify the actual protocol from cluster/deployment config. |
| HTTP `400` | Malformed JSON body or invalid API parameters. | Read `error.type` and `error.reason`; check braces, commas, data types, and `Content-Type`. |
| HTTP `401` | Missing or invalid authentication credentials. | Check username/password, API key, and `Authorization` header. |
| HTTP `403` | Authenticated, but lacks permission for the operation. | Check account roles or API key privileges for the target API. |
| HTTP `404` | Index or API path does not exist, depending on request. | Re-check index name, document ID, endpoint path, and HTTP method. |
| HTTP `405` | HTTP method not supported by the endpoint. | Consult REST API docs; e.g., use `POST /_search` when sending a body with curl. |
| HTTP `409` | Operation, version, or resource conflict depending on API. | Read error details before retrying. |
| HTTP `429` / `503` | Cluster rejected or temporarily unavailable due to load, state, or resources. | Check health, load, logs, and bounded retry policies. |

### Workflow for Debugging a Failed Request

1. Confirm the **target** is Elasticsearch rather than Kibana, with the correct scheme, host, and port.
2. With curl, verify network connectivity and TLS certificates before debugging Query DSL.
3. Read the **HTTP status** along with `error.type` and `error.reason` in the JSON response.
4. Check the HTTP method, index name, path, query parameters, JSON syntax, and `Content-Type`.
5. Check credential/API key privileges, then inspect shard/cluster state if the error relates to data availability.

Try changing `GET /lab-env-007-products/_doc/p001` to `GET /lab-env-007-products/_doc/unknown` to observe `found: false` with HTTP `404` for a missing document, and compare it with a missing index (`GET /unknown-index/_search`). Both can return `404` while meaning different things.

## 9. Safe Operational Habits While Practicing

- **Always double-check target cluster and index:** `lab-env-007-products` is only sample data; `PUT`, `POST`, and `DELETE` can alter real data if pointed at the wrong environment.
- **Protect credentials:** never paste passwords into URLs, committed files, transcripts, or screenshots; prefer least-privilege accounts and API keys. `curl -u elastic` with interactive password prompts suits small labs.
- **Keep TLS verification enabled:** use trusted CAs, verify hostnames, and use HTTPS for connections carrying sensitive data.
- **Keep requests reproducible:** document HTTP method, URL, JSON payload, required headers, API version, and preconditions. Console provides History and Copy as to streamline experimentation.
- **Understand refresh behavior:** newly indexed data can be fetched by ID before appearing in searches; use `?refresh=wait_for` or manual refresh only when justified.
- **Delete only deliberately:** to clean up the practice index, confirm it is your own lab index before running the command below, which deletes all documents and settings of that index:

```http
# ONLY run after confirming this is your lab index.
DELETE /lab-env-007-products
```

Do not run the delete command before completing the query examples and verifying results.

## 10. Reinforcement Exercises

1. In Dev Tools, run `GET /` and `GET /_cluster/health?pretty` to record the cluster name, Elasticsearch version, and current status. Run equivalent curl commands and compare responses.
2. Create index `lab-env-007-products`, add `p001` and `p002`, and explain why `title` uses `text` while `brand` uses `keyword`.
3. Run the `match` query from both Console and curl; verify `_id` values and hit count after refresh. After adding `p003`, explain why hit count rises from 2 to 3.
4. Run the `term` query with `category: audio` and a `terms` aggregation on `brand`; predict and verify `doc_count` for each bucket once all three documents exist.
5. Intentionally query a nonexistent document ID and a nonexistent index. Compare HTTP status and JSON bodies, distinguishing errors from empty search results.
6. Explain why a `curl` command that works on the host fails when run with `localhost` inside a different container.

**Expected self-check numbers:** before adding `p003`, the `match` query for `Bluetooth` returns 2 hits and the `Acme Audio` bucket has 2 documents; after adding `p003`, the `match` query returns 3 hits, `Acme Audio` still has 2, and `Demo Brand` has 1. These counts hold when only the three sample documents exist in the index and indexing/refresh has completed.

## 11. References

- [Elastic — Run API requests with Console](https://www.elastic.co/docs/explore-analyze/query-filter/tools/console): syntax, running requests, comments, history, Copy as, and Console features.
- [Elastic — Elasticsearch API conventions](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/api-conventions): HTTP semantics, `Content-Type`, and UTF-8 requirements for JSON.
- [Elastic — Automatic security setup](https://www.elastic.co/docs/deploy-manage/security/self-auto-setup): how security is configured automatically and the `http_ca.crt` certificate.
- [Elastic — Set up security in self-managed deployments](https://www.elastic.co/docs/deploy-manage/security/self-setup): notes on enabling authentication, TLS, and configuring Kibana.
- [curl — Everything curl](https://everything.curl.dev/): HTTP methods, headers, bodies, certificates, and curl exit codes.
