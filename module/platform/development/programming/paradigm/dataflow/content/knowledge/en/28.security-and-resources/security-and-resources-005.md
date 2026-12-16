# Feedback Loops or Expansion Branches Causing Uncontrolled Data Growth

A dataflow graph can produce more outputs than the inputs it receives. A node can fan out one event into many child events; an edge can feed output back to a previously executed node; a retry route can resubmit the same work; or a join can combine records into a huge number of pairs. Each of these mechanisms is useful when designed intentionally. When a graph lacks explicit limits and termination conditions, item counts, queues, state, and in-flight work can grow faster than the system can process them.

For example, if each event creates four child events and each child creates four more, event counts grow exponentially after only a few rounds. If a feedback loop returns only a fraction of events but lacks an iteration limit, backlog can still persist indefinitely. Finite queues stop memory growth at a single point, yet if queues inside a cycle all fill up and wait on one another, the graph can also deadlock.

This lesson belongs to the **Security and Resources** chapter of the **DATAFLOW_PROGRAMMING** module. It explains fan-out amplification, feedback cycles, retry loops, and join explosions; how to quantify data growth rates; how to define termination, convergence, and expansion budgets; how to apply hop limits, iteration limits, TTLs, deduplication, bounded queues, backpressure, quotas, circuit breakers, and load shedding; and concludes with metrics and a Java 17 example for bounding child events per root event.

## 1. Identifying Sources of Data Growth

Uncontrolled data growth typically originates from one of these structures:

| Structure | Growth mechanism | Example |
| --- | --- | --- |
| Fan-out | One input emits many outputs | One order generates notification, audit, invoice, and analytics events |
| Feedback loop | Output returns to an earlier node or stage | Recalculate → validate → recalculate |
| Retry republish | A failure creates work copies for reprocessing | Retry topic loops back to the initial consumer |
| Recursive expansion | Child events keep spawning grandchild events | Dependency trees or task-expanding workflows |
| Many-to-many join | Each left record pairs with many right records | Two streams share many matching-key events in one window |
| Duplicate routes | One event traverses multiple equivalent edges | Graph config accidentally wires two branches to the same sink |
| Oscillating state | Nodes repeatedly flip between states | Normalize A → B, another node flips B → A |

These patterns are not inherently bugs. Workflows may require fan-out, iterative algorithms may need feedback, and retries are a normal recovery mechanism. Problems arise when the graph fails to bound emissions, descendant counts, lifetimes, or resource consumption.

### 1.1. Fan-Out and Feedback Are Distinct Problems

**Fan-out** multiplies branches from a single input. If a node emits four outputs, it has an expansion factor of four at that node.

**Feedback** routes data back into a previously visited portion of the graph. Feedback can send the same root event through multiple processing rounds.

Both mechanisms can combine. A node inside a feedback cycle with large fan-out compounds item counts on every round.

~~~mermaid
flowchart LR
    S["Source"] --> A["Processor A"]
    A --> B["Router"]
    B --> C["Branch 1"]
    B --> D["Branch 2"]
    B --> E["Branch 3"]
    C --> F["Merge"]
    D --> F
    E --> F
    F --> A
    F --> K["Sink"]
~~~

This graph fans one input out into three branches and feeds the merged result back into `Processor A`. Without a loop policy, an event can keep circulating through the cycle with no stopping point.

### 1.2. Retry Loops Can Self-Amplify Failures

A retry route often looks like:

~~~mermaid
flowchart LR
    P["Processor"] --> S["Remote service"]
    S -->|success| K["Next stage"]
    S -->|failure| R["Retry queue"]
    R --> P
~~~

When the remote service is failing, retries add extra load precisely while the dependency is degraded. When many events retry together, the system triggers a retry storm. If the retry queue is consumed just like fresh data and keeps emitting retries, attempt counts become unbounded.

## 2. Quantifying Data Growth

Let:
- $N_0$ be the number of initial input events.
- $f$ be the average number of outputs produced per event in a single processing step.
- $g$ be the number of expansion rounds.
- $N_i$ be the number of events in generation $i$.

