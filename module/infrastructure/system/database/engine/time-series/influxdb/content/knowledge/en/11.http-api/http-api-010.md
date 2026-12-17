# Using curl to Reproduce Requests and Verify API Contracts

> **Chapter:** HTTP API  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Scope:** Using `curl` to reproduce an HTTP request, read responses accurately, and verify the InfluxDB API contract. This lesson focuses on method, URL/path, query parameters, headers, body, authentication, status codes, TLS, and response formats, with dedicated examples for OSS 1.x, OSS 2.x, and InfluxDB 3 Core.

## 1. Why Reproduce Requests with curl?

An application reports "unable to write metrics." That generic message does not reveal whether the root cause lies in the URL, token, bucket, payload, proxy, or API version. A minimal `curl` request isolates variables: send one controlled request, observe the status code, headers, and response body, then compare the exact endpoint with the real application.

The goal is not memorizing a single `curl` command. Operators need to understand the **HTTP contract** that both the client and InfluxDB must obey:

1. **Method:** Do `GET`, `POST`, `HEAD`... match the operation?
2. **URL:** Do scheme, host, port, and path point to the running version's API?
3. **Query parameters:** Do `org`, `bucket`, `database`, `precision`, `query`, and `format` have the right names and values?
4. **Headers:** Do `Authorization`, `Content-Type`, and `Accept` have the right types and values?
5. **Body:** Are line protocol, Flux, or SQL in the right place with the right encoding?
6. **Response:** What do status, headers, and body report about the outcome?
7. **Transport:** Are TLS, proxies, timeouts, or DNS altering requests/responses?

After this lesson, learners can:

- Read an HTTP request as a contract consisting of method, URL, headers, and body.
- Use `curl` to reproduce write/query requests for OSS 1.x, OSS 2.x, and 3 Core.
- Use the right authentication type: Basic auth per v1 config, `Token` for v2 API, `Bearer` token for native v3 API.
- Choose `Content-Type` and `Accept` matching line protocol, Flux CSV, and SQL JSON/CSV.
- Preserve payload newlines with `--data-binary` and encode query parameters with `--data-urlencode`.
- Collect status codes, response headers, and bodies to isolate faults.
- Diagnose errors caused by endpoint/version, permissions, proxies, TLS, timeouts, or payloads.
- Share a safe reproduction without exposing tokens or sensitive data.

Examples use common default local endpoints. Replace URLs, targets, and credentials with your lab environment values. Never run test write requests against production without verifying the target database/bucket.

## 2. Model of an HTTP Request

~~~text
METHOD scheme://host:port/path?query_parameters
Header-Name: header-value
Header-Name: header-value

request body
~~~

General example:

~~~http
POST /api/v2/write?org=plant-ops&bucket=lab&precision=ns HTTP/1.1
Host: localhost:8086
Authorization: Token <token>
Content-Type: text/plain; charset=utf-8

sensor_readings,device=s-17 temperature_c=26.4
~~~

| Component | Verification Question | Common Mistake |
| --- | --- | --- |
| Method | Does the endpoint require GET or POST? | Sending GET to a write API |
| Scheme/host/port | Calling HTTP or HTTPS, right server and port? | Wrong port, reverse proxy, DNS |
| Path | Right prefix and endpoint for the version? | Using `/api/v2/write` on v1 |
| Query | Right parameter names, URL encoding, and target? | Wrong `org`, `bucket`, `db`, or `precision` |
| Authorization | Does token/credential type match the API? | Sending `Bearer` instead of `Token` |
| Content-Type | Which format is the server told the body uses? | Sending Flux as `text/plain` or line protocol as JSON |
| Accept | Which format does the client want back? | Expecting JSON when endpoint returns CSV |
| Body | Is content syntactically valid and unaltered? | Stripped newlines, shell character expansion |
| Response | Do status and body confirm the outcome? | Checking only status or only body |

A request can reach the right server yet still fail due to a single mismatched contract element. When reproducing, change one factor at a time and save the minimal working request.

## 3. Identify the Product API Before Writing curl

The name "InfluxDB" spans multiple generations. Endpoints, targets, authentication, and query languages differ.

| Product | Common Local Port | Write Endpoint | Query Endpoint in Lesson | Target | Query Language |
| --- | ---: | --- | --- | --- | --- |
| InfluxDB OSS 1.x | 8086 | POST `/write` | GET/POST `/query` | Database + optional retention policy | InfluxQL |
| InfluxDB OSS 2.x | 8086 | POST `/api/v2/write` | POST `/api/v2/query` | Organization + bucket | Flux |
| InfluxDB 3 Core native API | 8181 | POST `/api/v3/write_lp` | GET `/api/v3/query_sql` | Database | SQL or InfluxQL |

