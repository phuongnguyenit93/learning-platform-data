# Testing HTTP API Contracts and SDK Error Mapping

## Objectives and Scope

HTTP API contract testing confirms that clients and InfluxDB 3 Enterprise agree on endpoints, methods, parameters, payloads, response formats, status codes, and error handling. SDK testing adds another layer: the same server response must be translated by the client library into an exception, callback, or result that the application can handle safely.

This lesson focuses on InfluxDB 3 Enterprise, anchored on current API documentation and release notes through the 3.12 line. Topics include:

- Native v3 write API: **POST /api/v3/write_lp**.
- Compatibility write APIs: **POST /api/v2/write** and **POST /write**.
- Native v3 query APIs: **GET/POST /api/v3/query_sql** and **GET/POST /api/v3/query_influxql**.
- Compatibility query API: **GET/POST /query** for InfluxQL v1.
- Authentication, health, and readiness.
- Distinguishing client errors, permission errors, schema errors, resource errors, and transient errors.
- Error mapping in InfluxDB 3 Python/Go clients and v1/v2 clients.

Never treat all endpoints as a single uniform contract. Native v3 writes support partial writes; the two compatibility write endpoints do not support partial writes. v3 query SDKs may use Flight/gRPC instead of HTTP, so SDK query tests and HTTP query tests must be designed as separate layers.

After this lesson, you will be able to build an API test matrix, verify partial-write semantics, inspect response bodies and content types, classify HTTP status codes into application errors, map errors into SDKs, design bounded retries, and detect regressions after server or client upgrades.

## 1. What Constitutes an API Contract?

An HTTP API contract is not merely checking whether an endpoint returns 200 or 204. For each request, verify all of the following components:

| Component | Questions to Verify |
|---|---|
| Method and path | Does the endpoint accept the expected GET/POST and path? |
| Query parameters | Are `db`, `q`, `precision`, `accept_partial`, and `format` handled properly? |
| Headers | Are `Authorization`, `Content-Type`, `Accept`, and `Content-Encoding` accurate? |
| Request body | Is the line protocol or JSON syntactically valid and properly encoded? |
| Response status | Are success, data errors, permission errors, and transient errors cleanly distinguished? |
| Response body | Does it include the expected error structure and rejected-line details? |
| Side effects | When an error is returned, which data was written or not written? |
| SDK behavior | Does the client return exceptions, callbacks, retries, or results per contract? |
| Version | Does behavior match the deployed InfluxDB and client versions? |

A test that asserts only status codes can miss critical bugs. For example, native v3 writes return 400 while valid lines may still have been persisted. If a test treats every 400 as “nothing was written,” it validates the wrong contract.

### 1.1. Separate Contract Tests from Performance Tests

Contract tests use small payloads, fixed timestamps, and queryable data. Their goal is correctness and compatibility.

Performance tests measure throughput, latency, batch sizes, concurrency, query memory, and backpressure. Never use a large benchmark as a substitute for contract testing; when a benchmark fails, it is very hard to tell whether the root cause is schema, permissions, network, or resource limits.

### 1.2. Pin Versions in Tests

Record at minimum:

- InfluxDB 3 Enterprise version and edition.
- Active storage engine if the test touches engine behavior.
- SDK version and runtime (Python, Go, JavaScript, etc.).
- Endpoint being invoked: v1, v2, or v3.
- Authentication mode.
- Explicit/implicit schema settings and relevant limits.

Do not rely solely on `latest` tags in CI. When upgrading server or SDK, run the contract suite against pinned binary and package versions before updating baselines.

## 2. Map of Endpoints to Test

| Use Case | Endpoint | Appropriate Client | Notes |
|---|---|---|---|
| Write new workloads | `POST /api/v3/write_lp` | InfluxDB 3 clients or HTTP client | Native v3; supports `accept_partial`, `no_sync`, flexible precision |
| Write legacy v2 workloads | `POST /api/v2/write` | InfluxDB v2 clients, Telegraf `outputs.influxdb_v2` | `bucket` parameter carries the target database name |
| Write legacy v1 workloads | `POST /write` | InfluxDB v1 clients, Telegraf `outputs.influxdb` | `db` parameter is the target database |
| Query SQL | `GET/POST /api/v3/query_sql` | HTTP client or v3 SDK | Native v3 query |
| Query native InfluxQL | `GET/POST /api/v3/query_influxql` | HTTP client or v3 SDK | Native v3 query |
| Query v1-compatible InfluxQL | `GET/POST /query` | v1 client or HTTP client | Compatibility API |
| Health | `GET /health` | Probes/monitoring | Checks server liveness |
| Readiness | `GET /ready` | Load balancer/orchestrator | Enterprise; checks whether server can reach object storage |

InfluxDB 3 Enterprise does not support `/api/v2/query` for querying data as InfluxDB 2.x did. InfluxDB v2 client libraries remain compatible for writes via `/api/v2/write`, but that does not make the v2 query API or Flux client queries compatible with InfluxDB 3.

### 2.1. Test the Exact Endpoint Each Workload Uses

- New workloads should use `/api/v3/write_lp`.
- Existing v2 workloads can continue using `/api/v2/write`.
- Existing v1 workloads can use `/write` and `/query` within supported compatibility bounds.
- New queries should use `/api/v3/query_sql` or `/api/v3/query_influxql`.

Do not test an SDK using a different endpoint from the one the SDK actually calls. If the SDK calls `/api/v2/write`, testing `/api/v3/write_lp` alone does not prove the SDK honors the contract.

