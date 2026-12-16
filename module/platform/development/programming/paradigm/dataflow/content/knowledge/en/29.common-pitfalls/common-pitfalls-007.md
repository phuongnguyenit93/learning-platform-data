# Forgetting Initial Tokens or Termination Conditions in Feedback Loops

## 1. Why Do Feedback Loops Easily Stall or Run Forever?

In **Dataflow Programming**, a feedback loop routes the output of one part of a graph back as input to an earlier processing stage. Loops can propagate state, perform iterative computation, traverse graphs, update models, retry work, or coordinate event streams.

A feedback loop requires two independent conditions:

1. **Initial token/seed:** starting data or state enabling at least one node in the cycle to begin executing.
2. **Termination condition:** a rule determining when the loop has completed, converged, exhausted work, or must be cancelled.

Forgetting the first condition can prevent the cycle from ever starting. Forgetting the second condition can cause the cycle to run indefinitely, generate extra work, or consume resources continuously.

```mermaid
flowchart LR
    S["Initial seed"] --> D["Delay / feedback state"]
    D --> P["Process"]
    P --> C{"Stop condition?"}
    C -->|"No: emit next token"| D
    C -->|"Yes: complete"| E["End"]
```

A feedback loop does not create its first data on its own, nor does it know on its own when enough work is done. Both decisions must be part of the graph design or operator contract.

## 2. Understanding Tokens Properly in Dataflow

The word token is used across many models, yet its meaning can differ:

| Concept | Meaning | Role |
| --- | --- | --- |
| Data token | A value/record transmitted along an edge. | Supplies data for a node to process. |
| Initial token | A starting token placed on a cycle's edge/state. | Kickstarts a cycle with feedback. |
| Control token | A control signal such as stop, continue, barrier, or completion. | Controls execution flow. |
| Demand/request credit | Permission to emit more items in Reactive Streams. | Throttles rate under backpressure. |
| Work item | A unit of pending work. | Represents remaining work. |

These concepts are related, not interchangeable. A request in Reactive Streams is not a business record. A stop control token does not necessarily carry business data. A seed may be an initial value, a set of starting nodes, or an accumulator state.

### 2.1. An initial token does not have to be a business record

Depending on the algorithm, a seed may be:

- An initial accumulator value.
- A starting node for graph traversal.
- An initial frontier set.
- An initialized empty state.
- A control message requesting iteration to start.
- An initial value on a feedback edge or delay operator.

What matters is that the first node has sufficient inputs/state per contract to be triggered.

### 2.2. Initial state and initial token

Some runtimes represent a seed as initialized state, while others represent it as a token on an edge. Both can be algorithmically equivalent while differing in how the runtime schedules execution.

Do not assume an empty state automatically emits a token. If an operator runs only upon receiving a record, pre-existing state without a triggering record can still leave the graph stalled.

## 3. A Cycle Without Initial Tokens Causes Deadlock

In token-based dataflow models, a node can fire only when enough tokens exist on its inputs per its firing rule. In a cycle where every node waits for input from its predecessor, an initially empty feedback edge leaves no node able to start.

Example:

```mermaid
flowchart LR
    A["A: transform"] --> B["B: aggregate"]
    B --> C["C: decide"]
    C -->|"feedback edge"| A
```

If A waits for a token from C, B waits for A's output, C waits for B's output, and the feedback edge has no token, the entire cycle locks up.

### 3.1. Symptoms

- The job is submitted, yet zero records are processed.
- All operators in the cycle sit idle or blocked.
- Feedback queues/buffers are empty.
- No source event triggers the cycle.
- Low CPU usage with zero job progress.
- No clear exception because the runtime is simply waiting for input.

### 3.2. Distinguishing deadlock from a legitimately empty source

An empty source can be a valid state if the job is waiting for incoming data. Deadlock happens when the graph requires an initial token to make progress yet has no path that creates it.

Check the source contract, seed initializer, and feedback edges before concluding a job is hung.

## 4. Initializing Seeds Properly

Seeds must be created at clear boundaries, with defined data types, scopes, and semantics.

A practical procedure:

1. Identify the first node/edge needing a token.
2. Clarify whether the seed represents data, state, or a start signal.
3. Generate the seed exactly once per execution/partition/key as required.
4. Place the seed into the source, initial state, or feedback buffer.
5. Decide whether the seed is re-emitted during retry/recovery.
6. Verify seeds are neither duplicated nor dropped.

### 4.1. Job-level seed

A job may have one global seed—for example, an algorithm starting from the root node of a graph. When distributed, the seed must be routed to the proper partition or broadcast if all workers must receive it.

### 4.2. Key-level seed

With keyed state, each key may need its own initial state. Define whether the seed is created when the key first appears, at job startup, or from a configuration stream.

### 4.3. Partition-level seed

If each partition processes its own data slice, each partition may require its own seed. Creating one global seed and sending it to only one partition can stall the remaining partitions.

### 4.4. Avoiding duplicate seeds

Duplicate seeds can cause algorithms to double-process, double-emit outputs, or update state multiple times. Use seed IDs, execution IDs, and idempotency policies to distinguish valid initialization from retries.

## 5. Feedback Loops Need Explicit Termination Conditions

Having a seed only solves getting started. A loop also needs a stopping rule.

Common termination conditions:

| Kind | Ending condition | Example |
| --- | --- | --- |
| Bounded iteration | Max iteration count reached. | Run 20 epochs. |
| Work exhaustion | No work items remain. | Empty frontier in graph traversal. |
| Convergence | Change falls below a threshold. | Error below epsilon. |
| Fixed point | Result stops changing between two rounds. | Relation set stops growing. |
| External signal | Stop/cancel signal received. | Operator stops the job. |
| Deadline | Time limit reached. | Stop after 30 seconds. |
| Domain condition | Business goal reached. | Enough valid records gathered. |

A production loop often needs more than one condition: for example, convergence or max iterations, plus cancellation and a deadline to protect resources.

### 5.1. Termination conditions must check the right state

Checking before updating state can stop one iteration too early. Checking after emitting outputs yet before updating counters can emit one extra iteration.

Define explicitly whether the condition is evaluated at the start of an iteration, at the end of an iteration, or after all outputs for the round have completed.

### 5.2. Do not use timeouts as convergence conditions

A timeout only caps execution time. It does not prove results converged or finished validly per business rules. When a deadline expires, report timed out/cancelled rather than completed.

## 6. Distinguishing Deadlock, Livelock, and Infinite Loops

| State | What happens | Symptoms |
| --- | --- | --- |
| Deadlock | No node can advance because they wait on one another. | Zero throughput, tasks blocked/idle. |
| Livelock | Nodes keep running without making useful progress. | Rising CPU/traffic, state fails to approach goal. |
| Infinite loop | Termination condition never becomes true. | Iteration count grows unboundedly. |
| Starvation | One branch/key receives no resources or tokens. | Part of the graph progresses while another stalls. |
| Retry storm | Errors trigger continuous retries. | Request/error rates loop upward. |

### 6.1. Deadlock

Usually stems from missing initial tokens, delay-free dependency cycles, or nodes waiting on resources/tokens from one another.

### 6.2. Livelock

For example, two nodes repeatedly send a "retry" token back and forth without altering state. The system stays busy yet makes no progress toward its goal.

### 6.3. Infinite loop

For example, the termination check tests `counter == 10` while `counter` is reset to `0` on every iteration. The loop never reaches 10.

### 6.4. Starvation

A low-volume key may never get processed if the scheduler always favors hot keys. Use fairness, quotas, or suitable partitioning policies.

## 7. Bounded Iteration Model

Bounded iteration enforces an explicit maximum round count. This works well when an algorithm has a natural upper bound on steps or needs cost capping.

Pseudo-code:

```text
state = initialState
for iteration in 0 .. maxIterations - 1:
    nextState = step(state)
    if converged(state, nextState):
        return nextState
    state = nextState
return NOT_CONVERGED
```

Bounded iteration should distinguish:

- Completed: algorithm ended via its success condition.
- Max iterations reached: iteration budget exhausted.
- Cancelled: asked to stop.
- Failed: a processing step errored.

Do not return a normal result if max iterations was reached without convergence.

## 8. Convergence and Fixed-Point Models

