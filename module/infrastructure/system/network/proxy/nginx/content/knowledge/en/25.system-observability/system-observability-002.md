# The stub_status Page and the Meaning of Connection Metrics

## 1. What signals does stub_status provide?

Nginx includes the `ngx_http_stub_status_module` module to expose a plain-text HTTP status page. This page displays active client connections, accepted/handled connections, and total requests received. It also breaks current connections down into three states: `Reading`, `Writing`, and `Waiting`.

These metrics are useful for quickly answering:

- How many client connections is Nginx currently holding?
- Are connections in the phase of reading requests, sending responses, or waiting for the next request?
- How fast are new connections and requests growing?
- Are there signs of resource limits preventing Nginx from handling all accepted connections?
- Do keep-alive connections make up most of the current connections?

`stub_status` is a basic observability surface. It does not replace access logs, error logs, OS metrics, or per-upstream health checks. A status page tells you how many connections Nginx has; other logs and tools help determine which requests are slow, which backends are failing, or whether the host is running out of CPU, RAM, sockets, or file descriptors.

This lesson belongs to the **System Observability** chapter of the `NETWORK_PROXY_NGINX` module. The module practices Nginx as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS, while also extending to caching, WebSocket, gRPC, access control, rate limiting, logging, and diagnosing errors in front of backends.

### Learning objectives

After this lesson, you will be able to:

1. Check whether Nginx supports `stub_status`.
2. Create a status endpoint accessible only to monitoring sources.
3. Explain `Active connections`, `Reading`, `Writing`, and `Waiting`.
4. Distinguish the `accepts`, `handled`, and `requests` counters.
5. Calculate connection/request rates from two samples.
6. Interpret common metric patterns without jumping to conclusions.
7. Understand limitations of stub status regarding keep-alive, HTTP/2, and upstreams.
8. Combine stub status with access logs, error logs, and OS metrics.

## 2. Checking module support and syntax

The `ngx_http_stub_status_module` module is not built by default in every Nginx distribution. Official documentation indicates this module requires the `--with-http_stub_status_module` build option. Some distributions provide the module as a separate package or dynamic module.

Check build information:

```bash
nginx -V 2>&1
```

Look for `--with-http_stub_status_module` in the configure arguments. If the system uses a dynamic module, inspect the `load_module` configuration and corresponding module package. Do not load a module from a different version or build than the running Nginx binary.

If the `stub_status` directive reports `unknown directive`, check:

- Whether the running binary includes the stub status module.
- Whether the dynamic module has been installed and loaded before using the directive.
- Whether the running service uses the exact binary and configuration file you just checked.

Modern syntax:

```nginx
stub_status;
```

This directive is allowed in `server` and `location` contexts. Since Nginx 1.7.5, the syntax no longer needs the `on` parameter; the old `stub_status on` syntax is only for very old versions. On modern systems, use `stub_status;`.

## 3. Creating a secure status endpoint

A status endpoint should not be exposed publicly on the Internet. Even though it contains no business data, connection counts and request rates can reveal operational details. Allow access only from localhost, management networks, or monitoring hosts.

### 3.1. Serving only on loopback

Example for Nginx and collector running on the same host:

```nginx
server {
    listen 127.0.0.1:8081;
    server_name localhost;

    location = /basic_status {
        stub_status;
        access_log off;

        allow 127.0.0.1;
        allow ::1;
        deny all;
    }
}
```

`listen 127.0.0.1:8081` restricts the socket to loopback. `location = /basic_status` is an exact match for a single endpoint. `allow` and `deny` provide an additional access control layer; `access_log off` avoids writing an access log line for every scraper poll.

Validate the configuration and reload:

```bash
sudo nginx -t
sudo nginx -s reload
curl -i http://127.0.0.1:8081/basic_status
```

The expected output is HTTP 200 with plain-text status content. If you receive 404, check the server block/port and exact location. If you receive 403, check the source address and the order of `allow`/`deny`. If you receive 500 or a configuration error, read the error log and run `nginx -t`.

