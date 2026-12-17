# Reading a Request Trace Across Multiple Proxy Layers

## 1. Why Trace a Request Across Multiple Layers?

In the **NETWORK_PROXY_NGINX** module, Nginx acts as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, and TLS/HTTPS. Systems may also add caching, WebSockets, gRPC, access control, rate limiting, logging, and error diagnostics. When a request traverses multiple proxies before reaching an application, each layer sees only one piece of the journey. Pinpointing where latency or failure originates requires linking records of the same request across every layer.

A common architecture:

```text
Client
  |
  | HTTPS
  v
Edge load balancer / NGINX
  |
  | Internal HTTP or HTTPS
  v
Gateway NGINX
  |
  | reverse proxy / upstream
  v
Application
  |
  +---- Database
  |
  +---- Internal services
```

A request may pass through TLS termination, a WAF, an authentication subrequest, rate limiting, caching, a gateway, a service mesh sidecar, and the application. If each component logs in a different format, or each proxy mints a fresh request ID, correlating events becomes difficult.

This lesson explains how to generate and propagate correlation IDs, write structured access logs, read Nginx timing/upstream variables, link access logs with error logs, analyze retries, and distinguish request IDs from distributed traces. The lab builds two Nginx layers and a Node.js backend to observe a single ID flowing end-to-end.

After this lesson, learners can:

1. Describe a request's path across multiple proxy layers and potential failure points.
2. Generate a request ID at the edge and propagate it to downstream proxies/backends.
3. Distinguish request ID, connection ID, and W3C trace context.
4. Configure JSON access logs with timestamp, request ID, status, latency, and upstream info.
5. Distinguish access logs from error logs and link them via connection serial numbers.
6. Read `$request_time`, `$upstream_connect_time`, `$upstream_header_time`, and `$upstream_response_time`.
7. Analyze multiple upstream attempts, retries, cache hits, and requests blocked before reaching the application.
8. Protect logs from tokens, cookies, sensitive queries, and spoofed headers.
9. Build a multi-layer proxy lab and locate corresponding requests in each log.
10. Diagnose 4xx, 5xx, timeouts, slow upstreams, and single-hop failures.

## 2. Which Layers Does a Request Traverse?

### 2.1. Distinguishing Hops

A hop is one network transition between two components. Examples:

| Hop | Receiving component | Responsibility | Useful observational data |
| --- | --- | --- | --- |
| 1 | Edge Nginx | Terminate TLS, select virtual host and location | Client IP, host, URI, request ID |
| 2 | Gateway Nginx | Enforce policy and select upstream | Received request ID, route, status |
| 3 | Application | Execute business logic | Request ID, method, resource, outcome |
| 4 | Database/service | Query or call dependency | Trace/span ID, operation, latency |

Each hop can have its own status and duration. A 200 status at the edge does not necessarily mean the application returned 200; the edge might have served from cache. Conversely, a 502 at the edge might result from the edge failing to connect to the gateway, while the gateway never received the request.

### 2.2. Path and Observation Points

```text
Request starts
     |
     v
[Edge NGINX]
  | access log
  | error log
  | request ID created here
     |
     v
[Gateway NGINX]
  | access log
  | error log
  | preserve request ID
     |
     v
[Application]
  | application log
  | preserve request ID
     |
     v
[Database / service]
  | dependency log / trace span
     |
     v
Response returns to client
```

Access logs are typically written when requests complete. Error logs record operational events such as connect failures, timeouts, upstream resets, or configuration errors. Application logs record processing outcomes inside the application. To link records, layers must share an identifier and agree on how it is logged.

### 2.3. A Request Can Have Different Outcomes Across Layers

Examples:

- Edge returns 429 due to rate limiting: gateway and application never receive the original request.
- Edge serves a cache HIT: application may not receive the request.
- Gateway returns 401/403 from `auth_request`: application backend never receives the original request.
- Gateway accepts request yet hits an upstream timeout: application may or may not have received it depending on when the error occurred.
- Application returns 500: gateway and edge normally forward that status to the client.
- Client closes connection early: Nginx may log status 499.

During investigation, determine which hop the request actually reached before blaming the backend.

## 3. Request ID, Connection ID, and Trace ID

### 3.1. Request ID

A request ID identifies a single request handling cycle. Nginx provides the **$request_id** variable, generated from 16 random bytes formatted as a 32-character hexadecimal string.

Example:

```text
9f2a6c7d4e1b8a0035d9c6e7f0123456
```

Request IDs are useful to:

- Locate the same request across edge, gateway, and application logs.
- Include the ID in response headers so users can report it alongside errors.
- Link access logs with application logs.
- Look up related events in centralized logging platforms.

A request ID is not a user ID, session ID, or idempotency key. Each new HTTP request normally gets a new ID, even when a client retries the same business operation.

### 3.2. Generating IDs at the Edge

At the first proxy exposed to Internet clients, generate a fresh ID and overwrite any client-supplied value:

```nginx
location / {
    proxy_set_header X-Request-ID $request_id;
    add_header X-Request-ID $request_id always;

    proxy_pass http://gateway_backend;
}
```

This prevents clients from injecting arbitrary IDs to pollute log searches or spoof other requests' IDs.

Returning `X-Request-ID` in response headers lets clients provide the ID when reporting incidents. Use `always` so the header is added on error responses too. If the upstream also emits a header of the same name, use `proxy_hide_header X-Request-ID` before Nginx adds the edge-managed ID.

### 3.3. Preserving the ID Across Downstream Proxies

A gateway receiving requests from a trusted edge should forward that ID rather than minting a new ID for the same journey:

```nginx
location / {
    proxy_set_header X-Request-ID $http_x_request_id;
    proxy_pass http://application_backend;
}
```

Here `$http_x_request_id` is the `X-Request-ID` header value received by the gateway. Each downstream proxy should log the received value and pass the same value to the next hop.

If every proxy replaces the ID with its own `$request_id`, a single request gets multiple IDs. That requires extra parent/child ID mapping and complicates log searches.

### 3.4. Validating ID Format at Internal Hops

A gateway can validate header format before adopting it as a correlation ID:

```nginx
map $http_x_request_id $trace_id {
    "~^[0-9a-fA-F]{32}$" $http_x_request_id;
    default              $request_id;
}
```

Place `map` in the `http` context. If the header contains 32 hexadecimal characters, the gateway keeps it; if missing or malformed, the gateway generates a fresh ID for that request.

