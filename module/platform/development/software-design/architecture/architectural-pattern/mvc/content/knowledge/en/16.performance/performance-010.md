# Load Testing and Identifying Real Bottlenecks

In the **MODEL_VIEW_CONTROLLER** module, a request typically traverses many components: security filters, routing, Controller, application layer, Model, repository, database, and View. A page may feel fast for a single user yet slow noticeably under concurrent access. Causes can lie in data queries, connection pools, request worker threads, external service calls, template rendering, or how the application manages state.

**Load testing** measures application behavior under a defined workload. The goal is not merely knowing how many requests a system survives, but pinpointing at what load latency degrades, errors appear, and resources saturate. Combining test results with monitoring and profiling reveals real bottlenecks and verifies whether optimizations fix the actual issue.

## 1. What Questions Does Load Testing Answer?

Load testing generates traffic resembling real user behavior and observes how the system responds. It helps answer:

- How does the application perform under normal and peak expected load?
- How many concurrent users or requests per second still meet service objectives?
- Which endpoints suffer high latency or rapidly rising error rates?
- Which resource hits its limit first: CPU, heap, threads, connection pool, database, or external services?
- As load rises, does latency climb gradually or spike abruptly at a specific threshold?
- Once load subsides, does the system recover cleanly, or do queues, memory, and connections remain stuck?
- Does a code, query, or configuration change actually improve results?

Load testing is not just blasting requests as fast as possible. Useful tests have clear goals, scenarios, datasets, and pass criteria. Random synthetic traffic often misses critical paths in MVC applications.

## 2. Distinguishing Types of Performance Testing

| Test Type | Purpose | Example |
| --- | --- | --- |
| **Load test** | Measure the system at expected traffic | Sustain 300 virtual users for 20 minutes |
| **Stress test** | Push beyond expected load to find breaking limits and degradation patterns | Ramp users steadily until latency or errors exceed thresholds |
| **Spike test** | Verify reaction to sudden traffic surges | Traffic jumps 5x in a short burst |
| **Soak/endurance test** | Catch issues appearing only over extended runs | Sustain steady load for hours to spot memory leaks or pool exhaustion |
| **Capacity test** | Determine maximum capacity meeting defined criteria | Find highest throughput still satisfying SLA |
| **Scalability test** | Measure gains from adding resources or instances | Compare 2, 4, and 8 application instances |

Different test types may share scripts yet answer different questions. Do not label a brief high-load run a soak test, nor use stress-test failures to claim the system fails normal production traffic.

## 3. Defining Objectives and Pass Criteria

Before generating traffic, define what success looks like. Targets may include:

- Expected load: concurrent users, active sessions, or requests per second.
- Operation mix: ratios of list views, detail views, searches, form submissions, and updates.
- Latency targets: e.g., p95 for critical endpoints under 500 ms under defined conditions.
- Error targets: HTTP and business error rates within agreed limits.
- Resource headroom: CPU, heap, connection pools, and database maintain safe margins.
- Duration: long enough to reach steady state and expose cumulative issues.

Illustrative targets:

| Metric | Test Target |
| --- | --- |
| Virtual users | 250 |
| Sustained duration | 20 minutes post ramp-up |
| p95 of GET /products | Under 400 ms |
| p95 of GET /orders/{id} | Under 600 ms |
| Technical error rate | Under 1% |
| Application CPU | Average below 75%, no sustained saturation |
| Connection pool | No exhaustion, zero connection acquisition timeouts |

These numbers illustrate how to structure criteria, not universal defaults. Real targets must stem from product requirements, user behavior, infrastructure capacity, and SLAs.

## 4. Building Realistic User Scenarios

MVC applications span diverse request paths. A list page might only read data and render a template; order creation might authenticate, check stock, write to the database, and emit notifications. Testing only a lightweight endpoint fails to reveal how critical business flows hold up under load.

A composite scenario might include:

1. Users open the login page or acquire test-authorized tokens.
2. Browse paginated product lists.
3. Search with keywords and filters.
4. Open product or order detail pages.
5. Submit order creation forms with valid payloads.
6. View order history and status.
7. A small fraction perform updates or cancellations per business rules.

Not every user executes every step in identical order. Base operation weights on production logs, analytics, or product-owner estimates. Include realistic think time between actions rather than modeling users as bots firing back-to-back requests with zero pause.

Example workload distribution:

| Action | Sample Request Share |
| --- | ---: |
| Browse lists | 40% |
| Search and filter | 20% |
| View details | 25% |
| Submit create/update forms | 10% |
| Check status or history | 5% |

These percentages are samples only. If real flows require authentication, CSRF tokens, session cookies, or data extracted from prior responses, test scripts must reproduce those steps faithfully. A POST lacking a valid CSRF token or payload gets rejected early and produces misleadingly fast load results.

## 5. Modeling Concurrency and Request Rates

Two common load modeling approaches:

- **Virtual users (VUs):** simulate concurrent users stepping through action sequences with pauses between requests.
- **Arrival rate / request rate:** control how many iterations or requests start per unit time—ideal when targeting a specific input throughput.

Concurrent users are not the same as requests per second. By Little's Law, in steady state, average concurrent requests inside the system roughly equal throughput times average response time:


The formula is written as:

\[
L = \lambda W
\]

Where:

- \(L\) is the average number of requests currently processing or queued.
- \(\lambda\) is throughput in requests per second.
- \(W\) is average time spent in the system in seconds.


For instance, if an app handles 80 requests/second averaging 0.5 seconds each, roughly 40 requests are active in the system at any moment. When response times double, in-flight requests double too—even if arrival rate stays constant.

Reports should therefore record load model, achieved throughput, and latency together. Reporting merely "ran 500 users" is insufficient to compare test runs.

## 6. Key Metrics to Monitor

### Latency and Percentiles

Latency is the time from when a client initiates a request until it receives the response. Never rely solely on averages, which hide slow outlier groups.

| Metric | Meaning |
| --- | --- |
| p50 | Half of requests complete at or below this duration |
| p90 | 90% of requests complete at or below this duration |
| p95 | 95% of requests complete at or below this duration |
| p99 | 99% of requests complete at or below this duration |
| Max | Slowest observed request; sensitive to outliers and sample size |

For example, p95 = 700 ms means 95% of measured requests finished in 700 ms or less while 5% took longer. p99 highlights tail latency, though it requires sufficient sample counts and understanding how your tool computes percentiles.

### Throughput and Error Rates

- **Throughput:** completed requests or transactions per unit time.
- **Error rate:** percentage of requests failing test assertions.
- **Apdex:** composite satisfaction score based on latency thresholds, if used by your organization.
- **Business success rate:** percentage of business operations truly succeeding, beyond HTTP 2xx codes.

An endpoint can return HTTP 200 containing a business error in the body, or return 302/303 normally after an HTML form submission. Separate technical failures, expected business rejections, and successes per endpoint contract.

### System Resources

Monitor simultaneously:

- CPU, load average, and memory usage.
- Heap, non-heap, garbage collection, and pause times.
- Active threads, blocked threads, and executor queues.
- Active/waiting database connections and acquisition wait time.
- Database CPU, I/O, locks, buffer/cache, and connection counts.
- Latency, timeouts, and error rates of external services.
- Queue depth, oldest message age, and busy workers.
- Network bandwidth, disk I/O, and response sizes.

Align client-side and server-side clocks and measurements to separate application processing from network, proxy, or static-asset time.

## 7. Mapping Load onto the MVC Request Path

To locate bottlenecks, know which layer consumes time:

~~~mermaid
flowchart TD
    A[Load generator] --> B[Network / Load balancer]
    B --> C[Security filters]
    C --> D[DispatcherServlet / Routing]
    D --> E[Controller]
    E --> F[Application service / Model]
    F --> G[Repository / ORM]
    G --> H[(Database)]
    F --> I[External services]
    E --> J[View rendering / Serialization]
    J --> K[HTTP response]
~~~

Layers can overlap or call each other repeatedly. A Controller calls a service, the service queries the database multiple times, and the View triggers lazy loading for extra queries. Total response time alone cannot isolate where slowness occurs.

Use traces or instrumentation to time segments: filters, handlers, use cases, repositories, SQL queries, outbound HTTP calls, and rendering/serialization. Use correlation IDs or trace IDs to link logs and spans for each request.

## 8. Recognizing Bottleneck Symptoms

Bottlenecks typically surface through one or more signatures:

| Symptom | Possible Cause | Data to Inspect |
| --- | --- | --- |
| CPU near 100%, latency rises with load | Heavy computation, serialization, regex, crypto, or tight loops | CPU profiles, flame graphs, per-span durations |
| Low CPU yet long request waits | I/O waits, locks, pools, or external services | Thread dumps, connection wait times, distributed traces |
| Connection pool frequently exhausted | Slow queries, long transactions, or undersized pool | Active/idle/pending connections, slow query logs, hold times |
| High database CPU/I/O | Unindexed queries, broad scans, N+1, or lock contention | Query plans, slow query logs, lock waits |
| Heap climbing steadily during soak tests | Retained references, unbounded caches, or leaks | Post-GC heap usage, heap dumps, allocation profiles |
| p99 spikes while p50 stays flat | Occasional blocked requests, GC pauses, locks, or slow downstreams | Tail traces, GC logs, thread dumps |
| Queue growing continuously | Insufficient workers or slow downstreams | Queue depth, oldest message age, worker throughput |
| Only one endpoint is slow | Endpoint-specific query or logic | Traces, SQL, payloads, and view models |
| All endpoints degrade together | Saturated shared resource | CPU, DB, network, pools, and shared dependencies |

A single metric rarely proves root cause. High database CPU could indicate bad queries or simply higher valid traffic. Cross-reference throughput, query counts, query plans, and execution durations.

## 9. Common Bottlenecks in MVC Applications

### Database Queries and N+1

A list page fetches 50 orders, then queries customer or line items separately per order. Total queries scale with row count—classic N+1.

Detection:

- Count queries per request.
- Inspect traces for repeated identical queries in sequence.
- Check ORM fetch plans and lazy relationships.
- Read execution plans of slow queries.

Fixes include targeted projections, controlled fetch joins or batch fetching, proper indexes matching filters, and pagination. Never add indexes indiscriminately, as they slow writes and consume storage.

### Connection Pools

If every request needs the database while the pool has few connections, requests queue up. Blindly increasing pool size can backfire: databases have finite resources, and excessive concurrent connections can degrade throughput.

Measure connection acquisition wait, hold duration, active/idle counts, and pending requests. Check whether transactions stay open too long or wrap external API calls while holding a connection.

### Thread Pools and Blocking I/O

Requests can occupy threads while waiting on HTTP clients, databases, or files. Once blocked threads exhaust the pool, incoming requests stall even with idle CPU.

Monitor active threads, queue depth, rejected tasks, and thread dumps. Improve via explicit timeouts, properly sized downstream pools, shorter blocking sections, or suitable async models—never just cranking thread counts without accounting for memory and downstream limits.

### View Rendering and Serialization

Complex templates, large loops, getters firing lazy loads, or bloated JSON payloads all slow responses.

Measure rendering/serialization duration separately from response size, item counts, and render-time query counts. Trimming unneeded fields, paginating, and building clean view models generally outperforms guesswork template micro-optimizations.

### External Services

MVC requests may call payment, search, email, or partner APIs. Slow downstreams pin application threads and cascade failures.

Monitor latency, timeouts, error rates, and concurrent calls per external dependency. Enforce timeouts, concurrency caps, backoff retries, and circuit breakers. Never retry infinitely or retry every error, which amplifies load on struggling services.

### Caches

Caches cut database load yet become bottlenecks under high miss rates, flawed keys, or concurrent stampedes. Monitor hit/miss ratios, evictions, load latency, and cache memory. Verify data correctness and tenant/user scoping before caching responses.

## 10. Load Generation and Observability Tools

Pick tools fitting your protocols, load models, and ecosystem:

| Tool | Common Strengths |
| --- | --- |
| **k6** | JavaScript scripting, thresholds, arrival-rate executors, CI integration |
| **Apache JMeter** | GUI configuration, broad protocol support, rich plugin ecosystem |
| **Gatling** | Code-based scenarios, detailed load modeling and reports |
| **wrk / wrk2** | Lightweight low-level HTTP benchmarking for simple endpoints |
| **Locust** | Python-based user simulation and task behavior modeling |

Commonly paired observability tools:

- Metrics: Prometheus and Grafana or equivalent platforms.
- Distributed tracing: OpenTelemetry with backends like Jaeger or Tempo.
- Centralized logging: log aggregation searchable by trace ID/job ID.
- JVM: Java Flight Recorder (JFR), Java Mission Control, heap dumps, and thread dumps.
- Database: slow query logs, query plans, lock waits, and connection stats.

You do not need every tool at once. Start with existing metrics and traces, then pull in profilers or specialized diagnostics once you form a hypothesis.

## 11. Sample Load Script in k6

The following script sends GET requests to a product list endpoint, ramps virtual users, and asserts p95 and error-rate thresholds:

~~~javascript
import http from "k6/http";
import { check, sleep } from "k6";

export const options = {
  stages: [
    { duration: "2m", target: 50 },
    { duration: "5m", target: 50 },
    { duration: "2m", target: 150 },
    { duration: "5m", target: 150 },
    { duration: "2m", target: 0 }
  ],
  thresholds: {
    http_req_duration: ["p(95)<500"],
    http_req_failed: ["rate<0.01"]
  }
};

export default function () {
  const response = http.get("https://test.example.test/products?page=1");
  check(response, {
    "status is 200": (r) => r.status === 200
  });
  sleep(1);
}
~~~

This is a starter example for a read endpoint. Adjust host, paths, data, and thresholds for your test environment. For authenticated apps, add clean token/cookie acquisition; for MVC forms, handle CSRF tokens and redirects properly. Never use production accounts or sensitive production data in load-test environments.

Because this script uses VUs plus think time, actual throughput depends on response times. When targeting fixed request rates, use k6's arrival-rate executors with enough VUs so the generator does not become the bottleneck.

## 12. Isolating Generator Load from Application Load

Load generators themselves can bottleneck. If a generator exhausts CPU, bandwidth, or sockets, the application appears slower than its true capacity.

Monitor:

- Generator CPU and memory.
- Active VUs, dropped iterations, and achieved send rate.
- Network throughput, sockets, and file descriptor limits.
- Agent resources in distributed runs.
- Divergence between intended and actual request rates reaching the server.

If the generator saturates, scale out or distribute generators. Document generator specs in test reports for reproducibility, and synchronize clocks across machines to correlate metrics and traces cleanly.

## 13. Preparing Test Environments and Datasets

Results are meaningful only when environment and data are clearly specified. Principles:

- Use production-like JVM flags, instance counts, databases, caches, proxies, and network limits.
- Never run destructive load tests against production without explicit planning, caps, and operational sign-off.
- Seed realistically sized and distributed datasets; dozens of rows cannot represent tables with millions of records.
- Use test accounts and permissions mirroring real usage.
- Isolate test data to avoid impacting real users or external systems.
- Record app version, commit, config, machine sizes, and cache state.
- Warm up JVMs and caches when measuring steady state; run separate tests for cold starts.
- Capture baselines before making changes.

Never compare a warm-cache run against a cold-cache run without noting the difference. Similarly, do not compare across differing database specs or instance counts and attribute differences solely to code changes.

## 14. Hypothesis-Driven Bottleneck Investigation

Avoid changing multiple settings simultaneously, which obscures what actually caused the change. Follow a structured workflow:

1. **Frame the question:** e.g., p95 of GET /orders jumps from 300 ms to 1.2 s above 100 req/s.
2. **Establish a baseline:** run the script and record p50/p95/p99, throughput, error rate, and resource metrics.
3. **Narrow the layer:** inspect endpoints, traces, database, pools, threads, and external calls to locate slow spans.
4. **Form a hypothesis:** e.g., the endpoint suffers N+1 queries as order counts grow.
5. **Gather evidence:** count queries/request, inspect traces and query plans, and confirm queries scale with orders.
6. **Change one variable:** switch to projections or an appropriate fetch plan.
7. **Re-run the identical scenario:** keep load, data, and environment unchanged for comparison.
8. **Evaluate impact:** inspect latency, throughput, errors, CPU, DB metrics, and response correctness.
9. **Document results:** record hypothesis, evidence, change, and before/after measurements.

~~~mermaid
flowchart TD
    A[Set goals and SLOs] --> B[Design load scenario]
    B --> C[Run baseline]
    C --> D[Collect metrics and traces]
    D --> E{Signs of saturation?}
    E -->|No| F[Increase load in controlled steps]
    F --> D
    E -->|Yes| G[Isolate slow layer]
    G --> H[Form and test hypothesis]
    H --> I[Change one variable]
    I --> J[Re-run identical scenario]
    J --> K{Targets met without regression?}
    K -->|No| G
    K -->|Yes| L[Document and monitor]
~~~

## 15. Interpreting Before-and-After Results

Illustrative comparison:

| Metric | Before Optimization | After Optimization |
| --- | ---: | ---: |
| Throughput | 120 req/s | 180 req/s |
| p50 | 180 ms | 150 ms |
| p95 | 1,200 ms | 520 ms |
| p99 | 2,800 ms | 1,100 ms |
| Error rate | 2.5% | 0.4% |
| Average queries/request | 24 | 5 |

