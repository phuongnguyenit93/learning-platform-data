# Distinguishing Request and Upstream Timing Variables in Nginx

When investigating a slow request through Nginx, looking only at the HTTP status or total duration is not enough. Nginx provides timing variables to separate edge and backend processing: `$request_time`, `$upstream_connect_time`, `$upstream_header_time`, and `$upstream_response_time`.

These four variables measure different intervals. `$request_time` spans the request lifecycle at Nginx from reading the first byte of the request until writing the access log after sending the last byte of the response to the client. The three `$upstream_*` variables describe each Nginx interaction with an upstream: establishing the connection, receiving response headers, and receiving the full response. They help pinpoint whether latency lies in the client, the network path to the backend, the backend generating headers, or response transfer.

This lesson belongs to the **Logs** chapter of the **NETWORK_PROXY_NGINX** module. You will read these variables in access logs, understand how they relate to one another, analyze multi-upstream retry cases, examine the effects of request/response buffering and caching, and use metrics to isolate causes of slowness.

After this lesson, you will be able to:

- Explain the start and end points of each timing variable.
- Distinguish total request processing time from single upstream attempt time.
- Read connect time, header time, and full response time.
- Analyze multi-attempt values separated by commas or colons.
- Understand the impact of uploads, downloads, buffering, keepalive, and retries.
- Configure access logs to record timing variables without exposing sensitive data.
- Read a log line and determine an appropriate investigation path.
- Compare Nginx metrics with client-side timing without confusing the two measurement boundaries.

## 1. What Do the Four Timing Variables Measure?

### 1.1. `$request_time` — full request time at Nginx

`$request_time` is the total request processing time at Nginx, measured in seconds with millisecond resolution. Measurement starts when Nginx reads the first byte of the request from the client and ends when the access log is written after the last byte of the response has been sent to the client.

Accordingly, this variable can include:
- Time for Nginx to receive request headers and request body from the client.
- Internal processing and location selection time.
- Time waiting, connecting, and exchanging data with an upstream if applicable.
- Time for Nginx to send the response back to the client.
- Delays caused by a client sending the request slowly or receiving the response slowly.

`$request_time` does not include client DNS lookup, TCP connect, or TLS handshake before sending the HTTP request. It starts when Nginx reads the first request byte. If a client experiences slow page loads due to establishing the connection to Nginx, client-side timing can be higher than `request_time`.

### 1.2. `$upstream_connect_time` — upstream connection setup time

`$upstream_connect_time` records the time Nginx spends establishing a connection with an upstream server, in seconds with millisecond resolution. If the upstream connection uses SSL/TLS, the TLS handshake time between Nginx and the upstream is included in this variable.

This variable helps investigate:
- The network path from Nginx to the backend.
- TCP handshake and the backend's ability to accept connections.
- Firewalls, routing, listen backlogs, or an upstream overloaded when accepting connections.
- TLS handshakes when Nginx connects over HTTPS to an upstream.

This is the **Nginx → upstream** connection time, not the TLS handshake between browser and Nginx. If clients connect over HTTPS while Nginx proxies to the backend over HTTP, client TLS is not included in `$upstream_connect_time`.

### 1.3. `$upstream_header_time` — upstream response header receive time

`$upstream_header_time` records the time from the start of an upstream attempt until Nginx receives the complete response headers from the upstream. The value is in seconds with millisecond resolution.

This interval includes establishing the connection, sending the request to the upstream, and waiting for the upstream to return response headers. Therefore, it is not pure application CPU time.

If connect time is low but header time is high, the upstream likely accepts connections quickly but takes a long time before sending headers. Causes may include:
- Application business logic or slow database queries.
- Backend waiting on queues, locks, or dependent services.
- A large request body that must be sent to the upstream.
- Slow network or slow request/response header transmission at the upstream.

### 1.4. `$upstream_response_time` — full upstream response receive time

`$upstream_response_time` records the duration of an upstream attempt from the start of the attempt until Nginx receives the entire response from the upstream, in seconds with millisecond resolution.

Measurement includes connection setup, request exchange, waiting for response headers, and reading the response body. When an upstream returns headers quickly but the body is large or streamed slowly, `$upstream_response_time` can be significantly larger than `$upstream_header_time`.

This variable measures Nginx receiving the response from the upstream. It does not necessarily include the entire time Nginx spends sending that response to the client, especially when response buffering is enabled.

### 1.5. Quick Comparison Table

