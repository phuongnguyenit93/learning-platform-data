# Executability, Deadlock, and Initial-State Validation

## 1. Why Can an SDF Graph Still Fail to Run?

In **Synchronous Dataflow (SDF)**, a program is described by actors (processing nodes), FIFO channels (data channels), and the numbers of tokens that each activation consumes or produces. A distinctive feature of SDF is that production and consumption rates on each edge are declared in advance as fixed integers. Consequently, we can analyze the graph, compute how many times each actor must run in a cycle, and build a static schedule before execution.

However, **finding each actor's repetition count does not prove the graph can run**. A graph can be balanced in total token counts yet deadlock right from the initial state because no actor has enough tokens on all inputs. Similarly, a schedule can have the right firing counts yet exceed buffer capacity at an intermediate point.

This lesson belongs to the **Synchronous Dataflow** chapter of the **DATAFLOW_PROGRAMMING** module. We will analyze three closely linked questions:

1. **Consistency:** Do the rates allow actors to run in a balanced repetition ratio?
2. **Executability and deadlock:** Starting from the initial token state, can a schedule execute all required firing counts without getting stuck?
3. **Initial-state and buffer validation:** Are the initial token counts, token values, actor states, and channel capacities sufficient for the schedule to run correctly with bounded memory?

After this lesson, you can formulate balance equations, find the repetition vector, simulate a candidate schedule, detect deadlocks caused by missing initial tokens, calculate buffer capacity for a schedule, and design a pre-deployment validation workflow.

## 2. SDF Graph Model and Enablement Rules

An SDF graph can be written as:

\[
G=(V,E)
\]

Where:

- \(V\) is the set of actors (computation nodes).
- \(E\) is the set of directed edges, each typically representing a FIFO channel.
- Each actor has a firing with numbers of tokens consumed on each input port and produced on each output port.
- Each edge has a number of initial tokens, called the **initial marking** or initial tokens.

For edge \(e=(u,v)\), define:

- \(p_e\): number of tokens source actor \(u\) produces on edge \(e\) in one firing.
- \(c_e\): number of tokens destination actor \(v\) consumes on edge \(e\) in one firing.
- \(d_e\): number of initial tokens on edge \(e\).
- \(b_e(t)\): number of tokens currently present on edge \(e\) at state \(t\).
- \(B_e\): maximum buffer capacity, if the system implements bounded buffers.

**Actor \(v\) is data-enabled** when every input channel has enough tokens:

\[
\forall e\in In(v): b_e \geq c_e
\]

This is the *enabled* condition in the FIFO token model. If an actor has three inputs, missing tokens on even one input means the actor cannot fire yet, even if the other two inputs already have enough.

When the actor fires, the token model updates:

\[
b'_e=b_e-c_e(v)+p_e(v)
\]

Where \(c_e(v)\) or \(p_e(v)\) equals 0 if the actor neither consumes nor produces on that edge. For an edge connecting two distinct actors, usually only one side consumes and one side produces.

If buffers are bounded, besides having enough inputs, the firing must not exceed capacity:

\[
b'_e \leq B_e
\]

The runtime can check output buffer space before starting the firing, or use an equivalent execution mechanism. Subtracting inputs then adding outputs is how marking is computed after a firing; for a feedback edge entering and leaving the same actor, newly produced tokens cannot be reused within that same firing.

### 2.1. A Firing Is an Execution with Fixed Token Quantities

Example actor `A` with one input and one output:

```text
Input:  consumes 2 tokens
Output: produces 3 tokens
```

If the input channel has 1 token, `A` is not yet enabled. Once at least 2 tokens exist, `A` can fire, consuming 2 tokens and producing 3 tokens at the output. In classical SDF, token counts per firing are fixed; an actor can run many times but does not change its rates on its own based on token values.

This property differs from an ordinary event stream, where each callback may emit a varying number of elements depending on payload. If rates depend on data, an extended model such as Cyclo-Static Dataflow (CSDF), Boolean Dataflow, or Dynamic Dataflow is required rather than mechanically applying fixed SDF analysis.

### 2.2. Initial Tokens Represent Delays in the Graph

An initial token is not just a number to let the scheduler start. That token carries a **real data value** and can represent state carried over from a previous cycle, such as:

- An initialization value in a feedback loop.
- A prior data sample of a digital filter.
- Initial state of a control pipeline.
- A pre-existing result allowing an actor to begin processing.

In a closed loop where every actor waits for a token from the preceding actor, initial tokens may be a necessary condition to start. However, token counts and values must match actor logic; merely adding dummy tokens to eliminate deadlock can make calculation results wrong.

## 3. Consistency and Token Balance Equations

An SDF graph is **consistent** if there exists a positive integer vector of firing counts such that total tokens each actor produces on an edge equal total tokens the next actor consumes on that edge in one cycle.

