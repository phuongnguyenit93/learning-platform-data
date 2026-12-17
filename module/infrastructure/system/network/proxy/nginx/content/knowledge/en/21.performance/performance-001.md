# Measuring Latency, Throughput, and Error Rate Before Tuning Configuration

## 1. Why Measure Before Optimizing Nginx?

Reverse proxy performance is the result of the entire path from the client to Nginx, across the network to the upstream/backend, and back to the client. A slow request can be caused by DNS, TLS handshake, the network, queuing at Nginx, slow backend processing, the database, a cache miss, or a client downloading the response slowly. Looking only at Nginx CPU or increasing the number of workers is not enough to identify the root cause.

Before changing any configuration, you need to measure at least three groups of metrics:

1. **Latency:** how long a request takes to complete; you need to look at p50, p95, and p99.
2. **Throughput:** how many requests or bytes the system processes per unit of time.
3. **Error rate:** how many requests fail, time out, are rejected, or do not receive a valid response.

All three metric groups must be read together. For example, increasing throughput while p99 latency spikes and 5xx errors rise can indicate that the system has passed its saturation point. A configuration with high RPS that returns many errors is not a good configuration.

This lesson belongs to the **Performance** chapter of the **NETWORK_PROXY_NGINX** module. The module covers practical Nginx usage as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS; it also extends to caching, WebSocket, gRPC, access control, rate limiting, logging, and diagnosing issues in front of backends. This lesson establishes the measurement foundation so every optimization decision in those areas has verified data.

**Learning Objectives:**

- Distinguish between latency, throughput, bandwidth, concurrency, and error rate.
- Read p50/p95/p99 and identify tail latency.
- Measure request timing at the client, Nginx, and upstream.
- Configure access logs with the necessary timing and status variables.
- Read `stub_status` and understand the limitations of its metrics.
- Combine Nginx metrics with CPU, memory, network, disk, and backend metrics.
- Design load tests with a baseline, warm-up, steady state, and representative workload.
- Identify the saturation point and compare configuration changes using before/after metrics.

## 2. Three Core Metrics and How to Interpret Them

### 2.1. Latency

Latency is the time from a defined start milestone to a defined end milestone. In web systems, it is necessary to specify which latency is being measured:

- Client-observed latency: from the client's perspective, usually measured from when the request starts until the full response is received.
- Time to first byte (TTFB): the time from when the client starts the request until it receives the first byte of the response.
- Nginx request time: the time Nginx records for the entire HTTP request lifecycle according to the log variable definition.
- Upstream timing: the time to connect to and receive the response from the backend/upstream.

These numbers are not interchangeable. Client-observed latency may also include DNS lookup, TCP connect, TLS handshake, and response download time. Nginx request time does not necessarily reflect exact backend business-logic processing time.

### 2.2. Throughput

Throughput is the amount of work completed per unit of time. In HTTP services, this is commonly measured as:

- Requests per second (RPS): number of requests completed per second.
- Responses per second: number of responses returned per second, depending on how the tool counts.
- Bytes per second: data transfer rate.
- Successful RPS: number of successful requests per second, based on the benchmark's status/response definition.

RPS and bandwidth are different. An API returning 1 KB of JSON and a file download endpoint serving 20 MB can have the same RPS while consuming vastly different bandwidth. When benchmarking, record both request rate and byte rate if response size is significant.

### 2.3. Error Rate

Error rate is the proportion of requests that do not meet the defined success criteria:

\[
\text{Error rate} = \frac{\text{Number of failed requests}}{\text{Total counted requests}} \times 100\%
\]

You must clearly define what counts as an error. For HTTP, you can track 5xx, timeouts, upstream connect failures, resets, and business-level statuses. 4xx usually indicates an invalid or unauthorized client request; you should not automatically lump all 4xx responses into infrastructure errors. A 429 may be the result of intentional rate limiting, though it should still be tracked separately to see when clients are being throttled.

A 200 request whose body contains a business error message can still be an error from the application's perspective. Therefore, HTTP status does not replace client-side validation or business metrics.

### 2.4. Reading the Three Metrics Together

| Observation | Possible Interpretation | What to Check |
|---|---|---|
| Low latency, low throughput | Load generator is not sending enough load, traffic is low, or client-side bottleneck | Client CPU, generator worker count, connection count, offered load |
| Throughput increases, latency stable, low errors | The system still has capacity to handle increased load | Continue ramping load in a controlled manner |
| Throughput plateaus, p95/p99 increase | Queues or resources are saturating | CPU, run queue, upstream time, connection pool, disk/network |
| Latency increases, throughput drops | Possible overload or upstream degradation | Error log, timeouts, backend, packet loss |
| High RPS but 5xx/timeouts increase | Load generates many requests, but a portion fails | Successful RPS, upstream errors, retries, backend saturation |
| p50 stable but p99 increases | Tail latency affects a subset of requests | Slow endpoints, locks, GC, queuing, cache misses, dependencies |

Do not conclude a root cause from a single row in the table. These are hypotheses to guide which layer to measure next.

## 3. Percentiles and Tail Latency

### 3.1. What Do p50, p95, and p99 Mean?

Percentiles show the proportion of observations that fall below a threshold:

- **p50 (median):** 50% of requests complete within or under this time.
- **p95:** 95% of requests complete within or under this time; 5% are slower.
- **p99:** 99% of requests complete within or under this time; 1% are slower.

Example:

| Metric | Time |
|---|---:|
| p50 | 35 ms |
| p95 | 120 ms |
| p99 | 480 ms |

Most requests are fairly fast, but a small group is much slower. If you only look at the average or p50, tail latency issues can be hidden.

### 3.2. Why Average Is Not Enough

Suppose 99 requests take 20 ms and one request takes 2,000 ms. The average will increase, but it does not directly tell you how long users at the tail are waiting. In a distributed system, one request may call multiple services; just one slow dependency can significantly increase overall request latency.

Track at least p50, p95, and p99 along with sample counts. When the number of requests is small, p99 can fluctuate wildly or be unrepresentative. To evaluate p99 reliably, you need enough samples and multiple runs.

### 3.3. Histograms Are Better Than Storing Only Averages

A histogram stores the distribution of observations across buckets, from which percentiles can be calculated over a time window. When using a metrics system, prefer latency histograms over a single average gauge.

Pay attention to how the system aggregates histograms across multiple instances. Taking the percentile of each instance and averaging them is not equivalent to the percentile of all requests. Aggregate buckets/counts/sums properly according to the metrics system before computing percentiles.