| Variable | Start point | End point | Scope |
|---|---|---|---|
| `$request_time` | Nginx reads first byte from client | Writes access log after sending last byte to client | Whole request at Nginx |
| `$upstream_connect_time` | Upstream attempt starts | Upstream connection established | Connection to upstream, including upstream TLS handshake if any |
| `$upstream_header_time` | Upstream attempt starts | Full upstream response headers received | Connect, send request, and wait for headers |
| `$upstream_response_time` | Upstream attempt starts | Full upstream response received | Entire attempt to upstream |

Upstream variables are recorded per upstream attempt. If Nginx does not call an upstream—for instance serving static files or returning a cache HIT—upstream variables typically show a hyphen (`-`) or have no corresponding value in the log.

## 2. Understanding Relationships Between Timing Milestones

### 2.1. Timeline of a Typical Proxied Request

For a simple request without retries, visualize it as:

~~~text
Client                  Nginx                         Upstream
  |                       |                               |
  |---- request bytes --->|                               |
  |                       |---- connect ----------------->|
  |                       |<--- connection ready ---------|
  |                       |---- request ----------------->|
  |                       |<--- response headers ---------|
  |                       |<--- response body ------------|
  |<--- response bytes ---|                               |
  |                       |                               |
  |                 write access log                      |
  |                       |                               |

$request_time:
  |-------------------------------------------------------|

$upstream_connect_time:
                          |----|

$upstream_header_time:
                          |----------------|

$upstream_response_time:
                          |---------------------------|
~~~

This diagram is a conceptual model. In reality, the request body may be buffered before proxying or streamed concurrently to the upstream; the response may also be buffered before sending to the client. Thus, do not take a simple subtraction and attribute the entire difference to one specific component.

### 2.2. Upstream Milestones Are Cumulative

For a successful attempt:
- `$upstream_connect_time` measures connection setup.
- `$upstream_header_time` measures from attempt start until full headers are received.
- `$upstream_response_time` measures from attempt start until the full response is received.

Normally, connect time is part of header time, and header time is part of full response time. You can use the difference between header time and response time to estimate the phase of reading the body from upstream.

Example:

~~~text
upstream_connect_time  = 0.004
upstream_header_time   = 0.120
upstream_response_time = 0.620
~~~

How to read it:
- About 4 ms to establish the upstream connection.
- About 120 ms from attempt start until full response headers are received.
- About 620 ms from attempt start until the full response is received.
- The ~500 ms gap after receiving headers primarily reflects time spent receiving the response body from the upstream.

You cannot conclude the backend spent exactly 116 ms running code merely by subtracting connect time from header time. That interval also includes sending the request, backend processing, queues, database calls, and header transmission over the network.

### 2.3. Why Is request_time Usually Greater Than upstream_response_time?

`$request_time` starts earlier on the client side than the upstream attempt and ends after the response is sent back to the client. It can include time for:
- Client uploading the request body before Nginx starts proxying.
- Nginx request processing and internal redirects.
- Sending response data from Nginx to the client after the upstream has finished.
- A slow client receiving data or a high-latency client network.

Therefore, a high `request_time` while `upstream_response_time` is low can indicate time spent outside the upstream response phase. Check buffering, upload/download, and client networking before drawing conclusions.

### 2.4. Do Not Treat Subtractions as Exact Decompositions

Useful comparisons:
- `upstream_header_time - upstream_connect_time`: approximates time from connection established to receiving full response headers; can include sending the request and waiting on the application.
- `upstream_response_time - upstream_header_time`: approximates time spent receiving the response body after headers.
- `request_time - upstream_response_time`: time outside a given upstream attempt; can include client uploads, Nginx processing, and sending the response to the client.

Subtractions are only approximations for a simple single upstream attempt. When retries, internal redirects, request streaming, or multiple upstream groups occur, inspect each corresponding element and understand buffering configuration. Never subtract an arbitrary `upstream_response_time` value from total `request_time` and call it client download time.

## 3. Reading Timing in the Access Log

### 3.1. Creating a Custom log_format

You can define a format recording all four variables and upstream details:

~~~nginx
http {
    log_format upstream_timing
        'time=$time_iso8601 '
        'client=$remote_addr host=$host '
        'method=$request_method uri="$uri" '
        'status=$status bytes_sent=$body_bytes_sent '
        'request_time=$request_time '
        'upstream_addr="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'upstream_connect_time="$upstream_connect_time" '
        'upstream_header_time="$upstream_header_time" '
        'upstream_response_time="$upstream_response_time" '
        'cache="$upstream_cache_status"';

    access_log /var/log/nginx/upstream-timing.log upstream_timing;
}
~~~

