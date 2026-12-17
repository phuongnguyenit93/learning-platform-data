# Evaluating Configuration Changes Under Equivalent Measurement Conditions

When operating Nginx, a configuration change can make the system faster in one scenario while making it slower or less stable in another. For example, enabling caching can cut response times for repeated content while offering little help for ever-changing requests; increasing upstream connections can boost concurrency while overloading the backend.

Therefore, never declare a configuration better based on gut feeling, a single page load, or an isolated RPS figure. Measure before and after each change using the **same scenario, same environmental conditions, and same metric collection method**. This lesson presents how to design repeatable measurements, read Nginx metrics, and evaluate both performance and stability.

## 1. Purpose of Measurement

A good measurement must answer three questions:

1. **What change is being evaluated?** For example: enabling `proxy_cache`, tuning upstream `keepalive`, changing `proxy_buffering`, enabling compression, or adjusting TLS policies or rate limits.
2. **What is the expected impact?** For example: lower p95 latency, higher successful requests per second, lower backend connect time, or lower backend CPU load.
3. **What criteria prove the change helps without degrading quality?** For example: p95 drops at least 10%, error rate does not rise, CPU does not stay saturated, and no SLO is violated.

Before running tests, state your hypothesis and acceptance criteria clearly. Without pre-defined criteria, it is too easy to cherry-pick favorable numbers afterward.

### Metrics to Track

| Group | Metrics | Significance in Evaluation |
|---|---|---|
| Throughput | Successful requests/second (successful RPS) | Useful processing capacity, excluding failed requests from good results |
| Latency | p50, p95, p99 latency | User-perceived response time; p95/p99 expose slow tail requests |
| Errors | HTTP 5xx rate, timeouts, connection resets | Detects systems handling higher load while losing stability |
| Nginx | Active connections, Reading, Writing, Waiting | Inspects connection states inside Nginx |
| Upstream | Connect time, header time, response time | Separates connection setup time from backend processing/transfer time |
| Resources | CPU, RAM, network, file descriptors, disk I/O | Detects bottlenecks or rising resource costs |
| Cache | HIT, MISS, BYPASS, and cache hit ratio | Quantifies actual caching benefit in the target workload |

No single metric describes performance completely. Rising RPS paired with spiking p99 or rising 5xx rates signals a system pushed to its limit rather than a holistic improvement.

## 2. Principles of Fair Comparison

### 2.1. Change Only the Variable Under Test

If you simultaneously enable caching, switch load-balancing algorithms, add workers, and modify TLS settings, good or bad outcomes cannot be traced to a single cause. In one test round, change one primary factor; if testing multiple changes, split them into separate rounds or an explicit test matrix.

Document before/after configurations, Nginx version, compiled modules, backend versions, and related changes. `nginx -t` validates configuration syntax, not whether performance improved.

### 2.2. Hold Influencing Conditions Constant

| Condition | What Must Stay Identical Across Runs |
|---|---|
| Host | CPU, RAM, container/cgroup limits, OS, kernel, and background load |
| Nginx | Version, modules, worker count, and unrelated configuration |
| Backend | App version, dataset, replica count, resources, and load state |
| Network | Load generator host, network path, latency, and client placement |
| Requests | URLs, methods, headers, payloads, response sizes, and traffic mix |
| Connections | HTTP version, keepalive, concurrency, and connection reuse behavior |
| Security | TLS version, cipher policy, and TLS session reuse if testing HTTPS |
| Cache | Cache policy and initial cache state: cold-cache or warm-cache |
| Timing | Warm-up duration, measurement window, and cooldown intervals |
| Tooling | Measurement tools, tool versions, flags, and metric calculations |

Not every test needs identical global constants across projects, yet conditions must be **identical between the options being compared**. When testing TLS or cache policies, that policy is the test variable; all other factors must remain controlled.

### 2.3. Distinguish Cold-Cache and Warm-Cache

With `proxy_cache`, results depend heavily on cache state:

- **Cold-cache:** target content is absent from cache; requests typically traverse to the upstream to fetch data.
- **Warm-cache:** content is already cached; Nginx can serve requests directly from cache.