Format validation checks only syntax, not sender authenticity. The gateway still requires network ACLs or mTLS to accept traffic solely from trusted proxies. Never expose the gateway directly to the Internet and blindly trust `X-Request-ID` from arbitrary clients.

### 3.5. Connection ID Differs from Request ID

Nginx provides:

- **$connection:** serial number of the handled connection.
- **$connection_requests:** number of requests sent over the current connection.

A keepalive connection can carry multiple HTTP requests. With HTTP/2, a single TCP connection can carry multiple concurrent streams/requests. Therefore:

- Multiple requests can share `$connection`.
- Each request has its own `$request_id`.
- `$connection_requests` identifies the sequence of a request on a connection.
- Never use connection ID instead of request ID to correlate logs across multiple proxies.

### 3.6. Request ID Is Not a Distributed Trace

Distributed tracing tracks a trace composed of multiple spans. The W3C Trace Context standard uses the **traceparent** header carrying trace ID, parent ID, and flags; **tracestate** can carry vendor details.

A request ID is a relatively simple way to link logs. It does not inherently capture per-span timings, parent/child service relationships, or sampling decisions.

If distributed tracing is required, use OpenTelemetry or compatible tracing instrumentation across gateways and applications. Never synthesize arbitrary `traceparent` headers and treat them as valid traces. Request IDs can run alongside `traceparent` to support both log search and tracing.

## 4. Passing Metadata Across Multiple Proxy Layers

### 4.1. Headers Commonly Preserved

| Header | Purpose | Notes |
| --- | --- | --- |
| `X-Request-ID` | Request correlation ID | Created at edge; preserved by downstream proxies |
| `X-Forwarded-For` | Address chain across proxies | Trust only hops inside trust boundary |
| `X-Forwarded-Proto` | Original scheme, usually `http`/`https` | Set by edge from verified connection |
| `X-Forwarded-Host` | Host requested by client | Can preserve original host |
| `Host` | Host header sent to upstream | Configure explicitly per application |
| `traceparent` | W3C trace context | Use only when managed by tracing system |
| `X-Real-IP` | Client address determined by proxy | Trust only if set by proxy and backend trusts only that proxy |

### 4.2. Overwriting Forwarded Headers at the Edge

When the edge accepts connections directly from clients, configuration can overwrite `X-Forwarded-For`:

```nginx
proxy_set_header X-Forwarded-For $remote_addr;
proxy_set_header X-Forwarded-Proto $scheme;
proxy_set_header X-Forwarded-Host $host;
proxy_set_header Host $host;
```

Do not treat a client-sent `X-Forwarded-For` chain as ground truth. If Nginx sits behind a trusted load balancer, first configure the Real IP module with the load balancer's exact CIDR so Nginx sets `$remote_addr`. Only then forward the normalized address to the gateway.

Illustrative example when edge sits behind an internal load balancer:

```nginx
set_real_ip_from 10.20.0.0/16;
real_ip_header X-Forwarded-For;
real_ip_recursive on;
```

The CIDR here is an example. Replace it with the real CIDR of trusted proxies. Never set `set_real_ip_from 0.0.0.0/0`.

### 4.3. Preserving Original Scheme and Host

If the edge terminates TLS, `$scheme` at the edge is `https`. The gateway may receive internal HTTP yet still need to know the client's original scheme:

```nginx
# Edge
proxy_set_header X-Forwarded-Proto $scheme;
proxy_set_header X-Forwarded-Host $host;

# Gateway
proxy_set_header X-Forwarded-Proto $http_x_forwarded_proto;
proxy_set_header X-Forwarded-Host $http_x_forwarded_host;
```

Do not use the gateway's `$scheme` to overwrite the original scheme when the edge terminated TLS; the gateway may see only internal HTTP. Trust forwarded headers only from controlled proxies.

### 4.4. Appending Proxy Address to X-Forwarded-For

At internal hops, append the current peer address:

```nginx
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
```

This variable appends `$remote_addr` to the incoming `X-Forwarded-For`. Only rely on chains initialized at a trusted edge. If the edge preserves a spoofed `X-Forwarded-For` from the Internet, downstream chains carry that spoofed data too.

### 4.5. Do Not Forward Every Header Blindly

Pass only metadata needed by the next hop. Identity, tenant, or role headers must be asserted by a trusted component and overwrite client-sent values. Do not forward tokens/cookies to every backend merely for logging convenience.

## 5. Nginx Access Log and Error Log

### 5.1. Access Log

The access log records HTTP request processing outcomes. Primary directives:

- **log_format:** defines structure and logged variables.
- **access_log:** selects target file and format.
- **log_subrequest:** controls whether subrequests are logged.

Example:

```nginx
http {
    log_format basic
        '$remote_addr "$request" $status $request_time';

    access_log /var/log/nginx/access.log basic;
}
```

`log_format` can only be declared in the `http` context. `access_log` can be placed in `http`, `server`, or `location` contexts. A lower context can override inherited access logs; inspect effective configuration with `nginx -T`.

### 5.2. Error Log

The error log records operational events and processing failures:

```nginx
error_log /var/log/nginx/error.log warn;
```

Common levels from least severe to most severe include `debug`, `info`, `notice`, `warn`, `error`, `crit`, `alert`, and `emerg`. The configured level determines which messages are written.

Examples:

- `connect() failed`: Nginx could not connect to upstream.
- `upstream timed out`: upstream failed to respond within timeout.
- `upstream prematurely closed connection`: upstream closed connection before finishing response.
- `no live upstreams`: no usable upstream server remains.
- `client prematurely closed connection`: client closed connection before Nginx finished.

### 5.3. Access Log and Error Log Complement Each Other

| Access log | Error log |
| --- | --- |
| Final status of the request | Details of events/errors occurring during processing |
| Request ID, URI, timings, upstream | Connect failure, timeout, reset, protocol errors |
| Useful for statistics and searching requests | Useful for technical root causes |
| Usually written when request completes | Written when events occur |

An access log line may show a request returned 502, while the error log reveals `connect()` to upstream was refused. Conversely, the error log may point to a timeout while the access log provides the matching request ID, URI, and client.

### 5.4. Linking Error Logs via Connection Serial Number

Nginx error logs typically tag messages related to a client connection with a connection number like `*123`. Log `$connection` in the access log for cross-referencing.

Example log format:

```nginx
log_format trace_text
    'connection=$connection '
    'connection_requests=$connection_requests '
    'request_id=$request_id '
    'status=$status '
    'request_time=$request_time';
```

