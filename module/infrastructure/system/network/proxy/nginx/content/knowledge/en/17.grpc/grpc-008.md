# Distinguishing HTTP Codes from `grpc-status` When Observing Errors

## 1. Why Can an RPC Have HTTP 200 and Still Fail?

gRPC runs over HTTP/2. An RPC call is transmitted through HTTP/2 HEADERS and DATA frames and terminates with HEADERS containing trailers. In a typical gRPC response:

- The HTTP/2 `:status` pseudo-header usually has the value `200`.
- `content-type` has the form `application/grpc` or a variant such as `application/grpc+proto`.
- The business outcome of the RPC is placed in the `grpc-status` trailer.
- Optional error details may reside in `grpc-message` and `grpc-status-details-bin`.

Example:

~~~text
HTTP/2 :status: 200
content-type: application/grpc

grpc-status: 13
grpc-message: database%20connection%20failed
~~~

The HTTP transport returned a response with status 200, yet the RPC ended with `INTERNAL` (gRPC code 13). If a dashboard only counts HTTP 2xx, the system can appear healthy while actual gRPC calls are failing.

This is a critical distinction when using Nginx as a reverse proxy for gRPC in the **NETWORK_PROXY_NGINX** module. Nginx must support HTTP/2 and use `grpc_pass`; operators must monitor both the HTTP/2 layer and RPC status.

**Learning objective:** after this lesson, learners can distinguish HTTP status from gRPC status, read response trailers, understand gRPC codes 0–16, recognize proxy/transport-originated errors, configure Nginx to log `grpc-status`, and diagnose failures without mistaking HTTP 200 for RPC success.

## 2. Two Status Layers of a gRPC Call

### 2.1. HTTP Status Describes the Response at the HTTP Layer

HTTP/2 provides response status via the `:status` pseudo-header. For gRPC, a valid normal response uses HTTP 200; the RPC outcome is delivered via gRPC metadata in trailers.

HTTP status helps answer questions such as:

- Did the HTTP/2 stream receive a protocol-valid response?
- Did the proxy or gateway return an error at the HTTP layer?
- Did a connection failure, timeout, or routing issue occur before the backend returned a valid gRPC response?

HTTP status **does not fully describe the business outcome of the RPC**.

### 2.2. `grpc-status` Describes the RPC Outcome

gRPC defines the call status in the trailers section. `grpc-status` is a decimal integer code:

- `0` is `OK`.
- Any non-zero value indicates the call ended with the corresponding error or unsuccessful status.

~~~text
HTTP/2 :status: 200
content-type: application/grpc

grpc-status: 5
grpc-message: customer%20not%20found
~~~

This is HTTP 200 while the RPC returned `NOT_FOUND`. The gRPC client must read trailers to know the final outcome.

### 2.3. Quick Comparison Table

| Field | Layer | Meaning |
| --- | --- | --- |
| `:status` | HTTP/2 | HTTP status of the response |
| `content-type` | HTTP | Identifies whether the response content is gRPC |
| `grpc-status` | gRPC | Final outcome of the RPC call |
| `grpc-message` | gRPC | Descriptive status message, if present |
| `grpc-status-details-bin` | gRPC | Binary structured error details, if present |

You cannot deduce `grpc-status` solely from `:status`. Nor can you convert every gRPC code to an HTTP status by matching identical numbers or similar-sounding names.

## 3. How Are gRPC Responses Carried in HEADERS, DATA, and Trailers?

### 3.1. A Successful Call

~~~text
HEADERS
  :status: 200
  content-type: application/grpc

DATA
  <gRPC length-prefixed message>

HEADERS (END_STREAM)
  grpc-status: 0
~~~

The DATA section contains the gRPC message framed per gRPC formatting. Trailers terminate the call and carry the final status.

### 3.2. A Business Error Still Carries HTTP 200

~~~text
HEADERS
  :status: 200
  content-type: application/grpc