## 3. Write API Request Contract

### 3.1. Native v3 Write

Endpoint:

```http
POST /api/v3/write_lp?db=telemetry&precision=nanosecond
Authorization: Bearer DATABASE_TOKEN
Content-Type: text/plain
Accept: application/json

temperature,site=plant-a,sensor_id=s-001 value=26.4 1700000000000000000
```

Key parameters:

| Parameter | Meaning |
|---|---|
| `db` | Target database, required |
| `precision` | Timestamp unit: `second`, `millisecond`, `microsecond`, `nanosecond`, or `auto` |
| `accept_partial` | Allows valid lines to be written when a batch contains invalid lines; defaults to `true` |
| `no_sync` | Skips waiting for WAL synchronization; reduces latency at the cost of durability guarantees |

Native v3 write defaults to `precision=auto` when omitted, inferring units from timestamp magnitude. In contract tests, pass precision explicitly so tests do not depend on heuristics; test `auto` separately with timestamps representative of seconds, milliseconds, microseconds, and nanoseconds.

### 3.2. Partial Writes Are the Most Critical Contract Point

With `accept_partial=true` (default):

- Valid lines in the batch are persisted.
- Invalid lines are rejected.
- Server returns `400 Bad Request`.
- Body contains details on rejected lines; details are capped—documentation notes up to 100 failed lines.
- Message typically includes `"partial write of line protocol occurred"`.

With `accept_partial=false`:

- If at least one line is invalid, the entire batch is rejected.
- Zero lines in the batch are persisted.
- Server returns `400 Bad Request`.
- Error message may start with `"parsing failed for write_lp endpoint"`.

Example batch containing two valid lines and one line with a wrong field type:

```text
temperature,site=plant-a value=26.4 1700000000000000101
temperature,site=plant-a value=27.1 1700000000000000102
temperature,site=plant-a value="not-a-number" 1700000000000000103
```

Tests must query the table after the write to verify side effects:

| Setting | HTTP | Two Valid Lines | Bad Line |
|---|---:|---|---|
| `accept_partial=true` | 400 | Persisted and queryable | Not persisted |
| `accept_partial=false` | 400 | Not persisted | Not persisted |

Never assert “status 400 means the batch had no side effects.” Inspect the actual stored data.

### 3.3. Compatibility Write v2 and v1

V2-compatible:

```http
POST /api/v2/write?bucket=telemetry&precision=ns
Authorization: Token DATABASE_TOKEN
Content-Type: text/plain

temperature,site=plant-a value=26.4 1700000000000000000
```

V1-compatible:

```http
POST /write?db=telemetry&precision=ns
Authorization: Basic BASE64_USERNAME_COLON_TOKEN
Content-Type: text/plain

temperature,site=plant-a value=26.4 1700000000000000000
```

These two endpoints do not support partial writes:

- One invalid line rejects the entire batch.
- Zero lines are persisted.
- `accept_partial`, if sent, is ignored.
- Use `/api/v3/write_lp` if the application needs to process valid and invalid lines within the same batch.

On `/api/v2/write`, the `bucket` parameter exists for v2 client compatibility, while its value names the target database. On `/write`, `db` is the target database. In InfluxDB 3, compatibility write endpoints can auto-create a database when writing to a non-existent database; therefore, “missing database” tests must distinguish compatibility writes from queries or native APIs.

### 3.4. Timestamp Precision Is Part of the Contract

| Endpoint | Default Precision | Supported Values |
|---|---|---|
| `/write` v1 | Nanosecond | `s`, `ms`, `u/µ`, `ns`, `m`, `h` |
| `/api/v2/write` | Nanosecond | `s`, `ms`, `us`, `ns` |
| `/api/v3/write_lp` | Auto-detect | `second`, `millisecond`, `microsecond`, `nanosecond`, `auto` |

Timestamps are stored internally at nanosecond resolution. Precision tests should write a point with a fixed timestamp and query back over the exact expected time window. Do not stop at checking HTTP 204; timestamps with the wrong unit can still succeed on write while landing outside the expected time range.

### 3.5. Compression and Request Size

Compatibility write endpoints support `Content-Encoding: gzip` or `identity`. Contract tests should submit the identical batch uncompressed and gzipped, then compare queried data.

Payloads exceeding limits receive `413 Request Entity Too Large` from the server or proxy. Limits may depend on server, gateway, and deployment configuration; do not hard-code a single threshold unless the test environment pins that configuration.

## 4. Write API Response Contract

### 4.1. Status Table for Native v3 Write

| HTTP Status | Meaning | Client Handling |
|---|---|---|
| 204 No Content | Entire batch written and queryable | Confirm success; expect empty response body |
| 400 Bad Request | Invalid line protocol or point; may be a partial write | Parse body, inspect failed lines, check side effects |
| 401 Unauthorized | Missing or invalid authentication | Fix credentials; do not retry the same request |
| 403 Forbidden | Token lacks permission for action | Fix permissions; do not retry with same token |
| 413 Request Entity Too Large | Payload exceeds limit | Split batches or adjust limits |
| 422 Unprocessable Entity | Exceeded schema limits such as database/table/column/tag/field counts | Fix schema or limits; do not retry raw payload |
| 500 Internal Server Error | Unclassified internal error | Log/trace and investigate; retry only under verified policy |
| 503 Service Unavailable | Server temporarily unable to accept writes | Honor `Retry-After`, bounded retry |

