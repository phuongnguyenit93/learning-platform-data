# Load-Generating Tools for Sustaining Workloads During Fault Injection

## Lesson Objectives

In reliability testing (`VALIDATION_TESTING_TYPE_RELIABILITY_TEST`), a fault reveals system behavior under failure only when a representative workload is actively running. If faults are injected only when the system is idle, teams may miss connection exhaustion, queue buildup, retry load amplification, latency spikes, or starvation of critical requests. Conversely, if the load generator itself saturates, measurements reflect the limits of the load-generating machine rather than the limits of the system under test.

This lesson explains how to choose and use Java-based load-generating tools to sustain a steady workload before, during, and after a fault. The focus is on arrival-rate or concurrency load models, keeping the workload running throughout the fault window, controlling generator limits, synchronizing timestamps with fault injection, measuring latency/errors/throughput, and verifying system recovery after the fault ends.

After this lesson, you will be able to:

- Explain why workloads must be sustained across the entire fault window.
- Choose appropriate tools such as Gatling Java DSL, Apache JMeter, or a Java `HttpClient` harness.
- Distinguish open workload models from closed workload models.
- Design ramp-up, steady-state, burst, soak, and recovery phases.
- Maintain a controlled arrival rate while dependencies are slow or failing.
- Cap concurrency and load generator resources.
- Identify coordinated omission, generator saturation, and retry-induced skew.
- Synchronize load tests with fault injection and record markers per phase.
- Measure throughput, latency percentiles, error rate, queue age, saturation, and recovery time.
- Evaluate SLIs/SLOs and recovery evidence against reliability objectives.

## 1. Why Generate Load During Fault Injection?

Fault injection creates an abnormal condition such as a dependency timeout, slow database, paused broker, restarted node, or partitioned network zone. However, the system may respond differently depending on the load level at the time of the fault.

For example, when the Inventory API slows down:

- At low load, a few requests wait longer, yet thread pools still have capacity.
- At normal load, connection pools may start experiencing increased wait times.
- At high load, requests pile up, timeouts trigger across multiple tiers, and retries generate additional requests.
- After the dependency recovers, backlogs and retries can produce a burst that keeps the service overloaded.

If the fault is triggered only with no workload, teams will miss these cascading effects. Therefore, the load generator must sustain a representative request stream throughout the experiment to measure behavior before, during, and after the fault.

### 1.1 Required phases

A run can be divided into phases:

1. **Warm-up:** warm up the application, connection pools, caches, and load generator; exclude startup effects from primary measurements.
2. **Baseline:** generate steady load without faults to establish a comparison reference.
3. **Fault activation:** start the fault while the workload continues running.
4. **Fault hold:** maintain the exact same load profile during the fault to observe degradation and resource protection.
5. **Fault removal:** remove the fault while continuing to sustain the workload to observe recovery.
6. **Recovery observation:** measure queue drain time, latency return, error rate, and SLI stabilization.
7. **Cool-down:** ramp load down in a controlled manner and export the final report.

Do not stop the load generator when the fault begins. Stopping it forfeits data about behavior while the incident is active. Likewise, do not increase load at the exact moment of the fault if the goal is isolating the fault's impact; change one variable at a time unless intentionally testing a burst scenario.

### 1.2 Representative load matters more than large request counts

The workload must reflect real user journeys:

- Read-to-write ratio;
- Request/response sizes;
- Number of steps in a transaction;
- Tenant or user distribution;
- Cache hit/miss ratio;
- Success and error request rates;
- Dependency call frequency;
- Think time;
- Payload and data distribution;
- Different priority journeys.

A test calling only a health endpoint at a very high rate may measure the responsiveness of the health endpoint, but does not prove the ordering or payment journey tolerates faults well. Choose APIs or business scenarios aligned with the test hypothesis.

## 2. Workload Models: Open and Closed

How load is generated directly affects results. Two common models are open workload and closed workload.

### 2.1 Open workload model

An open model generates requests or sessions at a defined arrival rate, largely independent of system response time. For example, the system receives 100 new transactions per second even as response times climb.

This model fits scenarios simulating incoming requests from external users, devices, or systems. It reveals what happens when the system slows down while incoming traffic persists.

When response times increase, concurrent in-flight requests can climb. This exposes queue growth, connection exhaustion, and saturation. The load generator must enforce concurrency limits and explicitly report when it fails to sustain the target arrival rate.

### 2.2 Closed workload model

A closed model maintains a fixed number of concurrent users/sessions. Typically, a user sends a request, waits for the response, pauses for think time, and then sends the next request.