### 3.4. Where Does Tail Latency Usually Appear?

Common causes include:
- Some requests hitting slow database queries or large data scans.
- The backend having queuing or nearly exhausted thread/connection pools.
- Cache misses concentrated on large objects or a slow backend.
- DNS lookups or new upstream connections taking time.
- TLS handshakes increasing when connections are not reused.
- Periodic disk I/O or network congestion.
- One backend node being weaker than the other nodes.
- GC pauses, lock contention, or background tasks causing stalls.

Group latency by endpoint, upstream, status, host, cache status, and time. Do not aggregate all traffic together if routes have different load characteristics.

## 4. Measuring Latency at the Client

### 4.1. The Client Sees the Entire Request Experience

Measuring at the client helps determine the experience outside the proxy. With curl, you can print timing milestones:

~~~bash
curl -sS -o /dev/null \
  -w 'dns=%{time_namelookup}s connect=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s size=%{size_download}B speed=%{speed_download}B/s\n' \
  https://shop.example.test/products?id=42
~~~

Commonly used fields:

| curl Field | Meaning |
|---|---|
| `time_namelookup` | Time to complete DNS lookup |
| `time_connect` | Time to complete TCP connect |
| `time_appconnect` | Time to complete TLS handshake (if applicable) |
| `time_starttransfer` | Time until the first byte of the response, measured from the start |
| `time_total` | Total time to complete the transfer |
| `size_download` | Bytes downloaded |
| `speed_download` | Average download speed as measured by curl |

These milestones are cumulative times from the start, not independent segments. You can estimate TLS-only time by taking the difference between `time_appconnect` and `time_connect`; post-connect/TLS TTFB can be estimated by subtracting the appropriate milestones, though you must account for how redirects, connection reuse, and DNS caching affect the measurement.

### 4.2. Separating DNS, Connect, TLS, and Response

If `time_namelookup` is high, check the DNS resolver/client. If `time_connect` is high, check the network, SYN retransmissions, or listener load. If `time_appconnect` is high, check the TLS handshake, crypto CPU, certificate chain, RTT, and connection reuse. If connect/TLS are low but TTFB is high, the wait time may be in the Nginx queue, upstream connect/processing, or the network to the backend.

If `time_starttransfer` is close to `time_total`, the response body was delivered quickly after the first byte. If `time_total` is much larger than TTFB, a large body or slow client/network download may be the cause.

### 4.3. Repeat Measurements Instead of Relying on One Request

A single curl request is just a single sample. Run repeatedly with the same URL, headers, connection behavior, and cache state:

~~~bash
for i in $(seq 1 10); do
  curl -sS -o /dev/null \
    -w 'ttfb=%{time_starttransfer} total=%{time_total} size=%{size_download}\n' \
    https://shop.example.test/products?id=42
done
~~~

This is a simple manual check, not a replacement for load testing. Store multiple samples and calculate percentiles using an appropriate tool. Note that the first request may experience DNS/TLS/cache warm-up differently from subsequent requests.

### 4.4. Measuring Direct Backend vs. Through Nginx

When allowed to access the backend in a test environment, compare:
- Client → Nginx → backend.
- Client → backend directly or from a test machine close to the backend.
- Nginx → backend via an internal measurement.

If direct backend access is also slow, Nginx is not the sole suspect. If direct is fast but going through Nginx is slow, check TLS, proxy buffering, connection reuse, network path, worker saturation, cache policy, and access control.

The comparison is only valid when the request, payload, headers, auth, network location, and backend instance are equivalent. Direct access may bypass normal middleware or security policies; only perform this in lab/staging or with appropriate authorization.

## 5. Measuring Latency Inside Nginx with Access Logs

### 5.1. Important Timing Variables

Nginx HTTP access logs can record the following variables:

| Variable | Practical Meaning |
|---|---|
| `$request_time` | Time from when Nginx reads the first byte of the request from the client until writing the log after sending the full response |
| `$upstream_connect_time` | Time to establish a connection to the upstream |
| `$upstream_header_time` | Time to receive the response header from the upstream |
| `$upstream_response_time` | Time to receive the response from the upstream |
| `$upstream_status` | Status returned by the upstream; may contain multiple values if retries/failover occurred |
| `$status` | HTTP status Nginx returned to the client |
| `$request_length` | Size of the request line, headers, and body received |
| `$bytes_sent` | Number of bytes sent to the client |
| `$body_bytes_sent` | Number of body bytes sent to the client |
| `$upstream_addr` | Upstream address used |
| `$upstream_cache_status` | Proxy cache status if caching is configured |

`$request_time` can be large because the client sends the request body slowly or reads the response slowly, not solely because of the backend. `$upstream_response_time` helps isolate the upstream hop, though it is not a pure measurement of business-logic execution inside the application.

### 5.2. Log Format for Performance Investigation

Example in the `http` context:

~~~nginx
http {
    log_format performance
        'time=$time_iso8601 '
        'request_id=$request_id '
        'host=$host '
        'request="$request" '
        'status=$status '
        'request_time=$request_time '
        'upstream_addr=$upstream_addr '
        'upstream_status=$upstream_status '
        'upstream_connect_time=$upstream_connect_time '
        'upstream_header_time=$upstream_header_time '
        'upstream_response_time=$upstream_response_time '
        'cache=$upstream_cache_status '
        'request_length=$request_length '
        'bytes_sent=$bytes_sent '
        'body_bytes_sent=$body_bytes_sent';

    access_log /var/log/nginx/performance.log performance;
}
~~~

This log allows grouping by host, request, status, upstream, and cache status. In production, consider privacy: URIs/queries may contain tokens or personal data. You can replace `$request` with a route template or sanitized log path if query strings are sensitive.

`$request_id` is useful for correlating logs between Nginx and the backend if the request ID is forwarded in a controlled manner:

~~~nginx
proxy_set_header X-Request-ID $request_id;
~~~

The backend should log the same ID to link events within a single request. Do not trust a client-supplied request ID if the system requires a proxy-generated ID; choose a consistent generation/forwarding policy.

### 5.3. Logging Multiple Upstream Attempts

When Nginx tries multiple upstream peers, upstream variables such as `$upstream_addr`, `$upstream_status`, and the timing variables can contain multiple values separated by commas or colons depending on attempt groups/internal redirects.

Do not parse these values as a single number. When analyzing retries/failover, preserve the relationship between each address, status, and timing according to the format Nginx writes. A request may have one failed attempt followed by a successful attempt; the final `$status` may be 200 while the upstream log shows the first attempt had an issue.

