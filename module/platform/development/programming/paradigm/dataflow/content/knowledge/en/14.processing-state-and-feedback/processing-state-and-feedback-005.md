# Feedback Edges, Delayed Values, and Initial Tokens

## Lesson objectives

In **Dataflow Programming**, graphs typically describe data relationships from producers to consumers. Some algorithms require the result of a previous computation to compute the next one. In such cases, a graph may contain a **feedback edge** connecting an output of a processing step back to the input of itself or an upstream actor.

A feedback cycle requires explicit timing/state semantics. A **delayed value** stores the result of one firing to be used in the next firing; an **initial token** provides the starting value before the cycle has produced its first computed result. They enable representing accumulation algorithms, recursive filters, state machines, and looping pipelines.

After this lesson, learners will be able to:

- Identify feedback edges and distinguish them from regular dependency edges in a DAG.
- Explain the role of delay elements, initial values, and initial tokens.
- Analyze why a cycle without initial tokens may fail to fire.
- Describe token-based firing conditions in KPN/SDF.
- Calculate the impact of initial marking on startup capability and FIFO occupancy.
- Implement a delay register and stateful accumulator in Java.
- Design checkpointing, recovery, and replay handling for stateful feedback loops.

## 1. Feedback edges in a dataflow graph

In acyclic graphs, data generally flows in one direction from source to sink. For stateful problems, the output of one step can become an input to the next step:

~~~mermaid
flowchart LR
    X["Input x[n]"] --> A["Compute"]
    A --> Y["Output y[n]"]
    Y --> D["Delay z⁻¹"]
    D --> A
~~~

The edge going from output back to input is a **feedback edge**. The delay element on that edge holds the previous value so the current computation does not instantaneously depend on the very output it is producing.

Accumulator example:

\[
y[n] = y[n-1] + x[n]
\]

To compute `y[n]`, the actor needs:

- New input `x[n]`.
- Previous value `y[n−1]`, held in delay/state.

The result `y[n]` is both emitted to the sink and saved as the delayed value for the next firing.

### Feedback edges differ from standard DAG edges

| Edge | Meaning | Data condition |
|---|---|---|
| Dependency edge | Downstream node needs upstream node's result in the same run | Predecessor must finish or supply data per contract |
| Feedback edge with delay | Next firing uses saved result from previous firing | Needs an initial value/token to start |
| Feedback edge without delay | Creates instantaneous dependency back into the same cycle | Can create an algebraic loop or leave no actor with enough data to run |

A graph with feedback is no longer a DAG, so standard topological sorting cannot establish an execution order for all nodes. The scheduler must understand tokens, delays, and current state to determine which actors are enabled to fire.

## 2. Delay elements and delayed value semantics

A **delay element** is a part of the computational model that holds one or more values to supply to subsequent executions. In digital signal processing, a one-sample delay is commonly denoted:

\[
z^{-1}
\]

If the delay's input at step `n` is `v[n]`, the output supplied to the current step is the value saved from the previous step:

\[
d[n] = v[n-1]
\]

With a one-step delay, an initial value `v[−1]` is required to compute the first step.

### Single delay and multiple delays

| Delay | Meaning | Initial values needed |
|---|---|---|
| 1-step | Stores one most recent result | One initial value |
| 2-step | Stores two prior results | Two initial values |
| k-step | Retains history of k values | k initial values or equivalent initialization policy |

Step-based delay is not necessarily a delay in seconds. A one-token delay means the value is consumed in the subsequent firing/iteration; waiting 500 ms in wall-clock time requires a timer or time-based operator.

### Delay is semantics, not just a queue

A queue may be used to implement a delay, but the two concepts are not identical:

- Delay specifies which value belongs to the current step and which belongs to a later step.
- A queue merely stores a sequence of items and can have various read/write policies.
- An empty queue does not fabricate an initial value on its own.
- A queue containing multiple tokens is not necessarily equivalent to a k-step delay unless consumption order and timing are specified.

Delay must be part of the data contract so the scheduler, checkpoints, and replays interpret it consistently.

## 3. Initial tokens: bootstrapping a cycle