Never compare a cold-cache run against a warm-cache run and credit the difference to configuration. Measure both scenarios separately, or ensure both options start with equivalent cache state. Keep warm-up duration and URL sets identical too.

### 2.4. Keep Input Load Consistent

Running the same CLI command does not guarantee identical load if client environments or request pacing differ. Specify:

- Load generator threads and concurrent connections.
- Target request rate, if the tool supports rate limiting.
- Endpoint, method, payload mix, and cacheable request ratio.
- Run duration and warm-up period.
- Success rate, rate-limited requests, and error rates.

A common pitfall: **closed-loop** load tools with fixed concurrency send a new request only after the prior one completes. As latency drops, actual send rate rises. Consequently, identical connection counts do not mean identical offered request rates. To compare latency at a fixed request rate, use a **rate-controlled/open-loop** mode with the same target rate for both options. To find peak capacity, sweep the same concurrency range and compare throughput, latency, and errors at each step.

## 3. Collecting Metrics from Nginx

### 3.1. Logging Request and Upstream Timings

Nginx can record timing variables in access logs. Example placed in the `http` block:

```nginx
log_format perf
    '$time_iso8601 '
    'status=$status '
    'rt=$request_time '
    'uct=$upstream_connect_time '
    'uht=$upstream_header_time '
    'urt=$upstream_response_time '
    'cache=$upstream_cache_status';

access_log /var/log/nginx/perf_access.log perf;
```

Key variables:

- `$request_time`: elapsed time from reading the first client byte until writing the log after sending the response. Includes client data transfer time.
- `$upstream_connect_time`: time to establish a connection to the upstream.
- `$upstream_header_time`: time to receive response headers from the upstream.
- `$upstream_response_time`: time to receive the response from the upstream.
- `$upstream_cache_status`: cache state, useful when proxy caching is configured.

Upstream variables can contain multiple values when a request tries multiple upstreams or triggers internal redirects. Never assume every log line holds a single scalar. `-` can also appear when a request bypasses upstreams or a variable is inapplicable.

Quick reading guide:

- High `request_time` with low upstream times: check response size, client download speed, buffering, and the Nginx-to-client path.
- High `upstream_connect_time`: check network connectivity, backend accept capacity, socket limits, and upstream health.
- High `upstream_header_time`: backend spends time before returning headers; inspect queues, app processing, and dependency queries.
- High `upstream_response_time`: inspect full response transfer duration, payload size, and transfer speed between upstream and Nginx.

These are clues to isolate the layer, not proof of root cause. Cross-check backend logs/metrics and host resources on all involved machines.

### 3.2. Monitoring Connections via `stub_status`

If Nginx is compiled with `http_stub_status`, enable an internal status endpoint:

```nginx
server {
    listen 127.0.0.1:8081;
    server_name localhost;

    location = /nginx_status {
        stub_status;
        allow 127.0.0.1;
        deny all;
    }
}
```

After validating config and reloading, query from the host:

```bash
curl -s http://127.0.0.1:8081/nginx_status
```

Common fields:

- **Active connections:** total active client connections.
- **accepts:** total accepted client connections since worker startup.
- **handled:** total handled connections.
- **requests:** total client requests served.
- **Reading:** Nginx is reading request headers.
- **Writing:** Nginx is sending responses.
- **Waiting:** keepalive connections waiting for the next request.

These are high-level counters and states, not replacements for access logs or per-upstream metrics. If `accepts` grows faster than `handled`, investigate resource/connection limits; verify error logs and live configuration before concluding. Never expose this status endpoint to the Internet.

### 3.3. Measure Resources on Both Proxy and Backend

In every run, record at least CPU and RAM on Nginx, the backend, and the load generator. For deeper diagnosis, also track network throughput, file descriptors, connection counts, disk I/O, context switches, and container limits.

Never measure Nginx CPU alone: a proxy change can reduce load on Nginx while shifting the bottleneck to the backend, or vice versa. The load generator can also saturate its own CPU/network before the server does; measured RPS then reflects the generator rather than Nginx's true capacity.