`log_format` is declared in the `http` context. `access_log` can be placed in the appropriate context to apply to the desired server or location. If another access log format already exists, declare an extra custom format and enable it only on virtual hosts under investigation.

The example uses `$uri` instead of `$request` to avoid logging query strings that might contain emails, reset tokens, or sensitive data. Do not log `Authorization`, `Cookie`, session IDs, or request bodies in timing logs.

### 3.2. Example Successful Log Line

~~~text
time=2026-12-06T10:20:30+07:00 client=203.0.113.10 host=api.example.test method=GET uri="/v1/products" status=200 bytes_sent=4820 request_time=1.240 upstream_addr="10.0.0.11:8080" upstream_status="200" upstream_connect_time="0.004" upstream_header_time="0.120" upstream_response_time="0.620" cache="-"
~~~

Possible interpretation:
- Nginx processed the full request in about 1.240 seconds.
- Upstream connection completed in 4 ms.
- Response headers were received about 120 ms from the start of the upstream attempt.
- The entire upstream response was received after about 620 ms.
- The remaining time lies in phases outside the upstream attempt, such as client sending the request, Nginx processing, or sending the response to the client.

Do not assert that 620 ms is the backend's business execution time. It is the duration Nginx measured for the entire upstream attempt until receiving the complete response.

### 3.3. Hyphen Values

When no upstream is called, `$upstream_*` variables can show `-`. Typical cases:
- Nginx serves static files directly.
- The request is served from a proxy cache HIT.
- Nginx returns a redirect or internal error before proxying.
- The request is rejected in the access phase.

A hyphen `-` does not mean the upstream responded in 0 ms. It indicates there is no corresponding upstream value to measure. Log `$upstream_cache_status` as well to distinguish cache HIT, MISS, BYPASS, or other cache states.

### 3.4. Time Formatting and Precision

Timing variables use seconds with millisecond resolution. For example:
- `0.004` corresponds to about 4 ms.
- `0.120` corresponds to about 120 ms.
- `1.500` corresponds to about 1.5 seconds.

`0.000` is a measured duration rounded to millisecond resolution, not an indication that the request did not exist. Conversely, `-` indicates no corresponding timing value exists. When upstream keepalive reuses an existing connection, connect time can be `0.000` or near zero because Nginx does not need to perform a new TCP/TLS handshake.

These are durations measured at Nginx, not monotonic clock timestamps that can be directly added to timestamps from different machines. When correlating Nginx, backend, and database logs, synchronize system clocks (NTP) and distinguish event timestamps from per-layer durations.

## 4. Multiple Upstream Attempts, Retries, and Internal Redirects

### 4.1. A Request Can Call Multiple Upstreams

When the first upstream fails or times out, Nginx can try the next server if `proxy_next_upstream` allows it. A single request can therefore have multiple values for:
- `$upstream_addr`
- `$upstream_status`
- `$upstream_connect_time`
- `$upstream_header_time`
- `$upstream_response_time`

Values correspond to each upstream attempt and are typically separated by commas. Never assume each variable contains only a single number.

Example:

~~~text
upstream_addr="10.0.0.11:8080, 10.0.0.12:8080"
upstream_status="502, 200"
upstream_connect_time="0.002, 0.003"
upstream_header_time="-, 0.090"
upstream_response_time="0.015, 0.280"
~~~

How to read it:
- Nginx tried backend `10.0.0.11:8080` first, then tried `10.0.0.12:8080`.
- The first attempt ended with status 502; the second returned 200.
- Header time on the first attempt is `-` because no valid response header was received.
- The second attempt received headers after about 90 ms and finished the response after about 280 ms.

This is a formatting example; real figures depend on failure causes and Nginx version/configuration.

### 4.2. Aligning Lists Positionally

When reading a log line with multiple upstream attempts, pair elements at the same index:
- The first element of `upstream_addr` corresponds to the first element of `upstream_status` and the timing variables.
- The second element corresponds to the second attempt.
- Continue similarly for any remaining attempts.

Do not pair the first timing of one variable with the last status of another variable. Do not look only at the last value and conclude the first attempt had no issues; the first attempt may be the exact reason latency increased.

### 4.3. Colons and Multiple Upstream Groups

When a request traverses different upstream groups due to an internal redirect, Nginx can separate groups using a colon. Commas separate server attempts within the same group; colons separate upstream groups during processing.

