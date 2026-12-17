# HTTP Status Codes, Error Payloads, and Retry Policies

> **Chapter:** HTTP API  
> **Scope:** Reading HTTP statuses, headers, and response bodies when writing/reading data via the InfluxDB HTTP API; distinguishing endpoint behaviors across InfluxDB 1.x, 2.x OSS, Cloud TSM, and 3 Core; designing bounded retries, and handling partial writes, timeouts, and transient errors.

## 1. Learning Objectives

A metrics pipeline can send thousands of points per request. When a client receives 400, 413, 422, 429, or a timeout, the wrong action can duplicate data, grow backlogs, or mask schema errors. The HTTP code is only the starting point for diagnosis; deciding whether to retry requires reading **product, endpoint, status, response body, and headers**.

After this lesson, learners can:

1. Read the status line, `Content-Type`, `Retry-After`, and error body.
2. Distinguish request, authentication, resource, schema, payload-size, quota, and transient server errors.
3. Compare `/write` v1, `/api/v2/write`, and `/api/v3/write_lp`.
4. Identify whether a batch was fully rejected or partially written.
5. Design exponential backoff with jitter, honor `Retry-After`, and cap retries.
6. Handle timeouts/connection resets without creating duplicate events from regenerated timestamps.

## 2. What Are the Parts of an HTTP Response?

Example request writing line protocol to InfluxDB 2:

~~~bash
curl --include --request POST \
  'http://localhost:8086/api/v2/write?org=plant_lab&bucket=sensor_lab&precision=ns' \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header 'Content-Type: text/plain; charset=utf-8' \
  --header 'Accept: application/json' \
  --data-binary 'factory_sensor,site=hcm,device=s17 temperature_c=28.6 1735689600000000000'
~~~

A successful response typically looks like:

~~~http
HTTP/1.1 204 No Content
Date: Tue, 01 Dec 2026 10:00:00 GMT
~~~

An error response can contain status, headers, and body:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json

{
  "code": "invalid",
  "message": "unable to parse line protocol"
}
~~~

| Component | Question | How to Use |
|---|---|---|
| Status line | Did the request succeed or fail at the HTTP layer? | Select handling branch per endpoint |
| Response headers | What does the server ask the client to do next? | Read `Retry-After`, `Content-Type`, request/cluster ID |
| Response body | Which line or resource had a problem? | Parse per returned JSON/CSV/text/HTML |
| Response timing | Did the server respond slowly or quickly? | Compare against timeouts, latency, and queues |
| Request context | Which request, database/bucket, and batch? | Attach batch ID, environment, endpoint, and time range to logs |

**Do not assume every error response is JSON.** InfluxDB Cloud TSM can return `text/html` for certain quota errors; reverse proxies can return HTML/plain text when a request is blocked before reaching InfluxDB. Read `Content-Type` before parsing the body.

### 2.1. Headers and Parameters of a Write Request

| Header / Parameter | Role | Misconfiguration Commonly Causes |
|---|---|---|
| Authorization | Token or credential | 401/403 |
| Content-Type: text/plain; charset=utf-8 | Declares line protocol in body | 400, 415, or parser error |
| Content-Encoding: gzip | Indicates gzip-compressed body | Body cannot be decompressed if header mismatches |
| Accept: application/json | Requests error body format | Body may not match client expectation if service/proxy chooses otherwise |
| precision | Timestamp unit | Points may land at wrong timestamps if unit mismatches |
| db, bucket, org, rp | Selects write target per API/version | 404 or writing to wrong target |

With `curl`, use `--data-binary` to preserve newlines in line protocol batches. Do not send a line protocol body with `Content-Type: application/json` simply because error responses are JSON.

## 3. Endpoint and Status Map by Generation

| Product / Endpoint | Data Target | Typical Success | Key Differences to Remember |
|---|---|---|---|
| InfluxDB 1.x OSS `POST /write` | `db` + optional `rp` | 204 | Precision defaults to nanoseconds; error body usually has `error`; 400 can describe partial write |
| InfluxDB 2.x OSS `POST /api/v2/write` | `org` + `bucket` | 204 | Synchronous write; 400 malformed differs from 422 semantic rejection |
| InfluxDB Cloud (TSM) `POST /api/v2/write` | Bucket tied to token/org | 2xx, usually 204 | Request is queued and processed asynchronously; has 429 quotas |
| InfluxDB 3 Core `POST /api/v3/write_lp` | `db` | 204 | 400 can be a partial write; `accept_partial` controls all-or-nothing |
| InfluxDB 3 Core `POST /api/v2/write` | Database via compatibility `bucket` param | 204 | Compatibility endpoint; invalid batches are rejected entirely |
| InfluxDB 3 Core `POST /write` | Database via v1 compatibility API | 204 | Behavior and body follow compatibility API; verify running release |

