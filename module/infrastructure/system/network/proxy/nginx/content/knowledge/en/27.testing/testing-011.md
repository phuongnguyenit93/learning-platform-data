# Designing Load Tests with k6, wrk, or Equivalent Tools

Load testing determines how many requests Nginx and its backends can handle under defined conditions, how latency grows as traffic climbs, and where bottlenecks appear. A single requests-per-second figure is not enough to declare a system fast or scalable: you must record request types, cache hit ratios, protocols, concurrent connections, test duration, resource limits, and agreed quality thresholds.

With Nginx acting as a web server or reverse proxy, a load test must observe the client, Nginx, upstreams, and host machines simultaneously. Load generators like k6 or wrk send requests and measure the client-side experience; access logs, error logs, `stub_status`, container metrics, and backend telemetry help explain the results. A good benchmark answers both "how much can the system serve?" and "which component limits throughput?".

This lesson belongs to the **Testing** chapter of the `NETWORK_PROXY_NGINX` module. The module practices configuring Nginx as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS; content extends to caching, WebSocket, gRPC, access control, rate limiting, logging, and pre-backend diagnostics. The focus here is **designing load tests with k6, wrk, or equivalent tools**.

After this lesson, you will be able to:

- Define the objective, scope, and pass criteria of a load test.
- Distinguish throughput, concurrency, latency, error rate, and dropped iterations.
- Choose k6 or wrk according to the load model and protocol under test.
- Design ramp-up, steady state, stress, spike, and soak tests.
- Use k6 to generate target request rates and enforce thresholds.
- Use wrk to measure HTTP load by thread count, connections, and duration.
- Correlate client metrics with Nginx, upstreams, and host/container resources.
- Measure warm/cold cache, TLS, keepalive, load balancing, and rate limiting separately.
- Archive reproducible, comparable results suitable for CI/CD.

## 1. Defining Load Test Objectives and Scope

A load test is a controlled experiment. Before running a tool, state the question to answer, the request path, and acceptance criteria. Vague objectives lead to misinterpreted numbers or results that cannot be compared across runs.

### 1.1. Questions a Load Test Can Answer

- How many requests/second can Nginx serve at a given p95 latency target?
- As concurrent clients increase, how do latency and error rates change?
- How much latency does the reverse proxy add compared to hitting the backend directly?
- Which upstream becomes the bottleneck when Nginx load-balances across multiple backends?
- Does caching reduce response time and backend load?
- How do TLS handshakes, HTTP keepalive, or upstream keepalive affect performance?
- Does the rate limiter return 429/503 per policy when load exceeds thresholds?
- Does the system maintain quality over an extended duration?
- When one backend slows down or drops connections, do Nginx retries/failovers spike latency?

Each test should prioritize one primary question. You can collect many metrics at once, yet avoid changing multiple independent variables in a single run because attributing root cause becomes difficult.

### 1.2. Mapping the Exact Request Path

Example reverse proxy path:

```text
k6 / wrk load generator
          |
          | HTTP / HTTPS
          v
    Nginx virtual host
          |
          | location / proxy_pass
          v
    upstream pool
       |       |
       v       v
   backend A  backend B
       |       |
       +---+---+
           |
           v
       data/cache
```

If the goal is measuring Nginx, requests must traverse the real Nginx listener and configuration. Hitting the backend directly measures only the backend, not the reverse proxy. If a CDN, WAF, or load balancer sits in front, record whether the test includes or bypasses those layers.

To measure Nginx in isolation, point the test domain directly to Nginx or use an isolated environment without a CDN. To measure end-to-end user experience, keep the production-like path intact and record each intermediate hop.

### 1.3. Writing Measurable Objectives

A strong objective specifies load, quality, and duration:

> At 300 requests/second for 10 minutes, at least 99% of requests return expected statuses, p95 HTTP request duration is under 250 ms, p99 is under 700 ms, and dropped iterations equal zero.

These numbers are examples only. Real thresholds must come from SLAs/SLOs, endpoint profiles, backends, and the environment. Never apply one latency threshold to every API and static asset.

### 1.4. Recording Scope and Initial Conditions

Record at minimum:

| Category | Information to record |
| --- | --- |
| Nginx | Version, image digest, modules, configuration, and worker settings |
| Environment | VM/container/Kubernetes, CPU/RAM quotas, replica count |
| Network | Load generator placement, RTT, DNS, firewalls, and bandwidth |
| Request | Method, path, headers, body size, and per-endpoint ratios |
| Protocol | HTTP/1.1, HTTP/2, HTTPS, WebSocket, or gRPC |
| Cache | Enabled/disabled, key, TTL, warm/cold state, and expected hit ratio |
| Upstream | Backend count, load-balancing algorithm, keepalive, health |
| Traffic | Target RPS, concurrency, ramp-up, duration |
| Dataset | Test data, key cardinality, response sizes |
| Quality gate | p95/p99, error rate, dropped iterations, and resource limits |

If a run uses a different image, config, replica count, or dataset than the previous run, you cannot compare them directly as an identical benchmark.

## 2. Understanding Load and Latency Metrics

Load metrics are interrelated yet not interchangeable. Read them together to tell whether a system is serving high volume, responding quickly, or building up queues.

### 2.1. Throughput and Request Rate

- **Request rate (RPS):** requests started or completed per second.
- **Throughput:** work or data processed over time, measured as requests/second, response bytes/second, or business transactions/second.
- **Achieved RPS:** actual request rate sustained by the load generator.
- **Target RPS:** desired rate specified in the scenario.

For HTTP load, distinguish started requests from completed requests. If the backend slows down, in-flight requests accumulate; the generator may fall short of target rate if it lacks virtual users or connection capacity.

### 2.2. Concurrency and Connection Count

Concurrency is the number of requests/operations executing simultaneously. Connection count is the number of open TCP/HTTP connections. These two concepts differ:

- HTTP keepalive reuses one connection across multiple sequential requests.
- HTTP/2 multiplexes multiple streams over a single connection.
- Reverse proxies typically hold client-to-Nginx connections separately from Nginx-to-upstream connections.
- WebSocket keeps connections open long-term and follows a different load model than short requests.

Never infer concurrency solely from TCP connection counts. Explicitly note whether the tool caps virtual users, connections, or request rate.

### 2.3. Latency and Percentiles

Latency is the elapsed time from when the client starts an operation until it receives the response per tool definition. Common percentiles:

