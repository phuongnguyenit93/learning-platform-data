# Balance Conditions and the Limits of Checking Balance Alone

## 1. Token Balance Is a Foundational Condition, Not Proof That the System Can Run

In **Synchronous Dataflow (SDF)**, each actor has fixed numbers of tokens consumed and produced on each port in each activation (*firing*). Thanks to these rates, we can formulate a balance equation for each edge and find the **repetition vector**: how many times each actor must run in a processing cycle so that token counts on every edge return to their initial levels.

The balance condition is critical. If the total number of tokens produced differs from the total number of tokens consumed on an edge after a cycle, the queue on that edge will grow or shrink with every iteration. Over long runs, the system may accumulate data unboundedly or run out of data to keep operating.

However, a graph with a balanced solution **does not necessarily have a valid firing schedule**. The equations only count total tokens across the whole cycle; they do not tell which actor has enough inputs at each moment, whether there is a deadlock, whether buffers have enough room, or whether execution time meets deadlines.

This lesson moves from balance equations to checking a concrete schedule. We will distinguish:

- **Consistency (rate consistency):** there exists a positive integer repetition vector satisfying all balance equations.
- **Schedule feasibility:** there exists a firing order in which at every step the actor has enough input tokens and does not violate buffer limits.
- **Liveness (ability to keep making progress):** from the marking under consideration, a valid firing still exists; checking deadlock-freedom requires seeing whether the system can enter a marking with no valid firings left before completing the cycle.
- **Boundedness (buffer finiteness):** pending token quantities can be kept within chosen resource limits.
- **Performance/schedulability:** whether the schedule meets throughput, latency, and deadlines in the actual execution environment.

These are distinct questions. A balance check answers only the first one.

## 2. Mathematical Model of an SDF Edge

Consider a directed edge `e = (u, v)` from actor `u` to actor `v`:

- `p_e`: number of tokens `u` produces on edge `e` in each firing.
- `c_e`: number of tokens `v` takes from edge `e` in each firing.
- `d_e`: number of initial tokens available on the edge before the schedule begins (*initial tokens* or *delay*).
- `m_e(t)`: number of tokens currently on the edge at the point after `t` firings.

In classical SDF, `p_e` and `c_e` are non-negative integers declared in advance that do not vary with token values. For ordinary data edges, production/consumption rates are usually positive integers.

When actor `u` fires, the token count on the edge increases by `p_e`. When actor `v` fires, the token count decreases by `c_e`. If in a schedule actor `u` has run `n_u` times and actor `v` has run `n_v` times, the marking of the edge is:

\[
m_e = d_e + p_e n_u - c_e n_v.
\]

If a cycle has repetition vector `q`, we want every edge after the cycle to return to its exact initial token count:

\[
d_e + p_e q_u - c_e q_v = d_e.
\]

Canceling `d_e` on both sides yields the **balance equation**:

\[
\boxed{p_e q_u = c_e q_v.}
\]

This explains why initial tokens affect the ability to start running yet **do not change the long-term balance ratio**. They determine the initial marking, while balance equations determine total production and consumption in one cycle.

## 3. Repetition Vector and Topology Matrix

For each actor `i`, `q_i` is the number of times that actor fires in one graph iteration. A valid repetition vector must satisfy:

\[
q_i \in \mathbb{Z}_{>0}
\]

for every actor belonging to the graph that needs to execute. We write one equation for each edge:

\[
p_e q_{\operatorname{src}(e)}
-c_e q_{\operatorname{dst}(e)}=0.
\]

Combining the equations into a matrix system:

\[
\boxed{\Gamma q = 0}
\]

Where `\Gamma` is the **topology matrix**: each row corresponds to an edge; the source actor column carries coefficient `+p_e`, the destination actor column carries coefficient `-c_e`, and other columns are 0. `q` is the vector of firing counts.

### Example: A Three-Actor Pipeline

Suppose:

- Source `S` produces 2 tokens to Transform `T`.
- Transform `T` takes 3 tokens from S and produces 1 token to Sink `K`.
- Sink `K` takes 2 tokens from T.

```mermaid
flowchart LR
    S["Source<br/>produce 2"] -->|"consume 3"| T["Transform<br/>produce 1"]
    T -->|"consume 2"| K["Sink"]
```