`422` differs from `400`: `400` typically indicates malformed syntax or rejected points; `422` indicates schema limits. A batch can be rejected for schema limits even when the line protocol is syntactically valid.

### 4.2. Status Table for Compatibility Writes

| HTTP Status | Meaning |
|---|---|
| 204 | Entire batch written |
| 400 | Entire batch rejected; no partial writes |
| 401 | Missing or invalid authentication |
| 403 | Valid token lacking permission on database/action |
| 404 | Resource missing on resource-checked endpoints/contexts |
| 413 | Payload too large |
| 500 | Internal error |
| 503 | Server temporarily unavailable; `Retry-After` may be present |

Exact codes vary by endpoint and release. Specifically, starting in InfluxDB 3.10, `/api/v2/write` returns 403 when a token is valid yet lacks write permission, instead of 401. Syntax errors in line protocol on `/write` and `/api/v2/write` were also standardized to 400 instead of 500.

### 4.3. Response Bodies Differ Across APIs

Do not write a parser assuming all errors share the exact same JSON shape:

- Native v3 write/query may return an object with `error` and `data`, alongside endpoint-specific error details.
- `/api/v2/write` standardized error responses starting in 3.4.2 with `code` and `message`.
- v1-compatible endpoints return bodies describing the first rejected line and error message.

An SDK or HTTP adapter should normalize readable fields into an internal error object, for example:

```json
{
  "endpoint": "/api/v3/write_lp",
  "status": 400,
  "category": "partial_write",
  "message": "partial write of line protocol occurred",
  "rejected_lines": [
    {
      "line_number": 3,
      "message": "field type conflict"
    }
  ],
  "retry_after_seconds": null
}
```

This is an illustrative internal application schema, not a fixed InfluxDB JSON response. Archive raw responses for troubleshooting and rely only on structures confirmed by the endpoint's documentation.

## 5. Query API Contract

### 5.1. SQL via Native v3 API

`GET` suits simple queries:

```bash
curl --get "http://localhost:8181/api/v3/query_sql" \
  --header "Authorization: Bearer DATABASE_TOKEN" \
  --data-urlencode "db=telemetry" \
  --data-urlencode "q=SELECT time, site, value FROM temperature ORDER BY time DESC LIMIT 10" \
  --data-urlencode "format=json"
```

`POST` suits long requests or parameterized queries:

```http
POST /api/v3/query_sql
Authorization: Bearer DATABASE_TOKEN
Content-Type: application/json
Accept: application/json

{
  "db": "telemetry",
  "q": "SELECT time, value FROM temperature WHERE site = $site AND time >= $start",
  "params": {
    "site": "plant-a",
    "start": "2026-12-01T00:00:00Z"
  }
}
```

Use parameterized queries for user-supplied dynamic values. Never concatenate untrusted inputs directly into SQL strings.

### 5.2. InfluxQL via Native v3 API

`GET/POST /api/v3/query_influxql` executes InfluxQL against the specified database. The default response format is JSON; other API-supported formats can be selected.

### 5.3. InfluxQL via v1 Compatibility API

`GET/POST /query` serves v1 InfluxQL workloads. This API does not turn Flux into a supported query language on InfluxDB 3.

### 5.4. Query Response Formats

HTTP query formats listed in API documentation:

| Format | Accept / Media Type | Main Checks |
|---|---|---|
| JSON | `application/json` | Objects/arrays and data types |
| JSON Lines | `application/jsonl` | Every line is a valid JSON record |
| CSV | `text/csv` | Headers, quoting, and column counts |
| Parquet | `application/vnd.apache.parquet` | File signature, schema, and row count |

Test each format with queries returning data, queries returning zero rows, and queries returning many rows. An empty query result is still a valid success response; never turn “no data” into a transport error.

### 5.5. Query Status Codes

| HTTP Status | Common Meaning |
|---|---|
| 200 | Query succeeded; for streaming responses, must read stream completely |
| 400 | Invalid query or request |
| 401 | Missing/invalid authentication |
| 403 | Insufficient permission to query database |
| 404 | Database does not exist |
| 405 | HTTP method unsupported by endpoint |
| 422 | Syntactically valid request that cannot be processed per contract |
| 429 | Query rejected due to resource exhaustion or concurrency limits under supported versions/conditions |
| 500 | Unclassified server error |

Starting in InfluxDB 3.10, syntax errors in queries return appropriate 4xx codes instead of 5xx. Do not write tests expecting invalid SQL to always return 500.

## 6. Testing Streaming Queries and Mid-Stream Failures

A query may return 200 and stream rows incrementally. If an error occurs after response headers have been sent, the server may terminate the stream early; clients must verify complete stream consumption rather than checking only the initial status code.

Release notes highlight critical changes:

- Prior to 3.12.1, some CSV/JSON/JSON Lines streaming errors occurring before the first row could return 200 and then close the connection.
- Starting in 3.12.1, errors occurring before the first row return proper error statuses and messages.
- Errors occurring after streaming some rows can still terminate responses prematurely.
- Queries exceeding memory limits can map to 429 on Enterprise; exact behavior depends on version, edition, and output format.

Streaming contract tests should:

1. Run a multi-row query, read the stream to EOF, and verify the row count.
2. Validate JSONL line by line and catch truncated final lines.
3. Verify CSV headers and complete records.
4. Intentionally trigger a memory-budget-exceeding query in a resource-limited test environment.
5. Verify errors before the first row and errors mid-stream are distinguished properly.
6. Never treat 200 as sufficient without draining the entire stream.

