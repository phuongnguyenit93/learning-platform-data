# Controlling Coordinated Omission When the Load Generator Also Slows Down

A Java engineering team benchmarks a NoSQL cluster by running 100 concurrent workers. Each worker sends a new query **right after** the previous query finishes. When the database is healthy, each query takes 10 ms; the report shows around 10,000 queries/second. When the database becomes overloaded, response time climbs to 1 second. At that point, the 100 workers only send around 100 queries/second. Measurement may still record most requests completing fairly quickly during part of a run, or report misleading percentiles whenever congested periods yield far fewer samples.

The problem lies in a feedback loop: **a slow system slows down the load generator itself, and a slowed generator lowers the request load hitting the system**. Requests that should have arrived while the system was stalled are never sent, nor do they accrue wait times in the latency histogram. This is a form of **coordinated omission (CO)**—omitting part of waiting time and latency because request scheduling depends on prior response progress or generator execution capacity.

This lesson belongs to **NoSQL Database → Performance and Benchmarking**, focusing on avoiding **omitted latency when the load generator itself stalls**. We will distinguish closed-loop vs. open-loop models, design response-independent arrival schedules, capture planned/dispatch/completion timestamps, manage generator backlogs and dropped attempts, interpret histograms and percentiles accurately, evaluate coordinated-omission correction, check Java generator health, and measure NoSQL behavior under overload.

> **Principle:** To know how a system behaves under an **expected arrival load**, you must track how many requests were **scheduled, actually sent, completed, failed, and impossible to send**. Never measure only the latency of completed requests while the load generator throttles itself down. A pretty p99 means nothing if actual send rate fell short of target or the generator froze right when the database was slowest.

> **Scope:** This lesson uses mathematical models, Java 21, and hypothetical benchmark examples for illustration. Not every load-testing tool shares identical scheduling, clock, or histogram semantics. Before making capacity decisions from any measurement, verify how your specific tool and version handle **arrival generation, timestamping, timeout accounting, retry accounting, and generator saturation**.

## 1. An Experiment That Looks Right Yet Misleads

Consider a Java test loop:

~~~~java
while (running) {
    long started = System.nanoTime();
    repository.readOneKey();
    long completed = System.nanoTime();

    latencyRecorder.record(completed - started);
}
~~~~

Running across many threads, this code appears to measure each read accurately. However, **when the next request starts depends on when the previous request completed**.

### 1.1. When NoSQL Responds Quickly

Each worker takes 10 ms/request:

~~~~text
Worker A: [req 10ms][req 10ms][req 10ms][req 10ms]...
Worker B: [req 10ms][req 10ms][req 10ms][req 10ms]...
~~~~

With 100 workers, ideal throughput approaches:

\[
\frac{100}{0.010}=10{,}000\ \text{requests/s}
\]

Assuming busy workers and ignoring overhead.

### 1.2. When NoSQL Slows Down

Each request takes 1 second:

~~~~text
Worker A: [-------------- request 1 s --------------] next
Worker B: [-------------- request 1 s --------------] next
~~~~

With the same 100 workers, ideal throughput drops to:

\[
\frac{100}{1}=100\ \text{requests/s}
\]

The system is **no longer receiving 10,000 requests/s**; the test throttled itself down with latency. If production truly sees 10,000 independent arrivals/s, this run does not measure the system's response to that offered load.

### 1.3. Why Can the Latency Histogram Mislead?

When the system slows down, each worker holds onto a single slow request and stops issuing others. Moments that should have accumulated arrivals and queuing fail to emit new samples. The fraction of samples captured during congestion shrinks; aggregate percentiles can become dominated by healthy intervals.

Not every closed-loop run hides high latency: an in-flight slow request still records 1 second if it completes and is logged cleanly. The flaw is that **sample distribution and offered load diverge from the workload you meant to test**, not that the stopwatch itself mismeasures single requests.

## 2. What Exactly Is Coordinated Omission?

**Coordinated omission** occurs when latency collection skips waiting intervals or modeled arrivals because emitting or measuring a new request depends on prior completion or suffers generator/scheduler stalls.

It commonly appears in:
- Closed-loop benchmarks with a fixed worker or connection count.
- A "fixed-RPS" generator whose tick scheduler stalls.
- Exhausted generator thread pools failing to dispatch logical attempts on time.
- Measuring only from actual wire send, omitting generator queue wait time.
- Recording only successful latencies while dropping timeouts, drops, or shed requests.
- Scripts sleeping after each response instead of aligning to absolute target timestamps.
- Client drivers applying internal backpressure silently without reporting offered vs. achieved rates.
- Benchmarks focusing solely on completed ops while leaving huge in-flight backlogs uncounted at shutdown.

### 2.1. CO Does Not Mean the Server Lied

Each dispatched request might genuinely have taken 10 ms by the client's stopwatch. Yet if 1,000 logical arrivals were skipped while the generator paused, the histogram of **only dispatched requests** cannot represent the experience of the full modeled workload.

### 2.2. CO Is Not a Bug in Percentile Math

Computing p99 accurately over collected samples solves nothing if the sample set:
- Misses requests during congested periods.
- Excludes requests that never completed.
- Omits pre-dispatch queuing delay.
- Was throttled by the load generator itself.
- Miscounts retry attempts.

**With the wrong sample set, exact percentile math still answers the wrong question.**

### 2.3. CO Differs from Clock Errors

Several issues can happen together:
- Clock skew between generator and database hosts.
- Coarse timer resolution.
- GC pauses delaying schedulers.
- CPU contention delaying timestamp capture.
- Coordinated omission from failing to generate logical arrivals.

Distinguish them clearly during diagnosis.

### 2.4. Real Clients Can Exhibit Closed-Loop Behavior Too

A human user usually waits for the UI to finish one action before clicking the next; that is legitimate **closed-loop user behavior** for certain models. When your goal is simulating exactly those sequential users, closed-loop is not inherently "wrong."

CO becomes a bug when you want latency under an **independent arrival workload** or an SLO under fixed external traffic, yet rely on closed-loop numbers to claim the system sustains fixed RPS.

## 3. Closed-Loop vs. Open-Loop

| Property | Closed-Loop | Schedule-Based Open-Loop |
| --- | --- | --- |
| Emitting next request | After response / think time | On an arrival schedule independent of responses |
| In-flight concurrency | Bounded by workers/users | Can grow as latency climbs |
| Offered rate when backend slows | Usually drops | Maintains target arrival schedule |
| Analogous real behavior | Sequential users, stateful UI flows | External arrivals, large population of independent clients |
| Measurement risk | CO if used to claim fixed-arrival capacity | Generator saturation/drops if under-provisioned |
| What to measure | Concurrency, think time, achieved RPS | Scheduled, sent, completed, rejected, lag |
| When to use | Causal interactive sessions | Measuring resilience against controlled arrival rates |

### 3.1. Closed-Loop Is Not Always Wrong

Consider a workflow:
1. User searches for rooms.
2. Waits for results.
3. Selects a room.
4. Waits for booking draft.
5. Confirms booking.

Steps have **causal dependencies**: you cannot confirm before receiving the draft. A closed-loop virtual user models that session accurately. Yet if 100,000 independent users start searches at 09:00, launching those workflows follows an open arrival schedule—a separate concern.

### 3.2. True Open-Loop

A generator targeting 2,000 requests/s:
- Creates one **logical scheduled arrival** every 0.5 ms regardless of whether prior requests completed.
- If capacity to dispatch runs short, it **records a capacity shortfall** instead of stretching the schedule and calling it 2,000 RPS.
- Separately tracks logical arrivals, attempts, completions, and outcomes.

### 3.3. Open-Loop Can Still Suffer CO

If an "open-loop" scheduler suffers a 2-second GC pause, it fails to fire scheduled ticks during the freeze. Measuring only requests dispatched after the pause omits all logical arrivals missed during the stall.

Thus, a tool labeled "constant throughput / open-loop" is not automatically safe. Verify how it handles **late schedule ticks** and **dropped/missed arrivals**.

## 4. Three Minimum Timestamps

For each logical attempt \(i\), separate:

- \(S_i\): **scheduledArrivalAt** — when the workload model expects the request to arrive.
- \(D_i\): **actualDispatchAt** — when the client actually submits the request into transport/driver.
- \(C_i\): **completedAt** — when a result, error, or timeout is recorded.

Using the same monotonic clock inside the generator:

\[
L_{\text{scheduler},i} = \max(0,D_i-S_i)
\]

\[
L_{\text{dispatch-to-completion},i} = C_i-D_i
\]

\[
L_{\text{schedule-to-completion},i} = C_i-S_i
\]

In the standard case \(S_i \le D_i \le C_i\):

\[
L_{\text{schedule-to-completion}} =
L_{\text{scheduler}} +
L_{\text{dispatch-to-completion}}
\]

### 4.1. Each Metric Answers a Different Question

| Measurement | What It Answers |
| --- | --- |
| Scheduler lag | Did the generator stay on schedule? |
| Dispatch-to-completion latency | How long did a sent attempt wait for a response from the client's view? |
| Schedule-to-completion latency | How long did a logical scheduled arrival wait overall? |
| Service-side processing time | How long did the database spend internally? |
| Pool acquisition wait | How long did the request wait for a pooled connection? |
| Queueing before send | How long was it queued in the generator/app before transport? |

These three timestamps alone may not capture every proxy, queue, or downstream retry hop. Yet they prevent the classic blunder: **erasing generator slowdown time completely**.

### 4.2. A Clear Timeline

~~~~text
Time axis (ms)
0                    30                 120           170
|--------------------|------------------|-------------|
Scheduled S=0        Dispatch D=30      DB result     Completed C=170
                     ^                   ^             ^
                     queue/scheduler lag DB work       callback observed

Scheduler lag:       30 ms
Dispatch->completion:140 ms
Scheduled->completion:170 ms
~~~~