| Metric | Interpretation |
| --- | --- |
| p50 | Half of requests have latency at or below this value |
| p90 | 90% of requests complete at or below this value |
| p95 | 95% of requests complete at or below this value |
| p99 | 99% of requests complete at or below this value |
| max | Slowest request observed in the sample |

Average latency can mask tail latency. For instance, most requests may be fast while a small subset waits long on upstreams; p95/p99 reveal those slow tail requests far better than the mean.

### 2.4. Error Rate and Dropped Iterations

Distinguish failure sources:

- HTTP error statuses returned by the application/upstream.
- HTTP 429/503 from Nginx rate limiters or upstreams.
- HTTP 502/504 from upstream connection failures or timeouts.
- Connection refused, resets, DNS failures, or TLS handshake failures.
- Client or generator timeouts.
- Iterations missed in arrival-rate models because k6 lacked enough VUs to launch them on schedule.

`http_req_failed` in k6 counts requests considered failed per expected status and transport error semantics. By default, statuses 200–399 count as successful; statuses outside this range typically mark requests failed. If an endpoint has legitimate statuses outside the default, configure expected statuses accordingly and use `check()`/thresholds to validate business rules.

### 2.5. Relationship Between Throughput, Latency, and Concurrency

In a stable system, Little's Law approximates:

\[
L = \lambda W
\]

Where:

- \(L\): average number of requests in the system.
- \(\lambda\): average throughput (requests/second).
- \(W\): average time spent in the system (seconds).

For example, if a system completes 200 requests/second with an average duration of 0.1 seconds, roughly 20 requests are concurrently in progress on average. This is a steady-state average relationship, not a performance guarantee or replacement for measuring actual concurrency.

### 2.6. Percentiles Must Be Scoped to Endpoints and Workloads

A test mixing health checks, static pages, and database-backed APIs combines vastly different latencies. Aggregating all of them into one overall p95 can hide slow endpoints. Tag or group metrics by endpoint/transaction to set meaningful thresholds.

## 3. Choosing k6, wrk, or Equivalent Tools

Tools must fit the protocol, load model, scripting needs, and reporting depth.

### 3.1. Quick Comparison

| Tool | Strengths | Best suited for |
| --- | --- | --- |
| k6 | JavaScript scenarios, VUs, arrival-rate executors, checks, thresholds, HTTP/WebSocket/gRPC | Load tests with defined workloads, quality gates, and CI integration |
| wrk | Lightweight, high-performance, multithreaded, Lua scripting | Short HTTP/1.x benchmarks measuring throughput and latency at fixed concurrency |
| wrk2 | Based on wrk, adds constant-throughput rate to reduce coordinated omission | Benchmarks requiring fixed target request rates |
| ApacheBench (`ab`) | Simple command, minimal dependencies | Basic HTTP smoke/benchmarks, small loads |
| vegeta | Target rate, duration, clear output/reports | Fixed-rate HTTP testing |
| JMeter | GUI, rich protocol/plugin ecosystem, complex plans | Complex test plans and teams standardized on JMeter |
| Locust | Python, customizable user behavior, distributed workers | Workloads modeling complex user journeys |

No tool makes results trustworthy on its own. Workload design, generator placement, and analysis matter far more than the tool name.

### 3.2. When to Choose k6?

Choose k6 when you need to:

- Model multiple endpoints with varied request mixes.
- Control virtual users or target request arrival rates.
- Enforce thresholds as automated quality gates.
- Validate response bodies/statuses via `check()`.
- Attach tags to endpoints or transaction groups.
- Re-run scenarios cleanly in CI/CD pipelines.
- Test HTTP, WebSocket, or gRPC using k6's built-in APIs.

k6 uses JavaScript for scripting yet runs on its own runtime and execution model; it is neither a browser nor a full Node.js environment. Use only APIs supported by k6.

### 3.3. When to Choose wrk?

Choose wrk for fast, minimal-dependency HTTP benchmarks with explicit thread and connection counts. Common flags:

- `-t`: number of wrk worker threads.
- `-c`: number of concurrent HTTP connections.
- `-d`: test duration.
- `--latency`: print latency distribution percentiles.
- `-s`: load a Lua script to customize requests.

wrk measures HTTP serving capacity at a chosen concurrency level. It does not enforce a constant request rate in standard builds. Actual RPS depends on server speed, latency, and connection reuse.

### 3.4. Closed Workload vs. Open Workload Models

- **Closed model:** fixed virtual users/connections; each user sends a request, waits for completion, then proceeds. When the server slows down, sending rate drops automatically.
- **Open model:** requests are scheduled at a predetermined arrival rate; if the server slows down, requests queue up or the generator reports insufficient VUs to keep pace.

k6's `constant-vus`/`ramping-vus` model closed workloads; `constant-arrival-rate`/`ramping-arrival-rate` model open workloads. wrk with fixed connections behaves as a closed-loop generator. When validating whether an API meets a target RPS SLO, an open model reveals what happens when arrival rate holds steady while latency rises.

### 3.5. Coordinated Omission

In closed-loop testing, when the server stalls, clients wait for responses before sending next requests. During those stalls, fewer new requests arrive, so measurements can underreport the true queuing latency experienced by users arriving independently of server response time. This effect is known as **coordinated omission**.

To measure against a fixed arrival rate, use an open-workload tool/mode such as k6's arrival-rate executors or `wrk2`. Clearly state which model was used in reports; never compare p99s directly across closed and open models without explanation.

### 3.6. Protocol Limitations

wrk primarily targets HTTP/1.x. Do not use wrk to draw conclusions about HTTP/2, WebSocket, or gRPC performance. For those protocols, use k6 or protocol-native tools matching stream/connection semantics. HTTP/1.1 benchmarks do not represent HTTP/2 multiplexing or gRPC streaming loads.

## 4. Designing Workloads Close to Real Behavior

A workload defines what clients do: endpoints, request ratios, payloads, wait times, and connection behavior. Repeating `GET /healthz` can measure a static path, yet does not represent production APIs involving authentication, databases, and large payloads.

### 4.1. Building a Request Mix

Illustrative workload:

| Request group | Ratio | Characteristics |
| --- | ---: | --- |
| `GET /catalog` | 50% | Cacheable response, small payload |
| `GET /api/items` | 25% | Upstream data read |
| `GET /api/profile` | 15% | Identity check, per-user response |
| `POST /api/search` | 10% | Small request body, CPU-intensive processing |

