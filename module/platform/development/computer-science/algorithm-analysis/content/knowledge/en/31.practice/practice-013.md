# Writing an analysis report covering assumptions, correctness, costs, guarantees, and limits

## Writing a report covering assumptions, correctness, costs, guarantees, and limits

A good algorithm analysis report must tell readers precisely which problem is being solved, under which conditions, by which method, and how strongly the conclusions are guaranteed. Simply writing “the algorithm runs fast,” “correct for all data,” or “complexity is \(O(n\log n)\)” is insufficient. Every conclusion must be tied to its assumptions, cost model, and supporting evidence.

A report should distinguish three kinds of content. **Assumptions** describe the input scope and conditions. **Arguments or proofs** verify correctness and resource bounds within the chosen model. **Empirical results** describe the behavior of a concrete implementation on a specific environment and workload. These three types of evidence complement one another, yet none replaces another: finite benchmarks do not prove asymptotic bounds; proofs on an abstract model do not by themselves predict exact latency on a specific machine.

This lesson belongs to the **Capstone Practice** chapter of module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS. The module studies algorithm correctness, time, and space using asymptotic notation, loops, recurrence relations, amortized analysis, and probability; it also considers lower bounds, computational hardness, parallel algorithms, I/O cost, and empirical measurement. This lesson connects those pieces into a verifiable, reproducible report usable for engineering decisions.

After this lesson, learners can:

- Define the goal, inputs, outputs, and scope of a problem.
- Write explicit, verifiable assumptions that stay within the specification.
- Distinguish correctness, termination, and solution quality.
- Select suitable invariants, induction, or exchange arguments for proofs.
- Define the cost model and input size variables.
- Present time, space, I/O, or parallel bounds with accurate scope.
- Distinguish worst-case, average-case, expected, amortized, and empirical results.
- Describe exact, probabilistic, or approximation guarantees quantitatively.
- Identify lower bounds and avoid claiming optimality without proof.
- State clear limits of the algorithm, model, and benchmark data.
- Write a report others can verify and reproduce.
- Critique a sample report and revise overly strong conclusions.

## 1. Purpose and audience of the report

An algorithm analysis report is a structured explanation of a solution and the evidence supporting it. It helps readers answer:

1. What are the actual problem and requirements?
2. Under which assumptions is the algorithm evaluated?
3. Why does the algorithm produce the correct output?
4. How much time, memory, and I/O does it require?
5. Is the conclusion an absolute guarantee, a probabilistic guarantee, an approximation bound, or an empirical observation?
6. Which cases are unhandled or out of scope?
7. What information do others need to reproduce the results?

### 1.1. Reports serve different decisions

A developer may need to know whether a data structure fits memory limits. An operator may care about p99 latency and RAM consumption. A researcher may need proofs of worst-case or expected complexity. A product manager may need to know which conditions cause the solution to miss SLAs.

Therefore, a report should open with the goal and decision the results will support. Avoid dumping every measurable metric into the report if it does not help answer the question.

### 1.2. Distinguishing an algorithm report from a benchmark report

An algorithm report typically analyzes an abstract method: correctness, operation counts, space, and guarantees. A benchmark report focuses on one or more concrete implementations in a specified environment.

A combined report can cover both, yet must clearly separate which parts describe the algorithm and which describe the executed program. For instance, an \(O(V+E)\) bound may describe a graph traversal, while 42 ms is a measurement on a specific machine and dataset.

### 1.3. Principle of conclusion traceability

Every key conclusion should trace back to:

- Problem assumptions or definitions.
- Arguments, theorems, or formulas.
- Cost models.
- Data and experimental procedures if the conclusion comes from measurements.

If readers cannot tell where a number or guarantee originates, the conclusion is not transparent enough.

## 2. Defining the problem before analyzing

The problem description forms the foundation of the entire report. An algorithm can be right under one interpretation of the input yet wrong under another.

### 2.1. Describing inputs and outputs

Specify:

- Data types and representations.
- Input sizes.
- Valid value domains.
- Edge cases.
- Required outputs.
- Behavior on invalid inputs.
- Whether one solution, all solutions, or an optimal value is needed.

For instance, “find the shortest path” lacks detail. Clarify whether the graph is directed or undirected, whether edge weights can be negative, whether paths are single-source or all-pairs, and how unreachable vertices are represented.

### 2.2. Defining input size

Do not use “n” vaguely. For graphs, two variables are usually needed:

\[
V=|{\cal V}|,\qquad E=|{\cal E}|
\]

Where V is vertex count and E is edge count. A sparse graph and a dense graph share V yet have vastly different edge counts. Analyzing only in V can hide costs depending on E.

For large integers, input size may be bit count:

\[
b=\lceil\log_2(x+1)\rceil
\]

An algorithm performing a few arithmetic operations on million-bit numbers cannot be accurately modeled by treating every arithmetic operation as constant time.

For external-memory data, size in bytes and I/O block count can matter more than mere element count.

### 2.3. Specification via preconditions and postconditions

An algorithm's contract can be stated via:

- **Precondition:** what must hold before running.
- **Postcondition:** what must hold when the algorithm finishes.

Dijkstra example:

- Precondition: finite graph, all edge weights nonnegative, source vertex belongs to the graph.
- Postcondition: for each vertex reachable from the source, returns the shortest-path distance; unreachable vertices receive infinity or an equivalent state.

This contract defines both the input domain and what the algorithm must guarantee.

### 2.4. Distinguishing assumptions from proved facts

An assumption is what the report takes as a premise. For instance, “all weights are nonnegative” is an input condition. The conclusion “Dijkstra returns shortest distances” must be proved from that condition and how the algorithm operates.

Do not turn an assumption into a conclusion. If real data might contain negative weights, the report must explain how to detect, reject, or switch algorithms.

## 3. Listing verifiable assumptions

A clear list of assumptions lets readers see precisely where results remain valid.

### 3.1. Common assumption categories

| Category | Example | How to check or record |
|---|---|---|
| Input | Graph has no negative weights | Validate data before running |
| Size | Vertex and edge counts stay within limits | Measure V, E, and byte size |
| Representation | Adjacency lists contain no unexpected duplicate edges | Validate data loader |
| Arithmetic | Path weight sums do not overflow numeric types | Use wide enough types or check overflow |
| Environment | Single process running on one machine | Record CPU, RAM, OS |
| Experimental | Runtime warmed up | Record warm-up procedure |
| Randomness | Seed and input distribution specified | Save seed, describe generator |
| Concurrency | Data is not mutated during queries | Document update and sync policies |

### 3.2. Assumptions must be concrete

“Valid input” is not concrete enough unless the report specifies what makes an input valid. “Modern computer” is not concrete enough for benchmarks. “Random data” is also insufficient: specify distribution, value range, seed, and generation method.

### 3.3. Separating mandatory assumptions from convenience assumptions

- **Mandatory for correctness:** if violated, the algorithm may return wrong answers.
- **Mandatory for stated bounds:** if violated, bounds or cost models may no longer hold.
- **Convenient for experiments:** aids reproducibility and comparison, yet is not necessarily a mathematical requirement of the algorithm.

For instance, nonnegative weights are a mandatory condition for Dijkstra's guarantee. Running benchmarks on a dedicated machine is a condition of that specific measurement, not a mathematical precondition of Dijkstra.

### 3.4. How are assumption violations handled?

The report should state expected behavior:

- Reject the input.
- Normalize the data.
- Switch to a different algorithm.
- Return an “unsupported” status.
- Provide only conditional results.
- Terminate early with an error message.

Do not leave behavior under violated assumptions for the reader to guess.

## 4. Proving correctness

A report must explain why the algorithm solves the problem per specification. Describing execution steps or showing a few passing examples does not replace proof.

### 4.1. Three components of correctness

An algorithm proof typically needs:

1. **Result correctness:** whenever the algorithm answers, the output satisfies postconditions.
2. **Termination:** the algorithm stops in finitely many steps on every input in the committed domain.
3. **Scope of applicability:** preconditions and assumptions suffice for the argument.

For search algorithms, finding a matching element does not prove the algorithm always finds an element when one exists. Both the absent case and stopping conditions must be proved.

### 4.2. Choosing suitable proof techniques

| Algorithm class | Commonly used technique |
|---|---|
| Loops | Loop invariants |
| Recursion | Induction on size or structure |
| Divide and conquer | Induction and recurrence relations |
| Greedy | Greedy-choice property, exchange argument |
| Dynamic programming | State definition, base cases, state transitions |
| Graphs | Processed-vertex invariants, path/cut properties |
| Randomized | Proof over all random outcomes or error probability |
| Approximation | Proof of ratio or error relative to optimal |

### 4.3. Loop invariants

An invariant is a predicate holding at specified points during iteration. Proving via an invariant typically needs three steps:

- **Initialization:** the invariant holds before the first iteration.
- **Maintenance:** if it holds before an iteration and the loop continues, it holds after that iteration.
- **Termination:** when the loop terminates, the invariant plus stopping condition implies the postcondition.

Stating an invariant without proving all three steps is incomplete.

### 4.4. Induction for recursive algorithms

For recursive algorithms, state:

- Base cases and why they return right answers.
- Inductive hypothesis.
- How the current call reduces the problem to smaller subproblems.
- Why combining child results yields the right answer.
- Why size decreases and eventually reaches base cases.

Correctness of child calls does not automatically guarantee the parent call is right; the combine step must be proved.

### 4.5. Proving termination

A common approach defines a nonnegative integer quantity that strictly decreases after each loop iteration or recursive call. Because there is no infinite strictly decreasing sequence of nonnegative integers, the algorithm must terminate.

For finite array loops, an index advancing to a finite bound is a simple argument. For state-search algorithms, unvisited state count or a suitable potential function can be used.

### 4.6. Do not confuse correctness with performance

An algorithm can be right yet too slow. A program can be fast on benchmarks yet return wrong answers on a class of inputs. Reports should place correctness proofs in a dedicated section before analyzing costs.