For JSON/CSV/JSONL, an error after the first row cannot alter the already-sent HTTP status. If the SDK guarantees complete datasets, it must catch transport/truncated-stream errors and never return a partial dataset as complete.

## 7. Authentication Contract

InfluxDB 3 Enterprise supports multiple authentication schemes, though not every scheme applies to every endpoint:

| Scheme | Endpoints | Notes |
|---|---|---|
| `Bearer TOKEN` | All endpoints | Recommended scheme for new clients |
| `Token TOKEN` | v1/v2 compatibility endpoints | Compatible with v2 token headers |
| `Basic base64(user:token)` | v1-compatible `/write` and `/query` | Username ignored; password holds token |
| Query parameter `p=TOKEN` | v1-compatible `/write` and `/query` | Legacy client compatibility; avoid when possible as token leaks in URLs/logs |

Auth contract tests should cover:

- Missing `Authorization` header.
- Wrong scheme or missing token.
- Valid token with write/query permissions.
- Valid token lacking write permission.
- Token scoped to database A requesting database B.
- Expired/revoked tokens if the token system supports those states.

Core expectations:

- `401` indicates authentication is invalid or missing.
- `403` indicates credentials were recognized but lack permission for the action.
- Under-privileged tokens must not be classified as network errors or automatically retried.

Never use admin tokens in every test. Provision database-scoped tokens to prove permission boundaries are enforced.

## 8. Health and Readiness Contract

`GET /health` verifies the server process is running and can return OK. It is not a full readiness check for object storage. On Enterprise, the health endpoint requires authentication by default unless configured otherwise.

`GET /ready` verifies whether the server can reach object storage:

| Result | Meaning |
|---|---|
| `200 OK` | Server is ready to receive traffic per readiness contract |
| `503 Service Unavailable` | Server cannot reach object storage |

Load balancer/orchestrator tests must use the readiness contract when deciding whether to route traffic to a node. A running server process does not imply the node is ready to serve writes and queries.

## 9. Mapping HTTP Errors to SDK Errors

### 9.1. Application-Layer Error Classification

Never collapse every SDK error into a generic “InfluxDB failed” exception. Normalize into actionable categories so business logic can respond appropriately:

| Internal Error Category | Common HTTP / Transport Cause | Action |
|---|---|---|
| `ValidationError` | 400 | Fix line protocol, query, or parameters |
| `AuthenticationError` | 401 | Supply valid credentials |
| `PermissionError` | 403 | Fix token scope/RBAC |
| `ResourceNotFoundError` | 404 | Check database/table/resource |
| `MethodNotAllowedError` | 405 | Fix HTTP method or endpoint |
| `PayloadTooLargeError` | 413 | Split batches or adjust limits |
| `SchemaLimitError` | 422 | Fix schema/limits |
| `ResourceExhaustedError` | 429 | Reduce concurrency, shrink queries, or wait for capacity |
| `ServiceUnavailableError` | 503 | Bounded retry; honor `Retry-After` |
| `GatewayTimeoutError` | 504 from proxy/gateway | Evaluate whether request outcome is ambiguous before retrying |
| `UnexpectedServerError` | 500 or other 5xx | Log and investigate; never retry infinitely |
| `TransportError` | DNS, TLS, timeout, connection reset | Distinguish unsent requests, sent-but-unacknowledged requests, and interrupted response streams |

This table is an application-level taxonomy, not a list of built-in exception classes defined by every InfluxDB SDK.

### 9.2. Do Not Classify Solely by Message Text

Avoid writing logic that searches for fixed substrings in `exception.message`. Error wording can change across releases or endpoints. Prioritize:

1. HTTP status code.
2. Structured error types/codes exposed by the SDK.
3. Endpoint and operation.
4. Parsed error body matching the endpoint's schema.
5. Message text solely for logging and diagnostics.

If an SDK hides the status code, wrap the transport or SDK error in an adapter that preserves status/body; never parse human-readable strings as a stable contract unless the library explicitly guarantees them.

### 9.3. Native v3 Python Client

`influxdb3-python` documentation describes the `InfluxDBError` exception for InfluxDB errors. With default synchronous writes, the client sends requests immediately and does not automatically retry failed requests. Batch writing supports configuring retries, `success_callback`, `error_callback`, and `retry_callback`.

Example synchronous write handling:

```python
from influxdb_client_3 import InfluxDBClient3, InfluxDBError

client = InfluxDBClient3(
    host="http://localhost:8181",
    database="telemetry",
    token="DATABASE_TOKEN",
)

line = "temperature,site=plant-a value=26.4 1700000000000000000"

try:
    client.write(record=line, write_precision="ns")
except InfluxDBError as exc:
    # Log exception and classify using documented SDK/transport details.
    # Do not retry every InfluxDBError indiscriminately.
    print(f"InfluxDB write failed: {exc}")
finally:
    client.close()
```

In batch mode, callbacks receive `InfluxDBError` when a batch fails or needs retry. Contract tests must verify the right callbacks fire with the right payload types and batch data, and never mark success when the server returns non-204.

### 9.4. Native v3 Go Client

`influxdb3-go` uses `net/http` for writes and Flight/gRPC for queries. Both write and query methods return `error`, though query errors originate from Flight/gRPC rather than HTTP query endpoints.