Two equations:

\[
\begin{aligned}
2q_S &= 3q_T,\\
q_T &= 2q_K.
\end{aligned}
\]

From the second equation, `q_T=2q_K`. Substituting into the first equation:

\[
2q_S=6q_K
\quad\Rightarrow\quad
q_S=3q_K.
\]

The smallest positive integer solution is:

\[
\boxed{q=(q_S,q_T,q_K)=(3,2,1).}
\]

In one cycle, Source fires 3 times, Transform fires 2 times, and Sink fires 1 time. Total tokens on edge S→T are `3 × 2 = 6` produced and `2 × 3 = 6` consumed. On edge T→K, `2 × 1 = 2` tokens are produced and `1 × 2 = 2` tokens are removed.

The topology matrix of the example:

\[
\Gamma =
\begin{bmatrix}
2 & -3 & 0\\
0 & 1 & -2
\end{bmatrix},
\qquad
\Gamma
\begin{bmatrix}
3\\2\\1
\end{bmatrix}
=
\begin{bmatrix}
0\\0
\end{bmatrix}.
\]

### 3.1. Why Choose the Smallest Positive Integer Solution?

If `q=(3,2,1)` is a repetition vector, then `(6,4,2)` or `(9,6,3)` also balance. They simply describe two or three fundamental cycles combined. Usually we divide components by their greatest common divisor to get the smallest positive integer vector, keeping the periodic schedule compact and easy to check.

If the system of equations only has solutions with a component equal to zero or negative, that solution does not describe a cycle in which every actor fires a positive number of times. We need a **positive integer solution**.

### 3.2. Disconnected Graphs Can Have Multiple Repetition Vector Ratios

If a graph consists of multiple independent connected components, equations in one component do not constrain firing ratios in another component. Each component can be multiplied by its own factor; hence the global vector is not uniquely determined up to a single common multiplier. One can pick the minimal vector for each component and combine them, or additionally specify ratios between cycles if the application needs to synchronize them.

For a connected component with positive rates and consistent equations, firing ratios among actors are usually uniquely determined up to a common scalar factor. Choosing the minimal integer factor is a normalization step, not information about timing or rates per second.

## 4. Checking Consistency: Does a Positive Solution Exist?

An SDF graph is **rate-consistent** if the system `\Gamma q=0` has a positive integer solution for the actors that must participate in the cycle. If no positive solution exists, there is no repetition vector that returns every edge to its exact initial token count after a cycle of those actors.

### 4.1. Example of an Inconsistent System of Equations

Consider a two-actor loop:

```text
A -- produce 2 / consume 3 --> B
B -- produce 2 / consume 1 --> A
```

Balance equations:

\[
\begin{aligned}
2q_A &= 3q_B,\\
2q_B &= q_A.
\end{aligned}
\]

The second equation gives `q_A=2q_B`. Substituting into the first equation:

\[
2(2q_B)=3q_B
\quad\Rightarrow\quad
4q_B=3q_B
\quad\Rightarrow\quad
q_B=0.
\]

The only solution is the zero solution, with no positive solution. Therefore the graph is **inconsistent**. Adding initial tokens may help an actor start running, but it does not fix conflicting production/consumption ratios after each cycle.

### 4.2. Checking Around Cycles

In an actor cycle, the firing ratios deduced while traversing edges must return to the exact starting ratio. If multiplying the ratios `q_v/q_u = p_e/c_e` around a cycle gives a result different from 1, the system cannot have a positive solution.

In the example above:

\[
\frac{q_B}{q_A}=\frac{2}{3},
\qquad
\frac{q_A}{q_B}=\frac{2}{1}.
\]

The product of the two ratios is `4/3`, not 1. That is a sign of inconsistent rates.

For large graphs, solving the linear system or propagating ratios through the graph helps find contradictions. After finding a rational solution, one must clear denominators and normalize into a positive integer vector, and re-verify every equation using integers to avoid floating-point rounding errors.

## 5. Having a Repetition Vector Can Still Deadlock

Balance equations only count tokens **after the full cycle**. An execution schedule must also ensure actors have enough tokens **before each firing**.

