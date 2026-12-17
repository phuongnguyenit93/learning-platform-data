# Scope of v1 and v2 Compatibility API Support in InfluxDB 3

> **Chapter:** HTTP API. **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`. This lesson explains which parts of the InfluxDB 1.x and 2.x HTTP APIs InfluxDB 3 supports for application migration, how to choose write/read endpoints, parameters, and authentication, and key differences among Core, Enterprise, and Cloud services. The focus is on **compatibility APIs**, not the full administrative APIs of legacy generations.

An application using an InfluxDB v2 library can continue sending line protocol to InfluxDB 3 via `/api/v2/write`. A legacy dashboard using InfluxQL can continue querying via `/query`. However, this **does not mean InfluxDB 3 implements the entire v2 API**, or that every legacy InfluxQL/Flux feature works. Check every endpoint, query language, parameter, authentication mode, and edition before migrating.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish v1-compatible APIs, v2-compatible APIs, and native v3 APIs.
2. Choose the right write endpoint for v1 clients, v2 clients, and new workloads.
3. Recognize compatibility query scope: InfluxQL via `/query`, native v3 SQL/InfluxQL, and Flux limitations.
4. Map `db`, `bucket`, `org`, `rp`, `precision`, and token parameters.
5. Understand data/response differences that make a batch or client behave differently than on InfluxDB 1.x/2.x.
6. Plan testing and migration tailored to the specific InfluxDB 3 product deployed.

## 2. Three API Layers to Distinguish

### 2.1. Legacy APIs, Compatibility APIs, and Native APIs

Calling an API "v1-compatible" or "v2-compatible" only means an endpoint retains part of an older version's protocol, URL, parameters, or authentication. It does not promise to preserve every capability of that version.

| API Layer | Purpose | Example Endpoints | When to Use |
| --- | --- | --- | --- |
| **v1-compatible** | Accepts legacy workloads using the v1 protocol | `POST /write`, `GET/POST /query` | Migrating v1 writers and v1 InfluxQL query apps |
| **v2-compatible** | Accepts v2 data write workloads | `POST /api/v2/write` | Migrating Telegraf/v2 clients sending line protocol |
| **native v3** | API designed for the InfluxDB 3 engine and model | `POST /api/v3/write_lp`, `GET/POST /api/v3/query_sql`, `GET/POST /api/v3/query_influxql` | Developing new integrations needing native capabilities and parameters |

Distinguish **API path** from **query language**. `/api/v2/write` is a line protocol write endpoint; it does not make Flux a supported query language in InfluxDB 3. In Core/Enterprise, the v1 `/query` API uses InfluxQL. Native SQL or InfluxQL queries have dedicated v3 endpoints.

### 2.2. Typical Endpoint Matrix in InfluxDB 3 Core and Enterprise

| Method | Endpoint | Compatible With | Task |
| --- | --- | --- | --- |
| `POST` | `/write` | InfluxDB 1.x | Write line protocol |
| `GET`, `POST` | `/query` | InfluxDB 1.x | Query with InfluxQL |
| `POST` | `/api/v2/write` | InfluxDB 2.x | Write line protocol |
| — | `/api/v2/query` | Not supported for v2/Flux queries | Do not use to run Flux |
| `POST` | `/api/v3/write_lp` | Native v3 | Write line protocol |
| `GET`, `POST` | `/api/v3/query_sql` | Native v3 | Query with SQL |
| `GET`, `POST` | `/api/v3/query_influxql` | Native v3 | Query with InfluxQL |

The endpoint list here applies to **InfluxDB 3 Core/Enterprise** per current API documentation. Compatibility endpoints are an intentional subset. Do not assume `/api/v2/buckets`, `/api/v2/orgs`, `/api/v2/authorizations`, `/api/v2/delete`, `/api/v2/tasks`, or other v2 management endpoints exist.

### 2.3. Differences Across InfluxDB 3 Products

The InfluxDB 3 name covers multiple deployment offerings. The table below outlines API direction per product documentation; always verify endpoints and permissions against the exact target URL/edition:

| Product | Compatible Writes | Compatible Queries | Recommended Query Method |
| --- | --- | --- | --- |
| **InfluxDB 3 Core** | v1 `/write` and v2 `/api/v2/write` | v1 `/query` with InfluxQL | Native SQL/InfluxQL via v3 API |
| **InfluxDB 3 Enterprise** | v1 `/write` and v2 `/api/v2/write` | v1 `/query` with InfluxQL | Native SQL/InfluxQL or Flight+gRPC depending on workload |
| **InfluxDB 3 Clustered** | v1 `/write` and v2 `/api/v2/write` | v1 `/query` with InfluxQL | Flight+gRPC carrying SQL/InfluxQL |
| **InfluxDB 3 Cloud Serverless** | `/write` and `/api/v2/write` | v1 `/query`; v2 API does not query | Flight+gRPC or v1 `/query` for legacy apps |
| **InfluxDB 3 Cloud Dedicated** | `/write` and `/api/v2/write` | v1 `/query` with InfluxQL | Flight+gRPC carrying SQL/InfluxQL |

Several differences directly impact clients:

- Cloud Serverless has its own partial write response semantics. On v2 `/api/v2/write`, `org` must be a non-empty string yet is ignored, and `orgID` is also ignored; the bucket is resolved within the organization tied to the API token. Do not copy Core's response/parameter contract verbatim to this service.
- Cloud Dedicated recommends Flight+gRPC for SQL/InfluxQL queries; `/query` exists primarily to port v1 InfluxQL workloads.
- Core/Enterprise/Clustered manage databases and tokens via their respective APIs/editions. The `bucket` parameter on v2-compatible endpoints may map to a **database name**, rather than the full InfluxDB OSS v2 organization/bucket model.
- Clustered also does not support `/api/v2/query`; use v1 `/query` for legacy InfluxQL or Flight+gRPC for SQL/InfluxQL. Do not confuse the ability to write with a v2 client with the ability to query with a v2 client.
- InfluxQL feature limits and token permissions can vary across Core, Enterprise, and Cloud.

## 3. v1-Compatible Write Endpoint: `POST /write`

### 3.1. Request Structure

The `/write` endpoint preserves InfluxDB 1.x's line protocol submission style:

~~~http
POST /write?db=plant_metrics&precision=ms
Authorization: Bearer DATABASE_TOKEN
Content-Type: text/plain; charset=utf-8

temperature,site=plant-a,device=sensor-01 temp_c=25.4 1735689600000
~~~

Components:

- `db`: target database name in InfluxDB 3 Core/Enterprise; required parameter.
- `precision`: timestamp unit in body. Supports `ns`, `us`, `ms`, `s`, `m`, `h`; specify explicitly.
- `Authorization`: token permitted to write to the database.
- Body: one or more lines of line protocol, one point per line.

Example using `curl`:

~~~bash
curl --request POST \
  "http://localhost:8181/write?db=plant_metrics&precision=ms" \
  --header "Authorization: Bearer DATABASE_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'temperature,site=plant-a,device=sensor-01 temp_c=25.4 1735689600000'
~~~

For HTTPS servers, replace the local host/port with the real service URL and verify the TLS certificate. Never put real tokens in scripts, CI logs, or shared docs.

### 3.2. v1 Parameters and Authentication

| Parameter/Header | Meaning in InfluxDB 3 Core | Handling |
| --- | --- | --- |
| `db` | Target database | Required |
| `precision` | Timestamp unit | Supported; specify explicitly |
| `rp` | v1 retention policy | Accepted for compatibility, though do not rely on legacy RP semantics |
| `u` | v1 username | Ignored under token authentication |
| `p` | v1 password | When using query-string auth, value must be a valid database token |
| `Authorization: Bearer TOKEN` | Token auth | Supported |
| `Authorization: Token TOKEN` | v2-style token header | Supported |
| `Authorization: Basic ...` | v1 Basic auth | Password portion is the token; username is not used for authorization |
| `Content-Encoding` | Request compression | Supports `gzip` or `identity` |

Some v1 clients always send a username/password. When connecting to InfluxDB 3, you can keep the client interface intact by placing the **database token in the password field**; username can be any string per the compatibility contract. The system still authenticates using the token, not legacy username/password accounts.

Basic auth example with `curl`:

~~~bash
curl --request POST \
  "http://localhost:8181/write?db=plant_metrics&precision=s" \
  --user "legacy-user:DATABASE_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'cpu,host=api-01 usage_user=12.5 1735689600'
~~~

In production, prefer the `Authorization` header over TLS. Query-string `p=TOKEN` can be recorded in access logs, proxy logs, or shell history, so avoid it whenever the client supports headers.

### 3.3. Unavoidable Differences When Using `/write`

The compatibility endpoint does not replicate all v1 write semantics:

- Tags in an InfluxDB 3 table/measurement are **immutable** under compatibility schema constraints.
- A tag key and a field key cannot share the same name within the same table.
- In Core/Enterprise, `/write` processes batches as **all-or-nothing**: a single invalid line can cause the entire batch to be rejected with no lines saved.
- `accept_partial` does not alter the all-or-nothing behavior of the compatibility endpoint.
- Parameters such as `consistency` have no effect under legacy semantics; do not keep them just because a client sends them.

If you need to save valid lines in a batch containing some invalid lines, evaluate native v3 `/api/v3/write_lp`, which supports partial writes per product default configuration/documentation. Changing endpoints requires re-verifying parameters and responses.

## 4. v2-Compatible Write Endpoint: `POST /api/v2/write`

### 4.1. Request Structure

This endpoint lets v2 clients or Telegraf `outputs.influxdb_v2` send line protocol to InfluxDB 3:

~~~http
POST /api/v2/write?bucket=plant_metrics&precision=ms
Authorization: Token DATABASE_TOKEN
Content-Type: text/plain; charset=utf-8

temperature,site=plant-a,device=sensor-01 temp_c=25.4 1735689600000
~~~

`curl` example:

~~~bash
curl --request POST \
  "http://localhost:8181/api/v2/write?bucket=plant_metrics&precision=ms" \
  --header "Authorization: Token DATABASE_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'temperature,site=plant-a,device=sensor-01 temp_c=25.4 1735689600000'
~~~

In Core/Enterprise:

- `bucket` is required because v2 clients expect this parameter; its value is interpreted as the target **database name** in InfluxDB 3.
- `precision` uses `ns`, `us`, `ms`, `s`; do not rely on native v3 auto-detection. Minutes (`m`) and hours (`h`) only appear in the v1 `/write` precision list, not v2 `/api/v2/write`.
- Both `Authorization: Token` and `Authorization: Bearer` are supported.
- `Content-Encoding: gzip` lets you send compressed bodies; otherwise use `identity` or omit the header by default.
- The token needs write permission on the specified database.

Gzip compression example:

~~~bash
gzip -c points.lp > points.lp.gz

curl --request POST \
  "http://localhost:8181/api/v2/write?bucket=plant_metrics&precision=ns" \
  --header "Authorization: Bearer DATABASE_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --header "Content-Encoding: gzip" \
  --data-binary "@points.lp.gz"
~~~

### 4.2. `org` and `bucket` No Longer Mean the Same Thing as in v2 OSS

v2 apps typically build URLs containing `org`, `bucket`, and `precision`. In Core, `bucket` is the database name in the compatibility endpoint; do not assume the `org` parameter selects an organization or routes data. Core documentation for `/api/v2/write` requires `bucket`; it does not mean the full v2 organization, bucket, and authorization management APIs are implemented.

When migrating a v2 configuration, check:

1. Which database each old bucket value should map to.
2. Whether the new token has write permission for that database.
3. Whether the URL sends extra parameters required by the client yet unused by Core.
4. Whether retention names, organizations, or bucket IDs are hard-coded elsewhere.

Do not rename `bucket` to `db` on the v2 endpoint: `/api/v2/write` requires the parameter name `bucket` for compatibility; v1 `/write` requires `db`.

### 4.3. Telegraf and v2 Libraries

For Telegraf, you can keep the v2 output plugin during migration:

~~~toml
[[outputs.influxdb_v2]]
  urls = ["http://localhost:8181"]
  token = "DATABASE_TOKEN"
  organization = ""
  bucket = "plant_metrics"
~~~

Verify exact configuration against your Telegraf and plugin version. On InfluxDB 3 Core, the `bucket` parameter is passed to the v2-compatible endpoint; its value must be the target database. For new workloads, InfluxDB 3 documentation recommends `outputs.influxdb_v3` to write via `/api/v3/write_lp`, rather than starting new integrations on compatibility APIs.

An application using a v2 client library to **write** can keep working if the library only calls `/api/v2/write` with supported parameters. On Core/Enterprise, if the library also calls `/api/v2/query`, `/api/v2/buckets`, or v2 token/organization APIs, those parts must be replaced with the edition's appropriate APIs. Clustered and Cloud Serverless have their own management endpoint sets; do not generalize conclusions across products.


## 5. v1-Compatible Querying: `GET` or `POST /query`

### 5.1. InfluxQL over v1 HTTP

In Core/Enterprise, the `/query` endpoint supports querying with InfluxQL. Requests typically contain:

- `db`: database name.
- `q`: InfluxQL string.
- `epoch`: returned timestamp unit (if different from default).
- `chunked` and `chunked_size`: control streaming/chunked results.
- Token via `Authorization` or compatible v1 username/password mechanism.

Example:

~~~bash
curl --get "http://localhost:8181/query" \
  --header "Authorization: Bearer DATABASE_TOKEN" \
  --data-urlencode "db=plant_metrics" \
  --data-urlencode "q=SELECT mean(temp_c) FROM temperature WHERE time > now() - 1h GROUP BY time(5m), site"
~~~

By default, `/query` returns JSON. You can request CSV using `Accept: application/csv` or `text/csv` if the client wants tabular data. `GET` fits short queries; for long queries or to avoid URL length limits, use `POST` and pass parameters as supported by the endpoint.

Query example with Basic auth:

~~~bash
curl --get "http://localhost:8181/query" \
  --user "legacy-user:DATABASE_TOKEN" \
  --data-urlencode "db=plant_metrics" \
  --data-urlencode "q=SELECT * FROM temperature LIMIT 10"
~~~

In InfluxDB 3, the username in Basic auth is ignored; the password must be a token with read permission. `u` in the query string is also ignored, while `p` is the token if using query-string authentication. Do not treat the old username as an authorization principal.

### 5.2. Not All v1 InfluxQL Features Are Supported

InfluxQL is adapted to work with the InfluxDB 3 storage engine. Basic data queries still run, but supported features depend on the current implementation.

Feature groups to verify before migration:

| Group | Example | Status to Note in Core |
| --- | --- | --- |
| Time-series queries | `SELECT`, `WHERE`, `GROUP BY`, aggregates | Verify each syntax/function needed |
| Selectors/aggregates | `MEAN()`, `COUNT()`, `LAST()` | Many functions supported; do not assume every v1 function exists |
| Schema metaqueries | `SHOW DATABASES`, `SHOW RETENTION POLICIES`, `SHOW MEASUREMENTS`, `SHOW SERIES`, `SHOW TAG KEYS`, `SHOW TAG VALUES`, `SHOW FIELD KEYS` | Not supported in Core |
| Cardinality metaqueries | `SHOW SERIES CARDINALITY`, `SHOW TAG VALUES CARDINALITY` | Not supported in Core |
| Series pagination | `SLIMIT`, `SOFFSET` | Not yet supported in Core |
| Flux queries | `/api/v2/query` with Flux | Not supported as a v2 query API |

Do not treat `/query` returning a simple `SELECT` as proof that every dashboard, Kapacitor task, or v1 app is compatible. Extract real queries from the workload, run them in a test environment, and compare results and performance.

The list of unsupported v1 metaqueries in Core also includes cardinality commands such as `SHOW SERIES CARDINALITY`, `SHOW TAG KEY CARDINALITY`, `SHOW TAG VALUES CARDINALITY`, and `SHOW FIELD KEYS CARDINALITY`. This is a v3 InfluxQL implementation limitation, not necessarily an authentication or HTTP connectivity failure.

### 5.3. `/api/v2/query` and Flux

InfluxDB 2.x normally sends Flux to `/api/v2/query`. InfluxDB 3 Core/Enterprise does not expose that endpoint as a compatible Flux API. Likewise, using a v2 client library for writes does not mean the query portion of that same library works.

If a legacy application has Flux pipelines, convert them to SQL or InfluxQL according to InfluxDB 3 capabilities and swap in the appropriate client/query transport. Do not simply change the URL from `/api/v2/query` to `/query`: `/query` is v1 InfluxQL, not Flux.

## 6. Native v3 API: The Path for New Workloads

When writing new applications or proactively refactoring integrations, use native v3 endpoints:

| Need | Native Endpoint | Details |
| --- | --- | --- |
| Write line protocol | `POST /api/v3/write_lp` | v3 parameters, partial write control |
| SQL Query | `GET/POST /api/v3/query_sql` | SQL over databases/tables |
| InfluxQL Query | `GET/POST /api/v3/query_influxql` | InfluxQL on the v3 engine |

Native SQL query example:

~~~bash
curl --get "http://localhost:8181/api/v3/query_sql" \
  --header "Authorization: Bearer DATABASE_TOKEN" \
  --data-urlencode "db=plant_metrics" \
  --data-urlencode "q=SELECT time, site, temp_c FROM temperature ORDER BY time DESC LIMIT 10"
~~~

Native APIs let applications use the proper database model, SQL, and options designed for InfluxDB 3. For new workloads, prefer native clients/APIs; keep compatibility endpoints when maintaining legacy applications during migration or when an existing library only needs to write.

## 7. Data and Response Differences That Can Break Migration

### 7.1. All-or-Nothing Batches vs. Partial Writes

In Core/Enterprise, both compatibility endpoints `/write` and `/api/v2/write` process batches as **all-or-nothing**: if any line in a batch is invalid, the entire batch is rejected and no lines are stored. The `accept_partial` parameter does not change this behavior.

Native `/api/v3/write_lp` supports partial writes; valid lines can be stored while faulty lines are rejected, per the API response contract and product defaults/documentation. Therefore, when switching from a compatibility endpoint to native v3, retry and reconciliation logic must be updated. Do not blindly retry an entire batch when the server already accepted part of the data.

Cloud Serverless has its own response semantics: documentation describes `204` when a batch is fully written and `400` when lines are rejected; the body indicates whether a partial write occurred or the whole batch was rejected. Some v1/v2 endpoints on that service may return partial writes differently than Core/Enterprise. Read the exact product docs and actual responses.

### 7.2. Schema Constraints of Compatibility APIs

When writing via `/write` or `/api/v2/write` to Core/Enterprise, note:

- Tags in a table cannot be modified freely like arbitrary metadata fields; tag columns are immutable per engine schema rules.
- You cannot use the same name for both a tag key and a field key in a table.
- Field types must stay consistent. A field first written as a number cannot arbitrarily change to a string in a later write.
- `bucket` and `db` are only compatibility parameter names; the physical target in InfluxDB 3 is a database, and measurements are represented as tables.

These differences can cause a batch that was valid in InfluxDB 1.x/2.x to be rejected in InfluxDB 3. Validate schemas and payloads prior to cutover.

### 7.3. Timestamp Precision

For v1/v2-compatible endpoints, specify `precision` explicitly so the server interprets timestamps properly:

| Unit | v1 `/write` | v2 `/api/v2/write` | Example Epoch for the Same Instant |
| --- | --- | --- | --- |
| Nanosecond | `ns` | `ns` | `1735689600000000000` |
| Microsecond | `u` or `µ` | `us` | `1735689600000000` |
| Millisecond | `ms` | `ms` | `1735689600000` |
| Second | `s` | `s` | `1735689600` |
| Minute | `m` | — | `28928160` |
| Hour | `h` | — | `482136` |

All example values represent the same UTC instant `2025-01-01 00:00:00`. For compatibility APIs, the default is normally nanosecond; the native v3 API has its own `auto` precision option. Never send epoch milliseconds while leaving the default as nanoseconds: data will land at the wrong timestamp.

### 7.4. Retention Policy, Database, and Bucket

InfluxDB 1.x uses databases plus retention policies; InfluxDB 2.x uses organizations and buckets. InfluxDB 3 Core/Enterprise uses databases with database-level retention policies. Compatibility parameters `rp`, `db`, or `bucket` do not recreate the old storage model intact.

Before migration, build a mapping table:

| Legacy Source | InfluxDB 3 | What to Verify |
| --- | --- | --- |
| v1 database | Database | Name, token permissions, retention policy |
| v1 retention policy | Database retention / product policy | Do not assume every RP automatically becomes a separate database |
| v2 bucket | Target database (`bucket` value on v2-compatible write) | Which database each legacy bucket maps to |
| v2 organization | Admin/token context on Cloud/Enterprise | Do not assume `org` in requests selects databases in Core |

If an old database had multiple retention policies with differing lifetimes, redesign how data separation or retention is handled prior to cutover. Swapping `db` for `bucket` or vice versa does not resolve storage policy differences.

## 8. Compatibility Verification Workflow Before Cutover

1. **Confirm product and version:** Core, Enterprise, Clustered, Cloud Serverless, or Cloud Dedicated; record server version, URL, and matching API docs.
2. **Inventory requests:** locate all `/write`, `/query`, `/api/v2/write`, `/api/v2/query`, management endpoints, client libraries, and Telegraf output plugins.
3. **Separate writes and queries:** mark clients that only write versus those that both write and query. A v2 client may succeed on writes while failing on Flux queries.
4. **Map namespaces:** databases, buckets, organizations, and retention policies; decide which tokens have read/write permissions on which databases.
5. **Check payloads/schemas:** field types, tag columns, tag/field name collisions, batches with invalid lines, and timestamp precision.
6. **Run compatibility tests:** send a valid batch and a batch intentionally containing one bad line against a test database; verify status codes and how many points were actually stored.
7. **Run query tests:** take real production InfluxQL queries, test metaqueries and functions; replace Flux with SQL/InfluxQL where needed.
8. **Reconcile data:** compare point counts, time ranges, tag values, aggregate outputs, and post-migration datasets.
9. **Shift traffic gradually:** prepare a rollback plan, monitor 4xx/5xx errors, token denials, rejected batches, and ingest/query latency.

### Minimum Test Matrix

| Test Case | Outcome to Verify |
| --- | --- |
| v1 `/write` with `db` and `precision` | Writes into the right database |
| v2 `/api/v2/write` with `bucket` | Writes into the matching database name |
| Token lacking permission | Rejected; does not accidentally write to another database |
| Gzip body | Server decompresses and processes cleanly when headers match |
| Batch with one bad line on Core/Enterprise compatibility endpoint | Entire batch rejected; no partial write |
| Native v3 batch with one bad line | Partial write/response per v3 API; reconcile written lines |
| v1 `/query` with InfluxQL SELECT | Appropriate JSON/CSV results |
| v1 metaquery or SLIMIT/SOFFSET | Document limitation; replace with SQL/schema queries if unsupported |
| v2 `/api/v2/query` with Flux | Do not use as a success criterion; migrate to supported API/query engine |
| Millisecond and nanosecond timestamps | Queried timestamps match the source |
| Colliding tag/field names or changing field types | Catch schema constraints early |


## 9. Migration Example: A v2 App That Needs Both Writes and Reads

Suppose service `sensor-gateway` currently uses InfluxDB v2:

- Writer sends `POST /api/v2/write?org=ops&bucket=plant&precision=ms`.
- Query worker uses `POST /api/v2/query` with Flux.
- v2 token has write and read permissions on the bucket.

When migrating to InfluxDB 3 Core:

**The write path** can continue using the compatibility endpoint:

~~~http
POST /api/v2/write?bucket=plant&precision=ms
Authorization: Token DATABASE_TOKEN
Content-Type: text/plain

sensor,site=plant-a value=17.8 1735689600000
~~~

`bucket=plant` maps to database `plant`. Do not rely on `org=ops` to route databases in Core. The new token must be granted write permission on database `plant`.

**The read path** must change: `/api/v2/query` with Flux is not a supported Core endpoint. You can convert the query to SQL via `/api/v3/query_sql`:

~~~sql
SELECT time, site, value
FROM sensor
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY time DESC
LIMIT 100;
~~~

Send SQL via the native API:

~~~bash
curl --get "http://localhost:8181/api/v3/query_sql" \
  --header "Authorization: Bearer DATABASE_TOKEN" \
  --data-urlencode "db=plant" \
  --data-urlencode "q=SELECT time, site, value FROM sensor WHERE time >= now() - INTERVAL '1 hour' ORDER BY time DESC LIMIT 100"
~~~

Thus, a single application can **keep the v2 write path during migration** and **switch the query path to native v3**. This splits migration by each API's capabilities without assuming the whole v2 client must change simultaneously.

## 10. Self-Check Exercises

### Exercise 1 — Which Endpoint Runs Flux?

An InfluxDB 2 app sends Flux to `/api/v2/query`. When migrating to InfluxDB 3 Core, can it keep the same URL and body?

**Answer:** No. Core does not expose `/api/v2/query` as a compatible Flux API. Migrate queries to SQL/InfluxQL via native v3 endpoints or v1 InfluxQL `/query` if the query fits.

### Exercise 2 — Mapping Bucket

A v2 client sends `bucket=metrics-prod` to `/api/v2/write` on InfluxDB 3 Core. What does `bucket` mean in the compatibility endpoint?

**Answer:** The `bucket` value is used as the target database name in Core. Do not infer from the parameter name that Core uses OSS v2's organization/bucket model.

### Exercise 3 — Batch with One Invalid Line

A 100-line batch is sent via `/api/v2/write` to InfluxDB 3 Core; one line has an invalid field type. Can you expect the remaining 99 lines to be saved?

**Answer:** No. Core/Enterprise compatibility endpoints are all-or-nothing; the batch is rejected if any line is invalid. If partial writes are wanted, evaluate native `/api/v3/write_lp` and handle responses per that endpoint's contract.

### Exercise 4 — v1 Client Basic Auth

A v1 client sends Basic auth with username `admin` and password `secret`. When using Core, what must the password be?

**Answer:** The password must be a valid database token. Core ignores the username in v1-compatible credentials; username `admin` does not grant admin rights. The token must hold the corresponding operation permissions.

### Exercise 5 — Metaquery Fails

A legacy dashboard runs `SHOW SERIES CARDINALITY` via `/query` and receives an error on InfluxDB 3 Core. Is the token wrong?

**Answer:** Not necessarily. Core does not support legacy cardinality metaqueries; the token may be valid while the statement lies outside supported InfluxQL scope. Use SQL to query required schema/tag combinations or update the dashboard.

### Exercise 6 — Core and Cloud Serverless Return Different Batch Results

The same batch containing valid and invalid lines is sent to Core and Cloud Serverless. Can you assume both services return the same status/partial write semantics?

**Answer:** No. Core/Enterprise compatibility writes are all-or-nothing; Cloud Serverless has its own response contract and can report partial writes. Test on the exact edition, read the response body, and reconcile stored data.

## 11. Key Takeaways

- **v1-compatible** in InfluxDB 3 typically covers `/write` and InfluxQL `/query`; **v2-compatible** focuses on `/api/v2/write`. Do not equate a compatible write endpoint with the full API of older versions.
- `/api/v2/query` and Flux are not supported query paths in Core/Enterprise; use v1 InfluxQL `/query` or native v3 SQL/InfluxQL APIs.
- `bucket` on Core's v2-compatible write is the database name; `db` is the v1 parameter. Do not assume `org` routes databases.
- Compatibility endpoints have different schema constraints and responses than native APIs. Core/Enterprise write batches are all-or-nothing; native v3 supports partial writes.
- Tokens replace legacy credentials: v1 Basic places the token in password; v2 uses `Authorization: Token` or `Bearer`. Scope permissions per database and avoid sending tokens in query strings when headers are available.
- InfluxDB 3 Core, Enterprise, Cloud Serverless, and Cloud Dedicated have API/response differences; verify against the exact product and version.
- For new workloads, prefer native v3 APIs/clients. Keep compatibility endpoints for controlled migration and replace piece by piece based on an actual request inventory.

## Official References

1. [InfluxDB 3 Core — Compatibility APIs and client libraries for v1/v2 data writes](https://docs.influxdata.com/influxdb3/core/write-data/http-api/compatibility-apis/)
2. [InfluxDB 3 Core — InfluxDB v1 HTTP query API and InfluxQL](https://docs.influxdata.com/influxdb3/core/query-data/execute-queries/influxdb-v1-api/)
3. [InfluxDB 3 Core — HTTP endpoint list](https://docs.influxdata.com/influxdb3/core/api/all-endpoints/)
4. [InfluxDB 3 Core — InfluxQL feature support](https://docs.influxdata.com/influxdb3/core/reference/influxql/feature-support/)
5. [InfluxDB 3 Core — Write APIs and timestamp precision](https://docs.influxdata.com/influxdb3/core/api/write-data/)
6. [InfluxDB 3 Enterprise — Compatibility APIs and client libraries](https://docs.influxdata.com/influxdb3/enterprise/write-data/http-api/compatibility-apis/)
7. [InfluxDB 3 Cloud Serverless — v2 API compatibility](https://docs.influxdata.com/influxdb3/cloud-serverless/guides/api-compatibility/v2/)
8. [InfluxDB 3 Cloud Serverless — v1 HTTP API compatibility](https://docs.influxdata.com/influxdb3/cloud-serverless/guides/api-compatibility/v1/)
9. [InfluxDB 3 Cloud Dedicated — API compatibility](https://docs.influxdata.com/influxdb3/cloud-dedicated/api/data-api/api-compatibility/)
10. [InfluxDB 3 Clustered — API compatibility](https://docs.influxdata.com/influxdb3/clustered/api/data-api/api-compatibility/)
11. [InfluxDB 3 Clustered — v2 API compatibility and query limits](https://docs.influxdata.com/influxdb3/clustered/guides/api-compatibility/v2/)

*Endpoint documentation and feature scope reflect current InfluxData documentation at the time of writing. Verify your running release/edition before moving to production. This article has not yet undergone STEP 6 NEW technical Content QA.*