DATA
  <optional response message>

HEADERS (END_STREAM)
  grpc-status: 7
  grpc-message: permission%20denied
~~~

This example represents `PERMISSION_DENIED`. The HTTP/2 response exchanged normally, yet the application disallowed the operation.

### 3.3. Trailers-Only Response

If the server detects an error immediately while handling the request, the response may contain no DATA messages:

~~~text
HEADERS (END_STREAM)
  :status: 200
  content-type: application/grpc
  grpc-status: 12
  grpc-message: method%20not%20implemented
~~~

This is the **trailers-only** format. The client must still read `grpc-status`; never assume the absence of DATA implies an HTTP error.

### 3.4. `grpc-message` and `grpc-status-details-bin`

- `grpc-message` is a UTF-8 message percent-encoded per gRPC protocol rules. For instance, a space can be represented as `%20`.
- `grpc-status-details-bin` is Base64-encoded binary data, often used to carry structured error details such as `google.rpc.Status` in the richer error model.
- `grpc-status-details-bin` is optional and usually meaningful only when status is not OK.
- Proxies or standard HTTP logs do not decode the protobuf content inside this binary field automatically.

Avoid putting sensitive details such as personal data, SQL, tokens, or internal secrets into `grpc-message` and writing them straight to public logs.

## 4. List of gRPC Status Codes 0–16

gRPC defines a standard set of status codes. The table below lists codes and common meanings at the RPC layer:

| Code | Name | Meaning |
| ---: | --- | --- |
| 0 | `OK` | Call completed successfully |
| 1 | `CANCELLED` | Call was cancelled, usually by the client or caller |
| 2 | `UNKNOWN` | Unknown error or insufficient information to classify |
| 3 | `INVALID_ARGUMENT` | Invalid input argument regardless of system state |
| 4 | `DEADLINE_EXCEEDED` | Deadline expired before the call completed |
| 5 | `NOT_FOUND` | Requested resource was not found |
| 6 | `ALREADY_EXISTS` | Resource to create already exists |
| 7 | `PERMISSION_DENIED` | Caller lacks permission to perform the operation |
| 8 | `RESOURCE_EXHAUSTED` | Quota or resource exhausted (memory, storage, rate limit) |
| 9 | `FAILED_PRECONDITION` | System state does not satisfy preconditions for the operation |
| 10 | `ABORTED` | Operation aborted, typically due to concurrency conflict or transaction abort |
| 11 | `OUT_OF_RANGE` | Operation attempted past valid range |
| 12 | `UNIMPLEMENTED` | Method or feature is not implemented/supported |
| 13 | `INTERNAL` | Serious internal error or system invariant violated |
| 14 | `UNAVAILABLE` | Service currently unavailable; may be a transient condition |
| 15 | `DATA_LOSS` | Unrecoverable data loss or corruption |
| 16 | `UNAUTHENTICATED` | Missing or invalid authentication credentials |

### 4.1. Commonly Confused Status Pairs

| Pair | How to Distinguish |
| --- | --- |
| `UNAUTHENTICATED` / `PERMISSION_DENIED` | Caller identity unverified / caller identified but lacks authorization |
| `INVALID_ARGUMENT` / `FAILED_PRECONDITION` | Argument is invalid in any state / argument may be valid, yet current system state forbids the operation |
| `FAILED_PRECONDITION` / `ABORTED` | State must be fixed before calling again / usually retryable at a higher level such as re-running a transaction |
| `ABORTED` / `UNAVAILABLE` | Conflict requiring workflow-level retry / transient outage where retrying the call itself may work if safe |
| `DEADLINE_EXCEEDED` / `UNAVAILABLE` | RPC time limit expired / service or connection unavailable |

Not all statuses are generated automatically by the gRPC library. Several are normally chosen by the application, such as `INVALID_ARGUMENT`, `NOT_FOUND`, `ALREADY_EXISTS`, `FAILED_PRECONDITION`, `ABORTED`, `OUT_OF_RANGE`, and `DATA_LOSS`.