Measuring only from \(D\) reports 140 ms and erases 30 ms of pre-dispatch delay. For an SLA anchored to scheduled workload arrivals, 170 ms is the metric to evaluate.

### 4.3. Scheduled Time Is a Workload Assumption

A scheduled attempt that never reached NoSQL has no **measured server latency**. If the generator overloads and fails to dispatch:
- Never fabricate real response latencies.
- Log a missed or dropped arrival.
- Report it as load-generation failure—or apply a clearly labeled analytical correction method if modeling hypothetical queue latency.

### 4.4. Use a Monotonic Clock Instead of Wall-Clock Time

Inside a single JVM, use `System.nanoTime()` for elapsed intervals:
- Prevents NTP or wall-clock adjustments from causing negative or jumping durations.
- Never compare `System.nanoTime()` across separate processes or machines.
- Record UTC timestamps separately to align logs/traces, never subtracting raw wall-clocks across two machines as precise latency.

For server-side timings, use spans/traces with proper clock semantics or measure each hop locally.

## 5. A Calculation Showing Missing Samples

Suppose the target is 1,000 scheduled arrivals/s—one arrival every 1 ms. An incident stalls the generator or database for 2 seconds.

Planned arrivals during that stall:

\[
N_{\text{planned}}=1{,}000\times2=2{,}000
\]

If the generator blocks on one stuck synchronous call and **never schedules the remaining 1,999 arrivals**, the histogram captures zero latency samples for those 1,999 logical requests.

### 5.1. What Happens to p99?

A 10-second run collects:
- Thousands of 5–10 ms samples when healthy.
- One or very few slow samples from blocked workers.
- Zero samples for thousands of expected arrivals during the freeze.

Observed sample p99 can remain misleadingly low when slow samples form a tiny share, even though a system receiving 1,000 independent arrivals/s would have queued or dropped massive traffic. You cannot conclude from that p99 that the system handles 1,000 independent arrivals/s.

### 5.2. There Is No Single "True" p99 Without Defining the Workload

Clarify:
- Are arrivals defined at request, transaction, or session granularity?
- Should requests queue during server congestion?
- Should requests past deadline be dropped or retried?
- Do clients honor backpressure?
- Do individual users have think times or causal steps?

Only then is the target latency distribution well-defined.

## 6. Offered Load, Achieved Throughput, and Completion Rate

Track at least three numbers:

- **Planned/Offered load:** logical arrivals scheduled by the workload model.
- **Attempted/sent load:** requests actually submitted to client transport/drivers.
- **Completed load:** requests reaching a terminal outcome inside the measurement window.

Also track:
- Dropped before send.
- Rejected by admission control.
- Timed out.
- Failed.
- Still in flight.
- Retried.
- Cancelled.

### 6.1. Formulas

Over test window duration \(T\):

\[
\lambda_{\text{planned}}=\frac{N_{\text{scheduled}}}{T}
\]

\[
\lambda_{\text{sent}}=\frac{N_{\text{sent}}}{T}
\]

\[
\lambda_{\text{completed}}=\frac{N_{\text{completed}}}{T}
\]

\[
R_{\text{delivery}}=\frac{N_{\text{sent}}}{N_{\text{scheduled}}}
\]

If planned=10,000/s while sent=2,000/s:
- Never call that run a valid 10,000 RPS test.
- Report that the generator failed to deliver 80% of logical arrivals.
- Fix generator capacity before drawing conclusions about the database at 10,000 offered RPS.

### 6.2. Completed May Lag Sent in Short Windows

Requests still in flight at window end leave completion rate below send rate during overload. Stopping collection while ignoring pending items:
- Drops the slowest in-flight requests from the latency histogram.
- Makes p99 artificially optimistic.

Either run a drain window or account for remaining in-flight items as incomplete/timed-out per test contract.

### 6.3. What Do Retries Do to Offered Load?

One logical request can spawn three physical attempts:

~~~~text
Logical request R-901
    attempt #1 -> timeout
    attempt #2 -> retry
    attempt #3 -> success
~~~~

Reports must separate:
- Logical arrivals.
- Physical attempts.
- Successful logical requests.
- Retry amplification.
- End-to-end logical latency from the initial scheduled time to the final outcome.

Measuring only attempt #3 discards all waiting across attempts #1 and #2.

## 7. A Complete Result Record Model

A complete event record might contain:

~~~~json
{
  "runId": "nosql-load-459",
  "logicalRequestId": "req-000091",
  "attemptId": "req-000091-1",
  "operation": "GET_BOOKING",
  "tenantClass": "standard",
  "keyDistribution": "zipfian",
  "scheduledOffsetMicros": 91000,
  "dispatchOffsetMicros": 95000,
  "completionOffsetMicros": 220000,
  "outcome": "SUCCESS",
  "httpOrDriverError": null,
  "retryIndex": 0,
  "partitionClass": "hot",
  "bytesReceived": 421
}
~~~~

Include `runId` and a consistent clock origin. Offsets are measured from monotonic start inside **the same process**—never use them as cross-machine UTC timestamps.

### 7.1. Outcome Categories

| Outcome | Meaning | Has Dispatch Latency? |
| --- | --- | --- |
| `SUCCESS` | Request dispatched and received valid result | Yes |
| `DB_ERROR` | Request dispatched, source returned error | Yes |
| `CLIENT_TIMEOUT` | Dispatched, client deadline expired | Elapsed-to-timeout; final server outcome unknown |
| `REJECTED` | Admission/pool/client refused submission | May have only scheduled-to-reject |
| `SCHEDULE_MISSED` | Schedule tick passed before generator could fire | No measured service latency |
| `DROPPED_BY_GENERATOR` | Generator intentionally shed the arrival | No measured service latency |
| `CANCELLED` | Logical request cancelled | Record elapsed-to-cancel and reason |
| `STILL_IN_FLIGHT` | No terminal outcome at snapshot | Never exclude silently from counters |
| `RETRY_SCHEDULED` | Another physical attempt will follow | Not a logical completion yet |

### 7.2. Never Mix Outcomes Into One Blind Latency Metric

The p99 of **successful requests** is useful only alongside:
- Success rate.
- Deadline-miss rate.
- Error rate.
- Drop/reject rate.
- Achieved load.
- In-flight count.

If 99% of requests are dropped, the p99 of the remaining 1% successes can look tiny while the overall SLO fails completely.

### 7.3. Timeouts Are Censored Data

If a request times out at 1 second:
- We know it **did not complete validly within 1 second**.
- We do not know how long it would have taken if allowed to finish.
- Do not log timeouts as clean 1-second successes and treat the percentile as complete.
- Track timeout counts and duration-to-timeout explicitly, centering SLOs on success-within-deadline.
- With distributed tracing, eventual server completion can be analyzed separately.

## 8. Which Latency Boundary Should You Measure?

Different questions demand different boundaries:

1. **Transport latency:** wire dispatch to callback receipt.
2. **Logical arrival-to-outcome:** workload scheduled time to terminal outcome.
3. **End-user workflow latency:** user action to business workflow completion.
4. **Server processing latency:** server receipt/dispatch to server finish.
5. **Queue waiting time:** wait time before server or driver execution starts.

Pick the boundary matching the question—never substitute one metric for all five.

### 8.1. An Ideal Summary Table

| Metric | Distribution to Report |
| --- | --- |
| Planned-to-dispatch lag | p50/p95/p99/max |
| Dispatch-to-completion success latency | p50/p95/p99/p99.9 |
| Planned-to-terminal success latency | p50/p95/p99/p99.9 |
| Deadline misses | Count/rate including timeouts/drops/rejects per contract |
| Actual source response latency | p50/p95/p99 and errors |
| Generator CPU/scheduler delay | Resource saturation and tick lag |
| Offered/sent/completed | RPS over short windows |

### 8.2. Latency Does Not Cover Requests Never Sent

Never fabricate schedule-to-completion latency for `SCHEDULE_MISSED` events. That is why a **separate schedule-coverage metric** is mandatory.

### 8.3. Measuring at the Wrong Boundary

Suppose connection pool wait takes 300 ms and the database query takes 20 ms:
- A driver timing only network send→response reports 20 ms.
- The API caller experiences 320 ms.
- A generator timing from before pool acquisition captures the full delay.
- Measuring "database service time" alone may answer a narrow DB question, yet it hides user-visible latency.

## 9. Histograms, Percentiles, and Window Selection

A histogram groups latency samples into buckets defined by configured resolution and upper bounds.

### 9.1. Percentiles

- p50: 50% of samples fall at or below this value.
- p95: 95%.
- p99: 99%.
- p99.9: 99.9%.

Never average per-node p99s and call the result cluster-wide p99; merge **compatible histograms/distributions** properly with weights, or aggregate raw samples.

### 9.2. Why Averages Fall Short

Consider a system with:
- 99% of requests at 5 ms.
- 1% of requests at 2,000 ms.

Mean latency is ~24.95 ms, whereas p99 and p99.9 expose the critical tail. If 2-second stalls get skipped via CO, both averages and tails look falsely clean.

### 9.3. Never Mix Three Distinct Latencies in One Histogram

A histogram of successful dispatch→completion, a histogram of scheduled→completion, and a synthetically corrected histogram measure **different quantities**.

Name them distinctly:
- `observed_success_latency_us`
- `scheduled_success_latency_us`
- `generator_schedule_lag_us`
- `corrected_latency_estimate_us`
- `timeout_or_drop_count`

### 9.4. Window Duration

A single full-run p99 can mask a severe 2-second overload spike. Report:
- Per-second offered, completed, and error rates.
- Short sliding-window p99.
- Per-stage histograms.
- Worst window metrics.
- Full-run distribution clearly excluding/marking warm-up and cool-down.

Never claim SLO compliance from a percentile computed over a handful of samples; report sample counts and statistical confidence.

### 9.5. Histogram Bounds and Precision