Let \(q_v\) be the firing count of actor \(v\) in one cycle. For edge \(e=(u,v)\):

\[
q_u p_e=q_v c_e
\]

This is the **balance equation**. It ensures that after every actor runs the full number of times in the repetition vector, total tokens produced and consumed on each edge match. For a closed graph, the marking at the end of the cycle can return to the initial marking.

### 3.1. Example Finding the Repetition Vector

Consider three actors `A`, `B`, `C` connected in a cycle:

- `A` consumes 1 token from `C` and produces 2 tokens for `B`.
- `B` consumes 3 tokens from `A` and produces 3 tokens for `C`.
- `C` consumes 2 tokens from `B` and produces 1 token for `A`.

Graph:

```mermaid
flowchart LR
    C["C<br/>consume 2, produce 1"] -->|"1 token / firing"| A["A<br/>consume 1, produce 2"]
    A -->|"2 tokens / firing"| B["B<br/>consume 3, produce 3"]
    B -->|"3 tokens / firing"| C
```

Equations on the three edges:

\[
2q_A=3q_B
\]

\[
3q_B=2q_C
\]

\[
q_C=q_A
\]

A minimal positive integer solution is:

\[
(q_A,q_B,q_C)=(3,2,3)
\]

Check:

| Edge | Total produced in cycle | Total consumed in cycle |
|---|---:|---:|
| A → B | \(3 \times 2=6\) | \(2 \times 3=6\) |
| B → C | \(2 \times 3=6\) | \(3 \times 2=6\) |
| C → A | \(3 \times 1=3\) | \(3 \times 1=3\) |

Thus, one cycle needs 3 firings of `A`, 2 firings of `B`, and 3 firings of `C`.

**What has not yet been proven:** The equations only prove token quantities balance after one cycle. They do not tell which firing can run first, whether the initial marking has enough tokens, or how much buffer space is needed.

### 3.2. Inconsistent Graph

If the system of equations has no suitable positive integer solution, the graph is inconsistent under the declared rates. For instance, suppose there are two independent edges between `A` and `B`: the first requires `A` to produce 2 tokens and `B` to consume 3 tokens, giving `2q_A=3q_B`; the second requires `A` to produce 1 token and `B` to consume 1 token, giving `q_A=q_B`. Together the two equations only have the zero solution `q_A=q_B=0`, so no positive integer repetition vector exists.

In practice, balance equations are solved by propagating ratios across actors and checking constraints when revisiting an actor that already has a value. If two paths yield conflicting ratios, the graph is inconsistent. For graphs with multiple independent connected components, each component can have its own repetition vector; a suitable common ratio must be chosen if a single global schedule is desired.

### 3.3. A Repetition Vector Is Not an Execution Schedule

The repetition vector only tells **how many times** each actor must fire in a cycle. The *schedule* also determines **in what order** firings are executed.

The following sequences all have the exact same firing counts `(q_A,q_B,q_C)=(3,2,3)`, yet not all of them are executable from marking `(0,0,3)`:

```text
A A A B B C C C    # executable
A A B A B C C C    # executable
A B A C A B C C    # not executable: B needs 3 AB tokens, but A has produced only 2
```

Not every sequence is executable from the same initial marking. A valid schedule must verify the enabled condition at **every step**, rather than merely checking counts at the end.

## 4. How Do Consistency, Executability, Liveness, and Deadlock Differ?

| Term | Meaning | Verification question |
|---|---|---|
| Consistency | Rates have a balanced repetition vector | Does a positive integer firing ratio exist? |
| Executability | A valid firing schedule exists from the initial marking | Can the planned firings execute sequentially? |
| Boundedness | Buffers do not exceed chosen limits during the schedule | Does any intermediate marking exceed capacity? |
| Liveness | The system can continue making progress per the model without getting permanently stuck | Does a continuing execution sequence exist? |
| Deadlock | Work remains to be done yet no actor is enabled (or resources cannot be granted) | Why can no actor proceed? |
| Termination/quiescence | Planned work has finished or the source ended normally | Are there no remaining firings to execute? |

**Deadlock** must be distinguished from **normal termination**. A finite graph that has executed all required firings and has no remaining work has reached a finished state when no actor is enabled, not an error. Conversely, if the schedule still has actors that must run yet all lack input tokens or output capacity, the system is stuck.

In environments with external data sources, having no new tokens for a while is not necessarily deadlock: the source may be temporarily idle. Classical SDF analysis assumes known structure and token quantities per the model; when introducing dynamic sources, source-close events, late data, and wait conditions must be modeled explicitly.

## 5. Initial Marking Determines Startability

The initial marking is the vector of initial token counts across all edges:

\[
M_0=(d_{e_1},d_{e_2},\ldots,d_{e_m})
\]