When using the native v3 endpoint with partial writes enabled, the Go client provides `PartialWriteError` to inspect each `LineError`. Example:

```go
var err error
err = client.Write(ctx, []byte(lineProtocol))
if err != nil {
    var partialErr *influxdb3.PartialWriteError
    if errors.As(err, &partialErr) {
        for _, lineErr := range partialErr.LineErrors {
            log.Printf(
                "line %d rejected: %s (%s)",
                lineErr.LineNumber,
                lineErr.ErrorMessage,
                lineErr.OriginalLine,
            )
        }
    } else {
        log.Printf("write failed: %v", err)
    }
}
```

`PartialWriteError` and line-level details require the V3 API endpoint. If the client is using the V2 API endpoint, partial-write options are ignored. In tests, explicitly set `UseV2Api: false` when verifying native v3 partial-write behavior.

### 9.5. InfluxDB v1/v2 Clients

v1/v2 clients can continue writing through compatibility endpoints. However:

- v2 client libraries use `/api/v2/write` for writes.
- v2 `/api/v2/query` is not an InfluxDB 3 query contract.
- v1 query clients can use `/query` with InfluxQL.
- If the app needs SQL/InfluxQL queries over Flight, use the corresponding InfluxDB 3 client.

Do not map a compatibility API's HTTP status to a rigid exception type if the legacy SDK does not guarantee preserving status codes. Contract tests should verify actual SDK behavior and record which endpoint it calls.

## 10. Retries, Backoff, and Safe Idempotency

### 10.1. Do Not Retry Every Error

Errors that generally should not be retried with the same request:

- `400`: invalid data/query or partial write; requires error inspection.
- `401`: invalid or missing credentials.
- `403`: insufficient permissions.
- `404`: resource does not exist.
- `405`: wrong HTTP method.
- `413`: payload too large.
- `422`: schema limit exceeded.

Errors eligible for retry with backoff:

- `503`: server temporarily unavailable; read `Retry-After` if present.
- `429`: resource exhaustion or throttling per contract/version; reduce concurrency and respect `Retry-After` if present.
- `504`: usually gateway timeout; consider whether the server may already have processed the request before retrying.
- Transient connection errors: distinguish failures before sending the request from timeouts after the body was sent.

Never treat every `500` as transient. A `500` may stem from a bug, schema/catalog error, or unrecoverable failure where resending the identical payload fails repeatedly.

### 10.2. Never Retry Partial Writes as Whole Batches

With native v3 `accept_partial=true`, `400` can mean part of the data was already written. Do not retry the entire batch without knowing which lines succeeded.

Procedure:

1. Parse rejected-line details.
2. Log line numbers and error descriptions while omitting credentials.
3. Fix or drop the rejected lines.
4. Resend only the lines that need recovery.
5. Query to confirm the final state afterward.

With `accept_partial=false` or compatibility endpoints, an entire batch is rejected if any line is invalid. Still distinguish data-driven 400s from transport errors where no response was received.

### 10.3. Fixed Timestamps on Retry

A request timing out after transmission may already have been processed by the server even though the client missed the response. On retry, preserve the exact line protocol and explicit timestamp. If timestamps are omitted, the server assigns current time, and retries can create duplicate points.

A point is identified by table, tag set, and timestamp. Repeated writes with the same identity merge field sets. However, if writes with the same identity supply conflicting values for the same field, InfluxDB 3 does not guarantee which overwrite wins. Therefore:

- Treat retries as safe only when payloads and field values are identical.
- Never use retries to update new values onto an existing timestamp.
- Assign a distinct timestamp to each event/state transition.
- When state history matters, prefer append-only writes and query the latest version by time.

Write APIs do not document a universal `Idempotency-Key` header across all endpoints; do not assume the server deduplicates requests via that header.

### 10.4. Bounded Backoff

A common strategy is exponential backoff with jitter:

```text
delay = random(0, min(max_delay, base_delay * 2^attempt))
```

Cap retry attempts, total retry duration, and concurrent requests. When `Retry-After` is present, use it as the minimum wait or follow your infrastructure's semantics. Never let thousands of workers retry in lockstep the instant the server recovers.

## 11. Building a Contract Test Suite

### 11.1. Test Environment

Provision a dedicated test database and a least-privilege token. Use fixed timestamps and unique tag values per test run so prior runs do not pollute results.

Pin server version, SDK version, TLS/auth mode, and schema mode. If tests cover `413`, `422`, `429`, or `503`, configure the test environment to trigger those conditions deterministically; never assume those statuses occur naturally on every machine.

### 11.2. Minimum Test Matrix

| Group | Test Case | Assertion |
|---|---|---|
| Health | `/health` | Server returns success per auth configuration |
| Readiness | `/ready` with reachable object store | `200` |
| Readiness | `/ready` when object store is unreachable | `503` |
| Auth | Missing token | `401` |
| Auth | Read-only token attempting write | `403` |
| Native write | Valid line protocol | `204`, empty body; query finds point |
| Native write | Batch with one bad line, default partial | `400`; valid lines persist |
| Native write | Batch with one bad line, `accept_partial=false` | `400`; zero lines persist |
| v2 write | Batch with one bad line | `400`; entire batch not persisted |
| v1 write | Batch with one bad line | `400`; entire batch not persisted |
| Timestamp | Seconds/milliseconds/microseconds/nanoseconds | Query returns exact expected instants |
| Payload | Exceeds body limit | `413` |
| Schema | Exceeds table/column limits | `422` |
| SQL query | Valid query | `200`, matching schema/rows |
| SQL query | Malformed SQL | `4xx`, not classified as `5xx` |
| Query auth | Token without read permission on database | `403` |
| Query database | Non-existent database | `404` |
| Query format | JSON, JSONL, CSV, Parquet | Valid content type and data |
| Query streaming | Drain stream to EOF | No missing rows or truncated payloads |
| SDK | Python synchronous write error | Exception caught and classified |
| SDK | Python batch write error | Error/retry callbacks invoked properly |
| SDK | Go partial write | `PartialWriteError` contains line details |
| SDK query | Flight/gRPC query error | Flight errors handled separately from HTTP errors |