Consider a two-actor loop:

```mermaid
flowchart LR
    A["Actor A<br/>consume 1, produce 1"] -->|"1 token/firing"| B["Actor B<br/>consume 1, produce 1"]
    B -->|"1 token/firing<br/>initial = 0"| A
```

On both edges, production rate and consumption rate equal 1. Thus:

\[
q_A=q_B
\quad\Rightarrow\quad
\boxed{q=(1,1)}
\]

is the smallest positive integer repetition vector.

But suppose **both edges initially have no tokens**:

- A needs one token from B to fire, but edge B→A is empty.
- B needs one token from A to fire, but edge A→B is empty.
- Neither actor is eligible to start.

The graph is balanced yet **deadlocked right from the initial marking**.

### 5.1. Initial Tokens Can Open a Path for the Cycle

If one initial token is placed on edge B→A, A can fire first:

1. A takes the initial token from B→A and produces one token on A→B.
2. B takes the token from A→B and produces a new token on B→A.
3. The marking returns to the state with one token on B→A; schedule `A, B` can repeat.

An initial token in a feedback loop is often called a **delay**. It can represent an initial state value or data from a previous cycle. The placement and count of delays affect both startability and graph latency.

**Conclusion:** balance equations do not prove a graph is live. To check for deadlock, one must examine the initial marking and a feasible firing sequence.

## 6. A Firing Schedule Must Satisfy Conditions at Every Prefix

For edge `e=(u,v)`, after a prefix of the schedule, if `n_u` and `n_v` are the numbers of times the two actors have fired, then:

\[
m_e=d_e+p_e n_u-c_e n_v.
\]

For destination actor `v` to fire next, we need:

\[
m_e \ge c_e
\]

on **every input edge** of that actor. If an actor has multiple input ports, all ports must have enough tokens at the same time.

A periodic schedule must satisfy two conditions:

1. **End-of-cycle condition:** firing counts equal the repetition vector, returning every edge to its initial marking.
2. **Step-by-step condition:** before each firing, all inputs have enough tokens; after the firing, buffer limits and runtime constraints are not violated.

### Schedule Example for Pipeline S→T→K

With `q=(3,2,1)`, a valid schedule when buffers are unbounded is:

```text
S -> S -> T -> S -> T -> K
```

Token table:

| Step | Actor just fired | FIFO S→T | FIFO T→K | Interpretation |
| ---: | --- | ---: | ---: | --- |
| 0 | Not yet run | 0 | 0 | Initial marking. |
| 1 | S | 2 | 0 | S produces 2 tokens. |
| 2 | S | 4 | 0 | S produces 2 more; T now has enough (3). |
| 3 | T | 1 | 1 | T takes 3, produces 1. |
| 4 | S | 3 | 1 | S produces 2 more. |
| 5 | T | 0 | 2 | T takes 3, produces 1 more. |
| 6 | K | 0 | 0 | K takes 2; cycle ends. |

Every actor runs the exact number of times in vector `(3,2,1)` and both FIFOs end with 0 tokens as at the start. This schedule proves **a valid firing order exists** for an empty marking and sufficiently large buffers.

Another order such as `T, S, S, ...` is invalid at the first step because T needs 3 tokens while FIFO S→T is empty. Having a repetition vector does not mean every permutation of it can run.

## 7. Buffer Capacity Is an Additional Constraint

Suppose edge `e` has maximum capacity `B_e` tokens. When an actor fires, we must consider token counts after consuming inputs and producing outputs. For an edge from actor `u` to actor `v`, the marking after a relevant firing is:

\[
m'_e=m_e+p_e-c_e
\]

if the same firing both consumes from and produces onto that very edge; for an actor unrelated to the edge, the token count remains unchanged. For a specific firing, we must check that the new marking is non-negative and does not exceed capacity.

In the S→T→K example:

- S produces 2 tokens per firing.
- T runs only when at least 3 tokens are available.
- The schedule must accumulate 4 tokens in FIFO S→T on the second firing of S.

If FIFO S→T only has capacity for 3 tokens, after the first firing it holds 2. T cannot run yet because it needs 3; S also cannot fire again because that would create 4 total, exceeding capacity. The system falls into **buffer-bounded deadlock**, even though both the repetition vector and a schedule with unbounded buffers exist.