### 3.2. Collector on another host

If the monitoring system runs on another machine, do not bind the endpoint to a public address. Bind to a private management address, allow the exact scraper CIDR or IP, and also restrict via firewall/security group:

```nginx
server {
    listen 10.20.0.10:8081;
    server_name nginx-metrics.internal;

    location = /basic_status {
        stub_status;
        access_log off;

        allow 10.20.5.25;
        deny all;
    }
}
```

Replace the example addresses with the actual Nginx and collector IPs. Ensure management traffic does not traverse the public Internet. If Nginx sits behind a proxy, `allow`/`deny` evaluate the client address Nginx sees; configure Real IP only when the proxy chain is controlled and trusted proxies are accurately declared.

Do not use `allow all` for a public status endpoint. If additional authentication is needed, you can place Basic Authentication or management-network authentication in front, while still keeping the allowlist and firewall.

### 3.3. Inspecting the response

A sample response looks like:

```text
Active connections: 3
server accepts handled requests
 10 10 14
Reading: 0 Writing: 1 Waiting: 2
```

The second header line describes three counters in exact order:

1. `accepts`
2. `handled`
3. `requests`

The last line is a snapshot of current connections in three states. This is a point-in-time snapshot at sampling; a few milliseconds later, the values may have changed.

## 4. Meaning of current connection metrics

### 4.1. Active connections

`Active connections` is the current number of active client connections, including connections in the `Waiting` state.

An intuitive sanity check is comparing:

```text
Active connections ≈ Reading + Writing + Waiting
```

The states are sampled at the same instant, so the sum usually corresponds to active connections. When reading metrics, treat this as a sanity-check relationship; do not use a single snapshot to conclude there is a connection leak.

High active connections do not automatically mean the system is overloaded. An Nginx instance serving many keep-alive clients or long-lived connections can have high active connections with low CPU and good latency. Look at trends over time, worker count, connection limits, file descriptors, and latency.

### 4.2. Reading

`Reading` is the number of connections where Nginx is currently reading the request header from the client.

Short increases in `Reading` during traffic are normal. If this number stays consistently high or persists for long periods, check:

- Clients sending headers slowly or failing to finish them.
- Many new connections arriving simultaneously.
- Network connections experiencing latency or packet loss.
- `client_header_timeout` and header processing configuration.
- Anomalous conditions such as slow-header traffic.

`Reading` is not the number of request bodies currently uploading. This metric describes the phase of reading request headers.

### 4.3. Writing

`Writing` is the number of connections where Nginx is currently writing responses back to clients.

`Writing` can rise when Nginx is sending many responses, serving large files, streaming, or when clients receive data slowly. If `Writing` stays high over time, correlate:

- Response sizes and client speeds.
- `$request_time` and `$body_bytes_sent` in access logs.
- Response buffering and temporary files if using reverse proxy.
- Network throughput, retransmissions, and OS send queues.
- Long-lived connections such as WebSocket or streaming by application design.

High `Writing` does not prove the backend is slow. Nginx may have received the response quickly from the backend yet spend a long time sending data to the client.

### 4.4. Waiting

`Waiting` is the number of idle client connections waiting for the next request, typically keep-alive connections.

High `Waiting` can be a positive sign: clients are reusing connections instead of creating new TCP/TLS handshakes for every request. However, keep-alive also holds connection slots and file descriptors for a period of time.

When `Waiting` increases unusually, review:

- `keepalive_timeout` and `keepalive_requests`.
- Concurrent client count and connection reuse behavior.
- `worker_connections`, `worker_rlimit_nofile`, and OS file descriptor limits.
- Number of connections in `ESTABLISHED` state at the OS level.

Do not reduce `keepalive_timeout` solely to make the `Waiting` number lower. Too-short keep-alive can increase connection churn, TCP handshakes, and TLS handshakes. Tune based on capacity and real workload.

## 5. Meaning of accepts, handled, and requests

The three counters on the middle line are cumulative totals, unlike the three current-connection numbers.

### 5.1. accepts