If a recorder caps at 1 second:
- A 5-second response may clamp, throw, or drop silently.
- Tools differ in auto-resizing or overflow handling.
- Tail SLOs require high dynamic range and explicit overflow counters.
- Keep units (microseconds vs. nanoseconds) consistent everywhere.

## 10. Applying Histogram Correction for Coordinated Omission

Libraries like **HdrHistogram** offer APIs to **estimate** omitted samples assuming a constant arrival interval, via methods named around *correctForCoordinatedOmission* or *recordValueWithExpectedInterval*.

### 10.1. Core Idea

Suppose one measured request took 1,000 ms when the workload expected one arrival every 10 ms. Correction models that stalled period by injecting inferred delays approximating:

~~~~text
1000 ms
 990 ms
 980 ms
 ...
  20 ms
  10 ms
~~~~

These are **synthetic inferred samples**, not requests actually dispatched to the database.

### 10.2. HdrHistogram Illustrative Code

~~~~java
import org.HdrHistogram.Histogram;

public final class CorrectionIllustration {
    public static void main(String[] args) {
        long maxMicros = 60_000_000L; // 60 seconds
        long expectedIntervalMicros = 10_000L; // 10 ms

        Histogram observed = new Histogram(maxMicros, 3);

        // One real sample: request took 1 second.
        observed.recordValue(1_000_000L);

        Histogram estimated = observed
                .copyCorrectedForCoordinatedOmission(
                        expectedIntervalMicros
                );

        System.out.println("observed count=" +
                observed.getTotalCount());
        System.out.println("estimated count=" +
                estimated.getTotalCount());
    }
}
~~~~

This snippet uses an external library beyond the JDK; verify exact method names and semantics in your library version. The code illustrates the calculation conceptually rather than running a benchmark.

### 10.3. When Is Correction Useful?

Useful when:
- You know the exact constant expected arrival interval.
- You cannot directly instrument every missed scheduled arrival.
- You want a **supplementary tail estimate** alongside raw observations.
- Assumptions are disclosed transparently without claiming inferred counts are physical requests.

### 10.4. What Correction Cannot Do

- It cannot know how the server would actually have handled omitted requests.
- It cannot reconstruct real queue policies, drop rules, connection limits, or operation mixes.
- It does not fix a generator failing to hit offered RPS.
- It cannot distinguish strong vs. eventual reads or hot-key skew without metadata.
- It does not conjure events the generator never emitted.
- It does not generate true timeout/error outcomes.
- It does not replace capturing scheduled arrival and dispatch timestamps.
- It fits poorly with bursty, Poisson, or dependency-driven traffic.
- It can double-count delays if applied to a histogram that already measured queue wait from `scheduledAt`.

**Correction is an analytical model built on assumptions—not proof that measurements are accurate.**

### 10.5. Report Both Histograms Separately

~~~~text
observed_dispatch_latency:
    measured attempts only

scheduled_end_to_end_latency:
    observed for attempts actually scheduled and dispatched

corrected_estimate:
    synthetic inferred samples under expected-interval model
~~~~

Never merge raw and corrected distributions into one unmarked "real" percentile.

## 11. Generator Architecture Decoupled from Server Responses

An open-loop driver separates components cleanly:

~~~~mermaid
flowchart LR
    PLAN["Arrival plan"] --> SCHED["Dedicated scheduler"]
    SCHED --> ADMISSION["Nonblocking admission"]
    ADMISSION --> CLIENT["Async NoSQL client"]
    CLIENT --> DB[("NoSQL")]
    DB --> CLIENT
    CLIENT --> RESULTS["Outcome collector"]
    SCHED --> MISSED["Schedule miss ledger"]
    ADMISSION --> REJECTED["Rejected / dropped ledger"]
    RESULTS --> HIST["Histograms + counters"]
    MISSED --> HIST
    REJECTED --> HIST
~~~~

### 11.1. The Scheduler Must Never Wait for Responses

The scheduler fires logical arrivals per plan. It never blocks on prior completions, holds shared locks across network I/O, or invokes blocking queries on the scheduler thread.

### 11.2. Async Clients Do Not Make Infinite Load Valid

When planned arrivals exceed backend capacity:
- In-flight requests climb.
- Client queues grow.
- Heap and socket pressure surge.
- Unbounded buffering leads to OOM.

Enforce bounded queues/permits and **record admission rejections explicitly**. Never block the scheduler waiting for permits and silently drift behind schedule.

### 11.3. Separate Dispatch Path from Metrics Recording

Metric recorders themselves can become bottlenecks via:
- Heavy record serialization.
- Synchronous remote metric pushes.
- Logging every request.
- Contended global synchronized histograms.
- Allocation-driven GC pressure.

Use bounded low-overhead aggregation, per-thread recorders or interval histograms, trace sampling, and explicit dropped-metric counters if telemetry saturates.

### 11.4. Warm-Up and JIT

Java JIT compilation, class loading, DNS resolution, TLS handshakes, pool warm-up, GC, and Redis/NoSQL caches all affect initial latency. Separate warm-up from steady-state measurement—while never hiding a real cold-start production risk behind warm-up.

## 12. Java 21: Modeling a Logical Arrival

~~~~java
public enum AttemptOutcome {
    SUCCESS,
    CLIENT_ERROR,
    SERVER_ERROR,
    TIMEOUT,
    ADMISSION_REJECTED,
    SCHEDULE_MISSED,
    CANCELLED
}

public record ScheduledAttempt(
        long requestId,
        long plannedAtNanos
) {}

public record AttemptTiming(
        long requestId,
        long plannedAtNanos,
        long dispatchedAtNanos,
        long finishedAtNanos,
        AttemptOutcome outcome
) {
    public long schedulerLagNanos() {
        return Math.max(0L,
                dispatchedAtNanos - plannedAtNanos);
    }

    public long dispatchLatencyNanos() {
        return finishedAtNanos - dispatchedAtNanos;
    }

    public long scheduledLatencyNanos() {
        return finishedAtNanos - plannedAtNanos;
    }
}
~~~~

### 12.1. Only Create `AttemptTiming` for Dispatched and Completed Attempts

A `SCHEDULE_MISSED` event has no `dispatchedAtNanos`. Production models can use sealed outcome types cleanly:
- `SentAndCompleted`.
- `SentAndTimedOut`.
- `MissedBeforeSend`.
- `RejectedBeforeSend`.
- `StillInFlight`.

Never fabricate `dispatchedAt = plannedAt` for requests that were never sent.

### 12.2. `requestId` vs. `retryId`

Distinguish:
- `LogicalRequestId` per scheduled arrival or workflow.
- `AttemptId` per physical attempt.
- `RetryIndex`.
- `OperationId` for idempotent mutating writes.

Separating these prevents counting retries as brand-new users or causing duplicate writes.

### 12.3. Clock Source

Every nanosecond field in a timing record must come from the same monotonic source/JVM. When aggregating across distributed generators:
- Export per-generator durations/histograms.
- Use wall-clock anchors solely to align reporting windows.
- Monitor clock synchronization status.

Never subtract raw `System.nanoTime()` values from two separate machines.

## 13. Java 21: A Scheduled-Time Open-Loop Driver Sketch

An illustrative example showing how to **schedule arrivals independently of prior responses**, flagging overdue ticks instead of quietly lowering planned RPS:

~~~~java
import java.util.concurrent.CompletionStage;
import java.util.concurrent.Semaphore;
import java.util.concurrent.locks.LockSupport;

public final class OpenLoopSketch {
    public interface AsyncNoSqlOperation {
        CompletionStage<?> send(long logicalRequestId);
    }

    public interface Metrics {
        void scheduled(long id);
        void missedSchedule(long id, long lagNanos);
        void rejectedAdmission(long id);
        void completed(
                long id,
                long scheduleLagNanos,
                long dispatchLatencyNanos,
                long scheduledLatencyNanos,
                Throwable error
        );
        void failedToSubmit(long id, Throwable error);
    }

    private final AsyncNoSqlOperation transport;
    private final Metrics metrics;
    private final Semaphore permits;

    public OpenLoopSketch(
            AsyncNoSqlOperation transport,
            Metrics metrics,
            int maxInFlight
    ) {
        this.transport = transport;
        this.metrics = metrics;
        this.permits = new Semaphore(maxInFlight);
    }

    // Educational driver: one logical arrival per interval.
    public void run(
            long arrivalCount,
            long intervalNanos,
            long maxStartLagNanos
    ) {
        if (arrivalCount < 0 || intervalNanos <= 0
                || maxStartLagNanos < 0) {
            throw new IllegalArgumentException();
        }

        long epoch = System.nanoTime();

        for (long id = 0; id < arrivalCount; id++) {
            long plannedAt = epoch + id * intervalNanos;
            metrics.scheduled(id);

            // Sleep only until this absolute planned time,
            // never relative to the previous response.
            while (true) {
                long remaining = plannedAt - System.nanoTime();
                if (remaining <= 0) break;
                LockSupport.parkNanos(remaining);
            }

            long now = System.nanoTime();
            long lag = Math.max(0L, now - plannedAt);

            if (lag > maxStartLagNanos) {
                metrics.missedSchedule(id, lag);
                continue;
            }

            if (!permits.tryAcquire()) {
                metrics.rejectedAdmission(id);
                continue;
            }

            long dispatchedAt = System.nanoTime();
            try {
                CompletionStage<?> stage = transport.send(id);

                stage.whenComplete((response, error) -> {
                    long finishedAt = System.nanoTime();
                    try {
                        metrics.completed(
                                id,
                                dispatchedAt - plannedAt,
                                finishedAt - dispatchedAt,
                                finishedAt - plannedAt,
                                error
                        );
                    } finally {
                        permits.release();
                    }
                });
            } catch (RuntimeException ex) {
                permits.release();
                metrics.failedToSubmit(id, ex);
            }
        }
    }
}
~~~~