The connection number helps link error log messages to access log entries on the same Nginx instance. It is not an ID across proxies; request ID remains the primary correlation key across hosts.

The default error log lacks custom formatting comparable to access `log_format`. Combine request ID, connection serial, timestamp, client address, and upstream address when investigating.

### 5.5. Debug Logs

Debug logs record fine-grained detail and add overhead. Nginx must be built with **--with-debug** to support debug logging.

Enable debug narrowly in staging or during controlled investigation windows. Debug logs can contain URIs, headers, or sensitive data; manage read access and retention carefully.

## 6. Important Log Variables

### 6.1. Time and Request

| Variable | Meaning |
| --- | --- |
| `$time_iso8601` | Current time in ISO 8601 format |
| `$msec` | Epoch timestamp with millisecond precision |
| `$request_id` | Request ID generated by Nginx |
| `$request_method` | HTTP method |
| `$request_uri` | Original URI including query string |
| `$uri` | Current normalized URI; may change via internal redirects |
| `$args` | Query string |
| `$host` | Host from request or server name |
| `$server_name` | Selected server name |
| `$server_addr` | Local address receiving the request |
| `$server_port` | Local port |

`$request_uri` and `$request` usually include query strings. If queries hold tokens, emails, or personal data, logging these raw variables leaks data. Use `$uri` or a redacted field when queries are unneeded.

### 6.2. Status and Size

| Variable | Meaning |
| --- | --- |
| `$status` | Final HTTP status returned by Nginx |
| `$request_length` | Total size of received request line, headers, and body |
| `$body_bytes_sent` | Response body bytes sent to client |
| `$bytes_sent` | Total bytes sent to client, including headers |
| `$request_completion` | `OK` when request completed, empty string if incomplete |

Do not infer that `body_bytes_sent` equals the upstream response size; Nginx may compress, cache, alter, or partially send responses.

### 6.3. Request and Upstream Timing

| Variable | Meaning |
| --- | --- |
| `$request_time` | Elapsed time from Nginx reading first client byte to sending response and writing access log |
| `$upstream_connect_time` | Time to establish connection to upstream; with HTTPS upstream may include TLS handshake |
| `$upstream_header_time` | Time until response headers are received from upstream |
| `$upstream_response_time` | Time to receive response from upstream |

`$request_time` includes reading the request from the client and sending the response to the client. It is not purely backend execution time. `$upstream_response_time` helps assess upstreams yet does not capture full end-to-end experience.

Do not take `$request_time - $upstream_response_time` as the exact time of a single specific layer. It serves only as a directional clue because uploads, buffering, response transfers, retries, and other hops contribute to total time.

### 6.4. Upstream Variables

| Variable | Meaning |
| --- | --- |
| `$upstream_addr` | Address of attempted upstream server |
| `$upstream_status` | Status received from upstream |
| `$upstream_connect_time` | Connection time per upstream attempt |
| `$upstream_header_time` | Header receive time per attempt |
| `$upstream_response_time` | Response duration per attempt |
| `$upstream_cache_status` | Upstream cache status such as `HIT`, `MISS`, `BYPASS`, `EXPIRED`, `STALE`, or `UPDATING` |

If a request does not hit an upstream, upstream variables can be hyphens or empty depending on the variable and situation. For example, a cache HIT or a request rejected before `proxy_pass` has no application upstream attempt.

### 6.5. Connection Variables

- `$connection`: connection serial number.
- `$connection_requests`: request count on the connection.
- `$remote_addr`: peer address seen by Nginx after Real IP processing if configured.
- `$realip_remote_addr`: original peer address before the Real IP module updated `$remote_addr`.
- `$proxy_protocol_addr`: client address obtained from PROXY protocol if configured.

Using `remote_addr` depends on trust boundaries. If Nginx sits behind a load balancer without Real IP configured, its value will be the load balancer's address.

## 7. Reading Multiple Upstream Attempts and Retries

### 7.1. One Request Can Try Multiple Servers

When an upstream group contains multiple servers and `proxy_next_upstream` enables retries, one request can hit multiple backends before finishing.

Example:

```nginx
upstream app_pool {
    server 10.0.0.21:8080;
    server 10.0.0.22:8080;
}

location / {
    proxy_next_upstream error timeout http_502 http_503;
    proxy_next_upstream_tries 2;
    proxy_pass http://app_pool;
}
```

An attempt may fail due to a connect error or timeout; Nginx tries another server if retry conditions match and the request remains retryable.

### 7.2. Upstream Values Recorded as Strings

When multiple upstream attempts happen, variables like `$upstream_addr`, `$upstream_status`, `$upstream_connect_time`, and `$upstream_response_time` contain multiple ordered values.

Illustrative example:

```text
upstream_addr:          10.0.0.21:8080, 10.0.0.22:8080
upstream_status:        502, 200
upstream_connect_time:  0.001, 0.002
upstream_header_time:   -, 0.015
upstream_response_time: 0.001, 0.034
```

How to read:

1. Nginx tries the first server.
2. First attempt fails and produces status 502.
3. Nginx tries the second server.
4. Second attempt returns 200.
5. Final status received by the client is 200.

Actual values depend on error type and Nginx version. Commas separate attempts within the same upstream group. Colons separate upstream groups when a request undergoes an internal redirect to a different group. Read fields together in exact order rather than taking only the final value.

### 7.3. Retries Can Mask Backend Errors

If a request eventually succeeds after retrying, a dashboard checking only status 200 misses that the first server regularly fails. Monitor:

- Attempts per request.
- Percentage of requests with retries.
- Status and timing of each attempt.
- Upstream servers experiencing frequent connect failures.
- Differences between final status and earlier statuses.

A backend may be unhealthy even while clients still receive successful responses.

### 7.4. Retries Are Not Always Safe

Retrying a write request can execute the operation twice if the backend already processed it before the response was lost. For `POST` or non-idempotent operations, carefully weigh retry conditions, idempotency keys, and application semantics.

Nginx provides retry conditions and options governing non-idempotent requests; consult the proxy module docs for your running version. Never enable broad retries just to hide 5xx counts on dashboards.

## 8. JSON Logs Across Multiple Proxy Layers

### 8.1. Why Use Structured Logs?

Free-form text logs are easy to eyeball yet hard to query consistently. JSON lets log platforms filter by field:

- `request_id`
- `timestamp`
- `host`
- `method`
- `uri`
- `status`
- `request_time`
- `upstream_addr`
- `upstream_status`
- `upstream_response_time`
- `node_id`

Use matching field names across edge and gateway so dashboards can compare directly. `request_id` must match across hops.

### 8.2. JSON log_format Example

```nginx
http {
    log_format trace_json escape=json
        '{'
          '"time":"$time_iso8601",'
          '"request_id":"$request_id",'
          '"connection":"$connection",'
          '"connection_requests":"$connection_requests",'
          '"remote_addr":"$remote_addr",'
          '"host":"$host",'
          '"method":"$request_method",'
          '"uri":"$uri",'
          '"status":$status,'
          '"request_time":$request_time,'
          '"request_length":$request_length,'
          '"body_bytes_sent":$body_bytes_sent,'
          '"upstream_addr":"$upstream_addr",'
          '"upstream_status":"$upstream_status",'
          '"upstream_connect_time":"$upstream_connect_time",'
          '"upstream_header_time":"$upstream_header_time",'
          '"upstream_response_time":"$upstream_response_time",'
          '"upstream_cache_status":"$upstream_cache_status"'
        '}';

    access_log /var/log/nginx/trace-access.json trace_json;
}
```

The `escape=json` directive escapes special characters needed to keep JSON strings valid. Available since Nginx 1.11.8; check version if running an older release.

Fields without upstreams are logged as empty strings or hyphens depending on the variable. In the example, upstream fields are enclosed in quotes so logs stay valid JSON even when values are `"-"`.

### 8.3. Why Log URI Without Query Strings by Default?

The example uses `$uri` instead of `$request_uri` or `$request`. Query strings can contain:

- Access tokens.
- Emails or phone numbers.
- Password reset codes.
- Sensitive search terms.
- Internal identifiers.
- User-submitted data.

If an investigation requires queries, selectively allowlist or redact parameters before logging. `escape=json` handles JSON syntax only—it does not hide sensitive data.

### 8.4. Identifying Nodes

In multi-instance Nginx deployments, add a static node ID or one injected by deployment configuration:

```nginx
log_format trace_json escape=json
    '{"node":"edge-a","request_id":"$request_id",'
    '"status":$status,"request_time":$request_time}';
```

In production, node IDs should be managed by deployment systems or consistent configuration variables. Never use client-sent hostnames to identify nodes.

### 8.5. Access Logs Can Appear Delayed

Nginx normally writes access logs when requests complete. For WebSockets, gRPC streaming, or long downloads, log lines appear only after connections close.

If access logs use buffering, entries may flush periodically or when buffers fill. When investigating in-flight requests, inspect active connections, error logs, upstream metrics, or tracing rather than waiting for access log entries.

## 9. Logging Subrequests and Internal Mechanisms

### 9.1. Subrequests Are Not New Client Hops

Nginx can spawn subrequests for mechanisms like `auth_request`, `mirror`, or internal processing. Subrequests run inside the same request context with their own URIs and purposes.

For example, original request `/private/report` may spawn subrequest `/_auth` before proxying to the application. If the auth service rejects it, the application never receives the original request.

### 9.2. Enabling log_subrequest

By default, subrequests do not produce separate access log entries in many setups. This can be enabled:

```nginx
http {
    log_subrequest on;
}
```

When enabled, a single request can emit multiple log lines: one for the main request and one per subrequest. Use request ID along with URI, status, and related fields to distinguish them.

Do not enable `log_subrequest` broadly without considering log volume. Endpoints spawning many subrequests can multiply log line counts.

### 9.3. Caching Can End the Journey Early

If proxy cache returns a `HIT`, a proxy can serve the request without calling the application upstream. Log `$upstream_cache_status` to distinguish:

- `HIT`: response served from cache.
- `MISS`: no matching entry, fetched from upstream.
- `BYPASS`: cache bypassed per condition.
- `EXPIRED`/`STALE`/`UPDATING`: freshness and cache-revalidation states.

Check documentation and supported values for your running Nginx version.

### 9.4. Auth and Rate Limiting Also Affect Routing

Requests can be blocked before the application by `auth_request` or `limit_req`. When no application upstream appears, check access logs, status, error logs, and subrequest logs if enabled.

Never conclude the backend is dead merely because the request ID is missing from application logs; the request may never have been forwarded to the backend.

## 10. Measuring Timings and Finding the Slow Hop

### 10.1. Example Timing Chain

Suppose one request shows these metrics:

| Layer | Observed duration |
| --- | ---: |
| Edge `request_time` | 0.180 s |
| Edge `upstream_response_time` | 0.150 s |
| Gateway `request_time` | 0.145 s |
| Gateway `upstream_response_time` | 0.110 s |
| Application processing | 0.095 s |

These numbers illustrate how to read layers. Do not sum all values to compute end-to-end latency because nested layer timings overlap.

Edge `upstream_response_time` measures how long the edge waited on the gateway. Gateway `upstream_response_time` measures how long the gateway waited on the application. Application processing can be recorded in app logs. Together these measurements pinpoint roughly which layer is slow.

### 10.2. Interpreting Connect/Header/Response Times

- High connect time: possible network latency, SYN retries, DNS resolution, or TLS handshake to upstream.
- High header time yet low connect time: upstream accepted the connection yet processed slowly before sending headers.
- Response time much higher than header time: body generated/transferred slowly, slow upstream streaming, or large response.
- High `request_time` yet low upstream time: check client upload/download time, buffering, or other Nginx stages.
- Multiple attempts: one server failed and Nginx retried, increasing total request duration.

Compare timing variables against application metrics and network telemetry.

### 10.3. Analyzing 499, 502, 503, and 504

| Status | Common meaning | What to check |
| --- | --- | --- |
| 499 | Client closed connection before Nginx finished | Client timeout, browser cancellation, downstream latency |
| 502 | Bad Gateway | Connect refused, upstream reset, invalid response |
| 503 | Service Unavailable | No usable upstream or policy/service rejection |
| 504 | Gateway Timeout | Upstream failed to respond within timeout |
| 429 | Too Many Requests | `limit_req` or rate-limit service |
| 401/403 | Authentication/authorization denied | Auth service, policy, credentials |

499 is an internal Nginx code commonly seen in logs, not a standard status guaranteed to reach the client. A 499 request may still have been processed by the backend if the client disconnected after the backend started work.

### 10.4. Do Not Increase Timeouts Before Finding Root Cause

