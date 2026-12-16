# Stopping Conditions, Iteration Counts, and Convergence Criteria

## Learning objectives

After this lesson, learners will be able to:

- Explain how a dataflow graph uses a **feedback loop** to update state across multiple iterations.
- Distinguish stopping conditions based on fixed iteration counts, business conditions, and convergence criteria driven by error or rate of change.
- Choose among absolute tolerance, relative tolerance, residual, objective improvement, and multi-iteration stability conditions.
- Configure `maxIterations`, deadlines, resource limits, and handling policies when an algorithm fails to converge.
- Distinguish **convergence**, **termination**, **quiescence**, timeout, and deadlock.
- Analyze oscillation, divergence, non-finite values, delayed data, and inconsistent state in distributed loops.
- Design stop signal emission, draining of in-flight work, checkpointing, and safe cancellation of feedback branches.
- Implement a fixed-point iteration loop in Java and verify results under bounded convergence criteria.

In **Dataflow Programming**, a graph can contain a feedback loop: the result of one processing pass returns as input to the next pass. This structure appears in iterative algorithms, controllers, signal processing, optimization, machine learning models, and continuous state-updating pipelines. A loop is operationally meaningful only when the system knows **when to keep running and when to stop**.

Some problems must run exactly `N` rounds, some run until error is small enough, and some workflows stop when a business state occurs. Regardless of choice, an upper bound is still needed to prevent infinite loops. In distributed pipelines, halting computation also requires confirming that no tasks or messages from an older round are still generating new results.

## 1. Feedback loops and state across iterations

A feedback loop takes the current state, computes the next state, and feeds the result back into the processing loop:

```mermaid
flowchart LR
    INIT["Initial state x₀"] --> STEP["Transform / iteration step"]
    STEP --> NEXT["Next state xₙ₊₁"]
    NEXT --> CHECK{"Stop condition?"}
    CHECK -->|"Not yet"| STEP
    CHECK -->|"Yes"| OUT["Final result"]
```

Let `x_n` be the state after round `n`. A deterministic iteration has the form:

\[
x_{n+1}=F(x_n)
\]

Where `F` is one iteration's transformation. With multiple states or multiple actors, `x_n` may be a vector, a keyed map, or a set of tokens carrying the same `iterationId`.

For example, an optimization pipeline may update model parameters each round. A controller may compare measured values with a setpoint and compute a new control command. A label propagation algorithm may send new labels across graph edges until no labels change.

### 1.1. What steps make up one iteration?

A controlled loop typically performs:

1. Read the start-of-round state snapshot `x_n`.
2. Compute intermediate values from that snapshot.
3. Combine branch results and produce candidate state `x_{n+1}`.
4. Check errors, limits, and stopping conditions.
5. If continuing, commit the new state and increment the iteration counter.
6. If stopping, emit the final result and prevent the loop from spawning further rounds.

A crucial detail is **when state commits occur**. If one branch reads `x_n` while another branch has partially updated toward `x_{n+1}`, the loop can mix two versions. Specify which snapshot each round reads and when new state becomes the next round's input.

### 1.2. Synchronous vs. asynchronous feedback

In epoch-synchronous loops, all tasks of round `n` finish before state `x_{n+1}` is published. This makes iteration counting and state comparison straightforward.

In asynchronous loops, actors may update state immediately upon receiving tokens. One actor might already process round `n+1` while another is still in round `n`. This can improve progress rate, yet makes convergence criteria harder to evaluate: an observed snapshot may omit in-flight updates.

## 2. Types of stopping conditions

No single stopping condition suits all algorithms. Before choosing, determine what constitutes completion and the consequences of stopping too early or running too long.