Ratios should derive from aggregated, authorized traffic data without copying personal data or live tokens. When multiple client types exist, model each type's ratios and behavior.

### 4.2. Selecting Representative Data

- Use test data with realistic sizes and key cardinality.
- Avoid hitting a single ID if production spans many keys; a single key inflates cache hit ratios artificially.
- Use matching `Content-Type` and payload sizes.
- Separate cacheable GETs from non-cacheable POST/PUTs.
- Do not reuse one real session/token across the entire generator.
- When testing authentication, use test accounts and dedicated credential provisioning.

### 4.3. Connection Reuse and Keepalive

HTTP keepalive reuses connections, cutting TCP/TLS handshake overhead. Record whether clients hold connections or open fresh connections per request. Measure both cases separately if you need both handshake cost and steady-state throughput.

In an Nginx reverse proxy, client keepalive and upstream keepalive are distinct settings. Clients may hold connections to Nginx while Nginx maintains separate connections to backends. Inspect both layers.

### 4.4. Warm Cache vs. Cold Cache

Separate at least two scenarios:

- **Cold cache:** cache empty or keys unvisited; requests hit the upstream.
- **Warm cache:** cache pre-populated with a defined key set; measures cache hits and backend offload.

Log cache statuses if your log format includes `$upstream_cache_status`. Never flush production caches or disrupt live user data to run a cold-cache test. Use an isolated cache zone in staging/lab.

### 4.5. TLS and Protocols

Document whether TLS is enabled, TLS version, certificate chain, SNI, HTTP version, and connection reuse behavior. HTTPS with connection reuse differs dramatically from performing a fresh handshake on every request.

If measuring TLS handshake capacity, isolate it in a dedicated scenario tracking connect/TLS timings. Never blend fresh-handshake traffic with HTTP keepalive traffic when evaluating server processing.

### 4.6. Generating Load Without Corrupting Data

Use read endpoints or test datasets reset by a controlled procedure. For POST/PUT/DELETE, define idempotency, cleanup, and record limits. Avoid triggering real orders, payments, emails/SMS, or external side effects without mock/sandbox targets.

### 4.7. Keeping Request Mix Consistent Across Phases

A run can have warm-up, steady-state, and cool-down phases. Keep the request mix fixed across comparable phases. Changing endpoint ratios while ramping load makes it impossible to separate RPS effects from heavier request mixes.

## 5. Designing Test Phases

Structuring runs with ramp-up, steady state, and cool-down separates transition behavior from sustained capacity. Depending on objectives, add stress, spike, or soak tests.

### 5.1. Smoke Test

Verifies the path and script function:

- Send a handful of requests to the right hostname/port.
- Confirm TLS, DNS, virtual host, and routing.
- Verify status, response body, and required headers.
- Confirm Nginx reaches the upstream.
- Keep load low and duration short.

Smoke tests do not measure capacity. If a smoke test fails, never increase load.

### 5.2. Baseline Test

Run at low, steady load to establish a reference point. Record latency, RPS, error rate, CPU/RAM, upstream timings, and cache statuses. Baselines serve to compare before/after configuration or image changes.

### 5.3. Load Test

Ramp up to expected operational traffic and hold steady state long enough to observe behavior. Example:

| Phase | Illustrative load | Duration |
| --- | ---: | ---: |
| Warm-up | 20 RPS | 1 minute |
| Ramp-up | 20 → 200 RPS | 3 minutes |
| Steady state | 200 RPS | 10 minutes |
| Cool-down | 200 → 0 RPS | 1 minute |

Illustrative loads must be calibrated to SLOs and environment capacity. Overly short runs may measure only hot caches while missing GC pauses, connection churn, log rotation, or backend pool exhaustion.

### 5.4. Stress Test

Step load beyond expected levels to find where quality degrades. Observe:

- Where p95/p99 begin climbing steeply.
- When error rates and 502/503/504 rise.
- Which resource hits its ceiling first: CPU, memory, file descriptors, network, or connection pools.
- How the system recovers once load drops.

Stress tests reveal limits and failure modes. You do not need to crash the backend completely to find bottlenecks; stop once defined stop conditions trigger.

### 5.5. Spike Test

Apply an abrupt jump in load, e.g., 20 RPS to 300 RPS, hold briefly, then drop back down. Reveals queue behavior, autoscaling lag, DNS, cache misses, upstream connection surges, and post-burst recovery.

### 5.6. Soak Test

Maintain moderate or near-target load over an extended duration. Uncovers:

- Gradual memory growth or leaks.
- Unreleased file descriptors/connections.
- Unbounded cache or disk usage growth.
- Log volume and log rotation issues.
- Accumulating timers, timeouts, or retries.
- Latency drift over runtime.

Never use a brief 30-second run to claim multi-hour stability.

### 5.7. Capacity Test

Step target rate upward in stages, recording the highest stage still passing quality gates—for example, 50, 100, 150, 200, 250 RPS held for several minutes each. Capacity is always tied to a specific endpoint mix, p95/p99, error rate, and configuration; it is not a single universal number for Nginx.

### 5.8. Stop Conditions

Define abort rules before starting:

- Error rate exceeds safety limit over a sustained window.
- p99 exceeds threshold across multiple measurement windows.
- CPU/memory/disk/network hits operational limits.
- Backend health checks fail or replicas lose readiness.
- Abnormal spike in 502/503/504.
- Impact on shared services or non-test traffic.

Keep an operator watching dashboards with authority to halt the generator. Never push on just to hit an RPS target when the system enters an unsafe state.

## 6. Using k6 for Scenario-Based Load Testing

k6 excels when controlling request arrival rates, simulating VUs, validating responses, and enforcing pass/fail thresholds. Scripts should feature clear endpoints, stable tags, checks, and thresholds.

### 6.1. Minimal k6 Script

Create `load.js`:

```javascript
import http from 'k6/http';
import { check } from 'k6';

const BASE_URL = __ENV.BASE_URL || 'http://127.0.0.1:18089';

export const options = {
  scenarios: {
    steady_load: {
      executor: 'constant-arrival-rate',
      rate: 100,
      timeUnit: '1s',
      duration: '3m',
      preAllocatedVUs: 40,
      maxVUs: 160,
      gracefulStop: '30s',
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<300', 'p(99)<800'],
    checks: ['rate>0.99'],
    dropped_iterations: ['count==0'],
  },
};

export default function () {
  const response = http.get(BASE_URL + '/', {
    tags: { name: 'home' },
  });

  check(response, {
    'status is 200': (res) => res.status === 200,
  });
}
```