If each event always generates exactly $f$ child events:

\[
N_i = N_0 \times f^i
\]

Total events generated from generation 0 through $g$:

\[
N_{\text{total}} = N_0 \times \sum_{i=0}^{g} f^i
\]

For $f \neq 1$:

\[
N_{\text{total}} = N_0 \times \frac{f^{g+1}-1}{f-1}
\]

For example, one event producing three children across six generations:

| Generation | Event count |
| --- | ---: |
| 0 | 1 |
| 1 | 3 |
| 2 | 9 |
| 3 | 27 |
| 4 | 81 |
| 5 | 243 |
| 6 | 729 |
| Total | 1,093 |

A single root event generates 1,093 events including the root. With 10,000 root events, totals can exceed 10 million events without other bounds.

### 2.1. Probabilistic Feedback

In a simple model, suppose each event produces an average of $m$ descendants that re-enter the cycle. Expected events in the next generation:

\[
E[N_{i+1}] = m \times E[N_i]
\]

- $m < 1$: expected events shrink over generations.
- $m = 1$: expected events do not shrink across generations.
- $m > 1$: expected events grow across generations.

This expectation model helps reason about amplification, not a guarantee that every run will converge. Heavy-tailed fan-out distributions, retry bursts, partition skew, and correlated events can create peaks far above the mean. Hard limits and capacity budgets remain essential even when the mean reproduction factor is below 1.

### 2.2. Arrival Rate Must Be Compared Against Completion Rate

Let:
- $\lambda$ be the arrival rate of new events.
- $\mu$ be the completion rate of the processor.
- $a$ be the average amplification factor across stages/cycles.

Approximate required processing rate:

\[
\lambda_{\text{effective}} = \lambda \times a
\]

If $\lambda_{\text{effective}}$ exceeds $\mu$ over a sustained period, backlogs grow. Bounded queues only determine when the system blocks, rejects, spills, or drops per policy; they do not increase processing capacity.

Never size solely from a single average. Measure bursts, p95/p99 payload sizes, service times, and dependency degradation durations.

## 3. Analyzing the Graph Before Deployment

Inspect graph topology and semantics before running in production.

### 3.1. Cycle Detection

For static graphs, run a strongly connected components (SCC) algorithm:
- An SCC of one node is a self-loop, or multiple nodes form a cycle.
- An SCC may be an intentional cycle or a configuration mistake.
- Tag each SCC as: forbidden, bounded feedback, or iterative/convergent.
- Every feedback edge needs an explicit policy and accountable owner.

Cycles do not always need to be banned outright. Kahn Process Networks and certain dataflow models permit intentional feedback. What must be forbidden are cycles lacking termination contracts or resource bounds.

### 3.2. Inspecting Fan-Out

For each node, establish:
- Maximum output edges.
- Maximum child events per input.
- Total descendants a branch can spawn.
- Whether duplicate destinations or overlapping routes exist.
- Whether filtering happens before fan-out.
- Whether batching or aggregation can happen prior to emission.

If a node uses dynamic routing config, validate route counts and destination allowlists in the control plane. Packets must never request unbounded fan-out on their own.

### 3.3. Inspecting Join Cardinality

A keyed join can produce a Cartesian product when both sides contain many records for the same key. If a window holds $L$ left records and $R$ right records, a many-to-many join can emit up to:

\[
J = L \times R
\]

For instance, 200 left records and 300 right records sharing a key can generate 60,000 pairs. Bound:
- Records buffered per key/window.
- Maximum output pairs.
- State bytes and window retention.
- Key skew and hot partitions.
- Policy on limit breach: reject, aggregate, sample, or quarantine.

Never assume a join is one-to-one unless schema and business keys enforce it.

## 4. Defining Termination Conditions for Feedback

Every feedback cycle must answer: **what makes an event stop circulating?**

Common termination mechanisms:

| Mechanism | Stop condition | Best suited when |
| --- | --- | --- |
| Max hops | Event traverses at most $H$ edges or hops | A hard path cap is needed |
| Max iterations | Iterative algorithm runs at most $K$ rounds | Iteration count is bounded by business rules |
| Convergence predicate | State stabilizes or delta falls below epsilon | Iterative computation |
| Deadline/TTL | Event processing time expires | Time-bounded workflows |
| Visited set | Never revisit the same node/edge on a path | Graph traversal without revisits |
| Explicit terminal state | Node emits complete/reject state | Workflows with explicit lifecycles |
| Budget exhausted | Descendant or byte allowance depleted | Fan-out and recursive expansion |

A graph can combine multiple conditions. For example, an iterative algorithm uses a convergence predicate alongside max iterations as a safety cap.

### 4.1. Max Hops Does Not Replace Convergence

Max hops prevents infinite loops, yet it does not prove a result converged. If an algorithm seeks a fixed point, define:
- What state is compared.
- The convergence predicate.
- Tolerance epsilon and precision.
- Handling of oscillation between two states.
- Max iterations when convergence fails.
- Outcome when capped: partial result, failure, or quarantine.

### 4.2. Visited Sets Must Have the Right Scope

Visited sets suit graph traversals where a node must not be visited twice along the same path. However, they break algorithms that legitimately iterate multiple times through the same processor. In those cases, use iteration counters, state versions, or convergence checks instead of forbidding node revisits outright.

### 4.3. TTL and Deadlines

TTL limits the lifetime of an event or workflow. Pick the right clock:
- Use a monotonic clock to measure elapsed duration inside one process.
- Use well-defined timestamps/expiry when deadlines span process restarts.
- Never rely on unsynchronized wall clocks across workers for ordering decisions.
- When events expire, route them to a terminal path with auditing or metrics.

TTL does not replace hop limits: a tight loop can spawn millions of events before a TTL expires.

## 5. Expansion Budgets per Root Event

Each root event should carry a budget propagated to all descendants. The budget can bound:
- Total child events created.
- Max children per parent.
- Max hops.
- Max iterations.
- Total payload bytes.
- CPU time or processing deadline.
- External dependency request counts.

Per-root budgets prevent one abnormally fanning-out event from starving the entire graph. Pair them with per-tenant, per-graph, and runtime-wide quotas so concurrent root events do not combine into overload.

### 5.1. Choosing Budget Units

Do not count items alone when payload sizes vary widely. A 2 KB event and a 20 MB event carry very different costs. Combine:
- Event count budgets.
- Byte budgets.
- In-flight budgets.
- Time/deadline budgets.
- External call budgets.

Reserve budget before publishing children. Incrementing a counter only after publishing lets parallel workers overshoot the limit before the counter updates.

### 5.2. Java 17: Thread-Safe Per-Root Expansion Budget

The following example tracks reserved children with `AtomicInteger`. All descendants of the same root share one budget instance within a single process.

~~~java
import java.util.concurrent.atomic.AtomicInteger;

public final class ExpansionBudget {
    private final int maxChildren;
    private final int maxFanOutPerParent;
    private final int maxHops;
    private final long maxAgeNanos;
    private final long startedAtNanos = System.nanoTime();
    private final AtomicInteger reservedChildren = new AtomicInteger();

    public ExpansionBudget(
            int maxChildren,
            int maxFanOutPerParent,
            int maxHops,
            long maxAgeNanos) {
        if (maxChildren < 0
                || maxFanOutPerParent < 0
                || maxHops < 0
                || maxAgeNanos <= 0) {
            throw new IllegalArgumentException("invalid expansion limits");
        }

        this.maxChildren = maxChildren;
        this.maxFanOutPerParent = maxFanOutPerParent;
        this.maxHops = maxHops;
        this.maxAgeNanos = maxAgeNanos;
    }