| Stopping type | Condition | Example |
| --- | --- | --- |
| **Fixed iteration count** | Exactly `N` rounds executed | Run 20 training epochs |
| **Convergence-based** | Error or change below threshold | Iterate until residual below `ε` |
| **Business condition** | Target business state reached | Order transitions to `APPROVED` or `REJECTED` |
| **No-progress** | No state/result changes over several rounds | Graph propagation stops updating labels |
| **Deadline/time budget** | Allowed time exhausted | Stop optimization after 2 seconds |
| **Resource budget** | Allowed call count, cost, or memory exhausted | At most 100 external queries |
| **External cancellation** | User or supervisor requests stop | Cancel an unneeded workflow |
| **Source completion** | Finite source ended and remaining data drained | Complete final batch |

### 2.1. Fixed iteration count

With a fixed count:

\[
stop \iff n \geq N
\]

The advantage is predictable workload and easy testing. The downside is that `N` rounds do not guarantee convergence. If `N` is too small, results may lack accuracy; if too large, the system wastes time and resources on rounds that add no value.

Fixed counts suit cases where iteration count is part of the algorithm or contract, such as a prescribed number of epochs, simulation steps, or updates. If result quality matters, track convergence metrics even when iteration count is fixed.

### 2.2. Convergence-based stopping

For fixed-point problems, we expect:

\[
x_{n+1}\approx x_n
\]

A simple criterion:

\[
\|x_{n+1}-x_n\| \leq \varepsilon
\]

This only tells us two consecutive states are close under the chosen norm. It does not automatically prove correctness or convergence to the desired solution. Properties of `F`, residuals, objectives, and true error must be considered.

### 2.3. Business condition

A workflow may stop upon reaching a business state, for example:

```text
WHILE status == PENDING:
    evaluate payment
    if payment confirmed: status = SETTLED
    if payment rejected:  status = FAILED
```

The stopping condition here is `SETTLED` or `FAILED`, not "queue has no tokens left." If the payment service has not yet responded, the workflow remains pending. A separate deadline and retry/failure policy are needed.

### 2.4. No-progress stopping

A loop may stop when nothing changes:

\[
\Delta_n = \#\{state\ entries\ changed\ in\ iteration\ n\}
\]

\[
stop \iff \Delta_n=0
\]

For instance, a label propagation algorithm traverses the entire graph and no node changes its label. Still, if messages remain in flight or partitions have not finished, `Δ_n=0` at a single worker is insufficient to conclude the entire network has stopped updating.

## 3. Choosing convergence criteria

Convergence criteria must reflect the mathematical or business goal of the iteration. Too loose a threshold stops with inaccurate results; too tight a threshold prolongs execution, hits floating-point limits, or never terminates.

### 3.1. Absolute tolerance

Absolute difference:

\[
\Delta_n=\|x_{n+1}-x_n\|
\]

Stop when:

\[
\Delta_n\leq\varepsilon_{abs}
\]

Absolute tolerance fits when quantity magnitude has fixed physical or domain meaning, e.g., temperature error under `0.01 °C` or position error under `1 mm`.

### 3.2. Relative tolerance

When data spans wide magnitudes, absolute error can judge unfairly. Relative tolerance compares the difference to state magnitude:

\[
\Delta_{rel}=\frac{\|x_{n+1}-x_n\|}{\max(\|x_{n+1}\|,s)}
\]

Where `s` is a positive scale floor preventing division by zero or tiny values. Stop when:

\[
\Delta_{rel}\leq\varepsilon_{rel}
\]

### 3.3. Combining absolute and relative tolerance

A widely used criterion is:

\[
\|x_{n+1}-x_n\|\leq
\varepsilon_{abs}+\varepsilon_{rel}\|x_{n+1}\|
\]

Absolute tolerance governs near zero; relative tolerance adapts to large state magnitudes. For vectors or matrices, pick an appropriate norm such as L1, L2, or infinity norm.

### 3.4. Problem residual

In many problems, a small step difference does not prove the solution is valid. Instead, measuring the **residual** shows how closely equations or constraints are satisfied.

For solving `Ax=b`, the residual is:

\[
r_n=Ax_n-b
\]

Stop when:

\[
\|r_n\|\leq\varepsilon
\]

For fixed-point iteration `x=F(x)`, the residual can be:

\[
r_n=F(x_n)-x_n
\]