In this example, each iteration executes one request. `constant-arrival-rate` attempts to start 100 iterations per second for 3 minutes. Because each iteration issues one request, the target corresponds to roughly 100 requests/second. If an iteration sends multiple requests, iteration rate no longer equals request rate.

### 6.2. Understanding Configuration Fields

| Field | Meaning |
| --- | --- |
| `executor` | Load generation model; `constant-arrival-rate` is an open model |
| `rate` | Number of iterations per `timeUnit` |
| `timeUnit` | Time interval for rate calculation |
| `duration` | Duration to emit iterations |
| `preAllocatedVUs` | Pre-initialized VUs |
| `maxVUs` | Maximum VUs that can be allocated dynamically |
| `gracefulStop` | Grace period for in-flight iterations to finish when scenario stops |
| `thresholds` | Pass/fail evaluation criteria on metrics |

With arrival-rate executors, enough VUs must be available to finish iterations and pick up new scheduled starts. If VUs run short, k6 records `dropped_iterations`. Raising `maxVUs` is not the sole remedy: requests may be slow due to the server, the generator may be CPU-bound, or the network may be saturated.

### 6.3. Running and Passing the Base URL

Run the scenario:

```bash
k6 run --env BASE_URL=http://127.0.0.1:18089 load.js
```

Point to staging or a test hostname:

```bash
k6 run --env BASE_URL=https://nginx-staging.example.test load.js
```

Target only endpoints the test team is authorized to load. Never pass real tokens on the command line, as shell history and process listings expose arguments. When testing authentication, pull test credentials from a secret store or protected CI variables, and avoid printing headers to logs.

### 6.4. Understanding Metrics and Thresholds

- `http_req_duration`: time sending the request, waiting for response, and receiving response body; excludes blocked, TCP connecting, and TLS handshaking phases.
- `http_req_waiting`: time waiting for the first byte from the server (TTFB).
- `http_req_connecting`: TCP connection establishment time.
- `http_req_tls_handshaking`: TLS handshake time.
- `http_req_blocked`: time spent waiting before starting the request, such as waiting for a connection slot.
- `http_req_failed`: fraction of requests considered failed per expected status/transport error semantics.
- `dropped_iterations`: iterations that failed to start on schedule in an arrival-rate executor.
- `checks`: pass rate of assertions inside the script.

By default, k6 treats HTTP statuses 200 through 399 as successful; statuses outside that range typically mark the request failed. Use `check()` to assert business conditions. `check()` failures do not fail the test run unless paired with a threshold on `checks` when that is a quality gate.

### 6.5. Attaching Tags to Separate Endpoints

If a script calls multiple endpoints, attach stable `name` tags:

```javascript
http.get(BASE_URL + '/catalog', {
  tags: { name: 'catalog' },
});

http.get(BASE_URL + '/api/items', {
  tags: { name: 'items' },
});
```

Avoid putting URLs containing dynamic IDs into metric names, as that causes high metric cardinality. Use route names or templates to aggregate p95/p99 per endpoint.

### 6.6. Simulating Ramping Virtual Users

When a closed-workload model is desired, use `ramping-vus`:

```javascript
export const options = {
  stages: [
    { duration: '1m', target: 20 },
    { duration: '3m', target: 100 },
    { duration: '5m', target: 100 },
    { duration: '1m', target: 0 },
  ],
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<400'],
  },
};
```

VU count is not requests/second. Each VU loops at a pace dictated by response times and script logic; as latency rises, a closed model's request rate drops.

### 6.7. Setting Thresholds from SLOs

Thresholds act as automated quality gates. Example:

```javascript
thresholds: {
  http_req_failed: ['rate<0.005'],
  http_req_duration: ['p(95)<250', 'p(99)<700'],
  checks: ['rate>0.995'],
  dropped_iterations: ['count==0'],
}
```

Never copy example thresholds blindly into production. Derive limits from SLOs, measurement duration, request mix, and environment stability. For endpoints with differing SLAs, use tags and scoped metric thresholds.

### 6.8. When Is dropped_iterations a Generator Signal?

If k6 lacks VUs to start scheduled iterations on time, `dropped_iterations` rises. Causes include:

- `preAllocatedVUs`/`maxVUs` too low for iteration durations.
- Slow endpoints keeping VUs busy too long.
- Load generator short on CPU/RAM/network.
- Script containing sleeps or expensive synchronous work.
- Overloaded server prolonging iterations.

Monitor generator CPU/RAM. Do not raise VUs indefinitely, or the generator itself becomes the bottleneck and results no longer reflect Nginx.

## 7. Using wrk for HTTP Benchmarking

wrk is a lightweight HTTP benchmarking tool suited to generating load with fixed thread and connection counts. It reports achieved throughput under fixed concurrency, not open-arrival behavior.

### 7.1. Basic Command

```bash
wrk -t4 -c100 -d60s --latency http://127.0.0.1:18089/
```

Meaning:

- `-t4`: 4 wrk worker threads.
- `-c100`: keep up to 100 connections open.
- `-d60s`: run for 60 seconds.
- `--latency`: print latency percentile statistics.

Start at low concurrency, verify Nginx behavior, and step upward. Do not assume 100 connections suits every system.

### 7.2. Stepping Load in Stages

Example:

```bash
wrk -t2 -c20 -d60s --latency http://127.0.0.1:18089/
wrk -t4 -c50 -d60s --latency http://127.0.0.1:18089/
wrk -t4 -c100 -d60s --latency http://127.0.0.1:18089/
wrk -t8 -c200 -d60s --latency http://127.0.0.1:18089/
```

Keep endpoint, payload, host, and environment fixed when comparing concurrency tiers. Each run needs warm-up and sufficient duration to stabilize.

### 7.3. Using Lua Scripts for Request Mixes

Create `requests.lua`:

```lua
local counter = 0

request = function()
    counter = counter + 1

    if counter % 4 == 0 then
        return wrk.format("GET", "/api/items")
    end

    return wrk.format("GET", "/catalog")
end
```

Run:

```bash
wrk -t4 -c100 -d90s --latency -s requests.lua http://127.0.0.1:18089
```

This sends roughly one `/api/items` request out of every four, with the rest targeting `/catalog`. This is a deterministic per-thread modulo mix, not true global random sampling. When random distributions or dynamic payloads are needed, write appropriate Lua logic and record seeds/datasets for reproducibility.