### 5.4. Log Interpretation Examples

~~~text
host=shop.example.test status=200 request_time=0.085 upstream_addr=10.0.1.21:8080 upstream_status=200 upstream_connect_time=0.002 upstream_header_time=0.061 upstream_response_time=0.064 cache=MISS
host=shop.example.test status=200 request_time=0.012 upstream_addr=- upstream_status=- upstream_connect_time=- upstream_header_time=- upstream_response_time=- cache=HIT
host=shop.example.test status=504 request_time=5.004 upstream_addr=10.0.1.22:8080 upstream_status=504 upstream_connect_time=0.001 upstream_header_time=- upstream_response_time=5.001 cache=MISS
~~~

Interpretation:
- First line: MISS request, fast upstream connect, waiting for header/response accounts for most of the time.
- Second line: HIT, no new response needed from upstream; upstream variables may be `-` or have no upstream meaning depending on scenario/version.
- Third line: request ended in 504 after about 5 seconds; the upstream did not return headers before timeout.

The numbers are illustrative. Do not deduce that backend processing took exactly 61 ms solely from `$upstream_header_time`; it reflects the time Nginx measured on the upstream leg.

### 5.5. Distinguishing Upstream Time from Total Request Time

Some patterns:
- High `request_time`, low `upstream_response_time`: possible slow client upload/download, large response body, buffering, or client-side network issues.
- Both high: backend or upstream network may be slow; check connect/header times and backend traces.
- High `upstream_connect_time`: possible DNS/connect/network/connection backlog issues or frequent new connection creation.
- Low connect, high `upstream_header_time`: backend slow before sending headers, queuing, or slow dependencies.
- Low header time, high response time: backend sending body slowly, large response, or long-running stream.
- Cache HIT but high request time: check disk/cache I/O, body size, client network, and worker resources.

This is a method for narrowing down the problem, not an automatic conclusion. For streaming responses or WebSockets, session duration may be long by design; do not use normal HTTP request thresholds to judge them like short requests.

### 5.6. Measuring Sessions in Stream and WebSocket

For TCP/UDP proxies in `stream`, Stream access logs use per-session variables such as `$session_time`, `$status`, `$bytes_received`, `$bytes_sent`, `$upstream_addr`, `$upstream_connect_time`, `$upstream_bytes_sent`, and `$upstream_bytes_received`. Example placed in the `stream` context:

~~~nginx
stream {
    log_format stream_performance
        'client=$remote_addr:$remote_port status=$status '
        'session_time=$session_time bytes_received=$bytes_received '
        'bytes_sent=$bytes_sent upstream=$upstream_addr '
        'upstream_connect_time=$upstream_connect_time '
        'upstream_bytes_sent=$upstream_bytes_sent '
        'upstream_bytes_received=$upstream_bytes_received';

    access_log /var/log/nginx/stream-performance.log stream_performance;
}
~~~

These are session metrics, not per-message/datagram latency. If per-message latency is needed, the application or protocol-aware telemetry must record timestamps/request IDs at the protocol layer.

WebSocket starts with an HTTP Upgrade and then becomes a long-lived connection. `$request_time` in the log may reflect the lifetime of the connection until it closes; additionally measure session duration, reconnect rate, close codes, message rate, and byte throughput. Do not mix WebSocket session durations into short HTTP request percentiles.

## 6. Measuring Throughput and Completed Requests

### 6.1. Counting Requests via Access Logs or Metrics

Access logs can be used to aggregate request counts per time window. For a measurement interval \(\Delta t\):

\[
RPS = \frac{\text{Completed requests in interval}}{\Delta t}
\]

You should categorize:
- Total RPS.
- Successful RPS by specific criteria.
- 4xx RPS.
- 5xx RPS.
- RPS by host, route, and upstream.
- Cache HIT/MISS/BYPASS RPS.

If using logs, understand that access logs are typically written when the request finishes; in-flight requests are not counted in the window until the log is written. With metrics systems, use monotonically increasing counters and compute rate/delta over a window rather than reading the cumulative total as current RPS.

### 6.2. Measuring Bandwidth

Byte throughput can be estimated from the sum of `$bytes_sent` or `$body_bytes_sent` over an interval:

\[
\text{Bytes/s} = \frac{\Delta \text{bytes sent}}{\Delta t}
\]

`$bytes_sent` includes response bytes sent according to the Nginx variable; `$body_bytes_sent` counts only the body. When comparing against network interface counters, note differences due to headers, retransmissions, framing, other traffic, and ingress/egress direction.

### 6.3. Do Not Confuse Connection Count with RPS

A keepalive client can send multiple requests over a single TCP connection. Conversely, HTTP/2 can multiplex multiple requests over one connection. Therefore:
- Connection count does not equal request count.
- Active connection count does not directly equal throughput.
- RPS does not tell you how many connections are open.
- A long request can hold a connection open for a long time while producing low RPS.

Measure request rate, connection state, latency, and bytes together.

## 7. Monitoring Nginx State with stub_status

### 7.1. Enabling the Status Endpoint

If Nginx is built with `ngx_http_stub_status_module`, you can expose an internal endpoint:

Check build options with `nginx -V`; on builds from source, look for `--with-http_stub_status_module`. Some distribution packages enable the module by default.

~~~nginx
server {
    listen 127.0.0.1:8081;

    location = /nginx_status {
        stub_status;
        allow 127.0.0.1;
        deny all;
    }
}
~~~

Verify from the Nginx host:

~~~bash
curl -sS http://127.0.0.1:8081/nginx_status
~~~

Do not expose the status endpoint to the public Internet. If scraping from a monitoring server is needed, restrict source IPs with firewall/ACL rules and place the endpoint on a management network.

### 7.2. Reading stub_status Output

Example:

~~~text
Active connections: 291
server accepts handled requests
 16630948 16630948 31070465
Reading: 6 Writing: 179 Waiting: 106
~~~

Meaning:
- `Active connections`: number of active connections as reported by the module.
- `accepts`: total accepted connections since Nginx started.
- `handled`: total handled connections; usually equals `accepts`, unless resource limits were hit.
- `requests`: total client requests served.
- `Reading`: Nginx is reading the request header.
- `Writing`: Nginx is sending the response to the client.
- `Waiting`: idle connections waiting for the next request, usually keepalive.

`Active connections` equals the sum of Reading + Writing + Waiting in the snapshot. This is the connection state at scrape time, not RPS or latency.

