# Modeling One-to-One Constraints, Capacity Limits, and Forbidden Pairs

In **matching and assignment**, an algorithm is only right when the **constraint model is right**. The phrase "one person, one job" can mean *at most one* or *strictly one*; "capacity 3" can mean *perform up to 3 jobs* rather than *must perform all 3*; a person–job pair can be **allowed**, **forbidden**, or **absent from the candidate list**. Conflating these states makes it easy for a program to return a large count that breaks real-world rules.

This lesson belongs to the **Matching and Assignment** group of Computer Science Algorithms, moving from binary-variable specifications to bipartite graphs and flow networks. It focuses on three constraint types — **one-to-one**, **capacity limits**, and **forbidden pairs** — how to check feasibility when quotas must be filled, correctness proofs and min-cut certificates, distinguishing problems with costs or minimum quotas, plus a **Java 17+** Dinic program with an independent test suite.

## 1. Defining Workers, Tasks, and an "Assignment"

Suppose we have a set of workers/resources `W={W0,…,W(L−1)}` and a set of tasks/objects `T={T0,…,T(R−1)}`. These are **two separate sides of a bipartite graph**; ID 0 in W is not the same vertex as ID 0 in T.

An **assignment** selects a pair `(Wi,Tj)`. In the main model, **each distinct pair can be chosen at most once**. That does not necessarily mean a worker can do only one task: if W0 has capacity 2, both `(W0,T0)` and `(W0,T1)` can be chosen, though `(W0,T0)` cannot be chosen twice.

First answer clearly:

- **Counting unit:** person–task pair, shift, service slot, labor hour, or unit of goods? If multiple hours from the same pair are needed, binary variables may not suffice.
- **Resource limits:** at most how many assignments can person i take? At most how many people can task j accept?
- **Compatibility:** what skills/conditions qualify a pair?
- **Prohibitions:** which pairs are strictly banned even if skilled?
- **Objective:** maximize assignment count, fulfill all mandatory quotas, minimize cost, or maximize suitability score?

In this lesson, unless stated otherwise, the goal is to **maximize valid pairs** and capacities are **upper bounds**.

## 2. Decision Variables and Mathematical Constraints

Let:

`x[i][j]∈{0,1}`

with `x=1` when pair `Wi–Tj` is chosen; `x=0` otherwise.

Let:

- `a[i]≥0`: maximum tasks for worker i.
- `b[j]≥0`: maximum workers for task j.
- `compatible(i,j)`: pair appears in the candidate list.
- `forbidden(i,j)`: pair appears in the forbidden list.
- `allowed(i,j)=compatible(i,j) AND NOT forbidden(i,j)`.

Main constraints:

`Σ_j x[i][j] ≤ a[i]` for every worker i.

`Σ_i x[i][j] ≤ b[j]` for every task j.

`x[i][j] ≤ allowed(i,j)` for all i, j.

`x[i][j]∈{0,1}`.

Objective function:

`maximize F=Σ_i Σ_j x[i][j]`.

Just these three constraint groups accurately describe **bipartite assignment with per-vertex capacities and at-most-once per pair**. This is often called **bipartite b-matching**. When all `a[i]=b[j]=1`, we recover familiar **one-to-one matching**.

### How Do Upper Bounds and Exact Obligations Differ?

If a person is **allowed to take at most** two tasks, the condition is `Σ_j x[i][j]≤2`. Taking 0 or 1 task remains valid.

If **exactly** two tasks are mandatory, the condition must be `Σ_j x[i][j]=2`. If at least one yet at most two is required: `1≤Σ_j x[i][j]≤2`.

Similarly, "every task **must** have one worker" is `Σ_i x[i][j]=1`, not just `≤1`. Write down every equality/inequality clearly before choosing an algorithm.

**Dangerous mistake:** running a maximum-pair algorithm and assuming the result satisfies all "exact one" or minimum-quota requirements. The maximum result can still leave workers or tasks **short** if the data is infeasible.

## 3. One-to-One, One-Sided Saturation, and Perfect Matching

**One-to-one matching**: every worker and task has capacity at most 1. Each vertex belongs to at most one selected edge.

- Matching `k` pairs matches `2k` vertices.
- Maximum matching size is at most `min(L,R)`.
- **W-saturating matching**: every worker has exactly one task; pair count equals L.
- **T-saturating matching**: every task has exactly one worker; pair count equals R.
- **Perfect matching**: **every vertex on both sides** is matched; requires `L=R` and pair count equal to `L=R`.

For example, `L=3, R=5`, selecting 3 pairs with distinct workers and tasks: that is a W-saturating matching, yet **not a perfect matching** because two T vertices remain unmatched.

If `L=R=3` yet only 2 pairs match because two workers contend for one task, the answer 2 is a **maximum matching** by pair count, yet **not perfect**. "Optimal" does not mean "complete".

### Augmenting Paths Needed When Initial Choices Are Poor

Consider W0,W1,W2 and T0,T1,T2, all capacities 1, with edges:

~~~text
W0-T0, W0-T1
W1-T0
W2-T1, W2-T2
~~~

Greedy might pick W0–T0 and W2–T1 (2 pairs). Without revising existing pairs, W1 and T2 remain free with no direct edge between them.

An **alternating augmenting path** converts:

`{W0–T0,W2–T1}`

into:

`{W0–T1,W1–T0,W2–T2}`.

The answer has 3 pairs, a **perfect matching**. Thus having capacities and compatible edges does not mean a greedy "first-seen, first-taken" algorithm finds the maximum. A flow network with **backward residual arcs** provides a general way to perform re-pairing safely.

## 4. Three Capacity Layers Must Be Kept Separate

Given worker `Wi` with capacity `a[i]`, task `Tj` with capacity `b[j]`, and at-most-once usage per valid pair, there are three distinct limit types:

| Limit | Meaning | Arc in Flow Network |
| --- | --- | --- |
| `a[i]` | Worker i receives at most `a[i]` tasks total | source → Wi |
| `b[j]` | Task j receives at most `b[j]` workers total | Tj → sink |
| `1` on pair | `Wi–Tj` can be chosen at most once | Wi → Tj when allowed |

**Crucial counterexample:** one worker W0 of capacity 3, one task T0 of capacity 5, and only one pair `W0–T0`. The maximum count in the **binary-pair** model is **1**, not `min(3,5)=3`.

If the problem genuinely permits W0 to perform three **independent sessions** of the same task T0, either model three separate sessions or give the pair arc capacity 3 and output **quantity** assigned to the pair, instead of a binary variable `x∈{0,1}`. Those two models serve **two different problems**.

