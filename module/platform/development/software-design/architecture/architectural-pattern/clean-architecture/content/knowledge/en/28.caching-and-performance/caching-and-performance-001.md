# Measuring Latency and Cost at Boundaries Before Adding Optimizations

## 1. Optimization Starts with a Verifiable Measurement

A slow course-progress API does not necessarily mean the database is slow. User wait time can come from authentication, queues, a use case calling multiple ports, connection pool waits, SQL queries, external services, or response serialization. Adding a cache right away can mask symptoms, increase invalidation complexity, and produce stale data without addressing the actual bottleneck.

In Clean Architecture, **boundaries** are the right places to observe cost: the HTTP adapter, input port/use case, output port, persistence adapter, and external service client. These boundaries can be measured without introducing metrics, tracing, or profiling libraries into entities and business policies.

A sound workflow consists of:

1. Identify the operation and user experience that need improvement.
2. Set a measurable SLO or performance budget.
3. Measure a baseline under a representative workload.
4. Follow traces to locate the slow boundary and profile the suspected component.
5. Measure resource cost per successful operation.
6. Choose an optimization only after gathering evidence, then re-measure under the same conditions.

### Learning Objectives

After this lesson, learners can:

- Distinguish end-to-end latency from individual dependency duration.
- Use p50, p95, p99, throughput, and error rate instead of looking only at averages.
- Place instrumentation in an adapter/decorator without making the core depend on observability tools.
- Measure query counts, external calls, bytes, and resource consumption per operation.
- Design benchmarks with a baseline, stable data, and controlled load.
- Decide based on data whether to cache or optimize a different bottleneck.

## 2. What to Measure at Each Boundary?

For example, a `GET /api/courses/:courseId/progress` request passes through these components:

~~~mermaid
flowchart LR
  Client["Client"] --> HTTP["HTTP adapter"]
  HTTP --> UC["GetProgress use case"]
  UC --> Repo["ProgressReader port"]
  Repo --> SQL["SQL adapter"]
  SQL --> DB[("Database")]
  UC --> Billing["External service port"]
  Billing --> API["External API"]
~~~

Each boundary answers a different question:

| Boundary | Metrics to observe | Question |
| --- | --- | --- |
| HTTP ingress/egress | Total request duration, status, request/response bytes | How long does the user wait? Where do requests fail? |
| Use case | Duration, outcome, port call count | Is business orchestration calling too many dependencies? |
| Output port/adapter | Duration, call count, timeout, retry | Which dependency is taking up time? |
| Database | Query duration, rows, lock wait, pool wait, query count | Is SQL, locking, or connection shortage causing the slowdown? |
| External service | Duration, timeout, retry, response bytes | Is the network or provider the bottleneck? |
| Serialization | Duration and response size | Does converting objects to JSON cost significantly? |

**Do not add up percentiles from individual spans to infer an end-to-end percentile.** Request p95 and database p95 can belong to two different requests. Use traces to inspect spans of the same request; use histograms/percentiles to observe the distribution for each operation type.

## 3. Choose Metrics and Budgets Before Measuring

### 3.1. Latency Is More Than an Average

- **p50:** experience of the request at the middle of the distribution.
- **p95:** 95% of requests complete within this duration or faster; useful for observing tail latency.
- **p99:** shows the slowest group of requests, often affected by locks, retries, queues, or unstable dependencies.
- **Throughput:** number of requests or successful operations per second.
- **Error rate:** proportion of failed requests; lowering latency via early timeouts is not an improvement if errors increase.

Example illustrative budget for the progress-reading endpoint:

| Metric | Target for test |
| --- | ---: |
| p95 latency | under 300 ms |
| p99 latency | under 700 ms |
| Error rate | under 1% |
| Throughput | 100 requests/second under test load |
| SQL query count | at most 3 queries/request |

These are **hypothetical targets for illustration**, not universal thresholds for every system. Real SLOs must be based on user experience, load, dependencies, and product commitments.

### 3.2. Cost Is More Than Cloud Spend

Measure quantities that explain cost:

- CPU time and memory allocation/peak memory.
- Database query count, rows read/written, connection hold time, and lock wait.
- External service call count, retries, and timeouts.
- Request/response bytes, egress, and serialization/deserialization counts.
- Cache read/write counts, hits/misses, and cache size.
- Worker processing time per job and queue depth.

Normalizing per **successful operation** helps compare versions. For example:

```
DB queries per success = total queries / successful operations
CPU ms per success    = total CPU milliseconds / successful operations
Egress per success    = total response bytes / successful operations
```