    public boolean tryReserveChildren(int requested, int parentHop) {
        if (requested < 0 || parentHop < 0) {
            throw new IllegalArgumentException("counts must not be negative");
        }
        if (requested == 0) {
            return true;
        }
        if (requested > maxFanOutPerParent || parentHop >= maxHops) {
            return false;
        }
        if (isExpired()) {
            return false;
        }

        while (true) {
            int current = reservedChildren.get();
            if (requested > maxChildren - current) {
                return false;
            }

            if (reservedChildren.compareAndSet(
                    current,
                    current + requested)) {
                return true;
            }
        }
    }

    public int reservedChildren() {
        return reservedChildren.get();
    }

    public boolean isExpired() {
        return System.nanoTime() - startedAtNanos >= maxAgeNanos;
    }
}
~~~

Budget is reserved as an entire batch before publishing. If partial publishing fails afterward, unused reservations remain charged against the budget. This conservative choice avoids exceeding limits; more complex systems can use reservation tokens with explicit commit/release semantics.

### 5.3. Attaching Budget to the Envelope

~~~java
import java.util.Objects;

public record EventEnvelope<T>(
    String rootEventId,
    String eventId,
    int hop,
    int iteration,
    T payload,
    ExpansionBudget budget
) {
    public EventEnvelope {
        Objects.requireNonNull(rootEventId);
        Objects.requireNonNull(eventId);
        Objects.requireNonNull(payload);
        Objects.requireNonNull(budget);

        if (rootEventId.isBlank() || eventId.isBlank()
                || hop < 0 || iteration < 0) {
            throw new IllegalArgumentException(
                "event IDs must not be blank and counters must be non-negative"
            );
        }
    }
}
~~~

The envelope carries the root ID to trace all descendants, event ID for deduplication, hop/iteration for termination enforcement, and a reference to the shared budget.

Each stage must call `budget.isExpired()` before doing work or emitting outputs; checking only when reserving children will not stop a leaf event sitting in a queue from executing past its deadline. For workflows surviving process restarts, persist expiry timestamps under the system's clock contract rather than relying on `System.nanoTime()`.

In distributed systems, an in-JVM `AtomicInteger` cannot serve as a global budget. Store budgets in a durable coordinator/state store, assign partition ownership, or partition finite quotas across workers while ensuring the sum does not exceed the global cap. On process restart, restore the budget alongside workflow state or reissue it per explicit policy.

## 6. Controlled Child Event Emission

Processors must not call publish repeatedly in a loop without bounding child counts. Standard pattern:
1. Compute the child list or expected child count.
2. Check max fan-out and max hops.
3. Reserve budget.
4. Build child envelopes keeping the root ID and incrementing hop by one.
5. Publish to a bounded output.
6. If reservation fails, enter the terminal policy: reject, quarantine, aggregate, or fail workflow.

On normal edges, keep `iteration` unchanged. When traversing a feedback edge, increment `iteration` before invoking the expander; `maxHops` still bounds total edge traversals even if an iteration counter resets or the algorithmic scope changes.

~~~java
import java.util.List;
import java.util.function.Consumer;

public final class BoundedExpander {
    public record Child(String value) {}

    public static void expand(
            EventEnvelope<String> parent,
            List<Child> children,
            String edgeId,
            int nextIteration,
            Consumer<EventEnvelope<String>> output,
            Consumer<EventEnvelope<String>> rejected) {
        java.util.Objects.requireNonNull(parent);
        java.util.Objects.requireNonNull(output);
        java.util.Objects.requireNonNull(rejected);
        List<Child> safeChildren = List.copyOf(children);
        if (edgeId == null || edgeId.isBlank()
                || nextIteration < parent.iteration()) {
            throw new IllegalArgumentException("invalid edge or iteration");
        }

        if (!parent.budget().tryReserveChildren(
                safeChildren.size(),
                parent.hop())) {
            rejected.accept(parent);
            return;
        }

        int childIndex = 0;
        for (Child child : safeChildren) {
            String childId = parent.eventId()
                + "/" + edgeId + "/child-" + childIndex++;

            output.accept(new EventEnvelope<>(
                parent.rootEventId(),
                childId,
                parent.hop() + 1,
                nextIteration,
                child.value(),
                parent.budget()
            ));
        }
    }
}
~~~