### 7.3. Calculating Rate from Counters

The `accepts`, `handled`, and `requests` numbers are cumulative counters since process startup. To calculate request rate, take the difference between two scrapes:

\[
RPS \approx \frac{requests(t_2)-requests(t_1)}{t_2-t_1}
\]

For example, if the counter increases by 12,000 requests in 60 seconds, the average rate is about 200 RPS during that window.

If Nginx restarts or reloads in a way that resets counters, the delta calculation may be negative or wrong; the metrics system must handle counter resets. Do not divide total requests since startup by a short uptime to infer peak capacity.

### 7.4. Limitations of stub_status

`stub_status` is useful for connection counts and high-level counters. It does not provide:
- p50/p95/p99 latency.
- Status code distribution.
- Per-upstream timing.
- Detailed cache hit ratios.
- Per-worker CPU/memory.
- Backend business status.

Combine `stub_status` with access logs, host metrics, and backend telemetry. If deeper metrics are needed, use a monitoring system or the Nginx Plus API according to your license/deployment version; do not assume `stub_status` includes those fields.

## 8. Measuring Error Rate and Classifying Statuses

### 8.1. Separating 4xx, 5xx, and Transport Errors

Do not lump all errors into one bucket:

| Group | Examples | How to Read |
|---|---|---|
| 2xx | 200, 204 | Successful responses by HTTP status; still needs business validation if required |
| 3xx | 301, 302, 304 | Redirect or cache revalidation; not an error by default |
| 4xx | 400, 401, 403, 404, 429 | Request/client/auth/rate-limit; needs classification by endpoint |
| 5xx | 500, 502, 503, 504 | Server/proxy/upstream errors or overload; investigate by source |
| 499 | Nginx client closed request | Client closed the connection before Nginx finished the response; may be due to client timeout/cancellation |
| Timeout/connect/reset | Depends on log/status and layer | Transport or upstream error; correlate error log and client metrics |

`499` is an internal status code commonly seen in Nginx access logs, not a standard HTTP status sent by a server to a client. It typically indicates the client closed the connection before Nginx finished returning the response.

### 8.2. Calculating Error Rate by Defined Criteria

A dashboard can track separately:

\[
\text{5xx rate} = \frac{\text{Number of 5xx responses}}{\text{Total responses}} \times 100\%
\]

\[
\text{4xx rate} = \frac{\text{Number of 4xx responses}}{\text{Total responses}} \times 100\%
\]

And measure timeouts/connect failures as a separate group if they are not fully reflected in HTTP status codes. Avoid double counting: for example, an upstream timeout generates a 504—do not add both 504 and timeout as two separate errors when counting failed requests.

Use access logs to aggregate `$status` and `$upstream_status`, and error logs to classify connection refused, timeout, reset, and no live upstreams. Depending on the app, 404/401 may be normal traffic, while 200 may still contain business errors.

### 8.3. Common Statuses in a Reverse Proxy

- **502 Bad Gateway:** Nginx did not receive a valid upstream response or encountered an error communicating with the upstream. Check backend processes, protocol, resets, response headers, and error logs.
- **503 Service Unavailable:** service unavailable or request rejected by a policy/module; check upstream availability, rate/connection limits, and the app.
- **504 Gateway Timeout:** upstream did not respond within the configured timeout; check `proxy_read_timeout`, backend queues, database, and network.
- **499:** client closed the request; check client timeouts, user cancellations, load balancer timeouts, and response latency.
- **500:** backend or Nginx/app layer returned an internal error; check application logs and request ID.
- **429:** could be from the application or rate limiting; distinguish intentional policy from unexpected overload.

Status is only the starting point. Correlate it with upstream timing and backend logs.

With gRPC, HTTP status 200 does not mean the RPC succeeded: the RPC result is also conveyed via `grpc-status` in the trailer. Collect gRPC status codes from client/server instrumentation or tracing to classify application errors. With WebSocket, HTTP 101 only confirms the Upgrade; subsequent errors must be observed via close codes, disconnect/reconnect rates, and message-level metrics.

## 9. Measuring at Upstream and Backend

### 9.1. Separating Connect, Header, and Response Time

Three upstream milestones help isolate the issue:
- High connect time: new connections take time; check DNS, routing, SYN, upstream backlog, TLS to upstream, and connection reuse.
- High header time after fast connect: backend takes time before the first response byte; check queues, app processing, DB, and dependencies.
- Response time much higher than header time: slow body transfer, large payloads, streaming, or backend generating the response slowly after headers.

When using upstream keepalive, connect time can be near 0 when reusing a connection. That does not mean the backend is not processing the request; it only shows Nginx did not have to establish a new connection for that request.

### 9.2. Correlating with Backend Metrics

The same request can pass through:

~~~text
Client
  │
  ▼
Nginx: request_time, status, cache status
  │
  ▼
Network/upstream: connect, RTT, packet loss
  │
  ▼
Backend: queue, worker pool, app duration
  │
  ▼
Database/cache/other dependency
~~~

The backend should provide:
- Request count/latency by route and status.
- Queue depth and worker/thread pool utilization.
- Database query latency, connection pool wait, and error rate.
- Cache hit/miss and dependency latency.
- CPU, memory, GC pauses, or runtime event loop lag.
- Request ID or trace ID to link logs.

If Nginx reports high upstream header time and backend app duration is also high, lean toward backend/dependencies. If Nginx sees high connect time while the backend app has not received the request, investigate network/listener/connection pool. If the backend is fast but `request_time` is high, check client transfer and the proxy path.

### 9.3. Distinguishing Proxy Latency from Business Latency

`$upstream_header_time` measures up to the upstream response headers; it is not necessarily the complete business processing time if the backend streams or sends headers early and continues processing the body. Application tracing should record handler start/end milestones and dependency spans.

A streaming endpoint may have low TTFB but intentionally long total duration. A file download endpoint may complete quickly on the backend while the client downloads slowly. Set SLOs appropriate for the endpoint type rather than applying a single universal threshold.

## 10. Measuring OS and Network Resources

### 10.1. CPU and Scheduling

Common tools on Linux:
- `top` or `htop`: observe CPU, processes, and load.
- `pidstat -u -p <pid> 1`: CPU per process/worker.
- `vmstat 1`: run queue, blocked processes, memory, and CPU.
- `mpstat -P ALL 1`: CPU distribution per core.

