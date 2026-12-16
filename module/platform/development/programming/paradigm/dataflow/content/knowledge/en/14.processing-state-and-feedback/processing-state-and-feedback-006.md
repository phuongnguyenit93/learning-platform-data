# Modeling Loops with Feedback Data

In a dataflow graph, each node performs a transformation and each edge passes tokens from one node to another. Many pipelines are DAGs: data flows from inputs to outputs without returning to earlier nodes. Yet many problems require **repeating computation based on newly produced results**: updating state, refining an estimate, iterating until convergence, or continuing until a stopping condition is met.

We can model loops using a **feedback edge** that routes output tokens from one computation round back to the input of the next round. Tokens on this edge typically carry current state, iteration count, and control information such as `continue` or `done`. This representation clarifies what data feeds the next round, what condition permits another iteration, and when results are emitted.

For example, a square-root algorithm can start from an initial estimate `x0`, compute a new estimate `x1`, and feed `x1` into the next iteration. The loop does not need a mutable variable modified by multiple nodes; state becomes a token flowing over the feedback edge. This perspective fits the dataflow model and aids analysis of ordering, determinism, deadlocks, and resources.

This lesson belongs to the **Processing State and Feedback** chapter of the `DATAFLOW_PROGRAMMING` module. We will explore feedback loop structure, initial tokens/delays, recurrences, termination and convergence conditions, Java implementations, and considerations for KPN, SDF, `CompletableFuture`, and Reactive Streams.

## Learning objectives

After this lesson, you will be able to:

1. Represent a loop using a feedback edge and state tokens in a dataflow graph.
2. Distinguish initial state, current-iteration state, and final result.
3. Explain why cycles require initial tokens/delays to start in many dataflow models.
4. Write a recurrence and define continuation conditions, convergence criteria, and iteration bounds.
5. Distinguish bounded loops, convergence loops, and continuous feedback streams.
6. Identify deadlocks, unstable feedback loops, unbounded feedback, and state contention.
7. Implement a deterministic loop in Java and select suitable coordination for asynchronous processing.

## 1. From control-flow loops to data-driven loops

In sequential programming, loops are usually written using a variable mutated across iterations:

```java
while (!done) {
    state = update(state, input);
    done = shouldStop(state);
}
```

In dataflow, the same behavior can be modeled as a graph: an actor receives a state token, computes the next state, and sends that token back to the actor's input for the next round. A branch decides whether the token loops back or exits to final output.

```mermaid
flowchart LR
    I["Input / parameters"] --> C["Compute next state"]
    D["Initial state token"] --> C
    C --> Q{"Continue?"}
    Q -->|"Yes: state token"| F["Feedback edge / delay"]
    F --> C
    Q -->|"No: final state"| O["Output"]
```

The feedback edge is part of the data graph. It expresses that the previous round's result becomes the next round's input data. The `Continue?` node checks the stop condition; tokens loop back only when iteration must proceed.

### What data does a feedback edge carry?

A feedback token should carry enough context so the next execution is well-defined. A general structure may include:

| Field | Meaning |
| --- | --- |
| `state` | Current state of the algorithm or entity. |
| `iteration` | Number of iterations executed, for limits and observability. |
| `inputId` / `correlationId` | Associates state with the original request or data stream. |
| `status` | `CONTINUE`, `CONVERGED`, `FAILED`, or another defined control state. |
| `metrics` | Error residual, state delta, or necessary diagnostic info. |

Not every problem needs all fields. What matters is that the token describes state explicitly without relying on a global variable mutated implicitly elsewhere.

### State as data, not hidden side effects

If actor A updates a shared variable and actor B reads it, execution order and synchronization affect results. When state is emitted as an immutable token, the feedback edge makes explicit which version is being processed. This helps:

- Track state across iterations.
- Replay a computation round from a saved input token.
- Unit-test the state transition function in isolation.
- Prevent multiple actors from concurrently mutating the same object.
- Attach versions/iterations to detect stale results or duplicate tokens.

## 2. Initial tokens and delays on cycles

A feedback loop forms a data cycle. If every actor in the cycle begins by reading a token from its feedback input, yet that edge starts empty, no actor can execute to produce the first token. Therefore, many dataflow models require an **initial token** or **delay** on at least one edge to bootstrap the cycle.