### Easy Upper Bound That Is Not Sufficient

Let `P` be the number of **distinct valid pairs**. Every valid solution satisfies:

`F ≤ min(Σ_i a[i], Σ_j b[j], P)`.

This bound can be very loose because capacities may sit on workers and tasks that are **incompatible with each other**. Do not simply take the minimum of the three numbers as the answer while ignoring the graph structure.

## 5. Forbidden Pairs Are Hard Constraints

A pair may be forbidden due to licensing, lacking qualifications, conflicts of interest, security policies, shift schedules, safety rules, or special regulations.

**Standard rule in this lesson:**

`effectiveAllowed(i,j)=candidate(i,j) AND NOT forbidden(i,j)`.

Only pairs with `effectiveAllowed=true` become assignment edges.

Given input:

~~~text
Candidate: W0-T0, W0-T1, W1-T0, W1-T1
Forbidden: W0-T0, W1-T1

Effective: W0-T1, W1-T0
~~~

A valid result can include the 2 pairs `W0–T1` and `W1–T0`. Neither `W0–T0` nor `W1–T1` may be picked, even though they appeared in candidates.

### Do Not Substitute a "Huge Penalty" for a Ban

If pair `Wi–Tj` is **strictly forbidden**, setting a large finite penalty **does not guarantee it will never be chosen**. When full coverage is required and no better option exists, a min-cost algorithm can still pick the forbidden pair to satisfy other constraints.

Therefore:

- **Hard ban:** `x[i][j]=0` or omit the edge from the network.
- **Soft preference:** the pair remains valid yet incurs a **cost/penalty**; use an appropriate cost/score optimization algorithm.

**Do not relax a hard constraint into a soft constraint just so the system always prints a solution.** On infeasible data, the right outcome is to **report infeasibility**.

### Normalization and Duplicate Rows

In Java, both candidate and blacklist inputs are normalized into Boolean matrices. Three rows describing `W0–T0` **do not** create three separate pairs. The blacklist has **precedence**: if a pair appears in both candidate and forbidden lists, it is excluded.

**Default-deny convention:** a pair absent from candidates is disallowed, even if not in the blacklist. If a real data source uses "allow-by-default minus blacklist", convert the input to the effective list per spec before solving.

## 6. Converting the Problem to a Flow Network

Build a four-layer directed network:

~~~text
            a[i]            1                 b[j]
source s ----------> Wi ----------> Tj ----------------> sink t

Create Wi -> Tj only if pair (Wi,Tj) is effectively allowed.
~~~

Details:

1. Create separate source s and sink t.
2. For each worker Wi, add arc `s→Wi` with capacity `a[i]`.
3. For each task Tj, add arc `Tj→t` with capacity `b[j]`.
4. For each `effectiveAllowed(i,j)`, add arc `Wi→Tj` with capacity **1**.
5. Find **maximum flow** `s→t`.
6. Select pair `Wi–Tj` if flow on that arc equals **1**.

### Why Is the Model Correct?

Suppose a valid plan selects k pairs. Send 1 unit along `s→Wi→Tj→t` for each pair. Total out of a worker never exceeds `a[i]`; total into a task never exceeds `b[j]`; each pair is used at most once. This builds a **feasible flow of value k**.

Conversely, all capacities are integers, so an **integer maximum flow** exists. On capacity-1 pair arcs, flow is 0 or 1. Selecting pair arcs with flow 1 produces F pairs, respects both sides' quotas, and includes no forbidden pairs since forbidden arcs do not exist.

Because both conversions preserve assignment count:

`maximumValidAssignments = maxFlow(s,t)`.

This correctness relies on **one unit of flow = one pair**, **capacity-1 pair arcs**, and all required constraints being represented. If timing, costs, or minimum quotas are added later, the model must be revisited.

### Backward Residual Arcs Are Not New Pairs

When pushing flow through `Wi→Tj`, the residual network gets a backward arc `Tj→Wi` allowing that assignment to be **canceled** to rearrange into a better plan. A backward residual arc represents only the right to **revise a prior choice**, never permission to assign a reversed pair or a forbidden pair.

Never strip backward residual arcs out of fear of "going backward"; doing so traps the algorithm at suboptimal greedy choices.

## 7. Two Examples with Limits and Forbidden Pairs

### Example A — Partition Capacities Other Than 1

~~~text
Workers:
W0 cap2, W1 cap1, W2 cap1

Tasks:
T0 cap1, T1 cap2, T2 cap1

Allowed pairs:
W0-T0, W0-T1
W1-T1, W1-T2
W2-T0, W2-T2
~~~

Valid plan:

`{W0–T0, W0–T1, W1–T1, W2–T2}`.

We have four pairs. W0 takes two tasks; T1 takes two workers; all pairs are distinct. Total worker capacity is 4 and total task capacity is 4, so the plan reaches the global upper bound: **optimal 4**.

### Example B — Total Capacity Sufficient, Pair Structure Lacking

~~~text
Workers: W0 cap2, W1 cap1, W2 cap1
Tasks:   T0 cap3, T1 cap1
Allowed pairs: W0-T0, W1-T0, W2-T0
~~~

Total capacity on both sides equals 4. However, there are only **three distinct effective pairs**, and T1 connects to nobody. All three pairs can end at T0 since T0 has capacity 3; no fourth assignment is possible. Hence **`F*=3`**, not 4.

Worker W0 still has one slot left and T1 still has one slot left, yet no edge connects them. **Surplus capacity does not manufacture compatibility.**

## 8. Checking "Must Assign All" and Quota Variants

### Upper Bounds Only

If `a[i]`, `b[j]` are **maximum** capacities, using fewer remains valid. In that case, `F*` is the largest number of pairs assignable.

### Everyone Must Receive Full `a[i]` Assignments

Let `A=Σ_i a[i]`. Because no worker can exceed `a[i]`, a solution with `F=A` automatically forces **every worker to hit exact quota `a[i]`**. Hence:

- If **max flow `F*=A`**, "everyone gets full quota" is feasible.
- If **`F*<A`**, it is **infeasible** given the candidates, blacklist, and task capacities.

For instance, one worker of cap 3 with only one cap-1 pair has `F*=1`, failing the demand for **exactly 3 assignments**, even though a valid assignment exists under upper bounds alone.

### Tasks Also Having Minimum Quotas

If each task Tj must receive at least `d[j]` workers, checking maximum pair count alone is insufficient. The algorithm may overload easy tasks and leave a minimum-constrained task short.