**Ports are only common defaults**, not a reliable way to identify versions. Installations can change ports or place InfluxDB behind a reverse proxy with a custom base path. Always confirm the deployed binary/server and API before selecting commands.

### 3.1. Three Non-Interchangeable Authentication Schemes

- **OSS 1.x:** may enable HTTP authentication and use Basic auth per config; instances with auth disabled may allow unauthenticated requests. Never disable production auth just to make an example work.
- **OSS 2.x API v2:** uses the `Authorization` header with the **Token** scheme.
- **InfluxDB 3 Core native API:** uses the `Authorization` header with the **Bearer** scheme.

InfluxDB 3 Core also exposes v1/v2-compatible endpoints. If a client calls a compatibility endpoint, follow that endpoint's contract; do not infer the header type solely from Core running underneath.

### 3.2. Query Structures Also Differ

- OSS 1.x uses **InfluxQL** at `/query`.
- OSS 2.x uses **Flux** at `/api/v2/query`; compatibility endpoints may support InfluxQL depending on configuration.
- InfluxDB 3 Core native queries support **SQL** and **InfluxQL**; it does not run native Flux.

You cannot swap the URL in a v2 Flux command to a v3 endpoint and expect the server to translate languages automatically. Check path, `Content-Type`, body, and query language together.

## 4. Essential curl Options to Know

| Option | Meaning | When to Use |
| --- | --- | --- |
| `-X` / `--request` | Specifies HTTP method | Explicit POST or special methods |
| `-H` / `--header` | Adds an HTTP header | `Authorization`, `Content-Type`, `Accept` |
| `--data-binary` | Sends body verbatim, preserving newlines/bytes | Line protocol or file payloads |
| `--data-urlencode` | URL-encodes a parameter or value | Query strings with spaces, quotes, SQL |
| `--get` | Places `--data-urlencode` data onto GET query string | Calling GET query endpoints |
| `-i` / `--include` | Shows response headers alongside body | Viewing status and headers in one run |
| `-sS` | Hides progress bar while still showing curl errors | Clean logs that still surface transport failures |
| `-o file` | Writes response body to a file | Separating body from terminal output |
| `-w` / `--write-out` | Prints metadata after request | Capturing status code, timings |
| `--connect-timeout` | Caps connection establishment time | Avoiding long hangs when connecting |
| `--max-time` | Caps total request duration | Smoke tests with deadlines |
| `-u` / `--user` | Sends HTTP Basic credentials | v1 API when auth is enabled |
| `--cacert` | Specifies trusted CA certificate | HTTPS with an internal CA |
| `-v` | Verbose request/response output | Temporary diagnostics; can expose sensitive headers |

**Difference between `--data` and `--data-binary`:** `--data-binary @points.lp` is suitable when sending a line protocol file verbatim, preserving newlines between points. `--data` can process bodies under form rules and set a different default `Content-Type`; do not use it arbitrarily for `text/plain` payloads.

`--data-urlencode` is for URL parameters or values needing encoding, such as SQL statements with spaces, quotes, and special characters. Do not use it to send a line protocol body.

### 4.1. Inspecting Status Code and Body Separately

~~~bash
curl --silent --show-error \
  --output response.body \
  --write-out 'HTTP %{http_code}\nContent-Type %{content_type}\nTotal %{time_total}s\n' \
  'http://localhost:8086/health'
~~~

The response body is written to `response.body`; status, content type, and total duration are printed to the terminal. For errors, inspect both. If you want to view headers inline, use `-i`; there is no need to simultaneously save the body to a file and print full headers in every situation.

### 4.2. Checking curl Before Reproducing

~~~bash
curl --version
~~~

Record the `curl` version and TLS libraries compiled into the binary when investigating HTTPS issues. The `--fail-with-body` option is only available in sufficiently recent `curl` versions; examples in this lesson do not require it.

## 5. Preparing Payloads and Queries as Files

Separating the body from the command line makes requests repeatable, avoids quoting bugs, and preserves multi-line inputs.

Create `points.lp`:

~~~text
http_probe,device=demo-01,site=lab-a temperature_c=26.4,ok=true
http_probe,device=demo-02,site=lab-a temperature_c=27.1,ok=true
~~~