In token-based models like Kahn Process Networks or Synchronous Dataflow, an edge may hold tokens from the start. The initial number of tokens on an edge is called the **initial marking**; each token's value is initial data.

Simple feedback loop example:

~~~mermaid
flowchart LR
    A["Actor A"] -->|"output"| B["Actor B"]
    B -->|"feedback: initial token = 0"| A
~~~

If A needs one token from B before firing and B also needs one token from A before firing, neither actor can start when both edges are empty. An initial token on the feedback edge provides data for the first firing.

### Initial state example

~~~text
Feedback FIFO:
  initial: [0]

Firing 1:
  actor reads 0
  computes result 5
  result 5 is stored for next time

Firing 2:
  actor reads 5
  computes next result
~~~

An initial token is not a value computed from current input. It is the starting state defined by the problem, such as:

- 0 for an accumulator starting from 0.
- 1 for a multiplicative accumulator starting from 1.
- Two values, 0 and 1, for the Fibonacci sequence.
- The last persisted measurement for a recovered controller.

### Not every cycle needs only one token

A single initial token suffices only if the actor can fire with that token count and type. If an actor consumes 2 input tokens per firing, one initial token may still be insufficient.

General condition:

~~~text
actor is enabled when:
  every input channel has enough tokens to consume
  and every output channel has enough capacity for tokens to produce
~~~

For SDF graphs, examine production/consumption rates on every port and the initial marking on every edge. One token per cycle is a helpful intuition for some simple graphs, not a sufficient proof for all multi-rate networks.

## 4. Example: accumulator with feedback

We want to compute the running sum of a numeric stream:

\[
y[n] = y[n-1] + x[n], \qquad y[-1] = 0
\]

Graph:

~~~mermaid
flowchart LR
    X["x[n]"] --> A["Adder"]
    D["Delay<br/>initial = 0"] --> A
    A --> Y["y[n]"]
    A --> D
~~~

With input:

~~~text
x = [3, 2, -1, 4]
~~~

We obtain:

| Step n | Input x[n] | Initial/previous y[n−1] | Output y[n] |
|---:|---:|---:|---:|
| 0 | 3 | 0 | 3 |
| 1 | 2 | 3 | 5 |
| 2 | -1 | 5 | 4 |
| 3 | 4 | 4 | 8 |

Result:

~~~text
y = [3, 5, 4, 8]
~~~

At each step, the adder reads only the old value from the delay. After computing, it updates the delay with the new output for the next step. This prevents the current calculation from erroneously reading the very value it is producing.

### Simulating in Java 17

~~~java
import java.util.ArrayList;
import java.util.List;

public class FeedbackAccumulator {
    private long previous;

    FeedbackAccumulator(long initialValue) {
        this.previous = initialValue;
    }

    long process(long input) {
        long output = Math.addExact(previous, input);
        previous = output;
        return output;
    }

    public static void main(String[] args) {
        FeedbackAccumulator accumulator = new FeedbackAccumulator(0);
        List<Long> outputs = new ArrayList<>();

        for (long input : List.of(3L, 2L, -1L, 4L)) {
            outputs.add(accumulator.process(input));
        }

        System.out.println(outputs); // [3, 5, 4, 8]
    }
}
~~~

`previous` acts as the one-step delayed state. `process` reads the old state, computes the output, and updates state for the next call. `Math.addExact` detects overflow instead of silently wrapping around; the application must define how to handle the exception if the sum exceeds `long` range.

This example runs sequentially. If `process` is called concurrently from multiple threads on the same instance, reading and updating `previous` can race. With stateful actors, ensure each state instance is processed sequentially or use appropriate synchronization/partitioning.

## 5. Example: Fibonacci with two initial values

Fibonacci sequence:

\[
F[n] = F[n-1] + F[n-2]
\]

with:

\[
F[0]=0,\qquad F[1]=1
\]

The graph requires two delay registers:

~~~mermaid
flowchart LR
    D1["Delay 1<br/>initial 0"] --> A["Adder"]
    D2["Delay 2<br/>initial 1"] --> A
    A --> O["F[n]"]
    D2 --> D1
    A --> D2
~~~

On each iteration:

1. Read the two old values `a` and `b`.
2. Compute `next = a + b`.
3. Emit `next`.
4. Update both delays: the first delay receives `b`, the second receives `next`.

~~~java
import java.util.ArrayList;
import java.util.List;

public class FibonacciFeedback {
    public static List<Long> generate(int count) {
        long previous2 = 0; // F[0]
        long previous1 = 1; // F[1]
        List<Long> values = new ArrayList<>();

        for (int i = 0; i < count; i++) {
            if (i == 0) {
                values.add(previous2);
                continue;
            }
            if (i == 1) {
                values.add(previous1);
                continue;
            }

            long next = Math.addExact(previous2, previous1);
            values.add(next);
            previous2 = previous1;
            previous1 = next;
        }
        return values;
    }

    public static void main(String[] args) {
        System.out.println(generate(8));
        // [0, 1, 1, 2, 3, 5, 8, 13]
    }
}
~~~

The two initial values cannot be replaced with an arbitrary single initial token. They define the initial conditions of the recurrence; changing them alters the entire sequence.

## 6. Firing, initial marking, and scheduling in SDF

In Synchronous Dataflow, each actor has fixed production/consumption rates on each port. An actor is enabled when all inputs have enough tokens; with bounded buffers, output edges must also have sufficient free slots.

For an edge `e`:

\[
q_e(k) = d_e + P_e(k) - C_e(k)
\]

Where:

- `d_e`: number of initial tokens.
- `P_e(k)`: number of tokens produced after `k` firings.
- `C_e(k)`: number of tokens consumed after `k` firings.

Validity condition:

\[
0 \leq q_e(k) \leq capacity(e)
\]

The initial marking affects initial state and whether actors can start. The repetition vector is still determined by balancing total production/consumption on the edges; initial tokens do not change declared rates.

### Example: actor requiring two tokens

Suppose actor A consumes 2 tokens on the feedback edge per firing:

| Initial tokens | Can A fire initially? |
|---:|---|
| 0 | No |
| 1 | No, missing 1 token |
| 2 | Yes, if other inputs are also ready |

After A fires, remaining tokens depend on consumption rates and how many tokens other actors produce. Therefore, proving a periodic schedule must simulate the full marking across steps rather than looking only at initial token counts.

### Initial tokens and capacity are distinct

- **Initial token count** is the amount of data present at startup.
- **Capacity** is the maximum number of tokens an edge can hold.

If initial token count equals capacity, the queue starts full. The producer cannot write until the consumer frees a slot. Capacity must be at least the initial token count, though that condition alone does not guarantee no subsequent firing will block.

## 7. Cycles without delay and algebraic loops

Consider the cycle:

~~~mermaid
flowchart LR
    A["A"] --> B["B"]
    B --> C["C"]
    C --> A
~~~

If each actor requires one token from its predecessor before firing and all edges start empty, no actor is enabled. The network has no first step to produce tokens.

In signal processing models, a cycle without delay is sometimes called an **algebraic loop**. Values at the same instant mutually depend on one another:

~~~text
a = f(c)
b = g(a)
c = h(b)
~~~

It cannot be solved by sequential execution in topological order because no topological order exists. Depending on the problem domain, you can:

- Add a delay if business logic genuinely permits using the previous step's value.
- Solve simultaneous equations numerically if it is a same-instant algebraic relationship.
- Redesign the graph to cleanly separate state update and output.

Do not arbitrarily inject initial tokens just to make the program run. Adding a delay changes semantics: current output will depend on old state instead of simultaneous values.

## 8. Feedback in streams and stateful processing

Feedback does not appear solely in signal models. Many business pipelines retain state across events:

- Cumulative revenue per store.
- Consecutive failed logins per account.
- Order status across `created`, `paid`, and `shipped` events.
- Counters or rolling metrics per partition.
- A controller adjusting parameters based on prior measurements.

Consecutive failure counter example:

~~~text
state(account) = consecutive failures prior to current event

on event:
  if event is failure:
    state = state + 1
  if event is success:
    state = 0
  emit new state
~~~

In dataflow, state can be represented as feedback from an actor's output to its next execution. With many accounts, state is typically partitioned by key so each key has an independent update history.

### Per-key state