### 4.2. Status Alone Does Not Decide Whether to Retry

`UNAVAILABLE` can often be considered for retry with backoff, yet not every RPC is idempotent. Nor does `DEADLINE_EXCEEDED` prove the server-side operation did not run: the server may have committed changes while the response back to the client was delayed.

Before retrying, know:

- Whether the RPC is idempotent.
- Whether the request reached the backend and could have caused side effects.
- Whether an idempotency key or deduplication mechanism exists.
- Whether enough deadline remains for the next attempt.
- Whether the status was returned by the application or synthesized by runtime/proxy.

Do not configure blind retries based solely on a status code.

## 5. Non-200 HTTP Statuses When gRPC Traverses a Proxy

### 5.1. When Does a Client Receive an HTTP Status Instead of a gRPC Trailer?

A call may never reach the gRPC server or may fail to receive a valid gRPC response. Examples:

- Nginx cannot connect to the upstream.
- The backend fails to respond before timeout.
- An upstream proxy returns an HTML 502/503/504 page.
- The request hit an HTTP server that does not support gRPC.
- TLS/ALPN/HTTP2 handshake failed before the RPC started.
- An intermediary returned an HTTP response without `grpc-status`.

In those situations, the gRPC client must synthesize a gRPC status from the HTTP status because no gRPC trailer exists to read.

### 5.2. HTTP → gRPC Mapping Table When `grpc-status` Is Absent

gRPC publishes a mapping table for **clients receiving an HTTP response without `grpc-status`**:

| HTTP status | Mapped gRPC status |
| --- | --- |
| 400 Bad Request | `INTERNAL` |
| 401 Unauthorized | `UNAUTHENTICATED` |
| 403 Forbidden | `PERMISSION_DENIED` |
| 404 Not Found | `UNIMPLEMENTED` |
| 429 Too Many Requests | `UNAVAILABLE` |
| 502 Bad Gateway | `UNAVAILABLE` |
| 503 Service Unavailable | `UNAVAILABLE` |
| 504 Gateway Timeout | `UNAVAILABLE` |
| Other codes | `UNKNOWN` |

**Important rule:** this table applies **only when `grpc-status` is missing**. If a `grpc-status` trailer is provided, the client must use that gRPC status. The mapping is asymmetric and is not a 1:1 conversion between HTTP and gRPC.

Examples:

- HTTP 200 + `grpc-status: 14` → `UNAVAILABLE`.
- HTTP 503 without `grpc-status` → client may synthesize `UNAVAILABLE`.
- HTTP 200 without `grpc-status` → cannot be treated as success; client mapping may yield `UNKNOWN`.

This explains why an error returned by Nginx can be reported by the client as gRPC `UNAVAILABLE` even though no backend emitted trailer `grpc-status: 14`.

## 6. Where Does Nginx Handle gRPC in the Chain?

A gRPC proxy configuration may have these hops:

~~~text
gRPC client
   |
   | HTTP/2 + TLS (h2)
   v
Nginx: TLS termination, HTTP/2, grpc_pass
   |
   | HTTP/2 (h2c or TLS)
   v
gRPC backend
~~~

Nginx needs the gRPC proxy module and HTTP/2 support. The `grpc_pass` directive forwards requests to the gRPC server; `grpc://` uses unencrypted gRPC upstream, while `grpcs://` uses TLS to the upstream.

HTTPS frontend example:

~~~nginx
http {
    upstream grpc_backend {
        server 10.20.0.11:50051;
        server 10.20.0.12:50051;
    }

    server {
        listen 443 ssl;
        http2 on;
        server_name rpc.example.test;

        ssl_certificate /etc/nginx/tls/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/privkey.pem;

        location / {
            grpc_pass grpc://grpc_backend;
            grpc_set_header Host $host;
            grpc_set_header X-Real-IP $remote_addr;
            grpc_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

            grpc_connect_timeout 5s;
            grpc_send_timeout 60s;
            grpc_read_timeout 60s;
        }
    }
}
~~~