For the three-actor graph above, denote the marking as:

\[
M=(b_{AB},b_{BC},b_{CA})
\]

Suppose initially:

\[
M_0=(0,0,1)
\]

Only actor `A` can fire because `A` needs 1 token on `C \rightarrow A`. After `A` runs:

\[
M_1=(2,0,0)
\]

At this point:

- `A` needs 1 token on `C \rightarrow A`, but the channel has 0.
- `B` needs 3 tokens on `A \rightarrow B`, but the channel only has 2.
- `C` needs 2 tokens on `B \rightarrow C`, but the channel has 0.

No actor is enabled. The graph deadlocks after one firing, even though the balance equations have repetition vector `(3,2,3)`.

```mermaid
flowchart TD
    S["Initial marking: AB=0, BC=0, CA=1"] --> A["A fires once"]
    A --> T["Marking: AB=2, BC=0, CA=0"]
    T --> D["A needs 1; B needs 3; C needs 2"]
    D --> X["No actor enabled: DEADLOCK"]
```

This is a key example: **consistent does not mean executable**. Initial tokens must be sufficient to drive a complete firing sequence.

### 5.1. Fixing the Initial Marking So the Schedule Can Run

If the initial marking is changed to:

\[
M_0=(0,0,3)
\]

We can execute the schedule:

\[
\sigma=A\,A\,A\,B\,B\,C\,C\,C
\]

Simulating each firing:

| Step | Actor firing | AB before → after | BC before → after | CA before → after | Explanation |
|---:|---|---:|---:|---:|---|
| 0 | — | 0 | 0 | 3 | Initial marking |
| 1 | A | 0 → 2 | 0 | 3 → 2 | A consumes 1 CA, produces 2 AB |
| 2 | A | 2 → 4 | 0 | 2 → 1 | A continues firing |
| 3 | A | 4 → 6 | 0 | 1 → 0 | Enough (6 tokens) for two firings of B |
| 4 | B | 6 → 3 | 0 → 3 | 0 | B consumes 3 AB, produces 3 BC |
| 5 | B | 3 → 0 | 3 → 6 | 0 | B completes two firings |
| 6 | C | 0 | 6 → 4 | 0 → 1 | C consumes 2 BC, produces 1 CA |
| 7 | C | 0 | 4 → 2 | 1 → 2 | C continues |
| 8 | C | 0 | 2 → 0 | 2 → 3 | C completes the cycle |

The final marking returns to:

\[
M_8=(0,0,3)=M_0
\]

The schedule executed the full repetition vector and returned to the initial token state. This is a **periodic admissible schedule** for the closed graph in the example.

The schedule above proves that at least one valid execution exists. It does not prove this schedule is optimal in buffer capacity or runtime; a different order can have a different peak occupancy.

### 5.2. Initial Tokens Must Match Both Count and Value

In the example above, we checked only token counts. If a token on `C → A` carries an invalid state value (for instance, a filter expects prior sample history but the token holds data with the wrong schema), the schedule may still be enabled by count while producing wrong business results.

Therefore, initial validation needs two layers:

- **Structural marking:** are there enough tokens on every edge?
- **Data validity:** do tokens have the right type, version, value domain, and state semantics?

If an actor holds internal state, the actor's initial state and the relationship between that state and initial tokens must also be checked.

## 6. How to Check Whether a Schedule Is Executable

Given a candidate schedule:

\[
\sigma=(v_1,v_2,\ldots,v_k)
\]

We simulate from \(M_0\). At step \(i\), actor \(v_i\) is allowed to fire only if:

1. All input edges have enough tokens to consume.
2. Output edges have enough remaining capacity after updating (if buffers are bounded).
3. Actor state conditions and runtime resource requirements are met according to the model.

After firing, update the marking and proceed to the next step. If any step is not enabled, the schedule is not executable from the current marking.

### 6.1. Marking Simulation Algorithm

```text
marking = initialTokenCounts

for actor in candidateSchedule:
    if any input[e] has fewer than consumeRate(actor, e):
        return NOT_EXECUTABLE with blocked actor and marking

    next = marking - consumedTokens + producedTokens

    if any bounded edge exceeds capacity:
        return BUFFER_OVERFLOW with edge and next occupancy

    marking = next

if firingCounts(candidateSchedule) != repetitionVector:
    return INCOMPLETE_SCHEDULE

if graph is closed and marking != initialMarking:
    return INVALID_PERIODIC_SCHEDULE

return EXECUTABLE
```

This algorithm describes validating an **existing** schedule. To find a schedule, a scheduler can pick enabled actors using different strategies (actor priority, round-robin, search with backtracking). A greedy choice can hit a dead end even when another schedule exists; for complex graphs, appropriate SDF scheduling algorithms or specialized analysis tools are needed.

