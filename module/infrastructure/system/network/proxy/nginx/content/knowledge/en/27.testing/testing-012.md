# Distinguishing Test Load, Load Generator Limits, and System-Under-Test Limits

A load test may report that Nginx achieves only 2,000 requests/second, yet that number alone does not tell whether Nginx hit its ceiling or the load generator ran out of sending capacity. If the load generator saturates CPU, exhausts file descriptors, runs out of ephemeral TCP ports, or saturates its network link, the system under test may still have plenty of unused capacity. Conversely, a healthy generator can push traffic past what Nginx or the backend can sustain, driving up latency and error rates.

To draw sound conclusions about Nginx capacity, you must measure **offered/target load**, **actual achieved load**, **load generator resources**, and **system-under-test resources** simultaneously. You must distinguish concurrency-driven models from arrival-rate models, inspect limits across client, network, Nginx, and backend, and ramp load in steps to isolate the bottleneck.

This lesson presents how to design workloads, spot load generator limits, measure Nginx and backend ceilings, use k6 or wrk appropriately, analyze results, and write reproducible reports.

## 1. Anatomy of a Load Test

A load test for an Nginx reverse proxy typically spans these components:

1. **Load generator:** produces HTTP/TLS requests per the defined workload.
2. **Network path:** DNS, routing, NAT, firewalls, load balancers, and links between generator and Nginx.
3. **Nginx:** accepts connections, terminates TLS, picks virtual host/location, checks cache, and proxies to upstreams.
4. **Backend:** processes requests and queries databases/caches or downstream dependencies.
5. **Telemetry:** collects metrics and logs across generator, Nginx, backend, and network.

Diagram:

~~~mermaid
flowchart LR
    G[Load generators] --> Nw[DNS / NAT / Network]
    Nw --> P[Nginx proxy]
    P --> A[Application upstream]
    A --> D[(Database / Cache)]
    G -. generator CPU, VUs, errors .-> M[Metrics and logs]
    P -. connections, latency, status .-> M
    A -. CPU, queue, DB time .-> M
    Nw -. throughput, drops, RTT .-> M
~~~

Results are meaningful only when the request path is known. If measuring the public Nginx edge, the generator must traverse the same DNS, TLS, and load balancer path as real clients. If isolating reverse-proxy overhead, you can run a separate direct-to-backend benchmark in a test environment. Those two tests answer different questions and must not be conflated into one result.

## 2. Distinguishing Target Load, Achieved Load, and System Capacity

Reports must separate at least three quantities:

| Quantity | Question | Example |
|---|---|---|
| **Target load** | How many requests or concurrency did the test intend to generate? | 500 requests/second, 300 concurrent connections |
| **Achieved load** | How much did the generator actually send and complete? | 420 requests/second, 250 active VUs |
| **SUT capacity** | How much did the tested system handle under stated conditions? | 420 requests/second at p95 180 ms and 0.2% error rate |

SUT stands for **System Under Test**. If target load is 500 RPS yet the generator achieves only 420 RPS while running at 100% CPU with dropped iterations, you cannot conclude Nginx maxes out at 420 RPS. The test has not established Nginx's ceiling.

Conversely, if the generator sustains all 500 RPS with generator CPU headroom and unsaturated network while Nginx or backend errors/latency breach thresholds, that is solid evidence the SUT is reaching its limit under the current workload.

### 2.1. RPS, Concurrency, and Connection Counts Are Not the Same

- **RPS (requests per second):** requests started or completed per second; reports must state whether started or completed requests are counted.
- **Concurrency:** requests/iterations actively executing at the same instant.
- **Connections:** open TCP or HTTP connections. One keepalive connection can serve many requests.
- **Virtual users (VU):** simulated user workers in a load tool. One VU does not necessarily map 1:1 to a TCP connection or a real user.

For instance, 100 keepalive connections can drive hundreds of requests/second when responses are fast. Conversely, 1,000 connections may yield very few requests/second if each request blocks for a long time.

### 2.2. Estimating Concurrency with Little's Law

In steady state, Little's Law gives the approximation:

\[
L = \lambda \times W
\]

Where:

- \(L\): average number of requests in the system.
- \(\lambda\): average throughput, e.g., requests/second.
- \(W\): average processing time in seconds.

For example, if a workload completes 500 requests/second at an average response time of 0.2 seconds:

\[
L = 500 \times 0.2 = 100
\]

Roughly 100 requests are concurrently in flight on average in steady state. If average response time rises to 2 seconds at the same arrival rate:

\[
L = 500 \times 2 = 1,000
\]

Concurrency demand jumps tenfold. This explains why a generator with too low a max VU cap cannot sustain the target arrival rate once the system slows down.

The formula is a steady-state mean approximation; it does not replace measuring latency distributions, queues, and actual concurrency.

## 3. Closed Model vs. Open Model

How the generator schedules requests heavily shapes test conclusions.

### 3.1. Closed Model: Client Waits for Response Before Sending Next

In a closed model, each virtual user sends a request, waits for the response to finish, and then begins the next iteration. When the SUT slows down, each VU automatically slows its sending rate.

Example for one VU:

~~~text
Send request -> wait 200 ms for response -> think 100 ms -> send next request
~~~

Advantages:

- Easy to simulate user cohorts that wait for results.
- Concurrency is cleanly bounded by VU count.
- Useful for inspecting latency at a fixed concurrency level.

Limitations:

- When the SUT slows down, offered load drops alongside it.
- The generator stops applying pressure at the intended arrival rate.
- Latency can look better than real users experience when arrivals are independent of response times—a form of **coordinated omission**.

Tools such as **wrk** typically generate closed-model load: each connection sends the next request only after the previous finishes. Option **-c** sets connection count, not a fixed arrival rate.

### 3.2. Open Model: Requests Arrive at a Predetermined Rate

In an open model, the generator schedules requests at a target arrival rate independent of whether prior requests have completed. If the SUT slows down, in-flight requests and required concurrency climb.

Example:

~~~text
Target 300 requests/second
At each interval, generator keeps emitting requests on schedule
Slow responses -> in-flight request count rises
Insufficient VUs -> iterations are dropped and must be logged
~~~

An open model fits workloads where external traffic arrives independently of server slowdowns, such as APIs receiving requests from many independent clients.

Advantages:

- Keeps offered load near target as SUT latency rises.
- Clearly exposes queue buildup and overload cliffs.
- Well-suited for validating SLOs at a committed arrival rate.

Limitations:

- Requires sufficient VUs, CPU, memory, and network on the generator.
- If VUs run short, the arrival schedule cannot be honored.
- Requires tracking `dropped_iterations` or equivalent metrics; looking only at completed RPS is insufficient.

### 3.3. Choosing a Model by Question

| Objective | Suitable model | Metrics to inspect |
|---|---|---|
| Measure latency at fixed concurrency | Closed model | VUs/connections, achieved RPS, p95/p99 |
| Validate SLO at 300 RPS | Open model | Scheduled/achieved iterations, dropped iterations, error rate, latency |
| Find maximum proxy throughput | Step concurrency or arrival rate upward | Throughput, latency, generator headroom, and SUT utilization |
| Simulate traffic spikes | Open model with ramp/spike | Arrival rate, queue, dropped iterations, and recovery time |
| Simulate users reading pages then pausing | Closed model with think time | VU count, request mix, and pause times between actions |

No single model fits every test. Reports must specify the model, VU/connection count, arrival rate, and inter-request wait behavior.

## 4. Common Bottlenecks on the Load Generator

The generator can bottleneck before Nginx ever nears its limits. Watch these resource groups.

### 4.1. Tool CPU and Runtime

The generator spends CPU on:

- Building and serializing HTTP requests.
- Performing TLS handshakes and encryption/decryption.
- Parsing responses and running checks/assertions.
- Scheduling VUs, coroutines, or threads.
- Recording metrics, histograms, and logs.

Signs the generator is CPU-bound:

- Generator CPU pinned near 100%.
- Achieved RPS stops climbing despite higher target load.
- `dropped_iterations` climbs.
- SUT still has CPU and network headroom.
- Adding another generator node boosts total throughput noticeably.

Fresh TLS handshakes per connection burn far more CPU than keepalive requests. When measuring steady-state HTTP throughput over reused connections, preserve realistic connection reuse. When measuring TLS handshake capacity, build a dedicated connection-churn test.

### 4.2. File Descriptors

Each open socket typically consumes one file descriptor. Generators have descriptor limits at the process, user, or container level. If required connections exceed the limit, the tool fails opening sockets, establishes fewer connections, or drops achieved load.

Check on Linux:

~~~bash
ulimit -n
cat /proc/$(pgrep -n k6)/limits
~~~

Adjust the process name to the tool running. Shell `ulimit -n` does not necessarily match the limit of a service or container launched by systemd or a container runtime with its own limits.