`accepts` is the total number of client connections Nginx has accepted since the counters started. It counts connections, not HTTP requests.

A client can open one connection and send multiple requests over that same connection. Therefore, `accepts` does not necessarily increment by one for each page load or API call.

### 5.2. handled

`handled` is the total number of connections Nginx has handled. Normally `handled` equals `accepts`. The two values can differ when a resource limit is reached, such as `worker_connections`.

If `accepts` grows faster than `handled`, that is a signal to investigate capacity and connection limits. However, stub status does not provide a dedicated `dropped` counter; do not interpret this difference as an exact dropped count. Correlate error logs, worker limits, and OS sockets/file descriptors.

### 5.3. requests

`requests` is the total number of HTTP requests clients have sent to Nginx.

A keep-alive connection can carry multiple requests. HTTP/2 additionally allows multiple concurrent streams/requests over a single connection. Therefore:

- `requests` is typically larger than `accepts` when connections are reused.
- The `requests / accepts` ratio is a rough indicator of requests per connection in a measurement interval.
- `Active connections` is not the number of requests currently being processed concurrently.
- `stub_status` does not display active HTTP/2 streams or break down metrics per virtual host.

Do not directly compare `requests` with `active connections` as if they were the same type of quantity.

### 5.4. Distinguishing snapshots and cumulative counters

| Line | Field | Metric type | Meaning |
|---|---|---|---|
| 1 | Active connections | Current | Number of currently active client connections |
| 2 | Reading | Current | Currently reading request headers |
| 2 | Writing | Current | Currently sending responses |
| 2 | Waiting | Current | Idle keep-alive connections |
| 3 | accepts | Cumulative total | Accepted client connections |
| 3 | handled | Cumulative total | Handled connections |
| 3 | requests | Cumulative total | Received HTTP requests |

Snapshots can fluctuate up and down continuously. Cumulative counters normally increase; if a counter decreases compared to the previous reading, a restart/redeploy or counter reset may have occurred. Do not compute a delta across a reset boundary as if it were negative traffic.

## 6. Calculating rates from two samples

A single `stub_status` page does not directly display requests/second or connections/second. To calculate rates, you must read two snapshots separated by a known time interval.

Suppose at time `t1`:

```text
accepts  = 10000
handled  = 10000
requests = 25000
```

After 10 seconds, at `t2`:

```text
accepts  = 10200
handled  = 10200
requests = 28600
```

Then:

```text
new connections per second
= (10200 - 10000) / 10
= 20 connections/s

requests per second
= (28600 - 25000) / 10
= 360 requests/s

requests per accepted connection
= (28600 - 25000) / (10200 - 10000)
= 18 requests/connection
```

These are averages over the 10-second window. Increasing or decreasing the sampling interval changes the smoothness and sensitivity of the metrics. Sampling windows that are too short fluctuate easily; windows that are too long can hide short bursts.

### 6.1. General calculation

For two snapshots separated by `Δt` seconds:

```text
accepts_per_second
= (accepts_t2 - accepts_t1) / Δt

requests_per_second
= (requests_t2 - requests_t1) / Δt

handled_per_second
= (handled_t2 - handled_t1) / Δt
```

If a counter at `t2` is smaller than at `t1`, mark the interval as invalid and take a new baseline. Do not use a negative delta to generate metrics.

### 6.2. Reading the requests/accepts ratio

If a measurement interval has 1,000 requests and 100 new connections, the rough ratio is 10 requests per new connection. An increasing ratio may reflect better connection reuse via keep-alive or HTTP/2.

This is not an absolute efficiency ratio. The result is also affected by connections that already existed before the measurement window, requests spanning across sampling boundaries, HTTP/2 multiplexing, and client reconnects. Use it as a trend signal rather than a standalone KPI.

If the number of new connections in the measurement window is 0, this ratio is undefined; requests can still flow over previously opened connections. Do not replace a denominator of 0 with 1 to produce a fake number.

## 7. Interpreting metric patterns and diagnostics