These numbers suggest the optimization cut query counts and improved tail latency. To draw solid conclusions, verify both runs used identical load, data, configuration, and cache states, and confirm CPU, database load, and functional correctness.

Never rely on a single metric. Higher throughput paired with rising errors can mean requests are failing fast under overload. Lower p95 with higher p99 can mean most requests sped up while a subset hit contention. Read metrics together per endpoint.

## 16. Avoiding Misleading Test Conclusions

| Mistake | Why It Misleads | How to Avoid |
| --- | --- | --- |
| Looking only at average latency | Hides slow tail requests | Track p50, p95, p99, and max |
| Testing only a single endpoint | Misses realistic business flows | Model workload mix from user behavior |
| Omitting think time | Produces unrealistic hammering load | Add pauses and realistic user sequences |
| Using tiny datasets | Query plans and caches behave unrealistically | Seed realistic volumes and distributions |
| Running only once | Results suffer noise and warm-up variance | Repeat runs and compare consistently |
| Changing multiple settings at once | Obscures which change helped | Change one variable per test |
| Checking only CPU | Misses I/O waits, locks, and pools | Combine metrics, traces, logs, and profiles |
| Ignoring business success | HTTP 2xx does not guarantee domain success | Assert response payloads and data state |
| Under-provisioning generators | Measures generator limits instead of the app | Monitor and scale generators |
| Premature optimization | Adds complexity without meaningful gains | Measure first, hypothesize, then verify |

## 17. Performance Testing by MVC Endpoint Type

Different endpoints exhibit distinct load profiles:

| Endpoint Type | Key Focus Areas |
| --- | --- |
| GET list | Pagination, indexes, projections, query count, and payload size |
| GET detail | Relationship fetching, N+1, and scoped caching |
| Search/filter | Query plans, composite indexes, sorting, and filter selectivity |
| POST form | Validation, CSRF, transactions, writes, and side effects |
| PUT/PATCH | Lock contention, optimistic locking, and concurrent updates |
| DELETE | Foreign-key constraints, cascades, and transactions |
| JSON API | Serialization, payload size, and schema mapping |
| Export/report | Job queues, worker throughput, file storage, and status polling |

For mutating endpoints, use resettable or cleanable datasets so prior runs do not pollute subsequent tests. For export endpoints, test job intake and worker execution separately; a fast 202 Accepted response does not prove background work finishes on schedule.

## 18. Reproducible Test Reports

A good report lets anyone understand test conditions and reproduce measurements. Record:

- Objectives and pass criteria.
- Application version, commit, and configuration.
- Environment topology, instance counts, and resource specs.
- Test dataset source and scale.
- Scenarios, action ratios, think times, and load models.
- Warm-up, ramp-up, steady-state, and ramp-down durations.
- Throughput, latency percentiles, error rates, and business success rates.
- Metrics across JVM, database, cache, queues, workers, and generators.
- Representative traces or query plans illustrating bottlenecks.
- Hypotheses, applied changes, and before/after comparisons.
- Measurement caveats and potential confounding factors.

Do not save only dashboard screenshots. Archive raw tool output, scenario scripts, configs, and timestamps for future comparison.

## 19. Load Testing Workflow for MVC Applications

When running a load test cycle, follow these steps:

1. Select critical business flows and define expected traffic.
2. Set SLOs for latency percentiles, throughput, error rates, and resource headroom.
3. Prepare test environment, realistic data, accounts, and permissions.
4. Author scripts simulating request sequences, think times, and traffic mix.
5. Smoke-test scripts at low load to ensure requests succeed and data mutates properly.
6. Execute warm-up, ramp-up, and steady-state phases while recording exact settings.
7. Monitor client, server, database, cache, queues, and external services.
8. Isolate slow layers using traces, profilers, thread dumps, or query plans.
9. Change one variable per hypothesis and re-run under identical conditions.
10. Document results, limits, and capacity decisions or next optimizations.

## Conclusion

Load testing measures MVC responsiveness under realistic conditions; metrics and tracing reveal whether requests spend time in Controllers, Models, databases, Views, or external services. A disciplined workflow starts with clear targets and workloads, tracks latency percentiles alongside throughput and errors, monitors resources across all tiers, and validates each hypothesis with repeatable runs. This keeps optimization grounded in evidence and verifiable through before-and-after measurements.