What to observe:
- User/system CPU and per-core utilization.
- Whether the run queue is consistently larger than CPU capacity.
- Whether one worker is unusually hot compared to others.
- Rising context switches and system CPU, which can suggest too many connections/events or kernel overhead.

Low CPU does not prove Nginx is healthy; the system may be waiting on network, disk, locks, or the backend.

### 10.2. Memory, File Descriptors, and Connections

Monitor:
- RSS/memory of master and workers.
- Open file descriptors and `worker_rlimit_nofile`/OS limits.
- Socket states, listen queues, and connection backlogs.
- Active connections, keepalive connections, and upstream connection reuse.
- Kernel socket buffer pressure.

Reference commands:

~~~bash
ps -o pid,ppid,%cpu,%mem,rss,cmd -C nginx
ulimit -n
sudo ss -s
sudo ss -lnt
~~~

`ulimit -n` in the current shell is not necessarily the limit of the running Nginx service; check service manager/process limits when needed. Do not raise file descriptors or backlog without identifying which limit is actually being hit.

### 10.3. Network

Use:
- `sar -n DEV 1`: bytes/packets per interface.
- `ip -s link`: packet/error/drop counters.
- `ss -ti` or `ss -u -a`: socket state and transport details.
- `nstat`: network stack counters.
- `tcpdump`: verify packets, retransmissions, resets, handshakes, and timing.
- `ethtool -S <interface>`: NIC counters if supported by the driver.

Look for:
- Packet drops/errors.
- TCP retransmissions or rising RTT.
- Interface bandwidth/packet rate saturation.
- UDP receive buffer errors if serving UDP traffic.
- MTU/fragmentation or firewall drops.

Do not conclude packet loss from a single incremented counter without checking the delta over a window and matching the interface/traffic.

### 10.4. Disk I/O and Cache Storage

If Nginx uses proxy cache or serves static files, disk can affect latency. Monitor `iostat -xz 1`, disk utilization, queue depth, await, and filesystem capacity/inodes.

A cache HIT does not guarantee speed if cached objects reside on slow storage or metadata lookups cause I/O. Also monitor the cache manager, inactive cleanup, temp files, and disk saturation.

### 10.5. Backend and Database

Nginx can be completely idle while the database is saturated. Monitor:
- Backend CPU/memory.
- Application queues and thread pools.
- Database active connections, pool waits, slow queries, and locks.
- Downstream API latency and error rates.
- Backend cache latency.
- Container throttling, CPU quota, memory pressure, and restarts.

A proxy system can only be tuned properly when you can see every dependency that requests wait on.

## 11. Designing Repeatable Load Tests

### 11.1. Define the Workload Before Running

A meaningful load test must specify:
- Endpoints/routes and traffic ratio per route.
- HTTP method, request headers, auth state, and payload.
- Response sizes and data distribution.
- Cache state: cold, warm, HIT/MISS mix.
- TLS and connection reuse.
- Number of clients/connections and target request rate.
- Warm-up, steady-state, and cooldown durations.
- Target latency/error rate SLOs.

Do not benchmark a single small static endpoint and extrapolate that the entire API system can sustain the same RPS.

### 11.2. Load Testing Tools

Choose a tool based on your needs:

| Tool | Strengths | Example Use Case |
|---|---|---|
| `wrk` | HTTP load testing, concurrency, latency distribution | Checking RPS/latency on an endpoint |
| `hey` | Simple CLI, concurrency and request count | Quick smoke/load test |
| `k6` | Scripted workloads, thresholds, scenarios | Simulating user journeys and SLOs |
| `vegeta` | Rate-based HTTP load generation | Applying a steady offered request rate |
| `curl` | Single-request timing | Debugging DNS/connect/TLS/TTFB |

Benchmarking tools must run from a machine with sufficient capacity. If the client generator's CPU/network is saturated, results reflect the generator rather than Nginx.

### 11.3. Example Using wrk

~~~bash
wrk -t4 -c100 -d60s --latency http://127.0.0.1/
~~~

Parameters:
- `-t4`: 4 threads generating load.
- `-c100`: 100 concurrent connections.
- `-d60s`: run for 60 seconds.
- `--latency`: print latency distribution as reported by wrk.

This is a lab example. Adjust endpoint, threads, and connections to match the workload. Run the same configuration multiple times to assess variance.

### 11.4. Example Using hey

~~~bash
hey -n 10000 -c 100 http://127.0.0.1/
~~~

- `-n`: total requests.
- `-c`: concurrency level.

Read completed requests, latency distribution, status codes, and errors. Verify whether the tool actually delivered the expected load.

### 11.5. Closed-Loop vs. Rate-Based Load

Many concurrency-based tools behave like closed-loop systems: the client sends a new request only after the previous request finishes. When the server slows down, the client's request issue rate automatically drops; this can mask the load the system would receive from a continuous traffic source.

Rate-based/open-loop tests fix the offered rate to observe how the system behaves when requests arrive at the configured rate. This is useful when you want to know how latency and error rate change at 500 RPS. However, avoid letting the generator build an unbounded backlog or silently drop requests without reporting them.

Closed-loop testing can hide part of tail latency when the client only sends the next request after the prior one completes; this phenomenon is commonly called **coordinated omission** in benchmarking. For SLOs evaluated against actual incoming request rates, use a rate-based test or a tool that accounts for wait time properly, while monitoring dropped/queued requests on the generator.

For bursty workloads, simulate burst and steady traffic separately. Do not use a single test mode to represent all production traffic patterns.

### 11.6. Warm-Up, Steady State, and Cooldown

A test run should include:
1. Warm-up: prime connection pools, JIT/runtime, TLS sessions/caches, and page cache depending on the application.
2. Steady state: hold offered load steady long enough to measure latency, throughput, and errors.
3. Cooldown: reduce load and observe whether backlogs/connections return to normal.

Do not include warm-up in steady-state percentiles if the goal is measuring steady-state performance. However, if cold-start is part of your SLO, measure it as a separate scenario.

### 11.7. Stepped Load Ramping

Example matrix:
- 25 concurrent users/connections.
- 50.
- 100.
- 200.
- 400.

Keep run duration and workload consistent at each step. Record offered rate, completed RPS, p50/p95/p99, error rate, CPU, memory, network, and backend utilization. Stop ramping when errors/latency exceed safe thresholds or the backend shows signs of overload.

Do not treat a short peak lasting a few seconds as sustainable capacity.

## 12. Baseline and Before/After Comparison Methodology

### 12.1. Capture a Baseline Before Changing Configuration