### 6.2. State Tables Help Pinpoint the Exact Bottleneck

When simulating, do not merely log "actor A blocked." Record complete details:

| Information | Contents to store |
|---|---|
| Schedule step | Firing index |
| Actor under inspection | Actor name and completed firing count |
| Input channels | Current occupancy / consumption rate |
| Output channels | Current occupancy / capacity |
| Marking | Token counts on all relevant edges |
| Initial tokens | Starting values and origin |
| Block reason | Missing inputs, lack of output space, invalid state, or unavailable resources |

This table distinguishes deadlocks caused by missing tokens from stalls caused by full buffers or execution resources.

## 7. Buffer Capacity and Static Schedules

In SDF, once a valid firing schedule exists, we can compute maximum occupancy on each edge to statically allocate buffers.

For each edge `e`, let `b_e(i)` be the token count after firing step `i`. Minimum capacity for **that specific schedule** is:

\[
B_e^{min}=\max_{0\leq i\leq k} b_e(i)
\]

In schedule `A A A B B C C C` with initial marking `(0,0,3)`:

| Edge | Peak occupancy | Minimum capacity for this schedule |
|---|---:|---:|
| A → B | 6 | 6 |
| B → C | 6 | 6 |
| C → A | 3 | 3 |

If the `A → B` buffer implementation only has capacity 5 while the static schedule runs all three firings of A before B, the third firing of A cannot emit its 2 tokens. This schedule is not executable with that capacity, even though A's input condition still holds.

**Note:** Minimum capacity depends on the schedule. Another schedule may exist with lower peak occupancy. Thus, buffer optimization is a joint problem of schedule selection and capacity verification, rather than simply taking total tokens at cycle end.

### 7.1. Input Tokens and Output Space Are Two Distinct Conditions

An actor can have enough input tokens yet still be unable to fire because an output buffer is full. Conversely, output buffers can have room while the actor lacks input tokens. When diagnosing a system, separate:

- **Input starvation:** not enough tokens to run.
- **Output blocking:** not enough room to emit results.
- **Resource blocking:** worker/executor or device is unavailable.
- **State/guard blocking:** business conditions or actor state prevent running.

Ideal SDF focuses on tokens and rates. Real runtimes also involve threads, DMA, devices, network buffers, and queue limits. These factors must be incorporated into the capacity model or scheduler when they affect progress.

## 8. Deadlock: Causes, Symptoms, and Analysis

**Deadlock** occurs when firings remain to be executed yet no actor can proceed under current conditions. In SDF, common causes include:

1. **Missing initial tokens in feedback loops:** every actor in the loop waits for data from another actor.
2. **Initial marking insufficient for rates:** startup tokens exist, but not enough for a firing sequence to reach the actor producing needed tokens.
3. **Wrong firing schedule chosen:** an earlier choice strands the current schedule attempt, even though another feasible schedule exists.
4. **Output buffer full:** an actor has enough inputs yet cannot emit outputs; downstream meanwhile waits for other data.
5. **Rates or topology declared incorrectly:** production/consumption do not reflect the real contract.
6. **State/guard depends on conditions never satisfied:** this belongs to runtime extensions or actor logic, not token balance alone.

### 8.1. Deadlock in a Feedback Loop Without Tokens

```mermaid
flowchart LR
    A["Actor A<br/>needs 1"] --> B["Actor B<br/>needs 1"]
    B --> A
    N["Initial tokens = 0"] -.-> A
```

If `A` runs only when receiving a token from `B`, and `B` runs only when receiving a token from `A`, an empty initial state lets neither actor fire. Adding one delay token to an edge can start the chain, provided that token carries a valid business initialization value.

### 8.2. Deadlock Differs from Starvation and Backpressure

| Phenomenon | Characteristics | Example |
|---|---|---|
| Deadlock | No actor can advance due to mutual wait dependencies | Feedback loop with no tokens |
| Starvation | An actor is repeatedly passed over by the scheduler despite being runnable | Scheduler permanently prioritizes one branch |
| Backpressure | Downstream signals lack of demand/capacity, slowing upstream | Subscriber requests only one item at a time |
| Temporary waiting | Waiting for an external event that may arrive later | Source has not emitted the next token yet |
| Normal completion | Completed required firings and terminated legitimately | Finite graph finished its cycle |

A system can be deadlock-free yet slow due to starvation or bottlenecks. It may also have no running actors temporarily because the scheduler has no ready tasks while an external source is about to send tokens. Know system boundaries and termination conditions before drawing conclusions.

### 8.3. Is Having a Token on Every Cycle Enough?