This is an in-process illustration. In production, `Consumer.accept` must have explicit contracts for capacity, failure, and ownership; if the output queue is full, the publisher must block/suspend or reject per policy. Never silently drop children after treating the workflow as having emitted all outputs.

### 6.1. Idempotency Keys for Children

Child IDs should be deterministic if the same parent event and logical output are regenerated after a retry. Derive them from:
- Root event ID.
- Parent event ID.
- Processor/edge ID.
- Child index or business key.
- Iteration/version if the same child can appear in another round.

For example, `root-17/normalize/parent-42/child-0` is far more traceable than a fresh random UUID on every retry. Sinks use this key to upsert or deduplicate side effects.

If payload content changes across runs, include version or iteration in the key so two distinct valid outcomes are not conflated.

## 7. Designing Convergent Feedback Cycles

Feedback can be an intentional part of an algorithm, not always a defect. Examples:
- Iterating computations until state stabilizes.
- Scheduled retry workflows.
- Dependency graph analysis.
- Tuning parameters over multiple rounds.
- Reprocessing events after supplemental data arrives.

A safe feedback cycle requires:
1. Well-defined state and transitions.
2. A convergence predicate or stop condition.
3. Max iterations/hops as a hard cap.
4. Budgets for descendants and resources.
5. Oscillation or stall detection.
6. Explicit outcome when limits are hit.
7. Tracing linking rounds back to the root event.

### 7.1. Fixed-Point Iteration Example

Suppose an algorithm updates an estimate until the delta is smaller than `epsilon`:

~~~java
import java.util.function.DoubleUnaryOperator;

public final class FixedPointLoop {
    public record Result(double value, int iterations, boolean converged) {}

    public static Result solve(
            double initial,
            double epsilon,
            int maxIterations,
            DoubleUnaryOperator update) {
        if (!Double.isFinite(initial)
                || !Double.isFinite(epsilon)
                || epsilon <= 0
                || maxIterations < 1
                || update == null) {
            throw new IllegalArgumentException("invalid convergence limits");
        }

        double current = initial;

        for (int iteration = 1; iteration <= maxIterations; iteration++) {
            double next = update.applyAsDouble(current);

            if (!Double.isFinite(next)) {
                throw new ArithmeticException("iteration produced a non-finite value");
            }

            if (Math.abs(next - current) <= epsilon) {
                return new Result(next, iteration, true);
            }

            current = next;
        }

        return new Result(current, maxIterations, false);
    }
}
~~~

Hitting `maxIterations` must never automatically mark the run as converged. The caller must decide whether to retry, report non-convergence, store a partial result, or escalate to manual review. For multi-dimensional state, the convergence predicate must evaluate all relevant state dimensions rather than a single convenient field.

### 7.2. Detecting Oscillation

If state alternates A → B → A → B, step-to-step deltas will not decay. Mitigations:
- Retain hashes/versions of the last few states.
- Detect repeated states.
- Enforce max iterations.
- Apply damping or switch algorithms when mathematically justified.
- Halt and report non-convergence.

Do not rely solely on timeouts to handle oscillation; distinguish slow progress from no progress.

## 8. Backpressure in Cyclic Graphs

Bounded queues are necessary but not sufficient to keep cycles live.

### 8.1. Why Bounded Queues Can Still Deadlock

Suppose `A → B → C → A`, each edge with queue capacity 10. If all three queues fill up, every node blocks waiting for an output slot in the next node while that next node also blocks waiting for a slot. No node can make progress to drain its queue.

~~~mermaid
flowchart LR
    A["A<br/>queue full"] --> B["B<br/>queue full"]
    B --> C["C<br/>queue full"]
    C --> A
~~~

In cyclic graphs, blocking on full queues can induce circular wait. Consider:
- Credit-based flow control.
- Reserved capacity for control/feedback tokens.
- Non-blocking offers with bounded reject/retry.
- Fair scheduling so nodes can drain inputs.
- Bounding items held outside queues.
- Topology- and resource-level deadlock analysis.