When the system slows down, each user sends fewer requests. Total arrival rate drops automatically with response time. This model suits workloads with a bounded number of concurrent clients, but can mask overload when the goal is testing the system under constant incoming demand.

### 2.3 Comparison

| Characteristic | Open Model | Closed Model |
|---|---|---|
| Primary control | Arrival rate | Concurrent users/sessions |
| When system slows | Arrivals continue on schedule; concurrency grows | Users wait longer, so arrival rate drops |
| Suitable for | APIs with independent arrival traffic, event producers, external workloads | Interactive users with think time and bounded sessions |
| Risk | Generator must have capacity to hold the rate | Can hide saturation as response time rises |
| Metrics to watch | Offered rate, achieved rate, in-flight, dropped arrivals | Concurrent users, throughput, response time |

Neither model is universally right. Choose according to the behavior of real traffic sources. For testing dependency faults and overload, open models are usually helpful for keeping offered load constant while the system degrades. For user journeys with think time, closed models can add an experience-focused perspective.

### 2.4 Offered load and achieved load

Distinguish clearly:

- **Offered load:** the volume of requests the test intends to send.
- **Achieved load:** the volume of requests the generator actually manages to send.
- **Completed throughput:** the number of requests completed per unit of time.
- **In-flight:** requests sent but not yet completed.
- **Dropped/skipped arrivals:** requests scheduled to be sent that were skipped due to generator or concurrency limits.

If offered load is 500 requests/second but achieved load is only 280 requests/second, you cannot conclude the system sustained 500 requests/second. The report must reflect this gap.

## 3. Choosing Java Load-Generating Tools

Tools differ in load models, scriptability, distributed execution, reporting, and operational complexity.

| Tool | Usage | Strengths | Considerations |
|---|---|---|---|
| Gatling Java DSL | Write simulations in Java and execute via Gatling | Open/closed models, code-managed scenarios, latency reports | Must understand injection profiles and actual requests per session |
| Apache JMeter | Java tool with Test Plan, Thread Group, Timer, and Listener | Broad protocols/plugins, GUI or non-GUI modes, distributed testing | Needs proper timer, thread, and backend metrics config; GUI unsuitable for high load |
| Java `HttpClient` harness | Custom load generator built with the JDK | Full control over schedule, headers, payloads, correlation IDs, and business logic | Must implement histograms, timeouts, concurrency, and reporting yourself |
| Java test framework + client | Use JUnit or a test framework for bounded scenarios | Good for repeatable integration/reliability tests | Do not use a plain test runner as a large load generator without arrival-rate control |

Choose tools by objective:

- Gatling suits load scenarios managed as code with injection profiles and reporting.
- JMeter suits teams needing a UI to build Test Plans, rich plugins, or diverse protocol simulation.
- A Java `HttpClient` harness suits specialized workloads needing operation IDs, fault markers, or custom business logic coordination.

You can use one tool to generate load and another to inject faults. Separating those two roles helps pinpoint fault timing and control load independently.

## 4. Designing a Steady Workload

A load profile should have explicit, repeatable parameters.

### 4.1 Defining the profile

Record these parameters:

- Target arrival rate or concurrent users;
- Ramp-up duration;
- Steady-state duration;
- Fault duration;
- Recovery observation duration;
- Mix ratio of each transaction type;
- Payload sizes and data distribution;
- Client timeouts and deadlines;
- In-flight request limit;
- Think time if using a closed model;
- Number of load generators and resources per machine.

Illustrative example profile:

| Phase | Workload | Duration |
|---|---:|---:|
| Warm-up | 20% of target load | 2 minutes |
| Baseline | 100 transactions/sec | 5 minutes |
| Fault hold | 100 transactions/sec | 8 minutes |
| Recovery | 100 transactions/sec | 10 minutes |
| Cool-down | Ramp down to 0 | 1 minute |

The fault is activated after the baseline stabilizes and removed before recovery observation ends. Across fault hold and recovery, the workload stays at the same level for direct comparison.

### 4.2 Ramp-up and steady-state

Ramp-up prevents artificial bursts caused by all virtual users starting simultaneously. After ramp-up, sustain steady-state long enough so that:

- Connection pools stabilize;
- Caches reach representative state;
- JIT and runtime warm-up effects subside;
- Latency and throughput settle into stable distributions;
- Queues stop fluctuating merely due to startup.

Never use warm-up data as baseline. Mark the start and end timestamps of each phase in the report.

### 4.3 Burst and soak

- **Burst test:** increase arrival rate rapidly for a short period to test admission control, queue limits, and load shedding.
- **Soak test:** sustain a workload for an extended period to uncover memory leaks, queue growth, connection leaks, disk growth, or cumulative degradation.
- **Steady-state fault test:** maintain steady load while a dependency or component fails.
- **Recovery test:** maintain load after the fault is removed to measure recovery time and backlog drain.