General format example:

~~~text
upstream_addr="10.0.0.11:8080, 10.0.0.12:8080 : 10.0.1.20:9000"
upstream_status="502, 200 : 200"
upstream_response_time="0.010, 0.180 : 0.025"
~~~

This indicates multiple attempts in one group before the request was routed to a different upstream group. During analysis, preserve group boundaries rather than flattening the entire string into an undifferentiated list.

IPv6 addresses can contain colons inside the address itself. Therefore, do not write a naive parser that splits on every colon. Use a parser that understands Nginx log formatting and upstream address representations, or emit clearly structured logs.

### 4.4. Retries Can Increase request_time

Suppose the first upstream takes 800 ms before failing, and then Nginx switches to the second upstream and gets a response in 100 ms. The user sees the request take nearly a second or more even though the second backend processed fast.

When you see:
- Multiple addresses in `$upstream_addr`.
- An error status on an earlier attempt followed by a success status on a later attempt.
- Total `request_time` higher than the last successful attempt's duration.

Inspect retry policies, timeouts, and the health of each upstream. Retries improve success rates but can increase latency and backend load if retry counts are uncontrolled.

### 4.5. Do Not Confuse Retries with Multiple Client Requests

One access log line represents one request logged by Nginx. Multiple upstream values on that line usually reflect multiple attempts or multiple upstream groups for the same request, not multiple independent client requests.

Use a request ID/correlation ID when you need to trace a request across Nginx, the application, and downstream services. Avoid inferring correlation from IP and nearby timestamps since a single client can send multiple concurrent requests.

## 5. Buffering and Its Impact on Timing

### 5.1. Request Buffering

With `proxy_request_buffering on`, Nginx by default reads the request body from the client before sending the request to the upstream. Thus, body upload time is included in `$request_time` but happens before the upstream attempt starts.

For example, a client uploads a large file over a slow network:
- Nginx spends many seconds receiving the request body.
- After buffering finishes, Nginx sends the request to the upstream.
- The upstream processes fast and returns a response quickly.

Logs can show high `request_time` yet low upstream timings. This indicates a slow upload, not a slow backend.

With `proxy_request_buffering off`, Nginx forwards the request body to the upstream as it arrives. Client upload and upstream body transmission happen concurrently; consequently, measured intervals overlap and simple subtractions become even harder to interpret.

### 5.2. Response Buffering

With `proxy_buffering on`, Nginx by default reads the response from upstream into buffers or temporary files, then sends data to the client. If the client receives slowly, Nginx may continue sending the buffered response after it has already finished receiving from the upstream.

In that case:
- `$upstream_response_time` can finish earlier.
- `$request_time` keeps increasing while Nginx sends the response to the client.
- A large difference can point to a slow client, downstream network issues, or a large response.

With `proxy_buffering off`, Nginx streams the response to the client concurrently with reading from the upstream. If the client is slow, backpressure can prolong reading the upstream response and inflate `$upstream_response_time`.

### 5.3. Streaming and Long-Lived Responses

Long-polling endpoints, Server-Sent Events, large downloads, or streaming can keep requests open for a long time. If an upstream sends headers quickly but streams the body over several minutes:
- `$upstream_header_time` can be small.
- `$upstream_response_time` grows with the duration the upstream streams the body.
- `$request_time` grows until Nginx finishes sending the response or the request terminates.

For WebSockets, the initial request performs an HTTP upgrade; after upgrading, the connection lifecycle no longer behaves like a standard HTTP response. Do not use these four variables as a measure of WebSocket session duration. Use connection/session logs or dedicated metrics for WebSocket lifecycles.

### 5.4. Response Size and Slow Clients

If the response body is large, `$upstream_response_time` can be high because Nginx must receive a lot of data from the upstream. If downstream clients are slow, the effect on timings depends on response buffering and how Nginx transfers data.

During analysis, also inspect:
- `$body_bytes_sent`: body bytes sent to the client.
- `$request_length`: total size of request line, headers, and body received.
- `$request_completion`: whether the request completed.

Do not conclude a client is slow from high `request_time` alone; check response size, buffering, network, and upstream logs.

## 6. Caching and Requests Without an Upstream

### 6.1. Cache HIT Has No New Upstream Attempt

When proxy cache serves a `HIT`, Nginx can serve the response without calling the backend. In that case:
- `$request_time` still measures the total time Nginx spends processing and sending the response.
- `$upstream_*` variables may be hyphens or have no new upstream value.
- `$upstream_cache_status` reports the cache status if logged.

