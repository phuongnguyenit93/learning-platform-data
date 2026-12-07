# Measuring Overhead Under Realistic Load and Comparing Instrumentation On vs. Off

Micrometer instrumentation typically carries low overhead per recording, yet total cost depends on operation frequency, meter count, tag count, histograms, handlers, exporters, and concurrent load. A simple `Timer` can look practically free under low traffic while becoming noticeable when invoked hundreds of thousands of times per second or when every recording updates many series.

To learn the actual cost, run the same production-representative workload with instrumentation enabled and disabled while holding the environment and load conditions constant. Compare latency, throughput, CPU, allocations, GC, and error rates. Application-level measurements evaluate overall system impact; microbenchmarks like JMH should only supplement them to isolate the cost of an individual operation.

## 1. Components That Make Up Instrumentation Cost

Cost does not live solely inside `counter.increment()`. An observability pipeline can involve multiple stages:

~~~text
Request / business operation
          |
          v
Create Observation / start Timer
          |
          v
Build or read context and key-values
          |
          v
ObservationHandler callbacks
          |
          +------> Timer / Counter / Gauge update
          |
          +------> Histogram buckets / exemplars
          |
          +------> Tracing span / event
          |
          v
Registry bookkeeping and filters
          |
          v
Scrape endpoint or scheduled exporter
          |
          v
Network, collector and backend ingestion
~~~

Common cost components:

| Component | Potential Cost |
|---|---|
| Creating `Observation` | Allocating context, objects, scopes, and callbacks |
| Creating or looking up meters | Lookup, tag matching, registry bookkeeping |
| Recording `Counter`/`Timer` | Atomic updates, timing measurements, internal synchronization |
| Tag values | String allocation, normalization, identity lookup |
| Histogram/SLO | Updating multiple buckets and increasing series count |
| Tracing handler | Creating spans, attributes, events, and sampling |
| Exporter | Batching, serialization, compression, network, and retries |
| Scrape endpoint | Reading registry, serializing payload, serving HTTP |
| Backend | Ingestion, indexing, storage, and querying |

Distinguish costs on the request path from background costs. For instance, `Timer.record()` directly impacts the request-handling thread; a periodic exporter can consume CPU and network on a separate thread. Looking solely at request latency can miss background costs of the metrics pipeline.

## 2. Define Measurement Questions Before Running Benchmarks

A useful experiment must answer a specific question. For example:

- How much latency does creating an `Observation` and opening a scope add?
- How much CPU does `DefaultMeterObservationHandler` spend recording `Timer`/`Counter`?
- How much do histograms increase allocations and series counts?
- Does adding a tracing handler with sampling reduce throughput?
- How much CPU, memory, and network do the exporter and scrape endpoint consume?
- Under the same latency SLO, how many requests per second can the system still handle?

Do not bundle every change into a single comparison. If you enable `Observation`, histograms, tracing, and exporters simultaneously, you only observe the aggregate delta without knowing which component caused the change.

## 3. Designing Comparison Configurations

Prepare a baseline and incremental instrumentation levels:

| Variant | Contents | Isolated Cost |
|---|---|---|
| A — baseline | No `Observation` creation or meter calls on the tested path | Business processing cost |
| B — `Observation` only | Create `Observation` with a no-op handler that records no meters | Context, lifecycle, and scope |
| C — metrics | `Observation` + `DefaultMeterObservationHandler` + `Timer`/`Counter` | Meter recording cost |
| D — histogram | Same as C, plus histograms/SLOs | Bucket and series cost |
| E — tracing | Same as C or D, plus tracing handler and sampling | Span and context propagation cost |
| F — full pipeline | Registry, exporter/scrape, and production-like config | Overall operational cost |

These tiers help pinpoint where cost increases. Not every application needs all six variants; pick the layers actually deployed.

To ensure Variant B genuinely exercises the lifecycle, register a handler that supports the context without recording meters. If the registry has no handlers and the Micrometer version optimizes `Observation` to a no-op, that variant might fail to measure lifecycle cost:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;

ObservationHandler<Observation.Context> lifecycleOnly =
    new ObservationHandler<>() {
        @Override
        public boolean supportsContext(Observation.Context context) {
            return true;
        }
    };

registry.observationConfig().observationHandler(lifecycleOnly);
~~~

When comparing A and C, change only the instrumentation within scope. Keep business logic, databases, caches, thread pools, JVM flags, resource limits, and traffic mix identical. If the system uses Spring Boot auto-instrumentation, explicitly document whether it remains enabled or was disabled in both variants.