Create `query.flux` for OSS 2.x:

~~~flux
from(bucket: "http_lab")
  |> range(start: -15m)
  |> filter(fn: (r) =>
    r._measurement == "http_probe" and
    r._field == "temperature_c"
  )
  |> keep(columns: ["_time", "_value", "device", "site"])
~~~

And `query.sql` for InfluxDB 3 Core:

~~~sql
SELECT time, device, site, temperature_c
FROM http_probe
WHERE time >= NOW() - INTERVAL '15 minutes'
ORDER BY time DESC
LIMIT 20;
~~~

When reproducing bugs, save a sanitized copy of the payload and query with sensitive data removed. Never store tokens in the same directory or commit test files containing credentials.

## 6. Practice A — InfluxDB OSS 1.x

Assume a local server at `http://localhost:8086`, database `http_lab` exists, and authentication is appropriately configured. If authentication is enabled, use a user with permissions on that database; do not assume every v1 server allows anonymous access.

### 6.1. Ping Server

~~~bash
curl --silent --show-error --include \
  'http://localhost:8086/ping'
~~~

OSS 1.x typically returns **204 No Content** for `GET /ping`, accompanied by version headers. An empty body is normal for 204. Ping only confirms the endpoint responds; it does not prove the database exists or the user has write permissions.

### 6.2. Write Line Protocol

~~~bash
curl --silent --show-error --include \
  --request POST \
  'http://localhost:8086/write?db=http_lab&precision=ms' \
  --header 'Content-Type: text/plain; charset=utf-8' \
  --data-binary @points.lp
~~~

If the server requires Basic auth, add this flag to the same `curl` command:

~~~bash
--user "$INFLUX_USER:$INFLUX_PASSWORD"
~~~

Avoid putting real passwords in documentation, shared scripts, or shared terminal history; prefer credential stores/secret managers and HTTPS.

**Request contract:**

| Component | Value |
| --- | --- |
| Method | POST |
| Path | `/write` |
| Target | `db=http_lab` |
| Precision | `ms` in example |
| Content-Type | `text/plain; charset=utf-8` |
| Body | Line protocol file |
| Typical success | HTTP 204 |

OSS 1.x defaults precision to nanoseconds if omitted. The `points.lp` file in this example omits timestamps, so precision does not affect those lines; when payloads include timestamps, `precision` must reflect the exact numeric unit.

### 6.3. Query with InfluxQL

~~~bash
curl --silent --show-error --include --get \
  'http://localhost:8086/query' \
  --data-urlencode 'db=http_lab' \
  --data-urlencode 'q=SELECT temperature_c FROM http_probe WHERE time > now() - 15m'
~~~

If auth is enabled, add Basic auth as in the write step. `--get` places `db` and `q` onto the query string; `--data-urlencode` ensures spaces and InfluxQL characters are encoded. A successful response is typically JSON containing `results` and `series` if data exists; a query matching zero rows may return valid JSON with an empty series.

### 6.4. Distinguishing Empty Queries from Query Errors

- HTTP 200 with JSON `results` lacking `series`: request may be valid yet found no points matching the filter/time range.
- JSON containing `error` or `results[].error`: query errored even if status in some versions/compatibility paths requires inspecting the body.
- HTTP 401/403: authentication/permissions.
- HTTP 404: wrong path, proxy, or endpoint.
- Do not conclude from HTTP 200 alone; parse the body to check for query-level errors.

## 7. Practice B — InfluxDB OSS 2.x

Assume OSS 2.x at `http://localhost:8086`, organization `plant-ops`, bucket `http_lab` already created, and a token with write/read permissions on the bucket. The v2 API uses `Token` auth.

Export the token in Bash for the current terminal session:

~~~bash
export INFLUX_TOKEN='REPLACE_WITH_READ_WRITE_TOKEN'
~~~

Do not replace placeholders with real tokens in documentation files. In production, load secrets from your system's secret management mechanism.

### 7.1. Check Health

~~~bash
curl --silent --show-error --include \
  'http://localhost:8086/health'
~~~

OSS 2.x typically returns HTTP 200 and JSON showing status `pass` when healthy. Health does not confirm the token has read/write permissions on a bucket; you still need to call data endpoints.

### 7.2. Write via v2 API

~~~bash
curl --silent --show-error --include \
  --request POST \
  'http://localhost:8086/api/v2/write?org=plant-ops&bucket=http_lab&precision=ns' \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header 'Content-Type: text/plain; charset=utf-8' \
  --data-binary @points.lp