Before each change, record:
- Nginx version/build options.
- Relevant configuration and config hash/commit.
- OS/kernel, CPU/memory, network, and disk.
- Backend version, replica count, and dependency state.
- Workload, offered rate, connection count, and test duration.
- p50/p95/p99, RPS, bandwidth, error rate.
- Nginx access log/status counters and backend metrics.

The baseline is the reference point for comparison. Without recording the workload and environment, two different throughput numbers do not prove the new configuration is better.

### 12.2. Change Only One Group of Variables at a Time

For example, to evaluate upstream keepalive:
1. Measure the baseline with the same traffic.
2. Change the keepalive configuration.
3. Run `nginx -t`.
4. Re-run the exact same workload.
5. Compare upstream connect time, p95/p99, RPS, errors, and connection counts.

Do not simultaneously change worker count, buffers, timeouts, cache policy, and backend replicas if the goal is to know which factor produced the improvement. If multiple things must change for a rollout, break them into observable steps.

### 12.3. Comparing with a Table

| Metric | Baseline | After Change | Assessment |
|---|---:|---:|---|
| p50 latency | 40 ms | 38 ms | Slight improvement |
| p95 latency | 160 ms | 110 ms | Improved |
| p99 latency | 620 ms | 590 ms | Minor improvement |
| Successful RPS | 800 | 920 | Increased |
| 5xx rate | 0.2% | 0.1% | Decreased |
| Nginx CPU | 55% | 63% | Increased, still has headroom |
| Backend CPU | 82% | 95% | Backend near saturation |

The numbers above are illustrative only. Even though the proxy improved, backend CPU is near saturation, so you cannot conclude load can keep increasing indefinitely. Evaluate latency, errors, and headroom together.

### 12.4. Watch Out for Variance and Measurement Noise

Run benchmarks multiple times under equivalent conditions. Report median/range or confidence intervals if statistically appropriate. Record environmental changes such as noisy neighbors, background jobs, cache state, CPU frequency scaling, network routes, or backend deployments.

An improvement smaller than the natural variance of the measurement is insufficient evidence to roll out a broad change.

## 13. Finding the Saturation Point and Bottlenecks

### 13.1. Load Curve

As offered load increases, a system typically exhibits three regions:

~~~text
Latency
  ^
  |                              /
  |                           __/
  |                        __/
  |_______________________/____________> Offered load
       stable region      saturation region
~~~

- Stable region: throughput scales nearly with offered load; latency/errors remain relatively stable.
- Transition region: queues start growing; p95/p99 rise faster than p50.
- Saturation region: throughput no longer scales proportionally; latency spikes and errors/timeouts appear.

Operational targets usually aim to keep load below the saturation region with enough headroom for bursts and node failures.

### 13.2. Little's Law and Concurrency

**Little’s Law** relates the average number of requests in the system to throughput and average residence time. For a stable system:

\[
L = \lambda W
\]

Where:
- \(L\): average number of requests in the system.
- \(\lambda\): average throughput (requests/second).
- \(W\): average time a request spends in the system (seconds).

For example, 500 RPS with an average duration of 0.1 seconds corresponds to roughly 50 requests being processed/waiting in the system on average. This is an average relationship, not an optimal concurrency setting or worker limit.

If latency increases to 0.5 seconds at the same 500 RPS, average concurrent requests can rise to around 250. Larger queues can further increase latency, creating an overload feedback loop.

### 13.3. CPU Bottleneck

Signs:
- CPU consistently near 100% on relevant cores.
- Growing run queue.
- Throughput not scaling with offered load.
- Latency and errors increasing as concurrency increases.

Check Nginx CPU and backend CPU separately. If Nginx CPU is high, inspect TLS, compression, logging, regex/location complexity, connection counts, and packet rates. If backend CPU is high, optimize handlers/dependencies or scale the backend according to capacity.

### 13.4. Network Bottleneck

Signs:
- Interface near bandwidth/packet rate limits.
- Increasing drop/error counters.
- Increasing TCP retransmissions or RTT.
- Latency increasing while Nginx/backend CPU is not high.

Check NICs, routing, MTU, firewall, conntrack, packet rate, TLS path, and the network between proxy/upstream. RPS does not reflect network load if response size varies.

### 13.5. Backend Queue or Dependency Bottleneck

Signs:
- Low upstream connect time but high header time.
- Increasing backend queue/pool waits.
- Increasing DB query latency or dependency timeouts.
- Nginx may still have CPU headroom.

Adding Nginx workers does not make the database run faster. Find where requests wait in application traces, connection pools, the DB, and dependent services.

### 13.6. Disk/Cache Bottleneck

Signs:
- Cache HIT still shows high latency.
- Increasing disk await/queue.
- Cache directory full or I/O saturated.
- Static file responses slow even though upstream is not called.

Measure cache HIT/MISS separately, disk I/O, and response sizes. Compare cache on appropriate storage, but storage changes must be backed by evidence that I/O is the bottleneck.

## 14. Measuring Performance When Nginx Uses Caching

### 14.1. HIT and MISS Are Two Different Workloads

A cache HIT can bypass the backend; a MISS needs to reach the upstream. Benchmarking only HITs does not represent backend load. Benchmarking only a cold cache does not represent production with a high hit ratio.

Create separate scenarios:
- Cold cache: entries do not exist yet.
- Warm cache: entries are populated and still fresh.
- Mixed traffic: HIT/MISS ratio close to production.
- Revalidation/expired: entries lost freshness and need validation or refresh.
- Bypass: auth/private requests or non-cacheable policy.

Record `$upstream_cache_status`, `$upstream_response_time`, `$request_time`, status, and bytes to distinguish them.

### 14.2. Hit Ratio Needs a Clear Denominator

You can calculate:

\[
\text{Cache hit ratio} = \frac{\text{Number of cache HITs}}{\text{Number of cache-eligible requests}} \times 100\%
\]

Do not divide HITs by all requests if private endpoints, POSTs, bypasses, or non-cacheable responses are included in the total. Define the denominator as the requests eligible for caching under your policy.

### 14.3. Cache Stampede and Concurrent Updates

When a popular object expires, many concurrent requests can hit the upstream simultaneously if there is no appropriate anti-stampede policy. Monitor:
- Sudden spikes in MISS/EXPIRED.
- Spikes in upstream RPS.
- Spikes in p95/p99 and backend queues upon cache expiry.
- Whether requests with the same key wait for the first response or call upstream in parallel.

