# URL Structure, Authentication Credentials, and Target Resources by Version

> **Chapter:** HTTP API  
> **Scope:** Understand URL structure, HTTP methods, headers, authentication, and how to specify where to store/query data over the HTTP API of InfluxDB 1.x, 2.x, and 3.x. The focus is on identifying which API a request calls, with what permissions, and targeting which resource; Line Protocol syntax, schema design, and in-depth querying belong to dedicated lessons.
>
> **Learning Outcome:** Be able to read an InfluxDB URL, identify host/endpoint/query parameters, select the right authentication scheme, identify database + retention policy or organization + bucket or database, and avoid confusing API compatibility across generations.

## 1. What Are the Parts of an InfluxDB HTTP Request?

A basic request has the structure:

~~~text
<METHOD> <BASE_URL>/<ENDPOINT>?<QUERY_PARAMETERS>
<HTTP_HEADERS>

<REQUEST_BODY>
~~~

Example of writing data to InfluxDB 2.x:

~~~http
POST https://influx.example.net/api/v2/write?org=factory&bucket=sensors_raw&precision=ns
Authorization: Token <API_TOKEN>
Content-Type: text/plain; charset=utf-8

sensor,device_id=s01 temperature_c=24.5 1704067200000000000
~~~

It can be split into five components:

| Component | Example | Role |
| --- | --- | --- |
| Scheme | https | Selects HTTP or HTTPS; production should use HTTPS |
| Host and port | influx.example.net | Identifies the instance, cluster, or region |
| Endpoint path | /api/v2/write | Selects the API and operation |
| Query parameters | org=factory&bucket=sensors_raw&precision=ns | Specifies the target resource and request options |
| Headers + body | Authorization, Content-Type, Line Protocol | Authenticates, declares format, and carries data |

**The endpoint path and query parameters must match the API version.** For example, `/api/v2/write` is an endpoint following the v2 API interface; that does not by itself prove the server is running InfluxDB 2.x, because some 3.x products expose v2-compatible endpoints.

### 1.1. Base URL Varies by Product

| Product | Illustrative Base URL | Notes |
| --- | --- | --- |
| InfluxDB 1.x OSS | http://localhost:8086 | Default HTTP port is usually 8086 |
| InfluxDB 2.x OSS | http://localhost:8086 | Same default port, but different API paths |
| InfluxDB 3 Core | http://localhost:8181 | Default port for Core is usually 8181 |
| InfluxDB Cloud Serverless | https://region-host | Host depends on region/organization |
| InfluxDB Cloud Dedicated | https://cluster-id.region-domain | Host provisioned specifically for the cluster |

The cloud hosts in the table are illustrative. Obtain the real URL from the admin console or onboarding documentation of the exact service; do not infer a cloud hostname from an example of another region.

### 1.2. Endpoint Path Indicates the API Group

| Path | Generation/Interface | Function |
| --- | --- | --- |
| /write | v1-compatible | Write Line Protocol by database |
| /query | v1-compatible | Query with InfluxQL; some products use this for compatibility |
| /api/v2/write | v2-compatible | Write Line Protocol by bucket |
| /api/v2/query | v2 | Query with Flux in InfluxDB 2.x |
| /api/v3/write_lp | native v3 | Write Line Protocol by database |
| /api/v3/query_sql | native v3 | Query with SQL |
| /api/v3/query_influxql | native v3 | Query with InfluxQL |
| /health or /ping | version-dependent | Check service status |

**Do not substitute paths by guesswork.** `/api/v2/query` exists in InfluxDB 2.x but is not a supported compatibility query endpoint across all InfluxDB 3 services. Some 3.x services support writes via `/api/v2/write` but queries via `/query` or Flight+gRPC.

---

## 2. Distinguishing HTTP Methods, Query Parameters, Headers, and Body

### 2.1. HTTP Method

| Method | Common Usage |
| --- | --- |
| GET | Read data or metadata; suitable for short, read-only queries |
| POST | Write data; send long queries/bodies; execute certain administrative commands |
| PATCH, PUT, DELETE | Manage resources via management APIs that support these methods; do not use arbitrarily for data writes |

For example, InfluxDB 1.x allows `GET /query` for read-only `SELECT` and `SHOW`; statements like `CREATE`, `ALTER`, `DROP`, `DELETE`, `GRANT`, `REVOKE`, or `SELECT ... INTO` use `POST`. InfluxDB 2.x Flux queries use `POST /api/v2/query`. InfluxDB 3 Core allows `GET` or `POST` for native SQL query endpoints.