## 5. Choosing cost models and presenting bounds

Complexity bounds are meaningful only when readers know what is counted and how input size is defined.

### 5.1. RAM model and operation counts

In the simple RAM model, elementary operations on machine words can be counted as constant cost. This model works well for analyzing algorithms on word-sized data.

However, if integers have unbounded bit length, addition and multiplication can depend on operand length. Then bit complexity is needed, or the fixed-word assumption must be stated explicitly.

### 5.2. Time and space

Report separately:

- Time in operation counts.
- Algorithm auxiliary space.
- Input space if needing separation.
- Data structure space.
- Cost of creating or converting data.

For instance, an algorithm may use \(O(V+E)\) space for graph representation and \(O(V)\) auxiliary space for distance arrays, heap, and state. If a report writes only \(O(V)\), readers might misunderstand that storing the graph itself needs only linear space in vertex count.

### 5.3. Worst-case, average-case, and expected

- **Worst-case:** bound for the worst input in the defined class.
- **Average-case:** expectation over a specific input distribution.
- **Expected:** expectation usually over internal algorithm randomness or a stated distribution.
- **Best-case:** behavior on the most favorable input; not representative of general guarantees.

Never omit the distribution when stating average-case. The same algorithm can have different expectations under different input distributions.

### 5.4. Amortized analysis

Amortized analysis examines total cost across an operation sequence, then divides or bounds average cost per operation. An amortized guarantee is not a probabilistic expectation.

For instance, an operation on a dynamic array occasionally needs to allocate and copy all elements, yet over a sequence of n appends, total copied elements can be bounded by \(O(n)\). Then amortized cost per append is \(O(1)\).

The report must specify the operation sequence and initial conditions. Do not rephrase amortized \(O(1)\) as “every operation takes \(O(1)\).”

### 5.5. Asymptotic bounds

For cost functions f and g:

\[
f(n)\in O(g(n))
\]

means there exist c and \(n_0\) such that \(f(n)\le c g(n)\) for all \(n\ge n_0\).

\[
f(n)\in\Omega(g(n))
\]

means there exist c and \(n_0\) such that \(f(n)\ge c g(n)\) for all \(n\ge n_0\).

\[
f(n)\in\Theta(g(n))
\]

means there exist two positive constants bounding f both above and below by g from some threshold onward.

Reports should clarify whether bounds refer to operation counts, actual running time under a model, space, or I/O.

### 5.6. I/O cost

For data larger than RAM, an I/O model can be used where:

- N is element count.
- B is elements per transfer block.
- M is internal memory capacity in elements.

A sequential scan of N elements may need \(O(N/B)\) block transfers. A random-access algorithm may require substantially more I/O.

If an application is storage-bound, reporting only CPU operations may miss the dominant resource.

### 5.7. Parallel cost

For parallel algorithms, one can analyze:

- Work \(W\): total operations.
- Span \(S\): length of longest dependency path.
- Processor count P.
- Running time \(T_P\).

A fundamental lower bound is:

\[
T_P\ge \max(W/P,S)
\]

This bound does not guarantee attainment on real systems. Synchronization, data transfer, load imbalance, and memory bandwidth can increase running time.

## 6. Presenting guarantees accurately

The word “guarantee” has multiple meanings. Reports must specify the guarantee type, conditions, and error margins.

### 6.1. Exact guarantees

An exact algorithm must answer accurately per specification for all inputs in the committed domain. Proofs must cover that entire domain.

For example, Dijkstra gives exact shortest-path distances when all edge weights are nonnegative and distance arithmetic does not overflow.

### 6.2. Probabilistic guarantees

A randomized algorithm may guarantee error probability at most \(\varepsilon\), or bounded expected running time.

Reports must state:

- Source of randomness.
- Distribution or assumptions on random bits.
- Success or failure probability.
- Repetition count if probability amplification is used.
- Whether the output is always right with random time, or may be wrong with small probability.

These two types differ. Las Vegas always returns the right answer with possibly random time; Monte Carlo has bounded time by design yet carries a failure probability.

### 6.3. Approximation guarantees

For optimization problems, an approximation algorithm may guarantee:

\[
\mathrm{ALG}(I)\le \alpha\cdot\mathrm{OPT}(I)
\]

for minimization problems, with \(\alpha\ge1\), when applicability conditions hold.

For maximization problems, the ratio is written in the matching direction, such as:

\[
\mathrm{ALG}(I)\ge \frac{1}{\alpha}\mathrm{OPT}(I)
\]

Define ALG, OPT, the input domain, and how infeasible instances are handled.

### 6.4. Amortized guarantees

Amortized guarantees describe total sequence cost or amortized per-operation cost. They are not probabilistic guarantees and do not mean every individual operation costs the same.

### 6.5. Empirical guarantees

A report may state “p95 latency below 50 ms on the tested workload and environment.” This is a scoped empirical result. It does not automatically become a mathematical guarantee for all inputs, times, or configurations.