If limits must be raised, update host/container policies and verify the live process limit. Do not raise limits arbitrarily; large descriptor tables still consume kernel memory and OS resources.

### 4.3. Ephemeral TCP Ports and Socket States

When a generator rapidly opens fresh connections to the same target, it can exhaust ephemeral source ports or accumulate `TIME_WAIT` sockets. NAT/conntrack between generator and SUT can also hit state-table or connection caps.

Quick inspection:

~~~bash
ss -s
ss -tan state time-wait | wc -l
ss -tan state established | wc -l
~~~

With high connection churn, inspect:

- OS ephemeral port range.
- `TIME_WAIT` and `ESTABLISHED` socket counts.
- NAT/conntrack limits.
- Whether keepalive is enabled and working.
- Whether the generator is unintentionally opening a new connection per request.

Do not blindly tweak kernel parameters to mask limits. First verify whether the workload genuinely requires connection churn or should reuse keepalive like real clients.

### 4.4. Network Bandwidth and Packet Rate

The generator carries both requests and responses. Large responses can saturate a NIC long before CPU maxes out.

Approximate payload bandwidth:

\[
Bandwidth \approx RPS \times AverageResponseBytes \times 8
\]

For instance, 800 responses/second averaging 250 KiB each:

\[
800 \times 250 \times 1024 \times 8
\approx 1.64 \text{ Gbit/s}
\]

This is approximate one-way payload alone, excluding requests, Ethernet/IP/TCP/TLS headers, and retransmissions. A 1 Gbit/s link cannot carry this workload under these assumptions.

Inspect network:

~~~bash
ip -s link
sar -n DEV 1
nstat -az
~~~

`sar` belongs to `sysstat` and may not be installed on every host. Watch bytes/s, packets/s, drops, errors, and retransmissions on both generator and Nginx. One network direction can saturate while the other still has headroom.

### 4.5. DNS, NAT, and Path Limits

Limits outside the generator process include:

- DNS resolvers enforcing QPS limits or adding latency.
- Full NAT gateways or conntrack tables.
- Firewalls enforcing connection or packet-rate caps.
- Fronting load balancers imposing quotas or connection caps.
- High RTT requiring more concurrent connections/VUs.
- Generator and Nginx co-located on the same host or rack yielding results unlike Internet clients.

If the generator resolves hostnames on every request without appropriate caching, DNS becomes a bottleneck. Conversely, overly long DNS caching may fail to reflect real resolution behavior. Document resolution setup and check DNS query rates.

### 4.6. Memory and Result Storage

High VU counts, large response bodies, TLS buffers, and verbose logs inflate generator memory. Writing every response body or logging every request can make generator disk I/O and CPU the bottleneck.

During throughput benchmarks, keep only essential checks and aggregated metrics. If raw outputs must be saved, use controlled formats, ensure disk space, and account for logging overhead.

## 5. Common Bottlenecks on Nginx and Backends

Only after confirming the generator has headroom should you diagnose the SUT.

### 5.1. Nginx Worker and Connection Limits

Configuration and limits to inspect:

- **worker_processes:** number of worker processes.
- **worker_connections:** maximum simultaneous connections each worker can open.
- **worker_rlimit_nofile:** file descriptor limit for workers if configured.
- systemd **LimitNOFILE** or ulimit/container limits.
- **listen backlog** and OS socket limits.
- **limit_conn**, **limit_req**, and protective policies.
- Host CPU, memory, NIC, and file I/O.

`worker_connections` counts both client connections and upstream connections managed by the worker; do not treat the entire number as concurrent clients. In a reverse proxy, a proxied request typically needs one client socket and one upstream socket. Theoretical ceiling is roughly `worker_processes * worker_connections`, though real capacity is also constrained by descriptors, sockets, listeners, shared resources, config, and workload.

If `worker_connections` rises while `worker_rlimit_nofile` or service limits stay low, Nginx will still fail opening files/sockets. Never tune from a single formula alone; inspect error logs and live file descriptors.

### 5.2. CPU, TLS, and Request Processing Cost

Nginx can become CPU-bound due to:

- TLS handshakes and encryption.
- Gzip or Brotli compression if enabled.
- Regex rewrites or large location rule sets.
- Overly verbose logging.
- Body buffering, large file transfers, or response manipulation.
- High connection counts and context switches.