### 7.4. Reading wrk Output

Output typically includes:

- `Requests/sec`: observed completed request rate.
- `Transfer/sec`: bytes transferred per second.
- Latency statistics: mean, stdev, max, and percentiles per wrk build.
- Socket errors: connect, read, write, or timeout errors.

Higher RPS is not automatically better if p99 latency spikes or errors appear. Always evaluate latency and errors alongside achieved RPS.

### 7.5. Limitations of wrk

wrk uses a connection/worker model where sending pace depends on response times. Never read `-c100` as 100 RPS; it specifies concurrent connections. Do not use base wrk to hold a fixed target rate, benchmark WebSocket/gRPC, or evaluate HTTP/2 multiplexing.

## 8. Observing Nginx, Upstreams, and Load Generator

Metrics from k6/wrk show the client view. To pinpoint bottlenecks, align them with Nginx, backend, and host metrics over the same time window.

### 8.1. Client-Side Metrics

Collect at minimum:

- Target and achieved RPS.
- p50, p90, p95, p99, and max latency.
- HTTP failure rate and status distribution.
- Connection/TLS timings.
- Dropped iterations (when using k6 arrival-rate).
- Response bytes/second and request mix.

If client latency rises while Nginx processes fast, check network paths, DNS, TLS handshakes, the load generator, and body download time.

### 8.2. Nginx Metrics via Access Logs

Log timing and status variables in access logs:

```nginx
log_format loadtest
    '$time_iso8601 '
    'request_id=$request_id '
    'status=$status '
    'request_time=$request_time '
    'upstream_status=$upstream_status '
    'upstream_connect_time=$upstream_connect_time '
    'upstream_header_time=$upstream_header_time '
    'upstream_response_time=$upstream_response_time '
    'upstream_addr=$upstream_addr '
    'cache=$upstream_cache_status';

access_log /var/log/nginx/loadtest.log loadtest;
```

Useful fields:

- `$request_time`: elapsed time from reading the first request byte until writing the access log after sending the response.
- `$upstream_connect_time`: time establishing the upstream connection.
- `$upstream_header_time`: time receiving response headers from upstream.
- `$upstream_response_time`: time receiving the response from upstream.
- `$upstream_status`: status returned by upstream.
- `$upstream_addr`: chosen upstream address.
- `$upstream_cache_status`: cache state if passing through proxy cache.

When retries/failovers cross multiple upstreams, upstream variables may hold multiple values in attempt order. Never assume every field is always a single scalar number. Ensure log formats omit secret tokens/cookies/queries; enable detailed test logs only where needed.

### 8.3. Nginx Status Metrics

`ngx_http_stub_status_module` exposes a basic status page. Example:

```nginx
server {
    listen 127.0.0.1:8081;

    location = /nginx_status {
        stub_status;
        allow 127.0.0.1;
        deny all;
    }
}
```

Basic counters include `Active connections`, `accepts`, `handled`, `requests`, `Reading`, `Writing`, and `Waiting`. Restrict network access to the status endpoint; never expose it publicly on the Internet.

`stub_status` requires `ngx_http_stub_status_module` in the binary (check via `nginx -V`) and does not replace full CPU, memory, latency, or upstream metrics. Pair it with an exporter/agent suited to your platform for detailed dashboards.

### 8.4. Host and Container Metrics

Track with synchronized timestamps:

| Category | Metrics |
| --- | --- |
| CPU | utilization, throttling, load average, context switches |
| Memory | RSS/working set, limit, swap, OOM events |
| Network | throughput, packet drops, retransmits, socket errors |
| File descriptors | open FDs, limits, accept failures |
| Disk | IOPS, throughput, latency, free space |
| Nginx | active connections, request rate, worker CPU, error log |
| Upstream | request rate, latency, queue, connection pool, saturation |
| Load generator | CPU, RAM, NIC, VUs/threads, socket errors |

If the generator hits 100% CPU or NIC saturation, observed RPS does not represent Nginx capacity. You may need distributed generators with aggregated results, recording total load-generating workers/instances.

### 8.5. Correlating Nginx and Client Timings

k6's `http_req_duration` measures client-side time across sending, waiting, and receiving. Nginx's `$request_time` measures server-side request lifecycle. Because the two metrics have different start and end boundaries, never subtract them directly to deduce exact network latency.

If client latency climbs alongside `$upstream_response_time`, investigate the backend or upstream connectivity. If `$upstream_response_time` stays flat while `$request_time` climbs, inspect client upload/download speeds, response sizes, buffering, or network. If Nginx timings stay flat while client latency climbs, inspect DNS, TLS, client network, or the generator.

### 8.6. Distinguishing Nginx Errors from Backend Errors

Compare `$status`, `$upstream_status`, and error logs:

- 502: Nginx received no valid upstream response or hit a connection error.
- 503: may originate from an Nginx limiter, upstream, or application; verify the emitting layer.
- 504: Nginx timed out waiting on the upstream.
- 429: usually indicates rate/quota enforcement; confirm whether module or application returned it.
- Upstream 5xx: backend returned an error, and Nginx forwarded the status per config.

A single status code rarely reveals root cause. Join request ID, upstream address, timings, and backend logs over the same interval.

### 8.7. Checking Individual Upstream Load

With multiple backends, collect per-instance request counts, latency, CPU, memory, connection pools, and error rates. Uneven distribution may stem from balancing algorithms, keepalive, sticky sessions, differing endpoints, or backend readiness.

When evaluating balancing algorithms, hold workload and replica counts constant and change one setting at a time. Confirm Nginx actually sends traffic to all expected upstream servers.

## 9. Specialized Load Test Scenarios for Nginx

Load tests can isolate individual Nginx layers. Design separate scenarios to quantify caching, TLS, keepalive, load balancing, and rate limiting.

### 9.1. Static Content vs. Reverse Proxy

Benchmark static files separately to evaluate direct file serving. Then benchmark APIs through reverse proxy to bring upstreams into the path.

| Scenario | Requests | What to observe |
| --- | --- | --- |
| Static | GET small/large files | RPS, bytes/sec, disk/cache, CPU |
| Proxy API | GET to backend | upstream timing, connection reuse, status |
| Mixed | static + API per request mix | Nginx and backend resources under combined load |

Never use an ultra-lightweight health endpoint to represent database-backed or large-payload API responses.