This is an example configuration; replace backend addresses and certificate paths with real values. The backend must accept gRPC over HTTP/2 on port 50051. The `http2 on;` syntax applies to Nginx versions supporting this directive; older versions may use `listen 443 ssl http2;`. Check the version and syntax of your running binary before deploying.

If TLS is also needed on the Nginx → backend hop, use `grpc_pass grpcs://...` and configure appropriate upstream TLS verification:

~~~nginx
location / {
    grpc_pass grpcs://grpc_backend;

    grpc_ssl_server_name on;
    grpc_ssl_name grpc.internal.example;
    grpc_ssl_verify on;
    grpc_ssl_trusted_certificate /etc/nginx/tls/backend-ca.pem;

    grpc_connect_timeout 5s;
    grpc_send_timeout 60s;
    grpc_read_timeout 60s;
}
~~~

Do not disable certificate verification to fix TLS errors. SNI, certificate name, trusted CA, and upstream hostname must match the design.

## 7. How Does Nginx Forward gRPC Trailers?

The `ngx_http_grpc_module` module forwards trailer fields received from the upstream to the client without interpreting their contents. Hence `grpc-status` can be forwarded as a gRPC trailer; Nginx does not need to turn it into a different HTTP status for the client to understand.

### 7.1. `grpc_intercept_errors` Is Not a `grpc-status` Reader

Nginx has the directive:

~~~nginx
grpc_intercept_errors on;
~~~

This directive determines whether responses from a gRPC upstream with **HTTP response codes of 300 or higher** are passed straight to the client or intercepted by Nginx for processing with `error_page`.

It does not mean Nginx will read the `grpc-status` trailer and convert `NOT_FOUND` into HTTP 404 or `INTERNAL` into HTTP 500. An HTTP 200 gRPC response with trailer `grpc-status: 13` remains HTTP 200 at the HTTP layer.

To preserve gRPC semantics, be careful when enabling `grpc_intercept_errors` and writing `error_page`. Do not turn gRPC responses into HTML error pages just because an RPC ends with a non-zero status.

### 7.2. `grpc_next_upstream` Also Evaluates Proxy-Layer Errors

Nginx has `grpc_next_upstream` to define when to try another backend, such as connection errors, timeouts, or certain HTTP statuses from the upstream. This directive helps when Nginx has not yet received a valid response and the request can still be retried per policy.

However, `grpc_next_upstream` is not a retry engine for every `grpc-status` code in trailers. If the backend returns HTTP 200 and ends the RPC with `grpc-status: 14`, Nginx has already received a gRPC response with trailers; do not assume this directive will inspect `UNAVAILABLE` and automatically try the next peer.

Retries based on gRPC status generally need to be designed in the client/runtime or application layer, with proper idempotency, deadlines, and duplicate suppression policies.

## 8. Logging Both HTTP Status and gRPC Status in Nginx

### 8.1. Why Logging Only `$status` Is Not Enough

Nginx has these variables:

- `$status`: final HTTP status recorded by Nginx for the response.
- `$upstream_status`: HTTP status of responses received from upstreams.
- `$upstream_addr`: backend addresses contacted.
- `$upstream_response_time`: time to receive responses from upstreams.

These variables do not replace the `grpc-status` trailer. For an RPC with a business error inside a valid HTTP response, logs might look like:

~~~text
status=200 upstream_status=200 grpc_status=13
~~~

If dashboards only count HTTP 5xx, they will miss this error.

### 8.2. Using `$upstream_trailer_grpc_status`

The Nginx upstream module provides `$upstream_trailer_...` variables to extract fields from upstream response trailers. For gRPC, you can log:

~~~nginx
log_format grpc_trace
    'request="$request" '
    'http_status=$status '
    'upstream_http_status="$upstream_status" '
    'grpc_status="$upstream_trailer_grpc_status" '
    'grpc_message="$upstream_trailer_grpc_message" '
    'upstream_addr="$upstream_addr" '
    'upstream_time="$upstream_response_time" '
    'request_time=$request_time';

server {
    listen 443 ssl;
    http2 on;
    server_name rpc.example.test;

    access_log /var/log/nginx/grpc-access.log grpc_trace;

    location / {
        grpc_pass grpc://grpc_backend;
    }
}
~~~

`log_format` is declared in the `http` context; `access_log` is placed in the appropriate server/location context. The example illustrates logging and routing only and should be integrated into a complete gRPC configuration.

`$upstream_trailer_grpc_status` requires the Nginx upstream module to support trailer variables (introduced in Nginx 1.13.10). If the binary is too old or lacks support in its build, check version/modules before using it. `$upstream_trailer_grpc_message` may also record percent-encoded messages; consider omitting this field if content could include sensitive information.

When multiple upstream attempts occur, upstream variables may contain multiple values per Nginx formatting rules. Correlate `$upstream_addr`, `$upstream_status`, and trailers to determine which attempt produced the final response. Do not assume a single log field always represents every attempt.

### 8.3. Why Might Logs Have an Empty grpc_status?

An empty value does not automatically mean `grpc-status` was 0. Several situations can occur:

- Nginx did not receive response trailers from the upstream.
- The connection reset or timed out before the RPC finished.
- Nginx returned an HTTP-layer error before receiving a gRPC response.
- A backend or intermediary returned a non-compliant gRPC response.
- The Nginx version does not support trailer variables or logging is misconfigured.

In these cases, inspect the error log, HTTP status, upstream status, gRPC client errors, and backend traces.

### 8.4. Do Not Log Sensitive Metadata

`grpc-message` can contain application-generated error descriptions. `grpc-status-details-bin` can contain structured details. Do not log full metadata, authorization headers, tokens, user data, or binary details in default access logs.

Prefer logging status codes, methods, services, request IDs, timings, and upstream addresses. If detailed messages must be retained, enforce filtering, length limits, access controls, and retention policies.

## 9. Reading Common Error Scenarios

| HTTP status | Trailer grpc-status | Interpretation |
| ---: | ---: | --- |
| 200 | 0 | Both HTTP transport and RPC completed successfully |
| 200 | 5 | Valid HTTP response; RPC did not find the resource |
| 200 | 7 | Valid HTTP response; RPC was denied permission |
| 200 | 13 | Valid HTTP response; RPC encountered an internal error |
| 200 | 14 | Valid HTTP response; RPC reported service unavailable |
| 502 | None | Nginx may have failed to connect to upstream or received an invalid response |
| 503 | None | Proxy/gateway had no available backend or actively rejected |
| 504 | None | Proxy timed out waiting for upstream |
| 200 | None | Response may not comply with gRPC; client may synthesize `UNKNOWN` |

### 9.1. HTTP 200, gRPC 5: Business Error

~~~text
http_status=200
upstream_http_status=200
grpc_status=5
grpc_message="order%20not%20found"
~~~

Investigation path: check resource IDs, tenant, data, and application logic. Do not increase `grpc_read_timeout` or swap upstreams simply because an RPC returned `NOT_FOUND`.

### 9.2. HTTP 200, gRPC 14: Backend Reports Unavailable

~~~text
http_status=200
upstream_http_status=200
grpc_status=14
grpc_message="dependency%20temporarily%20unavailable"
~~~

Investigation path: check backend and dependencies, system load, quotas, readiness, and client retries. This is still a protocol-valid gRPC response, not necessarily an Nginx HTTP fault.

### 9.3. HTTP 502, No gRPC Trailer

~~~text
http_status=502
upstream_http_status="502"
grpc_status=""
upstream_addr="10.20.0.11:50051"
~~~