A test with TLS session reuse has a very different CPU cost than fresh TLS handshakes per connection. Record HTTP/1.1 vs. HTTP/2, TLS version, cipher, and connection reuse so runs remain comparable.

### 5.3. Upstreams and Backends

Nginx can have plenty of spare CPU while requests still crawl because of the backend:

- Exhausted worker/thread or connection pools.
- Slow database queries.
- Growing queues.
- Saturated backend CPU or memory.
- Slow or unreachable external dependencies.
- Backend-enforced rate limits.
- Uneven load distribution across upstream peers.

Track **$upstream_connect_time**, **$upstream_header_time**, **$upstream_response_time**, **$upstream_status**, and **$upstream_addr** in access logs. When upstream times climb while proxy processing time stays low, investigate backends and their dependencies.

### 5.4. Caching Alters Workloads

When proxy caching is active, repeated URLs may be served from cache without calling the backend. Separate scenarios accordingly:

- **Cold cache:** most requests fetch responses from the origin.
- **Warm cache:** repeated requests hit cache.
- **Mixed workload:** cacheable/non-cacheable split resembling live traffic.
- **Bypass workload:** deliberately measuring uncached routes or cookie/`Authorization` requests.

Do not append random query strings to every request in a warm-cache test if the cache key includes request URI; every request becomes a distinct key and triggers misses. Conversely, repeating a single URL exaggerates cache hit ratios compared to real traffic. Choose URL distributions and cache state to match the question asked.

### 5.5. Rate Limits and Access Controls

If Nginx enforces **limit_req** or **limit_conn**, the generator may hit policy throttling before reaching raw proxy capacity. That is the desired result when testing protective policies, yet must not be mistaken for proxy CPU or connection capacity.

If multiple generators sit behind the same NAT, Nginx sees one client address. With **limit_req_zone $binary_remote_addr**, all generators share a single bucket and get throttled as one client. To test per-IP policies, design realistic source IPs and proper trusted proxy/real_ip configs; never spoof `X-Forwarded-For` from untrusted sources to bypass controls.

## 6. Measuring Both Generator and SUT in the Same Run

Trustworthy conclusions require synchronized timestamps and telemetry from both sides.

### 6.1. Generator Metrics

Track:

| Metric | What to observe |
|---|---|
| Target/arrival rate | Requested request pace |
| Achieved request rate | Requests actually sent/completed |
| Active VUs/connections | Effective concurrency |
| Dropped iterations | Scheduled turns missed due to lacking VUs |
| Request failures | Connect errors, timeouts, HTTP errors, or check failures |
| Latency histogram | p50, p90, p95, p99, and max |
| CPU and memory | Whether generator saturated |
| File descriptors | Whether limits were hit |
| NIC throughput/drops | Whether generator network saturated |
| Socket states | `TIME_WAIT`, `ESTABLISHED`, and socket errors |

Do not read only the final summary. Collect time-series metrics to see the exact minute the generator saturated or the SUT began degrading.

### 6.2. Nginx Metrics

Useful sources:

- **stub_status** for active, reading, writing, waiting, accepts, handled, and total requests.
- **NGINX Plus Monitoring API** when detailed per-upstream peer or cache zone statistics are needed.
- Access logs capturing request time, upstream timings, status, upstream address, and bytes.
- Node/container metrics for CPU, memory, file descriptors, and network.

`stub_status` provides neither per-route latency nor per-upstream-peer breakdowns. Pair it with access logs, application metrics, or NGINX Plus API per your goals.

`Active connections` in `stub_status` counts active client connections including idle keepalive connections. It is neither in-flight executing requests, total upstream sockets, nor equivalent to generator VUs/connections. Combine it with request rate, access logs, file descriptors, and upstream metrics to understand true load.

Test log format:

~~~nginx
log_format load_test
    '$time_iso8601 '
    'request_id=$request_id '
    'status=$status '
    'request_time=$request_time '
    'upstream_addr=$upstream_addr '
    'upstream_status=$upstream_status '
    'upstream_connect_time=$upstream_connect_time '
    'upstream_header_time=$upstream_header_time '
    'upstream_response_time=$upstream_response_time '
    'bytes=$body_bytes_sent';

access_log /var/log/nginx/load-test.log load_test;
~~~

Log formatting adds CPU and I/O overhead. Keep logging settings identical across compared runs, or measure logging cost separately. Never log tokens, cookies, or personal data just for load test analysis.

### 6.3. Backend Metrics

Track:

- Request rate and concurrency per service/route.
- CPU, memory, and network.
- Queue depth, worker utilization, and connection pools.
- Database query rate, latency, and connection counts.
- Backend cache hit/miss ratios.
- Error rates and dependency timeouts.

If Nginx returns 504 while backend CPU stays low, the backend may be blocked on a database or external dependency. If Nginx returns 502 while both generator and Nginx have headroom, inspect upstream connections, DNS, backend restarts, and ports.

### 6.4. Time Synchronization

Ensure generator, Nginx, backends, and metric collectors share synchronized clocks (NTP/chrony or equivalent). Clock skew makes it hard to correlate a latency spike against CPU, queues, or error logs across hosts.

Attach a run ID to request headers or log fields when configuration allows. Use non-sensitive values and avoid high-cardinality Prometheus labels.

## 7. Using Load Generators for Their Intended Purpose

### 7.1. wrk: Concurrency-Based Throughput Testing

**wrk** drives HTTP load with multiple threads and connections, useful for observing throughput and latency at a chosen concurrency level.

Example:

~~~bash
wrk -t8 -c400 -d5m --latency https://staging.example.com/
~~~

Meaning:

- **-t8:** use 8 load threads.
- **-c400:** maintain a target of 400 connections.
- **-d5m:** run for 5 minutes.
- **--latency:** display latency percentiles in the summary.

Values are examples only. Size them to the generator's CPU, file descriptors, and network. wrk typically runs a closed model; when responses slow down, per-connection request rate drops. Never describe this command as "sending a fixed 400 RPS".

For multi-route workloads or custom headers/bodies, use wrk Lua scripts. Scripts also consume generator resources; check CPU to ensure script logic does not become a bottleneck.

### 7.2. k6: Fixed Arrival-Rate Generation

k6's **constant-arrival-rate** executor schedules iterations at a fixed rate. When each iteration issues one HTTP request, `rate` roughly matches scheduled requests/second.

Example script:

~~~javascript
import http from 'k6/http';
import { check } from 'k6';