This reduces to **flow with lower bounds**: each arc has `ℓ≤flow≤u`, subtract `ℓ` as baseline flow, set residual capacity `u−ℓ`, balance vertex demands, and search for a **feasible circulation** via super-source/super-sink. For s→t problems, typically add arc t→s to check feasibility first and optimize further. **The Java program in section 12 supports only upper bounds** and never silently claims lower bounds are satisfied.

### If Exactly K Pairs Are Needed

When **only upper bounds exist** and no other mandatory constraints apply, a plan choosing exact K pairs exists if and only if **`F*≥K`**. Any K pairs can be kept from an `F*`-pair solution: dropping pairs only reduces load without violating upper bounds.

However, if groups/tasks require minimum coverage, you **cannot arbitrarily delete** pairs from a larger solution.

## 9. Generalized Hall's Condition and Cuts

### Hall in the One-to-One Case

When `a[i]=b[j]=1`, a worker-saturating matching exists iff for **every subset U of workers**:

`|N(U)| ≥ |U|`.

`N(U)` is the set of tasks having an effective pair with at least one worker in U, computed **after removing forbidden pairs**.

For instance, W0 and W1 are both compatible only with T0. Subset `U={W0,W1}` has only one neighbor `{T0}`, so **both cannot be assigned**, even though each individual has at least one option.

### Capacities >1 and Pair Cap 1: Naive Hall Is Insufficient

The naive inequality:

`Σ_{i∈U} a[i] ≤ Σ_{j∈N(U)} b[j]`

is only a necessary condition, not sufficient when one worker cannot pick the same task multiple times. With one worker of cap 3, one task of cap 5, and pair cap 1, `3≤5` holds, yet only one assignment exists.

Let `deg_U(j)` be the **number of distinct workers in U having an effective pair to task j**. The number of assignments group U can send into Tj cannot exceed:

`min(b[j],deg_U(j))`.

To exhaust all worker quotas `a[i]` in the **exact cap-1-per-pair model**, the **necessary and sufficient** condition is:

`∀U⊆W: Σ_{i∈U}a[i] ≤ Σ_j min(b[j],deg_U(j))`.

When `a[i]=b[j]=1`, this collapses to Hall's condition because each task contributes 1 iff it has at least one neighbor in U.

### Explaining Sufficiency via Min Cut

In the `s→W→T→t` network, consider a cut where worker set U and task set H lie on the source side. Its capacity is:

`cut(U,H)=Σ_{i∉U}a[i] + Σ_{j∉H}deg_U(j) + Σ_{j∈H}b[j]`.

The first term sums `s→worker` arcs on the sink side; the second sums cap-1 pair arcs from U to tasks on the sink side; the third sums `task→t` arcs of tasks on the source side.

For fixed U, choose each task j's side to pick the smaller contribution between `b[j]` and `deg_U(j)`. Thus:

`minCut = min_{U⊆W}[Σ_{i∉U}a[i]+Σ_j min(b[j],deg_U(j))]`.

By the **max-flow min-cut theorem**, exhausting all `A=Σa[i]` worker slots is feasible iff every cut has capacity at least A. Rearranging that inequality yields the exact generalized Hall condition.

**Scope:** this necessity/sufficiency characterizes bipartite networks with **vertex capacities**, **cap-1 effective pairs**, and **saturating all worker slots**. Do not apply it mechanically to group constraints, timing, costs, or arbitrary lower bounds.

### Min Cut as an Optimality Certificate

When Dinic terminates, let S be the vertices still reachable from source along **positive residual** arcs. Every original arc crossing from S to the complement is saturated; total cut capacity equals max flow. If `F*` falls short of mandatory slots, the min cut proves no algorithm can create more pairs **while respecting the constraints**.

## 10. Practical Data, Costs, and Cases Outside This Direct Max Flow

### Costs and Suitability

If valid pairs carry costs or scores:

- Maximize **pair count only**: the problem here.
- Maximize pair count **first**, then pick the best-scoring plan among them: requires secondary optimization among `F*`-pair solutions, typically via **min-cost max-flow** with suitable costs.
- Minimum-cost full assignment when all capacities are 1: **assignment/Hungarian** can be used, excluding forbidden pairs appropriately.
- Maximize **total score** regardless of pair count: not guaranteed to match maximum pair count.

Max flow **does not automatically pick the best-fitting person** when multiple solutions share the same pair count. For reproducible results, the code iterates IDs in ascending order; that is an execution convention, **not a fairness or cost criterion**.

### Multi-Variable Interacting Constraints

Conditions like "W0 and W1 cannot both take T0", "pick at least one person per department", "W0 cannot take overlapping shifts", or "if T2 is assigned then T1 must be assigned" can couple **multiple pairs simultaneously**. Some group quota structures translate into intermediate layer arcs, yet not every rule reduces to standard max flow. **ILP/CP-SAT** or a specialized timing/conflict model may be needed.

### Multiple Units on the Same Pair

If W0 truly can perform multiple sessions of T0, change the **decision unit**. Either split T0 into separate session IDs, or raise `Wi→Tj` capacity above 1 and output assigned quantities. Do not enter three duplicate lines for a pair and silently treat them as three sessions if the input contract specifies **binary pairs**.

### Data Scalability

An `L×R` Boolean matrix is easy to read, deduplicates automatically, and filters bans, yet uses **O(LR) memory**. When both sets are huge with very few allowed pairs, use **sparse edge lists and a `HashSet` keyed on `(i,j)`** to deduplicate/filter bans. The flow network keeps the exact same meaning.

## 11. Dinic: Computing Max Flow and Revising Old Assignments

**Dinic** is a max-flow algorithm operating on the **residual network**:

1. BFS from source along arcs with `residual>0` to assign **levels** to vertices.
2. DFS along arcs satisfying `level[v]=level[u]+1` to push flow in the level graph.
3. After each push `Δ`, update forward and backward residual capacities.
4. Keep pushing until no blocking flow remains in the current level graph; rebuild levels.
5. Stop when BFS can no longer reach the sink.

For an original arc `u→v` of capacity c carrying flow f, forward residual is `c−f` and backward residual is `f`. If an augmenting path uses a **backward arc**, it **cancels** part of an earlier pair/flow to rearrange slots.

**Matching perspective:** initially W0 takes T0. Later W1 needs T0, while W0 can also do T1. A residual path `s→W1→T0→W0→T1→t` uses backward residual arc `T0→W0`, moving W0 to T1 and giving T0 to W1. No forbidden pair is added.

