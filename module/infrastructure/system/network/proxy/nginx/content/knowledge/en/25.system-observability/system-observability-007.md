# Detecting Traffic Imbalance Between Upstreams

## 1. What is upstream imbalance?

Nginx can distribute requests across multiple backends in an upstream group. When backends have equivalent capacity and the load-balancing policy is round robin with equal weights, traffic is usually distributed relatively evenly over a sufficiently long observation window. In practice, however, one backend may receive too many requests, one backend may receive almost no traffic, or request counts may be equal while one node bears most of the processing time and data volume.

Common signs include:

- An upstream server receives an abnormally high share of requests relative to its configured weight.
- A node has a low request count yet very high open connections or processing time.
- One backend has higher p95/p99 latency, timeouts, or 5xx rates than its peers.
- Requests are repeatedly retried from a failing backend to other backends, causing attempt counts to diverge from initial request counts.
- One node holds many long-lived WebSocket/gRPC connections, retaining resources longer than nodes handling only short requests.
- A backend receives no requests despite being declared in the upstream group.

You cannot conclude imbalance from a single number. You must compare **request count, attempt count, bytes, latency, error rate, and active connections** against the load-balancing algorithm, weights, health state, and workload characteristics.

```mermaid
flowchart TD
    A["Collect access logs and backend metrics"]
    B["Group by upstream server"]
    C["Compare requests / attempts / bytes / latency"]
    D{"Deviates from expected distribution?"}
    E["Check weights and algorithm"]
    F["Check retries, sticky sessions, health"]
    G["Correlate CPU, queues, connections, and network"]
    H["Adjust in a controlled manner and re-measure"]
    I["Save baseline and continue monitoring"]
    A --> B --> C --> D
    D -->|No| I
    D -->|Yes| E --> F --> G --> H --> I
```

This lesson belongs to the **System Observability** chapter of the **NETWORK_PROXY_NGINX** module. The module practices Nginx as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, and TLS/HTTPS, expanding into caching, WebSocket, gRPC, access control, rate limiting, logging, and diagnosing errors in front of backends.

**Learning objectives:**

- Read upstream variables in access logs to identify which backend was chosen.
- Measure request and attempt distributions and compare against configured weights and algorithms.
- Recognize the impact of retries, sticky sessions, health checks, and long-lived connections.
- Combine Nginx logs with backend CPU, latency, connection, and queue metrics.
- Distinguish global `stub_status` metrics from per-upstream detailed metrics.
- Build an investigation workflow and verify changes after configuration updates.

## 2. Understanding the load-balancing policy before evaluating

Even distribution is not always the goal. Before measuring, read the upstream configuration and identify the active algorithm.

### Default round robin and weights

If no other algorithm is declared, Nginx uses weighted round robin. With equal-weight servers, request counts tend to converge over a sufficiently long interval. When weights are declared, expected shares follow the total weight.

Example:

```nginx
upstream api_backend {
    server 10.0.1.11:8080 weight=5;
    server 10.0.1.12:8080 weight=3;
    server 10.0.1.13:8080 weight=2;
}
```

Total weight is 10, so approximate expected request shares are:

| Backend | Weight | Expected request share |
| --- | ---: | ---: |
| 10.0.1.11:8080 | 5 | 50% |
| 10.0.1.12:8080 | 3 | 30% |
| 10.0.1.13:8080 | 2 | 20% |

If logs show shares of 49%, 31%, and 20% over a sufficiently long window, that may be the exact expected distribution. Do not alert simply because three nodes do not each receive one-third of traffic.

### least_conn

```nginx
upstream api_backend {
    least_conn;

    server 10.0.1.11:8080;
    server 10.0.1.12:8080;
    server 10.0.1.13:8080;
}
```

`least_conn` chooses the server with the fewest active connections, factoring in weights if servers have different weights. Cumulative request counts can differ while still obeying policy, because new requests are sent to whichever node currently has fewer active connections at selection time.

This algorithm is useful when connection lifetimes vary significantly, though it does not directly measure CPU, query complexity, or data volume.