## 4. Toggling the Right Instrumentation Scope

A configuration flag can toggle manual instrumentation on and off:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.stereotype.Component;

import java.util.function.Supplier;

@ConfigurationProperties(prefix = "app.observation")
record ObservationProperties(boolean checkoutEnabled) {}

@Component
public class CheckoutObservation {
    private final ObservationRegistry registry;
    private final boolean enabled;

    public CheckoutObservation(
            ObservationRegistry registry,
            ObservationProperties properties) {
        this.registry = registry;
        this.enabled = properties.checkoutEnabled();
    }

    public <T> T observe(Supplier<T> work) {
        if (!enabled) {
            return work.get();
        }

        return Observation.createNotStarted(
                "checkout.submit",
                registry
            )
            .lowCardinalityKeyValue("operation", "submit")
            .observe(work);
    }
}
~~~

Register configuration properties using `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties(ObservationProperties.class)`. Variant configuration:

~~~properties
# Instrumentation enabled
app.observation.checkout-enabled=true

# Baseline for the checkout wrapper alone
app.observation.checkout-enabled=false
~~~

This flag only disables `Observation`s created through the wrapper above. It does not automatically disable Spring MVC observations, datasource instrumentation, direct `Counter`/`Timer` calls, or other exporters. To measure the entire pipeline, explicitly inventory which components remain active in each variant.

Never change business behavior when turning measurements off. Both branches must invoke the exact same `work` function, transactions, and downstream operations. Avoid separate builds when a single binary toggled via configuration suffices.

## 5. Selecting a Production-Representative Workload

Test traffic should reflect how the application is actually used:

- Request mix across endpoints or use cases.
- Payload sizes and data distributions.
- Cache hit/miss ratios.
- Number of database and downstream service calls.
- Rates of success, validation failures, and technical errors.
- Concurrency level and inter-arrival distribution.
- Background tasks, batches, and scheduled jobs.
- Tag set sizes and registered meter counts.

Benchmarking a single lightweight endpoint with a warm cache does not represent a workflow involving multiple queries, events, and histograms. If the database dominates almost all request time, instrumentation overhead may be obscured; that remains valid for production impact, yet does not isolate meter-specific cost.

Use prepared, repeatable datasets. Avoid runs with differing datasets, cache states, or downstream latencies.

## 6. Choosing a Load Model: Arrival Rate vs. Concurrency

Two common load models answer different questions:

| Model | How Load Is Generated | Best For |
|---|---|---|
| Open workload / fixed arrival rate | Sends target requests per second regardless of current latency | Comparing latency under equal offered load |
| Closed workload / fixed virtual users | Each virtual user waits for a response before sending the next request | Simulating a fixed-concurrency client pool |

With a fixed arrival rate, if the system slows down, requests queue or the generator warns of insufficient VUs to sustain the rate. This is a critical signal when evaluating capacity.

With fixed virtual users, rising latency automatically reduces request rate. Looking solely at throughput can make the slower variant appear to carry lighter load. Understand your load model and track both offered rate and completed rate.

When comparing instrumentation, start at a steady load below saturation, then step load upward to locate the point where latency or error rates breach SLOs.

## 7. Warm-Up, Steady State, and Repeatable Trials

The JVM needs time to load classes, JIT-compile code, initialize connection pools, and warm caches. Measuring immediately after process startup reflects startup overhead rather than steady-state cost.

A test run should include these phases:

1. **Startup:** wait for application readiness, health checks, and downstream connections.
2. **Warm-up:** drive representative load without recording primary measurements yet.
3. **Steady-state measurement:** hold offered load steady for a sufficiently long window.
4. **Cool-down:** stop load and inspect trailing GC, queues, exporters, or background tasks.
5. **Repetition:** run each variant multiple times to capture variance.

Do not pick warm-up duration using an arbitrary constant alone. Observe throughput, latency, CPU, and JIT/GC until metrics stabilize. Every run must share identical warm-up and measurement durations.

When possible, alternate variant order across iterations—such as A-B-B-A or controlled randomization. This reduces bias from CPU thermal throttling, noisy neighbors, cache states, and shifting background loads.

## 8. Keeping the Test Environment Identical

To keep results comparable, record and hold constant:

- JDK vendor/version and JVM flags.
- CPU model, allocated core count, and container CPU quotas.
- Memory limits, heap size, and GC algorithm.
- Replica counts, thread pools, connection pools, and autoscaling policies.
- Database version, dataset, cache state, and downstream dependencies.
- Network path, TLS, and proxies.
- Prometheus scrape interval, OTLP export step, and tracing sampling.
- Application version, feature flags, and traffic mix.

Do not run the load generator on the same CPU quota as the application if both compete for resources. Monitor the load generator to confirm it can sustain the offered rate without becoming the bottleneck.

On Kubernetes, record CPU and memory requests/limits, node placement, throttling, and restarts. Two pods scheduled onto nodes with different contention can skew results even under identical application configs.

## 9. Metrics to Collect

Do not inspect only average latency. Collect at minimum:

| Group | Metrics |
|---|---|
| Client/load generator | Offered RPS, completed RPS, p50/p95/p99 latency, timeouts, and error rate |
| Application | CPU, memory, thread count, queue depth, active requests |
| JVM | Allocation rate, heap occupancy, GC count/time/pauses, safepoints |
| Metrics pipeline | Meter/series count, scrape duration, payload size, export failures |
| Infrastructure | CPU throttling, network bytes, disk/collector ingestion if applicable |

Use the load generator to measure latency from the client perspective. Micrometer `Timer`s are helpful for internal operations, yet omit full network, queueing, and client-side wait times.

Using a `Timer` produced by the very instrumentation under test to prove its own overhead can distort the measurement. You need an independent signal source such as the load generator, process CPU metrics, or JFR enabled identically across all variants.

## 10. Calculating Overhead and Normalizing Results

Given identical offered load and workload:

- Baseline p95 is 40 ms.
- Instrumented p95 is 42 ms.

The absolute increase is 2 ms. Percentage increase:

\[
\text{latency overhead (\%)} =
\frac{p95_{\text{on}} - p95_{\text{off}}}
     {p95_{\text{off}}} \times 100
\]

In this example, the increase is 5%. This only illustrates the calculation, not a default overhead for Micrometer.

You can normalize CPU by completed requests:

\[
\text{CPU seconds/request} =
\frac{\text{process CPU seconds}}
     {\text{completed requests}}
\]

This metric is more informative than raw CPU percentage alone when two runs differ in throughput. Allocations can be normalized similarly:

\[
\text{allocated bytes/request} =
\frac{\text{allocated bytes}}
     {\text{completed requests}}
\]

When reporting, include both absolute values and percentage changes. Percentages can mislead when baselines are tiny; absolute figures show actual SLO impact.

When testing near saturation, compare sustainable throughput at the same p95/p99 and error rate bounds. Never draw conclusions from peak RPS if one variant already breached latency SLOs or spiked timeouts.

## 11. Fixed-Arrival-Rate Load Test Example

You can use k6 to generate a steady request rate. The example below illustrates configuration; adjust values to match your system's capacity:

~~~javascript
import http from 'k6/http';
import { check } from 'k6';

export const options = {
  scenarios: {
    steady_load: {
      executor: 'constant-arrival-rate',
      rate: 200,
      timeUnit: '1s',
      duration: '10m',
      preAllocatedVUs: 50,
      maxVUs: 200
    }
  }
};

export default function () {
  const response = http.get(__ENV.BASE_URL + '/orders');
  check(response, {
    'response is successful': (r) => r.status >= 200 && r.status < 300
  });
}
~~~

Run the same script for every variant. Change only the instrumentation config; keep target workload, test data, duration, and load generator unchanged. Record dropped iterations or insufficient-VU warnings because they indicate the generator failed to hold the offered rate.

If endpoints serve multiple request types, use a scenario mix matching production proportions rather than hitting a single route. For workflows requiring login or writes, prepare data and reset state between runs so results stay repeatable.

## 12. Tracking CPU, Allocations, and GC

Instrumentation can increase allocations via `Observation` contexts, key-values, scopes, spans, or tag strings. High allocation rates can trigger more frequent GC cycles and push p99 upward even when average CPU barely moves.

Use Java Flight Recorder (JFR) or an appropriate profiler to examine:

- Hot methods related to `Observation`, registries, and meter recording.
- Object allocations by class and call stack.
- Lock contention or thread parking.
- GC pauses, allocation pressure, and heap occupancy.
- CPU time inside exporters, serializers, or tracing SDKs.

Run the profiler with identical configuration across both baseline and instrumented runs, or perform a separate profiling pass once a delta is found. Profilers carry overhead of their own; never enable one on only a single variant and compare directly.