Do not combine burst, soak, and steady-state fault tests into a single run if you cannot isolate the cause of the observed results.

## 5. Gatling Java DSL: Maintaining an Arrival Profile

Gatling provides a Java DSL to express scenarios and injection profiles. The example below runs one independent read request per virtual user. With one request per session, session start rate can approximate request arrival rate; still verify achieved request rate in the report.

~~~java
import static io.gatling.javaapi.core.CoreDsl.*;
import static io.gatling.javaapi.http.HttpDsl.*;

import java.time.Duration;

import io.gatling.javaapi.core.*;
import io.gatling.javaapi.http.*;

public class SteadyFaultWorkload extends Simulation {

    HttpProtocolBuilder httpProtocol = http
        .baseUrl("http://test-service:8080")
        .acceptHeader("application/json");

    ScenarioBuilder scenario = scenario("account-read")
        .exec(
            http("read-account")
                .get("/api/accounts/test-account")
                .check(status().is(200))
        );

    {
        setUp(
            scenario.injectOpen(
                rampUsersPerSec(10).to(100).during(Duration.ofMinutes(2)),
                constantUsersPerSec(100).during(Duration.ofMinutes(20))
            )
        ).protocols(httpProtocol);
    }
}
~~~

In this example:

- Ramp-up increases gradually from 10 to 100 sessions per second.
- After ramp-up, the profile sustains 100 starting sessions per second for 20 minutes.
- Each session sends only one request, keeping request arrival easy to observe.
- The fault injector can be triggered separately during the steady-state window.

If a scenario has multiple requests or think times, `constantUsersPerSec` controls session start rate, not directly requests/second. Calculate request rate from the steps in the scenario and verify achieved RPS. If the target is 100 business transactions per second, define one session as one complete transaction and verify the completed transaction rate.

### 5.1 Checking business-correct responses

Do not check HTTP status alone. Verify required fields, operation IDs, or business statuses per the API contract. Avoid writing overly heavy response checks that make the load generator spend more CPU than the target system.

For write APIs, use test data with unique IDs or appropriate idempotency keys. Do not replay a non-idempotent write payload across thousands of sessions if doing so creates unintended duplicate data.

### 5.2 Tagging the fault window

Use timestamped markers in the orchestration platform, logs, or dashboards to record:

- Baseline start/end;
- Fault start;
- Fault severity or profile;
- Fault removal;
- Recovery observation end.

You do not necessarily need to embed markers in every request if that adds overhead. Event markers in the observability platform with synchronized machine clocks work well.

## 6. Apache JMeter: Holding Load via a Test Plan

Apache JMeter is a Java tool capable of simulating HTTP, JDBC, messaging, and many other protocols via plugins. A Test Plan may include:

- Thread Group or Concurrency Thread Group;
- HTTP Request Sampler;
- Header Manager and CSV Data Set Config;
- Timers to control pacing;
- Assertions to validate responses;
- Backend Listener to stream metrics;
- Summary/Aggregate Report to summarize results.

### 6.1 Choosing Thread Groups and Timers

In a closed model, thread count simulates concurrent users. When responses slow down, users wait longer, so total throughput can drop.

For an open model, use arrival-rate controls or plugins supporting arrival-rate/throughput shaping. Constant Throughput Timer can set a throughput target for samplers within Test Plan scope; verify its unit, scope, and ability to sustain actual target rate.

Do not increase threads indefinitely trying to force throughput. If thread count rises while the generator lacks CPU, memory, or sockets, achieved load can still fall short and latency metrics will be skewed.

### 6.2 Running non-GUI

When generating high load, run JMeter in non-GUI mode to reduce UI overhead. Write results to a file and stream metrics to a backend listener if real-time observation is needed.

Illustrative command:

~~~bash
jmeter -n -t reliability-workload.jmx -l results.jtl -e -o report
~~~

Where:

- `-n` runs non-GUI;
- `-t` specifies the Test Plan;
- `-l` logs sample results;
- `-e -o` generates an HTML report after execution.

Paths, heap, and JVM flags must be tuned to the environment. Do not log full response bodies if payloads are large or contain sensitive data; save only fields required for verification.

### 6.3 Distributed load generation

If one machine cannot generate enough load, JMeter can run across multiple load generators. Verify that:

- Each engine receives its assigned share of load;
- Clocks across machines are synchronized;
- Test data is not shared in ways that cause collisions;
- Network capacity between generators and target is sufficient;
- Results are aggregated without double-counting;
- Fault markers share the same timeline;
- One failing generator does not cause other generators to increase load unintentionally.