~~~mermaid
flowchart LR
    E["Incoming events"] --> P["Partition by accountId"]
    P --> A["Stateful actor"]
    A --> S["Updated state / output"]
    S -.->|"state for next event"| A
~~~

Each key has its own state:

~~~text
account-1 -> failureCount = 2
account-2 -> failureCount = 0
account-3 -> failureCount = 5
~~~

If two events for the same key are processed concurrently on the same state without ordering or transactions, updates can overwrite each other. Choose one of:

- Serialize processing per key.
- Use a dedicated actor/mailbox per key or partition.
- Use optimistic concurrency/version checks.
- Use atomic updates when operations and storage support them.

You do not have to serialize every key globally; independent partitions can execute in parallel.

## 9. Checkpointing and recovering feedback state

When a process restarts, feedback state must be restored accurately. Restoring only the input offset while losing state produces incorrect results in subsequent executions.

Accumulator example:

~~~text
Processed x[0..99]
current state = 420
committed source offset = 100
~~~

After restart, starting from event 100 while state reverts to 0 yields a wrong accumulated sum. If state is restored to 420 while offset rolls back to 90, events 90..99 may be re-added, creating duplicates.

### What must a checkpoint bind together?

- State value or state snapshot for each actor/key.
- State version/schema.
- Processed source offset/sequence.
- Feedback queue/delay contents and token ordering if not yet folded into the state snapshot.
- Output commit marker or transaction boundary.
- Partition/epoch to distinguish runs and recoveries.

### Relationship between state and offset

State and source position must represent a consistent boundary. Common approaches:

1. Write state and offset in the same transaction if storage supports it.
2. Use checkpoint barriers to snapshot state alongside input position.
3. Use a changelog/event log to reconstruct state from a snapshot point.
4. Attach event IDs/versions for idempotent updates on replay.

If state is written before the offset commits, events may replay. If offset commits before state, events may be skipped after a crash. Commit ordering and source/sink recoverability must be explicitly defined.

### State schema evolution

State can outlive a single application version. When changing data types, adding fields, or altering semantics, migration/versioning is needed:

- Maintain backward compatibility to read old state during transition.
- Write testable and recoverable migrations.
- Never interpret old state under a new schema if field semantics changed.
- Verify checkpoints after upgrade before resuming the processing stream.

## 10. Retries, duplicates, and side effects in feedback loops

State updates are usually non-idempotent:

~~~text
state = state + 1
~~~

If the same event is processed twice, state increments twice. Feedback propagates the duplicate's effect into all subsequent iterations.

Example:

~~~text
initial state = 5
event E: increment

Process 1st time -> 6
Replay E         -> 7
~~~

To control this:

- Use unique event IDs and record processed markers within an appropriate scope.
- Commit state and checkpoints transactionally or via checkpoint barriers.
- Use sequences/versions to reject stale or duplicate updates.
- Ensure external side effects carry idempotency keys.
- Determine whether retries can re-emit downstream outputs.

Do not rely on FIFO ordering to conclude duplicates cannot happen. FIFO preserves the order of written tokens; it does not automatically filter out a resent event.

## 11. Testing feedback and observing state

### Invariants to verify

- Initial values/tokens match the algorithm's starting conditions.
- Each firing reads the exact prior state version before updating.
- New state is published only after computation succeeds per contract.
- Each event impacts state the exact intended number of times.
- Event ordering within a key/partition is preserved if the algorithm depends on order.
- Checkpoints restore state and source position consistently.
- Feedback queues stay non-negative and within capacity.
- Cycles can start with the configured initial marking.

### Test scenarios

1. Starting with initial token count 0 vs. a valid starting value.
2. Testing a token-starved cycle to confirm the scheduler reports no enabled actors.
3. Verifying one-step and multi-step delays with known input sequences.
4. Restarting from a checkpoint and comparing output against an uninterrupted run.
5. Crashing after state update but before offset commit.
6. Replaying the same event ID twice to verify deduplication.
7. Two same-key events arriving concurrently to test serialization/version conflicts.
8. Changing state schema and restoring an old checkpoint.
9. Filling a bounded feedback queue to test backpressure and deadlock handling.

### Metrics to monitor