```mermaid
flowchart LR
    A["Actor A"] -->|"next state"| B["Actor B"]
    B -->|"feedback"| D["Delay: initial token s0"]
    D --> A
```

`Delay` is not a new computation; it supplies pre-existing state so the cycle can start. Once `A` and `B` process the initial token, they produce the next token for the following round.

### Without an initial token: cycles can deadlock

Suppose actor `A` must read `B→A` before writing `A→B`, and actor `B` must also read `A→B` before writing `B→A`. If both edges are empty, both actors block on reads; neither reaches its write operation. This is deadlock caused by a tokenless cycle.

### With an initial token: the cycle can progress

If `B→A` holds token `s0`, `A` can run first, producing a new token for `B`; `B` then produces the next feedback token. The initial token breaks the initial wait cycle.

However, an initial token **does not guarantee** that every loop terminates or progresses forever. An actor might emit an invalid token, fail to emit a next token, or control conditions might block the feedback branch. Each actor's logic and error policy must be analyzed.

### Initial tokens in KPN and SDF

- In **Kahn Process Networks (KPN)**, reading from an empty channel blocks, while writing is non-blocking in unbounded channels. An initial token on the cycle allows the first process to pass its read and begin computing.
- In **Synchronous Dataflow (SDF)**, delays/initial tokens on feedback edges affect firing feasibility and periodic schedules. Initial tokens must be factored into occupancy equations and admissible schedules.
- In bounded-queue implementations, initial tokens consume queue capacity; furthermore, `write` can block when a queue is full. Deadlocks from capacity limits and read/write ordering must then be analyzed.

An initial token represents the cycle's initial state data. Do not confuse it with an arbitrary default value: it must make sense for the problem, such as initial filter state, initial guess, or a state version restored from a checkpoint. In multi-input graphs, initial token placement and count must suffice so at least one initial firing has enough tokens on every required input port; adding one token to an arbitrary edge does not automatically make the whole cycle ready.

## 3. Describing loops via recurrences

A loop can be described using state `s_n` at round `n` and transition function `F`:

```text
s_(n+1) = F(s_n, input)
```

Where:

- `s_n` is the state token entering the `n`-th iteration.
- `input` represents parameters or input data held constant during iteration.
- `F` is a deterministic transformation producing the next state.
- `s_(n+1)` is emitted on the feedback edge or routed to final output if the stop condition is met.

An explicit recurrence separates **computation logic** from **coordination logic**. `F` returns the next state; a control actor decides whether that token loops back or terminates.

### Example: iterative square root

To compute the square root of a positive number `a`, Newton's iteration can be used:

```text
x_(n+1) = 0.5 * (x_n + a / x_n)
```

Start from an initial estimate `x_0 > 0`. Each round produces a new estimate from the prior state. When the difference between `x_(n+1)` and `x_n` is small enough, or max iterations are reached, finalize the result.

```mermaid
flowchart TD
    S["Initial token: x0, a, iteration=0"] --> N["Newton update F(x, a)"]
    N --> E["Compute delta = |xNext - x|"]
    E --> G{"delta <= tolerance?"}
    G -->|"No, iteration < max"| F["Feedback token: xNext"]
    F --> N
    G -->|"Yes"| O["Emit converged result"]
    G -->|"Max reached"| M["Emit limit result / non-converged"]
```

The loop has two independent stopping conditions: error convergence and a resource limit on iteration count. With only an error condition, a tricky input or floating-point precision issue can cause an infinite loop. With only an iteration limit, the algorithm always halts but may fall short of required accuracy.

### State tokens should be immutable

Rather than mutating `x` inside a shared object, each firing creates a new state:

```text
IterationState(
    input = a,
    estimate = xNext,
    iteration = n + 1,
    delta = abs(xNext - x),
    status = CONTINUE | CONVERGED | LIMIT_REACHED
)
```

The new token is the output of one firing; the feedback edge carries it to the next firing. If history must be retained, emit separate diagnostic events instead of storing the entire history inside every state token.

## 4. Termination conditions, convergence, and iteration limits

A feedback loop needs rules deciding when to continue and when to terminate. Common condition types:

| Condition | Example | Meaning |
| --- | --- | --- |
| **Predicate on state** | `error <= epsilon` | Terminates when state satisfies quality criteria. |
| **Max iterations** | `iteration >= maxIterations` | Protects resources and guarantees an operational bound. |
| **No change** | `newState.equals(oldState)` | Terminates upon reaching a fixed point or no updates. |
| **Control signal** | `STOP` token | External component requests termination per protocol. |
| **Deadline/timeout** | Time budget exhausted | Stops due to time limit; distinguish timeout from convergence. |
| **Input completion** | Receiving EOS from source | No new data remains to feed the loop. |

Do not collapse all cases into `done=true`. Outcomes **CONVERGED**, **MAX_ITERATIONS**, **CANCELLED**, **TIMED_OUT**, and **FAILED** carry distinct meanings. Consumers need to know whether the algorithm stopped by reaching its target or exhausting its budget.

### Absolute error vs. relative error

For a numeric quantity, absolute error can be used:

```text
absoluteError = abs(next - current)
```

Or relative error when value magnitudes vary substantially:

```text
relativeError = abs(next - current) / max(abs(next), scaleFloor)
```

`scaleFloor` avoids dividing by zero or tiny numbers. The `epsilon` threshold must match the units, precision, and numerical conditioning of the problem. Do not apply an arbitrary tolerance constant across all value ranges.

### Convergence is not guaranteed merely by looping

A recurrence may converge, oscillate, diverge, or enter a cycle. For example:

- `x_(n+1) = 0.5 * (x_n + a/x_n)` with `a > 0` and `x_0 > 0` is Newton's method for square root, which under appropriate numerical conditions converges to the square root.
- `x_(n+1) = 2*x_n` with `x_0 != 0` grows in magnitude and diverges.
- `x_(n+1) = -x_n` alternates between two values and does not converge, except when `x_0 = 0`.

Hence, mathematical analysis or input-domain testing of `F` is required. `maxIterations` is an operational guardrail, not proof that the algorithm converges.

### Fixed points

A state `s*` is a fixed point if:

```text
F(s*, input) = s*
```

If the goal is finding a fixed point, the stopping condition can compare `F(s_n)` with `s_n`. In numerical computing, error/tolerance thresholds are typically used instead of strict equality because floating-point rounding may prevent exact equality.

## 5. Java 17 example: state tokens returning via feedback

The example below implements Newton's method for computing square roots. `IterationState` is an immutable token; `step()` takes the current state and produces the next state. `run()` acts as the scheduler: it feeds the new state back to `step()` while status is `CONTINUE`, and emits the result once converged or at the iteration limit.

```java
public class FeedbackLoopDemo {
    enum Status { CONTINUE, CONVERGED, MAX_ITERATIONS }

    record IterationState(
            double target,
            double estimate,
            int iteration,
            double delta,
            Status status) {}

    static IterationState step(IterationState current,
                               double tolerance,
                               int maxIterations) {
        double next = 0.5 * (current.estimate()
                + current.target() / current.estimate());
        double delta = Math.abs(next - current.estimate());
        int nextIteration = current.iteration() + 1;

        Status status;
        if (delta <= tolerance) {
            status = Status.CONVERGED;
        } else if (nextIteration >= maxIterations) {
            status = Status.MAX_ITERATIONS;
        } else {
            status = Status.CONTINUE;
        }

        return new IterationState(current.target(), next,
                nextIteration, delta, status);
    }

    static IterationState run(double target, double tolerance, int maxIterations) {
        if (!Double.isFinite(target) || target <= 0.0) {
            throw new IllegalArgumentException("target must be finite and > 0");
        }
        if (!(tolerance > 0.0) || !Double.isFinite(tolerance)) {
            throw new IllegalArgumentException("tolerance must be finite and > 0");
        }
        if (maxIterations <= 0) {
            throw new IllegalArgumentException("maxIterations must be > 0");
        }

        double initial = Math.max(1.0, target);
        IterationState state = new IterationState(
                target, initial, 0, Double.POSITIVE_INFINITY, Status.CONTINUE);

        while (state.status() == Status.CONTINUE) {
            state = step(state, tolerance, maxIterations);
        }
        return state;
    }

    public static void main(String[] args) {
        IterationState result = run(2.0, 1.0e-12, 100);
        System.out.printf("status=%s iterations=%d estimate=%.12f delta=%g%n",
                result.status(), result.iteration(),
                result.estimate(), result.delta());
    }
}
```