export const options = {
  scenarios: {
    api_load: {
      executor: 'constant-arrival-rate',
      rate: 300,
      timeUnit: '1s',
      duration: '5m',
      preAllocatedVUs: 200,
      maxVUs: 600,
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<300', 'p(99)<800'],
    dropped_iterations: ['count==0'],
    checks: ['rate>0.99'],
  },
};

export default function () {
  const response = http.get(__ENV.BASE_URL + '/api/catalog', {
    tags: { name: 'catalog-list' },
    timeout: '3s',
  });

  check(response, {
    'catalog returns 200': (r) => r.status === 200,
  });
}
~~~

Run:

~~~bash
BASE_URL=https://staging.example.com k6 run catalog-load.js
~~~

Thresholds in the example are illustrative; substitute real SLOs and workloads. **rate: 300** schedules 300 iterations/second; because each iteration sends one request, roughly 300 requests/second are scheduled. If an iteration sends multiple requests, iteration rate does not equal request rate.

**preAllocatedVUs** pre-allocates VUs. **maxVUs** caps additional VUs allocated under higher concurrency. When requests slow down, k6 needs more VUs to hold arrival rate. If VUs run out, **dropped_iterations** rises, signaling the generator failed to deliver the full schedule; inspect CPU, memory, VUs, and latency before blaming the SUT.

Estimate required VUs using Little's Law: arrival rate × mean iteration duration, plus headroom for tail latency and jitter. Do not set `maxVUs` too low, yet do not raise VUs without limit lest the generator exhaust CPU or memory.

k6 exposes **http_req_duration**, **http_req_waiting**, **http_req_connecting**, **http_req_tls_handshaking**, **http_req_blocked**, **http_req_failed**, and **dropped_iterations**. Use them to isolate response waiting, TCP/TLS setup, and pre-request blocking.

### 7.3. Do Not Compare Tools Across Differing Workloads

Results from wrk and k6 cannot be compared directly if they differ in:

- Closed model vs. open model.
- Connections, VUs, and arrival rate.
- HTTP/1.1 vs. HTTP/2.
- TLS session reuse and connection keepalive.
- URL distribution, request bodies, and response sizes.
- Headers, authentication, and cookies.
- Think time, timeouts, and retries.
- Latency measurement definitions and coordinated omission handling.

When comparing Nginx versions or configurations, hold generator, script, workload, network path, and duration constant.

## 8. Calibrating the Load Generator Before Measuring the SUT

Before running the main test, confirm the generator has sufficient capacity.

### 8.1. Low-Load Baseline

Start at low load to confirm:

- DNS resolves accurately.
- TLS handshake and certificate verify cleanly.
- Requests hit the right virtual host and location.
- Statuses/bodies match expectations.
- Generator maintains connection reuse.
- Metrics and logs appear on generator, Nginx, and backend.

Never ramp load while basic requests return wrong content or hit the wrong backend.

### 8.2. Ramping Load on a Controlled Endpoint

You can point at a small, deterministic test endpoint to estimate generator capacity. Keep in mind that such an endpoint measures only the network path and basic proxy overhead; it does not represent real APIs involving databases, caching, or business logic.

Step load upward while tracking CPU, memory, NIC, file descriptors, socket states, and achieved rate. If the generator hits a ceiling before the SUT shows degradation, scale up generator resources or distribute load across multiple machines.

### 8.3. Scaling Out Across Multiple Generators When Needed

When one generator is insufficient, distribute load across multiple nodes:

- Use identical scripts and tool versions.
- Split target rate explicitly across nodes.
- Aggregate request rates and latency histograms properly.
- Verify each generator retains headroom.
- Watch whether NAT, firewalls, or load balancers become a shared bottleneck.
- Synchronize clocks and attach a common run ID.

Never average per-node p95s or sum them to compute a system-wide p95. Merge raw histograms/buckets or observation samples and compute percentiles over the combined distribution.

## 9. Designing Reproducible Workloads

A benchmark is comparable only when input variables are controlled.

### 9.1. Documenting the Request Mix

Example workload:

| Request group | Ratio | Cache policy | Typical response |
|---|---:|---|---|
| GET catalog page | 50% | Cacheable | JSON 30 KiB |
| GET asset | 30% | Warm cache | JS/CSS 200 KiB |
| GET user profile | 15% | Uncached or per-identity | JSON 8 KiB |
| POST search | 5% | Uncached | JSON 2 KiB |

This is an illustrative mix only. Substitute sanitized real traffic distributions. Request ratios and response sizes directly determine CPU, network, and backend cost.

### 9.2. Controlling Cache State

Specify cold cache, warm cache, or mixed cache. If cache keys include query strings, random query parameters inflate cache misses. Repeating a single key inflates hit ratios artificially.

Never clear production caches to prepare tests. Use a test environment or isolated cache namespace with controlled data.

### 9.3. Controlling Connection and TLS Behavior

Record:

- HTTP/1.1 vs. HTTP/2.
- Keepalive enabled/disabled.
- Expected TCP connection count.
- Whether TLS sessions are reused.
- Whether fresh connections are opened continuously.
- Whether clients request compression.

Holding 400 keepalive connections is completely different from initiating 400 TLS handshakes per second. Name and report those two tests separately.

### 9.4. Warm-Up, Steady State, and Cool-Down

A run should comprise:

1. **Warm-up:** establish connections, populate caches, warm runtimes.
2. **Ramp-up:** step cleanly to target load.
3. **Steady state:** sustain target long enough for reliable measurement.
4. **Ramp-down/cool-down:** reduce load and observe recovery.

Never treat the first few cold-start seconds as steady-state numbers. Conversely, do not omit warm-up when startup behavior is itself part of what must be measured. Report cold-start/cold-cache and steady-state separately when both matter.

## 10. Distinguishing Generator Limits from SUT Limits

Use two-sided telemetry to classify bottlenecks:

| Signal | Generator | Nginx/SUT |
|---|---|---|
| CPU near 100% | Likely bottleneck | May still have headroom |
| Rising `dropped_iterations` | Insufficient VUs or scheduling capacity | Does not directly prove SUT overload |
| File descriptors at limit | Cannot open enough sockets | Check Nginx's own descriptor limits separately |
| Generator NIC saturated | Cannot transmit/receive more bytes | SUT may still have headroom |
| Nginx CPU saturated, generator idle | Generator not primary limit | Nginx likely bottleneck |
| Backend CPU/queues surging | Generator may still be healthy | Backend is bottleneck or dependency slow |
| Achieved RPS stalls when raising target | Check generator first | If generator has headroom, check Nginx/backend |
| Many 499s | Generator/client timing out or closing | Nginx logs client closed before response finished |
| 502/504 rising, upstream time rising | Check client timeouts and network | Upstream likely failing or slow |

### 10.1. Diagnostic Workflow

When achieved RPS falls short of target:

1. Check `dropped_iterations` or equivalent metrics.
2. Check generator CPU, memory, and VUs/connections.
3. Check file descriptors, socket states, and socket connect errors.
4. Check generator NIC, retransmissions, and network drops.
5. Check DNS, NAT, firewalls, and intermediate load balancers.
6. Check Nginx CPU, active connections, worker/descriptor limits, and error logs.
7. Check upstream timings, backend CPU, queues, and databases.
8. Scale up generator capacity or remove artificial generator bottlenecks if the generator is limiting.
9. Re-run the exact same workload to confirm results change.
10. Draw conclusions about the SUT only once the generator proves enough headroom to sustain target load.

### 10.2. Separating Generator Errors from SUT HTTP Errors

Never lump all errors into one error rate:

- **Generator/network errors:** DNS failure, connection refused, socket error, pre-HTTP TLS error, client timeout.
- **HTTP response errors:** 4xx/5xx returned by Nginx or backend.
- **Check/assertion failures:** HTTP response had a success status yet wrong body/content.
- **Dropped iterations:** generator failed to launch scheduled iterations.

For example, a client-side timeout can cause Nginx to log 499 when the client drops the connection before Nginx finishes sending. That is not Nginx generating 499 for an application bug. Cross-check both sides' logs via request ID.

## 11. Determining Capacity and Overload Points

Capacity is not a single number. It depends on workload, latency target, error budget, cache state, protocol, and configuration.

One way to find capacity:

1. Choose an SLO, e.g., p95 < 300 ms and error rate < 1%.
2. Run the fixed workload at a low arrival rate.
3. Step arrival rate upward, holding each step long enough for stable samples.
4. At each step, confirm the generator hits target and retains headroom.
5. Track completed throughput, p95/p99, error rate, queues, CPU, and upstream timing.
6. Stop once the SLO is breached persistently or dangerous overload appears.
7. Re-test one step below the breach point to confirm the stable operating envelope.
8. Record capacity tied to workload and conditions, e.g., "300 RPS, request mix X, warm cache, HTTP/1.1 keepalive, p95 220 ms".

Never report the peak RPS ever observed as capacity if error rates or latency breached the SLO. Distinguish:

- **Maximum throughput:** highest completed request rate observed.
- **Sustainable capacity:** load sustained over the specified window while meeting SLOs.
- **Overload point:** load where latency/errors/queues grow out of control.
- **Recovery time:** time for the system to return to baseline after load drops.

### 11.1. Signs of Saturation and Queue Buildup

When arrival rate exceeds service rate, queues grow. Signs:

- p95/p99 rise much faster than p50.
- Active connections or in-flight requests climb.
- Upstream response times climb.
- Backend queues or connection pools fill up.
- 502/503/504 errors increase.
- CPU may approach 100%, or stay low while waiting on I/O/dependencies.
- After load stops, the system takes time to drain queues and recover.

Not every bottleneck shows 100% CPU. A backend blocked on a database or congested network path drives up latency even while CPU stays low.

## 12. Reporting Load Test Results

A reproducible report should capture:

| Section | Details |
|---|---|
| SUT | Nginx version/build, worker config, upstreams, cache, TLS, and replica count |
| Backend | Version, instance count, CPU/memory limits, databases/dependencies |
| Generator | Tool/version, node count, CPU/memory, file descriptors, and network |
| Workload | URL mix, methods, body/response sizes, cache state, think time |
| Load model | Closed/open, VUs/connections, target arrival rate |
| Duration | Warm-up, ramp-up, steady state, cool-down |
| Protocol | HTTP version, TLS, keepalive, compression |
| Achieved load | Requests started/completed per second, concurrency, dropped iterations |
| SUT result | p50/p95/p99, error rate, CPU, memory, network, upstream timing |
| Generator result | CPU, memory, NIC, FDs, socket states, and errors |
| Conclusion | Bottleneck, sustainable capacity, SLOs, and applicability conditions |

Never average percentiles across multiple nodes or windows and call it the overall percentile. Use proper histogram/bucket aggregation. Record sample counts and duration; p99 over very small request counts can be noisy.

## 13. Practice Exercise: Determining Whether the Generator or Nginx Is the Bottleneck

**Scenario:** An Nginx reverse proxy receives HTTPS traffic and proxies to an API backend. The test team wants to verify whether 500 requests/second can be sustained with p95 under 300 ms and error rate under 1%.

**Steps:**

1. Record Nginx version/build, `worker_processes`, `worker_connections`, file descriptor limits, TLS, keepalive, upstreams, and cache policies.
2. Record backend version, replica count, CPU/memory, connection pools, and databases.
3. Choose a representative request mix, such as GET catalog, GET assets, and GET personalized endpoint; note which routes are cacheable.
4. Select an open model with constant arrival rate if the goal is sustaining 500 requests/second independently of response times.
5. Provision a generator with adequate CPU, memory, network, file descriptors, and VUs; verify DNS/TLS to staging.
6. Run a 2-minute baseline at 50 RPS; confirm valid responses and log/metric collection.
7. Ramp through 100, 200, 300, 400, and 500 RPS; hold each tier long enough to observe steady state.
8. At each tier, record target rate, achieved rate, dropped iterations, p95/p99, error rate, and generator CPU/NIC/FD.
9. Simultaneously collect Nginx CPU, connections, 4xx/5xx, request time, upstream time, and backend CPU/queues.
10. If generator CPU nears saturation or dropped iterations rise while Nginx still has headroom, scale up or add generator nodes and re-run.
11. If the generator has headroom while Nginx CPU/workers/FDs or backend queues saturate, identify the limiting layer and halt ramping per safety rules.
12. Run separate warm-cache and cold-cache tests; document cache key distributions.
13. Repeat runs with identical scripts, protocols, and workloads to check variance.
14. Claim sustainable capacity only when target load is achieved, the generator has headroom, and SLOs hold across the entire steady-state window.

Example closed-model command for concurrency comparison:

~~~bash
wrk -t8 -c200 -d5m --latency https://staging.example.com/api/catalog
~~~

Example k6 open-model script for one request per iteration:

~~~javascript
import http from 'k6/http';
import { check } from 'k6';

export const options = {
  scenarios: {
    fixed_arrival: {
      executor: 'constant-arrival-rate',
      rate: 500,
      timeUnit: '1s',
      duration: '5m',
      preAllocatedVUs: 300,
      maxVUs: 1200,
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<300'],
    dropped_iterations: ['count==0'],
    checks: ['rate>0.99'],
  },
};

export default function () {
  const response = http.get(__ENV.BASE_URL + '/api/catalog', {
    tags: { name: 'catalog-list' },
    timeout: '3s',
  });

  check(response, {
    'status is 200': (r) => r.status === 200,
  });
}
~~~

Parameters are examples only. At 500 iterations/second, required VUs depend on actual iteration duration. If responses average 0.5 seconds, average demand is roughly 250 VUs per Little's Law; add headroom for tail latency. Watch **dropped_iterations** and generator CPU to verify the tool actually drives full load.

**Completion Criteria:**

- Distinguish target load, achieved load, and SUT capacity.
- Explain RPS, concurrency, connections, and VUs.
- Select closed or open models matching objectives.
- Detect generator CPU, file descriptor, ephemeral port, and network bottlenecks.
- Inspect Nginx `worker_connections`, file descriptors, TLS, cache, and upstreams.
- Monitor generator, Nginx, and backends simultaneously.
- Separate generator errors, HTTP errors, check failures, and dropped iterations.
- Determine sustainable capacity against SLOs rather than reporting raw peak throughput.
- Produce a report documenting workload, protocol, load model, and reproducible conditions.

## 14. Self-Check Questions

1. Why does a target load of 500 RPS not prove the generator actually sent 500 RPS?
2. How do RPS, concurrency, TCP connections, and VUs differ?
3. How does a closed model alter offered load when response time climbs?
4. When should you use an open model with constant arrival rate?
5. What does `dropped_iterations` in k6 indicate?
6. Why must generator CPU, file descriptors, and NIC be inspected?
7. Why can connection churn strain ephemeral ports and NAT?
8. Does `worker_connections` represent maximum concurrent clients per worker?
9. Why separate warm-cache and cold-cache tests?
10. How can multiple generators behind one NAT skew IP-based `limit_req` tests?
11. Why can't you average p95s across multiple generators to compute an aggregate p95?
12. How does sustainable capacity differ from maximum throughput?
13. When Nginx CPU stays low while p99 climbs, which other layers must be checked?

A load test measures Nginx's true capacity only when the generator successfully produces the defined workload and all load-generation limits are monitored. Record load model, target and achieved rates, measure generator CPU/network/sockets, and monitor Nginx and backends simultaneously. Claim sustainable capacity only when the system meets SLOs under a reproducible workload while the load generator retains sufficient headroom.