### 9.2. Cache Hit vs. Cache Miss

Create two independent tests:

1. Warm the cache with a known set of URLs/keys, then run load over that exact key set to measure hits.
2. Use uncached keys or an isolated cache zone to measure misses.

Record `$upstream_cache_status`, upstream request rate, and backend CPU. Confirm cache keys do not accidentally share private responses across users; never place real auth data in tests.

### 9.3. TLS Handshakes and Keepalive

Compare:

- HTTPS with connection reuse.
- HTTPS opening frequent new connections.
- Internal plain HTTP in the lab as a non-TLS baseline.

Capture `http_req_connecting` and `http_req_tls_handshaking` on the client. Ensure SNI/hostname/certificates are valid; if skipping TLS verification in a test, explicitly mark it as not validating certificates.

### 9.4. Upstream Keepalive

Measure with upstream keepalive disabled and enabled while holding backend count, request mix, and client behavior fixed. Watch backend connection counts, connect times, and backend CPU.

Look beyond mean latency. Verify whether backends impose connection, worker, or file descriptor caps; Nginx keepalive settings must fit backend capacity.

### 9.5. Load Balancing

For multi-server upstreams, send sufficiently varied requests and inspect distribution:

- Request count per backend.
- p95/p99 per backend.
- Error rates and connection resets.
- Skew from `weight`, `least_conn`, or sticky behavior.
- Time to detect unhealthy backends and recover.

Do not expect every algorithm to distribute identically to the exact request in every workload. `least_conn`, weights, keepalive, and differing response times naturally produce unequal counts.

### 9.6. Rate Limiting and Bursts

Test at three levels:

- Below rate limit: vast majority of requests succeed.
- Near threshold: observe delaying/bursting.
- Above threshold: verify rejections return configured status.

Log `$limit_req_status`, `$limit_conn_status`, `$status`, and `upstream_status` if present. The two limiter status variables were added in Nginx 1.17.6; verify binary version before referencing them in log formats. When a rate limiter returns 429/503 per policy, k6 treats that response as failed under default expected statuses; separate "policy enforcement test" from "business request success".

### 9.7. Retries, Timeouts, and Backend Failures

In staging/lab, deliberately slow or stop a backend under a controlled scenario. Measure:

- Client latency and 502/504 rates.
- Upstream retry counts.
- Failover time to another backend.
- Duplicate requests and idempotency impact.
- Recovery time once the backend returns.

Never take down production backends to test failover without an approved plan.

### 9.8. WebSocket and gRPC

Use tools supporting the exact protocol:

- WebSocket: measure concurrent connections, handshake success, message rate, payload size, ping/pong, and disconnects.
- gRPC: measure RPCs/sec, per-method latency, status codes, stream duration, message size, and concurrent streams.

Do not use HTTP/1.1 wrk to substitute for WebSocket/gRPC load tests. With k6, use the respective WebSocket/gRPC APIs and define whether one iteration represents a handshake, a message, or an RPC.

## 10. Lab: Benchmarking Local Nginx with k6 and wrk

This lab runs an Nginx container bound strictly to loopback, then runs k6 or wrk from the load-generating host. The aim is practicing the smoke → load → analysis workflow and verifying generator health. This is a tooling exercise, not a benchmark for publishing production capacity.

### 10.1. Prerequisites

- Docker Engine running.
- k6 installed on the host; wrk optional.
- Host port 18089 unused by other programs.
- Current directory contains `load.js` from Section 6.

### 10.2. Starting Lab Nginx

Run the Nginx image on loopback:

```bash
docker run --rm --detach --name nginx-load-lab --publish 127.0.0.1:18089:80 nginx:stable
```

Verify response before generating load:

```bash
curl -i http://127.0.0.1:18089/
docker logs nginx-load-lab
```

The request must return a successful response. If the port is occupied, pick another port and pass the matching URL to k6/wrk.

### 10.3. Running k6

```bash
k6 run --env BASE_URL=http://127.0.0.1:18089 load.js
```

The sample script requests Nginx's default page at roughly 100 iterations/second for 3 minutes. Since each iteration sends one request, target rate is roughly 100 requests/second. Observe:

- `http_req_duration` and p95/p99.
- `http_req_failed` and `checks`.
- `dropped_iterations`.
- CPU/RAM on the host running k6 and Docker.

If dropped iterations appear or the generator hits resource ceilings, lower target rate or move the generator to a dedicated machine before evaluating Nginx.

### 10.4. Running wrk

Run after k6 finishes:

```bash
wrk -t4 -c50 -d60s --latency http://127.0.0.1:18089/
```

Repeat across low/high connection counts while keeping duration and endpoint fixed. Never run k6 and wrk simultaneously against the same lab when comparing, as both generators compete for CPU/network and skew results.

### 10.5. Comparing and Recording Results

Build a results table:

| Run | Tool/model | Target or concurrency | Achieved RPS | p95 | p99 | Error rate | Notes |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | k6 constant arrival | 100 iter/s | ... | ... | ... | ... | ... |
| 2 | wrk closed-loop | 50 connections | ... | ... | ... | ... | ... |

Do not compare two rows directly as equivalent measurement models. k6 arrival-rate holds a fixed iteration schedule; wrk with fixed connections adapts pace to response time. The table documents conditions and metrics for analysis.

### 10.6. Stopping and Cleaning Up the Lab

```bash
docker stop nginx-load-lab
```

Because the container launched with `--rm`, it is removed once stopped. Never run cleanup commands against production or non-lab container names.

## 11. Analyzing Results and Finding Bottlenecks

Benchmark results must be interpreted along causal chains. Dropping RPS or rising latency is only a symptom; cross-check metrics to locate the bottleneck.

### 11.1. Reading Results in Order

1. Verify whether the generator achieved the target rate.
2. Inspect error rate and status distribution.
3. Inspect p50/p95/p99 to uncover tail latency.
4. Cross-check Nginx CPU, memory, network, and file descriptors.
5. Cross-check upstream timing, backend resources, and connection pools.
6. Check cache hit/miss, TLS handshakes, and keepalive.
7. Compare against a baseline sharing the same configuration and workload.

If target RPS was missed, never claim the server maxed out at achieved RPS without investigating. Either the generator couldn't emit enough requests or the server overloaded.

### 11.2. Common Bottleneck Signals