| Observation | Initial interpretation | What to check next |
|---|---|---|
| Active rises, Reading rises | Many new connections or slow client headers | Connection rate, client header timeout, network |
| Active rises, Writing rises | Many responses being sent or slow clients receiving | Response size, request time, network send queue |
| Active rises, Waiting rises | Many idle keep-alive connections | Keep-alive policy, client population, worker connection capacity |
| Waiting high, CPU/latency stable | Likely normal connection reuse | File descriptors, `worker_connections`, and long-term trends |
| accepts rises, handled does not match | Possibly hitting resource limits | Error log, `worker_connections`, file descriptor limit |
| requests/s rises, accepts/s stable | Likely more requests over existing connections | Keep-alive, HTTP/2, client workload |
| Active keeps rising, does not drop after peak | Long-lived connections, slow clients, or unreleased connections | WebSocket/stream, timeouts, OS socket state |
| stub_status unreachable | Issue with endpoint, module, or ACL | `nginx -t`, `nginx -V`, listener, `allow`/`deny`, and error log |

### 7.1. Client connections are not upstream connections

`stub_status` reports client connection status to Nginx. When Nginx proxies a request, it can also open a separate connection to the upstream. This page does not directly show backend connection counts, failing peers, or requests queued for upstreams.

To investigate backends, combine access logs with `$upstream_addr`, `$upstream_status`, `$upstream_connect_time`, `$upstream_header_time`, and `$upstream_response_time`. If per-upstream-peer metrics are needed, use an upstream monitoring mechanism suitable for your Nginx version/edition and deployment architecture.

### 7.2. Active connections and worker_connections

`worker_connections` limits the number of simultaneous connections a worker can open; this limit includes connections to clients and to upstreams. A proxied request can consume one connection slot on the client side and one slot on the upstream side while both connections coexist.

Therefore, do not divide `Active connections` directly by `worker_processes × worker_connections` and treat the result as an exact capacity percentage. You must account for upstream connections, listeners, keep-alive, internal connections, and OS file descriptor limits. `stub_status` only reflects the client side and cannot replace complete connection usage measurement.

### 7.3. Keep-alive and long-lived connections

`Waiting` represents idle keep-alive connections, whereas WebSocket or streams can keep long-lived connections in an active state. These applications alter the `Reading`/`Writing`/`Waiting` distribution differently than short request/response APIs.

When seeing high active counts, classify the workload before tuning timeouts. Shortening timeouts frees connection slots but also forces clients to reconnect more often, increasing CPU and handshakes. Increasing timeouts improves connection reuse but requires more connection slots and file descriptors.

## 8. Combining stub_status with logs and OS metrics

### 8.1. Logging status variables

The module provides variables usable in `log_format`:

- `$connections_active`
- `$connections_reading`
- `$connections_writing`
- `$connections_waiting`

These variables have been available since Nginx 1.3.14. You can log a status sample whenever the endpoint is called:

```nginx
http {
    log_format connection_sample
        '$time_iso8601 '
        'active=$connections_active '
        'reading=$connections_reading '
        'writing=$connections_writing '
        'waiting=$connections_waiting';

    server {
        listen 127.0.0.1:8081;

        location = /basic_status {
            stub_status;
            access_log /var/log/nginx/connection-sample.log connection_sample;
            allow 127.0.0.1;
            deny all;
        }
    }
}
```

In this example, access logging is enabled on the endpoint to record one sample per collector call. If you do not need sample logs, use `access_log off` as in the earlier configuration. Avoid scraping too frequently just to generate many log lines; pick a period matching your monitoring resolution.

### 8.2. Correlating with the operating system

On Linux, the following commands help inspect limits and socket states:

```bash
ss -s
ss -tan state established
ulimit -n
cat /proc/$(cat /run/nginx.pid)/limits
```

Depending on the system, the PID path may differ; use the exact `pid` path in the Nginx configuration with appropriate read permissions. `ulimit -n` shows the current shell's limit, not necessarily the limit of the running Nginx process. `/proc/<pid>/limits` shows the specific process limits.

You can also use:

```bash
pidstat -u -r -d -p ALL 1
iostat -xz 1
vmstat 1
```

These tools provide CPU, memory, I/O, run queue, and system state. They help distinguish high connections caused by legitimate traffic from a host bottlenecked on resources.

### 8.3. Collector integration

A collector can poll `/basic_status`, parse the metric lines, and emit time series. Example metrics to store:

| Metric | Source | Type |
|---|---|---|
| `nginx_connections_active` | Active connections | Gauge |
| `nginx_connections_reading` | Reading | Gauge |
| `nginx_connections_writing` | Writing | Gauge |
| `nginx_connections_waiting` | Waiting | Gauge |
| `nginx_connections_accepted_total` | accepts | Counter |
| `nginx_connections_handled_total` | handled | Counter |
| `nginx_http_requests_total` | requests | Counter |

A Gauge is a current value that can rise or fall. A Counter is a cumulative total; the metrics system should compute rates via delta/counter functions and handle counter resets. The metric names in the table are suggested names for a collector, not mandatory endpoint names or Nginx variables.

If using Prometheus, an exporter can read stub status and convert data into metrics format. Protect both the source endpoint and the exporter; do not expose the status page publicly just for external scrapers to access directly.

## 9. Limitations to remember

`stub_status` provides only a small set of connection metrics and request counters. It does not display:

- CPU, RAM, disk I/O, or file descriptor usage.
- Response counts by 2xx/3xx/4xx/5xx codes.
- p50/p95/p99 latency.
- Requests in flight per location or virtual host.
- Status and latency of individual upstream peers.
- Cache hit ratio, bytes in/out, or request queues.
- Concurrent HTTP/2 streams.

To obtain those data points, combine access logs, error logs, OS metrics, application metrics, and appropriate exporters/monitoring APIs. Nginx Plus has an extended status API; that is a different feature from basic `stub_status` in Nginx Open Source. Do not infer data that is absent from the stub status page.

## 10. Lab: observing status under connections and requests

This lab runs a dedicated Nginx listener on loopback, then sends requests to observe the counters. The commands are practice instructions; they were not executed in a live environment while authoring the lesson.

### 10.1. Adding the status endpoint

In your Nginx configuration, add the following server block inside the `http` context:

```nginx
server {
    listen 127.0.0.1:18081;
    server_name localhost;

    location = /basic_status {
        stub_status;
        allow 127.0.0.1;
        deny all;
    }

    location / {
        default_type text/plain;
        return 200 "nginx lab\n";
    }
}
```

If the module is missing, install/build the proper module first. If Nginx already has an `http` block, do not create a nested `http` block.

### 10.2. Validating and taking the first snapshot

```bash
sudo nginx -t
sudo nginx -s reload
curl -s http://127.0.0.1:18081/basic_status
```

Record the three counters and current states. Send several requests:

```bash
for n in 1 2 3 4 5; do
    curl -s http://127.0.0.1:18081/
done

curl -s http://127.0.0.1:18081/basic_status
```

`requests` will increase according to the sent requests. `accepts` only increases when new client connections are accepted; `curl` in a loop may open a new connection per invocation because separate curl processes do not share a connection pool.

### 10.3. Observing keep-alive

You can use a client that holds a connection or an HTTP tool supporting keep-alive to send multiple requests over the same connection. Compare `accepts` and `requests` before/after.

When a connection is reused, `requests` can increase more than `accepts`. After the client stops sending requests, the keep-alive connection may appear under `Waiting` until timeout or until the client closes the connection.

### 10.4. Observing pending connections

Open a TCP connection to the listener and hold it open without sending a complete request header. For example, using `nc` if installed on the system:

```bash
nc 127.0.0.1 18081
```

In another terminal, call the status endpoint. A connection partially sending a header may cause `Reading` to increase. Exact behavior depends on how the client and OS transmit data; do not leave test connections open too long in shared environments.

Then send a complete HTTP request or close the connection with `Ctrl+C`, and observe the status again.

### 10.5. Cleaning up the lab