With schedule `S S T S T K`, peak occupancies are:

- FIFO S→T: **4 tokens**.
- FIFO T→K: **2 tokens**.

Therefore, this schedule needs capacities of at least 4 and 2 respectively. If firing order or implementation changes, peak occupancy may differ; it must be calculated according to the actual chosen schedule.

### 7.1. How to Compute Peak Buffer from a Schedule

For each edge:

1. Initialize a counter to `d_e`.
2. Iterate through each firing in the schedule.
3. Before the actor runs, check that token counts on all its inputs are sufficient for consumption.
4. Update counters for incoming and outgoing edges.
5. Record the maximum value for each edge.
6. Verify every counter stays non-negative and within capacity; at the end of the cycle it must return to `d_e`.

The resulting maximum is the **peak occupancy of that schedule**. It is a capacity bound for the inspected schedule, not necessarily the optimal bound across all possible schedules.

### 7.2. Token Count Alone Does Not Give Byte Count

A buffer holding 4 tokens can be tiny if each token is an integer, or occupy many GiB if each token is a large frame. If token sizes vary, capacity measured in **token count** is not enough to commit to a memory bound in bytes. One must measure or cap payload sizes and add runtime overhead.

## 8. Java 17 Example: Verifying an SDF Schedule via Token Accounting

The following example simulates the pipeline:

```mermaid
flowchart LR
    S["S: produce 2"] -->|"T consumes 3"| T["T: produce 1"]
    T -->|"K consumes 2"| K["K"]
```

The program checks:

- The expected repetition vector is `(3,2,1)`.
- Schedule `SSTSTK` has enough tokens at every firing.
- Both FIFOs return to 0 after the cycle.
- Peak occupancy is computed and compared against capacity.

**Java 17+** code, saved as `SdfBalanceScheduleCheck.java`:

```java
public final class SdfBalanceScheduleCheck {
    private static final int CAPACITY_ST = 4;
    private static final int CAPACITY_TK = 2;

    public static void main(String[] args) {
        int st = 0; // FIFO Source -> Transform
        int tk = 0; // FIFO Transform -> Sink

        int countS = 0;
        int countT = 0;
        int countK = 0;
        int peakST = 0;
        int peakTK = 0;

        // A valid static schedule for q = (3, 2, 1).
        String schedule = "SSTSTK";

        for (char actor : schedule.toCharArray()) {
            switch (actor) {
                case 'S' -> {
                    if (st + 2 > CAPACITY_ST) {
                        throw new IllegalStateException(
                                "S->T buffer capacity exceeded");
                    }
                    st += 2;
                    countS++;
                }
                case 'T' -> {
                    if (st < 3) {
                        throw new IllegalStateException(
                                "Transform lacks input tokens");
                    }
                    if (tk + 1 > CAPACITY_TK) {
                        throw new IllegalStateException(
                                "T->K buffer capacity exceeded");
                    }
                    st -= 3;
                    tk += 1;
                    countT++;
                }
                case 'K' -> {
                    if (tk < 2) {
                        throw new IllegalStateException(
                                "Sink lacks input tokens");
                    }
                    tk -= 2;
                    countK++;
                }
                default -> throw new IllegalArgumentException(
                        "Unknown actor: " + actor);
            }

            peakST = Math.max(peakST, st);
            peakTK = Math.max(peakTK, tk);
            System.out.printf(
                    "%c: S->T=%d, T->K=%d%n", actor, st, tk);
        }

        if (countS != 3 || countT != 2 || countK != 1) {
            throw new IllegalStateException(
                    "Firing counts do not match repetition vector");
        }
        if (st != 0 || tk != 0) {
            throw new IllegalStateException(
                    "Cycle did not return to initial marking");
        }

        System.out.println("repetition=(3,2,1)");
        System.out.println("peak S->T=" + peakST);
        System.out.println("peak T->K=" + peakTK);
        System.out.println("schedule=FEASIBLE");
    }
}
```

Key output:

```text
repetition=(3,2,1)
peak S->T=4
peak T->K=2
schedule=FEASIBLE
```