Do not swap endpoints just to see which one stops erroring. Each endpoint has its own contract for authentication, resource naming, precision, partial writes, and response bodies.

### 3.1. InfluxDB 1.x — `/write`

~~~bash
curl --include --request POST \
  'http://localhost:8086/write?db=plant&rp=autogen&precision=ns' \
  --header 'Content-Type: text/plain; charset=utf-8' \
  --data-binary 'factory_sensor,site=hcm,device=s17 temperature_c=28.6 1735689600000000000'
~~~

| Status | Meaning in v1 `/write` | Initial Action |
|---|---|---|
| 204 | Write succeeded | Mark request successful |
| 400 | Line protocol syntax error or field type conflict | Read `error`; check partial write and dropped point count |
| 401 | Unauthenticated when auth is enabled | Check user/password or auth config |
| 404 | Database does not exist | Fix `db`/target |
| 413 | Request entity too large | Reduce batch size |
| 500 | Server error; e.g., retention policy does not exist | Check `rp`, logs, and server status |

Error bodies may look like:

~~~json
{"error":"partial write: invalid field type dropped=1"}
~~~

With v1, **do not assume every 400 means nothing in the batch was written**. The error message may report a partial write and how many points were dropped; other valid points may already be stored. Keep the original body and reconcile according to the exact details.

### 3.2. InfluxDB 2.x OSS — `/api/v2/write`

~~~bash
curl --include --request POST \
  'http://localhost:8086/api/v2/write?org=plant_lab&bucket=sensor_lab&precision=ns' \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header 'Content-Type: text/plain; charset=utf-8' \
  --header 'Accept: application/json' \
  --data-binary 'factory_sensor,site=hcm,device=s17 temperature_c=28.6 1735689600000000000'
~~~

InfluxDB OSS v2 processes writes synchronously. A `204` response confirms the batch was written per the API.

| Status | Meaning in OSS v2 Write | Action |
|---|---|---|
| 204 | All request data written | Success |
| 400 | Malformed request/line protocol; entire batch rejected | Fix syntax or parameters; do not retry original payload |
| 401 | Invalid header/token or token lacks bucket write permission | Check token and permissions |
| 404 | Organization or bucket does not exist | Verify `org`/`bucket`/ID |
| 413 | Payload exceeds body read limit | Split into smaller batches |
| 422 | Syntactically valid request, but points rejected for semantic errors; other points may have ingested | Read message, rejected points, and reconcile partial write |
| 500 | Unexpected server error | Investigate; bounded retry if confirmed transient |
| 503 | Server temporarily unable to accept writes; includes `Retry-After` | Wait per header then retry with limits |

An example 422 body may describe a schema conflict or retention policy violation:

~~~json
{
  "code": "unprocessable entity",
  "message": "partial write: rejected points due to field type conflict"
}
~~~

422 is not equivalent to a 400 malformed error: a 422 response can accompany already-accepted points. Do not resend the entire batch without first determining which subset was written.

### 3.3. InfluxDB Cloud (TSM) — v2 Endpoint and Quotas

Cloud TSM uses `/api/v2/write`, yet writes are validated and then queued for asynchronous processing. `2xx` means the request was queued successfully; points may not be immediately queryable.

- 204 does not prove points appear in queries at the instant of response.
- 400 can report invalid line protocol or bucket schema conflicts.
- 429 Too Many Requests can stem from plan write/query/delete quotas.
- If a rate limit resets automatically, the response may include `Retry-After`.
- Some quotas do not auto-reset, such as cardinality limits; in those cases `Retry-After` may be absent.
- 503 indicates temporary service unavailability; read `Retry-After` before retrying.

When Cloud TSM returns 429, do not increase concurrent requests. Lower concurrency/throughput, wait out the quota reset window if a header is present, and review plan limits. Quota errors cannot be solved by aggressive retries.

### 3.4. InfluxDB 3 Core — Native `/api/v3/write_lp`