Example:

~~~text
status=200 request_time=0.006 upstream_addr="-" upstream_status="-" upstream_connect_time="-" upstream_header_time="-" upstream_response_time="-" cache="HIT"
~~~

This is a fast request served from cache, not an upstream responding in 0 ms.

### 6.2. Cache MISS, BYPASS, and EXPIRED

When cache is `MISS` or `EXPIRED`, Nginx typically calls the upstream to fetch the response; on `BYPASS`, cache lookup is skipped per policy. Therefore, upstream timings will appear.

Do not infer cache HIT solely because upstream timing is a hyphen. The request might have been answered directly by Nginx, rejected, or routed along another path. Log `$upstream_cache_status`, `$status`, and route information to be sure.

### 6.3. Static Files and Internal Responses

Static files read from disk by Nginx, internal redirects, or responses generated by `return` also have no upstream. Here, `$request_time` remains meaningful while upstream variables have no corresponding measurements.

If static content needs investigation, add appropriate logs for file paths, cache headers, file I/O, or storage systems. The four upstream variables do not replace filesystem or disk metrics.

## 7. Reading Logs to Isolate Slowness Causes

### 7.1. Symptom and Investigation Matrix

| Symptom | Possibilities to check | Next step |
|---|---|---|
| High `$upstream_connect_time` | Upstream TCP/TLS handshake, network, firewall, backlog, or slow backend accept | Check network path, upstream TLS, sockets, and backend logs |
| Low connect, high `$upstream_header_time` | Waiting to send request, queues, application processing, database, or dependencies | Check application traces, DB queries, and request body receive time |
| Low header, high `$upstream_response_time` | Large response body or slow upstream body streaming | Check payload size, streaming, disk/object storage, and throughput |
| Low upstream timing, high `$request_time` | Client upload, sending response to client, buffering, or non-upstream Nginx work | Check `request_length`, `body_bytes_sent`, buffering, and client network |
| Multiple upstream attempts, error then success | Retries or failover inflating total time | Check each address, status, timeout, and `proxy_next_upstream` config |
| All timings high | Multiple simultaneous bottlenecks or overloaded backend/network | Compare by route, upstream, timestamp, and system load |
| `$upstream_*` is a hyphen | No upstream attempt or no corresponding logged value | Check cache status, static routes, access denials, and internal redirects |

This is an investigative guide matrix, not an automatic diagnosis. A high value can have multiple causes; combine with application logs, network metrics, and load data.

### 7.2. High Connect Time

If connect time increases:
- Compare per upstream address to see which backend has the problem.
- Check TCP connectivity, routes, firewalls, security groups, and accept backlogs.
- If the upstream uses HTTPS, inspect TLS handshakes, certificate chains, and TLS settings.
- Check whether the backend is overloaded or exhausting file descriptors/sockets, slowing `accept`.
- Check whether retries happened to another server after connect failure.

Low connect time does not prove a backend is healthy. A backend may accept connections quickly yet process requests slowly; in that case, header time is the key signal.

### 7.3. High Header Time

If connect time is low yet header time is high, Nginx established the connection relatively quickly but waited a long time for complete response headers. Investigate:
- Route processing time inside the application.
- Worker queues, thread pools, or connection pools.
- Database queries, locks, and dependent service calls.
- Large request bodies or slow uploads to upstream.
- Whether the upstream sends headers in a streaming/chunked manner.

Use trace IDs to link Nginx logs with backend traces. If the backend only logs upon completion, request start and end timestamps inside the application help separate queue time from execution time.

### 7.4. High Response Time After Fast Headers

If header time is low yet response time is high, the upstream began returning the response early but took a long time for Nginx to receive the full body. Check:
- Is the response large?
- Is the backend reading data from disk, object storage, or external services?
- Is the backend streaming chunks with long pauses?
- Bandwidth and packet loss on the path between Nginx and upstream.
- Is buffering disabled or controlled by upstream headers?

If the response is small yet body receipt still takes long, check whether the backend flushes chunks, waits on events, or blocks while streaming.

### 7.5. High Request Time with Low Upstream Time

This is a pattern frequently misdiagnosed as a slow backend. Check:
- Client uploading a body slowly before Nginx initiates the upstream attempt.
- Client receiving the response slowly after Nginx buffers the upstream response.
- Large response body and low downstream bandwidth.
- TLS/network on the client side and proxies in front of Nginx.
- Client closing the connection early; look for statuses like 499 and related logs.
- Nginx handling redirects or content that does not hit an upstream.