If `CAPACITY_ST` is changed from 4 down to 3, the second firing of S will be blocked: T only has 2 tokens and is not yet eligible to run, while S cannot produce 2 more tokens because it exceeds capacity. This illustrates how **buffer capacity can render a schedule infeasible** even though the balance equations have not changed.

The example only simulates token counts and a single known schedule. It is not a general schedule solver, does not search all firing orders, and does not model token values, actor timings, or multiple threads.

## 9. Properties That Balance Equations Do Not Check

| Property | Can balance equations answer it? | Additional check |
| --- | --- | --- |
| Ratio of firing counts among actors | **Yes** | Solve `\Gamma q=0` and find positive integer solution. |
| Total production equals total consumption after cycle | **Yes** | Substitute repetition vector into each edge. |
| Which actor can fire first | **No** | Inspect initial marking and input sufficiency condition. |
| Whether deadlock occurs during scheduling | **No** | Find/verify firing sequence and marking at each step. |
| Whether bounded buffers have enough room | **No** | Simulate occupancy and check capacity. |
| Whether throughput/deadlines are met | **No** | Analyze execution times, resources, communication, and scheduler. |
| Whether token values are valid | **No** | Check actor logic, schemas, and data invariants. |
| Whether rerunning after failure causes duplicate side effects | **No** | Design retries, checkpoints, transactions, and idempotency. |
| Whether memory in bytes is bounded | **No** | Consider token sizes, buffer overhead, and intermediate data. |

### 9.1. Fixed Rates Do Not Mean Fixed Execution Times

An actor may always consume 3 tokens and produce 2 tokens yet have runtime depending on data, cache misses, I/O, or CPU contention. The repetition vector only tells how many times an actor fires in a cycle, not how many milliseconds a cycle lasts.

If deadlines are required, one must know or estimate each actor's execution time, data transfer cost, synchronization latency, and available resources. For hard real-time systems, one typically must consider worst-case execution time (WCET), jitter, priorities, and per-core scheduling.

### 9.2. SDF Does Not Automatically Verify Values and Business Invariants

Rates can balance while an actor still produces wrong data. For example, each time Transform takes 3 tokens and produces 1 token, the grouped inputs might belong to two different customers. Balance equations do not know whether tokens share the same key, proper ordering, or the same transaction session.

If logic requires keying, time windows, or business ordering, those conditions must be modeled with data structures/state and tested separately. **Quantity balance does not imply semantic compatibility of data.**

### 9.3. Data-Dependent Branches Can Break SDF Assumptions

If an actor sometimes emits 0 tokens and sometimes emits 5 tokens depending on input values, the production rate is no longer fixed per firing. Then the system is not classical SDF under the declared contract. One can use CSDF if rates change along a known phase cycle, or a dynamic dataflow model if rates genuinely depend on data.

Another approach is to keep token counts fixed by wrapping the "no result" state inside a token of type `Optional<T>`. This preserves token rates, though payload size, processing time, and the meaning of absence must still be managed.

## 10. Verification Workflow for an SDF Graph

### Step 1 — Identify Actors, Edges, and Rates

List every actor, input/output port, and number of tokens produced/consumed per **firing**. Do not infer rates from observed average throughput. Check whether any branch changes cardinality based on token values.

### Step 2 — Formulate Balance Equations

For each edge, write `p_e q_u = c_e q_v`. You can construct the topology matrix `\Gamma` and solve `\Gamma q=0`. Check whether a solution exists, is positive, and can be scaled to a positive integer vector.

### Step 3 — Normalize the Repetition Vector

Divide components by their greatest common divisor to get the minimal vector within each connected component. If the graph is disconnected, determine whether cycles across components need to be synchronized.

### Step 4 — Declare Initial Tokens

For each edge, record the initial token count and its meaning. For feedback cycles, check whether delays are sufficient to start the schedule and accurately represent initial state.

### Step 5 — Find a Feasible Firing Schedule

Select an actor only when all inputs have enough tokens. Fire along the schedule until each actor reaches its count in the repetition vector. If no actor can fire while the vector is incomplete, the current schedule is stuck; analyze the marking, initial tokens, and try another order.

### Step 6 — Check Capacity

