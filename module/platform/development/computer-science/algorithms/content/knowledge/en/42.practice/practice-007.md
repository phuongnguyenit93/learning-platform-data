# Modeling Assignment with Matching or Network Flow

## 1. From Assignment Problems to Graphs

An **assignment** problem asks to pair people, machines, shifts, projects, rooms, tasks, or resources so each entity receives valid options and usage limits are respected.

For example: given a set of workers and a set of jobs, not every worker can perform every job. We want to assign as many workers as possible, each worker to at most one job and each job to at most one worker. This is **bipartite matching**.

If each valid option is represented by an edge, the problem becomes finding a maximum-size set of edges sharing no endpoints. If each worker can take multiple tasks or each job needs multiple slots, we extend to **maximum flow** with capacities on edges.

When costs, profits, or priority scores exist per pair, the problem becomes **weighted assignment**: optimizing total cost/benefit, typically via the Hungarian algorithm or min-cost max-flow.

This lesson builds a reusable modeling workflow:

1. Identify the two object sets and the eligibility relation.
2. Distinguish maximum-cardinality assignment, full assignment, and cost-optimal assignment.
3. Encode constraints using edges and capacities.
4. Select matching, max-flow, min-cost flow, or another suitable algorithm.
5. Prove correctness via invariants and flow theorems.
6. Test with empty graphs, insufficient options, duplicate edges, capacities, and a brute-force oracle.

## 2. Bipartite Matching: Exact Definition

A bipartite graph is \(G=(L,R,E)\), where:

- L is the left vertex set, e.g., workers.
- R is the right vertex set, e.g., jobs.
- E is the set of edges connecting one vertex in L to one in R; edge (u,v) exists when u is eligible for v.

A **matching** is a set of edges such that no two edges share a vertex. Thus, under unit matching, no worker receives two jobs and no job is given to two workers.

Key terms:

- **Matching size:** number of edges in the matching.
- **Maximum matching:** a matching with the largest possible number of edges.
- **Perfect matching:** a matching covering every vertex on both sides; generally possible only when |L|=|R|.
- **Left-perfect matching:** a matching covering every vertex in L; possible when |L|≤|R|.
- **Unmatched vertex:** an unassigned worker or job.

Use precise terminology per requirements. With 5 workers and 8 jobs, assigning all workers is a left-perfect matching, not a perfect matching covering both sides.

### 2.1. Small Example

There are 4 workers W0..W3 and 4 jobs J0..J3:

```text
W0 can do: J0, J1
W1 can do: J0
W2 can do: J1, J2
W3 can do: J2, J3
```

A matching of 4 pairs:

```text
W0 -> J1
W1 -> J0
W2 -> J2
W3 -> J3
```

No worker or job appears twice. This is a matching of size 4, so every worker is assigned.

### 2.2. Why Can't We Greedily Pick the First Available Edge?

If we assign W0→J0 first, W1 only has J0 and is left unmatched. A greedy algorithm might conclude only 3 workers can be assigned, even though a size-4 matching exists above. We need the ability to **undo previous choices** to find an augmenting path.

This is the core difference between "sequentially picking any free edge" and a correct matching algorithm.

## 3. Process for Modeling an Assignment Problem

Before writing code, answer these questions:

**Who is being assigned?** This is set L. Elements may be people, machines, classes, orders, or shifts.

**What are the resources/tasks?** This is set R. Distinguish a job from a slot: if a job has 3 slots, you can create 3 slots or use capacity 3.

**When is a pair valid?** Add edge u→v only if every local constraint for that pair holds: skills, schedule, location, permissions, duration, individual budget.

**How many times can each side be used?** If at most once per side, unit matching. If a worker takes up to 4 jobs, source→worker has capacity 4. If a job needs 3 workers, job→sink has capacity 3, though you must check whether it requires exactly 3 or at most 3.

**What is the objective?** Maximize pair count, match everyone, minimize cost, maximize score, or satisfy a quota? These objectives are not equivalent.

**What are global constraints?** For example, "W0 and W1 cannot both take night shifts", "every team needs at least one lead", or "taking project A precludes taking B". Constraints coupling multiple decisions may not be expressible as simple bipartite matching.

**What output is required?** Just the count, the concrete pairs, infeasibility diagnosis, or minimum total cost plus optimal list?

A proper model must preserve problem semantics. Splitting a job into slots is valid only if the slots are truly interchangeable and introduce no artificial choices.

## 4. Solving Matching via Augmenting Paths

Suppose we have a current matching M. An **augmenting path** is a path starting at an unmatched vertex in L, ending at an unmatched vertex in R, and alternating:

- Edge not in the matching.
- Edge currently in the matching.
- Edge not in the matching.
- ... ending with an edge not in the matching.

Flipping every edge along this path (removing edges in M, adding edges not in M) keeps the matching valid while increasing its size by exactly 1.