When hitting 504, raising `proxy_read_timeout` may simply make requests hang longer. Check first:

1. Upstream connect time.
2. Upstream header time.
3. Application processing time.
4. Dependency/database latency.
5. Request/response body size.
6. Retries and queues.
7. Timeouts across client, edge, gateway, and backend.

Timeouts must align with end-to-end goals. If the edge timeout is shorter than the gateway's, the edge closes the request while the gateway/backend continue working.

## 11. Protecting Logs and Correlation Metadata

### 11.1. Do Not Log Credentials

Avoid logging directly:

- `Authorization` headers.
- Cookies or session IDs.
- Raw API keys.
- Passwords or reset tokens.
- Request bodies containing personal data.
- Query strings containing secrets.

Log only metadata needed for investigation. If user linkage is required, log a verified subject ID or a hash per internal policy.

### 11.2. Correlation IDs Are Not Secrets

Request IDs should not encode tokens, usernames, or personal info. They may be returned to clients and appear in many logs. Use random IDs without embedding identifying data.

Never treat request IDs as proof of authentication or authorization. Users can see IDs in responses without gaining any privileges.

### 11.3. Trust Boundaries for X-Request-ID

- Public edge mints fresh IDs and overwrites client headers.
- Gateways accept IDs only from trusted edges/networks.
- Internal proxies preserve source-validated IDs.
- Backends trust requests only from controlled gateways.
- When IDs are malformed or missing, log the fallback and generate a fresh ID at that hop.

If clients can reach the gateway directly, they can inject arbitrary IDs and confuse log queries. Firewalls, private listeners, or mTLS enforce trust boundaries.

### 11.4. Access Permissions and Retention

Logs can contain IPs, URIs, hosts, statuses, and operational metadata. Ensure:

- File read permissions follow appropriate operations groups.
- Centralized log platforms enforce RBAC.
- Retention complies with legal and operational needs.
- Rotation and storage quotas exist.
- Encryption in transit and at rest where appropriate.
- Log access auditing.
- Redaction before sharing externally.

### 11.5. Never Leave Debug Logs Enabled Indefinitely

Debug logs generate high volume and may contain sensitive details. Enable for limited windows on targeted nodes and requests; disable once sufficient evidence is collected.

## 12. Lab: Tracing a Request Across Two Nginx Instances and a Backend

This lab uses Linux, two Nginx processes, and a Node.js application. All three listeners bind strictly to loopback so no test services are exposed externally.

### 12.1. Topology and Ports

```text
curl
 |
 | Host: trace.lab.test
 v
Edge NGINX 127.0.0.1:18087
 |  creates X-Request-ID
 |  edge-access.json
 |
 v
Gateway NGINX 127.0.0.1:18088
 |  preserves X-Request-ID
 |  gateway-access.json
 |
 v
Node.js 127.0.0.1:3207
    application log
```

| Component | Address/file |
| --- | --- |
| Edge Nginx | `127.0.0.1:18087` |
| Gateway Nginx | `127.0.0.1:18088` |
| Node.js backend | `127.0.0.1:3207` |
| Edge access log | `/tmp/nginx-trace-edge-access.json` |
| Gateway access log | `/tmp/nginx-trace-gateway-access.json` |
| Error logs | `/tmp/nginx-trace-*-error.log` |

### 12.2. Create Lab Directory

```bash
mkdir -p /tmp/nginx-trace
```

Use a dedicated directory to store lab PIDs and logs. Never edit production Nginx configuration files.

### 12.3. Create Node.js Backend

Create `/tmp/nginx-trace/app.js`:

```javascript
const http = require("node:http");

const server = http.createServer((req, res) => {
  const url = new URL(req.url, "http://127.0.0.1");
  const requestId = req.headers["x-request-id"] || "-";
  const status = url.pathname === "/status/500" ? 500 : 200;
  const delayMs = url.pathname === "/slow" ? 700 : 0;

  setTimeout(() => {
    const record = {
      time: new Date().toISOString(),
      requestId,
      method: req.method,
      path: url.pathname,
      status,
      forwardedFor: req.headers["x-forwarded-for"] || null,
      forwardedProto: req.headers["x-forwarded-proto"] || null
    };

    console.log(JSON.stringify(record));

    res.writeHead(status, {
      "Content-Type": "application/json",
      "Cache-Control": "no-store",
      "X-Backend-Request-ID": requestId
    });

    res.end(JSON.stringify(record) + "\n");
  }, delayMs);
});

server.listen(3207, "127.0.0.1", () => {
  console.log("trace lab backend listening on 127.0.0.1:3207");
});
```

Start the backend:

```bash
node /tmp/nginx-trace/app.js
```

The backend logs one JSON line per request. `/slow` introduces a 700 ms delay; `/status/500` returns HTTP 500 to observe application-originated errors.

### 12.4. Configure Edge Nginx

Create `/tmp/nginx-trace/edge.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-trace-edge.pid;
error_log /tmp/nginx-trace-edge-error.log warn;

events {
    worker_connections 256;
}

http {
    log_format trace_json escape=json
        '{'
          '"time":"$time_iso8601",'
          '"request_id":"$request_id",'
          '"connection":"$connection",'
          '"connection_requests":"$connection_requests",'
          '"remote_addr":"$remote_addr",'
          '"host":"$host",'
          '"method":"$request_method",'
          '"uri":"$uri",'
          '"status":$status,'
          '"request_time":$request_time,'
          '"upstream_addr":"$upstream_addr",'
          '"upstream_status":"$upstream_status",'
          '"upstream_connect_time":"$upstream_connect_time",'
          '"upstream_header_time":"$upstream_header_time",'
          '"upstream_response_time":"$upstream_response_time"'
        '}';

    access_log /tmp/nginx-trace-edge-access.json trace_json;

    upstream gateway_backend {
        server 127.0.0.1:18088;
    }

    server {
        listen 127.0.0.1:18087;
        server_name trace.lab.test;

        location / {
            proxy_set_header Host $host;
            proxy_set_header X-Request-ID $request_id;
            proxy_set_header X-Forwarded-For $remote_addr;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Forwarded-Host $host;

            proxy_hide_header X-Request-ID;
            add_header X-Request-ID $request_id always;

            proxy_pass http://gateway_backend;
        }
    }
}
```

The edge mints a fresh request ID using `$request_id`. `X-Forwarded-For` is overwritten with the client address observed by the edge. If the edge sits behind a trusted load balancer in production, configure the Real IP module first so `$remote_addr` holds the verified client address.