If converting to monetary cost is needed, use actual infrastructure unit prices and the same measurement window; do not compare monthly bills between two versions with different traffic without normalizing.

## 4. Measuring at Adapters Using a Decorator

The core defines the port required by the use case. An adapter wrapping the real implementation can measure duration and forward the result. This keeps instrumentation in the outer layer and prevents the use case from importing a metrics SDK.

### 4.1. Application-Owned Port

~~~ts
// src/core/application/ports/progress-reader.ts
export type ProgressSummary = Readonly<{
  courseId: string;
  completedLessons: number;
  totalLessons: number;
}>;

export interface ProgressReader {
  findForLearner(
    courseId: string,
    learnerId: string,
  ): Promise<ProgressSummary | null>;
}
~~~

### 4.2. Timing Adapter

~~~ts
// src/adapters/observability/timed-progress-reader.ts
import { performance } from "node:perf_hooks";
import type {
  ProgressReader,
  ProgressSummary,
} from "../../core/application/ports/progress-reader";

type Outcome = "found" | "not_found" | "error";

export interface MetricsRecorder {
  observe(
    name: string,
    value: number,
    labels: Readonly<Record<string, string>>,
  ): void;
}

export class TimedProgressReader implements ProgressReader {
  constructor(
    private readonly inner: ProgressReader,
    private readonly metrics: MetricsRecorder,
  ) {}

  async findForLearner(
    courseId: string,
    learnerId: string,
  ): Promise<ProgressSummary | null> {
    const startedAt = performance.now();
    let outcome: Outcome = "error";

    try {
      const result = await this.inner.findForLearner(courseId, learnerId);
      outcome = result ? "found" : "not_found";
      return result;
    } finally {
      const elapsedSeconds = (performance.now() - startedAt) / 1000;
      this.metrics.observe(
        "progress_reader_duration_seconds",
        elapsedSeconds,
        { adapter: "sql", outcome },
      );
    }
  }
}
~~~

The decorator uses the monotonic clock `performance.now()` to measure elapsed time; do not use a wall clock such as `Date.now()` for durations because system time can be adjusted. `finally` records the metric even when the call fails, while the exception is still propagated to the caller.

Labels in this example contain only values from a finite set. Do not add `courseId`, `learnerId`, email, or request ID to metric labels: high cardinality consumes memory in the metrics backend and can expose data. Use controlled traces/logs to investigate a specific request.

### 4.3. Wiring the Decorator in the Composition Root

~~~ts
const sqlReader = new SqlProgressReader(database);
const timedReader = new TimedProgressReader(sqlReader, metrics);
const getProgress = new GetProgress(timedReader);
~~~

The use case accepts only `ProgressReader`. In unit tests, a fake can be passed directly; in production, the composition root decides whether to wrap the adapter with metrics, tracing, or caching decorators.

## 5. Testing Instrumentation

Tests must prove that the decorator does not alter the result, records a non-negative duration, and still propagates the original exception:

~~~ts
import { describe, expect, it, vi } from "vitest";
import { TimedProgressReader } from
  "../src/adapters/observability/timed-progress-reader";

describe("TimedProgressReader", () => {
  it("records duration and preserves adapter result", async () => {
    const progress = {
      courseId: "CLEAN-101",
      completedLessons: 7,
      totalLessons: 8,
    };
    const metrics = { observe: vi.fn() };
    const inner = {
      async findForLearner() {
        return progress;
      },
    };
    const reader = new TimedProgressReader(inner, metrics);

    await expect(reader.findForLearner("CLEAN-101", "learner-7"))
      .resolves.toEqual(progress);

    expect(metrics.observe).toHaveBeenCalledWith(
      "progress_reader_duration_seconds",
      expect.any(Number),
      { adapter: "sql", outcome: "found" },
    );
    const duration = metrics.observe.mock.calls[0][1] as number;
    expect(duration).toBeGreaterThanOrEqual(0);
  });

  it("records error outcome and propagates original exception", async () => {
    const failure = new Error("database unavailable");
    const metrics = { observe: vi.fn() };
    const inner = {
      async findForLearner() {
        throw failure;
      },
    };
    const reader = new TimedProgressReader(inner, metrics);

    await expect(reader.findForLearner("CLEAN-101", "learner-7"))
      .rejects.toBe(failure);

    expect(metrics.observe).toHaveBeenCalledWith(
      "progress_reader_duration_seconds",
      expect.any(Number),
      { adapter: "sql", outcome: "error" },
    );
  });
});
~~~