For iterative convergence algorithms, the stop condition typically checks the delta between consecutive states.

\[
\lVert x_{n+1} - x_n \rVert < \varepsilon
\]

where:

- \(x_n\) is the state at iteration \(n\).
- \(\varepsilon\) is the tolerance.
- The norm or distance metric must suit the data type and algorithmic goal.

### 8.1. Choosing a meaningful epsilon

An epsilon that is too large stops prematurely before sufficient accuracy. An epsilon that is too small can make the loop run for a long time or never satisfy due to floating-point rounding.

### 8.2. Fixed point

For set problems, a fixed point is reached when the next round produces no new elements. For example, graph reachability ends when the frontier is empty.

### 8.3. Do not compare floating-point numbers with exact equality

Avoid exact equality comparisons on floating-point numbers if rounding error occurs. Use an appropriate tolerance, check for NaN/Infinity, and enforce max iterations.

### 8.4. Track convergence progress

Record iteration count, residual/delta, new element counts, and per-round duration. If delta stops shrinking or begins growing, the algorithm may be oscillating or diverging.

## 9. Work-Exhaustion Loops

For graph traversal or worklist processing, a loop can stop when no work remains:

```mermaid
flowchart TB
    Q["Frontier / work queue"] --> P["Process current items"]
    P --> N["Discover new items"]
    N --> F{"New work exists?"}
    F -->|"Yes"| Q
    F -->|"No"| E["Complete"]
```

The stop condition is an empty frontier after all in-flight work items finish. In distributed systems, an empty local queue does not prove global completion; you must account for in-transit messages and active tasks.

### 9.1. Avoid re-adding already-processed work

Use a visited set, deduplication keys, or monotonic state so nodes/events are not re-added to the frontier endlessly.

### 9.2. Failing work items

If failing work items retry endlessly, the queue never empties. Use retry budgets, backoff, DLQs, or terminal error policies.

## 10. Token Marking and Cycle Firing Readiness

In token-based models, a marking describes how many tokens currently sit on each edge. Firing rules determine when a node has enough tokens to run.

A cycle may need one or more initial tokens on its feedback edge. Token count and placement affect:

- Which node can run first.
- Degree of parallelism within the cycle.
- How many iterations can overlap concurrently.
- Deadlock risk.
- Buffering and throughput.

### 10.1. One token may suffice to start

For a sequential loop, a single initial token on a delay edge may suffice to start. For nodes with multiple inputs or multi-token firing rules, supply enough tokens per the rule.

### 10.2. Tokens must not multiply unchecked

If each iteration produces more tokens than are consumed or retired, queues can grow unboundedly. Verify production/consumption rates and bound buffers.

### 10.3. Delay operators

A delay operator carries state/tokens across iteration boundaries. It can provide initial values and break intra-iteration cycles. Define initial values, update semantics, and emission timing explicitly.

## 11. Synchronous Dataflow and Initial Tokens

In Synchronous Dataflow (SDF), each actor has fixed production/consumption rates. The graph requires a valid execution schedule so actors always have enough tokens.

For cycles, initial tokens on edges may be necessary for a feasible schedule to exist. Without initial tokens, no actor in the cycle can fire. If token rates are unbalanced, buffers can grow unboundedly or no schedule exists.

### 11.1. Balance equations

For an edge from actor A to B, firing counts and production/consumption rates must be compatible. A valid repetition vector determines how many times each actor runs per schedule period.

You do not need to compute a repetition vector for every pipeline, yet you must recognize that token rates are part of the graph contract, not incidental runtime details.

### 11.2. Initial tokens and latency

Initial tokens on a feedback edge often represent delay/initial state values. Changing the token count can alter latency, throughput, and semantics.

### 11.3. Checking schedules

For SDF graphs, check balance, initial markings, and buffer bounds before deployment. A graph that runs under one seed can still have an unstable schedule if production rates change.

## 12. Reactive Streams: Demand Is Not a Data Seed

Reactive Streams uses `Subscription.request(n)` so a Subscriber asks a Publisher for at most `n` additional items. Demand is flow-control credit/backpressure, not a feedback loop's business seed token.

A Subscriber that requests zero items will prevent the Publisher from emitting even when the source has records. That is missing demand, not a missing initial data token.