Residuals tie directly to solution conditions, often giving stronger meaning than comparing two consecutive outputs. Scaling and domain conditions still require normalization.

### 3.5. Objective improvement

In optimization, an objective function `J(x_n)` can be tracked. One criterion is small relative improvement:

\[
\frac{|J(x_{n+1})-J(x_n)|}{\max(|J(x_n)|,s)}
\leq\varepsilon_J
\]

This helps when the objective flattens out. However, a flat objective does not always imply parameters converged or all constraints are met; combine with gradient norm, feasibility residual, or domain conditions.

### 3.6. Stability across multiple rounds

A single small difference might just be random fluctuation or an incidental no-op step. Require the criterion to hold for `K` consecutive rounds:

\[
stop \iff \Delta_n\leq\varepsilon
\quad\text{for }K\text{ consecutive iterations}
\]

This lowers the chance of stopping on a transient sample, at the cost of extra verification rounds. Choose `K` based on noise level and per-round cost.

## 4. Upper bounds and policies when convergence fails

A tolerance-driven loop may still never reach its threshold—for example, if the transform oscillates, diverges, has noise, or uses a tolerance finer than achievable numerical precision. Therefore, **`maxIterations` is a safety guardrail**, even when convergence is the primary stopping rule.

A practical stopping condition may look like:

\[
stop = converged \lor (n\geq N_{max}) \lor deadline \lor cancelled
\]

Results must distinguish the stopping reason:

| Termination status | Meaning | Downstream action |
| --- | --- | --- |
| `CONVERGED` | Met convergence criteria | Publish result per contract |
| `MAX_ITERATIONS` | Exhausted round budget without converging | Accept approximation, retry, or report unmet |
| `DEADLINE_EXCEEDED` | Exhausted time budget | Return timeout status or best saved result |
| `CANCELLED` | Cancellation requested | Stop spawning new rounds, clean up resources |
| `DIVERGED` | Error/residual grew past bounds or invalid values appeared | Halt and report algorithm/data error |
| `FAILED` | A processing step failed | Apply retry/fallback/failure propagation |
| `BUSINESS_TERMINAL` | Reached terminal business state | Advance workflow to next stage |

Do not return a plain boolean `success` if downstream needs to tell convergence apart from hitting the iteration limit. `MAX_ITERATIONS` is not synonymous with `CONVERGED`.

### 4.1. Detecting divergence and oscillation

Signals to watch:

- Residual growing steadily across rounds.
- State norm exceeding domain bounds.
- Values turning into `NaN`, `+Infinity`, or `-Infinity`.
- State alternating between two or more values (*oscillation*).
- Objective moving opposite to expected algorithmic monotonicity.
- No progress despite many rounds run.

A simple detector keeps a sliding window of the last `K` residuals and halts if they increase monotonically or cross a safety threshold. For algorithms where temporary residual increases are valid, do not treat every uptick as divergence; base criteria on algorithmic properties.

### 4.2. Damping and relaxation

For some iterations, oscillation can be damped via relaxation:

\[
x_{n+1}=(1-\alpha)x_n+\alpha F(x_n)
\]

Where `α` is the relaxation factor. `α=1` is a full update; `0<α<1` reduces step size. Choosing `α` can improve stability in some problems, though it does not guarantee convergence for every `F`. Validate per domain and algorithmic analysis.

## 5. Estimating iteration count

For fixed counts, iteration numbers usually come from algorithm requirements, experience, or benchmarks. If the transformation is a *contraction* with factor `q`, `0<q<1`, rounds required for a target accuracy can be bounded.

For fixed-point iteration:

\[
\|F(x)-F(y)\|\leq q\|x-y\|
\]

A common *a posteriori* error bound is:

\[
\|x_n-x^*\|\leq
\frac{q}{1-q}\|x_n-x_{n-1}\|
\]

where `x*` is the fixed point. Given a valid `q`, the difference between two rounds bounds error to the solution. Without contraction or equivalent assumptions, do not treat this formula as a general guarantee.