Distributed load does not automatically guarantee accurate offered rates. Measure achieved rate per engine and aggregate results.

## 7. Java HttpClient Harness with a Bounded Schedule

When you need exact control over an endpoint or custom operation IDs, you can write a harness using `java.net.http.HttpClient`. The following Java 21 example uses a scheduler to emit requests on schedule, virtual threads for I/O, and a semaphore to bound in-flight requests.

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.*;
import java.util.concurrent.atomic.LongAdder;
import java.util.concurrent.atomic.AtomicLong;

public final class SteadyLoad {
    private static final URI TARGET =
        URI.create("http://test-service:8080/api/health/dependency");

    private static final Duration RUN_FOR = Duration.ofMinutes(15);
    private static final Duration REQUEST_TIMEOUT = Duration.ofSeconds(2);
    private static final int MAX_IN_FLIGHT = 200;
    private static final long INTERVAL_NANOS =
        Duration.ofMillis(20).toNanos(); // 50 arrival attempts/second

    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(1))
            .build();

        ScheduledExecutorService clock =
            Executors.newSingleThreadScheduledExecutor();

        ExecutorService requests =
            Executors.newVirtualThreadPerTaskExecutor();

        Semaphore permits = new Semaphore(MAX_IN_FLIGHT);
        LongAdder sent = new LongAdder();
        LongAdder completed = new LongAdder();
        LongAdder successful = new LongAdder();
        LongAdder failed = new LongAdder();
        LongAdder timedOut = new LongAdder();
        LongAdder skipped = new LongAdder();
        LongAdder totalLatencyNanos = new LongAdder();

        AtomicLong nextExpected = new AtomicLong(System.nanoTime());

        ScheduledFuture<?> schedule = clock.scheduleAtFixedRate(() -> {
            long expected = nextExpected.getAndAdd(INTERVAL_NANOS);
            long now = System.nanoTime();

            // Skip overdue ticks instead of emitting a catch-up burst.
            if (now - expected > INTERVAL_NANOS) {
                skipped.increment();
                return;
            }

            if (!permits.tryAcquire()) {
                skipped.increment();
                return;
            }

            sent.increment();
            requests.submit(() -> {
                long start = System.nanoTime();
                try {
                    HttpRequest request = HttpRequest.newBuilder(TARGET)
                        .timeout(REQUEST_TIMEOUT)
                        .GET()
                        .build();

                    HttpResponse<Void> response = client.send(
                        request,
                        HttpResponse.BodyHandlers.discarding()
                    );

                    if (response.statusCode() >= 200
                            && response.statusCode() < 300) {
                        successful.increment();
                    } else {
                        failed.increment();
                    }
                } catch (HttpTimeoutException e) {
                    timedOut.increment();
                    failed.increment();
                } catch (Exception e) {
                    failed.increment();
                } finally {
                    totalLatencyNanos.add(System.nanoTime() - start);
                    completed.increment();
                    permits.release();
                }
            });
        }, 0, INTERVAL_NANOS, TimeUnit.NANOSECONDS);

        Thread.sleep(RUN_FOR.toMillis());

        schedule.cancel(false);
        clock.shutdown();
        clock.awaitTermination(5, TimeUnit.SECONDS);

        requests.shutdown();
        requests.awaitTermination(2, TimeUnit.MINUTES);

        long done = completed.sum();
        long meanLatencyMs = done == 0
            ? 0
            : TimeUnit.NANOSECONDS.toMillis(
                totalLatencyNanos.sum() / done
            );

        System.out.printf(
            "sent=%d completed=%d success=%d failed=%d " +
            "timeouts=%d skipped=%d meanLatencyMs=%d%n",
            sent.sum(), done, successful.sum(), failed.sum(),
            timedOut.sum(), skipped.sum(), meanLatencyMs
        );
    }
}
~~~

This example illustrates a load-generation mechanism, not a full load-testing framework. Key points to understand:

- The scheduler emits arrival attempts every 20 ms, equivalent to 50 attempts per second.
- The semaphore caps concurrent in-flight requests at 200.
- If no permit is available, the attempt is recorded as `skipped` instead of building an unbounded queue.
- If the scheduler runs more than one interval late, the tick is skipped to avoid emitting a catch-up burst.
- A single `HttpClient` is reused rather than created per request.
- Requests configure both connect timeout and request timeout.
- Counters separate `sent`, `completed`, `success`, `failed`, `timedOut`, and `skipped`.