### 12.1. Two separate conditions

- Seed/data availability: having data or state to start work.
- Demand: downstream having requested more items.

A pipeline can have a seed without demand, or demand without a seed. Both produce zero output, yet their causes and fixes differ.

### 12.2. Avoid requesting infinity to fix a loop

Calling `request(Long.MAX_VALUE)` bypasses backpressure and can grow queues/buffers if the producer outpaces the consumer. It does not fix a missing termination condition.

### 12.3. Cancel is a control signal

A Subscriber can call `cancel` to stop receiving data. Cancellation must propagate through the graph and release resources. It does not mean the algorithm converged or finished successfully.

## 13. CompletableFuture: Dependency Cycles and Async Loops

`CompletableFuture` expresses completion dependencies. A chain completes only when its dependencies complete.

Dependency cycle example:

```text
futureA waits for futureB
futureB waits for futureA

Neither future can complete first.
```

This is a logical deadlock even without monitor locks blocking threads.

### 13.1. Do not create a future waiting on itself

If a future's callback creates a new future and composes it in a way that depends on the completion of that very result, the dependency graph self-references and never finishes.

### 13.2. Use explicit loop control

For async iteration, make loop state, max iterations, cancellation, and completion explicit. Avoid unbounded recursive future chains lacking limits or stop conditions.

### 13.3. Exception handling

If an iteration fails, explicitly decide fail-fast, bounded retry, or routing to another branch. Never leave futures dangling in an incomplete state.

## 14. Distributed Feedback Loops and Termination Detection

In distributed systems, a worker cannot conclude the entire graph has finished merely because its local queue is empty.

There may still be:

- Messages in transit on the network.
- Tasks running on other workers.
- Pending async requests.
- Retries waiting in backoff.
- Unfired timers.
- Tokens sitting in brokers or buffers.

### 14.1. Global termination

Global termination usually needs a coordinator/protocol tracking active/idle worker states and in-flight messages. One worker reporting idle is insufficient; the coordinator must know no active work or in-flight messages remain.

### 14.2. Epochs or barriers

Some algorithms use epochs, barriers, or quiescence detection to determine when a round finishes. All participants must report status for the same epoch before advancing iterations.

### 14.3. Watermarks are not termination signals

Watermarks represent event-time progress per stream processor semantics. Advancing a watermark does not mean a source has ended or an entire feedback loop is done.

### 14.4. Infinite streams

For unbounded sources, work exhaustion cannot occur naturally. You need explicit cancellation, bounded windows, deadlines, stop events, or domain conditions.

## 15. Backpressure and Token Capacity in Feedback Loops

A feedback loop can amplify data volume if one iteration generates more tokens than the previous iteration consumed.

Metrics to track:

- Token/record production rate.
- Consumption rate.
- Feedback buffer capacity.
- In-flight iterations.
- Queue length and oldest-item age.
- Retry counts and delays.
- Downstream demand.

### 15.1. Large fan-out

If one token spawns 10 new tokens each round, work can grow exponentially. Apply deduplication, pruning, quotas, or depth bounds.

### 15.2. Unbounded buffers

Unbounded queues hide slow consumers until memory runs out. Use bounded buffers and define full-buffer behavior: block, reject, drop by policy, or propagate backpressure.

### 15.3. Retry feedback

If failures emit retry tokens that re-enter the same failing path, the system can enter a retry storm. Use exponential backoff with jitter, retry budgets, and DLQs/terminal states.

## 16. Cancellation, Timeouts, and Graceful Shutdown

A loop needs stop paths outside normal business conditions:

- Cancellation from caller/operator.
- Deadlines or timeouts.
- Job shutdown.
- Exceeded resource budgets.
- Unrecoverable errors.

### 16.1. Cancellation must propagate

When a loop stops, prevent new token emission, cancel cancellable async operations, release resources, and handle in-flight tokens per policy.

### 16.2. Timeout is not success

If a deadline expires before convergence, return timed out or incomplete. Do not turn intermediate results into successes unless the contract explicitly permits it.

### 16.3. Graceful shutdown