Example:

```text
Before:
W0 -- J0       (matched)
W1 -- J0       (unmatched)
W0 -- J1       (unmatched)

Augmenting path:
W1 -> J0 -> W0 -> J1

After flipping:
W1 -- J0
W0 -- J1
```

Matching grows from 1 to 2. Edge W0–J0 is reassigned so W1 can take J0.

### 4.1. Augmenting-Path Theorem

**Berge's theorem:** a matching is maximum if and only if no augmenting path exists relative to it.

- If an augmenting path exists, flipping it increases matching size, so the current matching is not maximum.
- If the matching is not maximum, consider a maximum matching M*. In the symmetric difference of M and M*, connected components are alternating paths or cycles of edges from both matchings. Since M* has more edges, there must be an alternating path component with more edges from M* than from M; that is an augmenting path for M.

Hence, repeatedly finding and flipping augmenting paths until none remain determines a maximum matching.

### 4.2. Kuhn's DFS Algorithm

A basic approach iterates over each left vertex and searches for an augmenting path via DFS:

```text
tryMatch(u):
    if u already visited in this DFS round: return false
    mark u visited
    for each v adjacent to u:
        if v is unmatched
           or tryMatch(matchRight[v]) succeeds:
            matchRight[v] = u
            matchLeft[u] = v
            return true
    return false

answer = 0
for each u on the left:
    reset visitedLeft
    if tryMatch(u): answer++
```

Each successful DFS increases matching size by one. With adjacency lists, the standard implementation has worst-case bound O(|L|·|E|); it is easy to understand, suits small graphs, and is a solid first baseline.

**Do not reset `visited` per branch within the same DFS pass.** Doing so can revisit alternating cycles unnecessarily or prevent recursion from terminating quickly. `visited` must be shared across a single augmenting search pass.

## 5. Hopcroft–Karp for Large Matchings

When graphs are large and sparse, **Hopcroft–Karp** finds multiple shortest augmenting paths in a single phase:

1. BFS layers vertices by distance to the nearest free right vertex.
2. DFS searches only augmenting paths adhering to shortest-path layers.
3. Flips multiple **vertex-disjoint** augmenting paths in one phase.
4. Repeats until BFS finds no path.

Complexity is **O(E√V)** where V=|L|+|R| and E is edge count. This is typically much faster than Kuhn's O(|L|E) DFS on large matchings.

Implementation details requiring care:

- BFS must determine **shortest distance** to a free right vertex.
- DFS must strictly follow BFS layers and never take paths longer than the phase's shortest length.
- When a vertex fails in DFS, mark its distance as infinite for that phase to avoid redundant dead-end searches.
- Initialize `pairLeft`/`pairRight` to −1.
- Graphs with no edges or an empty side must return matching size 0.

The Java code at the end uses Dinic on a flow network to illustrate modeling and matching extraction; Hopcroft–Karp is the specialized choice when optimizing large bipartite matchings.

## 6. Reducing Matching to Maximum Flow

Unit matching can be converted into a flow network:

- Add source s and sink t.
- Edge s→u for all u∈L, capacity 1.
- Edge u→v for each eligible relation (u,v)∈E, capacity 1.
- Edge v→t for all v∈R, capacity 1.

```text
             capacity 1                 capacity 1
source ----------------> Worker ----------------> Job ----------------> sink
                         (left)      eligible       (right)
```

Every s→t path traverses exactly one worker and one job. Capacity 1 on source→worker prevents a worker from taking multiple jobs; capacity 1 on job→sink prevents a job from being assigned multiple times. Edge worker→job exists only if the pair is eligible.

**One unit of flow corresponds to one matched pair.** Therefore:

**Maximum matching size = maximum flow value.**

### 6.1. Why Integral Flow Produces a Valid Matching

All capacities are integers. Max-flow algorithms on integer capacities can maintain integral flow on every edge. Each worker has total outgoing flow at most 1 and each job has total incoming flow at most 1. Worker→job edges carrying flow 1 define a valid matching.

Conversely, from any valid matching, send 1 unit along s→worker→job→t for each pair; capacities are respected. Thus every matching corresponds to a flow of equal value. This two-way correspondence proves the optima match.

### 6.2. Checking Full Assignment

If n workers must be assigned and maximum flow equals n, all workers are matched. If flow<n, no full assignment exists under the given eligibility edges.

**Example:** three workers are all eligible only for job J0, while J1 exists with no eligible worker. Max flow is 1; no greedy reordering can force all three workers to be assigned.

If |L|=|R| and flow=|L|, we have a perfect matching covering both sides. If |L|<|R| and flow=|L|, it is a left-perfect matching.

## 7. Hall's Theorem and Diagnosing Infeasible Full Assignments

For a matching covering all vertices in L, **Hall's theorem** states such a matching exists if and only if for every subset X⊆L:

**|N(X)| ≥ |X|**,

where N(X) is the set of all vertices in R adjacent to at least one vertex in X.

Intuition: any group of k workers must collectively have at least k distinct job options. If three workers share only two jobs between them, at least one worker must remain unmatched.

We do not enumerate all 2^|L| subsets to run the algorithm. Max-flow/matching solves it in polynomial time; Hall's theorem helps explain bottlenecks and why capacity is insufficient.

A minimum cut in the flow network also identifies the bottleneck edge/capacity set. To report business reasons to users, you can inspect the reachable set in the residual graph after max flow, though you must define how to translate the cut into user-facing messages.

## 8. Dinic and the Residual Graph

The **residual graph** tracks capacity to push or undo flow:

- Forward edge u→v holds remaining pushable residual capacity.
- Reverse edge v→u holds capacity equal to pushed flow, allowing previous choices to be reversed.

Dinic repeats two phases:

1. BFS builds a **level graph** using only edges with positive residual capacity, stepping from level d to d+1.
2. DFS pushes a **blocking flow** through the level graph, using a current-arc pointer to skip exhausted/dead-end edges.

When BFS can no longer reach the sink, the current flow is maximum by the max-flow min-cut theorem.

### 8.1. Complexity Bounds

On general networks, Dinic has bound O(V²E). On bipartite matching **unit networks** like the reduction above, it achieves a tighter bound of O(E√V), matching Hopcroft–Karp. Certain bounds depend on network topology and capacity types; do not apply unit-network bounds to arbitrary-capacity graphs.

The reduced graph has V=|L|+|R|+2 and E'=|L|+|R|+|E| forward edges, plus reverse residual edges. For sparse inputs, adjacency lists take O(V+E') storage.

The sample code uses recursive DFS in Dinic for readability; for very deep graphs or massive node counts, consider iterative DFS, stack limits, and memory. Do not assume demo code scales unchanged to every production workload.

## 9. Capacities: Multi-Job Workers and Multi-Slot Jobs

Unit matching limits each vertex to at most one pair. Network flow relaxes this via capacities:

- s→worker i with capacity c_i: worker i takes at most c_i tasks.
- worker i→job j with capacity 1: pair (i,j) appears at most once.
- job j→t with capacity d_j: job j has at most d_j slots.

One unit of flow still represents one assignment. Total flow equals total assignments.

For example, 3 workers have capacities `[2,1,1]` and 2 projects have capacities `[2,2]`. If eligible edges allow, maximum flow can reach 4, whereas unit matching could achieve at most min(3,2)=2.

### 9.1. Exactly, At Most, and At Least

- **At most k:** capacity k on the corresponding edge.
- **Exactly k:** requires both upper bound k and lower bound k; often enforced via required total flow or circulation with lower bounds.
- **At least k:** verify flow reaches at least k; if other lower-bound constraints apply, use a circulation transformation.
- **Optional assignment:** allows a worker to have zero flow; if every worker must be assigned, require flow equal to total worker demand.

For an edge with lower bound l and upper bound c, transform capacity to c−l, adjust node demands at both endpoints, and add super-source/super-sink to check feasible circulation. Never just set capacity c and assume at least l is guaranteed.

### 9.2. Slots vs. Capacity

If 5 seats in the same classroom are completely equivalent, capacity 5 on job→sink is cleaner than creating 5 slot nodes. If individual slots have distinct conditions (e.g., morning/evening shift or different locations), split slots into separate nodes so eligibility stays accurate.

Replicating nodes is valid only when replicas are **genuinely interchangeable** across all constraints.

## 10. Assignment with Costs: Min-Cost Max-Flow

When each worker–job pair has cost c_ij, maximizing assignment count alone is insufficient. We may want F assignments with minimum total cost.

Min-cost flow network:

- s→worker i: capacity 1, cost 0.
- worker i→job j if eligible: capacity 1, cost c_ij.
- job j→t: capacity 1, cost 0.
- Require sending exactly F units of flow with minimum total cost.

```text
cost of a flow =
    sum(cost(edge) * flow(edge))

Objective:
    min total cost
    subject to flow value = F
```

If every worker must get one job, set F=n. If F<n, the algorithm finds the cheapest F pairs among feasible options; specify explicitly whether unassigned workers are acceptable.

### 10.1. Maximizing Score Instead of Minimizing Cost

If higher score s_ij is better, set c_ij = C−s_ij where C is a constant no smaller than the maximum score across eligible edges. For fixed F:

**sum(C−s_ij) = F·C − sum(s_ij)**,

so minimizing cost is equivalent to maximizing total score. Use `long` and guard overflow when subtracting/summing.

You could use cost=−score, but negative edge costs require appropriate shortest-path initialization. Never run standard Dijkstra directly on graphs with negative edges without node potentials or Bellman–Ford initialization.