### 11.3. Test Side Effects, Not Just Status Codes

A test helper should write a batch and query back using the test's unique tag and time range:

```sql
SELECT time, site, value
FROM contract_test
WHERE site = 'contract-run-001'
ORDER BY time;
```

With `accept_partial=true`, assert the persisted row/field count matches the valid lines. With `accept_partial=false` and compatibility endpoints, assert zero points from the batch exist.

### 11.4. Checking Response Bodies and Headers

For `204` write success, the body must be empty. For errors:

- Verify `Content-Type` matches the response contract.
- Parse `error`, `message`, `code`, or line details per endpoint.
- For `503`, inspect `Retry-After` when returned.
- For queries, verify `Content-Type` matches `Accept`/`format`.
- Do not assert exact full message strings if releases may rephrase text.

### 11.5. Version Regression Tests

Maintain at least these regression checks:

| Version Milestone | Behavior to Guard |
|---|---|
| 3.4.2 | `/api/v2/write` standardized error bodies with `code` and `message` |
| 3.10 | Valid token lacking permission on `/api/v2/write` returns `403`; malformed LP on `/write` and `/api/v2/write` returns `400`; malformed queries return `4xx` |
| 3.11.8 | Queries exceeding memory limits map to `429` under conditions documented in release notes; Enterprise reflects corresponding resource exhaustion behavior |
| 3.12.1 | Streaming errors before the first row return error status/message instead of `200` followed by connection close; post-first-row errors still require truncated-response detection |
| 3.12.3 | Use current release as baseline; verify none of the contracts above regressed |

Release notes identify version milestones. When testing across multiple minor releases, do not lock all versions to one static expected response if server behavior intentionally changed.

## 12. Python HTTP Test Example

The example below uses `requests` to test native v3 writes and partial-write side effects. This is an HTTP contract test; it does not replace SDK Flight query tests.

```python
import requests

BASE = "http://localhost:8181"
TOKEN = "DATABASE_TOKEN"
DB = "telemetry"

headers = {
    "Authorization": f"Bearer {TOKEN}",
    "Content-Type": "text/plain",
    "Accept": "application/json",
}

good = "temperature,site=contract-run-001 value=26.4 1700000000000000101"
bad = 'temperature,site=contract-run-001 value="wrong-type" 1700000000000000102'

# Default accept_partial=true: valid line is persisted, bad line is rejected.
response = requests.post(
    f"{BASE}/api/v3/write_lp",
    params={"db": DB, "precision": "nanosecond"},
    headers=headers,
    data=f"{good}\n{bad}\n",
    timeout=10,
)

assert response.status_code == 400
error_body = response.json()
assert "error" in error_body or "message" in error_body

# A separate query must confirm the valid point exists.
query = requests.get(
    f"{BASE}/api/v3/query_sql",
    params={
        "db": DB,
        "q": "SELECT value FROM temperature WHERE site='contract-run-001' AND time=1700000000000000101",
        "format": "json",
    },
    headers={"Authorization": f"Bearer {TOKEN}"},
    timeout=10,
)
assert query.status_code == 200
```

This snippet uses a numeric `value` field. If the database/table already has another field type, create a dedicated test table or pick an unused field name. Never reuse production tags or timestamps.

### 12.1. Testing Atomic Batches on Compatibility Endpoints

```python
response = requests.post(
    f"{BASE}/api/v2/write",
    params={"bucket": DB, "precision": "ns"},
    headers={
        "Authorization": f"Token {TOKEN}",
        "Content-Type": "text/plain",
    },
    data=f"{good}\n{bad}\n",
    timeout=10,
)

assert response.status_code == 400

# Query the test timestamp range and assert neither point was written.
```

The absence-verification query must be implemented as an explicit separate query. Do not rely on HTTP 400 alone as proof of atomicity.

## 13. SDK Verification Examples

### 13.1. Python Client: Synchronous and Batch Mode

In `influxdb3-python`, synchronous writing is the default and does not automatically retry failed requests. Batch mode allows configuring retries and callbacks:

```python
from influxdb_client_3 import (
    InfluxDBClient3,
    InfluxDBError,
    WriteOptions,
    write_client_options,
)

def on_success(config, data):
    print("batch written")

def on_error(config, data, exception: InfluxDBError):
    print(f"batch failed: {exception}")

def on_retry(config, data, exception: InfluxDBError):
    print(f"batch retry: {exception}")

options = WriteOptions(
    batch_size=100,
    flush_interval=1000,
    max_retries=3,
)

client_options = write_client_options(
    write_options=options,
    success_callback=on_success,
    error_callback=on_error,
    retry_callback=on_retry,
)

with InfluxDBClient3(
    host="http://localhost:8181",
    database="telemetry",
    token="DATABASE_TOKEN",
    write_client_options=client_options,
) as client:
    client.write(record="temperature,site=plant-a value=26.4 1700000000000000000")
```