### ip_hash and hash

`ip_hash` keeps clients with the same IP address on the same server as long as the server group does not change. Large client groups behind NAT can create skewed load. When server membership/state changes, mappings can shift.

With `hash`, Nginx selects a server based on a configured key:

```nginx
upstream cache_backend {
    hash $request_uri consistent;

    server 10.0.2.11:8080;
    server 10.0.2.12:8080;
    server 10.0.2.13:8080;
}
```

If the key has low cardinality or a few hot keys dominate, request distribution can skew even when the algorithm operates correctly. Consistent hashing reduces key remapping during membership changes, but it does not guarantee uniform workload.

### random and variants

Nginx supports `random` and an optional `two least_conn` mode to pick randomly among candidates and then compare connection counts. When investigating, note the algorithm, weights, and keys in use; do not apply a 50/50 standard to a group using `ip_hash` or URI hashing.

## 3. Identifying upstream servers from access logs

The most important variable for knowing which backend received a request is `$upstream_addr`. Combine it with status and timing variables:

| Variable | Meaning |
| --- | --- |
| `$upstream_addr` | Address of upstream servers attempted |
| `$upstream_status` | Status received from each upstream attempt |
| `$upstream_connect_time` | Time to establish upstream connection |
| `$upstream_header_time` | Time until receiving upstream response headers |
| `$upstream_response_time` | Total response time from upstream |
| `$upstream_bytes_sent` | Bytes Nginx sent to upstream |
| `$upstream_bytes_received` | Bytes Nginx received from upstream |
| `$upstream_cache_status` | Upstream cache status such as HIT, MISS, BYPASS, or EXPIRED |
| `$request_time` | Total request processing time at Nginx, from reading first client byte to writing log after response |
| `$status` | Final status Nginx returned to client |
| `$proxy_host` | Upstream host/name used by `proxy_pass` |

These variables belong to the HTTP upstream module. For requests not routed through an upstream, some fields may be empty or hold special values.

### Per-request JSON logging

Declare `log_format` in the `http` context:

```nginx
http {
    log_format upstream_json escape=json
        '{'
          '"time":"$time_iso8601",'
          '"request_id":"$request_id",'
          '"host":"$host",'
          '"upstream_group":"$proxy_host",'
          '"upstream_addr":"$upstream_addr",'
          '"upstream_status":"$upstream_status",'
          '"connect_time":"$upstream_connect_time",'
          '"header_time":"$upstream_header_time",'
          '"response_time":"$upstream_response_time",'
          '"upstream_bytes_sent":"$upstream_bytes_sent",'
          '"upstream_bytes_received":"$upstream_bytes_received",'
          '"cache_status":"$upstream_cache_status",'
          '"request_time":"$request_time",'
          '"status":$status,'
          '"method":"$request_method",'
          '"uri":"$uri"'
        '}';

    server {
        access_log /var/log/nginx/upstream-access.json upstream_json;

        location /api/ {
            proxy_pass http://api_backend;
        }
    }
}
```

`escape=json` escapes special characters in variables to produce valid JSON; this feature was added in Nginx 1.11.8. `$upstream_bytes_received` has been available since 1.11.4 and `$upstream_bytes_sent` since 1.15.8. Check version and modules before using on older builds. Log only `$uri` instead of full `$request_uri` if query strings may contain tokens or sensitive data. Do not log `Authorization`, cookies, or secrets.

`$proxy_host` helps identify the group name used in `proxy_pass`; `$upstream_addr` identifies the actual peer. When using multiple upstream groups, internal redirects, or dynamic upstreams, keep both to distinguish the logical group from the backend address.

If the site uses proxy caching, also log `$upstream_cache_status` to separate cache HITs served without calling backends from MISS/BYPASS requests hitting upstreams. On a cache HIT, `$upstream_addr` may be empty because no backend was called for that request. When computing backend load distribution, count requests that actually went to upstreams and classify by cache status; folding all client requests into the denominator skews the percentages.

## 4. A single request can produce multiple upstream attempts