### 8.2. Credit-Based Flow Control

A node emits only when downstream grants credit. Credit is returned when the consumer frees a slot or finishes a unit of work. Inside cycles, initialize enough tokens/credit so the graph can start and avoid mutual waiting.

Credit accounting must stay accurate when:
- Items are rejected.
- Items are retried.
- One input fans out into multiple outputs.
- An output is cancelled.
- A worker fails while holding credit.
- Checkpointing/recovery restores queues.

### 8.3. Full-Queue Policies

| Policy | Behavior | Appropriate when |
| --- | --- | --- |
| Block/suspend | Producer waits for capacity | Backpressure can propagate without circular wait |
| Reject | Refuses new items, returns overload signal | Source can retry within limits |
| Spill | Writes to durable storage with quota | Bursts must be absorbed and disk budget exists |
| Drop | Discards items under explicit rules | Telemetry/best-effort events where loss is allowed |
| Aggregate | Combines multiple items into one | Metrics or coalescible updates |

Never pick drop as the default for business events. Never pick spill unless disk quotas and replay semantics are defined.

## 9. Bounding Retries and Preventing Retry Storms

Retries represent another expansion branch of a graph. Each retry requires metadata:
- Attempt number.
- First-seen timestamp/deadline.
- Last error class.
- Root event ID.
- Idempotency key.
- Retry policy version.

A safe retry policy typically includes:
- Retrying transient failures only.
- Max attempts or a total retry budget.
- Exponential backoff.
- Jitter to prevent synchronized retries.
- Global/per-tenant concurrency caps.
- Circuit breakers for dependencies.
- DLQ/quarantine once budget is exhausted.

Delay can grow per attempt:

\[
d_n = \min(d_{\max}, d_0 \times 2^n) + jitter
\]

In practice, guard against exponent overflow and enforce the overall business deadline. Retries must not outlive the business operation's deadline.

### 9.1. Separating the Retry Path from the Normal Path

Retry queues should have dedicated routing and metrics. On retry success, the event returns to the designated stage with the same idempotency key. Once attempts are exhausted, move it to the DLQ and break the loop.

Never wire a DLQ straight back into normal input indefinitely. Replaying from a DLQ must be authorized, audited, batch-limited, and idempotent.

### 9.2. Circuit Breakers and Load Shedding

When a dependency fails continuously:
- Open the circuit breaker to stop sending requests during recovery.
- Shed load by rejecting or trimming lower-priority work.
- Enforce retry budgets to cap retry requests.
- Use admission control to protect queues and connection pools.
- Feed health signals to the scheduler to throttle degraded stages.

A circuit breaker alone does not handle rejected data. Decide whether to buffer in durable queues, route to DLQ, return errors to callers, or drop per contract.

## 10. Scoped Quotas and Resource Limits

Per-root limits alone are insufficient when millions of root events arrive concurrently. Enforce layered budgets:

| Scope | Example limits |
| --- | --- |
| Per parent event | Max fan-out, max child bytes |
| Per root workflow | Max descendants, max hops, max age |
| Per tenant | In-flight events, queue bytes, CPU quota, retry budget |
| Per graph | Total queue bytes, max active workflows, max branch count |
| Per runtime | Heap, threads, file descriptors, network, disk/spool |
| External dependency | Concurrent calls, requests/sec, connection pools |

Quotas must be enforced at admission and descendant generation points. Checking only after items are enqueued may already be too late.

### 10.1. Byte Budgets and Payload Amplification

If each stage attaches metadata or copies payloads, total bytes can grow even when item counts stay constant. Measure:
- Input bytes.
- Output bytes.
- Bytes retained in queues.
- Serialized bytes over the network.
- State/checkpoint bytes.
- Bytes in retry queues and DLQs.

For large payloads, avoid copying full objects when immutable references or small projections suffice. However, never share mutable payloads across workers without clear ownership.