### 13.1. What This Example Accomplishes

- Planned arrivals never depend on previous completions.
- Records a scheduled logical item per tick.
- Measures scheduler lag.
- Counts missed ticks past `maxStartLagNanos`.
- Enforces bounded `maxInFlight`.
- Logs admission rejections instead of blocking the scheduler when saturated.
- Records both dispatch-to-completion and schedule-to-completion latencies on completed sends.
- Never waits for NoSQL responses on the scheduler thread.

### 13.2. What This Example Does Not Yet Handle

- Per-operation timeouts, cancellation, or graceful in-flight draining.
- Bounded async metrics implementation.
- Null returns from `transport.send`, callback registration errors, or clean shutdown hooks.
- Long-run overflow guarding on `epoch + id * intervalNanos`.
- Realistic operation mixes, key distributions, or tenant weights.
- Poisson arrival schedules or deliberate bursts.
- Separate network/server timing breakdowns.
- HTTP/driver status mapping into nuanced outcome classes.
- Retry policies.
- Pause/resume and multi-generator coordination.
- Callback execution jitter vs. exact socket packet receipt times.
- Guaranteeing every tick dispatches; **missed/rejected counts prove generator or system limits were hit**.

This is **educational logic**, not a production-ready benchmark harness. A huge part of honest benchmarking is stating these gaps explicitly.

### 13.3. Why Not Block When Permits Run Out?

If the scheduler executes:

~~~~java
permits.acquire();
sendAsync();
~~~~

on the scheduler thread, it can block for seconds under overload—halting future logical arrivals and reintroducing CO. Even with a bounded arrival queue, preserve the original `plannedAt` timestamp and track queue wait, misses, and deadline failures explicitly.

### 13.4. Should Catch-Up Fire All Late Ticks in a Burst?

After a 3-second JVM pause, 10,000 scheduled arrivals may be overdue. Slamming 10,000 requests all at once upon resume:
- Fails to reproduce original arrival spacing.
- Creates an artificial burst absent from the intended workload.
- Can trigger a secondary overload all on its own.

Pick and disclose one clean policy:
- Skip/mark overdue ticks as missed with explicit counters.
- Admit into a bounded queue carrying original `plannedAt`.
- Mark the run invalid and scale up generator capacity.

Never silently "catch up" with a burst and claim the target arrival schedule was met.

## 14. Why `scheduleAtFixedRate` Alone Is Insufficient

Java's `ScheduledExecutorService.scheduleAtFixedRate` aims for periodic scheduling, yet under slow tasks:
- Overdue executions can fire back-to-back to catch up.
- Execution timing is not guaranteed real-time.
- Blocking I/O in the task stalls the scheduler thread.
- GC pauses pile up queued ticks.

If each tick strictly calls `sendAsync` and **logs planned timestamps and lag**, it can serve as a building block. Do not assume out of the box that it:
- Counts missed logical arrivals.
- Prevents catch-up bursts.
- Tracks scheduled end-to-end latency.
- Isolates event-loop/metrics threads.
- Records dropped/rejected outcomes.

### 14.1. Fixed Delay vs. Fixed Rate

- **Fixed delay:** waits a fixed gap after the previous task finishes; stretches automatically when work slows down.
- **Fixed rate:** targets fixed periodic instants; runs late when delayed.
- **Response-driven:** sends the next request only after receiving a response.

These three behave differently, and even fixed-rate execution needs instrumentation for scheduler lag and missed ticks.

### 14.2. Even `sleep` and `parkNanos` Are Not Exact

Thread sleeping/parking faces:
- OS timer granularity.
- OS scheduling jitter.
- CPU preemption.
- GC pauses.
- Spurious or interrupted wakeups.

Always anchor schedules to absolute `plannedAt` timestamps, measure scheduler lag, and keep CPU headroom—never treat `sleep(1)` as proof of firing exactly 1,000 RPS.

## 15. Choosing an Arrival Model: Constant, Random, or Bursty

Real traffic is rarely perfectly uniform.

### 15.1. Constant Arrival Rate

One arrival every 1 ms:
- Easy to understand and reproduce.
- Useful for sweeping steady capacity curves.
- Can create artificial phase locking if multiple generators align badly.

### 15.2. Poisson / Exponential Inter-Arrivals

Randomized gaps between independent arrivals capture certain classes of random independent traffic, though not every app fits a pure Poisson process.

Requirements:
- Persist the random seed.
- Precompute or schedule `plannedAt` independently of responses.
- Never emulate open-loop arrivals by "sleeping randomly after the previous response finishes."

### 15.3. Bursts and Diurnal Patterns

Real NoSQL spikes come from:
- Flash sales.
- Scheduled campaigns.
- Batch imports.
- CDC catch-up waves.
- Login storms.
- Cache stampedes.
- Region failovers.

Sustaining an average 5,000 RPS does not prove survival during a 10-second 20,000 RPS burst.

### 15.4. Traffic Mix Fidelity

An arrival plan should pin:
- GET / PUT / conditional-write ratios.
- Hot vs. cold keys.
- Partition distribution (uniform / Zipfian).
- Payload byte distributions.
- Query selectivity.
- Consistency levels.
- Cache hit/miss mixes.
- Multi-document transaction shares.
- Tenant distribution.

If an overloaded generator falls behind specifically on slow writes and stops sending them, the measured traffic mix itself has drifted.

## 16. Where Does the NoSQL Driver Slow Down the Generator?

### 16.1. Connection Pool Acquisition

Suppose a Java driver holds a 100-connection pool:
- 100 requests occupy all connections.
- New arrivals wait to acquire a connection.
- Starting timers *after* pool acquisition hides all pool wait time.

Track:
- Connection acquisition wait time.
- Number of waiting callers.
- Pool saturation events.
- Active open connections.
- Acquisition timeouts.

### 16.2. Async APIs Have Queues Too

Async MongoDB, Cassandra, Redis, and HTTP drivers still:
- Enqueue commands internally.
- Wait on event-loop threads.
- Wait on internal in-flight permits.
- Wait on socket/broker flow control.
- Complete `Future` callbacks after network reads.

"Non-blocking caller thread" does not mean zero queuing delay or infinite capacity.

### 16.3. GC Pauses

A 1-second JVM pause freezes:
- Scheduler tick emission.
- Response callback latency capture.
- Metrics recording.
- Batched post-pause flushes.

Monitor generator JVM GC pause durations alongside scheduler lag—while checking server metrics too so GC isn't blamed for genuine DB slowdowns or vice versa.

### 16.4. DNS, TLS, and Authentication

Creating a new NoSQL client per request:
- Adds connection handshakes and auth load absent in pooled production apps.
- Exhausts generator CPU and ephemeral ports.
- Prevents reaching target RPS.
- Fails to reflect pooled reuse.

Match client lifecycle to production; test cold-connect or key-rotation workloads explicitly when intended.

### 16.5. Serialization and Payload Construction

Generating huge objects or JSON payloads every tick burns generator CPU and GC. Pre-generate payloads cleanly if isolating DB/driver behavior—yet keep serialization in scope whenever modeling realistic end-to-end application costs.

## 17. Under Overload: Queues, Rejections, Timeouts, and Backpressure

If planned arrivals hold at 10,000/s while the backend serves only 7,000/s:

\[
\Delta Q \approx (10{,}000-7{,}000)\times T
\]

Within 5 seconds, roughly 15,000 requests build up in backlog if nothing sheds load and rates stay steady.

### 17.1. Never Allow Unbounded Queues

Holding every arrival in unbounded memory:
- Grows queues indefinitely.
- Inflates `scheduled→completion` latency.
- Eventually crashes with OOM.
- Leaves thousands of unfinished tasks at shutdown.

Enforce bounded queues, `maxInFlight` caps, hard waiting deadlines, and explicit outcome counters.

### 17.2. Record Backpressure Explicitly

When the server returns HTTP 429 or throttling errors:
- That is a crucial experimental result.
- Never lower the target rate to erase throttling from reports.
- If testing clients that back off on `Retry-After`, distinguish adaptive client behavior from fixed-arrival capacity tests.

### 17.3. Rate Limiting Is Not Total Failure, Yet Counts Against Fixed-Load SLOs

Shedding excess traffic with 429/503 protects storage from collapsing under unbounded queues. Still, if an SLO demands 99.9% successful completion within deadline at a given offered load, high rejection rates fail that SLO.

### 17.4. Timeouts Provide Only a Lower Bound

When a request times out at 2 seconds, its true completion latency might have been 3 seconds or 30 seconds. Always report:
- Configured timeout threshold.
- Timeout rate.
- In-flight count at shutdown.
- Completed latency distribution.
- Within-deadline SLO pass rate.

Never convert every timeout into a synthetic 2-second "success" and publish p99 = 2 s.

## 18. Reporting Results Without Hiding Generator Slowdown

Illustrative 60-second run targeting 5,000 arrivals/s:

| Metric | Illustrative Value |
| --- | ---: |
| Planned arrivals | 300,000 |
| Sent attempts | 240,000 |
| Schedule missed | 40,000 |
| Admission rejected | 20,000 |
| Successful completions | 220,000 |
| Failed/timed-out completions | 15,000 |
| Still in flight at end | 5,000 |
| Planned rate | 5,000/s |
| Sent rate | 4,000/s |
| Completions during run | 235,000 |
| Delivery coverage | 80% |

Figures above track **initial logical attempts before retries**. Notice: 220,000 successes + 15,000 errors + 5,000 in-flight = 240,000 sent; 240,000 sent + 40,000 missed + 20,000 rejected = 300,000 planned.

### 18.1. Valid Conclusions

- The generator failed to sustain planned RPS.
- 20% of scheduled arrivals were never sent.
- Generator and admission limits must be investigated.
- Success-only p99 cannot be used to claim NoSQL passes its SLO at 5,000 RPS.