### 2.2. Query Parameters

Query parameters follow the `?` character, with key/value pairs joined by `&`:

~~~text
/api/v2/write?org=factory&bucket=sensors_raw&precision=ns
~~~

- org=factory: target organization.
- bucket=sensors_raw: target bucket.
- precision=ns: timestamps in the body are in nanoseconds.
- `&` separates parameters; do not add extra `?` characters for individual parameters.

Values with special characters, spaces, or long SQL/InfluxQL queries must be **URL-encoded**. Use `curl --data-urlencode` instead of manually concatenating strings:

~~~bash
curl --get "https://influx.example.net/query" \
  --data-urlencode "db=factory" \
  --data-urlencode "q=SELECT * FROM sensor WHERE site = 'hcm'"
~~~

This approach properly encodes spaces, quotes, and query characters. For long queries, prefer `POST`/body if the endpoint supports it to avoid URL length limits of proxies or HTTP servers.

### 2.3. Headers

Headers describe authentication, body format, and expected response format:

| Header | Example | Meaning |
| --- | --- | --- |
| Authorization | Token ..., Bearer ..., Basic ... | Provides authentication credentials |
| Content-Type | text/plain; charset=utf-8 | Format of the outgoing request body |
| Accept | application/csv | Desired response format |
| Content-Encoding | gzip | Compressed body if supported by the endpoint |
| Accept-Encoding | gzip | Client accepts compressed responses |

For Line Protocol, the body is usually UTF-8 text and uses `Content-Type: text/plain; charset=utf-8`. For v2 Flux queries, `Content-Type` is `application/vnd.flux`; responses typically use `Accept: application/csv`.

### 2.4. Body

The body can be:

- Line Protocol for write endpoints.
- Flux text for `/api/v2/query`.
- JSON containing the SQL query and database for `POST /api/v3/query_sql`.
- Form URL-encoded data for certain v1 POST InfluxQL requests.

Do not send Line Protocol to a query endpoint or send a JSON object to a write endpoint if the API expects LP. HTTP 200/204 is only meaningful when method, path, headers, and body all match the API contract.

---

## 3. InfluxDB 1.x: Database and Retention Policy Are the Request Target

InfluxDB 1.x uses the InfluxQL HTTP API. Data writes and queries typically go through two endpoints:

- `POST /write`
- `GET` or `POST /query`

### 3.1. Writing Data: /write

Structure:

~~~text
POST <BASE_URL>/write?db=<DATABASE>&rp=<RETENTION_POLICY>&precision=<PRECISION>
~~~

| Parameter | Required? | Meaning |
| --- | --- | --- |
| db | Yes | Target database receiving data |
| rp | No | Retention policy; if omitted, uses the database's default RP |
| precision | No | Timestamp unit in body; defaults to nanoseconds |
| u, p | When using query-string authentication | Username/password; not recommended because they can leak in URLs/logs |

Example:

~~~bash
curl --request POST \
  "http://localhost:8086/write?db=factory&rp=raw_30d&precision=ns" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'sensor,device_id=s01,site=hcm temperature_c=24.5 1704067200000000000'
~~~

In this request:

- `factory` is the database.
- `raw_30d` is the retention policy.
- `sensor` is the measurement in the body.
- `precision=ns` applies to the trailing timestamp on the line.
- `--data-binary` preserves newlines when sending multi-line batches.

If `rp` is not specified, InfluxDB writes to the **default RP**. Therefore, two requests with the same body but different `rp` values can write into two independent storage areas. Do not confuse `rp` with measurement name.

### 3.2. Querying Data: /query

Structure:

~~~text
GET <BASE_URL>/query?db=<DATABASE>&q=<INFLUXQL>
~~~

Read example:

~~~bash
curl --get "http://localhost:8086/query" \
  --data-urlencode "db=factory" \
  --data-urlencode "q=SELECT temperature_c FROM raw_30d.sensor WHERE time >= now() - 1h"
~~~

- `db` specifies the database.
- `q` contains the InfluxQL statement.
- RP can be explicitly specified in the measurement name as `rp.measurement`, such as `raw_30d.sensor`.
- `GET` is suitable for read-only `SELECT` (without `INTO`) and `SHOW` queries.
- Mutating commands such as `CREATE`, `ALTER`, `DROP`, `DELETE`, `GRANT`, `REVOKE`, or `SELECT ... INTO` require `POST` according to API documentation.