For many simple graphs, an initial token on a feedback loop is necessary to break startup deadlock. However, **one cannot conclude that placing one token on every cycle makes every SDF graph executable**. Rates may demand multiple tokens on an edge; cycles can intersect and share buffers; a schedule can drain an edge before another actor produces enough tokens.

All consumption/production conditions and markings must be simulated. When buffer capacities exist, output space must also be checked at every step.

## 9. Validating Initial State Before Running

Initial state is more than token counts. A deployment checklist should cover:

| Item | Check | Potential failure |
|---|---|---|
| Topology | Actors, ports, edges connected properly | Edge wired to wrong port |
| Rates | Production/consumption are valid constants | Negative rates or contract mismatch |
| Balance equations | Positive integer repetition vector exists | Inconsistent graph |
| Initial marking | Non-negative token counts on the right edges | Feedback loop fails to start |
| Initial token values | Valid schema, version, value range | Actor receives token yet miscomputes |
| Actor state | Initial state satisfies invariants | Filter/state machine misinitialized |
| Buffer capacity | Enough room for planned schedule | Output blocking |
| Schedule | Each firing enabled, covers repetition vector | Schedule hits a dead end |
| Periodic return | Final marking matches initial marking for closed graphs | Non-closing cycle |
| Runtime resources | Executors/devices/queues provisioned properly | Missing workers or resources |

### 9.1. Checking Initial Token Counts

For every edge `e`, verify:

\[
d_e \geq 0
\]

If buffers have capacity:

\[
0\leq d_e\leq B_e
\]

Beyond counts, verify token data types, FIFO order, and initialization values. If an actor needs 3 tokens of the same kind while the channel holds only 2, the actor is not enabled even though the buffer is non-empty.

### 9.2. Checking Actor State

An actor can hold internal state outside channel tokens, for example:

- An FIR filter retaining prior input samples.
- An accumulator with an initial seed.
- A decoder maintaining state-machine state.
- A control actor with an initial mode or phase.

State validation includes seed values, versions, invariants, and recoverability. If initial tokens represent historical samples, they must be consistent with internal state; the same information must not be loaded twice if the actor both reads state and consumes delay tokens.

### 9.3. Checking Startup and Deployment Ordering

In multi-worker deployments, initial-data validation must also determine:

1. Which buffers/channels are already created and ready?
2. Are initial tokens loaded exactly once, or is there a risk of duplicate loading on restart?
3. Is an actor allowed to start before its state store/checkpoint finishes restoring?
4. If one actor starts slowly, are upstream actors blocked cleanly?
5. When restarting part of a graph, are marking and state restored from the same checkpoint?

This is the operational extension of the SDF model; do not confuse a temporarily unready worker with a mathematical graph deadlock.

## 10. Process for Analyzing an SDF Graph

A practical workflow can proceed in order:

### Step 1 — Declare Graph and Rates

List every actor, input/output port, production rate, consumption rate, and FIFO channel. Ensure rates are known in advance and stay constant per firing under the SDF model used.

### Step 2 — Solve Balance Equations

Write \(q_u p_e=q_v c_e\) for every edge. Find the minimal positive integer repetition vector. If no consistent solution exists, stop and fix topology/rates or choose a different dataflow model.

### Step 3 — Define Initial Marking

Record initial token counts and values on every edge. For feedback cycles, identify which tokens represent delays or prior state. Do not insert dummy tokens solely so the scheduler can run.

### Step 4 — Generate Candidate Schedule

Select a firing order fulfilling the counts in the repetition vector. For small graphs, this can be done by hand or search; for large graphs, use static analysis/scheduling tools.

### Step 5 — Simulate Each Firing

At each step, check input token sufficiency, update marking, check output capacity, and log any blocked actors. If no actor is enabled while firings remain, mark deadlock at that marking.

### Step 6 — Compute Peak Buffer Occupancy

From markings after each step, find maximum occupancy on each edge. Pick capacities sufficient for the schedule; if memory must be reduced, try another schedule and recompute.

### Step 7 — Check End-of-Cycle State

For closed graphs, after every actor fires its exact repetition count, check whether the marking returns to the initial marking. Also check internal state if the cycle requires repeatable state.

### Step 8 — Test Runtime and Recovery

Test with real tokens, monitoring actor firings, queues, block reasons, buffer occupancy, and checkpoints. Test restarting mid-cycle to confirm initial state after recovery is consistent.

## 11. Java 17: Simulating Enabled Actors and Detecting Deadlock

The snippet below implements the exact `A → B → C → A` graph analyzed earlier. It checks firing eligibility based on marking and executes a static schedule when enough initial tokens exist.