`$request_time` does not measure browser DNS, TCP connect, or TLS handshake to Nginx. To measure full client-side experience, collect browser or client-tool timings.

## 8. Cross-Referencing with curl and Client-Side Metrics

### 8.1. Collecting Client-Side Timing

You can use `curl` to measure client-side milestones:

~~~bash
curl -sS -o /dev/null -w 'dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} first_byte=%{time_starttransfer} total=%{time_total}\n' https://api.example.test/v1/products
~~~

Values:
- `time_namelookup`: client DNS resolution time.
- `time_connect`: time until TCP connection to the server completes.
- `time_appconnect`: time until TLS handshake completes.
- `time_starttransfer`: time from curl start until the first byte of the response.
- `time_total`: total time for curl to complete the transfer.

Curl milestones are measured from the client and can include DNS, TCP, TLS, client-side proxies, or the Internet. They do not share the same starting point as Nginx's `$request_time` or `$upstream_header_time`.

### 8.2. Comparing Within Proper Scopes

When cross-referencing:
- Use Nginx access logs to measure request time after the first byte reaches Nginx.
- Use `curl`/browser to measure the client experience, including connect and TLS to the edge.
- Use backend traces to measure queues, application processing, database, and dependencies.
- Use system metrics to examine CPU, memory, network, disk, and connection pools.

If curl total is 2 seconds while Nginx `request_time` is 1 second, the gap may lie before Nginx received the request or in the client-to-edge connection. Inspect curl milestones and intermediate proxies before concluding.

### 8.3. Measuring p50, p95, and p99

Do not rely on a single sample request or an average value. Analyze timing distributions by:
- Route and HTTP method.
- Upstream address or upstream group.
- Status code and cache status.
- Request/response size.
- Client network/region if safe and valid data is available.
- Time windows before, during, and after incidents.

P50 describes typical performance; p95/p99 expose tail latency experienced by a subset of users. An upstream with good p50 yet very high p99 may be suffering from queuing, timeouts, or unstable retries.

Do not flatten retry elements into a single number and compute percentiles as if they were separate requests. First parse each request into ordered attempts, then generate metrics according to your analytical goal.

## 9. Workflow for Investigating a Slow Request

A repeatable workflow:

1. Find the access log entry by timestamp, route, status, and correlation ID.
2. Read `$request_time` to determine total time at Nginx.
3. Read `$upstream_addr` and `$upstream_status` to check for upstreams or retries.
4. Pair each `$upstream_connect_time`, `$upstream_header_time`, and `$upstream_response_time` in exact attempt order.
5. Identify which stage accounts for the largest share of time.
6. Check request length, body bytes sent, cache status, and buffering.
7. Correlate the correlation ID with backend and database traces/logs.
8. Inspect network/system metrics at the same timestamp.
9. Propose an evidence-based change, then compare p95/p99 before and after.

### 9.1. Example: Slow Backend Processing

Log:

~~~text
status=200 request_time=2.400 upstream_connect_time="0.003" upstream_header_time="2.100" upstream_response_time="2.180" upstream_status="200"
~~~

Connect is fast, but Nginx waited about 2.1 seconds from the start of the upstream attempt until receiving headers. This signals inspecting queue time and processing before the backend sent headers. The ~80 ms after headers to receive the rest of the body is relatively small in this example.

Next step is checking application traces, database queries, and dependencies. Do not blame the database unless traces or metrics prove it.

### 9.2. Example: Slow Client Receiving Response

Log:

~~~text
status=200 request_time=8.500 upstream_connect_time="0.002" upstream_header_time="0.050" upstream_response_time="0.300" bytes_sent=52428800
~~~

The upstream finished in about 300 ms, yet `request_time` is 8.5 seconds and roughly 50 MB was sent to the client. Nginx likely buffered the response and streamed it gradually to a slow client. Check proxy buffering, downstream bandwidth, client network, and actual byte counts.

If proxy buffering is off, a slow client can apply backpressure that also increases upstream response time. Inspect actual configuration before choosing a fix.

### 9.3. Example: Retries Increasing Latency

Log:

~~~text
status=200 request_time=1.050 upstream_addr="10.0.0.11:8080, 10.0.0.12:8080" upstream_status="504, 200" upstream_connect_time="0.002, 0.003" upstream_header_time="-, 0.080" upstream_response_time="0.810, 0.190"
~~~