| Status | Meaning |
|---|---|
| 204 | Entire batch ingested |
| 400 | Some or all lines rejected; defaults to `accept_partial=true` so valid lines may have been written |
| 401 | Missing/invalid Authorization or unauthorized token |
| 403 | Access denied |
| 404 | Target database or resource does not exist |
| 413 | Request entity too large |
| 422 | Exceeded schema limits such as number of databases, tables, columns, tag columns, or fields |
| 500 | Internal server error |
| 503 | Server temporarily not accepting writes; `Retry-After` indicates when to retry |

Example 400 body when `accept_partial=true`:

~~~json
{
  "error": "partial write of line protocol occurred",
  "data": [
    {
      "original_line": "factory_sensor,site=hcm temperature_c=\"hot\"",
      "line_number": 2,
      "error_message": "invalid column type"
    }
  ]
}
~~~

`data` lists rejected lines (up to 100 points in current troubleshooting responses). If you want the whole batch rejected whenever any line fails, send `accept_partial=false`. Then 400 means the entire batch was rejected and zero points were written.

**Do not confuse with v2 compatibility `/api/v2/write` on Core:** the v2 compatibility endpoint rejects the entire batch if any line is invalid; the `accept_partial` parameter is ignored. The partial-write behavior above applies to native `/api/v3/write_lp`.

### 3.5. 429 on InfluxDB 3 Core by Version

Starting in **InfluxDB 3 Core 3.12+**, a WAL buffered writes limit is enforced. When the buffer hits the threshold, write requests can receive:

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/json

{"error":"wal buffer is full; writes are temporarily rejected, retry shortly"}
~~~

This is WAL backpressure, not a token or line protocol error. Wait for a flush to free buffer space and retry after a short interval; also monitor backlog, WAL flushes, and ingest rate. Releases prior to 3.12 may not enforce this limit the same way, so always record server version during analysis.

## 4. HTTP Status Classification Table

This table is a general guide. **The specific endpoint contract in section 3 always takes precedence** where differences exist.

| Status | Interpretation | Retry Original Request? | Action Needed |
|---|---|---|---|
| 2xx | Request succeeded per contract | No | Record success; for queries, still inspect body |
| 3xx | Redirect | Not automatically in all cases | Verify base URL, HTTPS, and target host; avoid forwarding credentials to another host |
| 400 | Invalid request/body/line protocol | No | Read body, fix payload/params; determine partial write |
| 401 | Missing or invalid authentication | No | Check token/password/header and expiry |
| 403 | Authenticated yet unauthorized | No | Check role/scope/ACL/policy |
| 404 | Wrong route or non-existent resource | No | Check endpoint/version/database/bucket/org |
| 405 | Wrong HTTP method used | No | Use proper GET/POST per API |
| 413 | Body exceeds limit | Do not resend same size | Split batch; check proxy and server limits |
| 415 | Unsupported Content-Type/encoding | No | Use `text/plain`, charset, or encoding supported by the API |
| 422 | Valid syntax, but data rejected | Do not blindly resend whole batch | Read rejected points; fix schema/retention/limits |
| 429 | Quota or buffer/rate limit | Yes, after waiting | Honor `Retry-After`, reduce rate/concurrency |
| 500 | Internal error | Bounded retry only | Check logs and root cause; avoid infinite loops |
| 502/504 | Gateway/proxy did not receive timely response | Outcome may be unknown | Reconcile before retrying; inspect proxy/network |
| 503 | Server temporarily unavailable | Yes, per policy | Read `Retry-After`; keep batch and backoff |
| Timeout/connection reset | No response received | Unknown state | Do not assume unwritten; use stable timestamps/event IDs and reconcile |

## 5. Reading Response Bodies per API

### 5.1. InfluxDB 1.x — `error` Field

v1 error responses typically look like:

~~~json
{
  "error": "database not found: plant"
}
~~~

Some write errors carry a partial write prefix along with the count of dropped points. Preserve the full message because it typically identifies:

- Non-existent database/retention policy.
- Unparseable line protocol.
- Field type conflict.
- Invalid timestamp.
- Some points dropped.

### 5.2. InfluxDB 2.x — `code`, `message`, `op`, `err`, `line`

v2 error bodies can contain:

~~~json
{
  "code": "invalid",
  "message": "unable to parse line protocol",
  "op": "http",
  "err": "parsing failed",
  "line": 3
}
~~~