~~~

**Contract:**

| Component | Value |
| --- | --- |
| Method | POST |
| Path | `/api/v2/write` |
| Target | `org=plant-ops`, `bucket=http_lab` |
| Precision | `ns` |
| Authorization | `Token ...` |
| Content-Type | `text/plain` |
| Body | Line protocol |
| Typical success | HTTP 204 No Content |

A token with bucket write permission is required. A write-only token does not necessarily have query permission; use a read/write token in the lab or two appropriately scoped tokens for each operation.

### 7.3. Query with Flux

~~~bash
curl --silent --show-error --include \
  --request POST \
  'http://localhost:8086/api/v2/query?org=plant-ops' \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header 'Content-Type: application/vnd.flux' \
  --header 'Accept: application/csv' \
  --data-binary @query.flux
~~~

**Contract:**

- Method `POST`.
- Query parameter `org` selects the organization.
- `Authorization` uses `Token`.
- `Content-Type: application/vnd.flux` indicates the body is Flux.
- `Accept: application/csv` requests annotated CSV output.
- Body is a Flux script, not line protocol.

The CSV response may include metadata lines such as `#datatype`, `#group`, `#default`. These are part of the annotated CSV format, not errors. If a query is valid yet matches zero points, the response may still be CSV containing only metadata/headers.

### 7.4. Distinguishing Write Success from Query Permission

If writes return 204 yet queries return 403, inspect the token. Do not assume the bucket or measurement was never created just because the query was denied. Verify the token's read permission, organization, bucket, and query endpoint before modifying the payload.

## 8. Practice C — InfluxDB 3 Core Native API

Assume InfluxDB 3 Core at `http://localhost:8181`, database `http_lab` exists, and a token has corresponding permissions. Native API uses database, `Bearer` tokens, and SQL/InfluxQL.

~~~bash
export INFLUXDB3_AUTH_TOKEN='REPLACE_WITH_INFLUXDB3_TOKEN'
~~~

### 8.1. Check Health and Ping

~~~bash
curl --silent --show-error --include \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  'http://localhost:8181/health'
~~~

Core's `/health` endpoint requires authentication by default. HTTP 401 when missing a token can be an authentication response, not proof the server is down. Core uses `GET /ping` to fetch server/build info; do not treat `HEAD /ping` as a cross-generation compatibility test.

~~~bash
curl --silent --show-error --include \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  'http://localhost:8181/ping'
~~~

### 8.2. Write Line Protocol via Native v3

~~~bash
curl --silent --show-error --include \
  --request POST \
  'http://localhost:8181/api/v3/write_lp?db=http_lab&precision=nanosecond&accept_partial=false' \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header 'Content-Type: text/plain' \
  --data-binary @points.lp
~~~

**Contract:**

| Component | Value |
| --- | --- |
| Method | POST |
| Path | `/api/v3/write_lp` |
| Target | `db=http_lab` |
| Precision | `nanosecond` in example |
| Partial behavior | `accept_partial=false` |
| Authorization | `Bearer ...` |
| Content-Type | `text/plain` |
| Body | Line protocol |
| Typical success | HTTP 204 |

Native v3 supports precision names `second`, `millisecond`, `microsecond`, `nanosecond`, and `auto` per the API. The example file omits timestamps so precision does not alter timestamps; if timestamps are added, set the matching unit. `accept_partial=false` is helpful for batch testing: if a bad line exists, it requests rejecting the whole batch per endpoint/version semantics. Do not carry this parameter over to v1/v2 APIs if unsupported.

### 8.3. Query SQL via HTTP API

~~~bash
curl --silent --show-error --include --get \
  'http://localhost:8181/api/v3/query_sql' \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --data-urlencode 'db=http_lab' \
  --data-urlencode "q=SELECT time, device, site, temperature_c FROM http_probe WHERE time >= NOW() - INTERVAL '15 minutes' ORDER BY time DESC LIMIT 20" \
  --data-urlencode 'format=json'
~~~

**Contract:**

- Method `GET`.
- Path `/api/v3/query_sql`.
- Target `db=http_lab`.
- Query parameter `q` is URL-encoded SQL.
- `format=json` requests JSON output.
- `Authorization` uses a `Bearer` token.

For long or complex SQL statements, `--data-urlencode` spares manual escaping of spaces, quotes, and `&` characters. Never concatenate raw SQL into URLs via string concatenation when parameter encoding is available.