The first attempt took about 810 ms and ended with 504; the second attempt succeeded in about 190 ms. The final response is 200, yet the user waited over a second. Investigate the first upstream, timeouts, retry policies, and whether retries are adding load to remaining servers.

## 10. Lab: Collecting and Analyzing Timings

### 10.1. Configure Access Log for the Lab

Create a custom log format in the `http` context:

~~~nginx
http {
    log_format upstream_timing
        'time=$time_iso8601 '
        'client=$remote_addr host=$host '
        'method=$request_method uri="$uri" '
        'status=$status bytes_sent=$body_bytes_sent '
        'request_length=$request_length '
        'request_time=$request_time '
        'upstream_addr="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'upstream_connect_time="$upstream_connect_time" '
        'upstream_header_time="$upstream_header_time" '
        'upstream_response_time="$upstream_response_time" '
        'cache="$upstream_cache_status"';

    access_log /var/log/nginx/upstream-timing.log upstream_timing;
}
~~~

Use the lab's hostname, upstream, and log path. If Nginx runs in a container, direct logs to stdout/stderr or a volume per your deployment pattern. Avoid logging query strings, tokens, cookies, or request bodies.

### 10.2. Prepare Endpoints with Different Behaviors

Use a test backend with at least these endpoints:
- `/fast`: returns small headers and body immediately.
- `/slow-header`: sleeps for a duration before sending response headers.
- `/large-body`: sends a large response body.
- `/stream`: sends a response in chunks with pauses between them.
- `/upload`: receives a large request body then returns a short response.

Run these endpoints in an isolated lab. Never introduce artificial delays or load tests against production APIs.

### 10.3. Send Requests and Record Timings

~~~bash
curl -sS -o /dev/null https://api.example.test/fast
curl -sS -o /dev/null https://api.example.test/slow-header
curl -sS -o /dev/null https://api.example.test/large-body
curl -sS -o /dev/null https://api.example.test/stream
curl -sS -o /dev/null -X POST --data-binary @sample.bin https://api.example.test/upload
~~~

After each request:
1. Locate the exact line in the access log.
2. Record `request_time` and the three upstream timings.
3. Cross-reference upstream address/status.
4. Record response size and request length.
5. Explain which stage produced most of the latency.

### 10.4. Compare Buffering

Run the upload endpoint with `proxy_request_buffering on` and then `off`. Compare `request_time` and upstream timings when the client uploads slowly. Note that streaming uploads can cause client body transfer and the upstream attempt to overlap.

Run the large-body endpoint with `proxy_buffering on` and then `off`. Use a slow receiver client or rate-limit download speed in the lab. Observe how `upstream_response_time` and `request_time` change.

Do not rely on a single run. Repeat with consistent payload sizes and network speeds, document the configuration used, and compare p50/p95.

### 10.5. Test Retries

Configure one lab upstream to intentionally return errors or fail to respond alongside a healthy upstream. With `proxy_next_upstream`, send requests and observe:
- Number of elements in `upstream_addr`/`upstream_status`.
- Corresponding timings for each attempt.
- Total `request_time`.
- Final status returned to the client.

Confirm retries actually trigger per policy. Never create infinite retry loops or point to failing upstreams that could impact other systems.

## 11. Common Mistakes When Reading Timings

| Misconception | Why it is wrong | Correct interpretation |
|---|---|---|
| `request_time` is backend processing time | It includes client upload, Nginx processing, and response delivery | Compare upstream timings and client timings |
| `upstream_connect_time` is browser TLS handshake | It measures Nginx's connection to upstream | Distinguish client-edge TLS from edge-upstream TLS |
| `upstream_header_time` is application CPU time | It includes connect, request send, and waiting for headers | Use backend traces to separate queue, app, and DB |
| `upstream_response_time` is time to finish sending to client | It measures Nginx receiving the response from upstream | Check `request_time` and buffering to assess downstream |
| A single upstream value always represents the whole request | Retries or internal redirects can create multiple values | Align each element across `upstream_addr`/`status` |
| A hyphen means 0 ms | There is no corresponding upstream timing | Check cache, static routes, and internal handling paths |
| `request_time - upstream_response_time` is download time | The gap can include uploads and other processing | Check `request_length`, `body_bytes_sent`, and buffering |
| Looking only at averages is enough | Tail latency can be hidden | Track p50, p95, p99 by route/upstream |
| Retries always make requests faster and more reliable | Retries can increase latency and load | Inspect each attempt, timeouts, and retry policy |
| Slow clients always increase `upstream_response_time` | With buffering enabled, Nginx can finish reading upstream before finishing client delivery | Check `proxy_buffering` and response flow |