Remove only the lab server block you added, run `nginx -t`, and reload a valid configuration. Stop or remove only resources you created for the lab. Do not alter production listeners or status endpoints.

## 11. Self-check exercises

1. **Active connections:** Does `Active` include `Waiting`?  
   **Answer:** Yes. Active is the total active client connections, including idle keep-alive connections in the `Waiting` state.

2. **Reading:** Which phase does `Reading` describe?  
   **Answer:** Nginx reading request headers from clients; not the number of upload bodies in transit.

3. **Writing:** What might sustained high `Writing` suggest?  
   **Answer:** Many responses being sent, slow clients receiving, large responses, or streaming; correlate with request time and network.

4. **Waiting:** Is high `Waiting` always an error?  
   **Answer:** No. It may reflect healthy keep-alive connection reuse; also check connection capacity and file descriptors.

5. **accepts and requests:** Why can `requests` be greater than `accepts`?  
   **Answer:** A keep-alive connection can carry multiple requests; HTTP/2 also multiplexes multiple streams/requests over one connection.

6. **handled:** What does `accepts` growing faster than `handled` suggest?  
   **Answer:** Nginx may be hitting a resource limit such as `worker_connections`; stub status does not provide a separate `dropped` counter.

7. **Rate:** `requests` rises from 5,000 to 8,000 in 15 seconds. What is the average request rate?  
   **Answer:** (8,000 − 5,000) / 15 = 200 requests/second.

8. **Counter reset:** What should you do if a current counter is lower than the previous snapshot?  
   **Answer:** Treat the interval as reset, establish a new baseline, and do not compute a delta across that boundary.

9. **Upstream:** Does `stub_status` indicate which backend is slow?  
   **Answer:** No. Use `$upstream_*` in access logs or another upstream monitoring mechanism.

10. **HTTP/2:** Does `Active connections` equal the number of running HTTP requests?  
    **Answer:** No. An HTTP/2 connection can carry multiple concurrent streams/requests.

## 12. Checklist and references

Before using `stub_status` in operations, verify:

- [ ] Nginx binary has `ngx_http_stub_status_module`.
- [ ] Modern `stub_status;` syntax is used.
- [ ] Endpoint uses an exact location and is exposed only on loopback or a management network.
- [ ] Appropriate allowlist and firewall rules exist; status page is not exposed to the Internet.
- [ ] Collector can reach and parse the response.
- [ ] Current gauges are distinguished from cumulative counters.
- [ ] `requests/s` and `accepts/s` are calculated using deltas over time.
- [ ] Counter resets are handled before computing rates.
- [ ] `Active = Reading + Writing + Waiting` is understood as a snapshot check.
- [ ] High `Waiting` is not treated as an error if keep-alive is functioning normally.
- [ ] `accepts` and `handled` are compared against worker/file descriptor limits.
- [ ] `Active connections` is not treated as concurrent request count, especially with HTTP/2.
- [ ] Access logs, error logs, and OS metrics are combined.
- [ ] Stub status is not expected to provide latency or per-upstream status.
- [ ] `nginx -t` succeeds before reload.

Official references:

- [Nginx — ngx_http_stub_status_module](https://nginx.org/en/docs/http/ngx_http_stub_status_module.html): syntax, context, counters, and connection variables.
- [Nginx — ngx_http_access_module](https://nginx.org/en/docs/http/ngx_http_access_module.html): restricting access by client address.
- [Nginx — Beginner’s Guide](https://nginx.org/en/docs/beginners_guide.html): testing configuration and safe reloads.
- [Nginx — ngx_http_api_module](https://nginx.org/en/docs/http/ngx_http_api_module.html): reference for differences between basic stub status and the extended Nginx Plus status API.

**Remember:** `stub_status` is a snapshot of client connections along with three total counters. `Active` includes `Reading`, `Writing`, and `Waiting`; `accepts` counts connections, `requests` counts HTTP requests. Sample over time to compute rates, read trends instead of single snapshots, protect the endpoint, and combine other logs/metrics before concluding Nginx is running out of resources.