### 10.2. Tenant Isolation

One tenant can trigger a feedback storm that degrades other tenants. Enforce:
- Per-tenant expansion budgets.
- Per-tenant queue/in-flight quotas.
- Fair scheduling or weighted fair queues.
- Separate retry budgets.
- Per-dependency/per-tenant circuit breakers when needed.
- Metrics and alerts with cardinality-controlled tenant dimensions.

Never use an unauthenticated tenant ID from a payload as a quota key. Tenant scope must come from the authenticated execution context.

## 11. Observing Amplification Before Exhausting Resources

Metrics should reveal where data is growing and why.

| Metric | Meaning |
| --- | --- |
| Expansion ratio | Output count / input count at a node |
| Descendants per root | Total child events per root |
| Max hop / iteration | Highest depth or loop round reached |
| Cycle traversal count | Traversals across feedback edges |
| Queue depth and queue bytes | Current backlog |
| Queue age | Age of the oldest item |
| In-flight count | Items being processed or awaiting side effects |
| Retry amplification | Retries per original event |
| Join cardinality | Output pairs per key/window |
| Budget rejections | Events blocked due to depleted budgets |
| Circuit state | Closed/open/half-open |
| Dropped/quarantined | Events discarded or isolated per policy |

### 11.1. Tracing by Root Event

Each descendant should carry:
- Root event ID.
- Event/parent ID.
- Processor/edge ID.
- Hop and iteration.
- Attempt number.
- Graph version.
- Tenant/project scope.
- Budget usage.

This trace identifies the root event spawning abnormal descendants and the node/edge amplifying most strongly. Avoid using root IDs or event IDs as metric labels; put them in access-controlled traces/logs to avoid unbounded cardinality.

### 11.2. Trend-Based Alerts

Alert before queues hit capacity:
- Expansion ratio rising steadily.
- P99 descendant count exceeding baseline.
- Queue age rising despite steady arrival rates.
- Rapidly increasing retry rates.
- Increasing budget rejections.
- An SCC showing rising cycle traversals without rising completions.
- State bytes or join cardinality exceeding quotas.

Correlate arrival rates with completion rates. Queue depth alone may spike briefly during normal bursts; queue age and completion rates distinguish brief bursts from sustained overload.

## 12. Incident Response for Runaway Expansion

When a graph begins amplifying data abnormally:
1. Identify the root event, tenant, graph version, and edge with high expansion ratios.
2. Halt or throttle admission for the offending source per policy.
3. Open circuit breakers or lower concurrency on failing dependencies.
4. Pause feedback/retry routes if safe to do so.
5. Retain recoverable data in quota-bounded durable queues/DLQs.
6. Inspect duplicate routes, join cardinality, and termination conditions.
7. Apply budget/hop/iteration caps.
8. Replay within limits after fixing the graph and verifying idempotency.
9. Monitor queue age, completion rate, and budget rejections post-recovery.

Never purge queues or state immediately on seeing a large backlog without knowing the delivery contract. Purging can lose accepted but uncommitted events.

## 13. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Cycles without termination contracts | Events loop forever | Max hops/iterations, convergence, or deadlines |
| Fan-out without max outputs | Exponential growth | Per-parent fan-out and per-root descendant budgets |
| Bounding queues only by item count | Huge payloads exhaust memory | Bound both bytes and item counts |
| Using TTL instead of hop limits | Fast cycles still spawn too many events | Combine TTL with hop/expansion budgets |
| All nodes block when queues are full | Circular wait/deadlock | Credits, scheduler policies, or non-blocking admission |
| Retrying all errors immediately | Retry storm | Classify errors, backoff, jitter, max attempts |
| Wiring DLQ straight back to source | Poison events loop endlessly | Controlled replay with idempotency |
| Unbounded join cardinality | Cartesian products and state growth | Per-key/window caps, aggregate, or reject |
| Deduplicating by fresh random event IDs | Retries get new IDs and repeat side effects | Stable idempotency keys from root/parent/edge |
| Runtime-wide quotas only | One tenant starves all resources | Per-tenant quotas and fair scheduling |
| Watching queue depth alone | Late detection or misread bursts | Track queue age, expansion ratio, and completion rate |
| Deleting backlogs during incidents | Loss of accepted work | Quarantine, checkpoint, and replay per policy |