If a system has an SLA, specify load conditions, error rates, measurement windows, percentiles, configuration, and measurement methods.

## 7. Lower bounds and optimality claims

An algorithm with a good upper bound is not necessarily optimal. Claiming optimality requires a matching lower bound in the same model and problem class.

### 7.1. Lower bounds for algorithms

Lower bounds can be proved via:

- Counting information that must be read.
- Adversary arguments.
- Decision trees.
- Reductions from other problems.
- Information or I/O bounds.
- Dependency-step arguments in parallel models.

### 7.2. Lower bounds for problems

Distinguish a lower bound for a specific algorithm from a lower bound for all algorithms in a model.

For instance, proving one algorithm needs \(\Omega(n^2)\) operations does not prove every algorithm solving the problem needs \(\Omega(n^2)\). Concluding problem hardness requires proving a lower bound for every valid algorithm in the model.

### 7.3. Linear search example

In an unsorted array of n elements, deciding whether a key exists in the worst case may require checking every element. An adversary can place the key last or omit it altogether.

Thus, under element-by-element access requiring an exact decision, the worst-case lower bound is \(\Omega(n)\). Linear search has an \(O(n)\) upper bound, so it achieves \(\Theta(n)\) in this model.

The lower bound ties to the unsorted-array assumption and access model; if an index or auxiliary structure exists, the problem has changed.

### 7.4. Do not claim optimality from benchmarks

The fastest implementation among tested versions is merely the best within that comparison set and environment. It does not prove no better algorithm exists.

Accurate phrasing: “Among options A, B, and C measured on workload W, version B achieved the lowest median latency.” Never write “B is the optimal algorithm” without a lower bound and a proof of matching it.

## 8. Empirical results and how to report them

Experiments must be documented in enough detail for others to understand what results reflect and reproduce measurements.

### 8.1. Describing the environment

Record at minimum influential factors:

- CPU, core count, RAM, and storage devices.
- OS and version.
- Language, compiler, or runtime.
- Compiler flags and optimization settings.
- Library versions.
- GC or heap settings if relevant.
- Network and database configuration if applicable.
- Background load and process isolation methods.

### 8.2. Describing the workload

Record:

- Input sizes.
- Data distribution and structure.
- Sample count.
- Random seeds.
- Best, average, or worst cases.
- Data generation method.
- Whether data is reused across runs.

### 8.3. Describing the measurement procedure

Record start/stop points, warm-up, fork count, iteration count, cache state, run order, and outlier handling.

If measuring cold-start, measure via fresh startup workflows. If measuring steady-state, separate warm-up from timed regions and state stabilization criteria.

### 8.4. Reporting distributions, not a single number

For latency, median and p95/p99 can matter more than mean. Collect enough samples for percentiles to be meaningful. For throughput, report measurement window duration and load level.

Report dispersion or appropriate confidence intervals. Never discard slow samples merely because they disfavor an option; any exclusion must follow predefined rules and explanations.

### 8.5. Measuring multiple resources

Depending on the question, also record:

- CPU time and wall-clock time.
- Peak memory and average memory.
- Allocated bytes.
- GC count and GC time.
- Read/write counts or I/O block counts.
- Cache misses and page faults if tools support them.
- Throughput, latency, and error rate.

Do not measure every metric in every problem. Select metrics that test hypotheses or explain results.

### 8.6. Charts and fitted models

Charts should carry units, axes, input ranges, and data descriptions. If using regression or curve fitting, state model family, parameters, error criteria, residuals, and the fitted range.

A model fitting a finite domain well does not prove an asymptotic bound. Conclusions must clarify that it is an empirical description or forecast.

## 9. Algorithm analysis report template

The following structure works well for an analysis paper or engineering decision document.

### 9.1. Summary

State the problem, solution, main results, and key conditions in a few short paragraphs. The summary must not claim more than the proofs support.

### 9.2. Problem specification

- Inputs:
- Outputs:
- Valid domain:
- Input sizes:
- Preconditions:
- Postconditions:
- Edge cases:

### 9.3. Assumptions and scope

List each assumption, why it is needed, and how to check it. State clearly which cases lie out of scope.

### 9.4. Algorithm

Describe the core idea, pseudocode, data structures, and key implementation choices. Define any terms needed for readers to follow.

### 9.5. Correctness

- Statement to prove.
- Invariant or inductive hypothesis.
- Initialization.
- Maintenance or inductive step.
- Termination.
- Postcondition.
- Scope where the proof applies.

### 9.6. Resource analysis

| Resource | Model and variables | Bound | Case |
|---|---|---|---|
| Time | Operations in n | \(O(\cdot)\), \(\Theta(\cdot)\) | Worst/average/expected |
| Space | Auxiliary and input space | \(O(\cdot)\) | Peak or asymptotic |
| I/O | N, B, M | Block transfers | External-memory |
| Parallel | Work, span, P | Time bound | Parallel model |

Never fill in a bound without a matching argument or assumption. Mark clearly if a cell is not applicable.

### 9.7. Guarantees

State one or more applicable types:

- Exact.
- Probabilistic.
- Expected time.
- Amortized.
- Approximation.
- Empirical/SLA.

For each type, state conditions, quantities, and scope.

### 9.8. Lower bounds and comparison

State known lower bounds, applicable model, and whether the algorithm matches them. Without proof, state clearly that optimality is not established.

### 9.9. Experiments

Describe environment, workload, procedure, statistics, charts, and limits. Separate measurements from theoretical bounds.

### 9.10. Limits and risks

List unsupported inputs, easily violated assumptions, resource limits, arithmetic errors, untested cases, and conditions invalidating conclusions.

### 9.11. Conclusion

Answer the initial question and reiterate guarantee scope. State what was proved, what was only observed, and next steps if expanding scope.

## 10. Sample report: Dijkstra on nonnegative-weight graphs

This section illustrates how to turn template components into a unified argument. Benchmark numbers here are illustrative placeholders showing presentation style; they are not measurements from a real system.

### 10.1. Problem summary

Given a finite graph \(G=(V,E)\), nonnegative edge weights, and source vertex s. Find shortest-path distances from s to all reachable vertices.

The solution uses Dijkstra with adjacency lists and a binary min-heap supporting decrease-key. Exactness rests on nonnegative weights. In the binary-heap model with decrease-key, worst-case time is \(O((V+E)\log V)\), and space for the graph and auxiliary structures is \(O(V+E)\).

### 10.2. Specification and assumptions

**Inputs:**

- List of V vertices and E edges.
- Each edge has two endpoints and weight w.
- Source vertex s in V.
- Graph is directed or undirected per defined direction flag.

**Assumptions:**

1. Every edge weight satisfies \(w\ge0\).
2. Adjacency lists completely represent all edges.
3. Source vertex exists.
4. Distance additions do not overflow numeric types.
5. If floating-point weights are used, comparisons and arithmetic error are handled per specification.

**Outputs:**

- Array dist[v]: shortest distance from s to v.
- Infinity or unreachable state if no path exists.
- Optional parent[v] to reconstruct paths.

If the graph is undirected, each edge is normally stored in both endpoints' adjacency lists. Total adjacency entries are then \(2E\), still of order \(O(V+E)\).

### 10.3. Algorithm idea

Initialize source distance to 0 and all others to infinity. Push source into the min-heap. Each step extracts the unsettled vertex with smallest tentative distance, then attempts to relax outgoing edges from that vertex.

~~~text
DIJKSTRA(G, s):
    for each vertex v:
        dist[v] = infinity
        parent[v] = NONE

    dist[s] = 0
    heap = min-heap containing (0, s)

    while heap is not empty:
        (d, u) = extract-min(heap)

        if u is already settled:
            continue
        mark u as settled

        for each edge (u, v, w):
            if v is not settled and dist[u] + w < dist[v]:
                dist[v] = dist[u] + w
                parent[v] = u
                if v is already in heap:
                    decrease-key(heap, v, dist[v])
                else:
                    insert(heap, (dist[v], v))

    return dist, parent
~~~

The pseudocode can be implemented with an indexed heap so each vertex has a unique heap position. If a lazy heap is used allowing duplicate entries and discarding stale pops, time and space bounds must be analyzed in terms of pushed entries; do not copy indexed-heap bounds without checking the implementation.

### 10.4. Correctness proof

Let S be the set of settled vertices. Main invariant:

> For every vertex \(u\in S\), dist[u] equals the shortest-path length from s to u.

**Initialization.** Initially S is empty so the invariant holds vacuously. Source s has label 0, matching the empty path length from s to itself.

**Maintenance.** Assume the invariant holds before an extract-min. The algorithm picks the unsettled vertex u with smallest dist[u] in the heap. We must prove this label is the true distance.

Consider a shortest path from s to u. On that path, let x be the first vertex not in S and y its immediate predecessor. If y exists, y is already in S. When y was settled, the algorithm examined edge (y,x) and relaxed x. Since edge weights are nonnegative, the subpath from s to x is no longer than the full path continuing to u. Because u currently has the minimum label among unsettled vertices, u's label cannot exceed the shortest-path length to u. Conversely, every finite label produced is the length of an actual path from s, so it cannot be smaller than the optimal distance. Both directions show dist[u] is optimal.

Upon settling u, the invariant still holds. Relaxing edges leaving u updates tentative labels with lengths of valid paths, never creating labels smaller than optimal distances.

**Termination.** When the heap empties, all reachable vertices have been processed. Remaining vertices at infinity have no path from s; if a path existed, it would have a first edge crossing from a reached vertex to an unreached vertex, and that edge would have been relaxed when the predecessor was processed. Hence finite labels are shortest distances and remaining vertices are genuinely unreachable.

The argument relies on nonnegative weights when proving the minimum extracted vertex can be safely settled. If negative edges are allowed, this invariant is no longer guaranteed.

### 10.5. Time analysis

With an indexed binary heap:

- Initializing distance and state arrays: \(O(V)\).
- Each vertex is settled at most once; at most V extract-min operations.
- Each extract-min costs \(O(\log V)\).
- Each edge is examined a constant number of times depending on representation; at most \(O(E)\) checks.
- Each label improvement may run decrease-key, costing \(O(\log V)\); at most \(O(E)\) such calls.

Total time:

\[
O(V)+O(V\log V)+O(E\log V)
=O((V+E)\log V)
\]

For connected graphs or when ignoring unreachable components, bounds can be stated in terms of actually processed vertices and edges. Reports should state graph conventions and heap implementation details clearly.

### 10.6. Space analysis

- Adjacency list: \(O(V+E)\).
- Array dist: \(O(V)\).
- Array parent: \(O(V)\).
- Array settled or heap positions: \(O(V)\).
- Binary heap: \(O(V)\) elements in an indexed heap.

Total space:

\[
O(V+E)
\]

This total includes graph representation and auxiliary structures. If counting only auxiliary space beyond input, report the \(O(V)\) portion of arrays and heap separately.

### 10.7. Guarantees and limits

**Guaranteed:** outputs are exact shortest-path distances if the graph is finite, weights are nonnegative, edges are represented correctly, and arithmetic does not overflow.

**Not guaranteed:** the algorithm is not guaranteed correct for graphs with negative edges. With negative weights and no negative cycles, Bellman–Ford is a more suitable choice in the standard model. If a negative cycle is reachable from the source, finite shortest distances may not exist for affected vertices.

**Implementation limits:** if real weights are represented as floating-point numbers, rounding error can affect comparisons and outputs. If using integers, choose wide enough types or check addition overflow. For massive graphs, adjacency-list memory can become a limit before computation time does.

### 10.8. Illustrative sample empirical results

Suppose a team measured three synthetic datasets:

| Dataset | V | E | Median time |
|---|---:|---:|---:|
| Sparse | 100,000 | 300,000 | 42 ms |
| Medium | 100,000 | 1,000,000 | 91 ms |
| Denser | 100,000 | 3,000,000 | 214 ms |

These figures merely illustrate formatting. A real report must state CPU, RAM, runtime, run counts, warm-up, graph generation method, edge direction, weight distribution, and variance statistics.

We can observe time growing with E across the three tested datasets. Yet one must not conclude from the table alone that the mathematical bound is \(O(E\log V)\); that bound comes from heap and edge-processing analysis. Benchmarks help evaluate constants and implementation suitability for that workload.

### 10.9. Sample conclusion

> For finite graphs with nonnegative weights and non-overflowing distance arithmetic, Dijkstra using adjacency lists and an indexed binary heap returns shortest-path distances from the source to all reachable vertices. In the binary-heap model, worst-case time is bounded by \(O((V+E)\log V)\); total space including the graph and auxiliary structures is \(O(V+E)\). Results do not apply to graphs with negative edges. Benchmark numbers describe only the three stated workloads and environment, do not replace proofs, and do not establish optimality.

## 11. Writing limits and risks

A trustworthy report does not hide limits. Clearly stated limits let readers know when to re-check or pick another method.

### 11.1. Limits from assumptions

Examples:

- Negative weights lie outside Dijkstra's scope.
- Graph must not be mutated while the algorithm runs.
- Numeric types must represent all required distance sums.
- Input data must conform to the expected format.

### 11.2. Limits from cost models

The RAM model may omit:

- Cache miss costs.
- Allocation and garbage collection costs.
- Non-local memory accesses.
- Device I/O.
- Big-integer arithmetic costs.
- Thread contention and synchronization.

If any of these dominate the application, supplement the model or add measurements.

### 11.3. Limits from experiments

Finite benchmarks support conclusions only within the measured range. State:

- Size range.
- Data types.
- Run counts.
- Cold/warm state.
- Environment.
- Error margins and variance.
- Untested cases.

Do not extrapolate unconditionally from one machine or dataset.

### 11.4. Limits of probabilistic guarantees

If an algorithm has failure probability \(\varepsilon\), clarify whether \(\varepsilon\) applies to a single run, one query, or an entire session. When repeated multiple times, the probability of at least one failure can rise.

For instance, if each independent run has failure probability \(\varepsilon\), the probability of at least one failure across k runs is:

\[
1-(1-\varepsilon)^k
\]

This is why reports must explain risk accumulation, not merely state a single-run probability.

### 11.5. Limits of approximation conclusions

If an algorithm returns an approximate answer, record:

- The true optimal quantity.
- The value returned by the algorithm.
- Guaranteed ratio or error margin.
- Applicability conditions.
- Behavior when no feasible solution is found, if applicable.

Do not use the word “optimal” for an approximate result without defining and proving ratio bounds.

## 12. Common presentation mistakes