General Dinic complexity is **O(N²M)** with N vertices and M original arcs; the residual graph uses **O(N+M)** space. For the assignment network, `N=L+R+2` and `M=L+R+P`, where P is the number of effective pairs.

When all capacities equal 1, **Hopcroft–Karp** is specialized for bipartite maximum matching with time bound **O(P√(L+R))**. This program uses Dinic because it clearly demonstrates **capacities other than 1** on both sides.

## 12. Standalone Java 17+: Workers, Tasks, Capacities, and Blacklist

The complete program uses a four-layer network, tracking forward/backward residual arcs separately, returning maximum assignments, chosen pairs, and minimum cut capacity. It also validates each pair, resource saturation, and cross-checks against an independent brute-force solver on small models.

Conventions:

- `candidatePairs` is a **whitelist**; `forbiddenPairs` is a overriding blacklist.
- Duplicate input pairs do not add extra capacity.
- Each allowed pair has capacity **1**.
- Worker/task capacities are **non-negative `long`** integers.
- `workerSlotsFilled` only reports whether total assignments equal **total worker capacity**. It is **not** a rule every problem must satisfy.
- `pairs` are printed sorted by ascending worker ID then task ID; this is solely display order.

**Save as `AssignmentConstraintsDemo.java`:**

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.Random;

public class AssignmentConstraintsDemo {
    record Pair(int worker, int task) {
        @Override
        public String toString() {
            return "W" + worker + "-T" + task;
        }
    }

    static final class Model {
        final long[] workers;
        final long[] tasks;
        final boolean[][] candidate;
        final boolean[][] forbidden;
        final boolean[][] allowed;

        Model(long[] workerCapacity, long[] taskCapacity,
              int[][] candidatePairs, int[][] forbiddenPairs) {
            Objects.requireNonNull(workerCapacity, "workers");
            Objects.requireNonNull(taskCapacity, "tasks");
            Objects.requireNonNull(candidatePairs, "candidates");
            Objects.requireNonNull(forbiddenPairs, "forbidden");
            workers = workerCapacity.clone();
            tasks = taskCapacity.clone();

            for (long x : workers) {
                if (x < 0)
                    throw new IllegalArgumentException(
                            "Negative worker capacity");
            }
            for (long x : tasks) {
                if (x < 0)
                    throw new IllegalArgumentException(
                            "Negative task capacity");
            }

            candidate = new boolean[workers.length][tasks.length];
            forbidden = new boolean[workers.length][tasks.length];
            allowed = new boolean[workers.length][tasks.length];

            for (int[] row : candidatePairs) {
                checkPair(row);
                candidate[row[0]][row[1]] = true;
            }
            for (int[] row : forbiddenPairs) {
                checkPair(row);
                forbidden[row[0]][row[1]] = true;
            }
            for (int i = 0; i < workers.length; i++)
                for (int j = 0; j < tasks.length; j++)
                    allowed[i][j] =
                            candidate[i][j] && !forbidden[i][j];
        }

        private void checkPair(int[] row) {
            if (row == null || row.length != 2 ||
                    row[0] < 0 || row[0] >= workers.length ||
                    row[1] < 0 || row[1] >= tasks.length) {
                throw new IllegalArgumentException("Invalid pair ID");
            }
        }

        int eligibleCount() {
            int result = 0;
            for (boolean[] row : allowed)
                for (boolean x : row)
                    if (x) result++;
            return result;
        }

        int blockedCandidateCount() {
            int result = 0;
            for (int i = 0; i < workers.length; i++)
                for (int j = 0; j < tasks.length; j++)
                    if (candidate[i][j] && forbidden[i][j])
                        result++;
            return result;
        }

        long workerSlots() {
            long sum = 0;
            for (long x : workers) sum = Math.addExact(sum, x);
            return sum;
        }
    }

    static final class Arc {
        final int from, to;
        long residual;
        Arc reverse;

        Arc(int from, int to, long residual) {
            this.from = from;
            this.to = to;
            this.residual = residual;
        }
    }

    record Original(int from, int to, long capacity, Arc forward) {}

    static final class Dinic {
        final int n;
        final List<List<Arc>> graph = new ArrayList<>();
        final List<Original> originals = new ArrayList<>();
        final int[] level, next;

        Dinic(int n) {
            this.n = n;
            level = new int[n];
            next = new int[n];
            for (int v = 0; v < n; v++)
                graph.add(new ArrayList<>());
        }

        Arc addArc(int u, int v, long capacity) {
            if (u < 0 || u >= n || v < 0 || v >= n ||
                    capacity < 0) {
                throw new IllegalArgumentException("Invalid flow arc");
            }
            Arc forward = new Arc(u, v, capacity);
            Arc backward = new Arc(v, u, 0L);
            forward.reverse = backward;
            backward.reverse = forward;
            graph.get(u).add(forward);
            graph.get(v).add(backward);
            originals.add(new Original(u, v, capacity, forward));
            return forward;
        }

        boolean buildLevels(int source, int sink) {
            Arrays.fill(level, -1);
            ArrayDeque<Integer> queue = new ArrayDeque<>();
            level[source] = 0;
            queue.addLast(source);

            while (!queue.isEmpty()) {
                int u = queue.removeFirst();
                for (Arc e : graph.get(u)) {
                    if (e.residual > 0 && level[e.to] == -1) {
                        level[e.to] = level[u] + 1;
                        queue.addLast(e.to);
                    }
                }
            }
            return level[sink] != -1;
        }

        long send(int u, int sink, long pushed) {
            if (u == sink) return pushed;
            for (; next[u] < graph.get(u).size(); next[u]++) {
                Arc e = graph.get(u).get(next[u]);
                if (e.residual <= 0 ||
                        level[e.to] != level[u] + 1)
                    continue;

                long delta = send(
                        e.to, sink, Math.min(pushed, e.residual));
                if (delta > 0) {
                    e.residual -= delta;
                    e.reverse.residual = Math.addExact(
                            e.reverse.residual, delta);
                    return delta;
                }
            }
            return 0L;
        }

        long maxFlow(int source, int sink) {
            long total = 0;
            while (buildLevels(source, sink)) {
                Arrays.fill(next, 0);
                long delta;
                while ((delta = send(
                        source, sink, Long.MAX_VALUE)) > 0)
                    total = Math.addExact(total, delta);
            }
            return total;
        }