The code logs only mean latency. In real usage, add a histogram such as `HdrHistogram` or Micrometer `Timer` to measure p50/p95/p99; do not store every sample in an unbounded list. Also record scheduler lag, achieved rate, CPU, heap, GC, sockets, and network metrics on the generator machine.

Virtual threads simplify managing many concurrent I/O tasks, but do not expand dependency capacity. A semaphore is still needed to cap in-flight work against connection pools, quotas, and target capacity. If `skipped` increases, the generator failed to hold the offered rate; that run cannot be reported as achieving the target load.

Replace the example endpoint with an authorized test journey. For write operations, add appropriate payloads, authentication, and idempotency; never send repeated side-effecting writes without deduplication controls.

## 8. Keeping Workload Steady During the Fault Window

A key requirement of the test is ensuring the load profile does not inadvertently shift when the fault starts.

### 8.1 Synchronizing load generator and fault injector

An orchestrator or pipeline can coordinate both components:

1. Start the load generator.
2. Wait for the baseline to reach steady state.
3. Emit a `baseline-ready` marker.
4. Activate the fault injector.
5. Emit a `fault-start` marker and record the fault profile.
6. Maintain the exact offered load during fault hold.
7. Remove the fault.
8. Emit a `fault-end` marker.
9. Sustain the workload through the recovery window.
10. Stop the load generator and export the report.

The fault injector and load generator should have separate controls. Even if one tool orchestrates both, log actual start/end timestamps and real fault status separately.

### 8.2 Avoiding overlap between load ramp and fault

If the load generator is still ramping when the fault starts, it is hard to tell whether degradation stems from rising load or the fault. Before activating the fault, confirm:

- Achieved rate is stable;
- Baseline latency has a stable distribution;
- The generator is not saturated;
- Target queues and resources are at baseline state;
- No major warm-up tasks are still running.

If the objective is testing a fault during a burst, document that as a distinct scenario and use an appropriate baseline.

### 8.3 Keeping data and journey mix consistent

When a fault occurs, do not change payloads or journey ratios unintentionally. If the baseline is 70% reads and 30% writes, keep that same ratio across fault and recovery for fair comparison.

For write tests, use isolated data, unique IDs, and idempotency keys. Cap generated data volume and define a cleanup plan. Never let a load generator accidentally create millions of unreconcilable records.

## 9. Controlling Load Generator Limits

The load-generating machine is itself a system that must be observed. If the generator's CPU, memory, network, or sockets saturate, achieved load drops and latency measurements become inaccurate.

Monitor at minimum:

- CPU and run queue;
- Heap, memory pressure, and GC pauses;
- Thread/virtual-thread counts and in-flight requests;
- Open sockets and connection pools;
- Network throughput and packet loss;
- Scheduler lag;
- Offered/achieved request rates;
- Skipped/dropped arrivals;
- Response processing overhead;
- Result-file write latency.

### 9.1 Signs of generator saturation

- Achieved rate drops below target;
- Skipped arrivals rise;
- Scheduler lag increases;
- Generator CPU or GC spikes;
- Socket count approaches limits;
- Generator shows abnormal latency even when the target is healthy;
- One load generator reports markedly different numbers from peer generators;
- Reports drop samples or flush slowly.

When these signs appear, do not push target load higher immediately. Reduce overhead, distribute load across multiple generators, or scale up generator resources and rerun.

### 9.2 Preventing coordinated omission in measurements

Coordinated omission occurs when a generator sends the next request only after the previous request finishes. When the target slows down, the generator sends fewer requests and skips intervals when requests should have been sent. Latency reports can look better than reality because unsent requests never appear in the histogram.

To mitigate this risk:

- Use an open arrival model when real traffic sources are open;
- Keep the dispatch schedule independent of response time;
- Record offered rate, achieved rate, and dropped/skipped arrivals;
- Record latencies of requests actually sent;
- Do not omit timeouts from reports;
- Consider service time versus response time from intended dispatch to completion if your framework supports it;
- Monitor scheduler lag and generator saturation.

Do not blend sent-request latencies with skipped arrivals without stating the exact calculation. Reports must state the denominator for every metric.

### 9.3 Distributing load

If multiple load machines are needed, divide the target rate cleanly—for example, 4 generators at 250 requests/second each for a total offered rate of 1,000 requests/second. Measure each generator individually and aggregate by timestamp.

Do not rely on a single generator if its NIC or CPU is already a bottleneck. Conversely, do not add generators if the target is already saturated and the goal is observing saturation; add generators only when the existing tooling cannot emit the planned load.

## 10. Workload Mix and Test Data

Workloads often combine multiple journeys with differing criticality. Define explicit ratios.