When Nginx tries a backend and retries another server, a single access log line can contain multiple values in `$upstream_addr`, `$upstream_status`, and timing variables. Attempts within the same group are typically separated by commas; different upstream groups across internal redirects may be separated by colons.

Illustrative example:

```text
upstream_addr="10.0.1.11:8080, 10.0.1.12:8080"
upstream_status="502, 200"
upstream_response_time="0.010, 0.083"
```

The request initially tried `10.0.1.11:8080`, received 502, then retried on `10.0.1.12:8080` and succeeded. Counting every address appearing in logs gives the second backend an attempt even though it was not necessarily the first backend chosen.

Build two separate metrics:

- **Request distribution:** counts the backend chosen on the first attempt per request, to evaluate the request distribution algorithm.
- **Attempt distribution:** counts all attempts, to reveal retry-induced load and frequently failing backends.

Do not count a single access log line as only one attempt when `$upstream_addr` lists multiple peers. Equally, do not count retried peers as independent client requests.

Upstream values are logged in attempt order; during analysis, preserve the positional alignment across `$upstream_addr`, `$upstream_status`, and timing variables. Parsers must handle both commas and colons rather than splitting strings arbitrarily.

## 5. Measuring distribution shares and comparing against weights

Under weighted round robin, the expected share of server $i$ is:

\[
p_i = \frac{w_i}{\sum_j w_j}
\]

Where $w_i$ is the weight of server $i$. With 10,000 requests and weights 5:3:2, expected request counts are approximately 5,000, 3,000, and 2,000.

Observed share:

\[
observed_i = \frac{requests_i}{\sum_j requests_j}
\]

Absolute deviation:

\[
deviation_i = observed_i - p_i
\]

Example:

| Backend | Expected | Observed | Deviation |
| --- | ---: | ---: | ---: |
| A (weight 5) | 50% | 49% | -1 percentage point |
| B (weight 3) | 30% | 38% | +8 percentage points |
| C (weight 2) | 20% | 13% | -7 percentage points |

Backend B is receiving a higher share than expected by configuration, while C receives less. This is a signal to investigate, not proof that Nginx picked the wrong server: check sample size, retries, health state, sticky policies, and how logs are aggregated.

### Choosing a sufficiently long time window

- Do not draw conclusions from the first few requests after a reload.
- Compare the same time window across backends.
- Separate peak hours, off-peak hours, and deployment windows.
- Use 5-minute/15-minute sliding windows alongside hourly/daily baselines.
- Set alert thresholds based on actual workload rather than one rigid threshold for all services.

With weighted round robin, distribution over a large set of stateless requests usually approaches weight ratios. With `least_conn`, `ip_hash`, and `hash`, request counts may not match weight ratios because the algorithms optimize for connection state or keys.

## 6. Request count does not equal backend load

Two backends can receive the same number of requests while bearing vastly different processing loads. For example, one search request might take 2 seconds and return 10 MB, while a health check request takes 2 ms and returns a few bytes.

Measure these in parallel:

| Metric group | Question to answer |
| --- | --- |
| Request count | How many requests did the backend receive? |
| Attempt count | How many times did Nginx attempt the backend? |
| Request/response bytes | How much data did the backend send/receive? |
| Connect time | Are there issues opening connections to the backend? |
| Header time | How long does the backend take to start returning responses? |
| Response time | How long does the backend take to finish responses? |
| Active connections | Are many sessions holding open connections? |
| CPU/memory | Is the node saturated on resources? |
| Queue/thread pool | Are requests queuing inside the backend? |
| Error/timeout rate | Which node frequently errors or gets retried? |

`$upstream_response_time` is the time Nginx measures for an upstream attempt, not pure application CPU time. It can include both backend processing and response transmission time. Correlate with internal application metrics to pinpoint the cause.

A node with low request count yet high response time and high active connections can still be overloaded, especially with streaming, large downloads, WebSockets, or long-lived gRPC streams.

## 7. Impact of retries and passive health checks

Nginx can try another upstream peer if a request hits conditions declared in `proxy_next_upstream` and eligible peers remain. Example:

```nginx
location /api/ {
    proxy_next_upstream error timeout http_502 http_503 http_504;
    proxy_next_upstream_tries 3;
    proxy_next_upstream_timeout 5s;

    proxy_pass http://api_backend;
}
```

A failing node can have a high initial-attempt request count while final responses are served by another node. Conversely, healthy nodes can receive extra attempts from retries. Analyze both `$upstream_addr` and `$upstream_status` to spot this pattern.

Do not enable retries mechanically for all requests. For non-idempotent requests, retries can cause duplicate actions if the application already processed the request before the connection dropped. Nginx has safeguards for non-idempotent requests; understand application semantics and `proxy_next_upstream` configuration before changing it.

### max_fails and fail_timeout

Passive health checks can be configured in `upstream`:

```nginx
upstream api_backend {
    server 10.0.1.11:8080 max_fails=3 fail_timeout=10s;
    server 10.0.1.12:8080 max_fails=3 fail_timeout=10s;
    server 10.0.1.13:8080 max_fails=3 fail_timeout=10s;
}
```

`max_fails` is the number of failed attempts within `fail_timeout` before Nginx temporarily considers the server unavailable; `fail_timeout` also defines how long the server is considered unavailable. Which conditions count depends on configuration and upstream error types. If an upstream group has only one server, `max_fails` and `fail_timeout` have no effect in removing that server from the group.

This is a passive health check: Nginx detects failures through live requests. It does not send periodic active probes to every server. Active health checks use the `health_check` directive in NGINX Plus; do not confuse this feature with passive failure handling in the open-source edition.

NGINX Plus also provides the `slow_start` parameter to gradually ramp traffic sent to a recovered or newly joined peer. `slow_start` is not available in NGINX Open Source; when using OSS, control node re-entry into the pool via operational procedures or external orchestration.

## 8. Sticky sessions and long-lived connections

Some policies intentionally keep a group of clients or keys on the same backend:

- `ip_hash` can pin many users behind the same NAT to one node.
- `hash $request_uri` can direct popular URIs to the same server.
- Cookie affinity at an upstream layer can preserve sessions.
- WebSocket/gRPC streams hold connections long-term, so a node with fewer new requests may still hold heavy resources.
- HTTP keepalive reduces TCP connection creation overhead, yet is not proof that requests are evenly distributed.

With `least_conn`, Nginx picks the peer with fewer active connections, not the peer with the idlest CPU. If backend A holds many WebSockets, backend B may receive more short requests; cumulative request counts will differ between the two nodes, yet this may be the intended behavior.

When assessing imbalance, account for affinity algorithms, NAT, key cardinality, session lifetimes, and protocol types. Do not remove sticky sessions merely to make request-count charts look prettier if the application requires session affinity.

## 9. Checking upstream status and limitations of stub_status

The `ngx_http_stub_status_module` module provides overview metrics of Nginx's HTTP activity, such as:

- Active connections.
- Accepted and handled connections.
- Total requests.
- Reading, Writing, and Waiting connections.

Example internal status endpoint:

```nginx
server {
    listen 127.0.0.1:8088;

    location = /nginx_status {
        stub_status;
        allow 127.0.0.1;
        deny all;
    }
}
```

`stub_status` is useful for seeing whether Nginx is experiencing abnormal connection/request growth. However, it does **not** provide per-upstream-server request distribution or active connections in the open-source edition. You cannot rely solely on this page to conclude how much traffic backend A receives compared to backend B.

With NGINX Open Source, per-upstream metrics can be built from access logs via a log collector/agent or an appropriate observability module. `nginx-prometheus-exporter` based on `stub_status` provides global Nginx metrics; it does not synthesize per-upstream metrics from `stub_status`.

NGINX Plus provides a dynamic API to observe upstream server states, including per-peer metrics such as requests/connections/failures depending on API version. Active health checks and the API require the proper license/edition. If using third-party tools such as VTS or log-reading exporters, evaluate compatibility, maintenance, endpoint security, and metric latency.

Do not expose status/API endpoints to the Internet. Restrict them via loopback, management networks, authentication, and appropriate firewalls.