| Observation | Likely area to investigate |
| --- | --- |
| High Nginx CPU, low upstream timing | TLS, compression, logging, regex/locations, workers/processes, or CPU quota |
| Low Nginx CPU, high upstream response time | Backend CPU/DB, queues, connection pools, or downstream dependencies |
| High `upstream_connect_time` | DNS, TCP connect, backend accept queue, network, or connection churn |
| High `upstream_header_time` | Slow backend processing before sending headers |
| High `request_time` yet low upstream time | Client upload/download speed, large response bodies, buffering, or network |
| Rising p99, flat p50 | Subset of slow requests, retries, queuing, or uneven backends |
| Rising 502/504 | Upstream resets/refused, timeouts, backend restarts, or network |
| Rising 429/503 at threshold | Rate/connection limits or capacity policies |
| High cache hit yet overloaded backend | Cache key/method mismatch, non-cacheable requests, or different miss workload |
| Slow Nginx and high generator CPU | Generator is the bottleneck; server not yet isolated |

These signals are initial hypotheses, not final conclusions. Verify against actual logs, metrics, and configs.

### 11.3. Inspecting Statuses and Error Logs

Group responses:

- 2xx/3xx: expected successful flow responses.
- 4xx: request/client/policy; 401/403/404 may indicate a test bug if endpoints expect other statuses.
- 429: rate/quota policy.
- 5xx: Nginx, upstream, or application; separate 500/502/503/504.
- Transport errors: no HTTP response received or TLS/connect failure.

Join access logs, error logs, and backend logs by request ID or timestamp. Do not leave verbose debug logging running during heavy load tests; debugging adds significant overhead and log volume.

### 11.4. Checking Stability Across Runs

Run the same scenario at least several times after warm-up and compare distributions rather than a single run. If results fluctuate widely, look for noisy neighbors, autoscaling, cache state shifts, background jobs, CPU throttling, or network jitter.

Report the median across runs where appropriate and retain individual runs to show variance. Never discard failing runs from reports without explaining why.

### 11.5. Distinguishing Capacity from Saturation

Capacity is the load level satisfying chosen quality gates. Saturation occurs when a resource or queue hits its ceiling and performance degrades. A server can achieve high throughput while p99 violates its SLO; that level is not usable service capacity.

Reports should state the highest load still meeting p95/p99 and error-rate targets alongside the resource closest to saturation.

### 11.6. Common Load Test Design Mistakes

- Running the generator on the same machine as Nginx and calling results server capacity.
- Measuring only `GET /healthz` and extrapolating to database-backed APIs.
- Failing to specify warm vs. cold cache state.
- Comparing closed-loop wrk against arrival-rate k6 without stating the models.
- Raising connections without checking generator CPU/RAM/file descriptors.
- Running too briefly, skipping warm-up, or omitting steady state.
- Failing to record image version, config, replicas, and dataset.
- Choosing thresholds unrelated to SLOs.
- Failing to verify requests actually hit the target Nginx.
- Running excessive load against shared services with no stop conditions.

## 12. Operating Load Tests in CI/CD and Reporting

Load tests should be tiered appropriately. Not every commit needs a long stress/soak run; tier testing to keep feedback fast and costs reasonable.

### 12.1. Pipeline Tiers

| Stage | Test type | Goal |
| --- | --- | --- |
| Pull request | Config check + smoke | Catch syntax, routing, and basic upstream bugs |
| Build/release candidate | Baseline/short load | Catch clear performance regressions |
| Nightly | Profiled load/capacity | Track day-to-day performance trends |
| Before major release | Controlled stress/spike/soak | Confirm endurance and recovery |
| Post-deploy | Small synthetic/smoke | Confirm live path after rollout |

Use dedicated runners or resource-stable environments for performance measurements. Shared CI runners suffer noisy CPU/network variance that spoils repeatability.

### 12.2. Archiving Artifacts and Metadata

Archive:

- k6/Lua scripts and tool versions.
- Image digest and Nginx config revision.
- Environment, replica count, CPU/RAM quotas.
- Target RPS/concurrency, ramp, duration.
- Dataset/request mix and cache state.
- Summary results and raw metrics where needed.
- Dashboard snapshots or metric exports.
- Change notes and reasons for any reruns.

Never store tokens, cookies, passwords, private keys, or personal data in scripts/artifacts. Inject test credentials from a secret store and rotate/clean them per policy.

### 12.3. Setting Reasonable Quality Gates

Quality gates can enforce:

- Error rate below threshold.
- p95/p99 within SLO.
- Dropped iterations equal to 0 for arrival-rate tests.
- Achieved RPS matching target during steady state.
- No abnormal 502/503/504 spikes.
- CPU/memory within operational bounds.

Scope thresholds to the steady-state window; avoid grading warm-up/cool-down together with steady-state latency. Use tags to apply distinct thresholds per endpoint.

### 12.4. Avoiding Production Benchmark Interference

- Prefer production-like staging environments.
- If production load testing is necessary, require an approved schedule, scope, rate cap, observer, and explicit abort authority.
- Use hostname/endpoint allowlists targeting only approved resources.
- Never run ad-hoc spikes/stress tests through CDNs or shared infrastructure.
- Isolate test data and trigger no real side effects.
- Watch alerts for unexpected blast radius.
- Abort immediately at any sign of customer or sibling-service impact.

### 12.5. Short Report Template

```text
Test ID:
Date/time:
Target environment:
Nginx image/version/config:
Upstream topology:
Generator/tool/version:
Protocol:
Request mix:
Cache state:
Target RPS / concurrency:
Ramp-up / steady duration / cool-down:
Achieved RPS:
p50 / p95 / p99:
HTTP error rate and status distribution:
Dropped iterations:
Nginx CPU/RAM/connections:
Upstream CPU/RAM/latency:
Generator CPU/RAM/network:
Quality gate:
Result: PASS / FAIL / INCONCLUSIVE
Bottleneck / observations:
Follow-up action:
```

If the generator or environment was unstable, conclude `INCONCLUSIVE` rather than `PASS`. Reports must document measurement limitations and untested factors.

## 13. Checklist, Exercises, and Key Takeaways

### 13.1. Pre-Run Checklist