Example:

| Journey | Ratio | Purpose |
|---|---:|---|
| Account lookup | 45% | Measure read path and cache |
| View order details | 25% | Measure read path and database |
| Create test order | 20% | Measure write path and transactions |
| Poll status | 10% | Measure polling and consistency |

Ratios are illustrative. When a dependency fails, you may need to inspect each journey individually. A low-traffic yet critical endpoint may need a dedicated minimum workload to prove it keeps working.

### 10.1 Data and cardinality

Use sufficiently diverse data so the test does not become a cache-hit benchmark on a single record. Specify:

- Number of test users/accounts/orders;
- Number of distinct keys;
- Payload sizes;
- Hot/cold key distribution;
- Expected cache hit rate;
- Read/write dataset separation;
- Tenant distribution;
- Cleanup and retention policy.

If every request reads the same key, caches can hide database contention. If every request writes the same record, lock contention can become artificially severe. Choose distributions aligned with test goals.

### 10.2 Authentication and tokens

Tokens or sessions may expire mid-soak test. Prepare proper refresh mechanisms and measure authentication errors separately. Do not let expired tokens get mistaken for dependency faults.

Avoid sharing a single token if the system enforces per-token rate limits or session locks. Use test data and least-privilege credentials.

## 11. Combining Fault Scenarios with Workloads

Each fault needs a hypothesis, load profile, duration, metrics, and pass criteria.

| Fault | Sustained Workload | What to Observe |
|---|---|---|
| Dependency timeout | Fixed-ratio read/write APIs | Timeouts, retry amplification, breaker, in-flight |
| Database latency | Read/write journeys | Commit latency, pools, locks, queues |
| Consumer slowdown | Steady event producer | Broker lag, queue age, backpressure |
| Node restart | Load spread across multiple replicas | Failover, error burst, recovery time |
| Network packet loss | Continuous dependency calls | Connect/read timeouts, retries, resource release |
| Rate limit 429 | Partner calls against quota | `Retry-After`, rate limiter, backlog |
| Storage latency | Steady write transactions | `fsync`, commit latency, timeouts, consistency |
| Partial response | Read journeys with validation | Valid response rate, fallback, business outcome |
| Cache unavailable | Representative read load | Database load, cache stampede, degradation |

### 11.1 Dependency timeout

- Maintain a steady arrival rate.
- Inject a timeout on a specific dependency.
- Measure physical requests per logical operation.
- Verify bounded retries and circuit breaker opening at thresholds.
- Monitor queues, connections, and threads at the caller.
- Remove the fault and sustain load to measure recovery.

### 11.2 Slow database

- Maintain a fixed read/write ratio.
- Increase storage or query latency to the defined level.
- Measure p95/p99 commits and queries.
- Monitor connection pools, lock waits, and transaction age.
- Verify request timeouts do not create duplicate writes.
- Remove the fault and measure backlog/replica lag recovery time.

### 11.3 Slow consumer

- Publish events at a fixed arrival rate.
- Slow down or pause the consumer.
- Monitor broker depth, oldest message age, and partition lag.
- Verify bounded queues, admission control, and backpressure.
- Restore the consumer with bounded concurrency.
- Measure drain time and duplicate side-effect rate.

## 12. Measuring Outcomes

Load tests in a fault window must measure both the target system and the generator. A run is valid only when offered load, achieved load, and fault state are known.

### 12.1 System-under-test metrics

- Request rate and throughput;
- p50, p95, p99, and max latency;
- Error/timeout rates by type;
- Business completion rate;
- Queue depth and oldest age;
- In-flight requests;
- Connection/thread pool utilization;
- CPU, memory, GC, disk, and network;
- Retry attempts and circuit breaker state;
- Dependency latency;
- Post-fault recovery time;
- Backlog drain duration;
- Duplicate/unknown outcomes;
- SLIs/SLOs and error budgets.

### 12.2 Load generator metrics

- Target offered rate;
- Achieved rate;
- Completed request rate;
- Skipped/dropped arrivals;
- Scheduler lag;
- CPU, memory, and GC;
- Network throughput;
- Open sockets and connection errors;
- In-flight count;
- Result-writing duration;
- Clock synchronization and drift.

### 12.3 Latency percentiles and timeouts

Mean latency can hide tail latency. For instance, 99% of requests finish in 100 ms while the remaining 1% time out after 5 seconds. The mean may still look low while a subset of users suffers severely.

Reports must include percentiles and timeouts. Do not exclude timeouts from histograms if they are part of user experience. Report success latency, error latency, and end-to-end operation time separately if needed.

### 12.4 Recovery time