Expected output has status `CONVERGED` and an estimate near `1.414213562373`. Exact iteration count depends on tolerance and floating-point arithmetic. The example uses absolute tolerance for target `2.0`; for domains spanning widely varying magnitudes, use scale-aware or relative error criteria to prevent absolute thresholds from being overly loose for small values.

### Mapping code to the graph

| Java component | Role in the graph |
| --- | --- |
| `IterationState` | State token traveling along the feedback edge. |
| `step(current, ...)` | Actor computing the next state. |
| `status == CONTINUE` | Condition routing the token back to feedback. |
| `status == CONVERGED` | Success output branch. |
| `status == MAX_ITERATIONS` | Limit-reached termination branch. |
| `while` in `run()` | Sequential scheduler executing the graph's loop. |

The example uses a `while` loop to simulate a simple scheduler. In a dataflow runtime, feedback can be implemented via queues/channels or iterative operators; the data meaning remains a state token produced in the prior round and consumed in the next round.

### Why not mutate shared state?

`step()` is pure with respect to state and parameters: identical inputs yield identical outputs. Each run produces a new record. This allows logging state by `iteration`, replaying from any state, and running tests without locks around a shared `estimate` variable. If state contains collections, use immutable collections or clear copying/ownership to prevent mutation leaking through tokens.

## 6. Stateful loops and continuous-event loops

Not all feedback loops iterate toward numerical convergence. Three common patterns can be distinguished:

| Loop type | Feedback token | Termination condition | Example |
| --- | --- | --- | --- |
| **Bounded iteration** | State and iteration count | Reaches N rounds or predicate | Refining a result at most 20 times. |
| **Convergence loop** | Estimate, error, and convergence status | Error below tolerance or budget exhausted | Newton, iterative solvers, optimization. |
| **Continuous feedback** | Latest state/event | Stop, cancel, or system shutdown signal | Controllers, device state tracking. |

### Bounded iteration

A loop running at most N rounds carries `iteration` in the token and increments it per firing. When `iteration == N`, the token exits to output. Clarify whether N counts updates or checks; off-by-one confusion can run one iteration too many or too few.

### Convergence loop

Convergence loops usually compare new state to old state or check residuals/errors. A token can carry `estimate`, `error`, `iteration`, and `status`. Progress snapshots may be emitted if consumers need visibility, clearly marked as provisional vs. final.

### Continuous feedback

For a device controller, each sensor event updates state and generates a feedback command. The loop can run continuously until the device stops. Define:

- Update cadence or trigger conditions.
- Event-time ordering and handling of late events.
- Command emission rate limits and backpressure.
- Behavior on sensor loss, timeouts, or actuator errors.
- Safe shutdown procedures and final state.

Never run an unbounded feedback loop without observability, resource limits, or an operational shutdown mechanism.

## 7. Asynchronous feedback with `CompletableFuture`

`CompletableFuture<T>` represents a single-completion result. A future is not a multi-token channel, and future dependency graphs are typically built as DAGs. To iterate, create the **next stage from the current stage's result** rather than creating two futures waiting on each other.

Coordination pattern:

```text
iterate(state):
    next = async(step(state))
    if next.status == CONTINUE:
        return compose(iterate(next))
    else:
        return completedFuture(next)
```

In Java, `thenCompose` chains the next stage without blocking a worker:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