POST example for an administrative command:

~~~bash
curl --request POST "http://localhost:8086/query" \
  --data-urlencode "q=CREATE DATABASE factory_lab"
~~~

`db` in the query API URL may not be required for certain server-wide administrative commands, but for data queries you should specify the database explicitly to avoid relying on client state.

### 3.3. Authentication in InfluxDB 1.x

In InfluxDB 1.x, authentication may be **disabled by default**. When disabled, the server does not check sent credentials. When enabled, HTTP requests require valid authentication credentials.

**HTTP Basic authentication:**

~~~bash
curl --user "$INFLUX_USER:$INFLUX_PASSWORD" \
  --get "https://influx.example.net/query" \
  --data-urlencode "db=factory" \
  --data-urlencode "q=SHOW MEASUREMENTS"
~~~

**Query-string authentication (not recommended for production):**

~~~text
/query?u=USERNAME&p=PASSWORD&db=factory&q=SHOW+MEASUREMENTS
~~~

Information in the URL can appear in access logs, proxy logs, browser history, and telemetry. Use Basic Auth over HTTPS or an appropriate token mechanism instead of embedding passwords in the query string.

InfluxDB 1.8+ provides some v2-compatible endpoints; the `Authorization: Token` header on those compatibility endpoints has its own format. Do not apply v2 token syntax to all v1 endpoints.

### 3.4. Responses and Reading Errors

A successful write usually returns `204 No Content`. A successful query usually returns JSON with `results`, `series`, `columns`, and `values`. However, you must also inspect the `error` field in the JSON response; do not draw conclusions solely from the HTTP status if the body contains a statement execution error.

---

## 4. InfluxDB 2.x: Organization and Bucket Are the Request Target

InfluxDB 2.x uses organization and bucket. The API uses the `/api/v2` prefix.

### 4.1. Writing Data: /api/v2/write

Structure:

~~~text
POST <BASE_URL>/api/v2/write?org=<ORG>&bucket=<BUCKET>&precision=<PRECISION>
~~~

| Parameter | Meaning |
| --- | --- |
| org | Organization name or ID |
| bucket | Bucket name or ID |
| precision | Timestamp unit in Line Protocol; defaults to nanoseconds |

Example:

~~~bash
curl --request POST \
  "http://localhost:8086/api/v2/write?org=factory&bucket=sensors_raw&precision=ns" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'sensor,device_id=s01,site=hcm temperature_c=24.5 1704067200000000000'
~~~

Differences from v1:

- `org` and `bucket` determine the write destination.
- Does not use `db` and `rp` like native v1 endpoints.
- Retention is configured on the bucket.
- The token must have write permission for the target bucket.
- Bucket name must resolve within the appropriate organization; use ID when you want a stable identifier across renames.

If a request uses a bucket ID, organization may not be required in the same way as a bucket name depending on the endpoint/API contract. To avoid ambiguity, examples in this lesson pass both `org` and bucket name.

### 4.2. Querying Flux: /api/v2/query

InfluxDB 2.x OSS executes Flux via POST:

~~~text
POST <BASE_URL>/api/v2/query?org=<ORG>
~~~

Example:

~~~bash
curl --request POST \
  "http://localhost:8086/api/v2/query?org=factory" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: application/vnd.flux" \
  --header "Accept: application/csv" \
  --data 'from(bucket: "sensors_raw")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "sensor")'
~~~

- `org` specifies the organization for the query context.
- The bucket is specified inside Flux using `from(bucket: "sensors_raw")`.
- `Content-Type: application/vnd.flux` indicates the body is Flux.
- `Accept: application/csv` requests an annotated CSV response.
- The token must have read permission on the queried bucket.

### 4.3. Tokens and Permission Scopes

InfluxDB 2.x uses API tokens:

~~~http
Authorization: Token <API_TOKEN>
~~~

Tokens can be scoped to read/write permissions per bucket. Create tokens per application:

| Client | Typical Minimum Permissions Needed |
| --- | --- |
| Telegraf collector | Write to the corresponding metrics bucket |
| Dashboard | Read the queried buckets |
| ETL/backfill | Read source and write target |
| Administration | Required resource management permissions, separated from application tokens |

Do not use a full-privilege admin token for a collector that only needs to write to one bucket. Tokens must be kept in a secret store/environment variable and never committed to a repository.

### 4.4. v1-Compatible API in InfluxDB 2.x