Define the recovery criterion beforehand. For example, a system is considered recovered when:

- The fault has been removed;
- Error rate returns below threshold;
- p95/p99 returns within target;
- Queue age decreases steadily;
- Backlog drains at the expected rate;
- Business completion rate returns;
- No data is lost or side effects duplicated;
- Dependencies and workers reach readiness.

RTO should be measured until business journeys serve normally, not merely until the fault injector stops or processes return to `running`.

## 13. Designing Repeatable Experiments

To compare runs, hold variables outside the hypothesis constant.

Record:

- Application version and configuration;
- Load generator version;
- Generator count and resources;
- Load profile;
- Workload mix and dataset;
- Warm-up duration;
- Fault type, intensity, and duration;
- Fault start/end timestamps;
- Timeout/retry policies;
- Environment and dependencies;
- Seeds or random data generation parameters;
- Metrics and pass criteria;
- Cleanup and final state.

Run a fault-free baseline before or after the experiment to quantify environmental variance. If results differ sharply between two runs, check for background load changes, cache state, data size, dependencies, or generator differences.

### 13.1 Change one variable at a time

For example, when testing the effect of database latency, keep arrival rate, workload mix, generator count, and application fixed. Vary only database latency. If you simultaneously raise load and reduce workers, effects cannot be attributed to a single cause.

Test matrices can explore multiple variables, provided the experimental design and analysis method are explicitly documented.

### 13.2 Repeatability and stability

A single run can be skewed by GC, cache warm-up, or infrastructure noise. Repeat critical runs with the same profile and compare distributions. Never discard a bad run without evidence that the generator or environment malfunctioned.

## 14. Stop Conditions and Environment Protection

Load generators and fault injectors can exert substantial impact. Before running, define allowed endpoints, tenants, data scope, duration, and resource limits.

Stop conditions may include:

- Error rate exceeds abort threshold;
- Latency or queue age exceeds safety limit;
- Target memory/disk hits threshold;
- Load generator can no longer sustain offered rate;
- Test data shows signs of out-of-bounds loss or duplication;
- Fault injector cannot verify or remove the fault;
- Out-of-scope systems are affected;
- Runtime exceeds the test window.

Use authorized environments and test data. If testing in a production-like environment, restrict traffic, coordinate with operations, and have a stop/cleanup runbook. Never direct load at third-party endpoints or systems outside test scope.

After stopping, confirm the fault is removed, the load generator is stopped, queues are draining or handled, and test data is reconcilable.

## 15. End-to-End Example: Sustaining Load During an Inventory API Timeout

Suppose the Order service calls the Inventory API to check stock before confirming an order. The goal is verifying that independent journeys remain healthy and no order is confirmed when stock could not be verified.

**Workload:**

- 100 test order transactions per second;
- 70% order status reads, 30% order creations;
- Test data with dedicated customer/order IDs;
- Hold profile for 5 minutes baseline, 8 minutes fault, and 10 minutes recovery.

**Fault:**

- Inventory API increases latency past the client timeout or returns errors at a defined rate;
- Fault injector logs start/end markers;
- Load generator maintains constant offered rate during the fault window.

**Observations:**

1. Baseline: achieved rate is close to target, p95/p99 is stable, zero skipped arrivals.
2. Fault start: Inventory API slows; measure timeouts and retries.
3. Fault hold: check circuit breakers, queues, thread pools, and business completion.
4. No orders are confirmed if inventory was not verified.
5. Fault removal: dependency returns; hold workload and observe recovery.
6. Backlog/retries subside, latency stabilizes, and SLIs recover.
7. Reconcile `UNKNOWN` operations, created orders, and side effects.

**Pass criteria:**

- Load generator keeps achieved rate within allowed tolerance or explicitly reports skipped arrivals.
- Fault start/end timestamps correlate cleanly.
- No unbounded accumulation of requests or tasks.
- Retries and circuit breakers behave per policy.
- Independent journeys continue serving within SLO.
- Zero orders confirmed on unverified inventory.
- After the fault, queues drain and SLIs return within RTO.
- Zero duplicate or lost transactions.

## 16. Evidence and Reporting

A report must enable readers to reconstruct both the workload and the fault.

### 16.1 Configuration details

- Tools and versions;
- Java/runtime version if using a custom harness;
- Generator count;
- Workload model;
- Arrival rate/concurrency target;
- Ramp, steady, fault, and recovery durations;
- Payload, data mix, and timeouts;
- In-flight limit;
- Fault injector and fault profile.

### 16.2 Timeline