Investigation path: check backend address/port, HTTP/2 between Nginx and upstream, TLS if using `grpcs://`, error logs, and whether the backend is listening. The gRPC client may map HTTP 502 without `grpc-status` to `UNAVAILABLE`.

### 9.4. HTTP 504, No gRPC Trailer

Investigation path: examine `grpc_read_timeout`, `grpc_send_timeout`, `grpc_connect_timeout`, backend processing time, and client deadlines. `grpc_read_timeout` is the wait interval between reads of responses from the gRPC server, not the total deadline of the entire RPC.

## 10. Timeouts, Deadlines, and gRPC Status

### 10.1. Client Deadlines Differ from Nginx Timeouts

gRPC clients can set a deadline on a call. The deadline is the timestamp after which the client stops waiting for the RPC result; on expiration, the client typically receives `DEADLINE_EXCEEDED` (code 4).

Nginx has directives:

| Directive | Direction | Role |
| --- | --- | --- |
| `grpc_connect_timeout` | Nginx → upstream | Bounds time to establish a connection to the gRPC server |
| `grpc_send_timeout` | Nginx → upstream | Bounds gap between writes of requests to the gRPC server |
| `grpc_read_timeout` | Upstream → Nginx | Bounds gap between reads of responses from the gRPC server |

These timeouts are not an end-to-end deadline. An RPC can hit the client deadline before Nginx reaches `grpc_read_timeout`; or Nginx can close the upstream before the client deadline.

### 10.2. Which Status Can a Timeout Surface As?

| Situation | Possible Observed Signal |
| --- | --- |
| Client deadline expires | `DEADLINE_EXCEEDED` on the client |
| Backend returns trailer `grpc-status: 4` | RPC ends with `DEADLINE_EXCEEDED` |
| Nginx times out reading upstream and returns HTTP 504 with no trailer | Client may synthesize `UNAVAILABLE` per HTTP-to-gRPC mapping |
| HTTP/2 connection is reset | Client runtime maps transport error to appropriate status, often `UNAVAILABLE` or `INTERNAL` depending on failure |

Therefore, you cannot look solely at `DEADLINE_EXCEEDED` and conclude Nginx timed out. Distinguish statuses caused by client deadlines, statuses sent by the backend in trailers, and statuses synthesized by the runtime from transport failures.

### 10.3. Streaming RPCs

For server-streaming, client-streaming, or bidirectional-streaming, an RPC can exchange many messages before terminating. `grpc-status` usually appears only in the final trailers.

If a stream is active yet the backend sends no data within `grpc_read_timeout`, Nginx may close the connection. If the backend sends messages steadily and finally returns `grpc-status: 13`, that is an RPC failure at completion, not an HTTP read timeout.

## 11. Configuring and Checking Nginx gRPC

### 11.1. Inspecting Binary and Configuration

~~~bash
nginx -V 2>&1
nginx -t
nginx -T
~~~

- `nginx -V` displays version, build options, and included modules.
- The gRPC proxy module requires HTTP/2 support (`ngx_http_v2_module`).
- `nginx -t` tests configuration syntax.
- `nginx -T` prints the full included configuration to verify `grpc_pass`, HTTP/2, timeouts, and log formats.

If Nginx runs in a container or uses custom `-p`/`-c`, inspect the exact binary and configuration of that running process. `nginx -T` output may contain internal details and sensitive paths; do not share it verbatim in public places.

### 11.2. Using grpcurl to Test RPCs

If the service enables reflection, you can list services:

~~~bash
grpcurl -vv rpc.example.test:443 list
~~~

Invoke a method with appropriate JSON data:

~~~bash
grpcurl -vv \
  -d '{"id":"order-123"}' \
  rpc.example.test:443 \
  example.orders.v1.OrderService/GetOrder
~~~

Service names, methods, and payloads are examples; substitute your real API. If the server does not enable reflection, supply the corresponding proto/protoset via `grpcurl` flags.