| Field | Meaning |
|---|---|
| `code` | Machine-readable error code |
| `message` | Human-readable explanation, may include partial-write details |
| `op` | Logical operation where the error occurred |
| `err` | More detailed error string |
| `line` | First line containing malformed data, when returned |

Not every response includes all fields. Code must check field existence before reading.

### 5.3. InfluxDB 3 Core — `error` and `data`

Native v3 writes can return:

~~~json
{
  "error": "partial write of line protocol occurred",
  "data": [
    {
      "original_line": "factory_sensor,site=hcm temperature_c=\"hot\"",
      "line_number": 2,
      "error_message": "invalid column type"
    }
  ]
}
~~~

Log sanitized `line_number`, `original_line`, and `error_message`. In production logs, consider masking sensitive values inside line protocol; never dump entire payloads if fields hold personal data or secrets.

### 5.4. Bodies Can Be HTML or CSV

Some Cloud quota errors or proxy errors do not return JSON. Clients should:

1. Read `Content-Type`.
2. If JSON, parse according to the matching schema.
3. If text/HTML, store a size-bounded snippet with sensitive info stripped.
4. If the body is empty (e.g., 204), do not invoke a JSON parser.

Never discard the response body just because the status already indicates failure. The body is often the only place identifying which line or quota was violated.

## 6. HTTP 200 Does Not Always Mean a Query Succeeded

Query endpoints also require reading the body:

- **InfluxDB 1.x `/query`:** HTTP 200 can contain `results[]` where an element has `error`, such as `database not found`. Check every `results[i].error`, especially when sending multiple statements.
- **InfluxDB 2.x `/api/v2/query`:** HTTP 200 can return CSV or a body with an `errors` array; inspect errors before treating the query as successful.
- **InfluxDB 3 Core query APIs:** usually return 200 and `results` on success; request, permission, database, or method errors may return 400, 401, 403, 404, 405, or 422 depending on the endpoint.

Example v1 response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "results": [
    {
      "error": "database not found: plant"
    }
  ]
}
~~~

If a client only checks `status_code == 200`, the application may report query success even though the database does not exist. For query APIs, always inspect both status and body error envelopes.

## 7. Distinguishing Data Errors from Retryable Errors

### 7.1. Errors That Should Not Be Retried As-Is

| Scenario | Why Not Retry Original Payload? | How to Fix |
|---|---|---|
| Line protocol syntax error | Same payload will keep failing the parser | Fix commas, spaces, escaping, and field set |
| Wrong timestamp precision | Request may succeed yet land at the wrong time | Specify precision matching the timestamps |
| Field type conflict | Field already has a different type | Normalize types at producer or adjust field key/schema intentionally |
| Retention violation | Point falls outside retained window | Decide if historical backfill is needed and target policy matches |
| Missing database/bucket | Retries do not auto-create resources across APIs | Create the right resource via admin procedures |
| Expired/unauthorized token | Server will keep rejecting | Fix credential/scope via admin procedures |
| Oversized body | Same size will keep getting rejected | Split batches or compress if endpoint supports it |
| Schema limit | Resource limit reached | Review schema/table/column limits and data design |

### 7.2. Errors That Can Be Retried Under Control

| Scenario | Retry Conditions |
|---|---|
| 429 | Wait `Retry-After` or backoff; lower concurrency/rate |
| 503 | Wait `Retry-After`; keep original batch and retry within budget |
| 500 | Bounded retry only if logs/monitoring indicate a transient fault |
| 502/504 from proxy | Check connectivity and request state; treat as uncertain outcome |
| Timeout/connection reset | Assume the request may have reached the server; use stable timestamps/event identity and reconcile |
| DNS/connect failure | Retry after checking network, capping attempts and duration |

**Do not turn every 5xx into infinite retries.** A 500 can indicate a misconfiguration or recurring bug; enforce a retry budget and alert on it.

## 8. Exponential Backoff and Jitter

When the server asks clients to retry, all clients must not resend at the exact same instant. If 1,000 agents all retry after exactly 5 seconds, the server can suffer a fresh write spike.

A common policy:

\[
d_n = \min(d_{\max}, d_0 \times 2^n)
\]

Then add **full jitter**:

\[
\text{sleep}_n \sim U(0,d_n)
\]

Where:

- `d0`: initial delay, e.g., 500 ms.
- `n`: number of retries already attempted.
- `dmax`: cap, e.g., 30 seconds.
- `U(0,dn)`: uniformly random wait interval between 0 and `dn`.

When `Retry-After` is present, never retry before the server-requested time. You can add small jitter afterward:

\[
\text{sleep} = \text{RetryAfter} + U(0,j)
\]

### 8.1. `Retry-After` Has Two Formats

The HTTP `Retry-After` header can be:

~~~http
Retry-After: 5
~~~

Meaning wait at least 5 seconds, or an HTTP-date:

~~~http
Retry-After: Tue, 01 Dec 2026 10:05:00 GMT
~~~

Clients should parse both forms. If the header is malformed, fall back to bounded backoff and record the invalid header in telemetry.

### 8.2. Retry Budget

Configure together:

- Maximum retry count.
- Maximum total retry duration for a batch.
- Maximum delay between attempts.
- Cap on simultaneously retrying batches.
- Backlog/queue quota and where batches go once budget is exhausted.

When the budget is exhausted, move the batch to a **dead-letter queue (DLQ)** or durable outbox for controlled investigation/replay. Never silently drop batches and never let retry loops grow memory indefinitely.

## 9. Handling Partial Writes Before Retrying

This is the easiest place to cause duplicates.

| Endpoint | Case | Might Have Partially Written? |
|---|---|---|
| v1 `/write` | 400 body contains `partial write`/`dropped=N` | Possible |
| v2 OSS `/api/v2/write` | 400 malformed line | No; entire batch rejected |
| v2 OSS `/api/v2/write` | 422 semantic rejection | Yes; valid points may have been written |
| Cloud TSM `/api/v2/write` | 400 schema conflict/partial details | Possible; read body and rejected-points details |
| v3 Core `/api/v3/write_lp` | 400, default `accept_partial=true` | Yes; valid lines written |
| v3 Core `/api/v3/write_lp` | 400 with `accept_partial=false` | No; entire batch rejected |
| v3 Core `/api/v2/write` compatibility | 400 | No; entire batch rejected |

### 9.1. Workflow Upon Receiving a Partial Write

1. Save the response body and batch ID.
2. Read the rejected lines/points and failure reasons.
3. Separate the accepted subset from the rejected subset.
4. Fix the payload for the rejected lines.
5. Resend only the fixed lines, if they can be accurately isolated.
6. If the accepted subset cannot be isolated reliably, reconcile by timestamp/tag/event ID before replaying.
7. Record accepted/rejected/replayed counts to detect duplicates.

For example, a v3 batch has 3 lines, and line 2 has the wrong field type. With `accept_partial=true`, lines 1 and 3 may already be stored; retrying all three lines after fixing line 2 will resend the lines that already succeeded.

### 9.2. Choosing All-or-Nothing When Business Logic Requires It

When a batch is a single logical unit and partial acceptance is unacceptable:

- v3 native `/api/v3/write_lp`: set `accept_partial=false`.
- v3 compatibility `/api/v2/write`: invalid batches are rejected in full.
- v2 OSS: 400 malformed rejects in full; 422 can still be a partial semantic rejection, so read the body.

Endpoint all-or-nothing only applies to that single request; it does not create a transaction spanning multiple HTTP requests or multiple systems.

## 10. Timeouts, Retries, and Duplicate-Write Risks

Scenario:

1. Client sends a batch.
2. Server receives it and may have written the data.
3. Response is lost or the proxy times out.
4. Client only observes timeout/504.

You cannot conclude the request was never processed. This is an **ambiguous outcome**.

### 10.1. Rules to Reduce Duplicates

- Generate timestamps at the event/source once and preserve them across retries; never call `now()` again for the same event.
- Keep the exact measurement, tag set, and timestamp for the same point during replay.
- Maintain an event ID/sequence in upstream systems or reconcilable metadata.
- Log batch ID, line count, time range, tag scope, and target database/bucket.
- When business exactly-once semantics are required, use a durable source queue/outbox, offsets, or application-level ledger; do not rely solely on the HTTP write endpoint.

InfluxDB identifies points by measurement, tag set, and timestamp, yet that does not equate to pipeline-wide exactly-once transactions. Two producers writing the same point or retrying with differing field values can trigger unintended merge/overwrite semantics.

### 10.2. When to Query Back Before Retrying?

For a critical batch that timed out:

1. If a filterable event ID/tag exists, query a narrow window around the event timestamp.
2. Compare observed points against the source batch.
3. Replay only the missing subset when determinable with certainty.
4. If no reconciliation key exists, hold the batch in a queue and require reconciliation rather than generating fresh timestamps.

Do not query back every single point for high-throughput metrics; use batch/time-window reconciliation or sample verification to avoid excessive query load.

## 11. Client Example Classifying Errors and Computing Retry Delay

The Python example below illustrates the **wait policy**. The HTTP sending layer must connect to your application client and keep the exact payload/batch ID unchanged across attempts.

~~~python
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import random

RETRYABLE_STATUSES = {408, 429, 500, 502, 503, 504}

def retry_after_seconds(value):
    """Parse Retry-After as delta-seconds or HTTP-date."""
    if not value:
        return None
    try:
        return max(0.0, float(value))
    except ValueError:
        pass
    try:
        retry_at = parsedate_to_datetime(value)
        if retry_at.tzinfo is None:
            retry_at = retry_at.replace(tzinfo=timezone.utc)
        now = datetime.now(timezone.utc)
        return max(0.0, (retry_at - now).total_seconds())
    except (TypeError, ValueError, OverflowError):
        return None

def classify_write_response(status, headers, body):
    if 200 <= status < 300:
        return "SUCCESS"
    if status in {400, 422}:
        # Inspect body for partial write and rejected lines.
        return "FIX_PAYLOAD_OR_RECONCILE"
    if status in {401, 403}:
        return "FIX_CREDENTIALS_OR_PERMISSIONS"
    if status in {404, 405, 415}:
        return "FIX_ENDPOINT_OR_RESOURCE"
    if status == 413:
        return "SPLIT_BATCH"
    if status in RETRYABLE_STATUSES:
        return "RETRY_WITH_BACKOFF"
    return "STOP_AND_INVESTIGATE"

def retry_delay(attempt, headers, base=0.5, cap=30.0):
    retry_after = retry_after_seconds(headers.get("Retry-After"))
    if retry_after is not None:
        # Never retry before the server-requested time.
        return retry_after + random.uniform(0.0, 0.5)
    ceiling = min(cap, base * (2 ** attempt))
    return random.uniform(0.0, ceiling)
~~~

In a real application:

- `body` must be parsed to separate malformed batches from partial writes.
- 400/422 must not enter retry loops like network errors.
- 413 requires splitting the batch; do not resend at the same size.
- 429/503 requires slowing down and honoring headers.
- 500/502/504/timeouts require bounded retries, alerting, and reconciliation.
- When retry budget is exhausted, retain the batch in a durable queue/DLQ.

## 12. Diagnosing with curl

### 12.1. Saving Headers and Body Separately

~~~bash
curl --silent --show-error \
  --dump-header response.headers \
  --output response.body \
  --write-out 'HTTP %{http_code}\n' \
  --request POST \
  'http://localhost:8086/api/v2/write?org=plant_lab&bucket=sensor_lab&precision=ns' \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header 'Content-Type: text/plain; charset=utf-8' \
  --header 'Accept: application/json' \
  --data-binary @batch.lp
~~~

Read `response.headers` for `Retry-After`/`Content-Type`; read `response.body` for `code`, `message`, or rejected lines. Files in the example are temporary terminal outputs, not config files to commit.

### 12.2. Checking Payload and Endpoint

Before retrying, verify:

1. URL has the right host/port and endpoint for the running version.
2. HTTP method is right (POST for writes).
3. `db`/`bucket`/`org`/`rp` are exact and exist.
4. `Authorization` uses the right scheme for the product (`Token` for v2, `Bearer` for Core native).
5. `Content-Type` is line protocol text.
6. Timestamp `precision` matches timestamps in the payload.
7. Batch has proper newlines and no malformed lines.
8. If gzipped, body is compressed and `Content-Encoding: gzip` is set.

### 12.3. Shrinking Batches Upon Receiving 413

If an 8 MB batch gets 413, split it into two 4 MB batches, and continue splitting if still over the limit. Record batch lineage so you know which parent batch spawned the child batches. Do not split blindly if a response indicates partial acceptance without reconciling first; separate accepted and rejected subsets beforehand.

## 13. Handling Errors at the Proxy and Network Layer

HTTP responses do not necessarily originate from InfluxDB:

| Sign | Where It May Originate | How to Verify |
|---|---|---|
| 502 Bad Gateway | Reverse proxy cannot reach upstream | Check proxy logs, DNS, upstream health |
| 504 Gateway Timeout | Proxy timed out waiting | Compare request duration against InfluxDB logs; server may still be processing |
| 413 HTML body | Proxy/load balancer limits body size before InfluxDB | Compare body/headers and server logs |
| 401 HTML body | API gateway auth layer | Check gateway identity policy |
| TLS handshake error | CA, hostname, certificate, protocol | Check TLS chain and system clock |
| Connection reset | Client/proxy/server/network | Write outcome unknown; reconcile before replay |

When proxies are present, order timeouts sensibly: client timeout should exceed proxy timeout, and proxy timeout should accommodate expected write latency. If the client times out first, the application may retry while the first request is still executing.

## 14. Logging, Metrics, and Alerts for Retry Policies

Every write attempt should log fields:

| Field | Purpose |
|---|---|
| `request_id` / `batch_id` | Correlate retries of the same batch |
| `endpoint` and `product_version` | Identify HTTP contract |
| `database`/`bucket`/`org` | Know write destination |
| `http_status` | Classify errors |
| `content_type` | Select body parser |
| `retry_after_ms` | Verify whether client honored server |
| `attempt` | Track how many times the batch retried |
| `batch_points`/`payload_bytes` | Analyze batch size and 413s |
| `accepted_points`/`rejected_points` | Detect partial writes |
| `latency_ms` | Monitor performance |
| `error_class` | Dashboarding and alerting by error group |

Metrics to track:

- `influx_write_requests_total{status}`.
- `influx_write_retries_total{reason}`.
- `influx_write_rejected_points_total{reason}`.
- `influx_write_partial_batches_total`.
- `influx_write_batch_bytes`.
- `influx_write_latency_seconds`.
- `influx_retry_queue_depth`.
- `influx_retry_oldest_batch_age_seconds`.
- `influx_write_timeout_total`.

Alert when:

- 401/403 spikes: credential or permission problem.
- 400/422 increases: producer/schema/retention drift.
- 429/503 persists: quota, WAL buffer, or server overload.
- Retry queue grows steadily: output throughput lags behind input.
- Oldest batch age breaches SLO: ingestion is falling behind.
- Partial writes appear: investigate accepted/rejected ratio.

Never log tokens, passwords, or full sensitive line protocol payloads in logs/metrics.

## 15. Action Decision Runbook

~~~mermaid
flowchart TD
    A["Receive HTTP response"] --> B{"Status 2xx?"}
    B -->|Yes| C["Inspect body if query<br/>record success per API"]
    B -->|No| D["Read Content-Type, headers, and body"]
    D --> E{"400 or 422?"}
    E -->|Yes| F["Parse rejected lines / partial write<br/>fix payload and reconcile"]
    E -->|No| G{"401 or 403?"}
    G -->|Yes| H["Fix credentials / permissions"]
    G -->|No| I{"404 / 405 / 415?"}
    I -->|Yes| J["Fix endpoint / resource / method / content type"]
    I -->|No| K{"413?"}
    K -->|Yes| L["Split batch or adjust encoding"]
    K -->|No| M{"429 or 503?"}
    M -->|Yes| N["Honor Retry-After<br/>lower concurrency and use retry budget"]
    M -->|No| O{"Timeout / 5xx / gateway?"}
    O -->|Yes| P["Mark outcome uncertain<br/>reconcile and bounded retry"]
    O -->|No| Q["Stop and investigate"]
~~~

| Scenario | Decision |
|---|---|
| 204 from write endpoint | Complete per endpoint contract |
| 200 from query endpoint | Check `results[].error` or `errors[]` before reporting query success |
| 400/422 | Read body, fix, and check partial status before resending |
| 401/403 | Stop retrying, fix permissions |
| 404/405/415 | Fix target/method/content type |
| 413 | Split batch |
| 429/503 | Wait per `Retry-After`, slow down |
| 500/502/504 | Bounded retry after checking logs and request state |
| Timeout with no response | Outcome uncertain; reconcile before replay |

## 16. Practice Exercises

### Exercise 1 — Distinguishing 400 and 422 on v2 OSS

One `/api/v2/write` request gets 400 with a malformed line message. Another gets 422 due to a field type conflict and the body says points were rejected. How do the actions differ?