InfluxDB 2.x supports several v1-compatible endpoints such as `/write` and `/query`. When using them, applications send `db` and `rp` per the v1 model; the **database + retention policy** pair is mapped via a **DBRP mapping** to the actual bucket.

~~~text
InfluxDB 1.x client
  db=factory
  rp=autogen
       |
       v
v1-compatible /write or /query
       |
       v
DBRP mapping: factory.autogen -> bucket sensors_raw
       |
       v
InfluxDB 2.x bucket
~~~

This is useful when migrating legacy applications, but for new workloads use the v2 API with `org` + `bucket`. Do not assume `db=factory` automatically maps to a bucket named `factory`; the mapping can point to a different bucket.

---

## 5. InfluxDB 3 Core: Native API Targets Database

InfluxDB 3 Core has its own native HTTP API. The data target is **database**; measurements in Line Protocol correspond to tables. The native API does not use organization + bucket or retention policies as in the v2/v1 models.

### 5.1. Writing Line Protocol: /api/v3/write_lp

Structure:

~~~text
POST <BASE_URL>/api/v3/write_lp?db=<DATABASE>&precision=<PRECISION>
~~~

Example:

~~~bash
curl --request POST \
  "http://localhost:8181/api/v3/write_lp?db=sensors&precision=nanosecond" \
  --header "Authorization: Bearer $INFLUX_DATABASE_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'sensor,device_id=s01 temperature_c=24.5 1704067200000000000'
~~~

Important parameters:

| Parameter | Meaning |
| --- | --- |
| db | Target database; required |
| precision | `auto`, `nanosecond`, `microsecond`, `millisecond`, or `second` |
| accept_partial | Allows writing valid lines when a batch has invalid lines; default in Core native API is `true` |
| no_sync | Controls when writes are acknowledged; default `false`, waits for WAL persistence to complete before acknowledging |

With `precision=auto`, Core infers the timestamp unit from the magnitude of the number. This is a convenience; production pipelines should specify precision explicitly to avoid timestamp misinterpretation. Keep `no_sync=false` if acknowledgment is required after WAL persistence; only change it when you clearly understand the trade-off regarding acknowledgment timing.

### 5.2. Querying SQL: /api/v3/query_sql

Native SQL queries support both GET and POST:

**GET with query parameters:**

~~~bash
curl --get "http://localhost:8181/api/v3/query_sql" \
  --header "Authorization: Bearer $INFLUX_DATABASE_TOKEN" \
  --data-urlencode "db=sensors" \
  --data-urlencode "q=SELECT * FROM sensor LIMIT 10" \
  --data-urlencode "format=jsonl"
~~~

**POST with JSON body:**

~~~bash
curl --request POST "http://localhost:8181/api/v3/query_sql" \
  --header "Authorization: Bearer $INFLUX_DATABASE_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{"db":"sensors","q":"SELECT * FROM sensor LIMIT 10","format":"jsonl"}'
~~~

- `db` specifies the database.
- `q` contains the SQL query.
- `format` selects the response format such as `json`, `jsonl`, `csv`, `pretty`, or `parquet`.
- `jsonl` is useful when streaming large results.

InfluxDB 3 Core also has a native `/api/v3/query_influxql` endpoint for InfluxQL workloads. Do not use `/api/v2/query` to send Flux to Core as done in InfluxDB 2.x.

### 5.3. Native Authentication and Compatibility

For Core's native API, use:

~~~http
Authorization: Bearer <DATABASE_TOKEN>
~~~

Bearer authentication works with Core endpoints. The `Authorization: Token ...` scheme is supported for v1/v2-compatible endpoints; do not assume `Token` works for every native endpoint.

### 5.4. Compatibility Endpoints on Core

Core provides compatibility endpoints to support legacy workloads:

| Endpoint | API Style | Target Resource |
| --- | --- | --- |
| /write | v1-compatible | `db` is the database |
| /query | v1-compatible | `db` is the database; InfluxQL queries |
| /api/v2/write | v2-compatible | `bucket` is used as the database name in the compatibility API |
| /api/v3/write_lp | native v3 | `db` is the database |

Compatibility helps migrate legacy clients, but it does not turn Core into a 1.x/2.x TSM server. Some data semantics, authentication behaviors, and API responses differ; when building new workloads, prefer the native v3 API and corresponding clients.

---

## 6. InfluxDB 3 Cloud Services Do Not Share the Same API Surface

The InfluxDB 3 name covers multiple products. You cannot take a Core URL/headers, swap the host for a cloud host, and assume everything behaves identically.