## 10. Building dashboards and alerts to detect load skew

A useful dashboard should share a common time axis with one series per backend:

1. Request count and request rate by upstream address.
2. Request share vs. expected weight (only when the algorithm makes that applicable).
3. Attempt count and retry rate.
4. p50/p95/p99 upstream response time and connect time.
5. 5xx/timeout rate by backend.
6. Bytes sent/received and active connections.
7. CPU, memory, queues, thread pools, and network of each backend.

If upstreams use dynamic hostnames, containers, or IPs that change on each deploy, normalize `$upstream_addr` to an instance/service label via inventory or service discovery at log-processing time. Avoid collapsing all new addresses into an `unknown` label, as that hides the specific skewed node.

Example table over a 5-minute window:

| Backend | Request rate | Expected share | p95 response | 5xx rate | Active conn |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 480 req/s | 50% | 85 ms | 0.1% | 120 |
| B | 760 req/s | 30% | 420 ms | 4.2% | 510 |
| C | 190 req/s | 20% | 70 ms | 0.0% | 55 |

This table shows B receiving more traffic than its expected share while exhibiting high latency, errors, and connections. Check retries or sticky keys before concluding the round-robin algorithm is broken.

### Alerting suggestions

- Request share deviates from expected share beyond a threshold for consecutive windows.
- One backend receives zero requests while peers receive traffic.
- p95/p99 response time of one peer exceeds baseline or sibling peers.
- 5xx, timeout, or retry rate of one peer spikes sharply.
- Active connections or queues on one backend grow while other nodes stay idle.
- Total request rate climbs rapidly while one upstream peer does not scale proportionally.

Use sustained thresholds and minimum sample requirements to avoid alerting on low traffic or brief deployments. For `least_conn`, `hash`, or sticky sessions, base alerts more on latency, active connections, and backend saturation instead of request share alone.

## 11. Lab: measuring weighted round robin distribution

This lab uses three backends with weights 5:3:2. The goal is generating enough requests, logging `$upstream_addr`, and comparing observed shares against expected shares.

### Step 1 — prepare three backends

Run three test HTTP services on separate ports, for example:

- Backend A: `127.0.0.1:9101`
- Backend B: `127.0.0.1:9102`
- Backend C: `127.0.0.1:9103`

Each backend returns the same simple response and can include an identifying header `X-Backend: A/B/C` to verify which server handled the request. Run in staging or a lab machine; do not use production backends.

### Step 2 — declare upstream and logging

```nginx
http {
    upstream weighted_api {
        zone weighted_api 64k;

        server 127.0.0.1:9101 weight=5;
        server 127.0.0.1:9102 weight=3;
        server 127.0.0.1:9103 weight=2;
    }

    log_format weighted_audit
        '$time_iso8601 "$request_method $uri" '
        'upstream=$upstream_addr status=$upstream_status '
        'connect=$upstream_connect_time '
        'response=$upstream_response_time';

    server {
        listen 127.0.0.1:8090;
        server_name weighted-lab;

        access_log /tmp/nginx-weighted-audit.log weighted_audit;

        location / {
            proxy_pass http://weighted_api;
        }
    }
}
```

If the main configuration file already has `http {}`, add only `upstream`, `log_format`, and `server` inside the existing context; do not create a second `http` block. `zone` shares upstream state across workers; it is especially important when state and connection limits must be managed collectively.

### Step 3 — validate and send load

```bash
sudo nginx -t
sudo nginx -T
sudo systemctl reload nginx

for i in $(seq 1 10000); do
    curl -s http://127.0.0.1:8090/test >/dev/null
done
```

Use a sequential client to observe the baseline distribution. Afterward, you can increase concurrency in the lab environment to compare the effect of concurrent load. Do not run large benchmarks on machines serving live traffic.

### Step 4 — aggregate by upstream

Read `/tmp/nginx-weighted-audit.log`, group by backend address in the `upstream` field, count non-retried requests, and calculate shares:

```text
A: 4,990 requests -> 49.9%
B: 3,010 requests -> 30.1%
C: 2,000 requests -> 20.0%
```

This result is close to the expected 50/30/20 ratio. If a log line contains multiple addresses, separate first attempts from total attempts; do not count retries as independent requests when evaluating request distribution.

### Step 5 — induce anomalies and compare

In the lab, alter weights or stop one backend to observe:
- When weights change, expected shares change as well.
- When a backend fails, retries/passive health can make attempt distribution differ from request distribution.
- When using `ip_hash`, repeated requests from the same client stick to one node.
- When using `least_conn`, request counts may not split proportionally to weight if connection lifetimes vary.

Record configurations, change timestamps, and corresponding logs. Restore the lab configuration after testing.

### Step 6 — revert

Remove the test upstream/server blocks and test backends if no longer needed, run `nginx -t`, reload, and verify lab endpoints are no longer exposed. Keep sample data in the lab report if needed for comparison.

## 12. Imbalance diagnostic workflow

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| One backend receives more requests in round robin | Different weights, retries, or logs counting attempts | Read upstream config; separate first attempts from all attempts |
| Backend A receives few requests yet many active connections | Long-lived connections, WebSocket/gRPC, or slow requests | Compare active connections, session lifetimes, and response times |
| One backend receives zero requests | Server down, marked unavailable, DNS/resolve error, or config not reloaded | Check upstream config, error log, DNS, and health status |
| Request counts skewed by IP | `ip_hash`, NAT, or sticky sessions | Check algorithm and client IP distribution |
| A few URIs pile onto one node | Low-cardinality hash key or hot key | Check hash key and popular request URIs |
| Attempt count on failing node rises | `proxy_next_upstream` retries or backend timeouts | Read `$upstream_addr`, `$upstream_status`, and retry policy |
| All nodes slow yet request shares balanced | Entire backend pool overloaded or slow shared dependency | Correlate CPU, queues, DB, network, and p95/p99 |
| `stub_status` looks normal yet backends are skewed | `stub_status` lacks per-upstream metrics | Collect upstream access logs or use NGINX Plus API/appropriate agents |
| Log has multiple upstream values on one line | Request had multiple attempts or internal redirects | Parse delimiters and preserve ordering across upstream variables |
| One backend has higher 5xx than peers | Faulty node, config drift, or local dependency | Compare error logs, versions, configs, and per-node health |
| Weights changed yet distribution unchanged | Not reloaded, low request volume, or sticky/hash policy | Check `nginx -T`, reload success, and active algorithm |
| New backend gets very little traffic right after deploy | Health state, low weight, or `slow_start` in NGINX Plus | Check upstream parameters, running edition, and node join timestamp |

### Investigation sequence

1. Capture the loaded upstream configuration with `nginx -T`.
2. Identify algorithm, weights, server state, `max_fails`, `fail_timeout`, retries, and sticky policies.
3. Pull logs for the same time window and group by `$upstream_addr`.
4. Calculate request distribution by first attempt; calculate attempt distribution separately.
5. Compare against weight ratios only when using an algorithm where that applies.
6. Correlate response/connect times, bytes, 5xx, active connections, and backend metrics.
7. Check health checks, NAT, hash keys, long-lived connections, and retries.
8. Change one parameter at a time, reload after `nginx -t`, and re-measure over the same window.

## 13. Self-check exercises and suggested answers

**Exercise 1.** Three servers have weights 5:3:2. What are the expected request shares under weighted round robin?

*Hint:* 50%, 30%, 20% since total weight equals 10.

**Exercise 2.** Why shouldn't equal request counts be expected when using `least_conn`?

*Hint:* The algorithm selects the server with fewer active connections, so request counts depend on connection lifetimes.

**Exercise 3.** What does multiple addresses in `$upstream_addr` on the same line mean?

*Hint:* A request may have tried multiple peers due to retries or traversed multiple upstream groups/internal redirects.

**Exercise 4.** Distinguish request distribution and attempt distribution.

*Hint:* Request distribution counts the first-attempt peer per request; attempt distribution counts all attempts including retries.