### 8.4. Query CSV If Row-Oriented Reading Is Needed

You can change `format=json` to `format=csv` to receive CSV if the endpoint/version supports that format. Do not assume v3 SQL responses use the same annotated CSV schema as v2 Flux; response formatting is a separate part of the contract.

## 9. Query Parameters and URL Encoding

A URL has the form:

~~~text
scheme://host:port/path?key1=value1&key2=value2
~~~

`&` separates query parameters; spaces and certain characters must be URL-encoded. When writing `curl`, two common patterns exist:

**Approach 1 — Short URL, simple values:**

~~~bash
curl 'http://localhost:8086/api/v2/write?org=plant-ops&bucket=http_lab&precision=ns'
~~~

**Approach 2 — Let curl encode each parameter:**

~~~bash
curl --get 'http://localhost:8086/query' \
  --data-urlencode 'db=http_lab' \
  --data-urlencode 'q=SELECT temperature_c FROM http_probe WHERE time > now() - 15m'
~~~

For GET query APIs, `--get` puts `--data-urlencode` parameters into the URL. For the v2 POST query API, `org` goes in the URL while the Flux script goes in the body; do not add `--get`, as it turns the request into GET.

### 9.1. Avoiding Shell Mangling of URLs

URLs containing `&` in a shell must be quoted; otherwise the shell interprets `&` as a background operator. Similarly, SQL containing single and double quotes must be quoted properly. Using body files and `--data-urlencode` is usually easier to reproduce than multi-layered shell escaping.

### 9.2. Distinguishing Query Parameters from Body Fields

- `bucket=http_lab` is a v2 API query parameter, not a tag or field.
- `precision=ms` is a query parameter controlling timestamp interpretation, not a field.
- `temperature_c=26.4` in the line protocol body is a point field.
- `device=s-17` in the line protocol body is a tag.
- `q=...` is a query parameter or query body depending on the API; do not move it arbitrarily between endpoints.

## 10. Content-Type and Accept: Two Different Directions

**`Content-Type`** describes the body format sent by the client. **`Accept`** describes the response format the client wants back. They are not interchangeable.

| Request | Content-Type | Typical Accept | Body |
| --- | --- | --- | --- |
| Write line protocol v1/v2/v3 | `text/plain` | Not needed in basic examples | Line protocol |
| Query Flux v2 | `application/vnd.flux` | `application/csv` | Flux script |
| Query SQL v3 | `format` param per endpoint; GET query in URL | `application/json` if required/supported by endpoint/version | SQL in query parameter |
| Query InfluxQL v1 | `q` query parameter | `application/json` | InfluxQL in query string |

Sending a Flux body with `Content-Type: text/plain` can prevent the server from recognizing the query format. Setting `Accept: application/json` when the endpoint returns CSV by contract can break client response parsing. Read the exact version's endpoint docs instead of reusing one header set across all APIs.

## 11. Reading Responses: Status Codes, Headers, and Body

### 11.1. Common Status Codes

| Status | Common Interpretation | How to Handle |
| --- | --- | --- |
| **200 OK** | Query/health succeeded per endpoint | Check body for data rows or status `pass` |
| **204 No Content** | Write/ping succeeded per endpoint | Empty body is normal; proceed to readback if needed |
| **400 Bad Request** | Invalid query, payload, parameters, or syntax | Read body, check method/path/`Content-Type`/body |
| **401 Unauthorized** | Missing or invalid credential | Check auth header and secret |
| **403 Forbidden** | Authenticated yet lacking permission | Check token scope and target |
| **404 Not Found** | Wrong path or target not found | Check API version, base path, database/bucket |
| **413 Payload Too Large** | Request exceeds server/proxy limit | Split batch and check limits |
| **422 Unprocessable Entity** | Endpoint may reject invalid schema/payload | Read body and docs for exact endpoint/version |
| **429 Too Many Requests** | Rate-limited if service/proxy enforces it | Slow down, backoff, check quota |
| **5xx** | Server or backing component failure | Check logs, service health, retry with control |

Status codes are common indicators, not guarantees that every version or reverse proxy returns the exact same code for the same fault. **Body and headers are mandatory corroborating evidence** before concluding.

### 11.2. 204 Without a Body Is Normal Success

InfluxDB write endpoints typically return HTTP **204 No Content** on successful writes. With `-i`, `curl` prints status and response headers with no body. Do not use `--fail` and conclude "empty response means failure."