### 6.1. Cloud Serverless

Cloud Serverless supports a **compatibility API subset**, where:

- `/api/v2/write` is the v2-compatible endpoint for writing Line Protocol; `bucket` specifies the target bucket.
- `/write` is the v1-compatible endpoint; `db`/`rp` follow the compatibility mechanism and DBRP mapping.
- API tokens are used for authentication; v2 write uses the `Authorization: Token ...` header.
- `/api/v2/query` is not a supported query endpoint for Serverless workloads; queries can use v1-compatible `/query` with InfluxQL or Flight+gRPC for SQL/InfluxQL.
- Do not use legacy Cloud TSM APIs merely because an endpoint might respond; choose APIs documented as supported by Serverless.

v2-compatible write example:

~~~bash
curl --request POST \
  "https://<serverless-region-host>/api/v2/write?bucket=sensors_raw&precision=ns" \
  --header "Authorization: Token $INFLUX_API_TOKEN" \
  --data-binary 'sensor,device_id=s01 temperature_c=24.5 1704067200000000000'
~~~

With Serverless, `org` can be omitted in the v2 write endpoint; the token determines the organization associated with the request. Per endpoint documentation, if `org` is sent it must be a non-empty string, but it is not used to select the target organization. Do not mechanically apply OSS 2.x `org` + `bucket` rules to this service.

### 6.2. Cloud Dedicated

Cloud Dedicated separates the **Data API** and **Management API**:

| API | Purpose | Credential |
| --- | --- | --- |
| Data API | Write/query data in databases | Database token |
| Management API | Manage databases, tokens, tables, and cluster resources | Management token per service mechanism |

The Data API has v1/v2-compatible endpoints. For example, v2-compatible write uses `bucket=<DATABASE_NAME>` and `Authorization: Bearer <DATABASE_TOKEN>`; InfluxQL queries can use v1-compatible `/query?db=...`. For SQL and Arrow results, use Flight+gRPC per the service guide.

Do not use a database token to perform administrative operations requiring a management token. Conversely, do not issue a broad management token to Telegraf when it only needs to write data.

### 6.3. Cloud 3 and Clustered

Cloud 3/Clustered products have dedicated API references and hosts. Before integrating:

1. Identify the exact product name in the admin console.
2. Obtain the base URL/cluster URL from onboarding.
3. Confirm supported Data API endpoints.
4. Check token types and database permissions.
5. Determine whether queries use the HTTP API or Flight+gRPC.
6. Read the API spec for the exact edition and release.

Do not assume every cloud product uses the same port, `/api/v3` paths, or token type as local InfluxDB 3 Core.

---

## 7. Matrix for Selecting URL, Credential, and Target Resource

Use this table for quick selection when designing clients:

| Version / Product | Common Write Endpoint | Write Target | Common Authentication | Common Query Endpoint |
| --- | --- | --- | --- | --- |
| InfluxDB 1.x OSS | /write | db + rp (RP can default) | Basic when auth enabled | /query + InfluxQL |
| InfluxDB 2.x OSS | /api/v2/write | org + bucket | Token | /api/v2/query + Flux |
| InfluxDB 2.x v1 compatibility | /write | db + rp via DBRP mapping | v1/v2-compatible credentials | /query + InfluxQL via DBRP |
| InfluxDB 3 Core native | /api/v3/write_lp | db | Bearer | /api/v3/query_sql or query_influxql |
| InfluxDB 3 Core compatibility | /write, /api/v2/write | db or bucket-as-database by endpoint | Token or Bearer by endpoint | /query InfluxQL |
| Cloud Serverless | /api/v2/write or /write | Bucket or DBRP compatibility | API token; v2 uses Token | /query InfluxQL or Flight+gRPC |
| Cloud Dedicated | /api/v2/write or /write | Database via bucket/db compatibility | Database token; Bearer or Token by endpoint | /query InfluxQL or Flight+gRPC |

**How to read:** Choose the row matching the actual product running, not just the API version the client wishes to use. A compatibility endpoint may keep an old path while changing how resources or credentials are mapped.

---

## 8. Authentication: Choosing the Right Scheme and Keeping Secrets Safe

### 8.1. Three Common Schemes

| Scheme | Header Example | Where Encountered |
| --- | --- | --- |
| Basic | Authorization: Basic <base64(user:password)> | InfluxDB 1.x when auth enabled; v1 compatibility in some 3.x products |
| Token | Authorization: Token <API_TOKEN> | InfluxDB 2.x and some compatibility endpoints |
| Bearer | Authorization: Bearer <DATABASE_TOKEN> | Native InfluxDB 3 API; some Cloud Dedicated/3 APIs |