Nginx provides directives such as `proxy_cache_lock`, `proxy_cache_use_stale`, and `proxy_cache_background_update` to control some of this behavior. Understand the policy and test on your exact version before using them; do not enable stale serving for data where strict freshness is mandatory.

### 14.4. Do Not Measure Cache by Hit Ratio Alone

A high hit ratio can still hide:
- Large objects causing high disk/network bandwidth.
- Cache keys fragmented by tracking query parameters.
- Stale entries or inappropriate TTLs.
- Cache HITs on endpoints that should not be public.
- Backend still overloaded because the majority of heavy requests are MISSes.

Read latency, bytes, status, cache status, and backend load together.

## 15. TLS, Keepalive, and Connection Reuse in Measurements

### 15.1. TLS Handshake and Request Latency

A new HTTPS connection must perform TCP connect and TLS handshake before sending a request. If a load test continuously creates new connections, crypto CPU and RTT can make latency higher than a real workload using keepalive.

Measure separately:
- Cold connection: DNS/TCP/TLS handshake.
- Reused connection: requests over an already established connection.
- TLS version/cipher if checking them.
- Session resumption and connection reuse per client/server.

Do not benchmark with TLS disabled and extrapolate HTTPS production capacity if production always enables TLS.

### 15.2. Client Keepalive and Upstream Keepalive Are Different

Client keepalive reuses connections between the client and Nginx. Upstream keepalive reuses connections between Nginx and the backend. The two hops have separate pools and limits.

When upstream connect time is high, check upstream keepalive and new connection counts. When Nginx has many idle client connections, check keepalive timeouts and active/waiting counts. Do not increase every timeout just to reduce handshakes; long-lived connections hold resources and push up file descriptor usage.

### 15.3. HTTP/2 and Multiplexing

HTTP/2 can carry many concurrent requests over a single TCP connection. Therefore, a low connection count does not mean low request concurrency. Load tests must support the appropriate protocol when simulating HTTP/2 production traffic; if the tool only uses HTTP/1.1, explicitly document the limitation.

## 16. Logging, Sampling, and Observability Overhead

### 16.1. Full Logging Has a Cost

Access logs are useful for investigation, but logging every request with a large format can consume CPU, I/O, and disk. At high traffic:
- Select only necessary fields.
- Avoid logging payloads, tokens, and sensitive data.
- Use appropriate log buffering if policy permits.
- Configure rotation, retention, and disk capacity.
- Sampling can be used for some telemetry types, while retaining sufficient data for error/slow requests.

Do not disable access logs completely just to boost benchmark numbers if production requires logs. Measure with an observability configuration matching production and clearly note if a benchmark uses different logging.

### 16.2. Slow Request Logs

You can build dashboards or log queries for requests exceeding latency thresholds, for example:
- `$request_time > 1s`.
- `$upstream_response_time > 800ms`.
- Status 5xx/499.
- A specific upstream with high p95/p99.
- Cache MISS or EXPIRED with anomalous latency.

You can filter logs post-write or use metrics/tracing systems. Do not confuse an alert log threshold with an SLO; SLOs must be defined by distributions and time windows.

### 16.3. Correlation IDs and Tracing

To trace a request across multiple components:
- Assign a request ID at the edge under a trusted policy.
- Forward the ID to the backend.
- Log the ID in both Nginx and application logs.
- If using distributed tracing, propagate trace context using standards supported by the application.
- Synchronize clocks across nodes.

Do not use a timestamp alone as a request identifier; many requests occur at the same time.

## 17. End-to-End Benchmark Workflow Example

### Step 1 — Choose an Endpoint and Criteria

Choose a public read endpoint with a stable payload and define example SLOs:
- p95 under 200 ms.
- 5xx under 0.1%.
- Minimum 500 successful RPS.
- Do not exceed agreed CPU/memory/network thresholds.

These are illustrative criteria; production requires SLOs based on actual business needs.

### Step 2 — Record the Baseline

- Save the Nginx configuration and version.
- Record CPU/memory/backend state.
- Use the same load generator machine.
- Warm up according to the scenario.
- Run steady state for 60–180 seconds or long enough for the traffic profile.
- Save p50/p95/p99, RPS, bytes/s, statuses, and error rate.

### Step 3 — Find the Bottleneck

Use log timings:
- High connect: investigate upstream connections.
- High header time: investigate backend processing/queues.
- High response time after headers: body transfer/streaming.
- Request time much higher than upstream time: client transfer, buffering, or proxy path.

Cross-check CPU, network, disk, and backend metrics to confirm.

### Step 4 — Change One Factor

Change only one configuration group with a clear hypothesis, such as upstream keepalive or cache policy. Run `nginx -t`, reload in an authorized environment, and verify the active configuration.

### Step 5 — Re-run the Same Workload

Keep endpoint, payload, rate, duration, concurrency, TLS, cache state, and load generator identical. Compare:
- p50/p95/p99.
- Successful RPS and total RPS.
- 4xx/5xx/timeouts/499.
- Upstream connect/header/response time.
- CPU, memory, disk, network, and backend queue.

### Step 6 — Decide Based on Evidence

Accept the change if it improves the target metrics without degrading other SLOs beyond acceptable limits. If results are unstable or the difference is smaller than noise, re-run or increase run duration/sample size.

## 18. Common Mistakes When Measuring Performance

| Mistake | Consequence | Fix |
|---|---|---|
| Looking only at average latency | Hides tail latency | Track p50/p95/p99 and histograms |
| Looking only at Nginx CPU | Misses backend/network/disk | Measure the entire path |
| Using connection count as RPS | Misinterprets HTTP/2/keepalive load | Use request counters and deltas |
| Benchmarking only one endpoint | Does not represent traffic mix | Use a multi-route/multi-payload workload |
| Testing only cache HITs | Underestimates backend load | Separate HIT/MISS/mixed/bypass |
| No warm-up or inconsistent warm-up | Fluctuating results | Separate warm-up from steady state |
| Load generator saturated | Underestimates the server | Monitor generator CPU/network |
| Increasing concurrency endlessly | Creates unrealistic overload | Ramp in steps with a stopping threshold |
| Changing multiple parameters at once | Cannot tell which factor caused the effect | One group of changes at a time |
| Counting only 5xx, ignoring timeouts/499 | Misses client-visible failures | Track transport/client errors separately |
| Comparing two different environments | Wrong conclusions | Fix hardware, versions, routes, and workload |
| Disabling logs/TLS in benchmarks | Does not reflect production | Use production-like config and note any differences |