Contract tests should trigger success, permanent error, and retryable error cases. Do not check merely that a callback ran; verify the exact callback and batch payload received.

### 13.2. Go Client: Distinguishing Partial Writes

The Go v3 client provides `PartialWriteError` when calling the V3 API endpoint. Explicitly set `UseV2Api: false` when testing partial writes:

```go
client, err := influxdb3.New(influxdb3.ClientConfig{
    Host:     "http://localhost:8181",
    Token:    "DATABASE_TOKEN",
    Database: "telemetry",
    WriteOptions: &influxdb3.WriteOptions{
        UseV2Api: false,
        AcceptPartial: true,
    },
})
if err != nil {
    return err
}
defer client.Close()

err = client.Write(ctx, []byte(lineProtocol))
if err != nil {
    var partialErr *influxdb3.PartialWriteError
    if errors.As(err, &partialErr) {
        for _, lineErr := range partialErr.LineErrors {
            log.Printf(
                "line %d rejected: %s",
                lineErr.LineNumber,
                lineErr.ErrorMessage,
            )
        }
    } else {
        log.Printf("non-partial write error: %v", err)
    }
}
```

`PartialWriteError` and line-level details require the V3 API endpoint. If the client uses the V2 API endpoint, partial-write options are ignored. Explicitly set `UseV2Api: false` in tests targeting native v3 partial-write behavior.

The Go v3 client uses Flight/gRPC for queries. If testing HTTP `/api/v3/query_sql`, issue direct HTTP requests in a dedicated test suite. If testing `client.Query`, verify Flight errors, iterators, and full result consumption.

## 14. Testing SDK Queries and Flight/gRPC

The InfluxDB 3 Python client uses HTTP for writes and Flight/gRPC for queries. The Go v3 client likewise uses `net/http` for writes and Flight for queries. Consequently:

- HTTP write contract tests verify write API requests/responses.
- HTTP query contract tests verify `/api/v3/query_sql`, `/api/v3/query_influxql`, or `/query`.
- SDK query tests verify Flight authentication, query execution, Arrow schemas, iterators/streams, and cancellation.

Never infer that Flight queries work simply because HTTP queries pass. Conversely, passing Flight queries does not prove reverse proxies or HTTP query endpoints are properly configured.

SDK query tests should check:

1. Successful queries return accurate schemas.
2. Zero rows return an empty result without spurious errors.
3. Malformed SQL/InfluxQL maps to a query error.
4. Tokens lacking read permission are handled properly.
5. Query timeouts/cancellations do not leave iterators treated as complete datasets.
6. Resource exhaustion errors are distinguished from syntax errors.
7. Iterators/streams are drained completely before marking queries done.

## 15. Test Observability and Diagnostics

When a contract test fails, log enough context to pinpoint the bug without exposing tokens:

- Test case ID and internal correlation ID.
- Server version, SDK version, and endpoint.
- HTTP method, path, and query parameters with credentials stripped.
- Status code, key response headers, and redacted error body.
- Request payload hash or fixture ID; avoid dumping large sensitive payloads.
- Batch line count, timestamp range, and precision.
- Retry attempts, backoff durations, and final outcome.
- Query format, received row count, and stream/iterator state.

For `503`, record `Retry-After`. For `429`, record the exhausted resource type if detailed in the response. For partial writes, store rejected line numbers and reasons so failures can be reproduced without storing tokens or full payloads.

## 16. Common Pitfalls in Contract Tests

| Symptom | Root Cause | Fix |
|---|---|---|
| Test assumes `400` means zero points written | Forgot default partial writes on `/api/v3/write_lp` | Query back data; set `accept_partial=false` for atomic batches |
| v2 write test expects partial write | `/api/v2/write` does not support partial writes | Assert the entire batch was rejected |
| SDK throws error while HTTP test passes | SDK targets a different endpoint or uses Flight instead of HTTP | Log actual transport and endpoint used |
| `/api/v2/query` returns error | v2 query API is not an InfluxDB 3 query contract | Use v3 SQL/InfluxQL APIs or v1 `/query` |
| Under-privileged token retried endlessly | Grouped `401` and `403` as transient errors | Separate authentication from authorization |
| v2 write parse error returned 500 in old test | Test baseline predates 3.10 change | Update expected contract to match version |
| Query returns 200 but misses rows | Stream terminated early after starting | Verify EOF, parse final record, and handle post-start stream errors |
| Query memory error expected 500 | Newer releases map resource exhaustion to `429` | Pin version and update status mappings |
| Retries create extra unexpected points | Requests omit explicit timestamps | Send fixed timestamps and identical payloads |
| Retries make old/new values indeterminate | Writing different field values under the same time/tag identity | Use append-only timestamps; do not rely on overwrites |
| SDK omits rejected-line details | Using V2 API endpoint or compatibility client | Use V3 endpoint and an SDK supporting partial-write details |
| `413` test flaky across environments | Different body-size limits on proxies/servers | Pin config and test controlled threshold-crossing payloads |

## 17. Practice Exercises

### Exercise A — Distinguishing Three Write Endpoints

Send a batch containing two valid lines and one field-type-error line to `/api/v3/write_lp`, `/api/v2/write`, and `/write`. State the expected status and side effects.