This is a unit test for the decorator; it does not prove that SQL is fast or that the metrics backend works. Integration tests are needed to verify that the composition root wires the decorator properly and telemetry is exported/collected in the test environment.

## 6. Trace to Find the Bottleneck, Profile to Find the Cause

Metrics show trends and distributions; traces show which dependencies a request traverses; profilers show which functions or code paths consume CPU/memory.

Example of a trace:

| Span | Duration |
| --- | ---: |
| HTTP request | 420 ms |
| Authentication | 8 ms |
| GetProgress use case | 405 ms |
| SQL: load progress | 24 ms |
| SQL: load lesson list | 31 ms |
| External entitlement API | 325 ms |

In this example, SQL is not the primary bottleneck; the entitlement API call accounts for most of the time. Caching all of progress might hide changed entitlement data or increase invalidation complexity. Investigate that dependency instead: reduce call count, set appropriate timeouts, use a bulk API, or adjust the business flow. Any change must preserve semantics and authorization.

When reading traces:

- Compare span duration against parent duration; parallel spans do not add linearly.
- Look for queue wait, connection pool wait, and retries, not only query execution time.
- Check for repeated calls to the same dependency within a single use case.
- Compare slow traces against normal traces to spot differences.
- Do not record sensitive payloads in span attributes.

Use a profiler only after narrowing down the scope. CPU profiles help for CPU-bound work; heap/allocation profiles help when memory grows; flame graphs highlight which functions take the most time. Do not generalize from a single profile if the workload is not representative.

## 7. Creating a Comparable Baseline

For measurements to be meaningful, fix the key conditions:

1. Use the same data version, dataset size, and cache state.
2. Record machine specifications, instance count, database tier, and dependency versions.
3. Run warm-up if the target is steady state to remove startup/JIT effects.
4. Measure both cold path and warm path if users experience both.
5. Ramp load in a controlled manner; record concurrency, throughput, and duration.
6. Run repeatedly, compare distributions, and note variance across runs.
7. Count successful requests, errors, timeouts, and retries to avoid appearing "faster" via early rejections.

Do not benchmark a single request and draw conclusions. Likewise, do not compare a run with a warm cache against one with a cold cache.

### 7.1. Example Load Test with k6

~~~js
// performance/progress-load.js
import http from "k6/http";
import { check } from "k6";

export const options = {
  vus: 20,
  duration: "2m",
  thresholds: {
    http_req_failed: ["rate<0.01"],
    http_req_duration: ["p(95)<300"],
  },
};

export default function () {
  const response = http.get(
    __ENV.BASE_URL + "/api/courses/CLEAN-101/progress",
    {
      headers: {
        Authorization: "Bearer " + __ENV.ACCESS_TOKEN,
      },
    },
  );

  check(response, {
    "progress endpoint returns 200": (res) => res.status === 200,
  });
}
~~~

Run in staging or a controlled load-test environment with appropriate test data and tokens. Supply `BASE_URL` and `ACCESS_TOKEN` via environment variables; do not commit tokens. The example uses a fixed load of 20 virtual users for two minutes and a 300 ms p95 threshold for illustration, which should be adjusted to your SLO and environment capacity. Monitor the database, CPU, memory, pools, and dependencies concurrently; k6 results alone do not pinpoint the root cause.

## 8. Measuring Cost per Successful Operation

Low latency does not automatically mean low cost. For instance, an endpoint may respond quickly by issuing many parallel queries that place heavy load on the database; a cache may have a high hit rate while holding a large dataset that causes memory pressure.

Build a cost budget table before and after optimization:

| Quantity | Baseline | After change | Meaning |
| --- | ---: | ---: | --- |
| SQL queries/success | 8 | 3 | Number of database round-trips |
| External calls/success | 2 | 1 | Provider cost and latency |
| Response bytes | 42 KB | 18 KB | Serialization and network egress |
| CPU ms/success | 12 | 9 | Application-side processing |
| p95 latency | 420 ms | 260 ms | Tail latency experience |

Numbers in the table are illustrative examples. In real measurements, record the time window, load, successful request count, and configuration. Never take numbers from two different environments to conclude that a change saved cost.

If a request fails before calling the database, queries per request can drop artificially. Therefore, report per successful request and by outcome; track error rate alongside latency.

## 9. When Do Metrics Support Adding a Cache?

Caching is an option when measurements show that:

- The same data is read repeatedly.
- Computation/query or dependency read cost is significant.
- The data can tolerate a defined level of staleness/freshness.
- An invalidation or TTL mechanism fits the business rules.
- Cache hits are high enough to offset lookup, serialization, memory, and operational overhead.

Before implementing, answer:

| Question | Decision required |
| --- | --- |
| What to cache? | Projection/read model or use case result; avoid caching objects with mutable state |
| What goes into the key? | Resource ID and every dimension affecting the result such as tenant, locale, permission, or version |
| How stale can it be? | TTL/freshness budget accepted by the business |
| When to invalidate? | After commit, via events, versioning, or TTL; handle delayed events |
| Cache miss/stampede? | Concurrency limit, request coalescing, or stale-while-revalidate if appropriate |
| How to measure success? | Hit/miss, hit/miss latency, origin load, stale rate, and memory |

Do not cache authorized results solely by resource ID if permissions or tenants can differ. The cache key must include tenant/security scope, or cache raw non-personalized data and check permissions on every request. The cache must never become the source of authorization decisions.

If traces show the bottleneck is an external call, CPU serialization, or lock contention, caching the database may not help. Choose optimizations aligned with the measured bottleneck.

## 10. Common Performance Measurement Mistakes

| Mistake | Why conclusions are wrong | Fix |
| --- | --- | --- |
| Looking only at average latency | Hides tail latency and slow request groups | Track p50/p95/p99 together with error rate |
| Measuring a single request | Does not represent load, cache, or concurrency | Run repeated benchmarks with realistic workloads |
| Adding span p95s | Percentiles do not add linearly | Use single-request traces and per-boundary histograms |
| Putting user/resource IDs in metric labels | High cardinality, privacy risk | Use finite labels; use controlled traces/logs |
| Benchmarking different cache states | Unfair comparison | Define cold/warm explicitly and run under identical conditions |
| Measuring only latency, ignoring query count/bytes | Faster responses may consume more resources | Normalize cost per success |
| Adding cache before finding the bottleneck | Increases stale data and invalidation without improvement | Baseline → trace/profile → pick change |
| Ignoring error rate | Early timeouts can look like lower latency | Track success, failure, retry, and latency |

## 11. Controlled Optimization Process

1. Select a user journey or endpoint with a confirmed problem.
2. Define the SLO and cost budget.
3. Add metrics/traces at the relevant HTTP, use case, and port/adapter boundaries.
4. Capture a baseline with recorded load, data, and cache state.
5. Use traces/profiles to identify the specific bottleneck.
6. Pick one change with a clear hypothesis; do not change multiple things at once.
7. Re-run the benchmark under identical conditions.
8. Compare p95/p99, throughput, error rate, and cost per success.
9. Keep the change only if it improves the target without breaking correctness, freshness, or isolation.

### Review Checklist

- Are SLO and baseline established before optimizing?
- Are both end-to-end latency and dependency spans measured?
- Are percentiles, throughput, and error rate included?
- Are query/call counts, bytes, and resources measured per success?
- Is instrumentation located in adapters/decorators rather than making the core depend on SDKs?
- Do labels have finite cardinality and exclude sensitive data?
- Are workload, dataset, warm-up, and cache state reproducible?
- Was the bottleneck identified via traces/profiles?
- Does the cache have freshness, invalidation, tenant/security scope, and hit/miss metrics?
- Was the benchmark re-run under comparable conditions after the change?

## 12. Practice Exercises

**Scenario A — API p95 is 500 ms:** Traces show the database takes 35 ms and an external API takes 390 ms. What will you measure next before proposing a cache?

**Scenario B — Cache lowers p95, but CPU and memory increase:** Which metrics help determine whether the change is truly worth keeping?

**Scenario C — Good p50, but very high p99:** Name three possible causes and the spans/metrics to inspect.

**Hints:** (A) check call count, timeouts/retries, pools/queues, and bulk/parallel capabilities of the external API; (B) hit/miss, CPU-ms/success, memory, eviction, origin load, and cost per success; (C) connection pool wait, lock contention, retries/GC, or queue wait, inspecting traces of slow requests.

## 13. Conclusion

Measuring performance at boundaries pinpoints whether slow requests occur at HTTP, use case, database, or external services without bringing observability into business policies. Use latency percentiles, traces, throughput, error rate, and resource cost per successful operation; benchmark under reproducible conditions.

**Only add a cache or optimization mechanism after metrics identify the bottleneck and expected gain.** After making the change, re-measure the same workload and verify correctness, freshness, tenant isolation, and operational cost. That turns performance optimization into an evidence-based engineering decision rather than guesswork.
