# Finalizing JFR Reports, Regression Tests, and Operations Guides

This lab brings Java 21 performance observability techniques into a repeatable workflow: generating a representative workload, capturing Java Flight Recorder (JFR) data, analyzing events and stack traces, writing an evidence-backed report, running regression tests, and preparing an operations guide. The goal is to turn a recording into a verifiable engineering decision rather than merely attaching a `.jfr` file without explaining root cause.

The lab uses a small program that creates three scenarios: virtual threads pinned inside `synchronized` while blocking, multiple tasks contending on an explicit lock, and multiple tasks waiting on a bounded number of resource slots. This is a simulated workload for learning how to read JFR. When applying this to production, replace the simulated resource slots with real connection-pool or dependency metrics.

## 1. Deliverables to Complete

After the lab, all of the following deliverables must be present:

| Deliverable | Required Contents |
|---|---|
| JFR recording | `.jfr` file captured during a reproducible workload |
| JFR analysis | Summary, filtered events, and relevant stack traces |
| Performance report | Environment, workload, metrics, findings, root causes, and recommendations |
| Regression checks | Functional/integration tests and comparable performance measurements |
| Operations guide | How to capture recordings, inspect, store, investigate, and verify mitigations |

Do not treat a single recording file or a single latency number as a conclusion. The report must connect symptoms, measured data, stack traces, hypotheses, and post-change results.

## 2. Preparing the Java 21 Environment

The lab requires:

- JDK 21 with `javac`, `java`, `jcmd`, and `jfr` tools.
- A dedicated working directory for class files, recordings, and reports.
- Permission to attach to the JVM if using `jcmd` to start a recording on a running process.
- Sufficient disk space to retain recordings and logs.

Verify the tools:

~~~bash
java -version
javac -version
jcmd -h
jfr --version
~~~

Record the full JDK vendor and version in the report. Do not mix recordings captured on JDK 21 with conclusions based on event configurations from another JDK without explicitly noting the difference.

Create the working directory. On Linux/macOS:

~~~bash
mkdir -p build/reports/jfr
~~~

In PowerShell:

~~~powershell
New-Item -ItemType Directory -Force build/reports/jfr
~~~

## 3. Creating a Reproducible Workload

Create `JfrLab.java` with the following code. The program uses Java 21's virtual-thread-per-task executor and runs three sequential phases. Each phase prints start/end timestamps to correlate against the JFR timeline.

~~~java
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.Semaphore;
import java.util.concurrent.locks.ReentrantLock;

public final class JfrLab {
    private static final Object MONITOR = new Object();
    private static final ReentrantLock EXPLICIT_LOCK = new ReentrantLock();
    private static final Semaphore RESOURCE_SLOTS = new Semaphore(4);
    private static final int TASK_COUNT = 40;

    @FunctionalInterface
    private interface LabTask {
        void run() throws InterruptedException;
    }

    private JfrLab() {
    }

    public static void main(String[] args) throws Exception {
        System.out.println("PID=" + ProcessHandle.current().pid());
        System.out.println("JDK=" + Runtime.version());

        runPhase("PINNING", JfrLab::pinnedTask);
        runPhase("EXPLICIT_LOCK", JfrLab::explicitLockTask);
        runPhase("RESOURCE_SLOTS", JfrLab::resourceSlotTask);

        System.out.println("LAB_COMPLETE " + Instant.now());
    }

    private static void runPhase(String name, LabTask action) throws Exception {
        System.out.printf("BEGIN %s %s%n", name, Instant.now());

        try (ExecutorService executor =
                     Executors.newVirtualThreadPerTaskExecutor()) {
            List<Future<?>> futures = new ArrayList<>();

            for (int i = 0; i < TASK_COUNT; i++) {
                futures.add(executor.submit(() -> {
                    action.run();
                    return null;
                }));
            }

            for (Future<?> future : futures) {
                future.get();
            }
        }

        System.out.printf("END %s %s%n", name, Instant.now());
    }

    private static void pinnedTask() throws InterruptedException {
        synchronized (MONITOR) {
            // On JDK 21, a virtual thread can be pinned when blocking
            // inside a synchronized region.
            Thread.sleep(100);
        }
    }

    private static void explicitLockTask() throws InterruptedException {
        EXPLICIT_LOCK.lock();
        try {
            // ReentrantLock allows virtual threads to park while waiting.
            // Hold the lock while sleeping to create observable contention.
            Thread.sleep(100);
        } finally {
            EXPLICIT_LOCK.unlock();
        }
    }