1. **Missing input specification.** Readers do not know which assumptions make the algorithm right.
2. **Stating only the idea without proof.** Passing examples do not prove all cases.
3. **Omitting termination proofs.** Being right upon halting does not mean the algorithm always halts.
4. **Failing to define n.** Bounds are unclear on whether they measure vertices, edges, bits, or bytes.
5. **Mixing time and space.** A time bound does not imply a space bound.
6. **Mixing worst-case and average-case.** Averages on test data are not worst-case.
7. **Calling amortized expected.** The two concepts rest on different foundations.
8. **Stating expected without a distribution.** Expectation is meaningless without probabilities or randomness assumptions.
9. **Stating bounds without a model.** \(O(n)\) operations and \(O(n)\) I/Os are two different quantities.
10. **Claiming optimality from benchmarks alone.** Best in a test suite does not mean globally optimal.
11. **Omitting environment versions.** Results become hard to reproduce.
12. **Ignoring edge cases.** Empty inputs, single elements, disconnected vertices, or max values can expose bugs.
13. **Hiding failure conditions.** Readers do not know what the algorithm does when assumptions are violated.
14. **Treating measurements as asymptotic proof.** Finite data does not test infinite sizes.
15. **Concluding beyond the evidence.** One implementation or workload does not represent all implementations and all inputs.

## 13. Workflow for finalizing a report

Use this sequential workflow to verify completeness.

### Step 1: Write the question to answer

State the engineering decision or research question. Example: “Does the solution correctly find shortest paths within an 8 GB memory limit for graphs up to 2 million edges?”

### Step 2: Define the problem

Record inputs, outputs, valid domain, size variables, and edge cases.

### Step 3: List assumptions

Every assumption needs a rationale and verification method. Tag conditions mandatory for correctness, for resource bounds, or only for experiments.

### Step 4: Describe the algorithm

State data structures, pseudocode, error handling, and stopping conditions.

### Step 5: Prove correctness

Pick suitable invariants, induction, exchange, or other arguments. Prove initialization, maintenance, termination, and postconditions.

### Step 6: Choose the cost model

Define elementary operations, input sizes, space accounting, and I/O. For parallelism, specify work, span, and processor count.

### Step 7: Compute bounds

Count loops, solve recurrences, apply amortized or probabilistic analysis as needed. State worst-case, average-case, expected, or amortized explicitly.

### Step 8: Specify guarantees

State exact, probabilistic, approximation, or empirical guarantees. Quantify error bounds or probabilities when present.

### Step 9: Analyze lower bounds

If claiming optimality, prove a lower bound in the same model. Without one, qualify the phrasing.

### Step 10: Design experiments

Select workloads, size ranges, environment, warm-up, sample counts, and statistics. Record seeds and reproduction steps.

### Step 11: Write limits

State unsupported conditions, fragile assumptions, arithmetic risks, resource limits, and benchmark scope.

### Step 12: Audit every claim

For each assertion, ask: is this an assumption, definition, theorem, corollary, proved bound, or observation? If an observation, are range and environment stated? If a theorem, are all hypotheses met?

## 14. Report review checklist

### Specification and assumptions

- [ ] Inputs and outputs are defined.
- [ ] Input size variables are clearly stated.
- [ ] Valid domain and edge cases are identified.
- [ ] Mandatory assumptions are separated from convenience assumptions.
- [ ] Detection or handling of assumption-violating inputs is specified.

### Correctness

- [ ] Statement to prove is clearly phrased.
- [ ] Proof technique fits the algorithm.
- [ ] Initialization or base step is right.
- [ ] Maintenance or inductive step is proved.
- [ ] Termination is explained.
- [ ] Postconditions follow from the reasoning.

### Costs and guarantees

- [ ] Cost model is defined.
- [ ] Time and space are reported separately.
- [ ] I/O or parallel costs are considered when needed.
- [ ] Worst-case, average-case, expected, and amortized are not mixed.
- [ ] Probabilistic or approximation guarantees carry quantitative conditions.
- [ ] Lower bounds are proved if optimality is claimed.

### Experiments and limits

- [ ] Environment and versions are recorded.
- [ ] Workload, data, and seeds are described.
- [ ] Warm-up and cache state are stated.
- [ ] Sample counts and statistics are appropriate.
- [ ] Measurements are not presented as asymptotic proofs.
- [ ] Limits and untested cases are stated.
- [ ] Conclusions do not exceed the evidence.

## 15. Self-check exercises

### Exercise 1: Assumptions vs. conclusions

Is “Dijkstra finds shortest paths on graphs with nonnegative weights” an assumption or a conclusion?

**Answer:**

This is a correctness conclusion resting on the assumptions that all weights are nonnegative, graph representation is accurate, and arithmetic does not overflow. Nonnegative weights is a precondition.

### Exercise 2: Input specification

Why is describing “input is a graph” insufficient?

**Answer:**

One must know whether the graph is directed or undirected, whether weights can be negative, representation format, vertex/edge counts, parallel-edge conventions, and whether the source vertex is valid.

### Exercise 3: Invariants

What are the three basic steps to prove correctness using a loop invariant?

**Answer:**

Initialization, maintenance, and termination. At termination, the invariant plus stopping condition must imply the postcondition.

### Exercise 4: Termination

Does a loop with a valid invariant but no termination argument suffice to prove total correctness?