**Answer:** For 400 malformed on OSS v2, the entire batch is rejected; fix syntax and resend. For 422, some points may already be written; read rejected details and replay only the fixed subset after reconciliation.

### Exercise 2 — v3 Native Partial Write

`/api/v3/write_lp` returns 400 and `error = "partial write of line protocol occurred"`. Should you resend the entire batch?

**Answer:** No. `accept_partial=true` by default; valid lines may already be written. Parse `data`, fix rejected lines, and resend only what is needed. If all-or-nothing is desired, set `accept_partial=false` from the start.

### Exercise 3 — Core Compatibility API

On InfluxDB 3 Core, a client calls `/api/v2/write` and adds `accept_partial=true`, yet an invalid batch is still rejected in full. Why?

**Answer:** The v2 compatibility endpoint does not support partial writes; that parameter is ignored. The partial-write option belongs to native `/api/v3/write_lp`.

### Exercise 4 — Cloud TSM 429

Cloud TSM returns 429 with `Retry-After: 30`. A group of agents immediately retries 1 second later. What is wrong?

**Answer:** The clients failed to honor `Retry-After`; wait at least 30 seconds, add jitter, reduce concurrency, and inspect which quota was exceeded. If the header is absent, use bounded backoff and verify the quota type.

### Exercise 5 — InfluxDB 3 Core 3.12+

Core 3.12 returns 429 with body `wal buffer is full`. Should you rotate tokens or edit line protocol?

**Answer:** No. This is the WAL buffer limit enforced in 3.12+. Wait for flushes to clear the buffer, reduce rate/concurrency, and monitor the write backlog.

### Exercise 6 — HTTP 200 Query

InfluxDB v1 `/query` returns 200 OK, yet the body is `{"results":[{"error":"database not found"}]}`. Should the client report success?

**Answer:** No. With v1 queries, inspect every `results[i].error`; status 200 only indicates the HTTP request was executed, not that every statement succeeded.

### Exercise 7 — Timeout After POST

A client times out after POSTing a batch and receives no status. Should it regenerate current timestamps and resend?

**Answer:** No. The first request may already have written. Keep the original timestamps/event identities, reconcile by batch/time window, and replay carefully to avoid creating duplicate points for the same events.

## 17. Official References

1. [InfluxDB 1 OSS — Write API and response codes](https://docs.influxdata.com/influxdb/v1/api/write/).
2. [InfluxDB 1 OSS — Query API and response body](https://docs.influxdata.com/influxdb/v1/api/query/).
3. [InfluxDB 1 OSS — Line protocol and partial write errors](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/).
4. [InfluxDB OSS v2 — Write API and Cloud/OSS differences](https://docs.influxdata.com/influxdb/v2/api/write/).
5. [InfluxDB OSS v2 — Troubleshoot write responses, 400/422/503](https://docs.influxdata.com/influxdb/v2/write-data/troubleshoot/).
6. [InfluxDB OSS v2 — General response codes](https://docs.influxdata.com/influxdb/v2/api/response-codes/).
7. [InfluxDB Cloud TSM — Troubleshoot write errors and quotas](https://docs.influxdata.com/influxdb/cloud/write-data/troubleshoot/).
8. [InfluxDB 3 Core — Native write API and partial writes](https://docs.influxdata.com/influxdb3/core/write-data/http-api/v3-write-lp/).
9. [InfluxDB 3 Core — Write troubleshooting and status codes](https://docs.influxdata.com/influxdb3/core/write-data/troubleshoot/).
10. [InfluxDB 3 Core — Write endpoints, compatibility API, and responses](https://docs.influxdata.com/influxdb3/core/api/write-data/).
11. [InfluxDB 3 Core — Query API and response codes](https://docs.influxdata.com/influxdb3/core/api/query-data/).
12. [InfluxDB 3 Core — Configuration options, WAL buffer, and HTTP 429 from 3.12+](https://docs.influxdata.com/influxdb3/core/reference/config-options/).

**Key Takeaway:** HTTP status codes are the starting point for diagnosis, not the whole conclusion. Read bodies and headers according to the exact endpoint/version, determine whether a batch was written in full or in part, and only then decide to fix data, split batches, wait for `Retry-After`, run bounded retries, or stop to investigate. A solid retry policy preserves data, prevents duplicate load, and keeps every failure traceable.