Shutdown may stop accepting new inputs while allowing in-flight work to finish. Define checkpoint/drain semantics so tokens are neither dropped nor replayed uncontrollably.

## 17. Retries, Checkpoints, and Feedback Loop Recovery

After failures, the runtime may restore state and replay inputs. Feedback loops must preserve:

- Whether the initial seed has already been applied.
- Current iteration/epoch.
- Pending feedback tokens.
- Processed vs. pending work items.
- Retry counts and idempotency keys.
- Termination/cancellation state.

### 17.1. Seeds must be idempotent

If restarts replay seeds, duplicate work can occur. Attach execution IDs/seed IDs and persist initialization state in checkpoints or use an idempotent initializer.

### 17.2. Checkpoints must not persist inconsistent control state

If checkpoints save data state without the matching iteration counter or feedback queue, restoring may rerun the wrong iteration count or lose tokens.

### 17.3. Exactly-once does not replace termination

Checkpoints/replay protect state consistency, not termination. An infinite loop resumes running forever after recovery unless it has a stop rule.

## 18. Observing Feedback Loops

For debugging, each round should carry metadata:

| Metric/field | Meaning |
| --- | --- |
| iteration_id | Identifies the loop round/epoch. |
| seed_count | Number of initial tokens. |
| input_token_count | Tokens entering the round. |
| output_token_count | Tokens emitted to the next round. |
| queue_depth | Pending work items. |
| in_flight_count | Work currently processing/in transit. |
| progress/delta | Amount of change or convergence progress. |
| stop_reason | Converged, exhausted, max iterations, cancelled, timeout. |
| retry_count | Number of retries. |

### 18.1. Distinguishing "not starting" from "not ending"

- Not starting: `seed_count` is 0 or no nodes are enabled.
- Not ending: iteration grows, queues/traffic stay active, or delta fails to reach threshold.
- Deadlock: queues are empty while unresolved dependencies/in-flight state remain.
- Livelock: activity continues yet progress/delta stops improving.

### 18.2. Avoid high-cardinality metrics

Do not use individual event IDs as metric labels. Use pipeline/operator/stop reasons and iteration-duration histograms; keep specific IDs in logs or traces.

### 18.3. Log stop reasons

Upon completion, log the exact reason: converged, no work, max iterations, cancelled, deadline, or failed. A line saying "loop finished" cannot distinguish valid completion from timeout truncation.

## 19. Common Anti-Patterns

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Empty feedback edge with no source seed | Cycle deadlocks. | Initialize tokens/state explicitly. |
| Emitting seed on every retry | Duplicate work or outputs. | Seed IDs and idempotent initializers. |
| No max iteration | Unbounded infinite loop. | Bounded iterations and stop conditions. |
| Comparing floating-point numbers with equals | Fails to converge or stops wrongly. | Tolerances, finiteness checks, and max iterations. |
| Stopping when local queue is empty | Premature termination with in-flight messages. | Global termination detection. |
| Treating watermarks as end-of-stream | Stops early while source is still active. | Use completion/cancel signals per semantics. |
| Using request(Long.MAX_VALUE) to push through | Loses backpressure, buffers grow. | Request by demand and cap capacity. |
| Unbounded retries in feedback paths | Retry storms/livelock. | Retry budgets, backoff, DLQs. |
| Unbounded fan-out | Exponential token/work growth. | Quotas, pruning, deduplication, and depth bounds. |
| Omitting iteration from checkpoints | Restores run wrong rounds or repeat seeds. | Snapshot data and control state consistently. |
| Treating timeout as success | Returns incomplete results. | Return timed-out stop reason. |
| Lacking progress metrics | Hard to separate livelock from slow work. | Monitor deltas, queues, and token rates. |

## 20. Java 17 Example: Graph Traversal with Seed and Work Exhaustion

The following example finds nodes reachable from a starting node. The seed is the starting node. Each round processes the current frontier and builds the next frontier. The algorithm ends when no new nodes remain; max iterations acts as a safety guard.

Save as `ReachabilityLoop.java`:

```java
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

public final class ReachabilityLoop {
    record Edge(String from, String to) {}

    static Set<String> reachable(
            String initialToken,
            List<Edge> edges,
            int maxIterations) {
        if (initialToken == null || initialToken.isBlank()) {
            throw new IllegalArgumentException(
                    "An initial token is required");
        }
        if (maxIterations <= 0) {
            throw new IllegalArgumentException(
                    "maxIterations must be positive");
        }

        Set<String> visited = new LinkedHashSet<>();
        Set<String> frontier = new LinkedHashSet<>(
                Set.of(initialToken));

        int iteration = 0;
        while (!frontier.isEmpty()) {
            if (iteration >= maxIterations) {
                throw new IllegalStateException(
                        "Iteration limit reached before exhaustion");
            }
            iteration++;

            visited.addAll(frontier);
            Set<String> next = new LinkedHashSet<>();
            for (Edge edge : edges) {
                if (frontier.contains(edge.from())
                        && !visited.contains(edge.to())) {
                    next.add(edge.to());
                }
            }
            next.removeAll(visited);
            frontier = next;
        }
        return Set.copyOf(visited);
    }

    public static void main(String[] args) {
        List<Edge> graph = new ArrayList<>(List.of(
                new Edge("A", "B"),
                new Edge("B", "C"),
                new Edge("C", "A"),
                new Edge("C", "D")
        ));

        Set<String> result = reachable("A", graph, 10);
        Set<String> expected = Set.of("A", "B", "C", "D");
        if (!result.equals(expected)) {
            throw new AssertionError(
                    "Unexpected reachable set: " + result);
        }
        System.out.println(result);
    }
}
```

### 20.1. Why does this example terminate?

- The initial token is node A.
- Frontier holds nodes to process in the current round.
- Visited prevents already-processed nodes from being re-added due to cycles.
- The loop ends when frontier is empty.
- `maxIterations` guards against unexpected graph structures or logic bugs failing to progress.

Without the initial token, frontier is empty and the algorithm returns an empty set without traversing the graph. Without visited/deduplication, the cycle A -> B -> C -> A would loop forever.

## 21. Java 17 Example: Bounded Convergence

The following example approximates the root of the iteration `x(n+1) = (x(n) + a/x(n))/2`, for positive `a`. This iteration converges to the square root of `a` given a positive seed.

```java
public final class ConvergenceLoop {
    record Result(
            double value,
            int iterations,
            boolean converged) {}

    static Result squareRoot(
            double value,
            double initialToken,
            double epsilon,
            int maxIterations) {
        if (!(value > 0.0)
                || !(initialToken > 0.0)
                || !(epsilon > 0.0)
                || maxIterations <= 0) {
            throw new IllegalArgumentException(
                    "Invalid iteration parameters");
        }

        double current = initialToken;
        for (int i = 1; i <= maxIterations; i++) {
            double next = 0.5 * (current + value / current);
            if (!Double.isFinite(next)) {
                throw new ArithmeticException(
                        "Iteration produced a non-finite value");
            }
            if (Math.abs(next - current) <= epsilon) {
                return new Result(next, i, true);
            }
            current = next;
        }
        return new Result(current, maxIterations, false);
    }

    public static void main(String[] args) {
        Result result = squareRoot(2.0, 1.0, 1.0e-12, 100);
        if (!result.converged()) {
            throw new AssertionError("Did not converge");
        }
        System.out.println(result);
    }
}
```

### 21.1. Meaning of the seed and stop condition

- `initialToken` is the starting value of `x`.
- Each round computes the next value.
- `epsilon` defines a sufficiently small change.
- `maxIterations` bounds cost.
- `Result` distinguishes convergence from hitting the iteration limit.

Never return only the final double without informing callers whether the algorithm converged or stopped at the limit.

## 22. Example Tests for Missing Seeds and Missing Termination

A test suite should verify both valid cases and misconfiguration errors:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

class ReachabilityLoopTest {
    @Test
    void requiresAnInitialToken() {
        assertThrows(
                IllegalArgumentException.class,
                () -> ReachabilityLoop.reachable(
                        " ", List.of(), 10));
    }

    @Test
    void stopsWhenNoNewWorkRemains() {
        var edges = List.of(
                new ReachabilityLoop.Edge("A", "B"),
                new ReachabilityLoop.Edge("B", "A"));

        assertEquals(
                java.util.Set.of("A", "B"),
                ReachabilityLoop.reachable("A", edges, 10));
    }