### 18.2. Invalid Conclusions

- "The database handles 5,000 RPS cleanly."
- "The 40,000 missed requests had 0 ms latency."
- "The 15,000 timeouts don't affect p99."
- "Average completed latency lets us ignore failures."
- "Raise thread pools to infinity until planned rate hits 100%."

## 19. Deadline-Based SLOs Over Success-Only p99

Suppose an API SLO states:
- 99% of logical arrivals must return a valid response within 200 ms of arrival.
- Controlled rejections may follow a separate published policy.

A direct pass-rate metric:

\[
SLO_{\text{pass}}=
\frac{\text{logical arrivals succeeding within 200 ms}}
{\text{total expected logical arrivals}}
\]

When the generator fails to emit an arrival:
- Under a fixed-arrival capacity check, it cannot count as a success.
- Still separate **generator faults** from **SUT faults** cleanly in reports.

### 19.1. Do Not Misattribute Generator Faults to the Database

A run with `scheduleMissRate = 20%` is inconclusive for quantifying SUT capacity at planned load unless the test design explicitly defines how misses are interpreted.

State explicitly "load generator capacity insufficient" rather than calling missed ticks DB timeouts.

### 19.2. Dual Validity Gates

A benchmark gate might require both:

- Generator delivery coverage ≥ 99.9%.
- Schedule lag p99 below threshold.
- SUT successful-within-deadline ≥ 99%.
- Origin errors/throttles within budget.
- No host resource bounds breached.
- Zero correctness or consistency violations.

If generator coverage fails, expand generator capacity or step down offered load and rerun—never trim samples to rescue p99.

## 20. Benchmark the Load Generator Before Benchmarking NoSQL

### 20.1. Generator Saturation Signals

Monitor:
- Load generator CPU.
- JVM heap and GC pauses.
- Event-loop utilization.
- Scheduler tick lag.
- Timer oversleeps.
- Context-switch rates.
- Thread counts.
- Socket / ephemeral port exhaustion.
- Network bandwidth and packet drops.
- DNS and TLS handshake rates.
- Metrics recorder lag.
- Async request backlog.
- Driver queues and pool waits.

### 20.2. Stub Endpoint Baseline

First point the generator at a minimal stub endpoint with controlled response latency:
- Does it achieve full scheduled RPS?
- What is the scheduler lag distribution?
- Are any ticks missed?
- Do any queues or histograms overflow?
- Are spurious retries triggered?

A generator that cannot hit planned rate against a fast stub **cannot be trusted** against a heavy NoSQL cluster.

### 20.3. Separate Resource Domains

Co-locating generators and database nodes on the same VM causes:
- CPU/IO contention slowing both sides.
- Observer effects altering the system under test.
- Ambiguity between generator stalls and DB stalls.

Isolate resource domains when sizing NoSQL capacity; if deliberately benchmarking co-located processes in an end-to-end deployment, declare those boundaries explicitly.

### 20.4. Multi-Node Load Generators

When one generator lacks capacity:
- Partition arrival plans deterministically by shards or IDs.
- Have every node track planned/sent/missed counts independently.
- Aggregate counters accurately.
- Sync wall-clocks only to align time windows; never subtract monotonic `nanoTime` across hosts.
- Stagger initial phases slightly so nodes don't fire synchronized artificial millisecond bursts unless intended.
- Keep metrics collection off the critical path so the collector doesn't bottleneck.

## 21. Helpful Tools and Their Guardrails

Common tool categories in practice:

| Category | Examples | What to Verify |
| --- | --- | --- |
| Java microbenchmarks | JMH | Single-method stats vs. end-to-end NoSQL traffic |
| HTTP load generators | wrk, wrk2, k6, Gatling | Open vs. closed semantics, rate/VU caps |
| DB benchmark frameworks | YCSB-style workloads | Concurrency model, pacing, latency reporting |
| Histogram libraries | HdrHistogram | Time units, max bounds, correction flags |
| Metrics/tracing | Prometheus, OpenTelemetry | Instrumentation overhead, dropped events |
| Chaos/fault testing | Fault injection tooling | Separating generator lag from injected SUT faults |

### 21.1. Never Trust Tool Names Blindly

Even a tool advertising a "fixed RPS" mode might:
- Drift behind schedule under overload.
- Drop overdue scheduled arrivals silently.
- Run out of workers or sockets.
- Record only sent requests.
- Fail to separate scheduled arrival vs. actual send timestamps.

Inspect exact version behavior and configuration semantics before relying on output.

### 21.2. wrk2 and Constant-Throughput Designs

`wrk2` aims to maintain constant target throughput while accounting for coordinated omission under a specific timing model. Even so, verify:
- Did actual send rate reach target?
- Connection and thread capacities.
- Exact version and correction semantics.
- Error, timeout, and file-descriptor limits.
- Whether HTTP test requests mirror real NoSQL operations.

Treat no tool as "automatically immune to CO."

### 21.3. What Is JMH Good For?

JMH shines for JVM microbenchmarks such as:
- Serialization codecs.
- Hashing / local cache lookups.
- Parsing/compression routines.
- In-memory data structures.

Running JMH synchronously against a remote NoSQL cluster does not turn it into a fixed-arrival distributed load test. Pick the tool matching your question.

## 22. NoSQL-Specific Benchmarking: Data and Partition Skew

Uneven workloads make CO far more deceptive.

### 22.1. Hot Partitions

Suppose 80% of requests target one partition:
- When that hot partition slows down, workers waiting on it stop sending.
- Measured traffic automatically skews toward faster cold partitions.
- Hot-key share among completed samples shrinks below the planned mix.

Report planned vs. actual breakdowns per:
- Partition class.
- Tenant tier.
- Key popularity.
- Operation type.

### 22.2. Query Selectivity

Queries vary hugely in cost:
- Point lookups.
- Range scans.
- Aggregations.
- Secondary-index lookups.

If slow range scans pin closed-loop workers, fewer range scans get dispatched, making aggregate latency falsely optimistic.

### 22.3. Read vs. Write Mix Drift

If writes slow down relative to reads:
- Write workers emit fewer writes per second.
- Completed samples contain a higher read percentage.
- Combined p99 stops representing the planned mix.

Separate counters and latency distributions by operation class and verify actual vs. planned mix.

### 22.4. Strong vs. Eventual Reads

Consistency levels carry different costs and staleness risks. Never compare an eventual read run against a strong read run without aligning:
- Consistency mode.
- Replica locality.
- Read-repair / replication lag.
- Partition skew.
- Generator scheduling health.

## 23. Benchmarking Batches, Pipelining, and Async Flows

### 23.1. Batching Hides Per-Item Wait Time

Suppose a 1,000-event batch:
- Accumulates for 2 seconds before flushing.
- Takes 20 ms for the network write.

Timing only the network flush reports 20 ms while the first item waited nearly 2 seconds. Capture item `scheduled`, `enqueued`, `flushed`, and `acked` timestamps.

### 23.2. Pipelining

Pipelining commands over a connection boosts throughput, yet you must measure:
- Queued time.
- In-flight depth.
- Backpressure events.
- Per-operation completion.
- Head-of-line / ordered dependency effects.

Reporting low p99 on early pipelined items while an uncompleted backlog piles up gives an incomplete picture.

### 23.3. Delayed Async Callbacks

The server may reply promptly while an overloaded client event-loop thread runs the callback late due to CPU or GC:
- Dispatch-to-callback latency captures that client delay.
- That reflects real client-visible latency, though not DB execution time.
- Correlate with server-side telemetry to separate the two.

### 23.4. Streaming Queries

Cursors and streams expose multiple latencies:
- Time to first byte / first row.
- Per-page latency.
- Full stream drain duration.
- Consumer backpressure pauses.

Measuring only first-row latency hides full-scan cost; measuring only total duration hides interactive responsiveness.

## 24. Controlling Send Rate When the Target Is Already Overloaded

A frequent question: "If the database is already overloaded, should the generator keep firing at fixed offered rate?"

**It depends on what you are testing.**

### 24.1. Capacity / Overload Resilience Testing

To find overload limits and stability:
- Keep emitting planned arrivals for a bounded stage duration.
- Use a well-provisioned generator with explicit admission accounting.
- Never queue infinitely.
- Measure error/rejection/tail rates and time to recover once load drops.
- Enforce strict guardrails so test load never spills into production.

### 24.2. Adaptive Client / Backpressure Testing

To model production clients honoring server throttling/backoff:
- On HTTP 429 / `Retry-After`, clients slow down or pause per policy.
- That adaptive behavior is precisely what you are measuring.
- Report logical user intents alongside actual physical attempts/retries.
- Never mislabel the resulting reduced send rate as fixed offered RPS.

### 24.3. Neither Test Replaces the Other

A system may show clean admission control and high reliability under adaptive backpressure—yet lack raw capacity to absorb 20,000 constant arrivals/s. Run both when product requirements span both regimes.

## 25. Measuring Correctness Under Write Timeouts

A NoSQL write can commit even though the client times out waiting for the ACK. Retrying blindly:
- Risks duplicate business side effects.
- Extends logical operation latency across attempts.
- Requires stable `operationId` / idempotency keys per contract.
- Leaves timed-out writes in an `UNKNOWN` state until reconciled—never assume definite failure.

### 25.1. Do Not Pollute Environments Unboundedly

When stress-testing writes:
- Use isolated test IDs and tenants.
- Enforce cleanup/retention policies.
- Keep capacity safeguards active.
- Never flood shared production databases.
- Never trigger real external payments.
- Namespace runs and operation IDs cleanly.

### 25.2. High Throughput Without Correctness Is Invalid

A run hitting 20,000 ops/s that causes:
- Double bookings.
- Lost increments.
- Cross-tenant reads.
- Silently dropped ACKed writes.

is invalid functionally. Assert correctness invariants alongside latency.