### 11.1. Verify Configuration and Version

~~~bash
sudo nginx -t
sudo nginx -T
nginx -V
~~~

`nginx -t` checks syntax; `nginx -T` prints configuration after includes; `nginx -V` displays version and build options. Use them to verify the log format is loaded in the HTTP context, `access_log` applies to the intended server/location, and proxy buffering and retry policies match the environment.

### 11.2. Monitor Logs Without Exposing Sensitive Data

Log only fields necessary for diagnostics. Avoid:
- `Authorization` headers, bearer tokens, and API keys.
- Cookies, session IDs, and authentication data.
- Request bodies containing personal data or business payloads.
- Query strings with reset tokens, emails, or sensitive details.

Use `$uri` instead of `$request_uri` if query strings are unnecessary. If correlation IDs are needed, log only system-generated or validated IDs and never use secret data as an ID.

## 12. Checklist Before Drawing Conclusions from Timings

1. Does the log record `request_time` and all three upstream timing variables?
2. Have you verified whether the request actually called an upstream?
3. Are `upstream_addr` and `upstream_status` logged to detect retries?
4. If multiple attempts occurred, were values paired in exact order?
5. Did internal redirects create multiple upstream groups?
6. Did you distinguish client-edge TLS from edge-upstream TLS?
7. Did you check request buffering and response buffering?
8. Is the request body or response body large?
9. Does the endpoint use streaming, long polling, or WebSockets?
10. Was there a cache HIT or internal response without an upstream?
11. Did you compare Nginx timing with curl/browser and backend traces?
12. Did you analyze p50, p95, and p99 rather than averages alone?
13. Are machine clocks synchronized when comparing timestamps?
14. Do logs avoid recording tokens, cookies, bodies, and sensitive queries?
15. Did you check both the final status and the upstream status of every attempt?

## 13. Practice Exercises and Self-Check

1. Explain the start and end points of `$request_time`.
2. Does `$request_time` include browser DNS lookup and TLS handshake to Nginx?
3. Which connection does `$upstream_connect_time` measure? Which TLS handshake is included here?
4. Distinguish `$upstream_header_time` from `$upstream_response_time`.
5. Given `connect=0.005`, `header=0.100`, and `response=0.700`, interpret each interval.
6. Why cannot `header_time - connect_time` be called backend CPU time?
7. Why can `request_time` be high while `upstream_response_time` is low?
8. Nginx enables `proxy_request_buffering`. How does a slow upload affect timing variables?
9. Nginx enables `proxy_buffering`. How can a slow client download make `request_time` differ from `upstream_response_time`?
10. A streaming endpoint has low header time yet minutes-long response time. What does that indicate?
11. Why should WebSocket session duration not be inferred directly from these four variables?
12. On a cache HIT, why can upstream timings be hyphens?
13. Distinguish a hyphen from `0.000`.
14. A log line has two `upstream_addr` entries. How do you pair status and timing per attempt?
15. What do commas and colons in upstream timing values signify?
16. Why should a log parser not naively split on every colon?
17. The first upstream returns 504 after 800 ms; the second upstream returns 200 after 100 ms. Why does the user still experience a slow request?
18. High connect time suggests checking which infrastructure layers?
19. Low connect time but high header time suggests which investigation path?
20. Low header time but high response time suggests which problem?
21. Write a `log_format` logging `request_time`, `upstream_connect_time`, `upstream_header_time`, and `upstream_response_time`.
22. Why should `$uri` be logged instead of `$request_uri` when query strings may contain sensitive data?
23. How do curl's `time_total`/`time_starttransfer` differ from Nginx's `request_time`/`upstream_header_time`?
24. Why monitor p95/p99 instead of looking only at average latency?
25. Design a lab with `slow-header`, `large-body`, `streaming`, and `upload` endpoints to differentiate the four timing variables.

Upon completing the lab, record **route**, **request_time**, **upstream address/status**, **connect/header/response time per attempt**, **request length**, **response bytes**, **cache status**, **buffering policy**, and **client timing**. The goal is to pinpoint the exact stage causing latency, distinguish upstream problems from client/Nginx issues, and deliver evidence-based investigation guidance.

## 14. References

- [Nginx HTTP upstream module — embedded variables](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#variables)
- [Nginx log module](https://nginx.org/en/docs/http/ngx_http_log_module.html)
- [Nginx proxy module — buffering and upstream settings](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)