**Answer:** Native v3 returns `400` by default while persisting valid lines; with `accept_partial=false`, zero lines persist. Both compatibility endpoints return `400` and reject the entire batch.

### Exercise B — Under-Privileged Token

A valid token has read permission but lacks write permission to the database. The client calls `/api/v2/write` on a 3.10+ server. How should the response be classified?

**Answer:** `403 Forbidden` is an authorization error, not a transient network error. Fix token scope/permissions; do not retry the request with the same token.

### Exercise C — Query Streaming

An SQL query returns `200`, the client reads 500 rows, and then the connection closes before completion. Can the query be marked successful?

**Answer:** No. Check whether the stream/iterator ended cleanly, validate the final record, and catch mid-stream errors. Never return a truncated result as a complete dataset.

### Exercise D — SDK Query Path

Python `InfluxDBClient3.query()` succeeds while `/api/v3/query_sql` returns `404` from a proxy. What explains this difference?

**Answer:** The Python v3 client uses Flight/gRPC for queries and does not necessarily call the HTTP query endpoint. Test the Flight path separately, and test reverse proxies and HTTP endpoints with dedicated HTTP contract tests.

### Exercise E — Retry After Timeout

A write request times out after sending the body. The application generates a new timestamp on retry. What is the risk?

**Answer:** If the server already processed the first request, retrying with a new timestamp creates a second distinct point instead of preserving identity. Keep explicit timestamps and payloads unchanged; never use retries to write new values to the same point identity.

## 18. Release Contract Checklist

- [ ] Pinned InfluxDB Enterprise version, SDK version, and runtime.
- [ ] Documented the actual endpoint and method used by each client.
- [ ] Tested native v3, v2 compatibility, and v1 compatibility under their respective contracts.
- [ ] Verified `Content-Type`, `Accept`, `Authorization`, and `precision`.
- [ ] Tested `204` success responses with empty bodies.
- [ ] Tested default partial writes and `accept_partial=false`.
- [ ] Verified write side effects via post-write queries.
- [ ] Tested atomic batch behavior on `/api/v2/write` and `/write`.
- [ ] Tested `401`, `403`, `404`, `405`, `413`, `422` per permissions and configs.
- [ ] Tested `503` and `Retry-After`.
- [ ] Tested SQL/InfluxQL queries, response formats, and empty results.
- [ ] Tested streaming EOF and truncated-response detection.
- [ ] Tested Flight/gRPC queries separately from HTTP queries.
- [ ] Verified SDK exceptions, callbacks, and `PartialWriteError`.
- [ ] Separated permanent errors from transient errors.
- [ ] Bounded retries, backoff, and concurrency.
- [ ] Preserved explicit timestamps and immutable payloads on retry.
- [ ] Executed regression suites covering milestones 3.10, 3.11.8, 3.12.1, and the deployed release.
- [ ] Redacted tokens and sensitive data from logs.

## 19. Official References

1. [InfluxDB 3 Enterprise — HTTP API](https://docs.influxdata.com/influxdb3/enterprise/api/) — endpoint catalog, request, and response schemas.
2. [InfluxDB 3 Enterprise — Write data API](https://docs.influxdata.com/influxdb3/enterprise/api/write-data/) — native v3/v2/v1 write endpoints, precision, partial writes, and response statuses.
3. [InfluxDB 3 Enterprise — Query data API](https://docs.influxdata.com/influxdb3/enterprise/api/query-data/) — SQL/InfluxQL HTTP endpoints, formats, and query statuses.
4. [InfluxDB 3 Enterprise — Troubleshoot write errors](https://docs.influxdata.com/influxdb3/enterprise/write-data/troubleshoot/) — write responses, rejected lines, and `Retry-After`.
5. [InfluxDB 3 Enterprise — Authentication](https://docs.influxdata.com/influxdb3/enterprise/api/authentication/) — Bearer, Token, Basic, and v1 compatibility authentication.
6. [InfluxDB 3 Enterprise — Release notes](https://docs.influxdata.com/influxdb3/enterprise/release-notes/) — API and error changes per version, including 3.10 and 3.12.1.
7. [InfluxDB 3 Enterprise — Python client library](https://docs.influxdata.com/influxdb3/enterprise/reference/client-libraries/v3/python/) — `InfluxDBError`, synchronous/batch writes, callbacks, and Flight queries.
8. [InfluxDB 3 Enterprise — Go client library](https://docs.influxdata.com/influxdb3/enterprise/reference/client-libraries/v3/go/) — HTTP writes, Flight queries, and `PartialWriteError`.
9. [InfluxDB 3 Enterprise — Line protocol reference](https://docs.influxdata.com/influxdb3/enterprise/reference/line-protocol/) — duplicate points, primary identity, and overwrite limits.
10. [InfluxDB 3 Enterprise — Query with SQL parameters](https://docs.influxdata.com/influxdb3/enterprise/query-data/sql/parameterized-queries/) — parameterized SQL over HTTP API.

**Key Takeaway:** Contract tests must check status codes, response bodies, transports, and side effects together. Native v3 writes use partial-write semantics; v1/v2 compatibility writes are atomic per batch. `401`/`403` indicate auth/permission failures, `400`/`413`/`422` require fixing requests or schemas, while `429`/`503` call for resource management and bounded retries. In v3 SDKs, writes typically use HTTP while queries may use Flight/gRPC; always test the exact transport your application uses and pin behaviors to the exact InfluxDB version.