### 25.3. Respect Eventual Projection Boundaries

When writing to a source DB and reading an eventually consistent search projection:
- Measure projection visibility lag separately.
- Do not classify an immediate projection miss as a source write rollback.
- Never judge source commit durability from stale read projections.

## 26. Latency Distributions with Timeouts and Missing Observations

### 26.1. Survival / Censoring Intuition

A request timing out at 1 second proves it failed to succeed within the deadline—we do not know its hypothetical completion time. Reporting only completed requests drops **the slowest pending work**.

Report clearly:
- Within-T success rate.
- Timeout, drop, and reject counts.
- Latency histogram of completed successes.
- In-flight age distribution.
- Lower-bound timings for unfinished requests when analyzing deep stalls.

### 26.2. Never Mix Unlabeled Synthetic Samples With Real Ones

If publishing a corrected histogram:
- Document estimator settings and expected interval.
- State the corrected total count explicitly.
- Never call synthetic counts physical attempts.
- Never fold timeouts into successes as if they passed.

### 26.3. Mixture Percentiles

In a run combining:
- 90% fast point reads.
- 10% heavy scans.

Aggregate p99 can mask slow scan p99. Report both per-operation and aggregate distributions without manipulating denominators.

### 26.4. Single Latency Samples Lack Root Cause

A tail spike might come from:
- Generator GC pauses.
- Network packet loss.
- NoSQL compaction.
- Hot partitions.
- Server throttling.
- Reconnects/TLS handshakes.
- Downstream consumer backpressure.

Pair histograms with synchronized telemetry to isolate causes.

## 27. Clocks and Multi-Node Measurement

### 27.1. `System.nanoTime()`

Within one JVM:
- Use for elapsed durations.
- Never compare or share absolute `nanoTime` readings across JVMs.

### 27.2. Wall-Clock / NTP

To plot events on a unified timeline:
- Use UTC timestamps/anchors.
- Monitor NTP sync and clock skew.
- Never subtract raw wall-clock timestamps between two hosts expecting microsecond accuracy without precision clock hardware.

### 27.3. Trace Correlation

Record:
- `traceId`.
- `logicalRequestId`.
- `scheduledOffset`.
- Send timestamp.
- Server DB span.
- Response timestamp.

Verify trace sampling doesn't silently drop slow outliers without compensating counters/weights.

### 27.4. Aggregating RPS Across Generators

When clocks across generators differ slightly:
- Each node aggregates counts per local aligned bucket.
- A central collector aligns buckets or aggregates over well-defined total run durations.
- Sub-millisecond burst analysis requires tighter clock discipline.
- Merging per-node histograms does not automatically reveal simultaneous cluster concurrency.

## 28. Step-by-Step Benchmark Protocol

### Step 1 — Define the Question

For example:
- "How many **independent arrivals/s** can the NoSQL point-read API sustain while completing 99% within 100 ms?"
- Never merely "what is the fastest benchmark number?"

### Step 2 — Specify Workload Parameters

- Read/write mix.
- Key distribution.
- Payload shapes.
- Consistency modes.
- Cache policy.
- Session dependencies.
- Burst profiles.
- Planned RPS steps.

### Step 3 — Calibrate the Generator

- Run against a fast stub endpoint.
- Verify delivery coverage.
- Check scheduler lag.
- Confirm CPU/GC/network headroom.
- Verify metrics recording overhead.

### Step 4 — Warm-Up and Baseline

- Warm JIT and connection pools.
- Populate datasets with target distributions.
- Separate warm-up from measurement cleanly.
- Record starting DB cache and compaction state.

### Step 5 — Execute Fixed-Arrival Stages

- Step offered rates upward systematically.
- Hold each stage long enough to stabilize.
- Never start the next stage with massive lingering backlog from the prior stage.
- Log planned vs. sent vs. completed rates every second.

### Step 6 — Bound the Load Generator

- Enforce bounded in-flight permits and queues.
- Log every missed tick and admission rejection.
- Enforce hard request deadlines.
- Prevent overload runs from crashing the generator with OOM.

### Step 7 — Collect All Latency Distributions

- Scheduled → dispatch.
- Dispatch → completion.
- Scheduled → completion.
- Errors, timeouts, and drops.
- Per-key-class and per-operation p99.

### Step 8 — Correlate with NoSQL Telemetry

- CPU and disk I/O.
- Connection pool waits.
- Hot partitions.
- Compaction and GC.
- Replication lag and quorum health.
- Server throttles and errors.
- Data correctness checks.

### Step 9 — Validate Run Integrity

If generator misses exceed allowed limits:
- Mark the fixed-RPS claim invalid or inconclusive.
- Scale out generator capacity or lower offered load.
- Never pass off achieved RPS as planned RPS in conclusions.

### Step 10 — Repeat and Compare

- Run multiple trials.
- Lock or document workload seeds.
- Report confidence intervals when sample design allows.
- Compare systems only under matched conditions.
- Never cherry-pick the best run while discarding noisy runs.

## 29. Example: Artificial Results Produced by Closed-Loop Testing

Assume 50 client workers with zero think time:

| Stage | Mean Response Latency | Ideal Closed-Loop Throughput |
| --- | ---: | ---: |
| Healthy NoSQL | 5 ms | 10,000 req/s |
| Moderately slow NoSQL | 50 ms | 1,000 req/s |
| Congested NoSQL | 500 ms | 100 req/s |
| Near-timeout NoSQL | 2,000 ms | 25 req/s |

By the interactive response-time approximation:

\[
X\approx\frac{N}{R+Z}
\]

with \(N\) workers, response time \(R\), and think time \(Z\). When \(Z=0\), \(X \approx N/R\).

### 29.1. Key Takeaways

- When latency jumped 100x, offered/achieved load plunged nearly 100x.
- Precisely when the database struggled most, the generator sent fewest requests.
- The harness formed a load-shedding feedback loop all on its own.
- That table cannot back claims about latency under 10,000 fixed independent arrivals/s.

### 29.2. When Closed-Loop Still Fits

If production genuinely consists of 50 fixed terminals that each wait for a reply before issuing the next command, closed-loop models it well. Disclose:
- Terminal count \(N\).
- Think-time distribution.
- Workflow dependencies.
- Actual achieved throughput.
- Command-to-result latency.

Just never extrapolate that data to 10,000 independent concurrent users.

## 30. Comparison: Open-Loop Under Overload

Suppose planned load is 10,000 RPS for 30 seconds while NoSQL only sustains 7,000/s steadily:

~~~~text
Scheduled arrivals:      300,000
Possible service:        210,000 (idealized over 30 s)
Potential backlog:        90,000
~~~~

In practice:
- Requests queue, reject, or time out.
- Effective service rate shifts under overload.
- Retries inflate physical request attempts.
- The generator itself may run short of capacity before delivering all 300,000.

### 30.1. Core Insight

Open-loop testing does not magically make NoSQL serve 10,000/s; it **exposes** backlogs, rejections, and real latency tails instead of shrinking traffic to hide overload.

### 30.2. When Queues Hit Bounds

With a bounded admission queue of 10,000:
- Excess arrivals are rejected.
- That rejection count is a critical experimental finding.
- Report both planned and rejected totals.
- Never compute accepted-only p99 while erasing 80,000 rejected requests from SLO conclusions.

## 31. Illustrative Benchmark Specification

~~~~yaml
experiment: nosql-coordinated-omission-control
generator:
  javaVersion: 21
  scheduling: independent-absolute-arrivals
  maxInFlight: 5000
  maxSchedulerLagMillis: 5
  dropAccounting: explicit
  metrics:
    - planned_arrivals
    - dispatch_attempts
    - schedule_misses
    - admission_rejections
    - completed_successes
    - timeouts
    - errors
    - in_flight_at_end
    - scheduled_to_dispatch_latency
    - dispatch_to_completion_latency
    - scheduled_to_terminal_latency
workload:
  operationMix:
    pointReadPercent: 70
    conditionalWritePercent: 20
    rangeQueryPercent: 10
  keys: zipfian
  consistency: explicit-per-operation
  offeredRpsStages:
    - 1000
    - 3000
    - 5000
    - 10000
  steadyStageSeconds: 120
faults:
  - database_slowdown
  - hot_partition
  - generator_gc_pause
  - generator_cpu_throttle
  - client_pool_exhaustion
  - network_delay
  - server_throttling
  - retry_storm
  - cache_eviction
  - replica_failover
measure:
  - offered_vs_sent_vs_completed
  - delivery_coverage
  - error_and_timeout_rate
  - p50_p95_p99_p999_by_operation
  - generator_lag_p99
  - source_pool_waits
  - shard_hotspots
  - steady_state_and_recovery
  - correctness_invariants
~~~~

This is an **experimental specification**, not a tool-specific native config schema.

### 31.1. Attach Metadata to Every Run Report

~~~~json
{
  "runId": "co-459-2026-11-14",
  "workloadPolicyVersion": "v3",
  "plannedRps": 5000,
  "arrivalModel": "fixed-interval",
  "generatorNodes": 4,
  "timeUnit": "microseconds",
  "histogramMode": "raw-and-scheduled",
  "correctionMode": "none",
  "maxSchedulerLagMillis": 5,
  "maxInFlight": 5000,
  "sampleWindowSeconds": 1,
  "warmupExcluded": true
}
~~~~

If correction is applied:
- Specify method and expected interval.
- Label which histograms contain synthetic inferred samples.
- Never suppress raw outcome counts.

## 32. Fault Injection: Test Your Measurement Rig, Not Just the Database