### 12.5. Configure Gateway Nginx

Create `/tmp/nginx-trace/gateway.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-trace-gateway.pid;
error_log /tmp/nginx-trace-gateway-error.log warn;

events {
    worker_connections 256;
}

http {
    map $http_x_request_id $trace_id {
        "~^[0-9a-fA-F]{32}$" $http_x_request_id;
        default              $request_id;
    }

    log_format trace_json escape=json
        '{'
          '"time":"$time_iso8601",'
          '"request_id":"$trace_id",'
          '"received_request_id":"$http_x_request_id",'
          '"connection":"$connection",'
          '"remote_addr":"$remote_addr",'
          '"host":"$host",'
          '"method":"$request_method",'
          '"uri":"$uri",'
          '"status":$status,'
          '"request_time":$request_time,'
          '"upstream_addr":"$upstream_addr",'
          '"upstream_status":"$upstream_status",'
          '"upstream_connect_time":"$upstream_connect_time",'
          '"upstream_header_time":"$upstream_header_time",'
          '"upstream_response_time":"$upstream_response_time"'
        '}';

    access_log /tmp/nginx-trace-gateway-access.json trace_json;

    upstream app_backend {
        server 127.0.0.1:3207;
    }

    server {
        listen 127.0.0.1:18088;
        server_name trace.lab.test;

        location / {
            proxy_set_header Host $host;
            proxy_set_header X-Request-ID $trace_id;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $http_x_forwarded_proto;
            proxy_set_header X-Forwarded-Host $http_x_forwarded_host;

            add_header X-Request-ID $trace_id always;
            proxy_pass http://app_backend;
        }
    }
}
```

`map` validates the ID format received from the edge. In the lab, the gateway binds only to loopback; in production, restrict the gateway so only trusted edges can connect. `map` checks syntax, not sender authentication.

### 12.6. Validate and Start Nginx

Validate both configurations:

```bash
nginx -t -c /tmp/nginx-trace/edge.conf
nginx -t -c /tmp/nginx-trace/gateway.conf
```

If both succeed, start each master process:

```bash
nginx -c /tmp/nginx-trace/gateway.conf
nginx -c /tmp/nginx-trace/edge.conf
```

Verify listeners:

```bash
ss -lntp | grep -E '18087|18088|3207'
```

If your distribution's Nginx binary uses a different default prefix, you may need `-p` pointing to the lab directory or adjusted PID/log paths. Never overwrite production Nginx PIDs.

### 12.7. Send a Normal Request

Send a request through the edge:

```bash
curl --noproxy '*' -i \
  --resolve 'trace.lab.test:18087:127.0.0.1' \
  http://trace.lab.test:18087/hello
```

Expected:

- Client receives HTTP 200.
- Response includes header `X-Request-ID` with 32 hexadecimal characters.
- Gateway access log has the same `request_id`.
- Backend JSON log has the same `requestId`.
- Edge access log shows `upstream_addr` pointing to the gateway.
- Gateway access log shows `upstream_addr` pointing to the backend.

Note the ID from the response to find the same value across all three places.

### 12.8. Search Request ID Across Logs

View edge log:

```bash
cat /tmp/nginx-trace-edge-access.json
```

View gateway log:

```bash
cat /tmp/nginx-trace-gateway-access.json
```

The backend log appears in the terminal running Node.js. Use the request ID from the response to locate the same request across edge, gateway, and backend.

If `jq` is installed:

```bash
jq . /tmp/nginx-trace-edge-access.json
jq . /tmp/nginx-trace-gateway-access.json
```

`jq` confirms each line is valid JSON and helps filter fields by request ID.

### 12.9. Observe a Slow Request

Call `/slow`:

```bash
curl --noproxy '*' -i \
  --resolve 'trace.lab.test:18087:127.0.0.1' \
  http://trace.lab.test:18087/slow
```

Compare `request_time` at edge and gateway with `upstream_response_time`. The gateway waits ~700 ms on the backend; the edge waits on the gateway, so both values are close and must not be added together into an end-to-end sum.

### 12.10. Observe Application Returning 500

```bash
curl --noproxy '*' -i \
  --resolve 'trace.lab.test:18087:127.0.0.1' \
  http://trace.lab.test:18087/status/500
```

Expect status 500 in the application log, gateway access log, and edge access log. Upstream statuses on gateway and edge confirm the 500 originated downstream.

### 12.11. Simulate Unavailable Gateway

Stop the lab gateway:

```bash
nginx -s quit -c /tmp/nginx-trace/gateway.conf
```

Send another request through the edge:

```bash
curl --noproxy '*' -i \
  --resolve 'trace.lab.test:18087:127.0.0.1' \
  http://trace.lab.test:18087/hello
```

The edge returns 502 because it cannot reach the gateway. The edge error log records the connect failure; the gateway has no access log entry for this request because it never received it.

Restart the gateway after checking:

```bash
nginx -c /tmp/nginx-trace/gateway.conf
```

### 12.12. Clean Up Lab

Stop edge and gateway:

```bash
nginx -s quit -c /tmp/nginx-trace/edge.conf
nginx -s quit -c /tmp/nginx-trace/gateway.conf
```

Stop Node.js with `Ctrl+C` in the terminal running the backend. You may inspect logs before removing them when no longer needed. Delete only the lab `/tmp/nginx-trace` directory; never delete logs or PIDs of other services.

## 13. Workflow for Investigating a Real Request

### 13.1. Starting from Client-Provided ID

If a client reports an error and supplies `X-Request-ID`:

1. Validate ID format.
2. Search for the ID in the edge access log.
3. Determine timestamp, host, URI, status, and upstream at the edge.
4. Search for the same ID in the gateway access log.
5. Search for the same ID in the application log.
6. Check dependency logs/traces if the application called other services.

If the client has no ID, use timestamp, normalized client address, host, URI, and method to locate candidate requests. Then extract the request ID from the edge log.

### 13.2. Determining the Last Hop That Received the Request

| Observation | Investigation direction |
| --- | --- |
| Edge log present, no gateway log | Edge cache, local rejection, connect failure, or gateway never received request |
| Edge and gateway logs present, no app log | Gateway cache, auth/rate limit, different route, or upstream did not send request |
| App log present yet edge returns 502/504 | App may have processed, yet response did not return in time or connection broke |
| App 500 and proxy 500 | Investigate application stack trace and dependencies |
| Multiple upstream statuses | Check retries and attempted servers |
| Edge 200 yet no app log | Check cache HIT or proxy-generated response |

