# Load Testing, Detecting Blocking Calls, and Comparing Execution Models

This exercise builds a small experiment on Spring WebFlux to compare three ways of performing the same task taking about 100 ms: calling a blocking API directly on the thread subscribing to the pipeline, isolating the blocking API on a scheduler meant for blocking work, and using a non-blocking reactive operation to simulate I/O wait time.

Afterward, you will use BlockHound to detect blocking calls on non-blocking schedulers and k6 to generate load at a fixed arrival rate. You will observe execution threads, throughput, latency percentiles, errors, and dropped iterations, then explain why the three approaches behave differently.

The goal is not to chase an absolute benchmark number. You need to establish a repeatable measurement procedure, keep the workload identical across variants, and draw conclusions grounded in observed metrics.

## 1. Objectives and Deliverables

After completion, you must:

- Create three endpoints with the same nominal processing duration.
- Observe which thread executes the work in each endpoint.
- Write a BlockHound test proving that blocking calls are detected on a non-blocking scheduler.
- Run the exact same k6 workload against all three endpoints.
- Record throughput, p50, p95, p99, error rate, and `dropped_iterations`.
- Explain the differences between direct blocking, isolated blocking, and non-blocking reactive I/O.
- Propose concurrency limits and protection mechanisms when load exceeds capacity.

**Deliverables to save in your lab report:** source code of the three endpoints, the BlockHound test, the k6 script, the metrics table from the three runs, and commentary based on real measurements. Do not fill in assumed numbers or use results from someone else's machine as your own.

## 2. Environment Setup

Use a Spring Boot application with WebFlux and Project Reactor. Required components:

| Component | Purpose |
|---|---|
| Java 17 or later | Run the application and tests |
| `spring-boot-starter-webflux` | Reactive HTTP server |
| `reactor-test` | `StepVerifier` |
| BlockHound | Detect selected blocking calls on non-blocking threads |
| k6 | Generate HTTP load with a defined arrival rate |
| Metrics/logging tools | Observe latency, threads, CPU, and memory |

Ensure the application runs on WebFlux/Reactor Netty. If the project includes both Spring MVC and WebFlux, verify which server actually runs at runtime; having the WebFlux dependency alone does not guarantee reactive execution if the framework selects MVC.

In this lab, a stub method uses `Thread.sleep(100)` to represent a legacy SDK or synchronous library waiting on I/O. This intentionally creates a blocking scenario for observation. Never use `Thread.sleep` to simulate or implement I/O in production code.

## 3. Creating the Simulated Blocking API

Create a client simulating a synchronous call:

~~~java
import org.springframework.stereotype.Component;

@Component
final class LegacyCatalogClient {
    String find(String id) {
        try {
            Thread.sleep(100);
        } catch (InterruptedException error) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Legacy lookup interrupted", error);
        }

        return "item-" + id;
    }
}
~~~

`find` holds the calling thread for roughly 100 ms. As requests increase, each call requires a thread for the entire wait duration. Waiting does not consume much CPU, yet the thread remains occupied.

Create a result type so endpoints return both the value and the executing thread name:

~~~java
record LabResult(String value, String workerThread) {}
~~~

The thread name helps verify where the work ran. Do not use thread names as high-cardinality metric tags in production; in this lab, it serves purely as diagnostic data in the response.

## 4. Creating Three Endpoints for Comparison

Create the following controller. `LegacyCatalogClient` and `LabResult` are the types just defined in this exercise:

~~~java
import java.time.Duration;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

@RestController
class ExecutionModelLabController {
    private final LegacyCatalogClient legacyClient;

    ExecutionModelLabController(LegacyCatalogClient legacyClient) {
        this.legacyClient = legacyClient;
    }

    @GetMapping("/lab/blocking-direct/{id}")
    Mono<LabResult> blockingDirect(@PathVariable String id) {
        return Mono.fromCallable(() ->
            new LabResult(
                legacyClient.find(id),
                Thread.currentThread().getName()
            )
        );
    }

    @GetMapping("/lab/blocking-isolated/{id}")
    Mono<LabResult> blockingIsolated(@PathVariable String id) {
        return Mono.fromCallable(() ->
                new LabResult(
                    legacyClient.find(id),
                    Thread.currentThread().getName()
                )
            )
            .subscribeOn(Schedulers.boundedElastic());
    }

    @GetMapping("/lab/nonblocking/{id}")
    Mono<LabResult> nonBlocking(@PathVariable String id) {
        return Mono.delay(Duration.ofMillis(100))
            .map(ignored ->
                new LabResult(
                    "item-" + id,
                    Thread.currentThread().getName()
                )
            );
    }
}
~~~

The three endpoints have distinct execution semantics:

| Endpoint | Execution mode | Thread during wait |
|---|---|---|
| `/lab/blocking-direct/{id}` | `fromCallable` without a dedicated scheduler | Subscribing thread, typically a WebFlux event loop thread |
| `/lab/blocking-isolated/{id}` | `fromCallable` + `subscribeOn(boundedElastic())` | A bounded elastic worker is occupied |
| `/lab/nonblocking/{id}` | `Mono.delay` | No thread is held waiting for the timer; callback runs when the timer signals |

Key point: `Mono.fromCallable` only defers invocation until subscription. It does not turn a blocking call into a non-blocking one. In the first endpoint, the callable runs on the subscribing thread. In the second endpoint, `subscribeOn` shifts source execution onto `boundedElastic`.

`Mono.delay` is not a drop-in replacement for every blocking API. It simulates an asynchronous wait so you can compare thread utilization. In a real application, use `WebClient`, R2DBC, or the corresponding library's non-blocking API when available.

Start the application and test each endpoint:

~~~bash
curl http://localhost:8080/lab/blocking-direct/42
curl http://localhost:8080/lab/blocking-isolated/42
curl http://localhost:8080/lab/nonblocking/42
~~~

Inspect the `workerThread` field in each response. The first endpoint typically shows a Netty event loop thread; the second typically shows a thread named `boundedElastic`; the third typically shows the timer scheduler's thread, such as `parallel`. Exact names depend on runtime and configuration, so record the actual observed values.

## 5. Using BlockHound to Detect Blocking Calls

BlockHound instruments common blocking APIs and throws an error when they are invoked on threads marked as non-blocking. It helps catch mistakes early in tests, though it is not a proof that every code path is non-blocking.

Add a BlockHound dependency compatible with your Reactor and JDK versions to the test runtime. Install the hook once before tests create schedulers or start pipelines. The tests below belong to the same test class:

~~~java
import java.time.Duration;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import reactor.blockhound.BlockHound;
import reactor.blockhound.BlockingOperationError;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;
import reactor.test.StepVerifier;

class BlockingDetectionTest {
    @BeforeAll
    static void installBlockHound() {
        BlockHound.install();
    }

    @Test
    void reactorTuChoiBlockTrenThreadNonBlocking() {
        Mono<String> work = Mono.just("value")
            .publishOn(Schedulers.parallel())
            .map(value -> Mono.just(value).block());

        StepVerifier.create(work)
            .expectError(IllegalStateException.class)
            .verify(Duration.ofSeconds(2));
    }

    @Test
    void blockHoundPhatHienThreadSleepTrenSchedulerNonBlocking() {
        Mono<String> work = Mono.fromCallable(() -> {
                Thread.sleep(20);
                return "done";
            })
            .subscribeOn(Schedulers.parallel());

        StepVerifier.create(work)
            .expectError(BlockingOperationError.class)
            .verify(Duration.ofSeconds(2));
    }

    @Test
    void blockingCallDuocCachLyTrenBoundedElastic() {
        Mono<String> work = Mono.fromCallable(() -> {
                Thread.sleep(20);
                return "done";
            })
            .subscribeOn(Schedulers.boundedElastic());

        StepVerifier.create(work)
            .expectNext("done")
            .verify(Duration.ofSeconds(2));
    }
}
~~~

The first test confirms Reactor itself rejects `block()` on a non-blocking thread with `IllegalStateException`. The second expects `BlockingOperationError` because BlockHound catches `Thread.sleep` on a non-blocking scheduler. The third is a control test: the same blocking operation can run on a scheduler designed to allow blocking. That does not make the operation non-blocking: a worker is still occupied during `sleep`. Bounded elastic merely isolates waiting off the event loop and bounds workers/queues per configuration.

BlockHound has runtime integrations and limitations. Some native libraries or custom APIs may require extra integrations; on JVMs disallowing dynamic attach, configure the agent per your BlockHound version. Finding no errors also does not prove the application is completely free of blocking calls. Combine it with code reviews, metrics, and load tests.

## 6. Generating Fixed Workload with k6

Use the exact same script for all three endpoints. The example below creates an arrival rate of 80 requests/second for 30 seconds. k6 automatically adjusts active virtual users within configured bounds to sustain the arrival rate.

~~~javascript
import http from 'k6/http';
import { check } from 'k6';

export const options = {
  scenarios: {
    steady_arrival: {
      executor: 'constant-arrival-rate',
      rate: 80,
      timeUnit: '1s',
      duration: '30s',
      preAllocatedVUs: 50,
      maxVUs: 150,
    },
  },
};

export default function () {
  const response = http.get(__ENV.TARGET_URL);

  check(response, {
    'status is 200': (result) => result.status === 200,
  });
}
~~~

Save the file as `load-test.js`. Run one endpoint at a time; never run all three tests simultaneously against the same application instance:

~~~bash
k6 run -e TARGET_URL=http://localhost:8080/lab/blocking-direct/42 load-test.js
k6 run -e TARGET_URL=http://localhost:8080/lab/blocking-isolated/42 load-test.js
k6 run -e TARGET_URL=http://localhost:8080/lab/nonblocking/42 load-test.js
~~~

Parameters must remain identical across the three runs. If no clear difference appears yet, raise the arrival rate in steps and re-run all three endpoints at each step; do not increase load for just one variant. If the machine cannot sustain the arrival rate, lower `rate` or raise VU limits according to load-generator capacity; record any changes. For more reliable comparisons, run warmup first, repeat each variant several times, and vary the run order across rounds to reduce cache or background-load bias.

Record these k6 metrics:

- `http_reqs`: total completed requests and request rate.
- `http_req_duration`: end-to-end latency; read p50, p95, and p99.
- `http_req_failed`: failed request ratio.
- `dropped_iterations`: iterations not started on schedule due to insufficient available VUs.
- `vus` and `vus_max`: active VUs and VU ceiling.

`dropped_iterations` is not synonymous with HTTP errors. It indicates the load generator could not start every scheduled iteration. If this metric rises, the results no longer fully reflect the target arrival rate; increase generator capacity or reduce test rate.

## 7. Keeping Measurements Fair

A run is valid for comparison only when environments and workloads are sufficiently similar. Before each run:

1. Start the application and wait for it to stabilize.
2. Send a warmup batch of requests so JVM and JIT are not compared across different startup states.
3. Verify the load generator is not CPU- or network-constrained.
4. Test exactly one endpoint at a time.
5. Keep `rate`, `duration`, payload, instance count, and CPU/memory limits unchanged.
6. Record application version, JDK, scheduler configuration, and connection pool settings.
7. Repeat runs and save raw outputs.

If k6 runs on the same machine as the application, the two processes compete for CPU and network. For more meaningful results, run the load generator on a separate host or container, or explicitly document the limitations of local measurement.

Do not change concurrency, pool size, worker count, and arrival rate simultaneously. Changing multiple variables at once prevents identifying which factor drove an improvement.

## 8. Results Recording Table

Fill in real numbers from k6 output and application metrics:

| Metric | Direct blocking | Blocking on boundedElastic | Reactive non-blocking |
|---|---:|---:|---:|
| Actual throughput (req/s) | | | |
| p50 (ms) | | | |
| p95 (ms) | | | |
| p99 (ms) | | | |
| Error rate (%) | | | |
| Dropped iterations | | | |
| Thread executing work | | | |
| Average / peak CPU | | | |
| Active / pending workers or connections | | | |

Record environment details beneath the table: allocated CPUs, memory limit, JDK, instance count, Reactor version, bounded elastic settings, and k6 configuration. If Micrometer metrics are available, capture numbers before, during, and after the load completes.

Do not enter "expected" values into result columns. You may note hypotheses separately, but clearly distinguish hypotheses from actual measurements.

## 9. Analyzing Results via Execution Models

**Direct blocking:** each request holds the subscribing thread for the duration of the legacy call. If that thread is an event loop, the event loop cannot process other callbacks or I/O while held. As requests arrive, latency and queues can climb; several event loop threads remain occupied even though CPU may not be high.

**Blocking on bounded elastic:** the event loop is freed while the legacy call executes on a worker dedicated to blocking work. The system usually sustains more requests than direct event-loop blocking, yet each call still occupies a worker. When tasks exceed worker or queue limits, requests queue up and latency rises.

**Reactive non-blocking:** while a timer or I/O waits, no thread is held idle just waiting for the result. When the signal arrives, the scheduler resumes the callback. This model typically uses thread resources more efficiently for I/O-bound workloads, though it remains bounded by CPU, sockets, databases, connection pools, memory, and downstream dependency capacity.

Given the same 100 ms average service time, Little's Law estimates steady-state active requests:

`L = λ × W`

Where `L` is average in-flight requests, `λ` is arrival rate per second, and `W` is average latency in seconds. For example, 80 requests/second with 0.1 seconds service time corresponds to roughly 8 average in-flight requests. This is a steady-state estimate, not a concurrency cap or throughput guarantee.

Read metrics in pairs:

- Rising p95/p99 alongside rising `dropped_iterations`: either the load generator or the system is failing to keep up with the arrival rate; identify which side is the bottleneck.
- Low CPU with high latency: inspect blocked threads, queues, connection pools, and dependencies.
- Rising pending tasks on bounded elastic: the worker pool or legacy service has reached capacity.
- Reactive delay maintaining latency near the timer duration with steadier throughput: consistent with the hypothesis of not holding threads while waiting.
- Rising error rate in one variant: classify HTTP errors, timeouts, rejections, and application exceptions before drawing conclusions.
- Sharp CPU spike on the load generator: results do not represent server capacity.

## 10. Additional Observation via Metrics and Thread Dumps