## 19. Practice Exercises with Suggested Answers

### Exercise 1 — Average Hides Tail Latency

An API has p50 = 30 ms, p95 = 90 ms, p99 = 1,200 ms.

**Question:** What should the operator check first?

**Hint:** Segment requests in the tail: route, upstream, status, cache state, backend dependencies, queues, and specific nodes. A low average does not rule out a p99 problem.

### Exercise 2 — Throughput Rises While Errors Rise

When increasing load from 400 to 700 RPS, total RPS increases, but 5xx rises from 0.1% to 4%.

**Hint:** Calculate successful RPS and identify the saturation point. Check upstream timeouts, backend CPU/queues, DB pools, and resource limits.

### Exercise 3 — High Request Time, Low Upstream Time

Nginx logs `request_time=2.0s`, `upstream_response_time=0.1s`.

**Hint:** Look at slow client uploads/downloads, response size, client network, buffering, and keepalive. Do not attribute the entire 2 seconds to the backend.

### Exercise 4 — High Upstream Header Time

`upstream_connect_time=0.002s`, `upstream_header_time=1.5s`.

**Hint:** Connection was fast, but the backend took time before returning response headers. Check app queues, DB, dependencies, and backend traces.

### Exercise 5 — stub_status and RPS

The `requests` counter increases from 1,000,000 to 1,012,000 over 60 seconds.

**Hint:** Average RPS is about 200. This is the counter delta over the window, not the active connection count.

### Exercise 6 — Rising 499s

Nginx records many 499 statuses while p99 increases.

**Hint:** The client or load balancer closed the request before Nginx finished responding. Compare client timeouts, Nginx request time, upstream time, and LB timeouts; 499 is not necessarily an error generated by Nginx itself.

### Exercise 7 — Cache HITs Still Slow

HIT ratio is 95%, but p95 remains high and disk await increases.

**Hint:** Check cache storage, object size, disk I/O, client transfer, and worker resources. A HIT does not mean cache lookup/transfer takes zero time.

### Exercise 8 — Low RPS, Low CPU

Load generator reports 100 RPS, Nginx CPU 10%, backend CPU 15%.

**Hint:** Check whether the generator has enough threads/connections, offered rate, network path, DNS/TLS, request pacing, and client limits. Do not rush to increase Nginx workers.

### Exercise 9 — HTTP/2 and Connection Count

Nginx has 20 active connections but is serving hundreds of requests/second.

**Hint:** HTTP/2 multiplexing and keepalive allow many requests over few connections. You need request counters/RPS and latency rather than inferring from connection counts.

### Exercise 10 — Designing a Baseline Before Tuning

A team wants to change `worker_processes`, `worker_connections`, upstream keepalive, and timeouts all at once.

**Hint:** Save a baseline, form a hypothesis, measure one group of variables at a time, re-run the same workload, and compare p95/p99, successful RPS, error rate, and resources.

## 20. Checklist Before Tuning Nginx Configuration

- **SLO:** Are target latency, successful throughput, and error rate defined?
- **Measurement point:** Are you measuring from the client, Nginx, upstream, or backend? Are start/end milestones clear?
- **Latency:** Do you have p50, p95, p99, and sufficient samples?
- **Throughput:** Do you have offered RPS, completed/successful RPS, and bytes/s?
- **Errors:** Are 4xx, 5xx, 499, timeouts, connect failures, and business errors separated?
- **Nginx logs:** Do you log `$request_time`, `$upstream_connect_time`, `$upstream_header_time`, `$upstream_response_time`, `$upstream_status`, and `$upstream_addr`?
- **Cache:** Are HIT/MISS/BYPASS/EXPIRED and cache-eligible requests separated?
- **Status:** Do you have internal `stub_status` or equivalent metrics? Are rates computed via counter deltas?
- **Host:** Have you observed CPU, memory, file descriptors, run queue, disk, NICs, and socket drops?
- **Backend:** Do you have app latency, queues, database/dependency metrics, and request correlation IDs?
- **Load test:** Are workload, payload, headers, TLS, connection reuse, cache state, and offered rate representative?
- **Generator:** Does the load generator have enough CPU/network without becoming the bottleneck?
- **Repeatability:** Do you have warm-up, steady-state, cooldown, and multiple runs?
- **Change isolation:** Are you changing only one group of variables with a clear hypothesis each time?
- **Rollback:** Do you have a baseline and previous configuration to revert to?

## 21. Summary

1. **Measure before tuning.** Performance must be evaluated across the entire path: client → Nginx → upstream → dependencies.
2. **Latency needs percentiles.** p50 describes the median; p95/p99 expose tail latency that averages can hide.
3. **Throughput is not just RPS.** Record successful RPS, bytes/s, offered load, and concurrency.
4. **Error rate needs a definition.** Separate 4xx, 5xx, 499, timeouts, transport failures, and business errors.
5. **Nginx access logs are a key timing source.** Read `$request_time` alongside upstream connect/header/response times to isolate issues.
6. **`stub_status` provides counters and connection snapshots.** Calculate RPS from counter deltas; it does not provide percentiles or upstream timing.
7. **Measure both the OS and the backend.** CPU, queues, network, disk, database, and dependencies can all be bottlenecks.
8. **Load tests must be repeatable.** Use a production-like workload, warm-up, steady state, stepped ramping, and check the generator.
9. **Find saturation using latency, throughput, and errors together.** Do not optimize one metric while ignoring other SLOs.
10. **Change with a hypothesis and baseline.** Test one configuration group at a time, re-run the same workload, and keep only evidence-backed changes.

Nginx is only one hop in the request path. Measuring at the right milestones, analyzing percentiles, throughput, and errors, and correlating with upstream/backend telemetry will pinpoint where optimization is needed. Every configuration change must be proven with before/after measurements under equivalent conditions.

**Official References:**

- [Nginx log module — access_log and log_format](https://nginx.org/en/docs/http/ngx_http_log_module.html)
- [Nginx core module — request processing variables](https://nginx.org/en/docs/http/ngx_http_core_module.html#variables)
- [Nginx stub status module](https://nginx.org/en/docs/http/ngx_http_stub_status_module.html)
- [Nginx upstream module — upstream timing variables](https://nginx.org/en/docs/http/ngx_http_upstream_module.html)
- [Nginx proxy module — proxy timeouts and buffering](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)
- [wrk — HTTP benchmarking tool](https://github.com/wg/wrk)
- [k6 documentation — load testing](https://grafana.com/docs/k6/latest/)