Do not draw conclusions solely from a missing log line; access logs might still be buffered or the request might still be in flight.

### 13.3. Comparing Statuses Across Hops

A request might show:

- Application status 500.
- Gateway status 500.
- Edge status 500.

This is an error forwarded across hops.

Another case:

- Application status 200.
- Gateway status 200.
- Edge status 499.

The client closed the connection before the edge finished delivering the response, even though the application succeeded. This matters especially for write operations: client retries may resubmit the same action.

### 13.4. Comparing Timings Per Hop

Line up timing fields side by side:

- Edge `request_time`.
- Edge `upstream_response_time`.
- Gateway `request_time`.
- Gateway `upstream_response_time`.
- Application processing time.
- Dependency span duration.

Spot the layer with an abnormal latency spike relative to baseline. If the application is fast yet gateway `upstream_header_time` is high, check connection setup or pre-header delays. If headers are fast yet `response_time` is long, inspect body streaming, payload size, and client read behavior.

### 13.5. Cross-Referencing Error Logs

Use:

- Request ID in the access log.
- Connection serial number.
- Timestamp.
- Remote address.
- Request URI.
- Upstream address.
- Error message such as `connect failed` or `timed out`.

Error logs may not record request IDs. In that case, the connection serial in the access log links to the `*N` tag in error logs of the same instance.

### 13.6. Checking Retries and Caching

If the final status succeeded yet latency is high:

- Check whether upstream status shows multiple attempts.
- Check whether `upstream_addr` shows multiple addresses.
- Check `upstream_connect_time` and `response_time` for each attempt.
- Check cache status.
- Check whether the request transitioned to another upstream group after an internal redirect.

On a cache HIT, the application will not appear in logs. On a cache MISS, the request typically proceeds to the upstream to fetch a response.

## 14. Diagnosing Common Issues

| Symptom | Possible cause | Check |
| --- | --- | --- |
| Each proxy logs a different request ID | A hop generates a fresh `$request_id` instead of preserving header | `proxy_set_header`, log fields at each hop |
| ID missing at gateway | Edge did not pass header or gateway did not receive request | Edge upstream status, network, and gateway listener |
| Backend lacks request ID | Gateway did not forward header or app reads wrong header name | `X-Request-ID` header and app log |
| Client sends arbitrary IDs polluting logs | Edge trusts client-sent header | Overwrite `X-Request-ID` with `$request_id` |
| `X-Forwarded-For` contains spoofed IPs | Edge preserves untrusted client header | Real IP trust CIDR and edge config |
| Edge 502, gateway has no log | Edge cannot reach gateway | Edge error log, `upstream_addr`/`connect_time` |
| Gateway 502, app has no log | Gateway cannot reach application | Gateway error log and upstream health |
| 504 yet app logged success | Response did not return before timeout or client/proxy closed early | Timeouts across hops, app completion time |
| 499 at edge | Client closed connection | Client timeout/cancellation, downstream latency |
| 500 across all proxies | Application or upstream returned 500 | Upstream status and application stack trace |
| 200 yet slow request | Retries, slow upstream, large response, or slow client | Upstream time variables and `request_time` |
| Missing `upstream_addr` | Request never hit upstream or handled at proxy | Cache status, auth, rate limit, local return |
| JSON log parse errors | Improper escaping or malformed manual JSON formatting | `escape=json`, braces, and field quotes |
| Logs contain tokens/cookies | Logging `$request`, queries, or sensitive headers | Redaction, log format, and access policies |
| Single request has multiple access log lines | Subrequests logged or multiple locations/hops | `log_subrequest`, URI, and request ID |
| No log for an active request | Access log writes only upon completion or buffer unflushed | Error log, active connections, log buffering |
| HTTP/2 requests share connection ID | Multiple streams share one connection | Use distinct request ID per request |
| Retries mask backend failures | Early attempt failed, later attempt succeeded | Multi-value `upstream_status` and `upstream_addr` strings |
| Wrong TLS scheme seen at backend | Gateway uses internal `$scheme` instead of trusted forwarded proto | `X-Forwarded-Proto` across each hop |
| Debug logs too huge | Debug enabled across many connections | `--with-debug`, `debug_connection`, and duration |

### 14.1. Quick Investigation Checklist

1. Obtain request ID and timestamp.
2. Search the edge access log.
3. Check status, `request_time`, and upstream fields.
4. Search the same ID at the gateway.
5. Compare incoming request ID with forwarded ID.
6. Search the application log.
7. Read the error log by timestamp and connection serial.
8. Inspect retry, cache, auth, and rate-limit decisions.
9. Compare per-hop latency.
10. Verify forwarded headers and trust boundaries.
11. Confirm logs contain no credentials.
12. Document conclusions, evidence, and next actions.

### 14.2. Commands to Check Configuration and Logs

```bash
sudo nginx -t
sudo nginx -T
sudo nginx -V 2>&1
sudo tail -n 100 /var/log/nginx/access.log
sudo tail -n 100 /var/log/nginx/error.log
sudo grep 'REQUEST_ID_VALUE' /var/log/nginx/trace-access.json
```

Replace `REQUEST_ID_VALUE` and file paths for your environment. `nginx -T` can contain internal configurations; access/error logs can contain sensitive data and must be reviewed before sharing.

## 15. End-to-End Logging Operational Principles

### 15.1. Standardize Schemas

Use identical field names across edge, gateway, and application:

- `timestamp`
- `request_id`
- `node`
- `host`
- `method`
- `uri`
- `status`
- `request_time`
- `upstream_addr`
- `upstream_status`
- `upstream_response_time`

Applications can add operation, route template, verified user subject, and dependency duration. Avoid using divergent schemas per service when standardization is possible.

### 15.2. Preserve ID Across All Hops

- Edge mints the ID and overwrites client headers.
- Internal proxies preserve the ID.
- Applications read the ID from the header and log it.
- Responses may return the ID to clients.
- Internal retries keep the same request ID because it remains one logical origin request.
- A new client request normally gets a new ID.

### 15.3. Record Node and Upstream

Node IDs distinguish replicas. Upstream address/status show which server the proxy picked and how each attempt fared.

Never log only the final status; retain upstream fields to spot retries or unstable backends.

### 15.4. Synchronize Clocks

Machines must sync time via NTP or an equivalent mechanism. If clocks drift, sorting logs by timestamp fails even when request IDs match.