```java
import java.util.ArrayList;
import java.util.List;

public class SdfInitialStateDemo {
    enum Actor { A, B, C }

    // Marking indexes: 0 = A->B, 1 = B->C, 2 = C->A.
    static boolean enabled(Actor actor, int[] m) {
        return switch (actor) {
            case A -> m[2] >= 1; // A consumes 1 from C->A
            case B -> m[0] >= 3; // B consumes 3 from A->B
            case C -> m[1] >= 2; // C consumes 2 from B->C
        };
    }

    static int[] fire(Actor actor, int[] marking) {
        if (!enabled(actor, marking)) {
            throw new IllegalStateException(
                actor + " is not enabled at " + show(marking));
        }

        int[] next = marking.clone();

        switch (actor) {
            case A -> {
                next[2] -= 1;
                next[0] += 2;
            }
            case B -> {
                next[0] -= 3;
                next[1] += 3;
            }
            case C -> {
                next[1] -= 2;
                next[2] += 1;
            }
        }
        return next;
    }

    static List<Actor> enabledActors(int[] marking) {
        List<Actor> result = new ArrayList<>();
        for (Actor actor : Actor.values()) {
            if (enabled(actor, marking)) {
                result.add(actor);
            }
        }
        return result;
    }

    static String show(int[] m) {
        return "AB=" + m[0] + ", BC=" + m[1] + ", CA=" + m[2];
    }

    public static void main(String[] args) {
        // Initial marking with only one token on C->A.
        int[] tooFew = {0, 0, 1};
        System.out.println("Start with too few tokens: " + show(tooFew));

        tooFew = fire(Actor.A, tooFew);
        System.out.println("After A: " + show(tooFew));
        System.out.println("Enabled: " + enabledActors(tooFew));
        // AB=2, BC=0, CA=0
        // Enabled: [] -> deadlock before completing the repetition vector.

        // Three initial tokens make the following static schedule executable.
        int[] enough = {0, 0, 3};
        List<Actor> schedule = List.of(
            Actor.A, Actor.A, Actor.A,
            Actor.B, Actor.B,
            Actor.C, Actor.C, Actor.C
        );

        System.out.println("Start periodic schedule: " + show(enough));
        for (Actor actor : schedule) {
            enough = fire(actor, enough);
            System.out.println(actor + " -> " + show(enough));
        }

        System.out.println("Final marking: " + show(enough));
        // Final marking: AB=0, BC=0, CA=3 (same as initial).
    }
}
```

Save file as `SdfInitialStateDemo.java`, compile with `javac SdfInitialStateDemo.java`, and run with `java SdfInitialStateDemo` on JDK 17 or later.

### 11.1. Reading Simulation Results

With initial marking `(0,0,1)`, only A is enabled. After one firing of A, the marking is `(2,0,0)`; no actor has enough tokens to continue. This is deadlock caused by an initial state insufficient for the cycle's rates.

With initial marking `(0,0,3)`, schedule `A,A,A,B,B,C,C,C` runs and ends at `(0,0,3)`. The code simulates only **token counts** without bounded capacities, real payloads, or internal state. Capacities are computed separately from occupancy as in Section 7.

### 11.2. Extending the Simulation to Check Capacity

`fire` can be extended to accept `int[] capacities`. After computing the next marking, check every edge:

```java
if (next[e] > capacities[e]) {
    throw new IllegalStateException("Buffer overflow on edge " + e);
}
```

In a general implementation, check all inputs have enough tokens first, then compute the next marking using consume/produce rules, then verify capacity, and commit the marking only if the firing is accepted. Never partially update some edges before discovering another edge overflows.

## 12. Finding a Schedule: From Greedy to Systematic Analysis

For a current marking, the set of enabled actors is:

\[
Enabled(M)=\{v\in V \mid \forall e\in In(v),\ b_e\geq c_e(v)\}
\]

A scheduler may pick any actor in this set if no other priority constraints apply. However, choosing an actor at the current step affects the marking at the next step.

### 12.1. Greedy Scheduler

A simple strategy picks the first enabled actor in a fixed order. Its advantage is easy implementation; its drawback is it may pick a branch that drives buffers high or enters a state unable to complete the planned schedule.

If greedy gets stuck, do not immediately conclude no schedule exists. Earlier choices may simply have been poor. For small graphs, use backtracking to try other enabled actors; for large graphs, apply SDF scheduling algorithms or appropriate reachability analysis.

### 12.2. Backtracking Over Markings

Search idea:

```text
search(marking, remainingFirings):
    if remainingFirings is empty:
        return marking satisfies final condition

    candidates = enabled actors with remaining count > 0

    for actor in candidates:
        next = simulate(actor, marking)
        if next respects capacities:
            if search(next, remainingFirings - actor) succeeds:
                return schedule with actor prepended

    return NO_SCHEDULE_FROM_THIS_MARKING
```

In practice, memoization on `(marking, remainingFirings)` pairs is needed to avoid revisiting identical states. The number of markings can grow rapidly, so exhaustive search is not always practical for large graphs. Balance equations, strongly connected components structure, and heuristics can narrow the search space.