**Answer:**

Not yet. An invariant may hold at every step while the algorithm still loops forever. Prove termination or state conditional correctness if the algorithm might not halt.

### Exercise 5: Cost models

Why must n be defined before writing \(O(n)\)?

**Answer:**

Because n could mean elements, bits, vertices, edges, or bytes. Without defining n, the bound does not identify which quantity is measured.

### Exercise 6: Expected vs. amortized

Are expected \(O(1)\) and amortized \(O(1)\) the same?

**Answer:**

No. Expected relies on expectation over a random source or distribution. Amortized bounds total cost of an operation sequence using an amortization argument without needing probability.

### Exercise 7: Worst-case

If benchmarks on one million random inputs are all fast, does that prove worst-case?

**Answer:**

No. That only describes the tested samples. Analysis or proof over the entire input class—especially worst-case-triggering structures—is needed.

### Exercise 8: Probabilistic guarantees

An algorithm has failure probability \(\varepsilon\) per independent run. What is the probability of at least one failure across k runs?

**Answer:**

\[
1-(1-\varepsilon)^k
\]

This is the cumulative probability when runs are independent with identical failure probability.

### Exercise 9: Approximation guarantees

For a minimization problem, what form does approximation ratio \(\alpha\) typically take?

**Answer:**

\[
ALG(I)\le \alpha\,OPT(I)
\]

with \(\alpha\ge1\), within the stated input domain and conditions.

### Exercise 10: Lower bounds

An algorithm is proved to run in \(O(n\log n)\). Can we conclude it is optimal?

**Answer:**

No. A problem lower bound in the same model and a proof that the algorithm matches it are required.

### Exercise 11: Graphs and size variables

Why does graph algorithm analysis usually need both V and E?

**Answer:**

Edge count can vary widely for fixed V. Adjacency-list scans and many heap structures depend on E, so using only V may fail to capture costs accurately.

### Exercise 12: I/O

How many block transfers can an algorithm scanning N elements in block size B take under the sequential scan model?

**Answer:**

\(O(N/B)\) block transfers, assuming each block is read sequentially once under a fitting I/O model.

### Exercise 13: Parallelism

What does the bound \(T_P\ge\max(W/P,S)\) express?

**Answer:**

Time cannot be smaller than total work divided by processor count, nor smaller than the longest dependency path. This is a lower bound in the defined parallel model.

### Exercise 14: Benchmarks

A report states “average time 20 ms” without mentioning machine, data, or run count. What is missing?

**Answer:**

Missing environment, workload, size, warm-up procedure, sample count, measurement method, distribution or seed, and variance. Results cannot be interpreted or reproduced.

### Exercise 15: Limits

If Dijkstra receives a graph with negative edges, what should the report say?

**Answer:**

Applicability conditions are violated and Dijkstra's guarantees no longer hold. The input must be rejected, or a fitting algorithm like Bellman–Ford selected if the problem and weight structure satisfy its conditions.

### Exercise 16: Properly scoped conclusions

Benchmarks show version B is faster than A on tested datasets. Can one write “B is always faster than A”?

**Answer:**

No. Write “On the tested workloads, sizes, and environment, B had lower measured time than A under the reported statistics.” Broader claims require matching evidence.

### Exercise 17: Distinguishing measurements from proof

A regression curve \(an^2+bn+c\) fits running times well. Does it prove the algorithm belongs to \(\Theta(n^2)\)?

**Answer:**

No. Regression describes finite data. Upper and lower bounds must be proved via structural analysis of the algorithm or another mathematical argument.

### Exercise 18: Report summary

List five minimum components that must appear in a verifiable algorithm analysis report.

**Answer:**

For example: problem specification, assumptions, algorithm description and correctness proof, resource model/bounds, guarantees and limits. If benchmarks are included, add environment, workload, and measurement procedures.

## 16. Conclusion on algorithm analysis reports

A trustworthy algorithm analysis report must connect specification, assumptions, proofs, cost models, guarantees, and limits. Specifications define the problem; assumptions delimit the domain; proofs explain why outputs are right and why the algorithm terminates; cost models specify what is counted; guarantees pin down exact certainty levels; limits prevent conclusions from overreaching evidence.

Time analysis must distinguish worst-case, average-case, expected, or amortized. Space analysis must separate input space from auxiliary space. For large data, consider I/O; for parallel systems, consider work, span, and coordination costs. If claiming optimality, supply a matching lower bound. If using randomized or approximation algorithms, quantify error probabilities or guarantee ratios.

Benchmarks add insight on specific implementations and environments. They must document machine, runtime, workload, warm-up state, sample counts, and statistics. Finite empirical results never prove asymptotic bounds or all-input guarantees. Likewise, proofs on abstract models do not automatically determine production-system latency.

When finalizing a report, audit every assertion: is it an assumption, definition, proof, corollary, resource bound, or empirical observation? Tie each conclusion to its evidence and conditions. This discipline lets readers assess the solution accurately, know when to trust it, and know which limits must be addressed before deployment.