public class AsyncFeedbackLoop {
    static CompletableFuture<FeedbackLoopDemo.IterationState> iterate(
            FeedbackLoopDemo.IterationState state,
            double tolerance,
            int maxIterations,
            Executor executor) {
        return CompletableFuture.supplyAsync(
                () -> FeedbackLoopDemo.step(state, tolerance, maxIterations),
                executor)
            .thenCompose(next -> {
                if (next.status() == FeedbackLoopDemo.Status.CONTINUE) {
                    return iterate(next, tolerance, maxIterations, executor);
                }
                return CompletableFuture.completedFuture(next);
            });
    }
}
```

This snippet uses the `FeedbackLoopDemo` types from the previous example. Each stage computes one step on the executor; if continuing, `thenCompose` returns the future for the next round. The callback never calls `join()` to wait for the next round, allowing the worker to return to the pool rather than staying blocked.

### Limits and caveats

- **Mandatory stop condition or budget:** if `step()` always returns `CONTINUE`, the future chain keeps spawning new stages.
- **Executor capacity:** each iteration is a task; bound concurrent feedback loops and in-flight tasks.
- **No blocking in callbacks:** calling `join()`/`get()` to await a dependent step can exhaust the pool.
- **Errors propagate through futures:** exceptions in `step()` complete the resulting future exceptionally; handle via `exceptionally`, `handle`, or `whenComplete` per contract.
- **Explicit cancellation propagation:** cancelling the outer future does not automatically halt an already-running task; tasks should check cancellation/interruption or accept a cancellation token.
- **No future cycles:** two futures with circular dependencies waiting on each other will not form a progressing feedback loop; they simply wait on each other forever.

`thenCompose` fits a sequential chain of async steps. If each round processes an item of a continuous stream, Reactive Streams or a stream processor with feedback usually fits better than manually creating a fresh future per token.

## 8. Feedback in Reactive Streams and continuous pipelines

In Reactive Streams, feedback is typically implemented via a publisher/processor feeding results back to an input branch, or library-provided iterative operators. Exact APIs vary across Reactor, RxJava, Akka Streams, and Java Flow; there is no single universal standard `feedback` operator with identical semantics across all libraries.

A logical structure might look like:

```mermaid
flowchart LR
    I["Input events"] --> P["State processor"]
    S["Initial state"] --> P
    P --> D{"Continue?"}
    D -->|"Yes"| F["Feedback publisher / bounded queue"]
    F --> P
    D -->|"No"| O["Final output"]