### 10.2. Successive Shortest Augmenting Path and Potentials

A standard method pushes flow one unit at a time along the shortest path in the residual network. When negative costs exist, use **node potentials** to maintain non-negative reduced costs:

```text
reducedCost(u,v) = cost(u,v) + potential[u] - potential[v]
```

After finding shortest paths with Dijkstra, update potentials for reachable nodes, then augment. If initial costs are negative, initialize valid potentials (e.g., via Bellman–Ford) or shift costs so reduced costs start non-negative. Reverse residual edges have negated costs symmetric to forward edges, so update carefully when pushing flow.

A typical bound for successive shortest path + Dijkstra/potentials is O(F·E log V) once valid potentials are established, depending on implementation and initialization. When F or the graph is large, consider faster min-cost flow algorithms.

## 11. Hungarian Algorithm or Min-Cost Flow?

The **Hungarian algorithm** solves weighted assignment on a cost matrix, usually n×n; for square matrices the classic bound is O(n³), and rectangular n≤m variants are typically O(n²m). It fits well when each row/column is assigned at most once and the cost matrix is relatively dense.

**Min-cost max-flow** is more flexible when:

- Edges exist only for eligible pairs (sparse eligibility).
- Capacities differ from 1.
- Matching F pairs rather than forcing a full assignment.
- The model has extra group/slot layers expressible as a flow network.
- Costs and flow constraints combine.

**Hopcroft–Karp** targets unweighted bipartite matching when maximizing pair count.

**Dinic** solves general maximum flow and shows the reduction clearly; for huge unweighted bipartite matchings, Hopcroft–Karp is often simpler and specialized. For weighted assignment, use Hungarian or min-cost flow rather than max-flow alone.

Do not pick an algorithm by familiarity; pick by **semantics** and constraint structure.

## 12. Which Constraints Go Beyond Simple Matching?

Bipartite flow handles restrictions expressible via capacities and flow conservation. However, constraints coupling multiple decisions often cannot be modeled as simple flow networks:

- If A takes task X, then B cannot take task Y.
- A task needs both an engineer and a translator, and both must belong to the same team.
- Each skill group must have at least one representative, with coupled choices across groups.
- A fixed one-time setup cost applies if a worker is used on any task.
- Bonuses/penalties depend on pairs or triples of assignments.
- Choosing between global configurations, each altering the remaining eligible edges.

In those cases you may need integer linear programming (ILP), constraint programming, SAT/SMT, or another combinatorial solver. **Do not force every assignment problem into flow** if doing so drops global constraints.

## 13. Extracting the Assignment from Flow

After maximum flow completes, worker→job edges carrying flow 1 are the selected pairs. For a forward edge with initial capacity 1, remaining residual capacity is 0 when carrying 1 unit of flow; if flow was undone, residual capacity returns to 1.

The sample code keeps references to every forward worker–job edge when constructing the graph, then reads residual capacity to recover the assignment:

- Each worker gets at most one job.
- Each job appears at most once.
- Every output pair must correspond to an eligible edge.
- Number of extracted pairs must equal the flow value.

This step matters: printing just the **flow count** is not enough when callers need the actual pairs. Also never read reverse residual edges as assignments; inspect only the saved forward edges.

## 14. Java 17 Example: Dinic Reduction to Bipartite Matching

The program below takes a boolean matrix `eligible[worker][job]`. True means the pair is valid. Each worker and job has capacity 1; thus this is maximum-cardinality bipartite matching.

Key components:

- Dinic with adjacency lists and residual edges.
- Builds source→worker→job→sink.
- Extracts assignments from residual capacities of original worker–job edges.
- Brute-force oracle for small graphs.
- Exhaustive testing of all bipartite graphs up to 3 workers and 3 jobs.
- Seeded random testing comparing Dinic against the oracle.
- Empty graphs, zero-job graphs, and graphs where full assignment is impossible.



import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Random;

public final class AssignmentFlowDemo {
    private AssignmentFlowDemo() {}

    private static final class Edge {
        final int to;
        final int reverseIndex;
        long capacity;

        Edge(int to, int reverseIndex, long capacity) {
            this.to = to;
            this.reverseIndex = reverseIndex;
            this.capacity = capacity;
        }
    }

    private static final class Dinic {
        private final List<Edge>[] graph;
        private final int[] level;
        private final int[] nextEdge;

        @SuppressWarnings("unchecked")
        Dinic(int nodeCount) {
            graph = (List<Edge>[]) new List<?>[nodeCount];
            for (int i = 0; i < nodeCount; i++) {
                graph[i] = new ArrayList<>();
            }
            level = new int[nodeCount];
            nextEdge = new int[nodeCount];
        }