While k6 runs, observe the application over the same time window:

- Process CPU and container CPU.
- Heap, allocation rate, GC pauses, and direct memory if using Netty.
- Thread count, thread states, and stack traces.
- Scheduler workers/pending tasks if instrumented.
- Connection pool active, idle, pending acquire, and timeouts.
- Request rate, response time, error rate, and in-flight requests.

Take a thread dump under high load to see which threads are inside `Thread.sleep` or waiting inside legacy libraries. With WebFlux/Reactor Netty, look for event loop threads named like `reactor-http-nio-*`; exact names depend on configuration.

For deeper profiling, use Java Flight Recorder to locate blocked threads, CPU hotspots, allocations, and lock contention. BlockHound helps catch selected blocking calls in tests; JFR and thread dumps reveal runtime behavior under load.

Do not add request IDs or user IDs as metric tags. Use logs or traces for per-item identifiers; metrics should use bounded tags such as endpoint variant, outcome, and dependency.

## 11. Varying Concurrency and Observing Limits

After the baseline run, change only one parameter. For the blocking-isolated endpoint, compare the default bounded elastic configuration with an explicitly bounded scheduler:

~~~java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Scheduler;
import reactor.core.scheduler.Schedulers;

Scheduler legacyScheduler =
    Schedulers.newBoundedElastic(
        16,
        100,
        "legacy-catalog"
    );

Mono<LabResult> lookup(String id) {
    return Mono.fromCallable(() ->
            new LabResult(
                legacyClient.find(id),
                Thread.currentThread().getName()
            )
        )
        .subscribeOn(legacyScheduler);
}
~~~

This scheduler bounds workers to 16 and queues tasks according to the configured parameters. Manage the scheduler's lifecycle in a bean or owning component and call `dispose()` on application shutdown. Never create a new scheduler per request.

Re-run the same k6 workload, then answer:

1. Did throughput increase or decrease?
2. How did p95 and p99 change?
3. Did pending tasks or queue depth increase?
4. Did error rate rise due to exceeding capacity?
5. When load stops, do queues drain and threads return to normal state?

Increasing worker counts can boost throughput if the scheduler is the bottleneck and the downstream system still has headroom. However, if a database or legacy service handles only a fixed request concurrency, adding workers merely puts more calls in flight simultaneously and can overload the dependency.

## 12. Defining Conclusion Criteria

A sound conclusion ties directly to goals and numbers. For example, if the lab's SLO is p95 under 500 ms, error rate under 1%, and zero dropped iterations, apply those same thresholds across all three variants. Tune thresholds to your real environment before running; never adjust thresholds after seeing results just so one variant passes.

Distinguish:

- **Performance improvement:** better throughput or latency while error rate and resources stay within bounds.
- **Bottleneck shift:** the event loop is freed, but the bounded elastic queue or connection pool becomes the bottleneck.
- **Controlled overload:** the system rejects or times out a portion of requests, queues stay bounded, and the system recovers once load drops.
- **Uncontrolled overload:** latency and queues grow continuously, memory/threads are pinned, and the system struggles to recover.

Do not pick a variant solely because it has the highest throughput. If p99 violates the SLO, errors climb, or resources exceed quota, that variant fails operational requirements.

## 13. Analysis Questions and Submission

Answer using measurements from your own runs:

1. Which thread names did the three endpoints return? What do those names tell you about execution placement?
2. How does direct blocking affect the event loop? Which measurements prove it?
3. What does bounded elastic improve and what limits remain?
4. Which call did BlockHound detect, on which scheduler? What was the result of the bounded elastic control test?
5. Which variant achieved the lowest p95 and p99 under your workload? Were there any dropped iterations?
6. What causes can produce low CPU alongside high latency?
7. If you double the arrival rate, where do you predict the next bottleneck will appear and which metrics will confirm it?
8. Which execution model would you choose for a blocking legacy SDK and which for a reactive HTTP client? Explain your reasoning and resource bounds.

**Completion checklist:**

- [ ] Three endpoints simulate the same nominal processing time and return thread names.
- [ ] BlockHound detects blocking calls on a non-blocking scheduler.
- [ ] The bounded elastic control test for blocking calls passes.
- [ ] The same k6 script was run separately against all three endpoints.
- [ ] Throughput, p50, p95, p99, error rate, and dropped iterations were recorded.
- [ ] Machine, JVM, and scheduler configurations were recorded.
- [ ] Data was analyzed without substituting assumed numbers for real measurements.
- [ ] System limits and protection strategies under overload were identified.

The exercise is complete when you can explain using real measurements why blocking the event loop degrades serving capacity, why bounded elastic isolates rather than eliminates blocking cost, and why non-blocking reactive I/O uses threads more efficiently while waiting. Conclusions must rest on the same workload, percentiles, error rates, and observed resource limits.