Assign capacities to each FIFO, simulate occupancy at every step, and record peaks. If any step exceeds a limit, adjust the schedule or redesign buffers/graph; do not conclude a graph is deadlock-free from balance equations alone.

### Step 7 — Check Timing and Data Semantics

Measure or analyze execution times, communication, throughput, latency, token values, ordering, state, errors, and retries. Test under loads and edge-case data close to the deployment environment.

### Step 8 — Re-Verify When Configuration Changes

If rates, partition counts, buffer capacities, or initial tokens change, the repetition vector and schedule can change. Re-run the analysis instead of reusing old conclusions.

## 11. Common Misconceptions

| Misstatement | Why it is wrong | Correct understanding |
| --- | --- | --- |
| Having a repetition vector guarantees it can run. | No actor may have enough inputs at the initial marking. | One must still find a feasible schedule and check for deadlock. |
| Equal total tokens at start and end means every step is valid. | A prefix might consume tokens that do not exist yet. | Each firing must check inputs before running. |
| Adding initial tokens fixes any balance error. | Initial tokens do not change cycle production/consumption totals. | They affect marking and startability, not conflicting rates. |
| Larger buffers prove the system is correct. | Large buffers do not fix wrong semantics, inconsistent rates, or data bugs. | Capacity is a separate resource constraint. |
| One valid schedule proves every schedule is valid. | Different firing orders can need different peak buffers or get blocked. | Verify the exact schedule being deployed. |
| Fixed rates mean fixed latency. | Actor and data-transfer times still vary. | Analyze timing and resources separately. |
| Token balance proves joined values match properly. | Equations do not inspect keys, timestamps, or token contents. | Verify data invariants at the application level. |

## 12. Self-Assessment Exercises

**Exercise A — Find the Repetition Vector.** Actor A produces 4 tokens to B; B takes 6 tokens and produces 3 tokens to C; C takes 2 tokens. Find the smallest positive integer vector.

**Hint:** `4q_A=6q_B` and `3q_B=2q_C`. From that, `q_A:q_B:q_C=3:2:3`.

**Exercise B — Balance or Deadlock?** Two actors A and B each take 1 token from the previous actor and produce 1 token to the next actor in a loop. Both edges are initially empty. Does the system have a repetition vector? Can any actor fire?

**Hint:** It has `q=(1,1)`, but both actors lack inputs and thus deadlock. Placing one initial token on one edge allows starting the schedule `A,B`.

**Exercise C — Capacity.** Source produces 2 tokens per firing; Transform takes 3 tokens; the repetition vector requires Source to fire 3 times and Transform to fire 2 times. Buffer is initially empty. Is a capacity of 3 enough for a periodic schedule?

**Hint:** After the first firing of Source, the buffer has 2; Transform cannot run yet. The second firing of Source needs to add 2, making 4 total. Capacity 3 blocks Source, while Transform still lacks tokens. The schedule needs capacity at least 4 on this edge.

**Exercise D — Non-Fixed Rates.** Actor Filter receives 1 token and emits 0 or 1 token depending on a condition. Can fixed SDF equations be used as if Filter always emits 1 token?

**Hint:** Not if outputs are individual tokens only for kept items. One needs a dynamic dataflow model or to wrap result/absence in a single fixed-rate token with explicitly declared semantics.

**Exercise E — Deadlines.** All balance equations hold and the firing schedule is valid, yet an image-processing actor sometimes takes 80 ms instead of 10 ms. What else must be checked?

**Hint:** Throughput, latency, WCET if hard deadlines are required, scheduling, CPU/GPU contention, communication, and buffers when processing slows down.

## 13. Key Takeaways

**Balance equations prove compatibility of token quantities over a cycle**, and the repetition vector specifies how many times each actor must fire. It is the first step in analyzing SDF, but does not prove the system can start, has a valid schedule, is deadlock-free, or fits within chosen buffer capacities.

To evaluate an SDF graph thoroughly, check in sequence: **consistency → initial marking → firing schedule → buffer occupancy → timing and semantics**. Keep these conclusions separate: a graph can be balanced yet deadlocked; have a schedule with unbounded buffers yet fail to run under small capacity; or run cleanly in terms of tokens yet still miss deadlines or compute wrong business values.