From the *a priori* bound:

\[
\|x_n-x^*\|\leq
\frac{q^n}{1-q}\|x_1-x_0\|
\]

we can pick `n` so the right-hand side does not exceed tolerance, estimating the iteration budget prior to execution.

### 5.1. Estimation example

Suppose `q=0.5`, `||x_1-x_0||=1`, and desired error bound is under `0.001`:

\[
\frac{0.5^n}{1-0.5}\times1\leq0.001
\]

\[
0.5^n\leq0.0005
\]

This implies `n` needs at least 11 rounds. This is an estimate under the stated contraction and bounds; actual runtime still depends on per-iteration cost and scheduler overhead.

## 6. Stopping loops in distributed dataflow

In a single process, counters and state can be inspected immediately after each round. In distributed graphs, actors run concurrently, messages may be in transit, and each partition can see a different snapshot.

**An empty queue at one worker does not prove the whole graph has finished.** Messages may still be on the network, callbacks running, timers about to fire tokens, or other actors preparing to emit more work.

### 6.1. Termination vs. quiescence

- **Local quiescence:** one actor currently has no work to run.
- **Global quiescence:** all actors are idle and no messages/work remain in flight within the considered scope.
- **Termination:** the workflow met its contractual stopping condition; no source is allowed to generate additional work for that workflow.
- **Convergence:** state reached the algorithm's stability/error criterion.

These terms are not synonymous. A graph may be temporarily quiescent yet not terminated because a source can still emit tokens. An algorithm may have converged yet still need to drain final outputs. A workflow may terminate due to a deadline despite not converging.

### 6.2. Conditions for detecting global termination

A termination detection protocol typically checks all of:

1. No actor is executing or holding unfinished tasks.
2. No tokens/messages reside in channels, queues, or transit.
3. No callbacks, timers, retries, or async requests retain permission to emit more tokens.
4. Input sources are closed or the coordinator decided not to accept further data for that epoch.
5. Required results are committed/checkpointed per contract.

Distributed systems may use coordinators, barriers, epoch markers, acknowledgements, or termination detection algorithms. Merely checking `queue.isEmpty()` at an instant is insufficient.

### 6.3. Iteration/epoch barriers

A clear way to organize execution is tagging tokens with `iterationId`. Workers process all data for epoch `n`, emit results, and signal completion. The coordinator waits for the epoch barrier before:

- Aggregating convergence metrics.
- Deciding whether to proceed to epoch `n+1` or stop.
- Publishing a consistent state snapshot.
- Sending a close signal or starting the next epoch.

```mermaid
flowchart TD
    START["Epoch n"] --> WORKERS["Workers process partitions"]
    WORKERS --> DRAIN["Drain messages / await barrier"]
    DRAIN --> METRIC["Aggregate residual / delta"]
    METRIC --> CHECK{"Converged or limit reached?"}
    CHECK -->|"No"| NEXT["Commit state n+1"]
    NEXT --> START2["Epoch n+1"]
    START2 --> WORKERS
    CHECK -->|"Yes"| FINAL["Commit final state and stop"]
```

Barriers raise per-round latency by waiting on the slowest partition, yet allow convergence criteria to evaluate over a complete snapshot. With barrier-free asynchronous algorithms, another snapshot/termination detection protocol is needed so conclusions are not drawn from incomplete data.

## 7. Feedback loops, initial tokens, and stopping conditions

A feedback channel typically needs an initial token so the first actor can run. That token can be initial state `x_0`. Each round produces `x_{n+1}` and returns it to the channel.

```mermaid
flowchart LR
    INIT["Initial state x₀"] --> ITER["Iteration actor"]
    ITER --> STATE["State xₙ₊₁"]
    STATE --> GUARD{"Continue?"}
    GUARD -->|"Yes"| FEEDBACK["Feedback channel"]
    FEEDBACK --> ITER
    GUARD -->|"No"| RESULT["Final output"]
```