Basic only Base64-encodes credentials and does not protect them from being read in transit. Always use HTTPS when sending credentials over a network. `Token` and `Bearer` are different schemes; the server validates the scheme alongside the token, so arbitrarily changing `Token` to `Bearer` can lead to a 401.

### 8.2. Tokens Need the Right Permissions on the Right Resource

Examples of required permissions:

| Task | Resource | Permission |
| --- | --- | --- |
| Telegraf writing metrics | Specific bucket/database | Write |
| Dashboard reading metrics | Specific bucket/database | Read |
| ETL moving data | Source and target | Read source + Write target |
| Creating database/bucket/token | Management resources | Management/admin permission |

A token can be valid and still receive 403 if it lacks permission on the bucket/database. Do not resolve a 403 by immediately granting full admin rights; first check the token scope and target resource in the URL.

### 8.3. Avoid Putting Credentials in URLs

Avoid:

~~~text
https://influx.example.net/write?db=factory&u=admin&p=secret
~~~

URLs can be recorded in proxy logs, server access logs, telemetry, shell history, or monitoring. Prefer the `Authorization` header or client secret mechanisms. If a compatibility API requires query-string auth, use it only in risk-assessed situations with HTTPS and log controls.

### 8.4. Using Environment Variables in curl Examples

Linux/macOS:

~~~bash
export INFLUX_TOKEN="token-from-secret-store"
curl --header "Authorization: Token $INFLUX_TOKEN" ...
~~~

PowerShell:

~~~powershell
$env:INFLUX_TOKEN = "token-from-secret-store"
curl.exe --header "Authorization: Token $env:INFLUX_TOKEN" ...
~~~

Do not write real tokens into lesson files, repositories, or debug logs. Environment variables must be supplied to the exact process/service running the client.

---

## 9. Content-Type, Precision, and Response: Three Commonly Confused Areas

### 9.1. Content-Type Depends on the Body

| Request Body | Recommended Header |
| --- | --- |
| Line Protocol | Content-Type: text/plain; charset=utf-8 |
| Flux text | Content-Type: application/vnd.flux |
| v3 JSON query body | Content-Type: application/json |
| Form URL-encoded | Content-Type: application/x-www-form-urlencoded if sending form body |

If using `curl --data-binary @batch.lp`, declare the body with the proper LP format. Do not send a JSON wrapper containing an LP string if the endpoint expects `text/plain`.

### 9.2. Write `precision` Differs from Query `epoch`

- `precision` on a write endpoint specifies the unit used to interpret timestamps in the **request body**.
- `epoch` on a v1 query endpoint specifies the unit used for timestamps returned in the **response**.
- They are not interchangeable.

Example writing seconds:

~~~text
/write?db=factory&precision=s
~~~

Example reading response timestamps in milliseconds:

~~~text
/query?db=factory&epoch=ms&q=SELECT+*+FROM+sensor
~~~

If you send `1704067200` but the server interprets it as nanoseconds, the point will land near the year 1970 instead of 2024. Always confirm precision per endpoint and do not rely on digit count to guess units in production pipelines.

### 9.3. HTTP Status Does Not Replace Reading the Response Body

| Common Status | General Meaning | Action Needed |
| --- | --- | --- |
| 200 OK | Query/request processed at HTTP level | Check JSON `results` and `error` fields |
| 204 No Content | Write succeeded on endpoints with this contract | Record that the batch was acknowledged |
| 400 Bad Request | Invalid parameter, query, or Line Protocol | Read body, identify failing line/parameter |
| 401 Unauthorized | Missing/incorrect/invalid credential | Check scheme, token, TLS/proxy |
| 403 Forbidden | Token lacks permission for resource | Check read/write/admin permissions |
| 404 Not Found | Wrong endpoint or target resource does not exist | Check base URL, path, database/bucket |
| 413 Payload Too Large | Request body too large | Split batches, check proxy/server limits |
| 429 Too Many Requests | Rate/quota limit on applicable services | Slow down, retry with backoff, check quota |
| 5xx | Server or intermediate component error | Log request ID/body, retry with control |

With v1 InfluxQL queries, an HTTP 200 can still contain `results[].error` due to a statement error. With write endpoints that allow partial writes, the body may specify which lines were rejected. Do not blindly retry the entire batch without knowing which part was already written.