    private static void resourceSlotTask() throws InterruptedException {
        RESOURCE_SLOTS.acquire();
        try {
            // Semaphore simulates a resource pool with only four slots.
            Thread.sleep(100);
        } finally {
            RESOURCE_SLOTS.release();
        }
    }
}
~~~

The three phases simulate three different types of waiting:

1. `PINNING`: a virtual thread holds an intrinsic monitor while sleeping. On Java 21, this blocking operation can pin the carrier and emit `jdk.VirtualThreadPinned` if it exceeds the threshold.
2. `EXPLICIT_LOCK`: tasks contend on the same `ReentrantLock`. Waiting tasks can park and unmount from the carrier; JFR can record `jdk.ThreadPark`.
3. `RESOURCE_SLOTS`: `Semaphore` limits concurrent resource usage to four tasks. Remaining tasks wait for permits. This is only a concurrency-limiting model, not a JDBC connection pool.

The program intentionally uses `sleep` to produce wait durations long enough for the recording. Do not use this workload as a real performance benchmark or as a production latency baseline.

This lab reproduces Java 21 pinning behavior. Starting in JDK 24, JEP 491 changes monitor handling so virtual threads can unmount when waiting in ordinary `synchronized` code; therefore, do not expect the same pinning events from the `PINNING` phase on newer JDKs. Native methods and foreign functions can still cause pinning. Always record the runtime version when comparing recordings across environments.

### Compile

On Linux/macOS:

~~~bash
mkdir -p build/classes
~~~

In PowerShell:

~~~powershell
New-Item -ItemType Directory -Force build/classes
~~~

Then compile:

~~~bash
javac --release 21 -d build/classes JfrLab.java
~~~

Inspect the class file if needed:

~~~bash
javap -verbose build/classes/JfrLab.class
~~~

Java 21 class files have major version 65.

## 4. Capturing JFR at Program Startup

The simplest approach for this lab is enabling recording at launch:

~~~bash
java -XX:StartFlightRecording=filename=build/reports/jfr/lab.jfr,settings=profile,dumponexit=true -cp build/classes JfrLab
~~~

The JVM starts recording before the workload executes and writes the file when the process exits. The `profile` configuration gathers more detail than `default`, making it suitable for bounded investigations. Recording carries overhead; do not enable `profile` recordings indefinitely on every production application by default.

If you want explicit duration control or need to capture from a running service, attach using `jcmd`. Find the PID from program logs or via:

~~~bash
jcmd -l
~~~

Start the recording:

~~~bash
jcmd <pid> JFR.start name=PracticalLab settings=profile disk=true maxage=10m maxsize=256m
~~~

Check active recordings:

~~~bash
jcmd <pid> JFR.check
~~~

Dump data to a file:

~~~bash
jcmd <pid> JFR.dump name=PracticalLab filename=build/reports/jfr/practical-lab.jfr
~~~

Once enough data is captured, stop the recording:

~~~bash
jcmd <pid> JFR.stop name=PracticalLab
~~~

`jcmd` commands must run with appropriate permissions for the target JVM process, typically the same user and same environment/container. If you use a different recording name, pass that exact name to `check`, `dump`, and `stop`.

## 5. Inspecting the Recording Before Analysis

Do not immediately open a large file in a GUI tool. First verify the file exists, has a reasonable size, and is readable:

~~~bash
jfr summary build/reports/jfr/lab.jfr
~~~

The summary shows the recording timespan, event counts by type, and general metadata. Check:

- Does the recording cover all three phases?
- Were the expected events recorded?
- Is the file too short or empty because the recording stopped too early?
- Do event counts make sense given the workload and thresholds?

If you used `jcmd`, inspect `practical-lab.jfr` instead of `lab.jfr`.

### Note on Event Thresholds

In Java 21, `jdk.VirtualThreadPinned` is enabled by default with a 20 ms threshold. Pinning events shorter than the threshold may not appear. Many other application/runtime events in `profile` also have thresholds; Oracle notes that many events are recorded only when their duration exceeds 20 ms under the corresponding configuration.

The absence of an event does not prove the phenomenon never occurred. Check recording configuration, thresholds, capture timing, and stack traces before concluding. `jdk.VirtualThreadStart` and `jdk.VirtualThreadEnd` are disabled by default; if your report needs counts of virtual threads started/ended, enable them in a custom JFR configuration before running.

## 6. Filtering Relevant Events

Print key events for quick inspection:

~~~bash
jfr print --events jdk.VirtualThreadPinned,jdk.JavaMonitorEnter,jdk.JavaMonitorWait,jdk.ThreadPark,jdk.SocketRead,jdk.SocketWrite --stack-depth 20 build/reports/jfr/lab.jfr
~~~

If machine-readable output is needed:

~~~bash
jfr print --json --events jdk.VirtualThreadPinned,jdk.JavaMonitorEnter,jdk.JavaMonitorWait,jdk.ThreadPark build/reports/jfr/lab.jfr
~~~

Avoid dumping every event to the terminal initially if a recording is large. Filter by event type and increase stack depth when more context is required.

### Reading Events by Phase

| Phase | Events/Signals to Look For | Interpretation |
|---|---|---|
| `PINNING` | `jdk.VirtualThreadPinned`, stack showing `Thread.sleep` and `synchronized` caller | Virtual thread pinned during blocking operation on JDK 21 |
| `EXPLICIT_LOCK` | `jdk.ThreadPark`, stack showing `ReentrantLock`/`AbstractQueuedSynchronizer` | Task parked waiting for explicit lock |
| `RESOURCE_SLOTS` | `jdk.ThreadPark`, stack showing `Semaphore`/`AbstractQueuedSynchronizer` | Task waiting for simulated resource slot permit |

JFR can record similar events across multiple phases. Use the `BEGIN`/`END` timestamps in stdout to map events to their corresponding phase. In real applications, add a request ID or custom JFR event with safe metadata to correlate workload operations with traces.

### Distinguishing Monitor Enter and Monitor Wait

- `jdk.JavaMonitorEnter` describes time spent waiting to enter an intrinsic monitor held by another thread.
- `jdk.JavaMonitorWait` describes time a thread waits via `Object.wait()`.
- `jdk.ThreadPark` typically relates to explicit locks and `LockSupport`-based concurrency primitives.
- `jdk.VirtualThreadPinned` records only cases where a virtual thread is pinned longer than the threshold; it is not a general metric for all lock contention.

Do not lump these events into a single "lock time" metric. Each event describes a different waiting mechanism.

## 7. Analyzing with JDK Mission Control

Open the JFR file in a version of JDK Mission Control (JMC) compatible with the recording. Start from overview pages and drill into events:

1. Confirm the time range and runtime version.
2. Review CPU load, execution samples, and garbage collection.
3. Filter `Virtual Thread Pinned` to find long durations and stack traces.
4. Filter `Java Monitor Enter` to identify monitor contention.
5. Filter `Thread Park` to locate explicit locks, semaphores, or queue waits.
6. Check `Socket Read`/`Write` when slow network dependencies are suspected.
7. Correlate timestamps with application logs and workload phases.

During analysis, prioritize total wait time and repetition frequency along request paths. A single long event is not necessarily the main bottleneck; many short recurring events on a hot path can equally degrade throughput.

## 8. Finalizing the JFR Report

A report should answer five questions: what happened, when it happened, what evidence supports the conclusion, what change is proposed, and what the post-change results look like.

### Report Template

~~~markdown
# Performance Report: <service or workload name>

## 1. Summary
- Symptoms:
- User impact:
- Confirmed root cause:
- Recommended action:

## 2. Environment
- JDK vendor/version:
- OS/container and CPU limit:
- Heap/JVM flags:
- Build/commit:
- Dependency versions:

## 3. Workload
- Scenario:
- Request/task count:
- Concurrency:
- Warm-up:
- Measurement duration:
- Input data:

## 4. Results
| Metric | Baseline | Candidate | Change |
|---|---:|---:|---:|
| Throughput | | | |
| p50 latency | | | |
| p95 latency | | | |
| p99 latency | | | |
| Error rate | | | |
| CPU utilization | | | |
| Allocation rate | | | |
| GC pause | | | |

## 5. JFR Evidence
| Event | Count | Total duration | Stack/request path |
|---|---:|---:|---|
| jdk.VirtualThreadPinned | | | |
| jdk.JavaMonitorEnter | | | |
| jdk.ThreadPark | | | |
| jdk.SocketRead | | | |

## 6. Analysis
- Observations:
- Hypotheses:
- Confirming/refuting evidence:
- Primary bottleneck:
- Unknowns / open factors:

## 7. Changes
- Code/config changes:
- Risks:
- Rollback plan:

## 8. Regression Checks
- Functional tests:
- Integration tests:
- Performance workload:
- Baseline/candidate results:
- Conclusion:

## 9. Operations
- Dashboards/alerts:
- JFR capture commands:
- Recording storage location:
- Owner:
- Retention period:
~~~

Never fill in fabricated numbers. If a metric was not recorded, write "not collected" and explain why; do not infer metrics from stack traces.

### Writing an Evidence-Backed Conclusion

A well-structured conclusion follows this pattern:

> In workload X at commit Y, p99 latency increased from A to B. The recording shows event Z occurred N times for a total duration D; stack traces concentrate at method M. After applying change C and re-running the identical workload, results reached E and event Z dropped to F. This conclusion is scoped to the measured configuration and load.

Do not write "JFR proves the database is slow" if the recording only shows threads waiting on sockets. Correlate database metrics, query durations, connection pools, and network behavior to identify which side caused the delay.

## 9. Designing Regression Tests

Regression testing serves two distinct goals:

- **Functional regression:** ensure optimization changes do not break correctness, ordering, transactions, concurrency, or error handling.
- **Performance regression:** detect drops in throughput, increases in latency, higher CPU/allocation, or longer resource wait times.

Do not use JFR event counts as functional test assertions. JFR helps diagnose causes; tests verify contracts and performance thresholds at the right layer.

### Layer 1: Unit Tests

Verify logic independent of wall-clock timing:

- Business results are correct for representative inputs and edge cases.
- Shared data remains consistent across concurrent tasks.
- Semaphores/locks are always released in `finally` on both success and failure.
- Exceptions and cancellations propagate and are observed properly.
- No connections or resources remain held after operations finish.

Example testing concurrency limits and guaranteeing every permit is returned. This tests a semaphore gate; for a real connection pool, also check pool metrics and JDBC connection lifecycles:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.Semaphore;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class ResourceGateTest {
    @Test
    void respectsConcurrencyLimitAndReturnsEveryPermit() throws Exception {
        int limit = 3;
        Semaphore slots = new Semaphore(limit);
        AtomicInteger active = new AtomicInteger();
        AtomicInteger peak = new AtomicInteger();

        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            List<Future<?>> futures = new ArrayList<>();

            for (int i = 0; i < 20; i++) {
                futures.add(executor.submit(() -> {
                    slots.acquire();
                    try {
                        int current = active.incrementAndGet();
                        peak.accumulateAndGet(current, Math::max);
                        Thread.sleep(20);
                    } finally {
                        active.decrementAndGet();
                        slots.release();
                    }
                    return null;
                }));
            }

            for (Future<?> future : futures) {
                future.get();
            }
        }

        assertTrue(peak.get() <= limit);
        assertEquals(limit, slots.availablePermits());
    }
}
~~~

This test does not assert that execution completes faster than a fixed wall-clock number. It verifies two meaningful invariants: concurrency never exceeds the limit, and every permit is returned once all tasks finish.

### Layer 2: Integration Tests

Run against real dependencies or equivalent environments:

- Databases, connection pools, transactions, and queries.
- HTTP clients with timeouts and properly closed response bodies.
- Queues/brokers and concurrency limits.
- Executor shutdown and handling of in-flight requests.

Tests should create their own data, enforce timeouts, clean up resources, and not depend on execution order. If tests run in parallel, isolate schemas, tenants, or namespaces.

### Layer 3: Performance Regression Workload

Select a representative workload with:

- Normal load, expected peak load, and a controlled overload level.
- Request ratios across endpoints or operations.
- Payloads and data distributions resembling production.
- Sufficient warm-up for JIT and connection pools to stabilize.
- Measurement duration long enough to smooth short fluctuations.
- Identical JDK, CPU, heap, container limits, and dependencies across comparisons.

Measure throughput, p50/p95/p99 latency, error rate, CPU, allocation, GC, queue wait, connection acquisition time, and relevant JFR events.

## 10. Comparing Baseline and Candidate

Comparison workflow:

1. Pick a known-good baseline commit and a candidate commit containing the changes.
2. Use the same JDK 21 vendor/version, JVM flags, heap, CPU limits, and dependencies.
3. Use the same dataset, workload profile, concurrency, and duration.
4. Warm up before starting measurements.
5. Execute multiple independent runs and record each run's results.
6. Capture JFR for baseline and candidate with identical settings.
7. Compare latency percentiles, throughput, errors, and resource usage; never compare averages alone.
8. Inspect JFR to explain significant differences rather than substituting recordings for load-test metrics.

A comparison table you can use:

| Metric | Baseline | Candidate | Project Threshold | Outcome |
|---|---:|---:|---:|---|
| Throughput | | | | |
| p95 latency | | | | |
| p99 latency | | | | |
| Error rate | | | | |
| CPU per request | | | | |
| Allocation per request | | | | |
| Pool acquisition p95 | | | | |
| Pinning total duration | | | | |

Acceptance thresholds must be grounded in SLOs, measured variance, and system characteristics. Do not apply a single arbitrary regression percentage across every service. On shared CI runners, latency can fluctuate due to noisy neighbors; run strict performance gates on dedicated runners or controlled load environments.

### When Microbenchmarks Are Needed

If a change targets a single method or small algorithm, use the Java Microbenchmark Harness (JMH) instead of writing manual timing loops. JMH handles warm-up, forking, measurement iterations, and JIT optimizations far better than ad-hoc tests.

Microbenchmarks do not replace service load tests. A faster method will not necessarily speed up requests if the bottleneck sits in the database, network, or connection pool.

## 11. Integrating Regression Checks into CI

Structure pipelines by cost:

| Job | When Run | Contents |
|---|---|---|
| Compile + unit tests | Every pull request | Java 21 compilation and logic tests |
| Integration tests | Every pull request or per policy | Database, HTTP, messaging, resource lifecycle |
| Performance smoke | Critical pull requests or nightly | Short workload catching major regressions |
| Full performance comparison | Nightly/release candidate | Multiple runs, representative load, JFR, and report |
| Production observation | Post-deploy | Monitor latency, errors, saturation, and JFR as needed |

CI should archive:

- Test reports and JDK/build version logs.
- Baseline/candidate metrics in a comparable format.
- JFR recordings when needed for investigation.
- Commit, build ID, workload config, and artifact checksum.

Do not fail standard CI jobs merely because a single JFR event occurred. Use stable metrics and SLOs as gates; use JFR to diagnose the cause of regressions.

## 12. Incident Operations Guide

### When Latency Spikes

1. Record the start time, affected endpoints, p95/p99, and error rate.
2. Check traffic, CPU, heap/GC, and dependency latencies.
3. Capture a JFR recording bounded in duration and size.
4. Capture a thread dump including virtual threads if the app uses virtual threads.
5. Inspect pinning, monitor waits, thread parks, and socket I/O.
6. Check pool metrics: active, idle, pending, acquisition time, and timeouts.
7. Correlate stack traces with request paths and sanitized trace IDs.
8. Test a small-scoped change in a safe environment and compare against baseline.

### Essential Operational Commands

List JVMs:

~~~bash
jcmd -l
~~~

Check recordings:

~~~bash
jcmd <pid> JFR.check
~~~

Start a short recording:

~~~bash
jcmd <pid> JFR.start name=Incident settings=profile duration=2m filename=incident.jfr
~~~

Summarize and filter events:

~~~bash
jfr summary incident.jfr
jfr print --events jdk.VirtualThreadPinned,jdk.JavaMonitorEnter,jdk.JavaMonitorWait,jdk.ThreadPark,jdk.SocketRead,jdk.SocketWrite incident.jfr
~~~

Capture a thread dump including virtual threads on JDK 21:

~~~bash
jcmd <pid> Thread.dump_to_file -format=text threads.txt
~~~

Recording commands can run in production if attach permissions, operational policies, and resource headroom allow. Choose suitable durations and sizes; avoid running multiple heavy profile recordings concurrently while the system is already overloaded.

## 13. Evidence-Based Incident Response Guide

| Evidence | What to Verify | Initial Remediation Direction |
|---|---|---|
| Prolonged `VirtualThreadPinned` on Java 21 | Does the stack block inside `synchronized` or a native/foreign call? | Narrow the `synchronized` region; consider an explicit lock or appropriate non-blocking API |
| Rising `JavaMonitorEnter` | Are multiple requests contending on the same monitor? | Reduce lock hold time, partition data, or reduce shared mutable state |
| Rising `ThreadPark` | Are threads waiting on locks, semaphores, queues, or pools? | Identify the owner and metrics of the corresponding resource |
| Prolonged `SocketRead`/`SocketWrite` | Is it the dependency, network, or timeout? | Cross-check downstream latency, timeouts, retries, and connection reuse |
| Pool active at max with growing pending | Are connections held long, leaked, or is the DB overloaded? | Check usage duration, leak detection, queries/transactions, and DB capacity |
| CPU execution samples concentrated in one method | Compute hot path or non-progressing loop? | Profile the method, algorithm, allocations, and input data |