| Metric | Meaning |
|---|---|
| `feedback_tokens` | Current token count on feedback edge |
| `initial_marking` | Configured initial token count |
| `state_version` | Active state version |
| `state_update_total` | Count of state updates |
| `duplicate_event_total` | Events detected as duplicates |
| `checkpoint_age` | Time since last checkpoint |
| `restore_duration` | Time to restore state |
| `blocked_firing_total` | Times an actor could not fire due to missing tokens/slots |
| `loop_progress` | Iteration/sequence progress of the loop |

With key-partitioned state, avoid putting every key into metric labels if key counts are large; use histograms/counters per partition or stage, keeping specific keys in controlled logs/traces.

## 12. Common design mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Creating a feedback cycle with no initial tokens | No actor is enabled | Declare initial conditions or resolve algebraic loop |
| Adding arbitrary initial tokens | Alters algorithm results | Derive initial state from business/math requirements |
| Confusing one-firing delay with delay in seconds | Wrong timing semantics | Use timers/time windows when wall-clock time is needed |
| Checking token presence while ignoring consumption rate | Actor fires with insufficient data | Check sufficient tokens on all inputs |
| Excluding initial tokens from capacity | Queue starts full on startup | Capacity must at least equal initial marking |
| Uncontrolled concurrent state updates | Lost updates or race-dependent results | Serialize per key or use versioning/atomic updates |
| Restoring offsets without restoring state | Post-restart results are wrong | Checkpoint state and source position consistently |
| Retrying non-idempotent events | State updated multiple times | Event IDs, dedup, and transactions |
| Assuming feedback FIFO eliminates duplicates | Replay can still resend tokens | Deduplicate by identity/sequence |
| Using topological sort on cyclic graphs | No global topological order exists | Token-driven scheduler or explicit delay semantics |

## 13. Applied exercises

### Exercise 1 — Accumulator

Given the recurrence:

~~~text
y[n] = y[n-1] + 2x[n]
y[-1] = 10
x = [1, 3, -2, 4]
~~~

Compute the output sequence and explain the initial token value used on the first firing.

**Hint:** outputs are 12, 18, 14, 22 respectively.

### Exercise 2 — Two-step delay

An actor requires the two most recent values to compute:

~~~text
y[n] = x[n] + x[n-1] + x[n-2]
~~~

Determine how many delay registers and initial values are needed if samples prior to startup are assumed to be 0.

### Exercise 3 — Tokenless cycle

Two actors A and B each require one token from the other before firing. Both channels start empty. Describe their enabled state and explain why the scheduler cannot start. Propose a fix suitable for a stateful problem.

### Exercise 4 — Multi-rate feedback

An actor needs 2 tokens on its feedback input per firing. Initial marking has only 1 token. Can the actor fire the first time? If not, what additional information must be checked to choose a valid initial marking?

### Exercise 5 — State recovery

An accumulator processed 100 events and holds state 420. Analyze two crash cases: (a) state was written but offset was not committed; (b) offset was committed but state was not written. State how to avoid lost or doubled effects.

### Exercise 6 — Keyed stateful actor

A pipeline counts consecutive failed logins by account ID. Design the partition key, initial state, update rule, handling of success events, deduplication, and checkpointing. What happens if two events for the same account are processed concurrently?

### Checklist before deploying a feedback loop

- Does the feedback edge carry the current value or the previous firing's value?
- Is the delay one step, multiple steps, or a wall-clock duration?
- Do initial tokens/values accurately reflect starting conditions?
- Does every actor have enough tokens per consumption rate for its first firing?
- Does the feedback queue have capacity compatible with initial marking and schedule?
- Does the scheduler understand cycles rather than assuming a DAG?
- Are state updates serialized per key/partition where required?
- Do state and source offsets/checkpoints share a consistent boundary?
- Can retries/replays apply state updates twice?
- Can loop progress, blocked firings, and checkpoint age be observed?

Feedback edges carry prior execution results back into subsequent executions. Delays define **when** that value is used; initial tokens define the **first value** of the cycle. When these semantics are explicit and state is consistently checkpointed, pipelines can implement accumulation, feedback, and stateful processing while controlling ordering, liveness, and failure recovery.