---

## 10. A Process for Determining the Right URL Before Integrating

Before writing client code, answer in order:

1. **What is the exact product?** InfluxDB 1.x OSS, 2.x OSS, 3 Core, Cloud Serverless, or Cloud Dedicated?
2. **Where does the base URL come from?** Local port, reverse proxy, or service-provisioned host/region/cluster?
3. **Which operation does the client need?** Write, query, health check, or resource management?
4. **Which endpoint is supported by the product?** Native API or v1/v2 compatibility?
5. **What is the target resource?** Database/RP, organization/bucket, or 3.x database?
6. **Which credential was issued?** Username/password, API token, database token, or management token?
7. **What is the exact header scheme?** `Basic`, `Token`, or `Bearer`?
8. **What are the body and Content-Type?** LP, Flux, JSON, or form?
9. **What are the timestamp precision and response format?**
10. **How is success verified?** HTTP status, response body, and readback query.

### 10.1. Selection Examples for Three Environments

**Environment A — Existing InfluxDB 1.8 OSS**

- Base URL: `http://localhost:8086` in lab.
- Write: `POST /write?db=factory&rp=raw_30d&precision=ns`.
- Auth: Basic if the server has authentication enabled.
- Query: `GET /query?db=factory&q=...` with InfluxQL.
- If migrating to a v2 client, verify DBRP and compatibility endpoints; do not assume swapping tokens alone is enough.

**Environment B — InfluxDB 2.x OSS**

- Base URL: `http://localhost:8086`.
- Write: `POST /api/v2/write?org=factory&bucket=sensors_raw&precision=ns`.
- Auth: `Authorization: Token ...`
- Query: `POST /api/v2/query?org=factory` with a Flux body.
- The token must have permissions on the bucket.

**Environment C — InfluxDB 3 Core**

- Base URL: `http://localhost:8181`.
- Write: `POST /api/v3/write_lp?db=sensors&precision=nanosecond`.
- Auth: `Authorization: Bearer ...`
- SQL Query: `GET/POST /api/v3/query_sql` with `db` and `q`.
- Do not send `org` or `rp` per the v1/v2 model to native endpoints.

---

## 11. Common Mistakes When Integrating the HTTP API

| Symptom | Possible Cause | Check |
| --- | --- | --- |
| 404 even with a valid token | Host/path does not belong to product or wrong prefix | Confirm base URL, version, and API reference |
| 401 despite unexpired token | Wrong `Token`/`Bearer` scheme, token from another cluster | Check header and token issuer |
| 403 when writing | Token lacks write permission on database/bucket | Check authorization scope |
| 404 database not found | Wrong `db`, DB not created yet, or mistakenly used bucket as `db` | Check resource and API target |
| 400 missing bucket | Sent to v2 endpoint without `bucket` | Add `bucket` appropriate for the product |
| v2 query returns parser error | Sent InfluxQL to Flux endpoint or vice versa | Check path and Content-Type |
| Query finds no data | Wrong database/RP, bucket, org, or DBRP mapping | Check resource mapping and time range |
| Data lands in year 1970 | Wrong write `precision` | Compare source timestamp against unit |
| Long request fails through proxy | Query URL too long | Use POST/body when supported by the API |
| HTTP 200 but no series | Statement error or valid query with no matching data | Read `results`, `error`, `series`, and range |
| Batch returns partial error | Some lines invalid or schema conflict | Read response body; retry only failing lines |
| Serverless v2 query returns 404 | `/api/v2/query` is not supported for data queries on Serverless | Use `/query` InfluxQL or Flight+gRPC |
| Cloud Dedicated management API returns 401 | Used database token for Management API | Use management token per service documentation |

### 11.1. Short Diagnostic Tree

~~~mermaid
flowchart TD
    A["HTTP request fails"] --> B{"Reached the right host/path?"}
    B -->|No| C["Check base URL, port, endpoint, and product"]
    B -->|Yes| D{"Status 401/403?"}
    D -->|Yes| E["Check auth scheme, token, and scope"]
    D -->|No| F{"Status 400?"}
    F -->|Yes| G["Check parameters, Content-Type, body, precision"]
    F -->|No| H{"Query returned 200 but empty/error?"}
    H -->|Yes| I["Read response body, db/org/bucket/DBRP, and time range"]
    H -->|No| J["Check proxy, payload size, rate limit, and server logs"]
~~~

---