        boolean[] reachable(int source) {
            boolean[] seen = new boolean[n];
            ArrayDeque<Integer> queue = new ArrayDeque<>();
            seen[source] = true;
            queue.addLast(source);
            while (!queue.isEmpty()) {
                int u = queue.removeFirst();
                for (Arc e : graph.get(u)) {
                    if (e.residual > 0 && !seen[e.to]) {
                        seen[e.to] = true;
                        queue.addLast(e.to);
                    }
                }
            }
            return seen;
        }

        long cutCapacity(boolean[] sourceSide) {
            long total = 0;
            for (Original e : originals)
                if (sourceSide[e.from()] && !sourceSide[e.to()])
                    total = Math.addExact(total, e.capacity());
            return total;
        }

        void verify(int source, int sink, long totalFlow) {
            long[] netOut = new long[n];
            for (Original e : originals) {
                long used = Math.subtractExact(
                        e.capacity(), e.forward().residual);
                if (used < 0 || used > e.capacity() ||
                        e.forward().reverse.residual != used)
                    throw new AssertionError("Bad residual capacity");

                netOut[e.from()] = Math.addExact(
                        netOut[e.from()], used);
                netOut[e.to()] = Math.subtractExact(
                        netOut[e.to()], used);
            }

            for (int v = 0; v < n; v++) {
                long expected = v == source ? totalFlow
                        : v == sink ? -totalFlow : 0L;
                if (netOut[v] != expected)
                    throw new AssertionError("Flow conservation");
            }

            boolean[] side = reachable(source);
            if (side[sink] || cutCapacity(side) != totalFlow)
                throw new AssertionError("Bad min-cut certificate");
        }
    }

    record Result(long assigned, long cutCapacity,
                  List<Pair> pairs, int eligible, int blocked,
                  boolean workerSlotsFilled) {}

    static Result solve(Model model) {
        int left = model.workers.length;
        int right = model.tasks.length;
        int source = left + right;
        int sink = source + 1;
        Dinic net = new Dinic(left + right + 2);

        // Source -> workers.
        for (int i = 0; i < left; i++)
            net.addArc(source, i, model.workers[i]);

        // Tasks -> sink.
        for (int j = 0; j < right; j++)
            net.addArc(left + j, sink, model.tasks[j]);

        // Workers -> tasks: cap 1, only when effectively allowed.
        Arc[][] pairArc = new Arc[left][right];
        for (int i = 0; i < left; i++)
            for (int j = 0; j < right; j++)
                if (model.allowed[i][j])
                    pairArc[i][j] = net.addArc(i, left + j, 1L);

        long value = net.maxFlow(source, sink);
        net.verify(source, sink, value);
        long cut = net.cutCapacity(net.reachable(source));

        List<Pair> selected = new ArrayList<>();
        for (int i = 0; i < left; i++) {
            for (int j = 0; j < right; j++) {
                Arc e = pairArc[i][j];
                if (e == null) continue;
                long used = 1L - e.residual;
                if (used != 0 && used != 1)
                    throw new AssertionError("Nonbinary pair flow");
                if (used == 1) selected.add(new Pair(i, j));
            }
        }

        Result result = new Result(value, cut,
                List.copyOf(selected), model.eligibleCount(),
                model.blockedCandidateCount(),
                value == model.workerSlots());
        verifyAssignment(model, result);
        return result;
    }

    static void verifyAssignment(Model model, Result result) {
        int left = model.workers.length;
        int right = model.tasks.length;
        long[] usedW = new long[left];
        long[] usedT = new long[right];
        boolean[][] seen = new boolean[left][right];

        for (Pair p : result.pairs()) {
            int u = p.worker(), v = p.task();
            if (u < 0 || u >= left || v < 0 || v >= right ||
                    !model.allowed[u][v] || seen[u][v])
                throw new AssertionError("Forbidden/duplicate pair");
            seen[u][v] = true;
            usedW[u]++;
            usedT[v]++;
        }

        for (int u = 0; u < left; u++)
            if (usedW[u] > model.workers[u])
                throw new AssertionError("Worker over capacity");
        for (int v = 0; v < right; v++)
            if (usedT[v] > model.tasks[v])
                throw new AssertionError("Task over capacity");

        if (result.pairs().size() != result.assigned() ||
                result.assigned() != result.cutCapacity() ||
                result.eligible() != model.eligibleCount() ||
                result.blocked() != model.blockedCandidateCount() ||
                result.workerSlotsFilled() !=
                        (result.assigned() == model.workerSlots()))
            throw new AssertionError("Invalid assignment result");
    }

    // Independent oracle: try choosing/skipping each pair.
    // Only for at most 4 workers and 4 tasks.
    private static int bruteChoose(
            List<Pair> options, int index, int[] usedW,
            int[] usedT, Model model) {
        if (index == options.size()) return 0;
        int best = bruteChoose(options, index + 1,
                usedW, usedT, model);
        Pair p = options.get(index);
        int u = p.worker(), v = p.task();
        if (usedW[u] < model.workers[u] &&
                usedT[v] < model.tasks[v]) {
            usedW[u]++;
            usedT[v]++;
            best = Math.max(best, 1 + bruteChoose(
                    options, index + 1, usedW, usedT, model));
            usedW[u]--;
            usedT[v]--;
        }
        return best;
    }

    static int bruteMaximum(Model model) {
        if (model.workers.length > 4 ||
                model.tasks.length > 4)
            throw new IllegalArgumentException(
                    "Brute oracle only for small models");

        List<Pair> options = new ArrayList<>();
        for (int i = 0; i < model.workers.length; i++)
            for (int j = 0; j < model.tasks.length; j++)
                if (model.allowed[i][j])
                    options.add(new Pair(i, j));

        return bruteChoose(options, 0,
                new int[model.workers.length],
                new int[model.tasks.length], model);
    }

    static void show(String name, Model model) {
        Result r = solve(model);
        if (r.assigned() != bruteMaximum(model))
            throw new AssertionError("Wrong optimum in " + name);

        System.out.println(name
                + " assigned=" + r.assigned()
                + " cut=" + r.cutCapacity()
                + " eligible=" + r.eligible()
                + " blocked=" + r.blocked()
                + " pairs=" + r.pairs()
                + " workerSlotsFilled=" + r.workerSlotsFilled());
    }