### 12.3. Periodic vs. Non-Periodic Schedules

A periodic schedule executes the repetition vector and returns a closed graph to its initial marking; the same schedule can repeat. Non-periodic schedules may suit graphs with sources/sinks or finite tasks that do not repeat forever. When sources/sinks exist, model the amounts of inputs supplied and outputs consumed at system boundaries; do not require every edge's marking to return as in a closed graph unless the contract specifies so.

## 13. Initial State and Deadlock in Real Deployments

Token marking analysis is the foundation, yet runtimes also have resources and state outside the graph.

### 13.1. Initial Tokens Must Be Loaded Exactly Once

If an actor restarts and an adapter reloads initial tokens while the channel has already restored tokens from a checkpoint, the system can end up with duplicate tokens. Conversely, if the checkpoint contains markings yet code skips initial state, the actor can wait forever.

Choose one authoritative source for startup state:

- **Cold start:** initialize markings from versioned config/seeds.
- **Recovery:** restore markings and actor state from the same consistent checkpoint.
- **Replay:** rebuild markings by reading inputs from a defined offset/checkpoint without simultaneously reloading tokens already accounted for in replay.

Never mix cold-start seeds and recovery snapshots.

### 13.2. Actor State and Token Marking Must Be Consistent

A signal-filtering actor may need two historical samples. If the initial marking contains two historical tokens while actor state also already contains those same two samples, logic may double-count. Conversely, if actor state is empty and the marking lacks initial tokens, the first firing may lack context.

Startup documentation should record:

| Component | Initial value | Source | Version |
|---|---|---|---|
| Edge `history → filter` | 2 samples | Snapshot `filter-seed-4` | v4 |
| Actor state `filter` | Coefficients + mode | Config store | v4 |
| Output buffer | Empty | Runtime allocation | graph-v4 |
| Scheduler counters | 0 firings | Runtime | run-id |

### 13.3. Partial Graph Startup

In distributed deployments, not all actors start at the exact same moment. If upstream starts emitting while downstream is not yet ready, buffers can fill up. If downstream starts waiting for input while the source has not yet opened, that may be a normal waiting state.

A startup protocol should define clear states such as `INITIALIZING`, `READY`, `RUNNING`, `DRAINING`, `STOPPED`, `FAILED`. Transition to `RUNNING` only after topology, rates, marking, state stores, channels, and capacities have been verified. `READY` does not necessarily mean tokens are already present to fire; it means initialization and runtime preconditions are met.

## 14. Testing Executability and Deadlock

| Test | Setup | What must be proven |
|---|---|---|
| Balance equations | Rates on all edges | Positive integer repetition vector exists |
| Inconsistent graph | Two paths with conflicting ratios | Solver detects no solution |
| No initial token cycle | Closed loop with zero tokens | No actor enabled; reports deadlock |
| Insufficient initial marking | E.g., `(0,0,1)` | Runs A once then deadlocks |
| Executable marking | E.g., `(0,0,3)` | Schedule completes repetition vector |
| Periodic return | Closed graph | Final marking equals initial marking |
| Buffer capacity | Capacity smaller than peak | Schedule blocks/overflows at the exact edge |
| Alternative schedule | Try different firing order | Peak occupancy and executability are compared |
| Invalid initial payload | Token with wrong schema/version | Startup validation rejects |
| Actor state mismatch | Inconsistent seed/state | Does not transition to RUNNING |
| Restart/recovery | Mid-cycle recovery | No lost or duplicate-loaded tokens |
| Scheduler starvation | Multiple enabled actors | Eligible actors are not starved indefinitely |

### 14.1. Invariants to Assert

- No marking has a negative token count.
- No buffer exceeds capacity.
- An actor fires only when every input has enough tokens.
- Every firing consumes and produces exact declared rates.
- A complete schedule executes the exact repetition vector.
- A closed graph returns to its initial marking after one cycle if the schedule is designed to be periodic.
- Actor state and initial token values satisfy schema/invariants.
- When no actor remains enabled, the system clearly distinguishes completion from deadlock.

## 15. Common Analysis Mistakes

**Seeing a repetition vector and concluding the graph can run.** The vector only balances aggregate rates; firing capability from the initial marking must be checked.

**Adding an arbitrary token to break deadlock.** Tokens carry values and data meaning; a wrong seed can corrupt business results.

**Checking only the final marking.** A schedule can hit the right final token count while getting stuck or exceeding capacity in the middle.

**Ignoring buffer capacity.** An actor with enough inputs may still fail to emit outputs because a channel is full.

**Equating deadlock with having no running actors.** A source may simply not have emitted data yet; the graph may be waiting for valid input.