    @Test
    void enforcesAnIterationLimit() {
        assertThrows(
                IllegalStateException.class,
                () -> ReachabilityLoop.reachable(
                        "A",
                        List.of(
                                new ReachabilityLoop.Edge("A", "B"),
                                new ReachabilityLoop.Edge("B", "C")),
                        1));
    }
}
```

These tests demonstrate input validation and termination. For real dataflow runtimes, add tests for feedback channels, state restoration, distributed termination, and cancellation.

## 23. Safe Feedback Loop Design Procedure

### Step 1 — Identify the cycle

Draw the nodes, edges, delay/state operators, and where feedback loops back into the graph.

### Step 2 — Define initial tokens

Choose seed/data/state/control signals. Specify count, placement, scope by job/key/partition, and recreation rules during recovery.

### Step 3 — Define firing rules

Specify how many tokens on which inputs each node needs to trigger; verify the cycle can start.

### Step 4 — Define progress

Specify what each iteration consumes/emits, how state changes, and which progress metric proves forward motion.

### Step 5 — Choose termination conditions

Pick work exhaustion, convergence, fixed point, iteration bound, external stop, or deadline. Multiple conditions may be combined.

### Step 6 — Control tokens and backpressure

Set buffer capacity, in-flight limits, fan-out bounds, retry budgets, and demand policies.

### Step 7 — Design distributed termination

Track in-flight messages, active workers, timers, and async requests; do not rely on empty local queues.

### Step 8 — Design recovery

Checkpoint both necessary data state and control state: seed applied, iteration, feedback queues, and stop status.

### Step 9 — Add cancellation and deadlines

Ensure the loop can stop when requested by callers, the runtime, or operators.

### Step 10 — Observe and test

Monitor seed counts, iterations, queues, in-flight work, progress, stop reasons, and retries. Test missing seeds, missing stop conditions, cycles, duplicate seeds, and restoration.

## 24. Self-Assessment Exercises

**Exercise A — Initial token.** Can a cycle A -> B -> C -> A where every node waits for input start if the feedback edge is empty?

**Hint:** No. Without another source/seed triggering it, every node waits for tokens and the cycle deadlocks.

**Exercise B — Seed scope.** Why might a job-level seed be insufficient for a partitioned graph?

**Hint:** Each partition/key may need its own seed, or the seed must be broadcast/routed to all appropriate participants.

**Exercise C — Termination.** A loop has a seed and produces new tokens every round. What happens without a stop condition?

**Hint:** It can run forever, grow queues, or consume CPU/network/state continuously.

**Exercise D — Convergence.** Why is max iterations needed alongside epsilon?

**Hint:** The algorithm might oscillate or fail to converge; max iterations bounds resources and allows reporting non-convergence.

**Exercise E — Reactive Streams.** Is `request(1)` an initial data token?

**Hint:** No. It is demand credit allowing a Publisher to emit an item; a seed is algorithmic initial data/state.

**Exercise F — Distributed termination.** Is an empty local queue enough to prove the graph has finished work?

**Hint:** No. In-flight messages, active tasks, async requests, or timers may still exist.

**Exercise G — Recovery.** Why must checkpoints store both iteration counters and seed-applied state?

**Hint:** So restoration does not re-emit initial seeds or repeat the wrong iteration.

**Exercise H — Deadlock or livelock?** High CPU, tokens bouncing back and forth, yet state fails to approach the goal—which state is this?

**Hint:** Livelock; the system stays active without making useful progress.

## 25. Key Takeaways

**A feedback loop requires both an initial token to start and a termination condition to finish.** Seeds must be created in the proper scope, once per semantics, and be safely recoverable. Termination can rely on work exhaustion, convergence, fixed point, iteration bounds, external signals, or deadlines.

Distinguish deadlock, livelock, starvation, and infinite loops; monitor tokens, queues, in-flight work, and progress. In distributed systems, use global termination detection rather than checking only local queues. In Reactive Streams, demand/request is a backpressure mechanism, not a data seed. Finally, checkpoint both data state and control state so retries/recovery neither drop nor multiply tokens.