## 4. Before-and-After Measurement Workflow

Follow a consistent sequence for repeatability:

1. **Define the question and criteria.** Document the config to test, primary metrics, guardrail metrics, and acceptance thresholds.
2. **Capture initial state.** Record Nginx version, backend version, relevant configs, host resources, and cache state. Use `nginx -V` for build info; store effective config from `nginx -T` securely for reference, as output can contain sensitive details.
3. **Prepare a fixed workload.** Use identical endpoints, datasets, request mixes, concurrency or target RPS, and generator host.
4. **Warm up.** Run for an identical duration to stabilize the system. For warm caches, prime with the exact same request set.
5. **Measure baseline.** Run multiple trials with identical flags; record RPS, p50/p95/p99, errors, upstream timings, and resources.
6. **Apply the single target change.** Validate syntax with `nginx -t`; reload only when valid. Verify Nginx loaded the intended config.
7. **Repeat warm-up and measurement.** Reuse the exact workload, duration, tools, and collection method from the baseline.
8. **Run multiple trials.** Run at least 3–5 trials when feasible. Compare medians and dispersion; if trials vary widely, find why before concluding. Alternate baseline/candidate/baseline runs to detect background drift over time.
9. **Evaluate all metrics.** Reject throughput gains if errors, p95/p99, or resources violate set thresholds.
10. **Archive evidence and decide.** Save run parameters, timestamps, configs, logs, metrics, and conclusions. Keep a change only when gains are reproducible and guardrails hold.

Never run heavy benchmarks against production without safety plans and bounds. Prefer staging environments mirroring production; if testing production is unavoidable, use bounded load, agreed windows, and watch user impact closely.

### Example Measurement Commands

A quick `curl` check helps inspect a single request:

```bash
curl -sS -o /dev/null \
  -w 'code=%{http_code} connect=%{time_connect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  http://127.0.0.1:8080/
```

This helps inspect connect, TTFB, and total duration for one request. It is **not a load benchmark**: a single request is easily skewed by caching, scheduling, network, and transient state.

Use `wrk` for concurrent HTTP load tests:

```bash
wrk -t4 -c100 -d60s --latency http://127.0.0.1:8080/
```

Here, `-t4` spawns 4 generator threads, `-c100` maintains 100 concurrent connections, and `-d60s` runs for 60 seconds. `--latency` prints latency distribution. Keep tool versions and all flags identical across comparisons. Place the load generator on a separate host from Nginx; running on the same host causes CPU contention and skews results.

For HTTPS, WebSocket, or gRPC, use workloads matching the actual protocol and connection lifecycle. Short HTTP tests via `wrk` do not fully represent TLS handshakes, long-lived WebSocket connections, or gRPC streams. For TLS, separate new-connection tests from keepalive/session-reuse tests; for WebSocket/gRPC, also measure setup times, active connections, message latency, and disconnect rates.

## 5. Analyzing Results

### 5.1. Calculating Percent Change

For "higher is better" metrics like successful RPS:

```text
Change (%) = (After - Before) / Before × 100
```

For latency, lower values are usually better. Compute reduction percentage:

```text
Latency reduction (%) = (Before - After) / Before × 100
```

For error rates, report both before/after rates and the change in **percentage points**. For instance, rising from 0.2% to 1.2% is a 1 percentage point increase, not a 1% increase.

### 5.2. Example Benchmark Interpretation

Suppose two options are measured under identical workloads and environments:

| Metric | Baseline | After Change | Observation |
|---|---:|---:|---|
| Successful RPS | 1,800 | 2,100 | Increased ~16.7% |
| p95 latency | 240 ms | 190 ms | Decreased ~20.8% |
| HTTP 5xx | 0.1% | 1.4% | Increased 1.3 percentage points |
| Nginx CPU | 68% | 94% | Closer to saturation |

You cannot conclude the new option is better simply because RPS rose and p95 fell. The 5xx rate spiked substantially while Nginx CPU neared saturation. Inspect logs, upstream timings, and backend resources to find the cause. If initial criteria prohibited error increases, this option fails acceptance.