**Using a greedy schedule and concluding no schedule exists.** A firing choice can strand the tested schedule attempt; try other choices or use search-based analysis.

**Not versioning initial state.** Restarting with a different seed/config can yield irreproducible state.

**Mixing checkpoint and cold-start tokens.** Reloading tokens already in a checkpoint can create duplicates and corrupted state.

**Ignoring data-dependent rate changes.** If an actor actually emits dynamic token counts, fixed SDF no longer models it accurately; a more suitable model is needed.

## 16. Comprehensive Practice Exercises

### Exercise 1 — Computing the Repetition Vector

A graph has three actors `P`, `Q`, `R`:

- `P` produces 4 tokens for `Q` per firing.
- `Q` consumes 2 tokens from `P` and produces 3 tokens for `R`.
- `R` consumes 2 tokens from `Q` and produces 1 token for `P`.

Formulate balance equations and find the minimal repetition vector.

**Guided Answer:**

\[
4q_P=2q_Q,\quad 3q_Q=2q_R,\quad q_R=q_P
\]

From the first equation \(q_Q=2q_P\); the second equation gives \(6q_P=2q_R\), so \(q_R=3q_P\). Combining with \(q_R=q_P\) produces a contradiction if \(q_P>0\). The graph is inconsistent under the given rates; no positive integer repetition vector exists. Re-check one of the production/consumption rates or the topology.

### Exercise 2 — Checking Initial Marking

Use the `A → B → C → A` graph from Section 5. With marking `(0,0,2)`, identify which actors are enabled and simulate until deadlock or completion.

**Guided Answer:** A can fire twice consecutively. After the second firing of A, the marking is `(4,0,0)`: B needs 3 so it can fire once, producing 3 tokens for C; C needs 2 so it can fire, producing 1 token for A. Continue simulating to see whether the full repetition vector can be completed. The exercise requires recording the marking after every step; do not infer the outcome from total tokens alone.

### Exercise 3 — Computing Capacity

With initial marking `(0,0,3)` and schedule `A,A,A,B,B,C,C,C`, find the maximum occupancy on each edge and recommend minimum capacities for this schedule.

**Guided Answer:** A→B reaches 6; B→C reaches 6; C→A does not exceed 3. Corresponding capacities are `(6,6,3)` for this exact chosen schedule.

### Exercise 4 — Distinguishing Deadlock from Waiting on a Source

A source actor has no inputs, yet emits tokens only when receiving events from an external system. At the moment of inspection, the source has emitted no data; downstream actors are all not yet enabled. Is this deadlock?

**Guided Answer:** Not enough information. If the source is modeled as an actor activated by external events that can arrive later, this is a waiting state. If the source has already closed or the model permits no new tokens to arrive while mandatory firings remain incomplete, it must be analyzed as deadlock / inability to complete per contract.

### Exercise 5 — Recovery from Checkpoint

A worker has consumed tokens and updated actor state without committing a checkpoint yet. On restart, the system loads an old snapshot and replays inputs. Describe how to avoid applying a firing twice.

**Guided Answer:** State and input positions must be checkpointed consistently; or replay must start from the offset matching the old snapshot while ensuring side effects are idempotent/transactional. One must never arbitrarily combine new state with an old offset or old state with a new offset.

## 17. Pre-Deployment Checklist for an SDF Graph

1. **Rates:** Do all actors have fixed production/consumption rates matching the contract?
2. **Consistency:** Do balance equations have a positive integer solution; is the repetition vector minimal?
3. **Initial marking:** Does every edge have the right initial token count and valid token values?
4. **Actor state:** Are seeds, internal state, schemas, and versions consistent with initial tokens?
5. **Schedule:** Does the candidate schedule cover the full repetition vector with every firing enabled?
6. **Deadlock:** Is there any intermediate marking where no actor is enabled while firings remain?
7. **Buffers:** Is every edge's capacity sufficient for peak occupancy under the chosen schedule?
8. **Periodicity:** Does a closed graph return to its initial marking after one cycle?
9. **Runtime:** Are workers, queues, devices, and channels ready before transitioning to RUNNING?
10. **Recovery:** Do cold start, checkpoints, replay, and initial tokens have a clear authoritative source?
11. **Observability:** Are markings, actor firing counts, block reasons, queue occupancies, and scheduler decisions logged?
12. **Model fit:** If rates vary by payload, is CSDF or dynamic dataflow needed instead of SDF?

The executability of an SDF graph is the result of **balanced rates, a valid initial marking, and a firing schedule capable of advancing through every step**. Deadlocks are typically detected by checking enablement at each marking; buffer overflows are detected by checking occupancy after each firing. When token values, actor states, and checkpoint/recovery procedures are also verified, we gain a reliable basis for deploying static schedules with predictable memory and reproducible startup behavior.