        Edge addEdge(int from, int to, long capacity) {
            if (capacity < 0) {
                throw new IllegalArgumentException("negative capacity");
            }
            Edge forward = new Edge(to, graph[to].size(), capacity);
            Edge reverse = new Edge(from, graph[from].size(), 0);
            graph[from].add(forward);
            graph[to].add(reverse);
            return forward;
        }

        private boolean buildLevels(int source, int sink) {
            Arrays.fill(level, -1);
            ArrayDeque<Integer> queue = new ArrayDeque<>();
            level[source] = 0;
            queue.add(source);

            while (!queue.isEmpty()) {
                int u = queue.remove();
                for (Edge edge : graph[u]) {
                    if (edge.capacity > 0 && level[edge.to] == -1) {
                        level[edge.to] = level[u] + 1;
                        queue.add(edge.to);
                    }
                }
            }
            return level[sink] != -1;
        }

        private long sendFlow(int u, int sink, long pushed) {
            if (pushed == 0) return 0;
            if (u == sink) return pushed;

            for (; nextEdge[u] < graph[u].size(); nextEdge[u]++) {
                Edge edge = graph[u].get(nextEdge[u]);
                if (edge.capacity == 0
                        || level[edge.to] != level[u] + 1) {
                    continue;
                }

                long sent = sendFlow(
                    edge.to, sink, Math.min(pushed, edge.capacity));
                if (sent == 0) continue;

                edge.capacity -= sent;
                graph[edge.to].get(edge.reverseIndex).capacity += sent;
                return sent;
            }
            return 0;
        }

        long maxFlow(int source, int sink) {
            long total = 0;
            while (buildLevels(source, sink)) {
                Arrays.fill(nextEdge, 0);
                long sent;
                while ((sent = sendFlow(
                        source, sink, Long.MAX_VALUE)) > 0) {
                    total = Math.addExact(total, sent);
                }
            }
            return total;
        }
    }

    record Matching(int size, int[] jobForWorker) {}

    static Matching maximumMatching(
            boolean[][] eligible, int workers, int jobs) {
        if (eligible == null) {
            throw new NullPointerException("eligible");
        }
        if (eligible.length != workers) {
            throw new IllegalArgumentException("worker count mismatch");
        }
        for (boolean[] row : eligible) {
            if (row == null || row.length != jobs) {
                throw new IllegalArgumentException("job count mismatch");
            }
        }

        int source = 0;
        int firstWorker = 1;
        int firstJob = firstWorker + workers;
        int sink = firstJob + jobs;
        Dinic network = new Dinic(sink + 1);

        for (int i = 0; i < workers; i++) {
            network.addEdge(source, firstWorker + i, 1);
        }
        for (int j = 0; j < jobs; j++) {
            network.addEdge(firstJob + j, sink, 1);
        }

        Edge[][] assignmentEdges = new Edge[workers][jobs];
        for (int i = 0; i < workers; i++) {
            for (int j = 0; j < jobs; j++) {
                if (eligible[i][j]) {
                    assignmentEdges[i][j] =
                        network.addEdge(firstWorker + i, firstJob + j, 1);
                }
            }
        }

        long flow = network.maxFlow(source, sink);
        int[] jobForWorker = new int[workers];
        Arrays.fill(jobForWorker, -1);
        boolean[] usedJob = new boolean[jobs];
        int count = 0;

        for (int i = 0; i < workers; i++) {
            for (int j = 0; j < jobs; j++) {
                Edge edge = assignmentEdges[i][j];
                if (edge != null && edge.capacity == 0) {
                    if (jobForWorker[i] != -1 || usedJob[j]) {
                        throw new IllegalStateException(
                            "flow did not encode a matching");
                    }
                    jobForWorker[i] = j;
                    usedJob[j] = true;
                    count++;
                }
            }
        }
        if (count != flow) {
            throw new IllegalStateException(
                "extracted matching size differs from flow");
        }
        return new Matching(Math.toIntExact(flow), jobForWorker);
    }

    // Exponential oracle, used only when the number of jobs is small.
    static int bruteForce(
            boolean[][] eligible, int workers, int jobs,
            int worker, int usedJobsMask) {
        if (worker == workers) return 0;

        int best = bruteForce(
            eligible, workers, jobs, worker + 1, usedJobsMask);
        for (int j = 0; j < jobs; j++) {
            if (eligible[worker][j]
                    && (usedJobsMask & (1 << j)) == 0) {
                best = Math.max(best, 1 + bruteForce(
                    eligible, workers, jobs,
                    worker + 1, usedJobsMask | (1 << j)));
            }
        }
        return best;
    }

    static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    static void verifyMatching(
            boolean[][] eligible, int workers, int jobs,
            Matching matching) {
        boolean[] used = new boolean[jobs];
        int count = 0;
        for (int i = 0; i < workers; i++) {
            int j = matching.jobForWorker()[i];
            if (j == -1) continue;
            check(j >= 0 && j < jobs, "job index out of range");
            check(eligible[i][j], "ineligible assignment");
            check(!used[j], "job assigned more than once");
            used[j] = true;
            count++;
        }
        check(count == matching.size(), "matching count mismatch");
    }