| Fault | How to Inject | What to Verify |
| --- | --- | --- |
| Generator GC pause | Controlled pause in test | Planned ticks keep counting; misses/lag jump |
| Generator CPU throttle | CPU cgroup quota | Drop in delivery coverage detected |
| Scheduler thread blocked | Inject blocking call | Does not report fake fixed-RPS compliance |
| Client pool full | Lower max connections | Pool wait/reject metrics fire |
| NoSQL latency spike | Inject 1 s delay | Tail latency and backlog surface clearly |
| NoSQL throttling | Return rate limits | 429s/errors never silently hidden |
| Network delay | Inject latency/packet loss | Timeouts and retry accounting stay accurate |
| Cache stampede | Expire hot keys | Planned hot-key mix stays intact; origin overload visible |
| Heavy compaction | Simulate background IO load | p99 rises cleanly in the right stage |
| Write quorum loss | Drop replica quorum | Failures/`UNKNOWN` writes classified properly |
| Retry burst | Enable retries without jitter, then fix | Attempt amplification measured cleanly |
| End-of-run pending | Stop while 5,000 are in-flight | Pending requests never dropped from report |
| Histogram overflow | Inject response > max bucket | Overflow detected and flagged |
| Metric exporter blocked | Stall exporter | Generator keeps running without silent freeze |
| Distributed generator clock skew | Offset UTC anchors | Never subtracts raw cross-node `nanoTime` |
| 1,000-key avalanche | Expire many keys simultaneously | Origin protection and offered load remain visible |
| Cold client connections | Reset pools | TLS/auth costs isolated clearly |
| Accidental closed-loop regression | Swap async send to blocking | Delivery coverage drops and catches regression |

### 32.1. Testing a 2-Second Generator Pause

At target 2,000 arrivals/s:
- Planned arrivals during pause: 4,000.
- If the generator fails to dispatch them, mark missed/rejected.
- Reject reports claiming "zero requests meant zero latency."
- Measure backlog if using bounded queues.
- On resume, never fire 4,000 back-to-back requests and call it faithful arrival timing.

### 32.2. Testing Database Slowdown

When DB latency shifts from 10 ms to 1 s:
- Closed-loop achieved RPS drops automatically.
- Open-loop planned RPS stays fixed per model.
- In-flight depth, timeouts/rejects, and scheduled latency jump.
- Verify generator retains spare headroom; otherwise flag run inconclusive.

### 32.3. Testing Histogram Accounting

Some tools silently drop samples due to:
- Negative or overflowing durations.
- Timeouts returning non-success outcomes.
- Blocked metric writer threads.
- Undersized histogram limits.

Verify sample totals against sent/completed counters rather than trusting percentile plots blindly.

## 33. Runbook When a Benchmark Reports Suspiciously Low p99

### Step 1 — Compare All Three Throughputs

- Planned arrivals/s?
- Sent attempts/s?
- Completed successes/s?
- Were there phases with planned = 10k yet sent = 1k?

If so, you cannot claim the SUT sustained target load.

### Step 2 — Audit Timing Boundaries

- Does latency start at scheduled arrival or actual send?
- Are pool waits inside or outside the timer?
- Is generator queue wait included?
- Where are timeouts and drops logged?

### Step 3 — Audit Scheduling Mechanics

- Is the driver closed-loop response-driven?
- Fixed delay vs. fixed rate?
- Does the scheduler ever block on I/O?
- Are catch-up bursts distorting windows?
- Does a missed-tick ledger exist?
- What are scheduler lag p99 and max?

### Step 4 — Inspect Generator Health

- CPU, GC, and heap.
- Thread pools.
- Sockets and network drops.
- Metrics pipeline lag.
- TLS and DNS cost.
- Pool saturation.
- JVM pauses.

### Step 5 — Inspect NoSQL Telemetry

- Server-side RPS.
- Hot partitions.
- CPU, I/O, and compaction.
- Replication lag and quorums.
- Throttles and server errors.
- Client/server queuing.
- Data correctness invariants.

### Step 6 — Validate Run Integrity

- Did delivery coverage meet threshold?
- Were there severe overshoots or undershoots?
- Were end-of-run pending items counted?
- Were retry attempts separated?
- Did histograms cover full range without dropping samples?

### Step 7 — Rerun Under Proper Controls

- Isolate generators from the SUT.
- Add generator nodes if needed.
- Drive workloads via an independent arrival schedule.
- Bound in-flight concurrency and admission explicitly.
- Log scheduled, sent, completed, and missed counts.
- Label raw vs. corrected curves explicitly if used.
- Repeat trials to confirm consistency.

## 34. Common Misconceptions

1. **"If each request's stopwatch is right, the benchmark is right."** False—omitted arrivals skew the sample population.
2. **"100 threads always produce constant RPS."** Throughput falls whenever latency climbs.
3. **"Closed-loop is always wrong."** Valid whenever real workflows are strictly response-dependent and match your goal.
4. **"Closed-loop proves fixed-arrival capacity."** Never by itself.
5. **"Open-loop never suffers coordinated omission."** Generators and schedulers can still stall and drop ticks.
6. **"Fixed rate guarantees exact real-time spacing."** OS scheduling and GC add jitter.
7. **"`scheduleAtFixedRate` tracks missed arrivals automatically."** You must instrument lateness and skipped ticks yourself.
8. **"Sleeping after responses creates open-loop load."** Start time still depends on prior response completion.
9. **"Send time equals scheduled arrival time."** Queueing and scheduler lag sit between them.
10. **"Zero requests sent during GC pause means zero latency."** Logical arrivals were skipped.
11. **"Even if the generator slowed down, the database was still tested at target RPS."** False.
12. **"Achieved throughput equals offered throughput."** Only below saturation without drops.
13. **"100% send success means zero queuing."** Scheduler and pool queues can still be large.
14. **"Success-only p99 is enough."** You need timeouts, drops, rejects, and in-flight counts.
15. **"A timeout counts as exact success latency at the deadline."** True server completion time is unknown.
16. **"Pending requests at test end can be ignored."** Dropping them biases the tail downward.
17. **"CO correction turns estimates into real measured requests."** Corrected samples are synthetic.
18. **"One correction algorithm fits every arrival pattern."** Assumes uniform fixed intervals.
19. **"Correction removes the need for an open-loop generator."** Never.
20. **"Applying correction twice causes no harm."** Can double-count waiting delays.
21. **"Averaging per-node p99s yields global p99."** Mathematically invalid.
22. **"A 1-hour p99 captures every spike."** Multi-second outages disappear inside broad windows.
23. **"A 1-second histogram cap suffices for 30-second timeouts."** Causes silent truncation or overflow.
24. **"Generator CPU doesn't matter."** Client saturation caps the whole test.
25. **"Async APIs have no internal queues."** Drivers still queue commands and callbacks.
26. **"Virtual threads eliminate database bottlenecks."** Concurrency primitives do not increase backend throughput.
27. **"Pool wait is not real latency."** From the client's perspective, it certainly is.
28. **"Every retry is a fresh user request."** Separate logical arrivals from physical attempts.
29. **"Retry latency is just the final successful attempt."** Excludes all earlier waits and timeouts.
30. **"Rate limiting doesn't belong in reports because it's not latency."** Rejection rate is a core SLO outcome.
31. **"Use infinite queues so nothing gets dropped."** Triggers OOM and masks overload behind late completions.
32. **"Catch-up bursts faithfully restore schedules."** Reshapes the traffic profile entirely.
33. **"One combined histogram beats separate read/write histograms."** Hides slow operation tails.
34. **"Closed-loop preserves hot-key mix during overload."** Slow hot keys stall workers and shift measured ratios.
35. **"High cache hit ratio proves NoSQL can take full load."** Miss storms can still overload origin nodes.
36. **"Synchronous metric exporters won't distort timings."** Exporter stalls block generators.
37. **"JVM `nanoTime` shares epochs across hosts."** Strictly local per JVM instance.
38. **"UTC wall-clock is accurate to microseconds everywhere."** Clock skew and NTP steps violate that assumption.
39. **"DB server p99 equals user-visible p99."** Omits network, pooling, retries, and serialization.
40. **"Pick the fastest trial as true capacity."** Repeat runs and inspect variance.
41. **"Slow stub tests mean slow DBs."** Always calibrate generator and stub separately.
42. **"NoSQL write timeouts always roll back."** Commits may succeed with lost ACKs (`UNKNOWN`).
43. **"Raise RPS by excluding errors."** Invalid accounting.
44. **"Fast 503 rejections keep success p99 great, so SLO passes."** SLOs constrain error and availability rates too.
45. **"Offered/sent/missed counts are optional metadata."** Essential for detecting coordinated omission.
46. **"Blame all generator misses on DB slowdowns."** Distinguish test-harness saturation cleanly.
47. **"No need to inject generator GC pauses."** Generator pauses are a top cause of CO.
48. **"Calling remote DB inside JMH creates a fixed-arrival load test."** False.
49. **"High success throughput eliminates correctness checks."** Performance never proves invariants.
50. **"Coordinated omission only skews averages."** It severely understates tail percentiles and true overload impacts.

## 35. Practice Exercise: Java Load Testing Across a Three-Region NoSQL Stack

A booking platform uses:
- Java 21 with a NoSQL document/key-value store.
- A Redis read-through cache.
- 100 generator workers across three machines.
- 70% reads, 20% conditional writes, 10% range scans.
- Target planned load: 5,000 arrivals/s.
- Request deadline: 500 ms.
- Hot keys take 60% of traffic.
- Generators and DB nodes can both hit CPU saturation.
- Under overload, DB query p99 climbs from 10 ms → 2 s.
- Timed-out writes may still commit server-side.
- Existing dashboards only plot p95/p99 of successful completions.

### Part A — Spotting Coordinated Omission

Each worker waits for completion before firing the next request.

1. Is this closed-loop or open-loop?
2. With 100 workers and mean latency = 10 ms, what is ideal throughput?
3. With mean latency = 1 s, what is ideal throughput?
4. Why did the offered workload change right when the backend slowed down?
5. Why does success-only p99 fail to reflect 5,000 fixed arrivals/s?

### Part B — Three Timestamps