    static void crossCheck() {
        Random random = new Random(2026L);

        for (int test = 0; test < 300; test++) {
            int left = random.nextInt(5);
            int right = random.nextInt(5);
            long[] workerCap = new long[left];
            long[] taskCap = new long[right];

            for (int i = 0; i < left; i++)
                workerCap[i] = random.nextInt(4);
            for (int j = 0; j < right; j++)
                taskCap[j] = random.nextInt(4);

            int candidateCount = left == 0 || right == 0 ? 0 :
                    random.nextInt(2 * left * right + 1);
            int forbiddenCount = left == 0 || right == 0 ? 0 :
                    random.nextInt(left * right + 1);
            int[][] candidates = new int[candidateCount][2];
            int[][] forbidden = new int[forbiddenCount][2];

            for (int i = 0; i < candidateCount; i++) {
                candidates[i][0] = random.nextInt(left);
                candidates[i][1] = random.nextInt(right);
            }
            for (int i = 0; i < forbiddenCount; i++) {
                forbidden[i][0] = random.nextInt(left);
                forbidden[i][1] = random.nextInt(right);
            }

            Model model = new Model(
                    workerCap, taskCap, candidates, forbidden);
            Result actual = solve(model);
            int expected = bruteMaximum(model);

            if (actual.assigned() != expected)
                throw new AssertionError(
                        "Random mismatch at test " + test);
        }
        System.out.println("crossCheck=PASS (300 models)");
    }

    public static void main(String[] args) {
        show("oneToOne", new Model(
                new long[]{1,1,1}, new long[]{1,1,1},
                new int[][]{{0,0},{0,1},{1,0},{2,1},{2,2}},
                new int[0][2]));

        show("capacitated", new Model(
                new long[]{2,1,1}, new long[]{1,2,1},
                new int[][]{
                    {0,0},{0,1},{1,1},{1,2},{2,0},{2,2}
                }, new int[0][2]));

        show("forbidden", new Model(
                new long[]{1,1}, new long[]{1,1},
                new int[][]{
                    {0,0},{0,1},{1,0},{1,1}
                }, new int[][]{{0,0},{1,1}}));

        show("pairOnce", new Model(
                new long[]{3}, new long[]{5},
                new int[][]{{0,0},{0,0},{0,0}},
                new int[0][2]));

        show("bottleneck", new Model(
                new long[]{2,1,1}, new long[]{3,1},
                new int[][]{{0,0},{1,0},{2,0}},
                new int[0][2]));

        show("noCompatible", new Model(
                new long[]{1,1}, new long[]{1,1},
                new int[0][2], new int[0][2]));

        show("zeroCapacity", new Model(
                new long[]{0,2}, new long[]{1,1},
                new int[][]{{0,0},{1,0},{1,1}},
                new int[0][2]));

        show("isolated", new Model(
                new long[]{1,1,1}, new long[]{1,1,1},
                new int[][]{{0,0},{2,1}},
                new int[0][2]));

        show("forbiddenOnly", new Model(
                new long[]{1}, new long[]{1},
                new int[][]{{0,0}}, new int[][]{{0,0}}));

        show("empty", new Model(
                new long[0], new long[0],
                new int[0][2], new int[0][2]));

        show("bigCap", new Model(
                new long[]{5_000_000_000L},
                new long[]{5_000_000_000L},
                new int[][]{{0,0}}, new int[0][2]));

        try {
            new Model(new long[]{1}, new long[]{1},
                    new int[][]{{0,1}}, new int[0][2]);
            throw new AssertionError("Expected invalid pair");
        } catch (IllegalArgumentException expected) {
            System.out.println("invalidPair=rejected");
        }

        try {
            new Model(new long[]{-1}, new long[]{1},
                    new int[0][2], new int[0][2]);
            throw new AssertionError("Expected negative capacity");
        } catch (IllegalArgumentException expected) {
            System.out.println("negativeCapacity=rejected");
        }

        crossCheck();
    }
}
~~~

**Compile and run:**

~~~bash
javac AssignmentConstraintsDemo.java
java AssignmentConstraintsDemo
~~~

**Deterministic output:**

~~~text
oneToOne assigned=3 cut=3 eligible=5 blocked=0 pairs=[W0-T1, W1-T0, W2-T2] workerSlotsFilled=true
capacitated assigned=4 cut=4 eligible=6 blocked=0 pairs=[W0-T0, W0-T1, W1-T1, W2-T2] workerSlotsFilled=true
forbidden assigned=2 cut=2 eligible=2 blocked=2 pairs=[W0-T1, W1-T0] workerSlotsFilled=true
pairOnce assigned=1 cut=1 eligible=1 blocked=0 pairs=[W0-T0] workerSlotsFilled=false
bottleneck assigned=3 cut=3 eligible=3 blocked=0 pairs=[W0-T0, W1-T0, W2-T0] workerSlotsFilled=false
noCompatible assigned=0 cut=0 eligible=0 blocked=0 pairs=[] workerSlotsFilled=false
zeroCapacity assigned=2 cut=2 eligible=3 blocked=0 pairs=[W1-T0, W1-T1] workerSlotsFilled=true
isolated assigned=2 cut=2 eligible=2 blocked=0 pairs=[W0-T0, W2-T1] workerSlotsFilled=false
forbiddenOnly assigned=0 cut=0 eligible=0 blocked=1 pairs=[] workerSlotsFilled=false
empty assigned=0 cut=0 eligible=0 blocked=0 pairs=[] workerSlotsFilled=true
bigCap assigned=1 cut=1 eligible=1 blocked=0 pairs=[W0-T0] workerSlotsFilled=false
invalidPair=rejected
negativeCapacity=rejected
crossCheck=PASS (300 models)
~~~

### Reading the Output

- `assigned` is the number of **distinct** chosen pairs, equal to max flow value.
- `cut` is the min-cut capacity built from the residual network; `assigned=cut` certifies optimality when flow and pairs are valid.
- `eligible` counts distinct effective pairs; duplicate candidate lines do not increase this count.
- `blocked` counts **distinct pairs present in both candidate and blacklist**. Blacklist entries with no matching candidate do not increment `blocked`.
- `pairs` are printed sorted by ascending worker ID then task ID; this does not mean the algorithm optimizes lexicographic order.
- `workerSlotsFilled` is `assigned == Σ a[i]`. **`true` does not mean every task was assigned**, especially if task quotas exceed worker demand or the model is empty.

### Notable Examples

**`oneToOne`:** 3 workers, 3 tasks; finds 3 pairs even though a greedy choice finds only 2. This is a perfect matching.

**`capacitated`:** W0 takes two tasks, T1 takes two workers; four pairs hit total worker and task capacity without repeating any pair.