**Exercise 5.** Why can a backend receive fewer requests yet still be overloaded?

*Hint:* Requests may be heavy or long-running, hold many connections, consume high CPU/memory, or build large queues.

**Exercise 6.** How can `ip_hash` cause load skew?

*Hint:* Clients with the same IP are pinned to the same node; many users behind NAT can concentrate onto one peer.

**Exercise 7.** Is `$upstream_response_time` pure application CPU time?

*Hint:* No. It measures upstream response time at Nginx, including processing and response transmission.

**Exercise 8.** Does `stub_status` provide request counts per upstream server?

*Hint:* No. It provides overall Nginx metrics; appropriate logs/agents/APIs are needed for per-upstream metrics.

**Exercise 9.** Do `max_fails` and `fail_timeout` belong to passive or active health checks?

*Hint:* Passive health checks, based on errors occurring on live requests.

**Exercise 10.** Why check retries before concluding a backend is selected too often?

*Hint:* A single request can generate multiple attempts and skew counts if a parser treats every address as an independent request.

**Exercise 11.** Backend A has high p95 and high active connections yet low request rate. What should be checked?

*Hint:* Connection lifetimes, WebSocket/gRPC, heavy requests, queues, and dependencies; do not just raise weights or switch algorithms.

**Exercise 12.** After changing weights, what must be verified?

*Hint:* `nginx -t`, actual effective config with `nginx -T`, successful reload, and distribution over a window with sufficient samples.

## 14. Implementation checklist and conclusion

- [ ] Document the load-balancing algorithm and weights of each upstream server.
- [ ] Enable access logs with `$upstream_addr`, `$upstream_status`, and upstream timings.
- [ ] Record `$upstream_cache_status` and separate cache HITs from requests actually reaching backends.
- [ ] Distinguish request counts from attempt counts when retries occur.
- [ ] Compare request shares against expected weights only when the algorithm supports that comparison.
- [ ] Monitor connect time, header time, response time, and bytes per peer.
- [ ] Correlate backend active connections, CPU, memory, queues, and network.
- [ ] Account for `ip_hash`, hash keys, NAT, WebSocket, gRPC, and session affinity.
- [ ] Inspect `proxy_next_upstream`, `max_fails`, `fail_timeout`, and health state.
- [ ] Do not use `stub_status` as a per-upstream metric; choose appropriate log collectors, exporters/modules, or the NGINX Plus API.
- [ ] Protect status/API endpoints and logs from unauthorized access.
- [ ] Use sufficiently long observation windows, baselines, and alert thresholds with minimum sample counts.
- [ ] Run `nginx -t`, reload, and verify distribution after every change.

**Conclusion:** Detecting upstream imbalance requires comparing observed traffic against the active Nginx policy. `$upstream_addr` shows which peers were attempted; status, connect/header/response timing, and byte variables help explain retries and real load. Under weighted round robin, request share can be compared against weight ratios; under `least_conn`, `ip_hash`, or `hash`, active connections, affinity, and keys must be considered. `stub_status` only provides global Nginx metrics in the open-source edition, so observing individual upstreams requires collecting logs, using suitable agents/modules, or the NGINX Plus API. Only change algorithms or weights after correlating logs, health, retries, and backend metrics.

### Official references

- [NGINX — ngx_http_upstream_module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html): upstream groups, weights, `least_conn`, `ip_hash`, `hash`, `max_fails`, `fail_timeout`, and upstream variables.
- [NGINX — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): `proxy_next_upstream` and retry behavior.
- [NGINX — ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html): `log_format`, `escape=json`, and `access_log`.
- [NGINX — ngx_http_stub_status_module](https://nginx.org/en/docs/http/ngx_http_stub_status_module.html): global connection/request metrics.
- [NGINX — ngx_http_upstream_hc_module](https://nginx.org/en/docs/http/ngx_http_upstream_hc_module.html): active health checks in NGINX Plus.
- [NGINX — API module](https://nginx.org/en/docs/http/ngx_http_api_module.html): upstream management and observation API in NGINX Plus.