The guard must evaluate committed state and aggregated metrics for the matching iteration. If a branch can still emit a token for an old epoch after the guard chose to stop, that token could accidentally re-trigger a round or overwrite the final result.

### 7.1. Controlled shutdown

When the stopping condition holds:

1. Stop emitting tasks/tokens for the next iteration.
2. Wait for or cancel current-iteration tasks per policy.
3. Drain accepted messages if results must be preserved.
4. Commit the final snapshot and termination status.
5. Close feedback channels or emit `Stop(epoch)` so downstream actors free state.
6. Release buffers, leases, connections, and held resources.

Do not merely sever a feedback edge and abandon waiting actors. They may hold threads, buffers, or join state indefinitely.

### 7.2. Epoch fencing

Tokens should carry `runId` and `iterationId`. Once halted at epoch `n`, the runtime can reject tokens from older epochs or tokens generated after the run closed. This is vital when async tasks complete late or retry after timeouts.

Example:

```text
(run=R-9, iteration=12, state=...)
(run=R-9, iteration=13, state=...)
Stop(run=R-9, finalIteration=13)
```

If an old callback emits `(R-9, iteration=12)` after iteration 13 committed, the coordinator identifies it as stale and prevents overwriting the final state.

## 8. Update synchronization and convergence criteria

In multi-actor graphs, how state updates propagate affects how convergence is interpreted.

### 8.1. Jacobi-style updates

Every actor reads snapshot `x_n`, computes its update independently, and commits together to form `x_{n+1}` after a barrier. No actor sees another's updates within the same round.

Advantages:

- Easy to produce consistent snapshots.
- Round outcomes depend little on worker scheduling order if calculations are pure.
- Easy to aggregate residuals or deltas after the barrier.

The trade-off is maintaining snapshots and awaiting barriers; data may take an extra round to reach other actors.

### 8.2. Gauss-Seidel-style or asynchronous updates

Actors can use the latest updated values immediately instead of waiting for all actors to complete an epoch. This can converge faster for some problems, though update order influences intermediate trajectories and results.

With asynchronous updates, define:

- Which value counts as latest and its version.
- Whether updates can be applied multiple times or out of order.
- Which snapshot residuals are measured against.
- Fairness guarantees so every partition eventually receives updates.
- When no in-flight updates can be confirmed remaining.

A small delta on a single partition cannot serve as proof that the entire graph converged.

### 8.3. Multi-round stable output

A system may require output to remain unchanged for `K` consecutive epochs. This applies neatly to graph propagation or classification states. However, confirmation that all outputs of each epoch completed is mandatory. If just one partition lagged due to delayed messages, output may briefly appear static before changing later.

## 9. Java 17: fixed-point iteration with tolerance and maxIterations

The following example solves the fixed point of:

\[
x=\cos(x)
\]

We iterate `x_{n+1}=cos(x_n)` until consecutive differences are small enough or `maxIterations` is reached. The `cos` function has a fixed point in the domain considered; this example illustrates stopping conditions rather than a distributed dataflow framework.

```java
public class FixedPointIterationDemo {
    enum StopReason {
        CONVERGED,
        MAX_ITERATIONS,
        NON_FINITE
    }

    record Result(
        double value,
        int iterations,
        double lastDelta,
        StopReason reason
    ) {}

    static Result solve(
        double initial,
        double absTolerance,
        double relTolerance,
        int maxIterations
    ) {
        if (!Double.isFinite(initial)
                || absTolerance < 0
                || relTolerance < 0
                || maxIterations <= 0) {
            throw new IllegalArgumentException("Invalid iteration settings");
        }

        double current = initial;
        double lastDelta = Double.POSITIVE_INFINITY;

        for (int iteration = 1; iteration <= maxIterations; iteration++) {
            double next = Math.cos(current);
            if (!Double.isFinite(next)) {
                return new Result(current, iteration, lastDelta,
                    StopReason.NON_FINITE);
            }

            lastDelta = Math.abs(next - current);
            double scale = Math.max(Math.abs(next), Math.abs(current));
            double tolerance = absTolerance + relTolerance * scale;

            if (lastDelta <= tolerance) {
                return new Result(next, iteration, lastDelta,
                    StopReason.CONVERGED);
            }

            current = next;
        }

        return new Result(current, maxIterations, lastDelta,
            StopReason.MAX_ITERATIONS);
    }

    public static void main(String[] args) {
        Result result = solve(1.0, 1e-10, 1e-10, 1_000);
        System.out.println(result);
    }
}
```