`grpcurl -vv` helps inspect client-side request/response details and statuses. It does not replace Nginx access logs or backend traces; join request IDs and timestamps to trace the same RPC across layers.

### 11.3. Correlating Client, Nginx, and Backend

When a call fails, gather:

1. Status and message reported by the gRPC client.
2. HTTP status, `$upstream_status`, `$upstream_addr`, and `$upstream_response_time` in Nginx.
3. `$upstream_trailer_grpc_status` if this variable is available.
4. Nginx error log entries at the same timestamp.
5. Service server logs and distributed traces.
6. Deadlines, method, request ID, and retry state.

Do not use sensitive payloads as correlation IDs. A random request ID, generated or validated under trust policy, is generally better suited.

## 12. Quick Troubleshooting Table

| Indicator | Likely Cause | Check Step |
| --- | --- | --- |
| HTTP 200, `grpc-status=5` | Resource not found | Check data, ID, tenant, and route |
| HTTP 200, `grpc-status=7` | Permission denied | Check identity, policy, and authorization |
| HTTP 200, `grpc-status=8` | Quota/resource exhausted | Check quota, concurrency, memory, and rate limits |
| HTTP 200, `grpc-status=13` | Backend/runtime reported internal error | Check stack traces, dependencies, and server logs |
| HTTP 200, `grpc-status=14` | Backend reported unavailable | Check readiness, dependencies, load, and retries |
| HTTP 502, empty trailer | Upstream connect/response failure | Check port, HTTP/2 protocol, TLS, and error logs |
| HTTP 503, empty trailer | Gateway did not serve request | Check upstream availability, policy, and overload |
| HTTP 504, empty trailer | Gateway waited too long on upstream | Check grpc timeouts, deadlines, and backend latency |
| HTTP 200, empty trailer | Incomplete or non-gRPC response | Check content-type, trailers, intermediaries, and versions |
| Client reports `DEADLINE_EXCEEDED`, Nginx has no 504 | Client deadline likely expired before proxy timeout | Check `grpc-timeout`, client deadline, and traces |
| `grpc-status` varies while `$status` is always 200 | Normal gRPC behavior | Dashboards need dedicated gRPC status metrics |
| `grpc-status` missing in access log | Trailer variable unsupported, trailers never arrived, or response unfinished | Check Nginx version/build, upstream trailers, and error log |

## 13. Scenario Exercises and Solutions

### Exercise 1 — Does HTTP 200 Equal RPC Success?

The client receives:

~~~text
:status: 200
content-type: application/grpc
grpc-status: 5
grpc-message: user%20not%20found
~~~

**Answer:** no. The HTTP response is 200, yet the RPC ended with `NOT_FOUND` (5). Record this as a business/API error, not an overall success based solely on HTTP transport.

### Exercise 2 — HTTP 503 Without Trailer

The client receives HTTP 503 from the gateway with no `grpc-status`.

**Answer:** this is likely a proxy or intermediary error before gRPC trailers were received. Per HTTP-to-gRPC mapping, the client may synthesize `UNAVAILABLE` (14). Inspect Nginx upstream availability and error logs; do not conclude the backend emitted `grpc-status: 14`.

### Exercise 3 — HTTP 200 Without `grpc-status`

A server returns HTTP 200 and `content-type: application/grpc`, yet the stream closes without a status trailer.

**Answer:** the response is protocol-incomplete. The client must not treat it as `OK`; per HTTP-to-gRPC mapping, HTTP 200 without `grpc-status` can synthesize to `UNKNOWN`. Inspect the server implementation, proxies, and HTTP/2 stream closure.

### Exercise 4 — Does `grpc_intercept_errors on` Catch INTERNAL?

The backend returns HTTP 200 with trailer `grpc-status: 13`. Nginx sets:

~~~nginx
grpc_intercept_errors on;
error_page 500 502 503 504 /gateway-error;
~~~