204 only confirms the write API accepted the request per endpoint contract. It does not prove the dashboard is querying the right bucket, database, measurement, field, or time range.

### 11.3. 200 Does Not Always Mean Data Exists

A valid query matching zero points can return HTTP 200 with an empty result. Read JSON/CSV and distinguish:

- Request parsed cleanly, no matching rows.
- Query had an error expressed inside the body.
- Proxy returned an HTML page or error JSON instead of InfluxDB's response.
- Query is valid, yet the time range missed the timestamps.

Never rely on 200 alone to mark a data verification check as passed.

### 11.4. Useful Headers During Investigation

~~~bash
curl --silent --show-error --include \
  'http://localhost:8086/health'
~~~

Observe `Content-Type`, `Date`, version headers if provided by the endpoint, and proxy-related headers. Version headers may be absent or stripped by proxies; never rely on them as the sole source for product identification.

## 12. TLS, Proxies, and Timeouts

### 12.1. HTTPS with an Internal CA

If the server uses a certificate signed by an internal CA:

~~~bash
curl --silent --show-error --include \
  --cacert ./company-ca.pem \
  'https://influxdb.example.internal/health'
~~~

`--cacert` adds the CA so `curl` verifies the server certificate. If the environment uses mutual TLS, a client certificate/key may also be required per security policy:

~~~bash
curl --silent --show-error --include \
  --cacert ./company-ca.pem \
  --cert ./client.crt \
  --key ./client.key \
  'https://influxdb.example.internal/health'
~~~

Do not use `-k`/`--insecure` as a permanent fix. That option skips certificate verification and can hide trust errors or server impersonation risks. Only use it temporarily in an isolated lab to isolate TLS failures, then fix CA/certificates properly.

### 12.2. Connect Timeouts and Total Timeouts

~~~bash
curl --silent --show-error \
  --connect-timeout 3 \
  --max-time 15 \
  --include \
  'http://localhost:8086/health'
~~~

- `--connect-timeout 3`: up to 3 seconds to establish the connection.
- `--max-time 15`: up to 15 seconds for the entire request.

For heavy query requests, 15 seconds may be too short; tune per SLA and query complexity. On timeout, the client does not always know how far the server got with a write request. For writes, keep payloads and point identities stable during inspection/replay; never generate fresh timestamps just because the response was lost.

### 12.3. Reverse Proxies and Base Paths

If InfluxDB sits behind a reverse proxy, the public URL may be `https://metrics.example.com/influx/`. The proxy must forward path, query string, method, body, and `Authorization` headers intact. Common pitfalls:

- Proxy strips the `/influx` prefix.
- Fails to forward the `Authorization` header.
- Body size limit is smaller than Telegraf batches.
- Proxy timeout is shorter than queries.
- TLS terminates at the proxy while upstream uses a different scheme/port.
- URL rewrites turn `/api/v2/write` into a non-existent path.

Reproduce requests directly against the server (if permitted) and via the proxy to compare. Never send tokens over unencrypted HTTP across untrusted networks.

## 13. Protecting Credentials and Data During Reproduction

### 13.1. Never Put Real Tokens in Shared Files

~~~bash
export INFLUX_TOKEN='REPLACE_WITH_TOKEN'
curl --header "Authorization: Token $INFLUX_TOKEN" ...
~~~

In production scripts, fetch secrets from a secret manager or runtime-injected environment variables. Tokens must never appear in:

- Git repositories, committed `.env` files, or public tickets.
- Terminal screenshots/debug logs.
- Commands pasted into chat or email.
- Unredacted `curl` trace files shared with others.

### 13.2. Verbose Mode Can Expose Authorization

Verbose mode helps inspect request lines, TLS, and headers, yet it can expose `Authorization` headers or cookies. Before sharing output:

- Remove/redact tokens, usernames/passwords, cookies, and sensitive queries.
- Remove point data containing personal identifiers.
- Keep sanitized methods, paths, header names, statuses, and response bodies so the failure remains reproducible.

Do not use `--trace` or `--trace-ascii` in production without a process to protect trace files.

### 13.3. Least Privilege

Use tokens holding only required permissions:

- Writers only need write permission on the target bucket/database.
- Dashboards/query clients need read permission.
- Admin tokens are reserved strictly for necessary administrative operations.
- Do not share admin tokens with Telegraf or smoke test scripts.

If writes succeed yet queries return 403, inspect read scopes; do not grant admin permissions by default just to make queries work.