## 12. Pre-Production Checklist for HTTP Clients

### URL and Resource

- [ ] Identified the exact InfluxDB product, version, edition, and API compatibility.
- [ ] Base URL comes from real configuration; use HTTPS when sending data over the network.
- [ ] Endpoint path matches the HTTP method and operation.
- [ ] Target resource is clear: database/RP, org/bucket, or 3.x database.
- [ ] Not confusing `db` with `bucket`, or `rp` with measurement/table.
- [ ] If using v1 compatibility on 2.x/3.x, DBRP mapping has been verified.

### Authentication

- [ ] Credentials are issued for the right instance/cluster.
- [ ] `Basic`/`Token`/`Bearer` scheme matches the endpoint.
- [ ] Token has least-privilege permissions on the required resources.
- [ ] Passwords/tokens are not embedded in URLs or logs.
- [ ] Secrets are supplied to the right process and have a rotation procedure.
- [ ] Management tokens and database tokens are used for their respective purposes.

### HTTP Request and Response

- [ ] `GET`/`POST` method is appropriate for the endpoint.
- [ ] Query parameters are URL-encoded.
- [ ] `Content-Type` and `Accept` match body/response.
- [ ] Timestamp `precision` is declared explicitly.
- [ ] Batches are reasonably sized and handle partial writes.
- [ ] Client inspects both HTTP status and response body.
- [ ] Appropriate timeouts, retry/backoff exist, and partially written batches are not blindly retried.
- [ ] Endpoint/resource/status are logged without exposing credentials.

**Final Principle:** An InfluxDB request is only valid when **API path, HTTP method, credential scheme, and resource target all belong to the same product contract**. v1 `db`, v2 `org` + `bucket`, and native v3 `db` can represent different storage models; compatibility endpoints only help reuse part of a client—they do not make all semantics identical.

## Official References

1. [InfluxDB 1.x — HTTP API](https://docs.influxdata.com/influxdb/v1/api/) — endpoint catalog and server status.
2. [InfluxDB 1.x — Write data](https://docs.influxdata.com/influxdb/v1/api/write/) — POST /write, db, rp, precision, response codes.
3. [InfluxDB 1.x — Query data](https://docs.influxdata.com/influxdb/v1/api/query/) — GET/POST /query, method by statement type.
4. [InfluxDB 1.x — Authentication](https://docs.influxdata.com/influxdb/v1/api/authentication/) — Basic, query-string, and Token compatibility authentication.
5. [InfluxDB OSS 2.x — API quick start](https://docs.influxdata.com/influxdb/v2/api/quick-start/) — token, /api/v2/write, /api/v2/query, DBRP compatibility.
6. [InfluxDB OSS 2.x — Query data with Flux](https://docs.influxdata.com/influxdb/v2/get-started/query/) — headers, Flux body, and annotated CSV.
7. [InfluxDB 3 Core — Write with v3 HTTP API](https://docs.influxdata.com/influxdb3/core/write-data/http-api/v3-write-lp/) — /api/v3/write_lp, database, precision, partial write.
8. [InfluxDB 3 Core — HTTP query API](https://docs.influxdata.com/influxdb3/core/query-data/execute-queries/influxdb-v3-api/) — /api/v3/query_sql, GET/POST, JSON body, and output formats.
9. [InfluxDB 3 Core — Authentication](https://docs.influxdata.com/influxdb3/core/api/authentication/) — Bearer, Token, Basic, and compatibility endpoints.
10. [InfluxDB 3 Cloud Serverless — API compatibility](https://docs.influxdata.com/influxdb3/cloud-serverless/guides/api-compatibility/) — supported v1/v2 endpoints.
11. [InfluxDB 3 Cloud Serverless — v2 API compatibility](https://docs.influxdata.com/influxdb3/cloud-serverless/guides/api-compatibility/v2/) — /api/v2/write, token, bucket, and query/manage limits.
12. [InfluxDB 3 Cloud Dedicated — HTTP API](https://docs.influxdata.com/influxdb3/cloud-dedicated/api/) — separating Data API and Management API.
13. [InfluxDB 3 Cloud Dedicated — Authentication](https://docs.influxdata.com/influxdb3/cloud-dedicated/api/data-api/authentication/) — database token, Bearer, Token, and Basic.
14. [InfluxDB 3 Cloud Dedicated — Quick start](https://docs.influxdata.com/influxdb3/cloud-dedicated/api/data-api/quick-start/) — host, write, query, and Flight+gRPC.