```

### Demand and feedback

If the processor emits feedback tokens faster than downstream consumes them, the feedback queue grows. Clarify:

- Does the feedback publisher honor demand or push tokens unconditionally?
- Does the queue have bounded capacity; when full, does it wait, drop, or error?
- Is there a limit on iterations or emission rate?
- Does subscriber cancellation halt the feedback loop and release state?
- Can a token be reprocessed on retry/replay; what idempotency/versioning is needed?

A self-feeding feedback loop can generate infinite tokens even with no new external input. Hence, backpressure only regulates flow rate; it does not create a termination condition on its own. A stop predicate, cancellation, or explicit close protocol is required.

### Per-key feedback

In multi-entity systems, state must be isolated per key. For instance, each `deviceId` has its own state; feedback tokens for device A must not update device B's state. Use a keyed state store or partition by key, paired with versions/sequence numbers to detect late events and out-of-order updates.

If a key receives multiple concurrent events, apply serialization, optimistic version checks, or deterministic merging. Otherwise, two updates reading the same stale version and writing new states can cause a lost update.

## 9. State, ordering, and determinism

To make a feedback loop reason-able and replayable, clarify the relationship between state tokens and input events.

### One state token per round

In a sequential loop, state `s_n` is consumed once to produce `s_(n+1)`. If a token is processed twice on retry, results can be doubled or iteration counts incremented erroneously. If a token is lost, the loop may stall early or never satisfy its stop condition.

Include `iteration` or `version` inside the token and specify:

- Which token represents the newer version?
- Is reprocessing the same version allowed?
- If an older version arrives after a newer one, drop, quarantine, or merge?
- On checkpoint/replay, which state and applied inputs do we start from?

### Determinism of the transition function

If `F(state, input)` is deterministic and inputs are processed in prescribed order, the same initial state and input sequence yield the exact same sequence of subsequent states. If `F` reads the wall clock, generates random numbers, or queries mutable external state, those values must be passed in as input tokens or recorded so replays produce identical results.

### Feedback and side effects

Do not perform non-idempotent side effects inside a loop without protection. For example, if each iteration deducts inventory or charges payment, retrying a token can repeat the side effect. Separate pure state computation from side-effect commitment; use transactions, idempotency keys, or outboxes per delivery requirements.

## 10. Stability, oscillation, and feedback control

A feedback loop does not merely need to terminate; in control systems or continuous state updates, it must remain stable around its target. A feedback loop can amplify error, oscillate, or respond too sluggishly if latency and step sizes are unaccounted for.

### Positive feedback vs. negative feedback

- **Positive feedback:** output reinforces the cause producing similar output. It can amplify signals or deviations; without bounds, values can grow explosively.
- **Negative feedback:** output counteracts input deviation, typically guiding the system toward a setpoint. Even so, excessive delay, overly high gain, or improper sampling can still cause oscillation.

Temperature control example: if temperature is below setpoint, the controller raises heating power; as temperature nears target, power decreases. Feedback state might include measured temperature, setpoint, error, current power, and timestamp. Updates must account for sensor lag and actuator limits.

### Rate and amplitude limits

For continuous feedback, define:

- **Rate limit:** maximum updates or commands per unit time.
- **Value bounds:** valid range of state/command values.
- **Deadband/hysteresis:** error band where the system refrains from continuous reaction, avoiding rapid on/off cycling.
- **Slew rate:** maximum rate of change of the control command.
- **Watchdog/deadline:** safe fallback behavior if feedback is not received on time.

These bounds form part of the control contract. They do not substitute for system stability analysis, yet prevent anomalous tokens from issuing out-of-range commands or flooding the loop.

## 11. Common design mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Cycle without initial tokens | Actors may all block on reads and none can start | Provide meaningful initial state or redesign startup order. |
| Missing stopping condition | Loop generates tokens endlessly, exhausting CPU/resources | Stop predicate, max iterations, cancellation, or shutdown protocol. |
| Only max iterations with no status | Consumers cannot tell convergence from budget exhaustion | Distinguish `CONVERGED` from `MAX_ITERATIONS`. |
| Using shared mutable variable as hidden feedback | Race conditions and hard-to-replay behavior | Emit immutable state tokens with version/iteration. |
| Processing duplicate tokens without idempotency | State or side effects applied twice | Sequence/version checks, deduplication, and idempotency keys. |
| Feedback faster than consumers | Queue growth, memory pressure, and rising latency | Backpressure, bounded queues, rate limits, or semantic coalescing. |
| Futures waiting on each other in a cycle | Futures never complete; workers may stay held | Chain next stage via composition; never form dependency cycles. |
| Assuming every loop converges | Algorithm may diverge or oscillate | Analyze `F`, check residuals, and set operational bounds. |
| Stopping on timeout yet reporting success | Consumers use sub-quality results | Return distinct termination status and reason metadata. |

## 12. Process for designing a feedback loop

Use this workflow when introducing a loop into a graph:

1. **Identify state:** which tokens pass from one round to the next; which fields are immutable and which change?
2. **Write the recurrence:** explicitly define `s_(n+1) = F(s_n, input)` and ensure `F` behaves deterministically per contract.
3. **Supply initial tokens:** define starting state, initialization, or checkpoint restoration.
4. **Define predicates:** continuation, convergence, failure, and operational stop conditions.
5. **Set limits:** max iterations, deadline, rate limits, queue capacity, and memory budget.
6. **Define failure semantics:** retries, duplicates, cancellation, timeouts, and side effects.
7. **Choose runtime:** sequential loop, KPN/SDF, `CompletableFuture` composition, or stream processor with feedback.
8. **Observe the loop:** iteration count, state version, residual/error, queue depth, and termination reason.

### Output contract of a loop

A useful output might carry:

```text
LoopResult(
    correlationId,
    finalState,
    iterations,
    finalError,
    status,
    startedAt,
    completedAt
)
```

`status` should at minimum distinguish convergence success, limit reached, cancellation, timeout, and failure. For continuous loops without a final state, output may be a stream of versioned snapshots/events rather than a single `LoopResult`.

## 13. Testing and observability

### Required test cases

- Valid initial token: first round executes and produces next state.
- Missing initial token: verify the system detects waiting/deadlock by design rather than hanging unobservably.
- Immediate convergence on round 1 or reaching threshold after several rounds.
- Failure to converge before `maxIterations`: result must be `MAX_ITERATIONS`, not `CONVERGED`.
- Boundary inputs: 0, tiny/huge values, `NaN`, infinity, or out-of-domain state.
- Duplicate feedback token: versioning/idempotency prevents unintended repeated updates.
- Out-of-order tokens: stale-version policy is enforced.
- Cancellation/timeout: loop stops accepting new work and releases resources.
- Slow consumer: feedback queue stays within budget.
- Error inside an iteration: error state is emitted or persisted per contract.

### Useful metrics

| Metric | Meaning |
| --- | --- |
| `feedback_iterations_total{loop}` | Total iterations executed. |
| `feedback_iteration_duration_seconds{loop}` | Duration of each iteration. |
| `feedback_residual{loop}` | Current or final error/residual. |
| `feedback_queue_depth{edge}` | Tokens waiting on the feedback edge. |
| `feedback_termination_total{loop,reason}` | Terminations by convergence, limit, cancel, timeout, or error. |
| `feedback_stale_tokens_total{loop}` | Stale tokens rejected by version. |
| `feedback_in_flight{loop}` | Concurrently executing loops/tasks. |

Do not place `correlationId`, `deviceId`, or state payloads into metric labels because cardinality grows per entity. Use loop names and bounded reason categories; per-iteration details belong in controlled logs/traces.

## 14. Self-check exercises

**Q1.** Why does a feedback loop typically need an initial token on at least one edge of the cycle?

**Answer:** If every actor starts by reading an empty channel before writing, all may wait simultaneously and none produces the first token. An initial token provides state for one actor to bootstrap the cycle.

**Q2.** Given the recurrence `s_(n+1) = F(s_n, input)`, which token travels over the feedback edge?

**Answer:** The new state `s_(n+1)` along with necessary metadata like iteration/version and control status. The next round consumes this token as its current state.

**Q3.** An algorithm halts by hitting `maxIterations` while error remains above tolerance. May it report `CONVERGED`?

**Answer:** No. It must report `MAX_ITERATIONS` or equivalent to distinguish budget exhaustion from meeting convergence criteria.

**Q4.** A state transition function reads the system clock inside `F`. Will identical state and input necessarily yield the same next state on replay?

**Answer:** No. Time is a hidden input that can differ across runs. If timestamps affect results, pass them as input tokens or record the value used.

**Q5.** Why shouldn't you use `CompletableFuture` A waiting on B and B waiting on A to model feedback?

**Answer:** Two circularly dependent futures do not form a progressing stage chain; they wait on each other forever. Create the next future from the current result via composition with a stopping condition.

**Q6.** A feedback publisher continuously emits new tokens and the queue keeps growing. Do `request(n)` or backpressure automatically terminate the loop?

**Answer:** No. Backpressure regulates token delivery rate; a stop predicate, cancellation, or shutdown protocol is needed to end the loop.

**Q7.** A state token of version 12 arrives after version 14. How should it be handled?

**Answer:** Per versioning contract, usually reject or quarantine the stale token to avoid overwriting newer state. Merge only if the algorithm has deterministic merge rules.

## Key takeaways

- **Feedback edges** route prior round state/results back to the next round's input; state should be represented as explicit tokens.
- **Initial tokens/delays** supply starting data for cycles; missing tokens can cause actors to wait on each other and deadlock.
- **Recurrences** describe transitions `s_(n+1) = F(s_n, input)`; each round creates new state rather than mutating shared state.
- **Termination conditions** must distinguish convergence, reaching limits, timeouts, cancellations, and errors.
- **Having a loop does not imply convergence.** Transition functions can converge, diverge, or oscillate; analysis and budgets are required.
- **KPN/SDF** have specific rules for blocking reads, initial tokens, and schedules; bounded queues add capacity/backpressure risks.
- `CompletableFuture` should chain next rounds via composition, never mutual waits; Reactive Streams need explicit demand, queue bounds, and cancellation.
- **Versioning, idempotency, metrics, and replay** keep feedback loops observable and safely recoverable.

When modeling a loop, make explicit **which state loops back, where initial tokens originate, what condition continues, and what condition terminates**. Placing these rules directly in the data and feedback edge contract makes loops far easier to reason about, test, replay, and bound in resource usage.