    static void verifyAgainstOracle(
            boolean[][] eligible, int workers, int jobs) {
        Matching actual = maximumMatching(eligible, workers, jobs);
        int expected = bruteForce(
            eligible, workers, jobs, 0, 0);
        check(actual.size() == expected,
            "max-flow vs brute-force mismatch");
        verifyMatching(eligible, workers, jobs, actual);
    }

    static long exhaustiveGraphs() {
        long tested = 0;
        for (int workers = 0; workers <= 3; workers++) {
            for (int jobs = 0; jobs <= 3; jobs++) {
                int possibleEdges = workers * jobs;
                int graphCount = 1 << possibleEdges;
                for (int mask = 0; mask < graphCount; mask++) {
                    boolean[][] eligible =
                        new boolean[workers][jobs];
                    for (int bit = 0; bit < possibleEdges; bit++) {
                        if ((mask & (1 << bit)) != 0) {
                            int i = bit / jobs;
                            int j = bit % jobs;
                            eligible[i][j] = true;
                        }
                    }
                    verifyAgainstOracle(eligible, workers, jobs);
                    tested++;
                }
            }
        }
        return tested;
    }

    public static void main(String[] args) {
        boolean[][] eligible = {
            {true,  true,  false, false},
            {true,  false, false, false},
            {false, true,  true,  false},
            {false, false, true,  true}
        };
        Matching sample = maximumMatching(eligible, 4, 4);
        check(sample.size() == 4, "sample should be fully assigned");
        verifyMatching(eligible, 4, 4, sample);
        System.out.println(
            "Sample maximum assignments: " + sample.size());
        for (int i = 0; i < 4; i++) {
            System.out.println(
                "Worker " + i + " -> Job "
                + sample.jobForWorker()[i]);
        }

        boolean[][] limited = {
            {true, false},
            {true, false},
            {false, true}
        };
        Matching partial = maximumMatching(limited, 3, 2);
        check(partial.size() == 2, "limited graph should match two");
        verifyMatching(limited, 3, 2, partial);
        System.out.println(
            "Limited graph maximum assignments: " + partial.size());
        System.out.println(
            "All 3 workers assigned: " + (partial.size() == 3));

        boolean[][] empty = new boolean[0][0];
        check(maximumMatching(empty, 0, 0).size() == 0,
            "empty graph");
        boolean[][] noJobs = new boolean[3][0];
        check(maximumMatching(noJobs, 3, 0).size() == 0,
            "no available jobs");
        System.out.println("Empty graph matching size: 0");

        long exhaustive = exhaustiveGraphs();
        check(exhaustive == 689, "unexpected exhaustive graph count");
        System.out.println(
            "Exhaustive bipartite graphs (n,m<=3): "
            + exhaustive + " PASS");

        Random random = new Random(556L);
        for (int trial = 0; trial < 500; trial++) {
            int workers = random.nextInt(8);
            int jobs = random.nextInt(8);
            boolean[][] graph = new boolean[workers][jobs];
            for (int i = 0; i < workers; i++) {
                for (int j = 0; j < jobs; j++) {
                    graph[i][j] = random.nextInt(100) < 45;
                }
            }
            verifyAgainstOracle(graph, workers, jobs);
        }
        System.out.println("Random graphs vs brute force: 500 PASS");
        System.out.println("All assignment checks: PASS");
    }
}

## 15. Compile and Program Output

Save the code above as `AssignmentFlowDemo.java`. Compile with JDK 17 or higher:

```bash
javac -encoding UTF-8 AssignmentFlowDemo.java
java AssignmentFlowDemo
```

**Deterministic stdout:**

```text
Sample maximum assignments: 4
Worker 0 -> Job 1
Worker 1 -> Job 0
Worker 2 -> Job 2
Worker 3 -> Job 3
Limited graph maximum assignments: 2
All 3 workers assigned: false
Empty graph matching size: 0
Exhaustive bipartite graphs (n,m<=3): 689 PASS
Random graphs vs brute force: 500 PASS
All assignment checks: PASS
```

### 15.1. Program Explanation

**`Dinic`:** each forward edge stores its reverse edge index and residual capacity. Pushing flow decreases forward capacity and increases reverse capacity. BFS builds the level graph; DFS sends blocking flow along levels.

**`maximumMatching`:** creates source, worker, job, and sink nodes. Only `eligible[i][j]` true cells add edges. Capacity 1 across all three layers enforces unit matching.

**Pair extraction:** the code saves `Edge` references for every worker→job edge. After max flow, a forward edge with remaining capacity 0 represents a used assignment. It further validates no worker/job repeats and the extracted edge count equals the flow value.