### 5.3. Interpreting Common Result Patterns

- **RPS rises, p95/p99 hold or fall, errors do not rise:** positive sign; still confirm across repeated trials and check resource headroom.
- **RPS rises while p99 and 5xx rise:** system may be overloading or a subset of requests is stalling; do not treat as a safe improvement.
- **p50 drops while p95/p99 stay unchanged:** typical requests sped up, yet slow tail requests persist; check per-endpoint and upstream distributions.
- **Nginx gets faster while upstream gets slower:** proxy overhead dropped, shifting the bottleneck onto the backend.
- **CPU drops while latency rises:** check whether rate limiting, I/O waits, network, backend, or workload changed.
- **Cache hits rise without lowering latency:** check response sizes, cache keys, disk I/O, client download times, and whether requests are genuinely served from cache.
- **Results fluctuate widely between trials:** measurement is unstable; inspect background load, cache state, generator, network, and backend before concluding.

## 6. Mistakes That Invalidate Measurements

1. **Comparing unequal loads:** fewer connections or lighter requests easily produce prettier numbers.
2. **Inconsistent warm-up:** first runs pay initialization, cache miss, or TLS setup costs absent in later runs.
3. **Reporting only averages:** averages mask severe p95/p99 spikes.
4. **Ignoring errors:** fast-failing requests can make average latency look lower even when user experience is worse.
5. **Testing from a saturated load generator:** client CPU or network caps distort server metrics.
6. **Changing multiple settings at once:** makes it impossible to attribute which change caused the effect.
7. **Measuring only Nginx:** misses backend, network, and OS resource constraints.
8. **Concluding from a single run:** random variance can exceed real improvements.
9. **Changing logging/metrics between runs:** logging, sampling, and monitoring consume resources; keep them constant and explicitly note any instrumentation changes.
10. **Confusing syntax checks with performance checks:** `nginx -t` only validates syntax/context, not performance.

## 7. Practical Exercise: Evaluating a Reverse Proxy Change

**Scenario:** Nginx proxies requests to an HTTP backend. The operations team wants to test whether enabling upstream keepalive lowers processing time under high request volume.

**Execution:**

1. Prepare a stable backend endpoint returning identical responses and data throughout the test.
2. Record Nginx configuration, version, worker count, host resources, and backend state.
3. Build a realistic request-mix workload; fix threads, connections, duration, and HTTP mode.
4. Measure the baseline with upstream keepalive disabled. Record successful RPS, p50/p95/p99, 5xx, `$upstream_connect_time`, `$upstream_header_time`, `$upstream_response_time`, CPU, and backend connection counts.
5. Enable keepalive per target config, run `nginx -t`, reload, and confirm the active config.
6. Warm up and re-run the exact workload. Repeat multiple trials without changing backend or generator settings.
7. Compare medians and dispersion across trials. Verify whether upstream connect time dropped while also watching active connections, CPU, tail latency, and error rates.
8. Write a conclusion against your criteria: did it improve, which metrics moved, what trade-offs appeared, and what data supports the conclusion?

**Self-Check Questions:**

- Why keep identical cache state when comparing two proxy cache configs?
- If RPS rises while p99 and 5xx rates rise together, can the change be declared successful? Why?
- Which stages do `$upstream_connect_time` and `$upstream_header_time` help distinguish?
- Why can't a single `curl` timing check replace a load benchmark?
- With the same concurrent connections, if latency changes, does a closed-loop generator necessarily maintain the same offered request rate?

## 8. Conclusion

Evaluating Nginx performance is a controlled comparison, not a race for the highest single RPS number. State a hypothesis, stabilize workload and environment, gather latency, throughput, errors, upstream timings, and resources together, and repeat trials. Treat a change as an improvement only when gains are reproducible and meet all quality criteria.

Core principle: **same conditions, same measurements, multiple repetitions, and multi-metric evaluation**. Following this keeps Nginx tuning grounded in evidence rather than guesswork.