## 14. Windows PowerShell: Use curl.exe and Proper Quoting

In Windows PowerShell, `curl` may be an alias for `Invoke-WebRequest`. To run the real `curl` binary, invoke **`curl.exe`**.

Set a token in the PowerShell session:

~~~powershell
$env:INFLUX_TOKEN = 'REPLACE_WITH_TOKEN'
~~~

Write line protocol to OSS 2.x in a single command:

~~~powershell
curl.exe --silent --show-error --include --request POST 'http://localhost:8086/api/v2/write?org=plant-ops&bucket=http_lab&precision=ns' --header "Authorization: Token $env:INFLUX_TOKEN" --header 'Content-Type: text/plain; charset=utf-8' --data-binary '@points.lp'
~~~

Differences from Bash:

- Use single quotes around URLs so PowerShell does not interpret `&`.
- Use `curl.exe` to avoid the alias.
- `--data-binary '@points.lp'` reads the payload file; keep quotes so PowerShell does not expand strings.
- Environment variables are accessed via `$env:INFLUX_TOKEN`.
- For multi-line commands, place PowerShell's line continuation character at the end of each line with no trailing space afterward.

To save the response body to a file and print status:

~~~powershell
curl.exe --silent --show-error --output response.body --write-out 'HTTP %{http_code} Content-Type %{content_type}' 'http://localhost:8086/health'
~~~

## 15. A Portable Error-Reproduction Workflow

A good bug report lets someone else rerun the request without needing access to sensitive data.

### 15.1. Gather Seven Pieces of Information

| Piece of Information | Record |
| --- | --- |
| Product/version | OSS 1.x, OSS 2.x, 3 Core; exact version if known |
| Client | `curl` version, OS/shell |
| Endpoint | Scheme, masked host if sensitive, port, path |
| Request contract | Method, query parameters, header names, `Content-Type`, `Accept` |
| Body | Minimal file stripped of sensitive data |
| Response | HTTP status, helpful response headers, redacted body |
| Expected vs. actual result | E.g., expected 204, received 401; or query expected 2 rows, received 0 |

Never put real token values in reports. Replace them with `[REDACTED]`, while keeping the auth header type intact so others can verify the contract.

### 15.2. Shrink the Request to a Minimal Case

If a 10,000-line batch fails, create a file with a single representative line. If a long query fails, progressively remove filters and keep a short time range. The goal is finding **the smallest component that flips the request from passing to failing**.

An effective sequence:

1. Check the health/ping endpoint for the exact version.
2. Verify credentials and target with a suitable read operation.
3. Send a minimal single point to a lab target.
4. Query back that exact measurement/table over the freshly written window.
5. Incrementally restore payload complexity, filters, or batch size until the failure reappears.
6. Record the exact status/body and reproduction conditions.

### 15.3. Distinguishing Client, Proxy, and Server Errors

- If `curl` cannot establish a connection: check DNS, routing, port, TLS, and firewall.
- If a proxy returns custom HTML/JSON: the response may never have reached InfluxDB.
- If the request reached InfluxDB and the body reports a parse/schema/auth error: handle per server message.
- If `curl` succeeds while the application fails: compare method, URL, headers, body bytes, encoding, timeouts, and proxy settings between the two clients.

Never compare two requests by URL alone; a single differing header or body encoding can alter the outcome.

## 16. API Contract Verification Checklist

| Area | Acceptance Question | PASS When |
| --- | --- | --- |
| Product | Generation and endpoint accurately identified? | Path/port match product |
| Method | `GET`/`POST` match contract? | Server accepts the intended operation |
| URL | Scheme, host, port, base path accurate? | No unexpected redirects/rewrites |
| Query | `org`, `bucket`, `db`, `precision`, `q`, `format` accurate? | Server handles the target and parameters properly |
| Auth | Token/Basic type and scope accurate? | No 401/403 |
| Content-Type | Body format declared accurately? | Server parses the request type cleanly |
| Accept | Response format requested accurately? | Client parses CSV/JSON cleanly |
| Body | Payload/query unaltered by shell? | Bytes and newlines match source file |
| Status | Status code read accurately? | Result matches endpoint contract |
| Response body | Body parsed for application-level errors? | Errors inside JSON/CSV not ignored |
| TLS/proxy | CA, path, headers, and timeouts accurate? | Request traverses intended route |
| Readback | Data queried back from right target/time range? | Returned rows match written data |