| Milestone | Event | Evidence |
|---|---|---|
| T0 | Generator warm-up | CPU, scheduler lag, achieved rate |
| T1 | Baseline starts | Offered/achieved rate, latency, errors |
| T2 | Baseline stable | Baseline marker and SLIs |
| T3 | Fault start | Fault ID, target, timestamp |
| T4 | Fault hold | Latency, errors, queues, retries, resources |
| T5 | Fault end | Fault removal confirmation |
| T6 | Recovery observation | Backlog drain, SLIs, dependency health |
| T7 | Workload stop | Final counters and generator health |
| T8 | Reconciliation | Operations, data, and side-effect checks |

### 16.3 Test conclusions

Reports must distinguish:

- **PASS:** fault created and verified; offered/achieved load valid; system criteria met.
- **FAIL:** workload valid and fault verified, yet system violated one or more criteria.
- **INVALID:** generator saturated, fault did not occur, timestamps unreliable, or environment affected out of scope.
- **INCONCLUSIVE:** an issue occurred, yet evidence is insufficient to determine behavior or final outcome.

Do not score `PASS` merely because the load generator sent enough requests if business data is wrong. Nor should you score `FAIL` against the target if the load generator itself failed to reach target load and load evidence is insufficient.

## 17. Common Pitfalls

- **Stopping load when the fault starts:** loses visibility during the critical window. Keep the workload running through fault and recovery.
- **Using a closed model for open traffic sources:** arrival rate drops automatically when responses slow, masking saturation. Match the model to actual traffic sources.
- **Confusing users/sec with requests/sec:** one session may send multiple requests or none during an interval. Measure achieved request and transaction rates.
- **Not checking generator saturation:** target looks healthy only because the generator could not produce enough load. Monitor CPU, scheduler lag, skipped arrivals, and network.
- **Emitting catch-up bursts when the scheduler lags:** requests pile up after a pause. Log and drop overdue ticks per policy.
- **Reporting only mean latency:** tail latency and timeouts are hidden. Report p50/p95/p99 and error rates.
- **Excluding timeouts from histograms:** latency appears artificially better. Report timeouts separately and use explicit denominators.
- **Overlapping fault and ramp-up:** prevents isolating root causes. Stabilize baseline before injecting faults.
- **Generating non-representative workloads:** calling only health endpoints or one hot cache key. Simulate realistic journeys and data distributions.
- **Unsynchronized clocks:** fault markers and metrics misalign. Synchronize clocks and record markers centrally.
- **Using non-idempotent write payloads:** creates unintended duplicate data. Use test IDs and idempotency keys.
- **Allowing unbounded concurrency:** saturates the generator or target. Enforce bounded in-flight counts and queues.
- **Stopping the test without removing the fault:** leaves the environment broken. Verify cleanup and health post-test.
- **Equating fault removal with recovery:** queues may remain deep and SLIs not yet restored. Continue sustaining load through the recovery window.

## 18. Completion Checklist

Before concluding that a load generator sustained a valid workload during a fault test, verify:

- [ ] Workload reflects the journeys and read/write ratios under test.
- [ ] Open or closed model matches real traffic sources.
- [ ] Offered rate, achieved rate, and completed throughput are distinguished.
- [ ] Warm-up, baseline, fault hold, recovery, and cool-down have clear markers.
- [ ] Workload is sustained across both fault and recovery windows.
- [ ] Fault injector has verified start/end timestamps and state.
- [ ] Generator enforces in-flight bounds and avoids unbounded queues.
- [ ] Generator CPU, memory, GC, network, sockets, and scheduler lag are monitored.
- [ ] Skipped/dropped arrivals and generator saturation are reported.
- [ ] Latency percentiles, timeouts, error rate, and business completion are collected.
- [ ] Coordinated omission is not masked by the load generation model.
- [ ] Workload mix, dataset, tenants, and payloads are controlled.
- [ ] Retries, queues, dependencies, and side effects are observed.
- [ ] Stop conditions and cleanup procedures are in place.
- [ ] Backlog drain, SLIs/SLOs, and recovery time are measured post-fault.
- [ ] Report includes config, timeline, metrics, reconciliation, and remaining limits.

## Conclusion

Load-generating tools must sustain representative workloads throughout baseline, fault, and recovery to reveal how a system behaves when traffic keeps arriving. Gatling Java DSL, Apache JMeter, and a Java `HttpClient` harness serve different needs, yet all must distinguish offered load from achieved load, bound concurrency, and monitor the generator itself. When the fault injector is synchronized, the workload runs uninterrupted, and latencies and backlogs are measured completely, teams can accurately evaluate degradation behavior and prove recovery times against SLIs/SLOs and RTO/RPO.