**`bruteForce`:** for small graphs, tries two choices per worker: skip or match with an unused job. This is an independent exponential oracle, unsuitable for large graphs but great for verifying Dinic.

**Exhaustive:** enumerates every bipartite graph with n,m≤3. Total graph count is:

```text
sum(2^(n*m)) for n=0..3, m=0..3
= 4 + 15 + 85 + 585
= 689
```

**Random:** 500 graphs with n,m from 0..7, each edge present with seed 556 and probability 45%. Every max-flow output is checked against brute force.

### 15.2. Demo Limitations

The code solves only **unweighted maximum-cardinality matching**, at most once per worker/job. It does not handle min-cost assignment, lower-bound circulation, multi-skill team formation, or cross-pair coupling constraints.

DFS in Dinic is recursive; for very deep networks, evaluate stack depth or use an iterative version. Brute force runs only on small graphs; never use it in production. For very large bipartite matchings, consider Hopcroft–Karp; for weighted assignment, use Hungarian/min-cost flow depending on cost structure.

## 16. Common Modeling and Implementation Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Connecting every worker to every job | Creates ineligible assignments | Add edges only for valid pairs |
| Placing workers and jobs on the same side | Matching semantics break | Partition into two disjoint sets |
| Greedily picking the first edge | Misses augmenting paths | Use matching/max-flow |
| Omitting reverse residual edges | Cannot undo prior decisions | Add reverse edges |
| Forgetting to update reverse capacity | Later flow cannot alter matching | Update both directions |
| Infinite capacity for workers/jobs | One node gets assigned multiple times | Set capacities per contract |
| Counting flow only when pairs are needed | Don't know who gets which job | Keep edge references and extract matching |
| Reading reverse edges as assignments | Emits bogus pairs | Inspect original worker→job edges only |
| Requiring perfect matching when sides differ in size | Impossible requirement | Use left-perfect if covering L only |
| Not checking flow == worker count | Falsely claims full assignment | Check actual assignment count |
| Adding duplicate edges as extra slots | Distorts capacity/semantics | Deduplicate eligibility or model true slots |
| Confusing set with multiset | Miscounts multiplicities | Clarify multiplicity |
| Applying general Dinic bound to unit networks | Misestimates performance | Distinguish unit networks from general graphs |
| Running plain Dijkstra on negative edge costs | Wrong shortest paths | Bellman–Ford/potentials |
| Using max-flow when objective is min-cost | Finds many pairs at suboptimal cost | Min-cost max-flow/Hungarian |
| Converting score to cost without fixing F | Changes cardinality vs. score priority | Fix cardinality first or use combined objective |
| Using capacity c when exact c is required | Only enforces at most c | Lower bound/circulation |
| Merging non-equivalent slots into capacity | Loses local eligibility rules | Split nodes only when semantics allow |
| Forcing side constraints into plain flow | Drops global constraints | ILP/CP-SAT/constraint programming |
| Not handling empty graphs | Node/array/loop failures | Test n=0, m=0 |
| Not testing one empty side | Wrong initialization/termination | Test n=0 or m=0 |
| Not testing edgeless graphs | Wrong flow conclusions | Completely disconnected graph |
| Not testing high-degree nodes | Misses duplicate/counting bugs | Star graph, all-to-one |
| DFS without visited tracking | Infinite recursion | Proper visited/level graph |
| Wrong node index offsets in BFS/DFS | Out-of-bounds array access | Explicit source/worker/job offsets |
| Brute-force oracle reusing flow | Not independent | Enumerate assignments directly |

## 17. Practice Exercises with Answers

**Exercise 1.** What is a matching? *Answer:* a set of edges where no two edges share an endpoint.

**Exercise 2.** How does maximum matching differ from perfect matching? *Answer:* maximum maximizes pair count; perfect covers every vertex on both sides.

**Exercise 3.** With 5 workers, 8 jobs, and flow=5, what does that mean? *Answer:* a left-perfect matching covering all 5 workers exists, not necessarily covering all 8 jobs.

**Exercise 4.** Why can greedily picking the first edge fail? *Answer:* early choices can block a worker with few options; augmenting paths are needed to reassign old pairs.

**Exercise 5.** By how much does an augmenting path change matching size? *Answer:* increases by exactly 1.

**Exercise 6.** What does Berge's theorem state? *Answer:* a matching is maximum if and only if no augmenting path remains.

**Exercise 7.** In the flow reduction, what is the capacity of s→worker for unit matching? *Answer:* 1.

**Exercise 8.** Capacity of job→sink? *Answer:* 1 in unit matching.

**Exercise 9.** When should an edge worker→job be added? *Answer:* only when that pair is eligible per the problem.

**Exercise 10.** What quantity equals the maximum flow value? *Answer:* the size of the maximum matching.