## 14. Review Checklist for Feedback and Expansion

**Topology and semantics**
1. Are SCCs/cycles detected in the graph?
2. Does each cycle have an owner and termination contract?
3. Is maximum fan-out defined per node?
4. Is join cardinality bounded per key/window?
5. Are there duplicate routes or retry routes looping back to normal paths?

**Budgets and flow control**
6. Are max hops/iterations/deadlines enforced?
7. Does an iterative algorithm have a convergence predicate?
8. Are per-parent and per-root expansion budgets enforced?
9. Are bytes, queues, and in-flight work bounded?
10. Can cycles deadlock when bounded queues fill?
11. Are credit or scheduling policies in place to prevent circular wait?
12. Do retries enforce max attempts, backoff, jitter, and budgets?

**Isolation and operations**
13. Are quotas enforced per tenant, graph, and runtime?
14. Are circuit breakers and load shedding configured?
15. Do descendants/retries carry stable idempotency keys?
16. Are expansion ratio, queue age, and cycle traversal metrics collected?
17. Do traces include root/parent/edge/hop/iteration?
18. Are pause, quarantine, and replay procedures ready for runaway events?

## 15. Practice Exercises

**Exercise 1 — Fan-out.**

An event spawns five children, and each child spawns five children across four rounds. How many children are created, excluding the root?

*Hint:* Compute $5 + 25 + 125 + 625 = 780$ children.

**Exercise 2 — Feedback gain.**

A cycle has an average reproduction factor $m = 1.2$. What can happen without a hard cap?

*Hint:* Expected event counts grow across generations; budgets are still needed even for other workloads where the mean is below 1.

**Exercise 3 — TTL.**

An event has a 10-second TTL, while the cycle executes each round in 1 ms. Is TTL enough to stop amplification?

*Hint:* No. An event can traverse many rounds before TTL expires; enforce max hops/iterations and descendant budgets.

**Exercise 4 — Join explosion.**

A key has 100 records in stream A and 250 records in stream B in the same window. How many pairs can a many-to-many join generate?

*Hint:* Up to 25,000 pairs before filtering/deduplication.

**Exercise 5 — Retry storm.**

A remote service fails for 30 seconds and 50,000 events retry immediately. Which policies reduce load amplification?

*Hint:* Exponential backoff, jitter, retry budgets, circuit breakers, concurrency caps, and DLQs.

**Exercise 6 — Cycle deadlock.**

Three nodes `A → B → C → A` all use bounded blocking queues. When all three queues fill, what can happen?

*Hint:* Circular wait. Analyze credit, reserved capacity, and scheduling rather than merely enlarging queue sizes.

**Exercise 7 — Tenant fairness.**

One tenant triggers a feedback storm and exhausts all workers. How do you protect other tenants?

*Hint:* Per-tenant quotas, weighted fair scheduling, admission control, and retry budgets.

**Exercise 8 — Convergence.**

An iterative algorithm hits `maxIterations` while error remains above `epsilon`. Should it be marked successful?

*Hint:* No. Return non-converged/failure or partial result per contract; record state and metrics.

## Conclusion

Fan-out, feedback, retries, and joins can all rapidly multiply event or byte counts. To keep graphs stable, quantify amplification, detect cycles, define termination/convergence conditions, and apply budgets at parent, root, tenant, graph, and runtime scopes. Hop limits, iteration limits, TTLs, and deduplication address distinct failure modes and usually must be combined.

Bounded queues and backpressure constrain backlogs, while cycles carry the additional risk of circular wait requiring credits or scheduling policies. Pair retry budgets, circuit breakers, load shedding, byte quotas, metrics, and root-event tracing to catch runaway expansion early and recover without losing accepted data.