Given:
- Scheduled \(S = 100\) ms.
- Dispatch \(D = 145\) ms.
- Completed \(C = 300\) ms.

Compute:
1. Scheduler lag.
2. Dispatch-to-completion latency.
3. Scheduled-to-completion latency.
4. Which metric fits a planned-arrival SLO?
5. If a request was never dispatched, does it have a measured service latency?

**Hint:** 45 ms, 155 ms, and 200 ms.

### Part C — Generator Pause

Target = 2,000 arrivals/s; JVM hits a 2-second stop-the-world pause.

1. How many arrivals were planned during the pause?
2. If the generator only sends 1% of them, what is delivery coverage?
3. If the scheduler blasts all 4,000 ticks right after the pause, how does that alter the workload?
4. If overdue ticks are skipped, which metrics must be reported?
5. How do you configure an automated test gate to fail when generator lag exceeds threshold?

### Part D — Computing Offered, Sent, and Completed Counts

Over 60 seconds:
- Scheduled: 300,000.
- Sent: 240,000.
- Successes: 220,000.
- Errors/timeouts: 15,000.
- In-flight at test end: 5,000.

Assume 40,000 missed schedules and 20,000 admission rejections.

1. Planned rate?
2. Sent rate?
3. Delivery coverage?
4. Can you claim NoSQL was tested cleanly at 5,000 RPS?
5. Why shouldn't the 5,000 in-flight requests be omitted from reports?

### Part E — Correction

Given one observed latency sample of 1,000 ms with expected interval 10 ms:

1. What kind of samples does HdrHistogram-style correction create?
2. Were those samples actually sent on the wire?
3. Does correction know whether the server would have queued or rejected them?
4. If observed latency already measured queue wait from `scheduledAt`, how can correction break?
5. How should raw and corrected distributions be presented so readers aren't misled?

### Part F — Java Generator Design

Design:
- `PlannedArrival` record.
- Async NoSQL transport.
- Absolute scheduling.
- Monotonic timestamps.
- Nonblocking admission control.
- Bounded `maxInFlight`.
- Missed/rejected counters.
- Timeouts, errors, and in-flight tracking.
- Per-operation histograms.

Explain why calling blocking `repository.read()` on the scheduler thread breaks the design.

### Part G — NoSQL and Hot Partitions

- 60% of keys hit one partition.
- Range scans take 2 s during compaction.
- Point reads take 10 ms.
- Writes take 100 ms.

1. How does closed-loop execution skew the measured operation mix away from the planned mix?
2. Which per-operation / per-partition RPS metrics are needed?
3. Does connection pool wait count toward client-visible latency?
4. When the DB returns throttling errors, how do SLOs account for them?
5. What happens to the origin DB if all hot keys experience cache misses simultaneously?

### Part H — Retries

A logical booking write:
- Attempt #1 times out at 500 ms.
- Attempt #2 retries and succeeds after 100 ms.
- The DB may already have committed Attempt #1.

1. Where does logical end-to-end latency begin?
2. Is there a duplicate-booking risk?
3. How should `operationId` / idempotency ledgers be used?
4. Does timeout guarantee rollback?
5. How do physical attempts differ from logical arrivals?

### Part I — Multi-Generator Aggregation

Three generator hosts emit load together:
- Host A scheduled 100,000, sent 100,000.
- Host B scheduled 100,000, sent 80,000.
- Host C scheduled 100,000, sent 50,000.

1. What is total planned/sent delivery coverage?
2. Should you average the p99s of A, B, and C?
3. If B had a GC pause and C hit CPU throttling, is the run valid for the aggregate target rate?
4. How should time windows be aligned?
5. Can you subtract `System.nanoTime()` readings between A and B directly?

### Part J — Fault Injection Suite

Design at least 12 validation tests:
1. 2 s scheduler GC pause.
2. 1 s source latency spike.
3. Generator CPU capped at 10%.
4. Saturated client connection pool.
5. Blocked metrics exporter.
6. Network delay/packet loss.
7. HTTP 429 throttling.
8. 500 ms request timeout.
9. 5,000 in-flight requests at shutdown.
10. Mass cache expiration.
11. Hot-partition compaction.
12. Retry storm.
13. Histogram bucket overflow.
14. Read/write mix drift.
15. Generator clock skew.
16. Slow response serialization.

Capture for each test:
- Planned/sent/completed counts.
- Scheduler lag.
- Observed vs. scheduled latency.
- Timeouts/drops/rejections.
- SUT resource telemetry.
- Validity determination.

### Part K — Capacity Report Design

Design a report including:
- Target RPS vs. achieved RPS.
- Arrival model.
- Delivery coverage.
- p50/p95/p99/p99.9 by timing boundary.
- Timeout/reject/drop rates.
- In-flight counts at end.
- Retry amplification.
- Origin CPU/IO, hot partitions, and pool waits.
- Corrected histogram clearly labeled as estimate (if included).
- Generator health metrics.
- Data correctness invariants.
- RTO after injected faults end.

### Part L — Critique

A colleague remarks:

> "100 workers is plenty—just have each worker send the next request when the last response returns. If the DB slows down and RPS drops, that's natural. Reporting p99 on successes is fine; timeouts didn't finish so leave them out. `scheduleAtFixedRate` already gives us open-loop without counting missed ticks. And afterwards we can run CO correction and treat those numbers as real observed latency."

Write a thorough critique covering:
- Closed-loop workload assumptions.
- CO and self-throttling.
- Scheduled vs. dispatched timestamps.
- Generator capacity.
- Censored/timeout outcomes.
- Fixed-rate scheduler delays.
- Limitations of synthetic correction.
- Offered/sent/completed reconciliation.
- SLOs and business correctness.

### Solution Guidance

A reliable test setup:
- Models **independent planned arrivals** when measuring fixed-rate capacity.
- Never couples sending the next request to prior completion.
- Logs **scheduled, dispatch, and completion timestamps**.
- Records **missed ticks, admissions, drops, timeouts, and in-flight depth**.
- Bounds concurrency/queues without **quietly lowering planned RPS**.
- Separates dispatch p99 and scheduled end-to-end p99 cleanly.
- Presents CO correction strictly as an **assumption-bound estimate**.
- Calibrates generators against stubs and monitors generator CPU/GC/pools.
- Sweeps load stages, injects faults, and publishes delivery coverage.
- Refuses to declare fixed-RPS SLO compliance from runs where generator coverage fell short.

## 36. Checklist Before Trusting a p99 Number

1. **Is the workload closed-loop or independent arrivals?**
2. **Is the exact performance/SLO question stated clearly?**
3. **Is the planned RPS schedule independent of server responses?**
4. **Is a scheduled timestamp recorded for every logical arrival?**
5. **Are actual dispatch and completion timestamps recorded?**
6. **Are scheduler lag p95/p99/max measured?**
7. **Are missed ticks detected when generators pause?**
8. **Are response-driven sleeps avoided in fixed-arrival runs?**
9. **Is fixed delay clearly distinguished from fixed rate?**
10. **If schedulers catch up, are catch-up bursts detected?**
11. **Do load generators retain plenty of CPU/GC/network headroom?**
12. **Were generators calibrated against a lightweight stub baseline?**
13. **Are generator and SUT resources properly isolated per test goal?**
14. **Are planned/sent/completed counts tracked per time window?**
15. **Are delivery coverage and run validity reported?**
16. **Are admission rejections and schedule misses logged separately?**
17. **Are bounded queues, `maxInFlight`, and deadlines explicit?**
18. **Are requests still in-flight at test end accounted for?**
19. **Are timeouts and errors retained inside SLO denominators?**
20. **Are logical requests separated from physical retry attempts?**
21. **Is client pool wait included at the intended boundary?**
22. **Are async driver internal queues monitored?**
23. **Are p99s segmented by read/write/query/partition class?**
24. **Does the planned operation mix hold under overload—or is drift tracked?**
25. **Are hot keys, cache misses, compaction, and replica lag measured?**
26. **Do histograms have ample range and precision without silent overflow?**
27. **Are per-node p99s never averaged into a fake global p99?**
28. **Are raw and corrected histograms kept strictly separate if used?**
29. **Are expected intervals and correction assumptions documented?**
30. **Is CO correction guarded against double-counting already-measured queue wait?**
31. **Is a monotonic clock used for elapsed durations inside each JVM?**
32. **Are cross-machine raw `nanoTime` subtractions forbidden?**
33. **Is metrics recording non-blocking so it never stalls the generator?**
34. **Are short-window p99s reported alongside full-run summaries?**
35. **Were generator GC pauses, CPU throttling, and scheduler blocks tested?**
36. **Were DB slowdowns, throttling, network delays, and pool exhaustion tested?**
37. **Is end-to-end logical success-within-deadline verified?**
38. **Are NoSQL write and transaction correctness invariants checked?**
39. **Were trials repeated under documented conditions?**
40. **Are fixed-load SUT claims disallowed whenever generator coverage falls short?**

**Conclusion:** When a load generator slows down alongside a congested NoSQL cluster, requests that should have arrived never fire and vanish from latency histograms. That is **coordinated omission**—a major source of distortion whenever closed-loop benchmarks or unmonitored fixed-rate schedulers are used to estimate **independent-arrival** capacity. Controlling it requires matching the workload model cleanly; recording **scheduled arrival, actual dispatch, and completion timestamps**; reconciling **planned, sent, completed, missed, rejected, timed-out, and in-flight counts**; and building async generators with **bounded concurrency, strict deadlines, and schedule-lag telemetry**. HdrHistogram-style correction offers a **supplementary analytical estimate under explicit assumptions**, yet never substitutes for actually sent traffic or fixes an undersized generator. Always present **p99 alongside availability, load coverage, generator health, and origin resource telemetry**, verify with fault injection across both database and generator stalls, and declare SLO compliance at a target rate only when **the experiment actually delivered that load**.