**Exercise 11.** Why does integral flow yield an integral matching? *Answer:* integer capacities allow max-flow algorithms to preserve integer flow; every assignment edge has flow 0 or 1.

**Exercise 12.** Hall's condition? *Answer:* every X⊆L must satisfy |N(X)|≥|X| for a matching covering L to exist.

**Exercise 13.** Can three workers sharing only two jobs all be matched? *Answer:* no.

**Exercise 14.** What is a residual reverse edge used for? *Answer:* undoing previous flow to adjust the matching.

**Exercise 15.** What is Hopcroft–Karp's bound? *Answer:* O(E√V).

**Exercise 16.** What is the standard bound of basic Kuhn DFS? *Answer:* O(|L|E) in common implementations.

**Exercise 17.** What is Dinic's general bound? *Answer:* O(V²E).

**Exercise 18.** On a unit-network matching graph, what tighter bound does Dinic have? *Answer:* O(E√V).

**Exercise 19.** If a worker can take up to 3 jobs, what changes? *Answer:* set source→worker capacity to 3.

**Exercise 20.** If a job has 4 equivalent slots, what changes? *Answer:* set job→sink capacity to 4.

**Exercise 21.** Does capacity 4 guarantee at least 4? *Answer:* no, only at most 4.

**Exercise 22.** What else is needed for exactly 4? *Answer:* require flow/lower-bound equal to 4, possibly using circulation with lower bounds.

**Exercise 23.** When each pair has a cost, which algorithms apply? *Answer:* min-cost max-flow or Hungarian depending on structure.

**Exercise 24.** How can higher-is-better scores be converted to costs if F is fixed? *Answer:* `cost = C - score` for a sufficiently large constant C.

**Exercise 25.** Can plain Dijkstra be used directly with negative edge costs? *Answer:* no; potentials/Bellman–Ford or valid transformations are needed.

**Exercise 26.** When does the Hungarian algorithm fit best? *Answer:* matrix-form weighted assignment, at most one assignment per row/column.

**Exercise 27.** Should two slots with different conditions share capacity? *Answer:* no, if merging loses eligibility; split slot nodes.

**Exercise 28.** Can "if A is taken, B cannot be taken" always be modeled via bipartite flow? *Answer:* no; ILP/CP-SAT may be needed.

**Exercise 29.** Why keep references to worker–job edges? *Answer:* to extract the exact pairs from residual flow after optimization.

**Exercise 30.** What is the matching size of an empty graph? *Answer:* 0.

**Exercise 31.** If one side is empty, what is the maximum matching size? *Answer:* 0.

**Exercise 32.** If maximum flow is less than the number of workers required to be assigned? *Answer:* no full assignment exists under current eligibility/capacities.

**Exercise 33.** Can a graph with 4 workers and 3 jobs have a perfect matching? *Answer:* it cannot cover both sides due to mismatched sizes; it may cover all 3 jobs or a subset of the smaller side depending on definition.

**Exercise 34.** What graph sizes suit a brute-force matching oracle? *Answer:* small graphs, because states grow as 2^m or combinatorially.

**Exercise 35.** Why test an edgeless graph? *Answer:* verifies the no-eligibility case returns flow 0.

**Exercise 36.** If duplicate eligibility records appear for the same worker–job pair, should capacity automatically increase? *Answer:* no; the same pair is one logical edge unless the problem models distinct slots separately.

## 18. Assignment Problem Checklist

1. Identify sets L and R accurately.
2. Add edges only when pairs are eligible.
3. Specify minimum and maximum usage per node.
4. Distinguish maximum cardinality, left-perfect/perfect, and weighted objectives.
5. Choose Kuhn, Hopcroft–Karp, Dinic, Hungarian, or min-cost flow by structure.
6. If using flow, draw source→L→R→sink and set capacities carefully.
7. Verify reverse edges and residual updates.
8. Use Hall/min-cut to diagnose bottlenecks.
9. Extract pairs from original forward edges and verify capacities are respected.
10. If all workers must be assigned, verify flow reaches the required count.
11. For lower-bound capacities, use a circulation transformation.
12. For negative costs, handle shortest paths/potentials properly.
13. Verify global constraints are genuinely representable by flow.
14. Test empty graphs, one empty side, no edges, single choice, and multiple choices.
15. Compare against brute force on small and seeded random graphs.
16. Measure node/edge counts, memory, runtime, and worst-case graph shapes.

**Conclusion:** Assignment problems become clear once separated into two object sets with eligibility edges between them. **Bipartite matching** solves one-to-one assignment; **maximum flow** generalizes capacities; **min-cost flow/Hungarian** optimizes costs and scores. What matters most is preserving semantics: required count, capacities, lower bounds, valid pairings, and global constraints. Select the algorithm after modeling, then verify via augmenting-path reasoning, residual networks, and independent oracles.