**Answer:** not in that way. `grpc_intercept_errors` handles HTTP response codes of 300 and above; trailer `grpc-status: 13` does not change HTTP `:status` into 500. Nginx still forwards the gRPC trailer. To observe RPC errors, log the trailer status.

### Exercise 5 — Which Code Should Be Retried?

A client receives `UNAVAILABLE` from the `CreatePayment` RPC.

**Answer:** do not retry blindly. `UNAVAILABLE` is often transient, yet the payment-creation operation may have already been processed before the connection failed. An idempotency key, transaction state check, and retry policy with backoff/deadline are needed before re-sending.

### Exercise 6 — Does `DEADLINE_EXCEEDED` Prove Nginx Timed Out?

The client reports `DEADLINE_EXCEEDED`, while Nginx access logs show HTTP 200 and trailer `grpc-status=4`.

**Answer:** the backend or gRPC runtime returned trailer status 4. This is not evidence that Nginx `grpc_read_timeout` triggered. Inspect client/server deadlines, processing durations, and traces.

### Exercise 7 — Why Is the 2xx Dashboard Green While Users See Errors?

A dashboard aggregates only `$status` and `$upstream_status`; both are usually 200. Users report many RPCs failing with `PERMISSION_DENIED`.

**Answer:** the dashboard observes HTTP status while ignoring gRPC trailers. Add metrics/logs for `grpc-status` in Nginx (if supported) and in the application; break down errors by service/method without logging sensitive data.

### Exercise 8 — Is HTTP 404 Equal to gRPC NOT_FOUND?

Nginx returns HTTP 404 when a client calls an incorrect gRPC path without `grpc-status`.

**Answer:** per mapping when trailers are absent, HTTP 404 maps on the client to `UNIMPLEMENTED` (12), not `NOT_FOUND` (5). `NOT_FOUND` is an RPC status for a missing resource within a valid method.

## 14. Observability and Operations Principles

When analyzing a gRPC failure through Nginx, proceed in order:

1. **Confirm protocol:** did the client establish HTTP/2 successfully? Were TLS/ALPN negotiated properly?
2. **Check HTTP response:** what are `$status` and `$upstream_status`?
3. **Read gRPC trailer:** is `$upstream_trailer_grpc_status` present, and what is its value?
4. **Distinguish error origin:** did the backend emit the status, did Nginx emit an HTTP error, or did the client runtime synthesize it from transport?
5. **Compare timings:** client deadline, `grpc_connect_timeout`, `grpc_send_timeout`, `grpc_read_timeout`, and backend latency.
6. **Check retry safety:** is the RPC idempotent, and could the backend have already executed side effects?
7. **Correlate traces:** use request IDs, service/method, upstream address, and timestamps to join client, proxy, and backend.

Do not equate HTTP 200 with RPC success, do not convert gRPC statuses into HTTP statuses by matching numbers, and do not retry every error automatically. gRPC monitoring systems must track **HTTP transport status and gRPC application status as two distinct signals**.

## 15. References

- [Nginx — Module ngx_http_grpc_module](https://nginx.org/en/docs/http/ngx_http_grpc_module.html): configuration for `grpc_pass`, timeouts, `grpc_intercept_errors`, and trailer forwarding behavior.
- [Nginx — Module ngx_http_upstream_module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html): variables `$upstream_status` and `$upstream_trailer_...`.
- [gRPC — HTTP/2 protocol](https://github.com/grpc/grpc/blob/master/doc/PROTOCOL-HTTP2.md): structure of HEADERS, DATA, trailers, `grpc-status`, and `grpc-message`.
- [gRPC — HTTP to gRPC Status Code Mapping](https://grpc.github.io/grpc/core/md_doc_http-grpc-status-mapping.html): mapping when clients receive HTTP responses without `grpc-status`.
- [gRPC — Status Codes](https://grpc.io/docs/guides/status-codes/): list and semantics of gRPC status codes.