Request ID remains the primary join key; timestamps establish ordering and duration. Never rely solely on timestamps to stitch requests under high traffic.

### 15.5. Monitor the Log Pipeline

Watch:

- Log shipper queues and dropped events.
- File descriptors and disk usage.
- Rotation/retention.
- Ingestion lag at the log platform.
- JSON parse errors.
- Empty `request_id` fields.
- Percentage of requests missing application logs.
- Request count mismatches across hops.

A request may finish yet not appear in search tools due to log pipeline lag. Distinguish request processing failures from log transport failures.

### 15.6. Combine Logs, Metrics, and Traces

- **Logs:** describe specific events and context.
- **Metrics:** show trends and rates across request populations.
- **Traces:** expose timings and span relationships across distributed paths.

Request IDs link logs; `traceparent`/trace IDs link traces. All three telemetry pillars complement one another.

## 16. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| Every proxy should generate its own request ID | Hops of the same request should keep one correlation ID |
| `$request_id` is sent to upstreams automatically | Must configure `proxy_set_header` to pass it |
| Request ID is a user ID or session ID | Request ID identifies a single request processing cycle |
| Request ID is a distributed trace | It only links logs; traces require spans/context |
| `$connection` is a cross-proxy ID | It is meaningful only within one Nginx instance |
| 200 at edge proves the application ran | Edge may have served cache or generated the response |
| Missing app log proves the app crashed | Request may have been blocked/cached before reaching app |
| `$request_time` is backend processing time | It includes receiving request and sending response at Nginx |
| `$upstream_response_time` is full end-to-end latency | It measures only upstream handling/response |
| Only the final upstream status matters | Earlier attempts may contain failures before retry succeeded |
| Error logs always contain request ID | Default lacks custom access log fields; use connection serial and timestamp to correlate |
| `escape=json` redacts sensitive data | It escapes JSON syntax only, never masking tokens/cookies |
| `X-Forwarded-For` is always the true IP | Trust chains only from verified proxies |
| HTTP/2 has one connection so one request ID suffices | Each request/stream requires its own correlation ID |
| Access logs appear as soon as a request starts | Usually written upon completion; buffering can delay further |
| Retries always improve reliability | Retries can mask failures and repeat non-idempotent operations |
| Missing `upstream_addr` means upstream is broken | Request may not have needed upstream or got cached/local response |
| Increasing timeouts always fixes 504 | Locate the slow hop/dependency before altering timeouts |

## 17. Practice Exercises

### Exercise 1 — Draw the Request Path

Draw a request traversing Edge Nginx, Gateway Nginx, and Application. Mark where the request ID is generated, where it is preserved, and where access logs are written.

### Exercise 2 — Distinguish Request ID and Connection ID

One HTTP/2 connection carries 20 request streams. Explain the relationship among `$connection`, `$connection_requests`, and `$request_id`.

### Exercise 3 — Propagate ID Across Proxies

Write an edge config generating `X-Request-ID` with `$request_id` and a gateway forwarding the received ID. Explain why the edge must overwrite client headers.

### Exercise 4 — Design a JSON Access Log

Create a log format with timestamp, request ID, node, method, URI, status, `request_time`, and upstream timings. Identify fields that could expose sensitive data.

### Exercise 5 — Analyze Retries

A log shows `upstream_status` of `502, 200` and `upstream_addr` listing two servers. Explain attempt order and why final status can be 200 even though one backend failed.

### Exercise 6 — Pinpoint the Hop Causing 504

Edge `request_time` is 3 s, edge `upstream_response_time` is 2.8 s, and gateway `upstream_response_time` is 2.7 s. Propose an order for checking gateway, application, and dependencies.

### Exercise 7 — Investigate 499

The application recorded the operation as complete, yet the edge log shows 499. Explain a plausible scenario and the risk when a client retries a write operation.

### Exercise 8 — Distinguish Cache from Backend

Edge returns 200 while the application has no log. Use `upstream_cache_status` and upstream fields to determine whether the request was served from cache.

### Exercise 9 — Correlate Error Logs

The access log shows `connection=123` and a specific request ID. The error log has `*123 upstream timed out`. Explain how to link the two records and the limitations of this method.

### Exercise 10 — Protect Metadata

Design trust boundaries for `X-Request-ID`, `X-Forwarded-For`, and `X-Forwarded-Proto` when a load balancer sits in front of Edge Nginx.

### Exercise 11 — Distinguish Logs and Traces

Explain why a single request ID is insufficient to measure per-service durations. Propose how to combine log correlation with W3C trace context/OpenTelemetry.

### Exercise 12 — Run the Lab

Stand up two Nginx instances and a Node.js backend. Send `/hello`, `/slow`, and `/status/500` requests. Find the matching request ID at edge, gateway, and backend; compare statuses and latencies.

### Acceptance Criteria

- Accurately explains request flow across multiple proxies.
- Generates request ID at the edge and forwards the same ID through gateway/backend.
- Distinguishes request ID, connection ID, and distributed tracing.
- Configures JSON access logs and error logs in appropriate contexts.
- Correctly reads `request_time` and upstream timing/status variables.
- Analyzes retries, caching, subrequests, and requests blocked before reaching the application.
- Uses connection serial numbers to cross-reference error logs when needed.
- Protects forwarded headers and sensitive data.
- Completes the lab and locates the same ID across logs.
- Proposes an investigation workflow for 499, 502, 504, and upstream latency.

## 18. Official References

- [NGINX Log Module](https://nginx.org/en/docs/http/ngx_http_log_module.html): `log_format`, `access_log`, `escape=json`, and `log_subrequest`.
- [NGINX Core Module](https://nginx.org/en/docs/ngx_core_module.html): `error_log` and core variables.
- [NGINX HTTP Proxy Module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): `proxy_set_header`, `proxy_next_upstream`, and upstream variables.
- [NGINX Upstream Module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html): upstream groups, server selection, and shared upstream behavior.
- [NGINX Real IP Module](https://nginx.org/en/docs/http/ngx_http_realip_module.html): trusted proxies and client addresses.
- [NGINX Embedded Variables](https://nginx.org/en/docs/varindex.html): list of variables including `request_id`, `request_time`, and upstream timings.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): `traceparent` and `tracestate`.
- [OpenTelemetry Documentation](https://opentelemetry.io/docs/): logs, metrics, and distributed traces.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): semantics of HTTP statuses and requests/responses.