Run with JDK 17 or newer:

```bash
javac FixedPointIterationDemo.java
java FixedPointIterationDemo
```

Converges approximately to:

```text
Result[value=0.739085133..., iterations=..., lastDelta=..., reason=CONVERGED]
```

Exact iteration count depends on tolerances and floating-point rounding. The program distinguishes `CONVERGED` from `MAX_ITERATIONS`; if the limit is hit before convergence, callers can keep the closest estimate while reporting status accurately.

### 9.1. What does the example verify?

- `lastDelta` measures the difference between two consecutive states.
- Combining absolute and relative tolerance handles both near-zero regions and large values.
- `maxIterations` guarantees a bounded loop.
- `Double.isFinite` halts continuation on `NaN` or infinity.
- `StopReason` exposes why iteration ended so downstream does not mistake hitting the round cap for convergence.

**Limitation:** a small `lastDelta` is the chosen stopping criterion here, not universal proof that every problem found a valid solution. In real problems, measure residuals or optimality conditions tied to the domain.

## 10. Java: bounded asynchronous iteration

With an asynchronous step, loops can be built with `CompletableFuture`. Avoid unbounded synchronous recursive chains; the following example uses an executor and a coordinator method to schedule the next round once the current future completes.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.function.Function;

public class AsyncIterationDemo {
    record State(double value, int iteration) {}
    record Result(State state, boolean converged) {}

    static CompletableFuture<Result> iterate(
        State initial,
        int maxIterations,
        double tolerance,
        Executor executor,
        Function<Double, CompletableFuture<Double>> asyncStep
    ) {
        CompletableFuture<Result> result = new CompletableFuture<>();
        schedule(initial, maxIterations, tolerance, executor, asyncStep, result);
        return result;
    }