If running inside containers, watch CPU throttling. A variant performing slightly more work can hit quota throttling and suffer severe tail latency. This is a real operational effect worth capturing rather than overlooking by testing only on an uncapped developer laptop.

## 13. Using JMH to Isolate Single-Operation Cost

Load tests measure system-level impact. When you need the isolated cost of `Timer.record()` or creating an `Observation`, use JMH to microbenchmark a small snippet inside the JVM.

Example comparing an operation with and without `Timer` recording:

~~~java
import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.infra.Blackhole;

@State(Scope.Thread)
public class TimerRecordingBenchmark {
    private Timer timer;

    @Setup(Level.Trial)
    public void setup() {
        SimpleMeterRegistry registry = new SimpleMeterRegistry();
        timer = registry.timer("benchmark.operation");
    }

    private long work() {
        return 42L * 17L;
    }

    @Benchmark
    public void baseline(Blackhole blackhole) {
        blackhole.consume(work());
    }

    @Benchmark
    public void withTimer(Blackhole blackhole) {
        timer.record(() -> blackhole.consume(work()));
    }
}
~~~

JMH handles warm-up, measurement iterations, and forks according to benchmark annotations. Results show the relative cost of an operation in isolation, not a direct prediction of production HTTP request latency.

When benchmarking `Observation`, create separate variants: no `Observation`, `Observation` with a registry lacking meter handlers, and `Observation` with `DefaultMeterObservationHandler`. That distinguishes context/lifecycle creation cost from meter recording cost.

Do not write manual loops calling `System.nanoTime()` in place of JMH. Naive measurements are easily distorted by JIT optimizations, dead-code elimination, timer resolution, and scheduling.

## 14. Separating Layers to Locate Overhead Sources

An experimental matrix helps isolate expensive components:

| Test | Observation | Meter Handler | Histogram | Tracing | Export/Scrape |
|---|---:|---:|---:|---:|---:|
| Baseline | Off | Off | Off | Off | Off |
| Lifecycle | On | Off | Off | Off | Off |
| Basic metrics | On | On | Off | Off | Off or fixed |
| Histogram | On | On | On | Off | Off or fixed |
| Tracing | On | On | Per config | On | Per config |
| Full pipeline | On | On | Production-like | Production-like | On |

Keep the same registry backend across compared variants. Switching from `SimpleMeterRegistry` to a Prometheus registry at the same time as enabling histograms changes two variables at once. When evaluating a specific backend, isolate it in its own experiment.

For Prometheus pull, meter writes happen on requests while payload serialization occurs during scrapes. Run concurrent scrapes to measure export impact on CPU and latency. For push registries, keep export step, batch size, and collector settings identical across runs.

Tracing sampling is an independent variable. Compare tracing off, low sampling, and high sampling if you need span costs. Trace sampling does not replace metrics and should not be used to reduce business `Counter`/`Timer` frequencies.

## 15. Checking Meter Registration and Reuse

Meters should be registered once and reused. Looking up meters in the registry or creating builders with tags on every request adds unnecessary lookups and allocations.

~~~java
@Component
public class OrderMetrics {
    private final Counter created;

    public OrderMetrics(MeterRegistry registry) {
        this.created = Counter.builder("orders.created")
            .description("Number of orders created")
            .register(registry);
    }

    public void recordCreated() {
        created.increment();
    }
}
~~~

Avoid creating tag values from per-request varying data:

~~~java
// Avoid: each order ID can create a new meter identity.
registry.counter("orders.created", "order.id", orderId).increment();
~~~

The cost of high cardinality goes beyond in-app lookups. It also inflates series counts, memory, network payloads, indexes, and backend storage. In benchmarks, keep the same tag set and series count across variants, then run a separate experiment to evaluate cardinality impact.

## 16. Evaluating Histograms and Percentiles

Histograms can raise recording cost because each observation updates distribution structures and potentially multiple buckets. Bucket count and tag combinations determine exported series counts.

Compare at least:

- `Timer` with histograms disabled.
- `Timer` with percentile histograms using default buckets.
- `Timer` with targeted SLO boundaries.
- Tag configurations representative of production.

Do not compare histogram vs. non-histogram runs if traffic or meter counts differ. Record series counts and payload sizes to explain backend ingestion increases.

Client-side percentiles may require in-process buffers and statistics. Histogram buckets are usually more helpful when distributions must be aggregated across instances. Choose according to backend support and operational questions—never enable every percentile just to put more numbers on a dashboard.

## 17. Results Recording Template