1. **Authorization:** confirm target, window, rate cap, and owner.
2. **Objective:** record the question to answer and SLO/quality gates.
3. **Path:** confirm requests traverse the target Nginx, CDN/WAF, and upstreams.
4. **Environment:** record image, config, version, replicas, and resource limits.
5. **Generator:** verify CPU/RAM/NIC and network placement.
6. **Workload:** define endpoint mix, payloads, dataset, and cache state.
7. **Protocol:** record HTTP version, TLS, SNI, WebSocket/gRPC if used.
8. **Model:** choose open/closed and explain why.
9. **Phases:** set warm-up, ramp, steady, cool-down, and durations.
10. **Thresholds:** define p95/p99, error rate, checks, and dropped iterations.
11. **Observability:** synchronize clocks, access logs, error logs, and upstream metrics.
12. **Safety:** define stop conditions, alerts, and generator abort control.
13. **Execution:** run smoke first, then step load upward.
14. **Analysis:** correlate client, Nginx, upstream, host, and generator metrics.
15. **Repeatability:** repeat runs and record inter-run variance.
16. **Artifacts:** archive scripts, versions, config revisions, and summaries.
17. **Privacy:** keep real tokens/cookies/user data out of logs and artifacts.
18. **Cleanup:** stop generators and remove containers/test data per plan.
19. **Comparison:** compare only runs with matching conditions.
20. **Conclusion:** record PASS/FAIL/INCONCLUSIVE and measurement limitations.

### 13.2. Applied Exercises with Answers

**Q1.** How do RPS and concurrency differ?

**Answer:** RPS is request rate; concurrency is the number of simultaneous active requests/operations. Connection count does not always equal concurrency, especially with keepalive and HTTP/2.

**Q2.** What does p95 latency mean?

**Answer:** 95% of requests have latency at or below the p95 value; the remaining 5% are slower.

**Q3.** Why is average latency insufficient?

**Answer:** Averages can hide tail latency; p95/p99 expose slow outlier groups.

**Q4.** Which model does k6 `constant-arrival-rate` implement?

**Answer:** Open workload; it schedules iterations at a fixed arrival rate.

**Q5.** Which model does k6 `ramping-vus` typically simulate?

**Answer:** Closed workload with virtual users scaling across stages.

**Q6.** What might rising `dropped_iterations` indicate?

**Answer:** k6 lacked enough VUs to start scheduled iterations on time; causes include VU allocation, slow servers, or generator resource exhaustion.

**Q7.** Does `wrk -c100` mean 100 RPS?

**Answer:** No. It specifies 100 concurrent connections; achieved RPS depends on latency and processing speed.

**Q8.** Why avoid base wrk for benchmarking gRPC?

**Answer:** wrk primarily drives HTTP/1.x; gRPC uses HTTP/2 and RPC/stream semantics requiring protocol-aware tools.

**Q9.** Why record warm vs. cold cache state?

**Answer:** Cache hits and misses impose completely different upstream loads; omitting cache state makes runs incomparable.

**Q10.** Which Nginx metric captures upstream response time?

**Answer:** `$upstream_response_time`; correlate it with `$upstream_connect_time`, `$upstream_header_time`, and `$request_time`.

**Q11.** Why does `$request_time` not equal client latency?

**Answer:** The two metrics have different start/end boundaries; clients also experience DNS, TCP/TLS, network transit, and response reading.

**Q12.** When p99 climbs while p50 stays flat, what should you inspect?

**Answer:** Tail latency, queuing, retries, uneven backends, connection pools, network, and request mix.

**Q13.** Why must the load generator itself be monitored?

**Answer:** If the generator runs out of CPU/RAM/network, it cannot emit the target load and becomes the measurement bottleneck.

**Q14.** When a rate limiter returns 429 per policy, can k6 report failed requests?

**Answer:** Yes. Under default expected statuses, 429 lies outside the 200–399 success range; separate policy validation from request success criteria.

**Q15.** Should ad-hoc stress tests run against production?

**Answer:** No. Require approved scope, schedule, rate cap, observers, stop conditions, and safeguards for live traffic.

**Q16.** When is `INCONCLUSIVE` more appropriate than `PASS`?

**Answer:** When the generator or environment is unstable, target rate was missed, observability is missing, or test conditions cannot confirm quality gates.

### 13.3. Operational Mental Model

```text
Define objective and SLO
          |
          v
Describe request path and workload
          |
          v
Choose tool and load model
          |
          v
Smoke test -> Baseline -> Ramp-up
          |
          v
Steady load + collect metrics
          |
          +--> Client: RPS, p95/p99, errors
          +--> Nginx: status, request/upstream time
          +--> Backend: CPU, queue, connection pool
          +--> Generator: CPU, RAM, network, dropped iterations
          |
          v
Compare with quality gates
          |
     +----+-----+
     |          |
    PASS       FAIL / INCONCLUSIVE
     |          |
     v          v
Record result  Find bottleneck / fix test conditions
     |          |
     +----<-----+
          |
          v
Repeat under controlled conditions
```

Three essentials to keep clear:

- **Measure with the right model:** target RPS, VUs, and connections are distinct concepts; state open vs. closed workload.
- **Read the full system:** client latency, Nginx timing, upstream health, and generator resources must be correlated over the same window.
- **Conclude against SLOs:** capacity is meaningful only when target throughput holds alongside p95/p99 and error-rate SLOs under reproducible conditions.

**Conclusion:** Reliable load testing starts from clear objectives and workloads, picks tools matching the load model, ramps traffic safely, and observes client, Nginx, upstreams, and the load generator together. k6 fits scripted arrival-rate tests with checks and thresholds; wrk fits thread/connection HTTP benchmarks. Archive conditions, repeat runs, and claim capacity only when quality holds at the recorded load.

## References

- [Grafana k6 — Scenarios and executors](https://grafana.com/docs/k6/latest/using-k6/scenarios/)
- [Grafana k6 — Constant arrival rate executor](https://grafana.com/docs/k6/latest/using-k6/scenarios/executors/constant-arrival-rate/)
- [Grafana k6 — Thresholds](https://grafana.com/docs/k6/latest/using-k6/thresholds/)
- [Grafana k6 — Built-in metrics](https://grafana.com/docs/k6/latest/using-k6/metrics/reference/)
- [Grafana k6 — Checks](https://grafana.com/docs/k6/latest/using-k6/checks/)
- [wrk — HTTP benchmarking tool](https://github.com/wg/wrk)
- [wrk2 — Constant throughput benchmarking](https://github.com/giltene/wrk2)
- [Nginx — ngx_http_stub_status_module](https://nginx.org/en/docs/http/ngx_http_stub_status_module.html)
- [Nginx — ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html)
- [Nginx — ngx_http_upstream_module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html)