    private static void schedule(
        State state,
        int maxIterations,
        double tolerance,
        Executor executor,
        Function<Double, CompletableFuture<Double>> asyncStep,
        CompletableFuture<Result> result
    ) {
        if (state.iteration() >= maxIterations) {
            result.complete(new Result(state, false));
            return;
        }

        CompletableFuture<Double> step;
        try {
            step = asyncStep.apply(state.value());
        } catch (Throwable error) {
            result.completeExceptionally(error);
            return;
        }

        step.whenCompleteAsync((next, error) -> {
            if (error != null) {
                result.completeExceptionally(error);
                return;
            }
            if (next == null || !Double.isFinite(next)) {
                result.completeExceptionally(
                    new IllegalStateException("Invalid next state"));
                return;
            }

            State updated = new State(next, state.iteration() + 1);
            if (Math.abs(next - state.value()) <= tolerance) {
                result.complete(new Result(updated, true));
            } else {
                executor.execute(() -> schedule(
                    updated, maxIterations, tolerance,
                    executor, asyncStep, result));
            }
        }, executor);
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            Function<Double, CompletableFuture<Double>> step = value ->
                CompletableFuture.supplyAsync(() -> Math.cos(value), executor);

            Result result = iterate(
                new State(1.0, 0), 1_000, 1e-10, executor, step
            ).join();

            System.out.println(result);
        } finally {
            executor.shutdown();
        }
    }
}
```

Run:

```bash
javac AsyncIterationDemo.java
java AsyncIterationDemo
```

The example shows an asynchronous step completing before deciding whether to schedule the next step. `maxIterations` caps iterations and exceptions propagate to the result future.

**Limitation:** this is a sequential per-iteration async loop; it does not yet implement cancellation tokens, deadlines, retries, or checkpoints. In production systems, pass cancellation state into `asyncStep`, prevent scheduling new rounds post-cancellation, and handle already-running tasks completing late. Never call `join()` on the sole worker thread needed by callbacks to complete.

## 11. Common mistakes when designing stopping conditions

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Tolerance only, no max iteration | Loop can run forever | Always enforce iteration/deadline bounds |
| Confusing `MAX_ITERATIONS` with `CONVERGED` | Unmet result published as converged | Return explicit stop reasons |
| Measuring only delta between two rounds | Consecutive states close while residual remains large | Measure domain-appropriate residual/constraint/objective |
| Overly tight tolerance | Long runtime or unreachable due to numerical limits | Choose thresholds matching scale and precision |
| Stopping after one unchanged round | May simply be delayed data or unrun partition | Await barrier/global quiescence or K consecutive rounds |
| Treating empty queue as completion | In-flight messages or callbacks may emit more tokens | Use termination detection and close signals |
| Missing iteration IDs | Stale results may overwrite newer state | Use `runId`/epoch/version |
| Cancelling loop without cleanup | Leaks permits, buffers, connections, and tasks | Drain/cancel/release per lifecycle |
| Not detecting `NaN`/Infinity | Comparison criteria may behave unexpectedly | Check finiteness and domain bounds |
| Asynchronous updates evaluated as synchronous snapshots | Premature convergence conclusion | Define snapshots, watermarks, or distributed convergence protocols |

## 12. Observing and testing loops

Record per run and iteration:

| Metric | Meaning |
| --- | --- |
| `iteration_count` | Number of completed iterations |
| `iteration_duration_seconds` | Duration of each iteration |
| `state_delta` | Change between two snapshots |
| `residual_norm` | Degree of equation/solution constraint violation |
| `objective_value` | Objective function value, if applicable |
| `convergence_streak` | Consecutive rounds meeting stability criterion |
| `in_flight_messages` | Messages still in transit for the active round |
| `pending_actors` | Actors not yet finished with epoch |
| `stop_reason` | Termination cause: converged, max, deadline, cancel, error |
| `last_progress_timestamp` | Last timestamp when state or tokens made progress |

These are suggested metric names. Specific `runId`, `iterationId`, and keys belong in controlled logs/traces or metadata; never use unique IDs as unbounded-cardinality metric labels.

### 12.1. Test scenarios to cover

1. **Fast convergence:** criterion met before `maxIterations`; stop reason must be `CONVERGED`.
2. **Non-convergence:** `maxIterations` reached before tolerance; result must report `MAX_ITERATIONS`.
3. **Divergence:** residual grows or state exits domain; halt under safety policy.
4. **Oscillation:** state alternates between two values; verify oscillation/no-progress detection.
5. **Non-finite values:** `NaN` or infinity must not count as a small delta.
6. **One slow partition:** do not conclude convergence before epoch passes the barrier.
7. **Late messages:** old-epoch tokens must not overwrite newer state.
8. **Cancellation:** no new iterations scheduled and held resources freed.
9. **Restart:** restore iteration counter, snapshot, and needed metrics from checkpoint.
10. **Deadline:** stop within budget and clearly report best saved result if any.

## 13. Process for designing stopping conditions

1. **Identify semantics:** is the loop finding a fixed point, optimizing, propagating state, or waiting on a business condition?
2. **Define state:** which fields update, which version belongs to the same iteration, and when are snapshots committed?
3. **Select primary criterion:** fixed count, residual, delta, objective, business state, or no-progress.
4. **Select scale/tolerance:** absolute, relative, norm, and consecutive stable rounds.
5. **Set safety bounds:** max iterations, deadline, resource budget, and cancellation.
6. **Define non-convergent output:** return best-so-far, retry, fallback, or fail?
7. **Design termination protocol:** close sources, barrier/drain messages, halt new rounds, and clean up actors.
8. **Attach epoch/version:** reject stale updates after committing newer state or halting a run.
9. **Measure and test:** delta, residual, queue/in-flight depth, iteration duration, stop reason, and restart recovery.

## 14. Practice exercises

### Exercise 1: selecting stopping conditions

Pick an appropriate criterion and explain for each scenario:

1. A training job must run exactly 30 epochs per configuration.
2. A solver iterates until the residual is below `1e-6`.
3. A payment workflow ends when status becomes `SETTLED` or `FAILED`.
4. A label propagation algorithm stops when no nodes change after the entire graph finishes an epoch.

### Exercise 2: absolute and relative tolerance

An iteration has two consecutive states:

```text
x_n     = 1,000,000
x_(n+1) = 1,000,000.5
```

1. What is the absolute delta?
2. Roughly what is the relative delta?
3. Why might absolute tolerance `0.01` and relative tolerance `1e-6` lead to different decisions?

### Exercise 3: iteration limits

An algorithm stops when `delta <= 1e-5` or `n >= 500`.

1. If round 320 achieves delta `8e-6`, what is the stop reason?
2. If at round 500 delta is still `2e-4`, what is the stop reason?
3. Why shouldn't both cases be returned as `success=true` without detailed status?

### Exercise 4: distributed termination

Three workers all report empty local queues. The coordinator is about to conclude the graph finished.

1. Give at least three reasons that conclusion could be wrong.
2. What extra conditions must be verified to confirm global termination?
3. How do epoch barriers assist convergence criteria?

### Exercise 5: feedback and stale updates

Run `R-5` committed iteration 12 and decided to stop. A callback from iteration 11 finishes late and sends a state update.

1. Why must this update be recognized as stale?
2. What metadata is needed on the token?
3. How should the coordinator handle that update?

### Exercise 6: distinguishing convergence from termination

A pipeline hits `maxIterations=100` while residual remains large. Has it terminated? Has it converged? State the appropriate termination status and downstream options.

### Reference answers

- **Exercise 1:** (1) Fixed iteration count; (2) Residual-based convergence with max iterations; (3) Business terminal condition with deadline; (4) No-progress after global barrier/termination check, not based solely on a single worker lacking updates.
- **Exercise 2:** Absolute delta is `0.5`; relative delta is roughly `0.5/1,000,000.5 ≈ 5×10^-7`. Absolute tolerance `0.01` fails since `0.5 > 0.01`; relative tolerance `1e-6` passes since `5×10^-7 < 1e-6`. Pick criteria suited to domain scale.
- **Exercise 3:** Round 320 is `CONVERGED`; round 500 is `MAX_ITERATIONS`. The latter failed the quality criterion, so downstream must know in order to accept best-so-far, retry, or report unmet quality.
- **Exercise 4:** Messages may still be on the network, callbacks executing, timers/retries about to emit tokens, or sources still open. Must verify no active actors, no in-flight messages/work, no emitting producers, all partitions/epochs closed, and results committed. Barriers let metrics compute over a complete snapshot.
- **Exercise 5:** Iteration 11 is older than committed iteration 12; accepting it could overwrite final state. Tokens need `runId`, `iterationId`, and appropriate version/key. The coordinator rejects or logs it diagnostically without applying it to closed state.
- **Exercise 6:** The workflow terminated by hitting the iteration limit, yet did not converge. Stop reason is `MAX_ITERATIONS`; downstream can accept the approximation per policy, rerun with different settings, or raise a quality error.

## Summary

A feedback loop needs explicit stopping conditions to govern iteration count, result quality, and resources. Fixed counts suit scenarios where iteration count is required; convergence criteria suit cases where delta, residual, or objective measures the goal; business conditions suit stateful workflows. Regardless of method, always enforce max iterations, deadlines, and explicit stop reasons. In distributed dataflow, **convergence is not synonymous with termination or quiescence**: consistent snapshots, in-flight messages, callbacks, sources, and feedback tokens must all be accounted for before closing the loop. Attaching iteration IDs, barriers/checkpoints, cancellation, and proper lifecycle cleanup allows controlled halting without stale updates corrupting final state.