**`forbidden`:** initial candidates had all four pairs, yet two forbidden pairs were excluded, leaving `W0–T1` and `W1–T0`. Checking only `count=2` without inspecting chosen pairs is insufficient for validity.

**`pairOnce`:** the same candidate appears three times, yet the pair still has capacity 1. Even with side capacities 3 and 5, optimum is only 1.

**`bottleneck`:** total capacity on both sides is 4, yet only 3 distinct effective pairs exist; the algorithm reports 3 and never "invents" incompatible pairs.

**`zeroCapacity`:** W0 has capacity 0 even though `W0–T0` appears in skill candidates; zero flow crosses W0. W1 of cap 2 takes T0 and T1.

**`forbiddenOnly`:** one candidate removed by blacklist; no effective worker→task edge exists, answer 0.

**`empty`:** no workers, no tasks; empty result. `workerSlotsFilled=true` merely because `0=0`.

**`bigCap`:** capacity of 5 billion does not create multiple assignments on the same `Wi–Tj` pair; answer stays 1. Using `long` prevents input capacity overflow.

**`invalidPair`/`negativeCapacity`:** out-of-range task IDs and negative capacities are rejected.

## 13. Independent Verification and Validity

An optimal number **is not enough** if the selected pair list breaks rules. The program simultaneously verifies:

1. Every selected pair exists in `allowed` and was not selected before.
2. Assignment count of worker i `≤a[i]`; worker count of task j `≤b[j]`.
3. Selected pair count equals flow value.
4. Every original arc satisfies `0≤flow≤capacity` and backward residual reflects used flow.
5. Flow conservation holds at all intermediate vertices.
6. From the final residual network, a cut of capacity **exact max flow** is built.

Additionally, `bruteMaximum` decides **select or skip** for each effective pair, testing combinations within capacity limits. It **does not call Dinic**, providing an independent cross-check on small models.

The program generates **300 random models** using a fixed seed, each with 0..4 workers, 0..4 tasks, capacities 0..3, possibly duplicate candidates, and a blacklist that may overlap candidates. It compares Dinic against brute force and throws an error on mismatch.

With P pairs, brute force can take **O(2^P)** checks; use only for small unit tests. The Boolean matrix takes `O(LR)` space; Dinic's network takes `O(N+M)`, so total memory of the program is **`O(LR+N+M)`**, not just `O(N+M)`.

**Code boundary:** `solve` runs on a freshly constructed network; never reuse a mutated residual state for a different problem input. If lower bounds, scores, fairness, or overlapping shifts are needed, build an extended model.

## 14. Edge Cases and Counterexamples

| Input | Correct Handling |
| --- | --- |
| No workers or no tasks | No pairs; max flow 0. |
| One side has capacity 0 | No flow passes that side, despite compatible candidates. |
| Empty candidates | No worker→task arcs, answer 0. |
| All candidates forbidden | Zero effective edges after filtering, answer 0. |
| Duplicate candidate | Only one distinct pair with cap 1. |
| One worker cap 3, one task cap 5, one pair | At most 1 when pair cap=1. |
| Many workers contending for one cap-1 task | At most one pair into that task. |
| Cap-2 task with many compatible workers | Can accept two **distinct** workers. |
| Cap-2 worker with many compatible tasks | Can perform two **distinct** tasks. |
| Both have capacity, no edge between them | Cannot invent new pairs. |
| Pair both compatible and forbidden | Blacklist removes the edge. |
| Negative capacity or out-of-range ID | Report input error; do not auto-fix. |
| Huge capacities | Use wide integer type; pair cap remains independent. |
| Require full worker quotas when `F*<Σa` | Report infeasible. |
| Need exact K pairs with `F*≥K`, no minima | Keep any K pairs from an `F*` solution. |
| Model has costs and forbidden pairs | Remove forbidden pairs, then optimize cost on valid pairs. |

**Do not equate "one-to-one" with "each pair at most once" when vertex capacities >1.** W0 taking two distinct tasks satisfies per-pair uniqueness, yet is no longer one-to-one matching in the sense of one task per worker.

## 15. Common Pitfalls

1. Using `≤1` when the problem requires `=1` for every worker or task.
2. Using `=1` when only at most one is required, turning a feasible problem infeasible.
3. Letting a cap-3 worker take **the same pair** three times when pair cap is 1.
4. Assuming the answer equals `min(sum of worker caps, sum of task caps)`, ignoring compatibility structure.
5. Adding forbidden edges with a huge penalty instead of omitting them.
6. Not giving blacklist precedence when candidates overlap forbidden pairs.
7. Assuming pairs absent from the whitelist are valid by default.
8. Failing to deduplicate candidate records, falsely inflating pair counts.
9. Interpreting **backward residual** arcs as new assignments of forbidden pairs.
10. Omitting backward residual arcs, preventing revising prior choices.
11. Running simple greedy and claiming global optimality.
12. Failing to validate worker/task IDs, causing bad accesses or matching nonexistent objects.
13. Not rejecting negative capacities; negative is not a valid limit.
14. Confusing minimum quotas with maximum capacities.
15. Checking only total F when a specific task must get at least one worker.
16. Failing to verify chosen pairs are actually `allowed`.
17. Failing to verify **both sides'** capacities on the output.
18. Failing to check for duplicate pairs after extracting from flow.
19. Thinking max flow optimizes suitability scores or costs when no cost function exists.
20. Applying one-to-one Hall directly to `capacity>1` systems without adjusting for pair cap.
21. Using sum of neighbor capacities instead of `min(cap,deg_U)` and claiming sufficiency.
22. Treating all group/shift rules as independent vertex quotas.
23. Using `int` for capacities in the billions.
24. Claiming the entire program uses `O(N+M)` memory while allocating an `L×R` matrix.
25. Using `2^P` brute force as the main solver for large P.
26. Confusing `workerSlotsFilled` with "everyone gets at least one task".
27. Assuming multiple solutions of equal pair count share the same pair list, when multiple optima exist.
28. Failing to verify the flow/cut certificate to prove maximality.
29. Failing to report infeasibility when every worker must hit full quota.
30. Leaving unclear whether the assignment unit is a pair, session, or labor hour.
31. Letting duplicate candidate lines represent multiple slots without session IDs.
32. Failing to handle empty models, cap 0, or all-forbidden pairs.
33. Turning hard constraints into soft preferences without a policy decision.
34. Assuming raising one side's capacity always raises the answer even without valid edges.
35. Treating max pair count as covered tasks when a task can take multiple workers.

## 16. Exercises with Solutions