Record actual measurements after each run. Avoid relying on a single run if the environment shows noticeable variance.

| Metric | A — baseline | C — metrics | D — histogram | F — full pipeline |
|---|---:|---:|---:|---:|
| Offered RPS | | | | |
| Completed RPS | | | | |
| p50 latency (ms) | | | | |
| p95 latency (ms) | | | | |
| p99 latency (ms) | | | | |
| Error rate (%) | | | | |
| CPU seconds/request | | | | |
| Allocated bytes/request | | | | |
| GC pause time (%) | | | | |
| Active time series | | | | |
| Scrape/export duration | | | | |
| Payload size (bytes) | | | | |

Include test configuration alongside results: commit/build, JDK, CPU/memory limits, replica count, load model, request mix, warm-up duration, measurement duration, scrape interval, export step, and tracing sampling rate.

Report the median across multiple runs along with dispersion—such as min/max or percentiles of per-run results. If two variants differ by less than natural environmental noise, there is insufficient evidence to claim a regression.

## 18. Interpreting Results and Making Decisions

Ways to read measurement patterns:

- p95 rises while CPU/request stays flat: check allocations, lock contention, queueing, and GC.
- CPU/request rises alongside allocations/request: inspect context creation, tag building, histograms, or span creation.
- Request latency is stable while background CPU climbs: check exporters, scrape serialization, batching, and retries.
- Throughput drops under fixed offered rate: check CPU saturation, thread pools, queue depth, and downstream capacity.
- Only p99 degrades: investigate GC pauses, scheduling, contention, and scrape/export overlap.
- Series count surges when enabling histograms: inspect bucket counts, tag combinations, and instance counts.

Do not conclude that Micrometer is too expensive from a single variant mixing histograms, tracing, and high-cardinality tags. First identify which layer drives the cost and whether that configuration is genuinely needed.

Base decisions on SLO impact and resource budgets. If overhead is smaller than measurement noise and preserves capacity, keep the instrumentation that provides operational value. If cost exceeds budget, optimize tags, remove unnecessary histograms, tune tracing sampling, cache meter references, or decouple exporters; then re-run the exact same workload to confirm.

## 19. Common Pitfalls

- **Measuring right after JVM startup:** results are skewed by JIT compilation, class loading, and cold caches.
- **Comparing two different workloads:** differences cannot be attributed to instrumentation.
- **Looking only at average latency:** tail latency and error rates can still degrade.
- **Using fixed VUs while ignoring offered rate:** the slower variant naturally receives fewer requests.
- **Running the load generator on shared CPU with the app:** both compete for resources.
- **Disabling a wrapper while forgetting auto-instrumentation:** baseline still carries other metrics.
- **Enabling a profiler on only one variant:** profiler overhead skews the comparison.
- **Running only a single trial:** results may reflect environmental noise.
- **Enabling histograms and tracing simultaneously without layering:** impossible to tell which component caused overhead.
- **Using JMH to directly predict production throughput:** microbenchmarks omit networks, DBs, and queueing.
- **Ignoring scrape/export costs:** focusing solely on the request path misses background pipeline costs.
- **Omitting series counts:** overlooks cardinality and storage impacts.

## 20. Benchmark Checklist

- [ ] Clearly write down the question and instrumentation scope under evaluation.
- [ ] Include a baseline performing no measurements on the tested code path.
- [ ] Isolate `Observation` lifecycle, meter handlers, histograms, tracing, and exporters.
- [ ] Hold binary, JVM, resource limits, and downstream dependencies constant.
- [ ] Use production-representative datasets and request mixes.
- [ ] Choose an open or closed load model and explicitly record offered rate.
- [ ] Warm up until the system reaches relative stability.
- [ ] Measure steady state long enough and repeat multiple times.
- [ ] Track p50/p95/p99, throughput, and error rates.
- [ ] Normalize CPU and allocations per completed request.
- [ ] Monitor GC, queues, throttling, series counts, and payload sizes.
- [ ] Use JMH only to isolate small operations.
- [ ] Keep profiler settings identical across variants or run a separate profiling pass.
- [ ] Record configurations and results for reproducibility.
- [ ] Optimize only after pinpointing the source of overhead.

Evaluating Micrometer overhead requires combining realistic load tests with isolated experiments. Load tests reveal system-wide impact on latency, throughput, and resources; JMH clarifies per-operation JVM cost. By toggling layers methodically while holding workloads and environments steady, you can identify exactly which instrumentation consumes budget and optimize without sacrificing essential operational signals.