Do not raise carrier counts, connection pool sizes, or timeouts merely to mask symptoms. First identify the constrained resource and evaluate the consequences of raising that limit.

## 14. Handling Recordings Safely

JFR recordings can contain internal class/package names, thread names, stack traces, endpoints, file paths, and operational metadata. Treat recordings as internal diagnostic data:

- Store them in locations with restricted access.
- Never commit recordings to repositories or package them into application artifacts.
- Never upload recordings to public tickets or external services without review.
- Enforce retention and deletion periods per incident/data retention policies.
- Attach build ID, timestamp, JDK, and workload metadata to maintain traceability.
- Before sharing, strip unnecessary events with appropriate tools and inspect the output file.

The JDK provides `jfr scrub` to filter events, categories, or threads in a recording. Scrubbing reduces the data shared, but it is not a guarantee that all sensitive information is automatically removed from remaining event contents.

## 15. Service Operations Guide Template

Each service should maintain a concise guide, using a template like:

~~~markdown
# Operations Guide: <service>

## Runtime
- JDK vendor/version:
- JVM flags:
- Container CPU/memory:
- JFR policy:

## SLOs and Dashboards
- Availability:
- p95/p99 latency:
- Throughput:
- Error rate:
- CPU/GC:
- Connection pool:

## During a Latency Regression
1. Confirm start time and affected endpoints.
2. Check dashboards and dependencies.
3. Capture JFR for the prescribed duration.
4. Capture a thread dump if necessary.
5. Cross-check pool/DB/network metrics.
6. Save the report and decide on mitigation.

## Diagnostic Commands
- jcmd -l
- jcmd <pid> JFR.check
- jcmd <pid> JFR.start ...
- jfr summary ...
- jfr print ...
- jcmd <pid> Thread.dump_to_file ...

## Mitigation and Rollback
- Toggleable changes / feature flags:
- Approvers:
- Rollback criteria:
- Recovery verification steps:

## Artifacts and Data
- Recording storage location:
- Access permissions:
- Retention:
- Owner:
~~~

Fill in real service values—never leave placeholders in published operational documentation. Commands must be tested in staging or an environment with equivalent permissions before entering production runbooks.

## 16. Lab Completion Criteria

- [ ] Lab program compiles with `javac --release 21`.
- [ ] Recording covers all three workload phases.
- [ ] `jfr summary` successfully reads the recording file.
- [ ] Filtered pinning, monitor/park events and correlated timestamps.
- [ ] Report states JDK, workload, events, stacks, and scope limitations.
- [ ] Functional/integration regression checks are defined.
- [ ] Baseline/candidate measured under comparable conditions.
- [ ] Performance gate thresholds grounded in SLOs and environment variance.
- [ ] Operations guide includes capture, analysis, security, and rollback procedures.
- [ ] Recordings and reports are stored appropriately with owner and retention.

## 17. Summary

A complete JFR reporting workflow starts with a reproducible workload and a recording with explicit duration and settings, followed by filtering events and reading stack traces in context. The report must link JFR data with latency, throughput, error rates, and dependency metrics, clearly separating confirmed findings from hypotheses.

Regression testing should keep functional correctness, integration behavior, and performance trends as distinct layers. Compare baseline against candidate on identical runtimes and workloads, use SLOs as acceptance criteria, and rely on JFR to explain root causes. Finally, the operations guide must equip on-call engineers to capture recordings, protect sensitive data, locate bottlenecks, validate mitigations, and execute rollbacks.

## References

- [Oracle Java 21 — Troubleshoot Performance Issues Using Flight Recorder](https://docs.oracle.com/en/java/javase/21/troubleshoot/troubleshoot-performance-issues-using-jfr.html) — event durations, monitor wait, thread park, sleep, and I/O.
- [Oracle Java 21 — Virtual Threads](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html) — JFR events for virtual threads, pinning threshold, and diagnostic tools.
- [Java SE 21 — jcmd](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html) — starting, checking, dumping, and stopping JFR recordings in running JVMs.
- [Java SE 21 — jfr command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jfr.html) — summarizing, printing, viewing, inspecting metadata, and scrubbing recordings.
- [Java SE 21 — JFR API](https://docs.oracle.com/en/java/javase/21/docs/api/jdk.jfr/module-summary.html) — Java API for recording and configuring events.
- [JEP 491: Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491) — monitor pinning changes starting in JDK 24.
- [OpenJDK JMH](https://openjdk.org/projects/code-tools/jmh/) — microbenchmarking tool for the JVM.