**Exercise 1.** How is "each worker receives at most one task" written? **Answer:** `Σ_j x[i][j]≤1` for all i.

**Exercise 2.** What if each worker must receive exactly one task? **Answer:** `Σ_j x[i][j]=1` for all i, and feasibility must be checked.

**Exercise 3.** Can two workers both take T1 when `b[1]=2`? **Answer:** yes, if they are **two distinct workers**, both pairs are allowed, and worker quotas also hold.

**Exercise 4.** Can cap-2 W0 take `W0–T1` twice? **Answer:** no when each pair has capacity 1; W0 can match with two **distinct tasks**.

**Exercise 5.** A candidate also appears in the blacklist. Can it be chosen? **Answer:** no; forbidden pairs are strictly excluded.

**Exercise 6.** Should a ban be replaced by a cost of 1 billion? **Answer:** not for hard bans; finite cost can still be chosen when no alternative exists.

**Exercise 7.** One worker cap 3, one task cap 5, one effective pair. What is `F*`? **Answer:** 1 when pair cap=1.

**Exercise 8.** Three workers with cap `[2,1,1]`, two tasks with cap `[3,1]`, only three distinct-worker pairs to T0. What is optimal? **Answer:** 3; T1 cannot be used without valid edges.

**Exercise 9.** What layers does the assignment network have? **Answer:** source s, workers W, tasks T, sink t.

**Exercise 10.** What capacity does arc `s→Wi` have? **Answer:** worker i's capacity `a[i]`.

**Exercise 11.** What capacity does arc `Wi→Tj` have in the binary model? **Answer:** 1, existing only when the pair is effectively allowed.

**Exercise 12.** What capacity does arc `Tj→t` have? **Answer:** task j's capacity `b[j]`.

**Exercise 13.** Why must flow on a cap-1 pair arc be binary? **Answer:** integrality of max flow with integer capacities and capacity 1 on pair arcs.

**Exercise 14.** Worker W and task T both have ID 0; are they the same vertex? **Answer:** no; they belong to disjoint vertex sets.

**Exercise 15.** What are backward residual arcs used for? **Answer:** undoing part of an old choice and swapping pairs along augmenting paths.

**Exercise 16.** If max flow equals min cut and the result is valid, what does that prove? **Answer:** no valid assignment can have more pairs.

**Exercise 17.** In an upper-bounds-only model needing exact K pairs, when does a solution exist? **Answer:** when `F*≥K`; excess pairs can be dropped from a maximum solution.

**Exercise 18.** All workers must fulfill `a[i]` assignments. What condition is checked after max flow? **Answer:** `F*=Σ_i a[i]`.

**Exercise 19.** A task has a minimum quota but zero effective pairs; can high max flow on other tasks fix it? **Answer:** no; that specific task's minimum requirement is infeasible.

**Exercise 20.** What does one-to-one Hall state? **Answer:** every worker subset U has at least `|U|` distinct tasks in `N(U)`.

**Exercise 21.** In a capacitated system with pair cap 1, at most how many assignments can task Tj accept from group U? **Answer:** `min(b[j],deg_U(j))`.

**Exercise 22.** Why is summing neighbor capacities insufficient when pair cap=1? **Answer:** one worker cannot send multiple units into one task over a single cap-1 pair.

**Exercise 23.** If pairs carry suitability scores, does basic Dinic automatically maximize total score? **Answer:** no; it maximizes **assignment count** and needs an additional cost/score optimization model.

**Exercise 24.** How should the model be modified if W0 can perform multiple sessions of one task? **Answer:** split sessions or raise pair capacity and track quantities, instead of keeping binary `x`.

**Exercise 25.** Why don't three duplicate candidate rows create three arcs? **Answer:** three rows describe **one distinct entity pair**, which must be normalized under a cap-1-per-pair contract.

**Exercise 26.** With an empty model on both sides, `F*=0` and what is `workerSlotsFilled`? **Answer:** `true` since `0=0`; do not infer real tasks were completed.

**Exercise 27.** A capacity-0 worker is still compatible with a task; why can they not take the task? **Answer:** the `source→worker` arc has capacity 0.

**Exercise 28.** How do max flow and min-cost max-flow differ? **Answer:** max flow maximizes flow volume; min-cost max-flow adds minimizing total cost among flows meeting required volume.

**Exercise 29.** Why must the blacklist be checked on every output pair instead of just checking `F`? **Answer:** a plan picking a forbidden pair could achieve **the same optimal count** while being invalid.

**Exercise 30.** Why use a brute-force oracle on small inputs? **Answer:** it tries selecting/skipping each pair by an independent principle, verifying Dinic's optimal value.

## 17. Problem-Solving and Result-Evaluation Checklist

1. **Identify the unit** of an assignment: pair, session, or continuous quantity.
2. **State every quota explicitly**: maximum, minimum, or exact.
3. **Distinguish one-to-one from capacity >1** on both sides.
4. **Filter candidates and forbidden pairs** per stated precedence; hard bans must remove edges.
5. **Deduplicate rows** if each pair can be used at most once.
6. **Validate non-negative capacities and in-bounds IDs**.
7. **Build the network:** `s→worker` cap `a`, `worker→task` cap 1 when allowed, `task→t` cap `b`.
8. **Enable backward residual arcs** to revise pairs and reach global optimum.
9. **Read the solution from pair arcs**, never counting source or backward residual arcs as assignments.
10. **Verify every selected pair is valid, non-duplicate, and not forbidden**.
11. **Verify no worker or task exceeds its capacity**.
12. **Compare pair count against max flow**, checking the `maxflow=mincut` certificate.
13. **If full quotas are required**, check feasibility explicitly instead of just printing max flow.
14. **If lower bounds or scores/costs exist**, select the proper extended problem model.
15. **Test empty input, cap 0, duplicate candidates, forbidden pairs, and compatibility bottlenecks**.
16. **Use brute force on small inputs** and evaluate complexity for large inputs.
17. **Account accurately for resources:** `L×R` matrix plus N-vertex M-arc network.
18. **Never silently relax forbidden pairs** just to inflate counts.

**Key takeaway:** a valid assignment must simultaneously satisfy **worker capacities**, **task capacities**, and **allowed pairs**. When each pair can be used at most once, worker→task edges must have **capacity 1**; forbidden pairs **must have no edge**. Max flow gives the **largest number of assignments**, min cut gives the **upper-bound certificate**, while **full-quota, cost, or fairness** requirements must be stated as explicit constraints or objectives.