## 17. Self-Check Exercises with Answers

**Exercise 1 — Choosing the method.** Why does writing data via the v2 API use `POST /api/v2/write`, while querying Flux also uses `POST` at `/api/v2/query`?

**Answer:** The method defines how the request is sent; the path distinguishes the operation. Both writes and queries carry a body so both use `POST` per endpoint contract, though their bodies are line protocol and Flux respectively.

**Exercise 2 — Choosing Authorization.** An OSS 2.x request uses `Authorization: Bearer ...` and gets 401. What should be checked?

**Answer:** The v2 API uses `Authorization: Token ...`. Check header scheme, token, `org`/`bucket`, and write/read permissions. `Bearer` is used for the native v3 API.

**Exercise 3 — Multi-line body.** Why is `--data-binary @points.lp` generally preferable to passing `-d` with a multi-line string?

**Answer:** `--data-binary` keeps file contents nearly verbatim, preserving newlines and bytes. It reproduces multi-point payloads without form handling or shell quoting altering them.

**Exercise 4 — HTTP 204.** The write API returns 204 with an empty body. Did the request fail?

**Answer:** No. `204 No Content` is the normal success status for write endpoints. Run a readback query if you want to confirm data landed in the right target and time range.

**Exercise 5 — HTTP 200 with zero rows.** A query returns 200 with an empty result. Can you conclude InfluxDB is down?

**Answer:** No. The query may be valid yet its filters/time range matched nothing. Check the body, database/bucket, measurement/table, fields, tags, and timestamps.

**Exercise 6 — Wrong endpoint.** A client targets OSS 2.x yet sends `POST /api/v3/write_lp`. What needs to be fixed?

**Answer:** Use `/api/v2/write` with `org`/`bucket` and `Token` auth; do not just change the port. Endpoint, target, auth, and precision must all belong to one API contract.

**Exercise 7 — GET query with SQL.** Why combine `--data-urlencode` with `--get`?

**Answer:** `--get` places encoded values into the query string. It prevents failures from spaces, quotes, and special characters in SQL. Do not use `--get` for v2 Flux POST queries because it changes the HTTP method.

**Exercise 8 — TLS certificate error.** Curl reports it does not trust the internal server's CA. Should `-k` be used long-term?

**Answer:** No. Supply the proper CA via `--cacert` or configure the trust store; `-k` disables certificate verification and should only be used temporarily in an isolated lab for diagnostics.

**Exercise 9 — Query 403 after write 204.** What is the typical cause?

**Answer:** The token has write permission yet lacks read permission, or the query targets a different resource/scope. Use credentials with matching read permission; do not default to admin tokens.

## 18. Official Documentation for Cross-Reference

Always consult docs for your exact product and endpoint:

1. [InfluxDB OSS 1.x — HTTP API](https://docs.influxdata.com/influxdb/v1/tools/api/) — `/ping`, `/write`, `/query`, auth, and query parameters.
2. [InfluxDB OSS 2.x — API quick start](https://docs.influxdata.com/influxdb/v2/api/quick-start/) — health, write, and query APIs.
3. [InfluxDB OSS 2.x — Write data with HTTP API](https://docs.influxdata.com/influxdb/v2/write-data/developer-tools/api/) — `/api/v2/write`, auth, and precision.
4. [InfluxDB OSS 2.x — Query data with HTTP API](https://docs.influxdata.com/influxdb/v2/query-data/execute-queries/influx-api/) — `/api/v2/query`, Flux, and CSV.
5. [InfluxDB 3 Core — Server information](https://docs.influxdata.com/influxdb3/core/api/server-information/) — health and ping.
6. [InfluxDB 3 Core — Write line protocol over HTTP](https://docs.influxdata.com/influxdb3/core/write-data/http-api/v3-write-lp/) — `/api/v3/write_lp`, database, and precision.
7. [InfluxDB 3 Core — SQL query HTTP API](https://docs.influxdata.com/influxdb3/core/query-data/execute-queries/influxdb-v3-api/) — `/api/v3/query_sql`, format, and query parameters.
8. [curl — command line options](https://curl.se/docs/manpage.html) — methods, headers, data, URL encoding, timeouts, TLS, and response metadata.

> **Reproduction Principle:** An HTTP API failure can only be isolated when you preserve **method + URL + query + headers + body + response**. Choose the contract matching your InfluxDB version, send bodies verbatim, read both status and response body, protect credentials, and verify results with an appropriate readback query.
