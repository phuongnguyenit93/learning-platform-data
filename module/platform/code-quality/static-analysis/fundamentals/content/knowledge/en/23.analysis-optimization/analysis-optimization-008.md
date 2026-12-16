# Parallel Analysis and Total Resource Cost Control

A Java CI system may run Checkstyle, nullability analysis, bytecode bug-pattern checks, and security taint analysis. When a codebase has hundreds of modules, running tools sequentially can be too slow. The common proposal is **parallel execution**. Yet flipping every `--parallel` flag or raising worker counts to max CPU cores does not guarantee faster CI: multiple JVM processes can fight over RAM, off-heap memory, GC, I/O, and caches; poorly split interprocedural analysis can miss cross-module data flows; and uncollected results after timeouts can create a false sense of **“0 warnings.”**

**Parallel analysis and total resource cost control** requires designing two things simultaneously:

1. **Correctness of the analysis:** can work units be partitioned and merged while preserving semantics of CFGs, data flow, library contracts, call graphs, and abstract states?
2. **Total resource budget of the entire pipeline:** how much CPU, RAM, disk, I/O, processes, time, and shared capacity are consumed **at the same time**, not just per individual worker?

This lesson belongs to the **Analysis Optimization** chapter of module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Its scope covers static analysis of Java source code and bytecode—from CFG, data flow, and abstract interpretation to bug/security detection—while explaining how to integrate analyzers into **IDEs, Maven/Gradle builds, and CI** without trading away quality or introducing false positives/false negatives from missing results.

> **Principle:** Parallelize only units that are **truly independent** or have designed exchange/convergence mechanisms; allocate resources by **aggregate and concurrent peak limits**, not isolated per-job settings.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **parallelism across jobs/tools**, **modules/files/methods**, **independent rules**, and **CFG worklists or interprocedural fixpoints**.
2. Explain **work, span, critical path, overhead, and realistic speedup** as worker counts grow.
3. Calculate an aggregate budget for **CPU, RAM, heap/non-heap, I/O, disk, processes, and timeouts**, including headroom.
4. Identify **oversubscription** when Gradle, analyzers, CI matrices, and the OS spawn threads/workers concurrently.
5. Preserve correctness in parallel data-flow analysis using **joins, safe state publication, synchronization, and convergence algorithms**; identify risks from widening, caching, and scheduling order.
6. Design **bounded queues, backpressure, memory admission, and cancellation** instead of spawning unbounded analysis processes.
7. Properly interpret `OOMKilled`, timeouts, partial results, solver `UNKNOWN`, and failed shards; never mark them success or `0 findings`.
8. Plan experiments measuring **latency, throughput, CPU, RSS, GC, coverage, TP/FP, and result stability**.
9. Apply principles to multi-module, multi-analyzer Java build/CI pipelines while preserving exact commit traceability.

## 2. From Sequential to Parallel Analysis

### 2.1. Sequential Model

Suppose a pipeline executes:

```text
resolve dependencies
    -> compile Java classes
    -> run bytecode bug patterns
    -> run source maintainability rules
    -> run security taint analysis
    -> merge reports
    -> evaluate quality gate
```

If every step runs sequentially, total time approximates the sum of step durations plus startup and synchronization overhead:

\[
T_{\mathrm{seq}} \approx \sum_i T_i + T_{\mathrm{setup}}.
\]

Yet certain steps have **true dependencies**: bytecode analyzers need compiled class files; scanners reading generated code must run after generators; quality gates need all mandatory reports. Running dependent steps concurrently in the wrong order causes **missing inputs**, not merely build errors.

### 2.2. Dependency Graph

```mermaid
flowchart TD
    A["Pin JDK / dependencies / commit"] --> B["Generate sources"]
    B --> C["Compile main Java"]
    A --> D["Source style check"]
    C --> E["Bytecode bug patterns"]
    C --> F["Nullness / dataflow scan needing binary"]
    C --> G["Deep security scan / extraction"]
    D --> H["Collect + validate results"]
    E --> H
    F --> H
    G --> H
    H --> I["Completeness check"]
    I --> J["Policy gate / publish"]
```

This diagram shows **one example**, not a mandatory order for every analyzer: checkers integrated into `javac` run **during compilation**, whereas source-only analyzers can read source before compiling. To optimize safely, base scheduling on the **actual tool/build DAG** without inventing or dropping edges just to boost concurrency.

### 2.3. Three Distinct Performance Goals

| Goal | Definition | Common ways to improve |
| --- | --- | --- |
| **Latency** | How long a single PR/build waits for results | Parallelize independent tasks, shorten critical path |
| **Throughput** | Scans/PRs completed per time window | Fair scheduling, sensible budgeting, caching |
| **Resource efficiency** | Resources consumed per unit of completed work | Reuse results, cut redundant work, cap JVM/GC/I/O |

Raising system-wide throughput **does not necessarily reduce per-job latency**. Giving all CPUs to one PR can leave other PRs queued longer. Good policies state which goal they optimize and their SLA/fairness targets.

## 3. Levels of Parallelism

| Level | Partition unit | When easy to apply | Risk if partitioned poorly |
| --- | --- | --- | --- |
| **Across tools** | Style, bug patterns, taint, SCA | Tools read immutable artifacts without overwriting | CPU/RAM contention, colliding outputs, scanning pre-compile |
| **Across modules** | `module-a`, `module-b` | Clear build graph and dependencies | Missing cross-module call/dataflow paths |
| **Across source/class files** | Individual `.java`/`.class` | Local rules or complete shared context | Missing cross-file impacts, duplicate findings |
| **Across rules** | Independent rule groups on same IR | Immutable IR, no unsafe shared mutable state | Cache contention, races on shared summaries |
| **Across methods** | Method analysis tasks | Stable call graph/summaries or iteration protocol | Missing caller–callee semantics, virtual targets |
| **Inside CFG** | Worklist nodes/basic blocks | Monotone transfers and thread-safe joins | Lost updates, premature exit before convergence |
| **Across solver/path queries** | Independent paths/queries | Separable constraint problems and solver caps | Non-thread-safe solver state, unreported path cutoffs |
| **Across CI jobs** | Matrix shards/different runners | Immutable inputs/provenance, verified merge | Commit/config drift, incomplete shard coverage |

**Parallelism does not always live inside the analyzer.** CI can run two single-threaded tools on two runners. Conversely, an analyzer may spawn internal workers; launching multiple instances on one runner can **multiply thread counts** unexpectedly.

### 3.1. Independent Scans vs. Compositional Analysis

For per-file naming rules, splitting files and collecting warnings is relatively straightforward. For SQL injection, a path might traverse:

```text
HTTP Controller [module web]
    -> Validation Service [module core]
    -> Generated Mapper [module generated]
    -> Repository [module persistence]
    -> Statement.executeQuery(sql)
```

If each shard **reads only its own module** without shared summaries/call graphs, no shard sees the complete source–sink path. **Merging JSON reports afterward cannot reconstruct lost data flows.**

Compositional analysis requires accurate summaries/contracts, cross-boundary information exchange, or whole-graph interprocedural passes. If an analyzer supports only project-wide scope, **keep whole-project context** even when sharding reporting.

### 3.2. Direct Targets vs. Analysis Context

A scanner might **emit warnings** only in `module web` while still **reading bytecode** of `module persistence` to resolve the call graph. When sharding, separate:

```text
reporting target: files/methods this shard is responsible for reporting
analysis context: all callees, generated classes, summaries needed to model targets
```

One way to avoid duplicates gives shards **disjoint** reporting targets while sharing **immutable context**. Verify whether the tool actually supports this; many tools analyze the full scope and merely filter outputs afterward rather than cleanly splitting internals.

## 4. Work, Span, and Speedup Limits

To explain why scaling from 2 to 16 workers does not yield an 8× speedup, distinguish:

- **Work** \(W\): total compute time on one ideal processor;
- **Span / critical path** \(S\): duration of the longest unparallelizable dependency chain;
- **Processors** \(p\): actually usable compute capacity, not just logical core counts on paper.

In an ideal DAG model, execution time has a lower bound:

\[
T_p \ge \max\left(\frac{W}{p},\ S\right).
\]

This is a **lower bound**, not a guarantee any scheduler achieves. Real systems pay task-creation, serialization, cache-miss, GC, queuing, synchronization, and I/O overhead.

### 4.1. Amdahl: Serial Fractions Cap Speedup

If the serial fraction is \(s\) and the parallelizable fraction is \(1-s\), ideal maximum speedup is bounded by:

\[
\operatorname{Speedup}(p)
\le \frac{1}{s+\frac{1-s}{p}}.
\]

For instance, with 20% serial work (\(s=0.2\)) and 4 workers:

\[
\operatorname{Speedup}(4)\le\frac{1}{0.2+0.8/4}=2.5.
\]

Even with 100 workers, the theoretical ceiling is \(1/0.2=5\), before overhead. This explains why optimizing **compilation/extraction or shared merging** can pay off far more than adding workers to remaining tasks.

### 4.2. Critical Path Example

Suppose:

```text
Compile Java:              6 minutes
Style scan:                3 minutes  (can run alongside compile)
Bytecode scan:             7 minutes  (after compile)
Security extraction+scan: 12 minutes  (after compile)
Merge/gate:                2 minutes  (after all)
```

Fully sequential: about 30 minutes. Running style alongside compile, and bytecode alongside security post-compile, yields critical path:

```text
max(Style 3, Compile 6 + max(Bytecode 7, Security 12)) + Merge 2
= max(3, 18) + 2
= 20 minutes.
```

**Ignoring contention**, 20 minutes is an ideal estimate. If the security scanner needs 10 GiB and the bytecode scanner needs 7 GiB on a runner with only 12 GiB usable RAM, overlapping them can OOM or swap and run **slower than 30 minutes**.

### 4.3. Parallel Efficiency

If \(T_1\) is sequential time and \(T_p\) is time with \(p\) workers:

\[
\operatorname{Speedup}=\frac{T_1}{T_p},\qquad
\operatorname{Efficiency}=\frac{T_1}{pT_p}.
\]

For example, \(T_1=24\) minutes and \(T_4=10\) minutes:

\[
\operatorname{Speedup}=2.4,\qquad
\operatorname{Efficiency}=0.6.
\]

60% efficiency is not inherently “bad”: it can be worthwhile if shortening PR waits matters. Yet if extra CPU/RAM buys only a tiny gain, lowering worker count improves **overall throughput**.

## 5. Aggregate Resource Budgets, Not Per-Tool Budgets

### 5.1. The Full Set of Resources

An analysis run typically consumes:

| Resource | Consumers | Over-limit symptoms |
| --- | --- | --- |
| **CPU** | Parsers, solvers, CFG/dataflow, JIT, GC | Long run queues, higher latency, lower throughput |
| **RAM / resident memory** | JVM heap, metaspace, class metadata, solver state, native allocs | OOM, swap/thrashing, cgroup `OOMKilled` |
| **Disk I/O** | Reading source/JARs, writing caches, DB extraction, reports | I/O wait, deep disk queues |
| **Disk capacity / inodes** | Extracted databases, class files, temp IR, logs | Disk full, temp/cache write failures |
| **File descriptors / processes** | JVM workers, sockets, open JARs, child processes | `Too many open files`, spawn failures |
| **Network / remote services** | Dependency downloads, remote caches, advisory/report APIs | Throttling, retry storms, timeouts |
| **Wall-clock time** | Total time to quality gate | PR timeouts, cancelled jobs |
| **CPU time / quota** | Total allocated CPU time | CFS throttling or job quota exhaustion |

Never measure only JVM heap: process memory also includes **metaspace, thread stacks, direct buffers, memory-mapped files, native solver allocations**, and sometimes child JVMs.

### 5.2. Peak RAM Must Sum Overlapping Workers

A conservative estimate:

\[
M_{\mathrm{peak,estimated}}
\approx M_{\mathrm{fixed}}
 + \sum_{i\in \mathrm{active}} M_i
 + M_{\mathrm{cache}}
 + M_{\mathrm{merge/buffers}}
 + M_{\mathrm{margin}}.
\]

where:

- `fixed` covers OS/container overhead, coordinator, IDE/build daemon, and background services;
- \(M_i\) is the **incremental peak memory** of worker \(i\);
- caches and merge buffers may peak alongside workers;
- margin covers input variance, GC, native allocations, and estimation error.

This **is not an exact measurement identity**. Shared libraries or page caches mean summing process RSS can double-count; conversely `-Xmx` can **omit off-heap memory**. To detect real limit breaches, monitor **cgroup/container memory**, peak RSS, GC, and OOM events.

### 5.3. Memory Limits and CPU Quotas May Differ from Host Capacity

A 32-vCPU / 64 GiB host does not grant 32 vCPU / 64 GiB to every CI job. Containers may be capped:

```text
host capacity:      32 vCPU, 64 GiB RAM
CI container limit:  8 vCPU, 12 GiB RAM
```

Plan around **usable container/job limits**, plus **concurrent jobs** permitted on the runner. Modern JVMs detect containers better, yet still require measuring actual threads/GC/JIT and memory in the target environment; never rely on `Runtime.availableProcessors()` alone as a quota guarantee.

## 6. Example CPU and RAM Budget Calculation for Three Analyzers

Suppose a job's runner provides:

- **8 effective vCPUs** per quota;
- **12 GiB RAM** per container limit;
- **2 GiB** reserve for OS, variance, and headroom;
- ~**1 GiB** fixed cost for compiler/coordinator/caches;
- Up to four scan tasks available, each using ~**2 CPU threads** and adding **2.5 GiB peak RAM** when run alone.

### 6.1. CPU Limit

\[
p_{\mathrm{CPU}}\le
\left\lfloor\frac{8}{2}\right\rfloor=4.
\]

This is an **estimate from CPU demand**; in practice each task may also run GC threads or subprocesses.

### 6.2. RAM Limit

Budget remaining for tasks and buffers:

\[
M_{\mathrm{available}}=12-2-1=9\ \text{GiB}.
\]

Reserving 1 GiB for report merge/cache growth:

\[
p_{\mathrm{RAM}}\le
\left\lfloor\frac{9-1}{2.5}\right\rfloor=3.
\]

Three tasks require ~\(3\times 2.5=7.5\) GiB plus 1 GiB buffer = 8.5 GiB, staying below 9 GiB. Four tasks need 10 GiB before buffers, exceeding budget.

### 6.3. Initial Decision

\[
p_{\mathrm{initial}}=
\min(p_{\mathrm{CPU}},p_{\mathrm{RAM}},p_{\mathrm{task}})
=\min(4,3,4)=3.
\]

**Initial trial recommendation: 3 concurrent tasks**, then measure cgroup peak, CPU throttling, GC, and scan latency. If one analyzer peaks at **4 GiB** instead of 2.5 GiB, do not use averages: apply **per-task-type RAM weights**, adjust concurrency, or route heavy analyzers to a larger runner.

### 6.4. Account for Multiple CI Jobs on One Host

A runner host may also schedule **2 jobs concurrently**, each permitting 3 scan tasks—**6 tasks total**, before counting Gradle workers and subprocesses. If each job has a 12 GiB cgroup limit yet the host has only 16 GiB usable for both, the host will still hit contention.

Therefore:

```text
budget at analyzer level
    + budget at build/job level
    + budget at CI runner/host level
    + limits for shared disk/cache/network
```

**Never sum promised per-job quotas and assume the host has enough.** Concurrency policies must govern **actually shared resources**.

## 7. Oversubscription: Nested Parallelism Layers Multiply

Suppose:

```text
CI parallel jobs:           4
Gradle workers per job:     3
Analyzer threads per task:  2

Potential running threads/tasks ≈ 4 × 3 × 2 = 24
```

On an 8-vCPU host, 24 competing **CPU-bound** threads can inflate context switching, cache misses, GC pauses, and latency. The product is a **structural concurrency estimate**; not every thread runs flat-out on CPU and not every Gradle worker launches a 2-thread analyzer.

### 7.1. Where Concurrency Appears

- CI matrix and concurrent jobs per runner;
- Maven/Gradle parallel module/task execution;
- Java compile workers and compiler daemons;
- Analyzers with internal `threads/jobs/workers`;
- SMT/path-solver subprocesses;
- JVM GC and JIT/compiler threads;
- Report uploaders/consumers or remote cache requests.

If every layer independently “maximizes CPU,” total load can blow past budgets. Enable multi-layer parallelism only after measuring **actual processes, threads, and peak RSS per job**.

### 7.2. Responsible Coordination

Designate **one primary scheduler tier** and cap the remaining tiers explicitly. Example:

```text
CI runner: max 2 concurrent scan jobs
Each scan job: max 2 concurrent CPU-bound analyzer JVMs
Internal analyzer: 2 analysis threads/JVM
Expected total CPU-bound analysis threads: 2 × 2 × 2 = 8
```

Yet **RAM remains a simultaneous constraint**. If each JVM uses 3 GiB and the host has only 10 GiB usable, four concurrent JVMs need ~12 GiB before overhead → reduce concurrency or change runners.

### 7.3. When Adding Threads Fails to Speed Up

Some workloads have:

- Serial parsers/index builders;
- Global graph merges or shared cache locks;
- Rule sets sharing IR where each rule runs too briefly to amortize dispatch;
- Saturated disk/network I/O;
- Skewed solver workloads where one huge task dictates the critical path;
- Memory-bandwidth or GC bottlenecks.

When benchmarking, inspect **actual CPU utilization, runnable threads, memory bandwidth if measurable, I/O wait, and per-phase times**, rather than guessing from configured thread counts.

## 8. Work-Unit Partitioning: Load Balancing and Task Granularity

### 8.1. Both Tiny and Huge Tasks Carry a Price

**Too small:** high scheduler overhead, serialization/IPC costs, lock contention, and huge artifact counts. **Too large:** low parallelism, a heavy task becomes a straggler, and load balancing fails.

Example of splitting by file count:

```text
Shard A: 100 files, mostly small DTOs -> 40 seconds
Shard B: 100 files, path-heavy code   -> 9 minutes
Shard C: 100 files, generated stubs   -> 25 seconds
```

Three shards have **equal file counts yet unequal cost**. Static analysis depends on method size, branch count, alias/heap complexity, call graph, and solver difficulty; LOC is only a rough proxy.

### 8.2. Useful Work Estimators

| Signal | Helps predict | Limitation |
| --- | --- | --- |
| File/LOC count | Parsing and small-task overhead | Misses path explosion |
| AST/CFG nodes | Structural/control-flow size | Misses call graph/global dependencies |
| Branches/loops | Potential path count | Solvers and abstractions may merge paths |
| Methods/callees | Interprocedural cost | Dynamic dispatch expands targets |
| Heap/alias sites | Points-to/dataflow complexity | Heuristics and field sensitivity vary |
| Historical duration/RSS | Observed cost per module/rule | Cache, inputs, and tool versions shift |
| Solver query count | Weight of path-sensitive checks | One query can cost more than hundreds of others |

**Tune using real measurements**, without treating historical cost as a fixed guarantee across commits.

### 8.3. Dynamic Scheduling and Work Stealing

Instead of 8 fixed “equal-file” shards, create finer work units in a **dynamic queue**: workers pull the next unit when idle. Work stealing cuts stragglers when tasks are independent and supported by the scheduler.

**However**, work stealing does not remove semantic constraints: never move part of a shared-state fixpoint to another worker without an appropriate synchronization/immutability protocol.

### 8.4. When to Use Static Shards

Static shards fit when:

- Cache/artifact mappings must be reproducible;
- Natural boundaries exist like independent modules;
- Shards have roughly balanced work;
- CI providers cap job counts;
- Merging and deduplication are well defined.

For skewed workloads, use **historical-weighted partitions** or isolate “heavy modules,” while versioning partition policies to track runtime shifts.

## 9. Parallel Data Flow Is Not Parallel Regex Matching

Classical data-flow analysis uses in/out states at CFG nodes:

\[
\operatorname{IN}[n]
=\bigsqcup_{p\in\operatorname{pred}(n)}\operatorname{OUT}[p],
\]
\[
\operatorname{OUT}[n]=F_n(\operatorname{IN}[n]),
\]

where `join` merges abstract states soundly for the checked property and \(F_n\) is node \(n\)'s transfer function.

Example nullability domain:

```text
NON_NULL ⊔ NULL = MAYBE_NULL
NON_NULL ⊔ NON_NULL = NON_NULL
MAYBE_NULL ⊔ x = MAYBE_NULL
```

An analyzer can compute transfers at ready nodes in parallel, yet must preserve **all required updates and convergence guarantees**.

### 9.1. Lost Updates Are Semantic Bugs

Suppose two predecessors update node `J`:

```text
Worker 1 computes OUT[P1] = NON_NULL
Worker 2 computes OUT[P2] = NULL

Correct IN[J] = NON_NULL ⊔ NULL = MAYBE_NULL.
```

If both workers overwrite `IN[J]` without joining/synchronizing, the final value could be `NON_NULL` or `NULL` depending on timing. Leaving `NON_NULL` can make the analyzer **miss an NPE** at `J`. This race causes **wrong analysis**, not just timing variance.

### 9.2. State Updates Must Bind to the Join

In a monotone may-analysis, an update looks like:

```text
old = state[J]
candidate = join(old, incoming)
if candidate != old:
    atomically publish candidate
    enqueue successors(J)
```

This pseudocode omits storage layout, duplicate-queue checks, and domain types; the core lesson is **atomicity of read–join–publish** and never losing reprocess notifications.

If CAS is used and detects a concurrent change, **re-read and join against the newer state** rather than overwriting with a stale candidate.

### 9.3. Why Can Scheduling Order Alter Results?

For a monotone equation system over a finite lattice with a fair worklist, the least fixpoint is generally order-independent, though convergence cost varies. In real analyzers, however:

- **Widening/narrowing** can depend on application order and location;
- Context bounds, path cutoffs, and timeouts yield schedule-dependent outcomes;
- Solver heuristics pick different paths;
- Non-thread-safe caches/models introduce races;
- Floating-point or unsorted collections alter output bytes;
- Faulty worklist termination detection can drop pending updates.

Thus **“correct parallelization” does not automatically imply “byte-identical outputs every run”** across all analyzers. Verify **semantic guarantees**, valid nondeterminism bounds, and policy result stability.

### 9.4. Widening and Soundness Guarantees

In abstract interpretation over infinite-height lattices, widening guarantees convergence. Scheduling can alter **precision**. Designs must clarify:

1. Which nodes apply widening (e.g., loop headers);
2. Whether processing order or strategy is constrained;
3. Which invariants still hold along accepted paths;
4. Whether narrowing/refinement runs after convergence;
5. Whether regression tests confirm **no real bugs are dropped** when changing schedulers.

**Lower precision** raises FPs; **lost updates or unsound assumptions** cause FNs. Never wave both away as “parallel runs naturally vary slightly” without technical evaluation.

## 10. Interprocedural: Call Graphs, Summaries, and Strongly Connected Components

A Java program might have:

```java
static String clean(String input) {
    return input == null ? "" : input.strip();
}

static String map(String input) {
    return clean(input);
}
```

With untrusted input, `strip()` removes only whitespace and is not an SQL sanitizer. If a taint analyzer tracks the source through `map → clean`, it needs **parameter-dependent return summaries** and an accurate call graph.

### 10.1. Callee Summary

```text
Summary clean:
  on normal return:
      output depends on input
      output is non-null
      taint may propagate from input to return
  exceptional behavior:
      according to actual method semantics
```

This summary is a **conceptual illustration**, not a tool-specific format. When callees are analyzed concurrently, callers should consume a summary **stabilized per engine protocol**, or be reanalyzed whenever a callee's summary ascends/changes.

### 10.2. Mutually Dependent Analysis

If `a` calls `b` and `b` calls `a`, they form a **recursive SCC** in the call graph. They cannot be placed into two isolated shards and “merged at the end” while guaranteeing a valid summary fixpoint.

A design approach:

1. Build an appropriate call graph and compute strongly connected components;
2. Analyze independent SCCs in parallel where feasible;
3. Inside recursive SCCs, solve summaries to a fixpoint via iteration/worklists;
4. When a summary changes, wake dependent callers/successors;
5. Merge reports only after required dependencies converge or are marked incomplete.

Not every engine implements this. Verify the tool's **actual compositional/incremental/parallel capabilities**, rather than inferring them from a thread flag.

### 10.3. Shared Caches and Version Keys

When workers share a summary cache, keys must not be merely:

```text
methodName = "normalize"
```

A reliable key may need:

```text
fully qualified method + descriptor
class / library version or artifact digest
analysis domain and context abstraction
rule/model version
relevant configuration
input dependencies or snapshot identity
```

Reusing an old summary from a different library version unchecked can make workers over-report or miss bugs. **Cache invalidation is a correctness concern**, not just performance.

## 11. Acceleration Plans That Preserve Coverage

### 11.1. Separate Truly Independent Work

For local rules over Java ASTs, an architecture might look like:

```text
parse/type resolution of project
     |
     v
immutable shared AST/type index
     |
     +--- worker A: style rules for file subset
     +--- worker B: API misuse rules for file subset
     +--- worker C: dataflow rules using read-only context
     |
     v
stable result collection + policy evaluation
```

If worker C needs a mutable global call graph or cross-file propagation, the shared model must be built cleanly with proper synchronization. **Read-only IR** cuts races and memory duplication across threads in the **same process**, whereas separate JVMs may each duplicate an index.

### 11.2. Choosing Worker Threads vs. Worker Processes

| Type | Advantage | Trade-off |
| --- | --- | --- |
| **Shared-JVM threads** | Easy sharing of immutable IR/caches, low fork overhead | Needs thread safety; one worker crash/OOM hits the JVM |
| **Separate processes/JVMs** | Better isolation of heap, config, timeouts, crashes | Duplicates class metadata/IR, IPC, RAM; harder cache sharing |
| **CI jobs/containers** | Resource isolation, multi-runner scaling, separate logs | Startup/network/artifact cost; needs provenance and report merge |

**Do not pick threads solely to save RAM** if the analyzer or solver is not thread-safe. Conversely, do not spawn many JVMs if duplicating a huge shared IR blows up total RAM.

### 11.3. First Rule of Optimization: Eliminate Duplicate Work

Before increasing concurrency, check:

- Are we parsing/indexing the same revision multiple times?
- Are we scanning tests/generated code with rules meant only for production?
- Are we reanalyzing entire library bodies where verified summaries suffice?
- Are we rebuilding source/extracting databases multiple times across CI jobs?
- Can we reuse **properly versioned** caches?
- Are there duplicate steps or reports imported twice?

**Reducing total work \(W\)** often saves far more than raising \(p\), especially when RAM and I/O are already bottlenecks.

## 12. Bounded Queues, Backpressure, and Memory Admission

Parallelizing a finite task set does not mean **dumping every task into an unbounded queue**. If each PR produces 5,000 analysis units and 20 PRs run together, the scheduler can retain hundreds of thousands of task objects, paths, futures, and intermediate artifacts even with only a few active workers.

### 12.1. Three Mechanisms to Distinguish

| Mechanism | What it bounds | What it does NOT bound |
| --- | --- | --- |
| **Worker pool size** | Active threads/tasks at that tier | Per-task peak RAM, queued tasks, subprocesses |
| **Bounded queue / in-flight limit** | Pending or submitted incomplete tasks | A single heavy task exceeding memory limits |
| **Memory admission control** | Estimated aggregate RAM before starting tasks | Wrong estimates, native memory, page cache, external host limits |

**All three are needed** to manage load across multi-PR, multi-analyzer systems.

### 12.2. Backpressure

When the queue hits its threshold, producers must **wait, throttle, or reject with overload status** per policy. Unbounded submissions grow coordinator memory even with fixed workers.

Example:

```text
Producer of analysis units
    |
    v
Bounded pending queue (capacity Q)
    |
    v
Scheduler (CPU slots + RAM tokens)
    |
    +--> Java analysis worker 1
    +--> Java analysis worker 2
    +--> Java analysis worker 3
    |
    v
Bounded result stream / durable output
```

**Backpressure is also needed on the result side.** If workers emit millions of path steps while a slow consumer/merge stage lags, holding all findings in heap can OOM even with bounded input queues. Stream partial results to artifacts with manifests and completeness checks; never draw conclusions from files still being written.

### 12.3. Weighted RAM Tokens

Suppose a scheduler holds **8 tokens**, each representing ~1 GiB of measured incremental memory budget.

```text
Style shard:          1 token
Bytecode shard:       2 tokens
Taint analysis shard: 5 tokens
```

A 5-token taint shard can run alongside a 2-token bytecode shard and a 1-token style shard (8 total). Two taint shards (5+5) **cannot** run concurrently in an 8-token budget. If a task requires 10 tokens, the scheduler must **reject/route it to a larger runner** rather than waiting forever for an impossible condition.

Tokens are **admission estimates**, not enforced memory quotas. Pair them with **container/process memory limits** and peak monitoring.

### 12.4. Overall Scheduler Pseudocode

```text
while pending work exists or workers are running:
    receive completed results and release reservations
    update observed CPU, memory, I/O and deadlines

    while pending job fits CPU + RAM + queue limits:
        reserve resources for this job
        start a worker on an immutable input snapshot

    if no job can start:
        wait for a completion, budget release, or cancellation

on failure/timeout:
    mark task FAILED/INCOMPLETE
    release reservations after termination is confirmed
    keep diagnostics; never interpret missing results as zero findings
```

**Important:** Never **release reservations** while a child process is still alive holding memory. On cancellation, confirm the process/container stopped or was reaped; cancelling only a `Future` while a subprocess keeps running lets the scheduler overcommit.

## 13. Java 17 Example: Limiting CPU Workers and RAM-Weighted Concurrency

The snippet below illustrates **admission control with `Semaphore`** for a small finite task set. It **does not invoke a real scanner** and is not a production scheduler. `analyze` stands in for simulated compute work.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.Semaphore;

final class BoundedAnalysisDemo {
    record Unit(String name, int ramTokens) {}

    static String analyze(Unit unit) {
        // Placeholder for a short, finite, in-process analysis task.
        return "analyzed: " + unit.name();
    }

    static List<String> run(
            List<Unit> units,
            int maxWorkers,
            int totalRamTokens)
            throws InterruptedException, ExecutionException {

        if (maxWorkers <= 0 || totalRamTokens <= 0) {
            throw new IllegalArgumentException("Positive budgets required");
        }

        for (Unit unit : units) {
            if (unit.ramTokens() <= 0 ||
                    unit.ramTokens() > totalRamTokens) {
                throw new IllegalArgumentException(
                        "Invalid RAM estimate: " + unit.name());
            }
        }

        ExecutorService executor =
                Executors.newFixedThreadPool(maxWorkers);
        Semaphore availableRam = new Semaphore(totalRamTokens);
        try {
            List<Future<String>> futures = new ArrayList<>();

            for (Unit unit : units) {
                Callable<String> task = () -> {
                    availableRam.acquire(unit.ramTokens());
                    try {
                        return analyze(unit);
                    } finally {
                        availableRam.release(unit.ramTokens());
                    }
                };
                futures.add(executor.submit(task));
            }

            List<String> results = new ArrayList<>();
            for (Future<String> future : futures) {
                results.add(future.get());
            }
            return results;
        } finally {
            // If an exception occurs, request termination.
            // Real scanners may need explicit subprocess termination
            // and confirmation before resources can be reused.
            executor.shutdownNow();
        }
    }

    public static void main(String[] args) throws Exception {
        List<Unit> units = List.of(
                new Unit("style", 1),
                new Unit("bug-patterns", 2),
                new Unit("taint", 5),
                new Unit("resource", 2));

        run(units, 3, 8).forEach(System.out::println);
    }
}
```

### 13.1. What This Example Accomplishes

- Caps **concurrently executing tasks** via `maxWorkers`;
- Lets tasks with **varying RAM weights** compete for a shared token budget;
- Validates no task asks for more tokens than total budget;
- Uses `finally` to release tokens when work **in that thread** finishes;
- Reads every `Future` to catch completion or exceptions.

### 13.2. What This Example Does Not Yet Handle

`Executors.newFixedThreadPool` uses an **unbounded task queue**. Fine for four sample tasks, yet across millions of methods it can consume excessive memory. Production needs:

1. **Bounded task queues or bounded submissions** with explicit full-queue policy.
2. Measured RAM estimates rather than uniform token sizes when rule variance is high.
3. **Deadlines/timeouts** and proper interrupt handling, including killing out-of-JVM subprocesses.
4. Bounded retries distinguishing **infrastructure errors** from **code errors**.
5. Policy-driven cancellation of sibling tasks on mandatory failures, reaping workers before freeing resources.
6. A report manifest covering **all units**, not just successful futures.
7. Mitigation of **head-of-line blocking** when light workers hold pool threads waiting on RAM for heavy jobs; acquire tokens at the coordinator before dispatch.
8. Metrics and tracing showing running, waiting, cancelled, and completed tasks.

**Specifically:** For external analyzer processes, `Future.cancel(true)` or `shutdownNow()` merely interrupts the Java thread; it **does not guarantee child processes terminated**. Manage process-tree/container lifecycles explicitly.

### 13.3. Where Do Memory Allocations Go?

If each worker is a separate JVM, heap settings might be:

```text
Worker A JVM heap maximum: 2 GiB
Worker B JVM heap maximum: 2 GiB
Worker C JVM heap maximum: 3 GiB
```

Total `-Xmx` is **7 GiB**, yet actual RSS need not equal 7 GiB: heaps may stay partly empty, or metaspace/native/thread stacks may push RSS past total heap. Never set container limits equal to the sum of `-Xmx` with zero margin.

## 14. Timeouts, Cancellation, and Incomplete Results

### 14.1. Four Outcomes to Record

| Outcome | May contain findings? | Interpretation |
| --- | --- | --- |
| **COMPLETE** | Yes or no | Analyzer completed committed scope/rules |
| **PARTIAL / TIMED_OUT** | Often partial | Unknown whether remaining tasks/paths have bugs |
| **FAILED** | May lack a report | No valid check for required scope |
| **CANCELLED / SUPERSEDED** | May be partial | Scan stopped, e.g. newer PR commit arrived |

**Never treat PARTIAL as “COMPLETE with fewer findings.”** A deep taint rule may emit zero simply because the solver never reached the sink, not because paths were proven safe.

### 14.2. Hard Timeouts vs. Cooperative Cancellation

- **Soft deadline:** asks workers to stop at checkpoints, flush diagnostics, and mark incomplete.
- **Hard timeout:** forcefully terminates processes/containers after a grace period if non-cooperative.
- **Worker crash/OOM:** controller catches abnormal exit, logs resource metrics, and marks lost work.

For in-process Java workers, never forcibly stop threads mid-mutation of shared state. For process workers, OS kills can leave **unclosed reports or partial caches**; write to temp paths and **publish atomically only after validation succeeds**.

### 14.3. Do Not Use the Same Timeout for Every Shard

A 3-file local-style shard differs sharply from an interprocedural shard with thousands of paths. Configure:

```text
per-task budget
per-analyzer budget
per-CI-job deadline
per-PR total latency target
release scan hard deadline
```

Order deadlines sensibly: total job duration must leave time for merging/reporting/gating, not scanners alone. If every task expires right as the CI job ends, there is no time left to **verify or publish completeness status**.

### 14.4. Retries Are Not Automatically Safe

Retrying a network blip makes sense. Retrying a path solver that always times out without changing budgets/heuristics merely adds cost. When CI retries a shard, guarantee:

- Artifacts from **two different commits/configs** never mix;
- Findings are not double-counted across attempts;
- An older attempt never **overwrites** a newer attempt's report;
- Failure reasons and attempt counts are logged;
- Retry budgets stay within host limits and quotas.

**Idempotent report ingestion** is an operational requirement, not an automatic feature of every analyzer.

## 15. Merging Multi-Worker Results Correctly

A sharded analysis run needs a **manifest of mandatory work**:

```text
scanRunId: R-2026-001
repository: example-repository
analyzedRevision: <exact-commit>
toolVersion: analyzer-x
ruleProfile: profile-v3
requiredShards: [web, core, persistence, generated-context]
completedShards: [web, core, persistence]
failedOrMissingShards: [generated-context]
```

Values are **illustrative**. If `generated-context` is a required shard and is missing, never merge findings from the three finished shards and return `PASS`.

### 15.1. Coverage Condition

Let \(R\) be the set of required targets and \(S_i\) be targets **validly analyzed** in shard \(i\). A minimum condition is:

\[
R \subseteq \bigcup_{i\in\mathrm{successful}} S_i.
\]

This covers **target presence**, without yet proving callees, source–sink paths, or summaries were completely handled. If interprocedural analysis needs shared context, also verify **the semantic validity of the partitioning**.

### 15.2. Result Merging Is Not a Semantic Join

Distinguish:

- **Semantic join** in data flow: merges abstract states for fixpoint computation, obeying lattice rules.
- **Report merge**: collects findings emitted by engines, normalizes locations, deduplicates per policy, and feeds dashboards.

Merging two SARIF files does not join two missing abstract-interpretation states. If neither shard saw the complete taint path across a boundary, report merging cannot synthesize the trace without a cross-boundary analyzer pass.

### 15.3. Finding Identity and Stability

When multiple workers analyze an overlapping context method, both may report it. Record:

```text
source tool + rule ID + rule pack
module / reporting target
primary location + method signature
path evidence / source-sink trace if relevant
producer fingerprint and run ID
```

**Never deduplicate solely by `file:line`**: a single line can hold both an SQL injection and a resource leak. Never treat two findings sharing a CWE as identical. When merging verified duplicates, preserve links to raw occurrences.

### 15.4. Stable Ordering and Reproducibility

When results stream back in task-completion order, list order can vary across runs despite identical finding sets. If systems key IDs by list index, baselines jitter.

Best practices:

1. Store **result identities independent of completion order**;
2. Sort results deterministically after merging (e.g., rule + path + position + fingerprint);
3. Bind reports to **commit, tool/model/profile versions, and scan run**;
4. Label partial results separately;
5. Compare **semantic findings** before comparing report file bytes.

**Stable report bytes** may require normalizing timestamps, IDs, and ordering—yet byte stability alone does not ensure correctness. For algorithms with widening/solver nondeterminism, test the semantic stability promised by the tool.

## 16. CI and Maven/Gradle: Avoiding Accidental Parallelism Multiplication

### 16.1. Gradle

Gradle can run tasks in parallel per config, and plugins/analyzers may maintain private worker pools. Flag validity and compatibility depend on **Gradle/plugin versions**; the command below illustrates one build-level option:

```bash
./gradlew --parallel --max-workers=2 check
```

`--max-workers=2` caps workers managed by Gradle's mechanism; **it does not automatically cap** child JVMs, scanner threads, container jobs, or runner services. `check` also runs only tasks configured and wired into the lifecycle.

Before increasing workers, measure:

- How much RAM the Gradle daemon and workers consume;
- Which analyzers spawn private subprocesses or thread pools;
- Whether task dependencies safely allow parallel execution;
- Whether generated sources and compiled classes are ready when scanners need them;
- Whether multiple tasks write into **the same report/cache directory**.

### 16.2. Maven

Some Maven builds use parallel project builds; under appropriate configurations, one might run:

```bash
mvn -T 2 verify
```

Yet plugins must be thread-safe for parallel module builds; plugins using global mutable state or shared report paths can crash or race. Furthermore, `verify` succeeding **does not prove analyzers were configured**.

**Important:** Never add parallel flags to production/CI builds merely because the syntax is accepted. Verify plugin thread safety, per-module output paths, and actual reports after upgrades.

### 16.3. CI Matrix

When sharding by module:

```text
job scan-web:         web module targets
job scan-core:        core module targets
job scan-persistence: persistence module targets
job aggregate:        verify 3 shards; merge; gate
```

A sound architecture guarantees:

1. All three jobs check out the **exact same analyzed commit or defined snapshot**;
2. Identical matching tool/rule/model/profile versions;
3. Complete dependency/callee contexts provided;
4. Each job emits its own **report and scan health**;
5. The aggregate job **fails/INCOMPLETE** if any required shard is missing;
6. Report uploads/gates bind to the exact commit, never mixing runs.

If security taint needs a global call graph that cannot be partitioned, **do not force per-module sharding** just to look parallel. Run whole-project rules on a larger dedicated runner while parallelizing local rules.

### 16.4. CI Caches Must Match Revision and Configuration

Caches for:

```text
dependency artifacts
compiler outputs
parsed source index
IR and call graph
method summaries
solver results
```

have **different invalidation sensitivities**. Content-addressed dependency caches can stay safe, whereas method summaries depend on rule/model versions, classpaths, source revisions, configs, and call contexts.

A global key like `"java-analysis-cache"` shared across all branches risks **reading stale results**. Use content hashes/versioned keys, verify integrity, and never count a cache hit as full coverage when runs were skipped.

## 17. Measurement: Optimizing Both Time and Detection Quality

### 17.1. Recommended Metric Suite

| Group | Metrics | Question |
| --- | --- | --- |
| **Latency** | End-to-end CI wall time, critical path, per-phase time | How long do PRs wait? |
| **Throughput** | Completed scans/hour, queue wait time | How many PRs do runners handle? |
| **CPU** | CPU utilization, CPU time, throttling, active threads | Is there oversubscription? |
| **RAM** | cgroup peak, RSS, JVM heap, GC pause, OOM | Is headroom enough when peaks overlap? |
| **I/O / disk** | Read/write throughput, temp dir size, I/O wait | Is disk/cache bottlenecking? |
| **Coverage** | Targets, methods, unresolved calls, skipped/timed-out units | What went unchecked? |
| **Correctness** | TP/FP/FN regression cases, invariant checks | Did parallel mode drop or inflate warnings? |
| **Reproducibility** | Finding sets across reruns, baseline stability | Do ordering/status fluctuate? |
| **Reliability** | Crash/OOM/retry rates, incomplete scans | Does CI meet reliability targets? |
| **Cost** | Runner-minutes, memory-seconds, cloud spend if any | Is speedup worth the cost? |

**Never set “fewer warnings” as the optimization target.** Bad partitioning or higher timeouts can lower finding counts because the analyzer failed to see real bugs.

### 17.2. Throughput and Total Cost

Using 4 runners to cut scan time in half can double total **runner-minutes**. Illustrative example:

```text
1 runner × 20 minutes = 20 runner-minutes
4 runners × 10 minutes = 40 runner-minutes
```

One PR waits 10 minutes instead of 20, yet billed compute doubles. When many PRs queue up, this cost also impacts fairness and capacity.

Never treat runner-minutes as the sole proxy for energy or dollar cost: instances vary in size/price, and cache/network/startup times differ.

### 17.3. Measure in the Right Environment

A 16-core laptop benchmark cannot predict a 4-vCPU quota container. Ensure:

- Identical commits and dependencies;
- Identical JDK, tool/rule/model/profile;
- Identical target scopes;
- Comparable warm/cold cache states;
- Identical container limits and background load;
- Multiple runs to quantify variance;
- Reporting complete scans, failures/timeouts, and finding diffs.

Never compute parallelism speedup by comparing a **cold-cache** run against a **warm-cache** run.

## 18. Designing a Controlled Tuning Experiment

Suppose selecting worker count for a Java scanner on an **8 vCPU / 12 GiB RAM** runner.

### 18.1. Hold Fixed

```text
Commit / source revision: fixed
JDK and compiler flags:   fixed
Analyzer and rule pack:   fixed
Classpath and model pack: fixed
Reporting targets:        fixed
Input cache state:        controlled/documented
Container quotas:         8 vCPU / 12 GiB
```

### 18.2. Vary Only One Variable

Run configurations \(p \in \{1,2,3,4,6,8\}\) workers on identical inputs. If the analyzer already uses internal threads, state clearly **at which tier `p` applies**; never write `p=8` ambiguously mixing eight JVMs with eight threads/JVM.

### 18.3. Illustrative Data Table (Not Real Measurements)

| Workers | Wall time | Peak memory | Scan health | Observation |
| ---: | ---: | ---: | --- | --- |
| 1 | 22 minutes | 4.0 GiB | COMPLETE | Baseline |
| 2 | 13 minutes | 6.0 GiB | COMPLETE | Good speedup |
| 3 | 10 minutes | 8.5 GiB | COMPLETE | Strong candidate |
| 4 | 9.5 minutes | 10.9 GiB | COMPLETE | Marginal gain, tight headroom |
| 6 | — | Hit 12 GiB | OOM/FAILED | Never treat as clean scan |
| 8 | — | Hit 12 GiB | OOM/FAILED | No valid speedup |

In this hypothetical table, **3 workers** is a strong candidate because it cuts latency substantially while keeping headroom. That does not mean always pick 3: if a security scan needs a 9-minute deadline, move to a larger runner, optimize algorithms/caches, or repartition work—do not force 6 workers onto a 12 GiB container.

### 18.4. Comparing Finding Sets

To verify parallel mode:

```text
Run 1 worker:  [F1, F2, F3, F4]  COMPLETE
Run 3 workers: [F1, F2, F3, F4]  COMPLETE
```

Matching finding sets on identical inputs is a good sign. If 3 workers emit only `[F1,F3]`, investigate:

- Did a shard time out or skip?
- Were there lost updates/data races?
- Did models/caches differ?
- Did fingerprinting/merging fail or overwrite outputs?
- Did the analyzer document different widening/scheduling approximations?

**Never assume F2/F4 were fixed** on the same commit. Explain every difference before enabling the new mode in a quality gate.

## 19. Characteristic Failure Modes of Parallelization

| Failure | Consequence | Control |
| --- | --- | --- |
| **OOM from overlapping JVM peaks** | Job fails or yields partial report | Memory budget/weighted admission, headroom, isolation |
| **CPU oversubscription** | Slower despite more workers | Cap across CI, build, analyzer; measure quotas/throttling |
| **Unbounded queue** | Coordinator OOMs before workers run | Bounded queues, backpressure, streaming |
| **Shared file/report paths** | Overwrites or corrupted JSON/SARIF | Separate outputs per shard/attempt, atomic publish |
| **Lost state updates** | Corrupt dataflow fixpoint causing FNs/FPs | Atomic joins, fair worklists, thread-safe analysis state |
| **Stale library summaries** | Wrong conclusions on new dependencies | Versioned cache keys and invalidation |
| **Cross-module cut** | Taint paths vanish | Shared context/compositional summaries or full-project scan |
| **Unbounded retries** | Retry storms, blown budgets | Bounded retry policy, backoff, circuit breakers |
| **Cancelled yet child keeps running** | Exceeds memory budget after retry | Process lifecycle tracking, confirmed termination |
| **Incomplete shards merged as complete** | False green quality gate | Required-shard manifest, completion validation |
| **Nondeterministic finding IDs** | Flaky baselines | Stable identities, sorting, occurrence matching |
| **CI uses wrong commit** | Findings linked to wrong code | Commit/digest/provenance validation |
| **Oversized logs/reports** | Heavy I/O and RAM spikes | Bounded output/retention, appropriate compression |
| **Thread-unsafe plugins** | Crashes, corrupt data, hard repro | Verify thread safety or process isolation |

### 19.1. False Positives from Overly Conservative Partitioning

Suppose shard A has the caller and shard B has the callee:

```java
static int safeLength(String raw) {
    String s = java.util.Objects.requireNonNullElse(raw, "x");
    return s.length();
}
```

If shard A lacks a model for `requireNonNullElse` and treats its return as `MAYBE_NULL`, it can emit a spurious NPE. Raising shard count and losing library summaries can **increase FPs**, even with unchanged rules.

### 19.2. False Negatives from Ignoring Callee Effects

```java
final class Box {
    String label;
}

interface Updater {
    void update(Box box);
}

static int afterUpdate(Box box, Updater updater) {
    java.util.Objects.requireNonNull(box);
    java.util.Objects.requireNonNull(box.label);
    updater.update(box);
    return box.label.length();
}
```

An implementation of `update` can set `box.label = null`. If an analyzer running in a shard lacks the callee and assumes `update` does not mutate the heap, it can miss a real NPE. **Fewer findings from severed analysis are not quality improvements.**

## 20. Strategies by Goal and CI Stage

### 20.1. IDE: Fast Yet Explicit About Limits

In the IDE, the goal is usually **fast feedback** on the active file/method. Use:

- Lightweight local rules and well-informed nullability checks;
- Properly invalidated local indices/caches;
- Incremental/demand-driven analysis;
- Background tasks with CPU/memory caps so the UI stays responsive.

Never equate `0 warnings` in an IDE scanning only open files with repository-wide safety. Heavy interprocedural taint can move to build/CI.

### 20.2. Local Build: Avoid Starving the Developer

Local builds may compile, run tests, and run static analysis concurrently. Scaling parallelism must consider laptop capacity plus RAM used by the IDE, browser, and Docker. In resource-constrained setups, **fewer workers and less RAM** often feel smoother than many workers thrashing swap.

### 20.3. PR CI: Timely Results with Sufficient Evidence

Suggested tiering:

```text
Fast PR checks:
    source style and low-cost correctness
    required scanner health
    selected security checks by risk

Deeper analysis:
    larger interprocedural taint and symbolic paths
    broad artifact/context coverage
    scheduled or release gate as required
```

If a security risk must be checked before merge, do not **push it to nightly and treat PR pass as sufficient**. Require deep scans on relevant changes/areas or enforce an organization-approved release blocking policy.

### 20.4. Full/Release Scan: Accurate Does Not Mean Fast

A full scan may need substantial memory and time to cover the whole-program call graph. Place it on larger runners, use caches/summaries, or run independent rules in parallel. Still:

1. Pin exact commits/artifacts;
2. Verify all required targets and models;
3. Save run manifests and completion statuses;
4. Enforce appropriate pre-release quality gates;
5. Never mix PR head reports with merge-result or release artifacts.

## 21. Scenario Exercises with Answers

### Exercise 1. Computing RAM Limit

A runner has 12 GiB RAM, reserving 3 GiB for overhead/headroom. Each worker uses at most 2.5 GiB additional RAM and merging needs 1 GiB.

**Question:** At most how many concurrent workers fit this budget model?

**Answer:** \(M_{\mathrm{available}}=12-3-1=8\) GiB. \(\lfloor 8/2.5\rfloor=3\) workers. This is an estimate; measure actual peaks since `-Xmx` and RSS differ, and respect host/container limits.

### Exercise 2. Oversubscription

An 8-vCPU host runs 3 CI jobs; each job runs 4 Gradle workers, each running a 2-CPU-thread analyzer.

**Question:** How high can structural concurrency climb? Will it definitely run faster?

**Answer:** Theoretical structural concurrency is \(3\times4\times2=24\) CPU-bound analysis thread equivalents, before GC/JIT and other steps. On 8 vCPUs this risks oversubscription; lower concurrency at some tier, and measure CPU quotas/throttling, RSS, and end-to-end time. More threads do not guarantee speed.

### Exercise 3. Amdahl

20% of scan time is serial; the rest parallelizes perfectly across 4 processors.

**Question:** What is the ideal maximum speedup?

**Answer:** \(1/(0.2+0.8/4)=2.5\). Overhead and I/O can reduce actual speedup further.

### Exercise 4. Critical Path

Compile takes 5 minutes; post-compile, two independent scanners take 6 and 11 minutes; merge takes 2 minutes.

**Question:** If both scanners run concurrently without resource contention, what is the minimum total time along this chain?

**Answer:** \(5+\max(6,11)+2=18\) minutes. Not \(5+6+11+2=24\) minutes, though real runs can exceed 18 due to contention and startup.

### Exercise 5. Sharding by File Count

Three shards each have 100 Java files yet finish in 30 seconds, 1 minute, and 12 minutes.

**Question:** Why is load unbalanced?

**Answer:** File count does not measure CFG/path/alias/solver complexity. Use historical runtimes, AST/CFG nodes, methods/call graphs, split heavy units when semantics allow, and use bounded dynamic queues to curb stragglers.

### Exercise 6. Cross-Module SQL Injection

HTTP source is in `web`, mapping in `core`, SQL sink in `persistence`. Each scanner shard sees only its own module's source.

**Question:** Does merging the three SARIF files synthesize the source–sink trace?

**Answer:** No. Report merging is not a semantic dataflow join. Either whole-program analysis or supported compositional summaries/context exchange is required; never sever the call graph without a replacement mechanism.

### Exercise 7. Lost Update in Nullability

Two predecessors into node J carry `NON_NULL` and `NULL`. Two workers overwrite node J's state without joining.

**Question:** What bug can occur?

**Answer:** True value at J is `MAYBE_NULL`. Overwriting can leave J at `NON_NULL`, causing an FN for NPE. Atomic joins, re-enqueuing successors, and sound convergence are needed; this race is a semantic error, not just timing noise.

### Exercise 8. Widening

A parallel abstract interpreter emits different warnings when changing schedulers; both scans complete.

**Question:** Can we conclude one scheduler has a data race?

**Answer:** Not yet. Widening and context/path bounds can make precision order-dependent even in sound implementations; a race or cache bug is also possible. Inspect algorithms, invariants, TP/FP regressions, convergence conditions, and engine stability documentation.

### Exercise 9. Memory Tokens

A scheduler has 8 tokens; a taint task costs 5, bug-pattern task 2, style task 1.

**Question:** Can all three run together? Can two taint tasks run together?

**Answer:** All three can run (\(5+2+1=8\) tokens) if estimates hold and CPU allows. Two taint tasks need 10 tokens so they cannot run together in an 8-token budget. Memory tokens are admission estimates, not replacements for container limits.

### Exercise 10. Task Exceeding Budget

A solver shard estimates 12 tokens while the scheduler has only 8.

**Question:** Should the task wait until the queue drains completely?

**Answer:** No; since 12 exceeds total capacity 8, waiting forever never succeeds. Detect infeasible requests and **split the task validly, adjust algorithms/budgets, or route to a higher-RAM runner**.

### Exercise 11. `Future.cancel` and External Processes

A Java coordinator cancels the `Future` of a job invoking an external analyzer, yet the JVM subprocess keeps running.

**Question:** Can the RAM reservation be released immediately?

**Answer:** Not while the child process remains alive using RAM. Manage, kill, and confirm process/container termination; otherwise new jobs can overcommit.

### Exercise 12. Partial Shards

A run requires modules A, B, C; A and B finish while C times out. A/B report `0 security findings`.

**Question:** Can the security gate PASS from the merged findings?

**Answer:** No if C is a required target. The scan is `INCOMPLETE`, with zero evidence from C. Re-run/adjust budgets or handle per formal policy; never merge as a full scan.

### Exercise 13. Heap Limits

Two analyzer JVMs each set `-Xmx3g` in a 6 GiB container.

**Question:** Is running concurrently guaranteed safe because total heap equals 6 GiB?

**Answer:** No. `-Xmx` excludes metaspace, thread stacks, native solver allocations, direct buffers, container overhead, etc. Keep headroom and monitor cgroup RSS/peaks; lower heaps, process counts, or move to a larger runner.

### Exercise 14. Stale Cache Version

A summary of `sanitize` from library v1 is reused for v2 after a dependency update.

**Question:** What is the consequence?

**Answer:** If behavior/contracts changed, stale summaries can cause FPs or FNs. Cache keys and invalidation must track library artifacts/versions, method descriptors, models/rules/configs, and related dependencies—never method names alone.

### Exercise 15. Order-Dependent Reports

Two runs on the same commit produce the same finding set yet in different order because workers finished differently. The dashboard derives IDs from list order.

**Question:** What must be fixed?

**Answer:** Use stable result identities/fingerprints and post-merge sorting; store run IDs separately. Never tie finding identity to completion order; compare sets/semantic evidence instead of raw list order.

### Exercise 16. Warm vs. Cold Benchmark

1 worker with cold cache takes 25 minutes; 4 workers with warm cache take 9 minutes.

**Question:** Can we claim parallelism speedup is \(25/9\)?

**Answer:** No. Caching also changed. Benchmark under identical cache conditions or run separate cold/warm experiments with identical commit/tools/models/scope across multiple trials.

### Exercise 17. Runner-Minutes

A scan uses 1 runner for 20 minutes or 4 runners for 10 minutes.

**Question:** Which is better?

**Answer:** Four runners cut latency from 20 to 10 minutes while raising consumption from 20 to 40 runner-minutes (on equivalent runners). Choice depends on SLAs, queue waits, cost, and throughput needs; no single choice fits every team.

### Exercise 18. Green IDE, CI Reports Taint

The IDE runs quick AST rules and shows zero security warnings. Nightly full scan catches a multi-module SQL injection.

**Question:** Is there a contradiction?

**Answer:** No. Both scans differ in scope, depth, and rules/profiles. IDE `0 warnings` never proves whole-project taint safety. Define when mandatory deep scans run before merge/release per risk policy.

### Exercise 19. OOM and Disappearing Findings

Increasing workers from 2 to 8 on the same commit drops findings from 40 to 12; logs show `OOMKilled` on two shards.

**Question:** Should we record 28 findings fixed?

**Answer:** No. The scan missed required parts; vanished findings reflect missing results. Mark `INCOMPLETE`, lower concurrency/adjust budgets, re-run, and compare under identical scope and revisions.

### Exercise 20. Evidence-Based Concurrency Selection

A pilot on an 8 vCPU / 12 GiB runner with 1, 2, 3, 4, 6 workers gives: 22 min/4 GiB, 13 min/6 GiB, 10 min/8.5 GiB, 9.5 min/10.9 GiB, then OOM at 6.

**Question:** Which initial setting should be chosen and what else needs verification?

**Answer:** Starting with 3 workers looks sensible: strong speedup with more headroom than 4. Verify across multiple runs, varying workloads, caches, GC, cgroup peaks, scan health, finding sets, and concurrent CI jobs on the host. Avoid 6 workers due to OOM.

## 22. Checklist Before Enabling Parallel Analysis in CI

1. **Property:** What does each rule group check; does it need interprocedural data flow or global state?
2. **DAG:** Are inputs, generated sources, compiles, extractions, and report merges truly independent?
3. **Partition:** Are reporting targets and analysis contexts separated; are cross-module source–sink paths preserved?
4. **Correctness:** Are shared abstract states, joins, worklists, fixpoints, and widening implemented and verified soundly?
5. **Thread/process safety:** Do plugins, parsers, solvers, and caches support concurrent execution?
6. **CPU quota:** Does combined worker count across CI/build/analyzers stay within usable CPUs?
7. **RAM peak:** Do heap + non-heap, coordinator, buffers, caches, GC, and headroom fit real limits?
8. **I/O/disk:** Do temp files, extraction databases, report artifacts, and shared caches have enough capacity/throughput?
9. **Admission:** Are bounded queues, backpressure, memory tokens, and over-budget task policies in place?
10. **Cancellation:** Are subprocesses/containers genuinely stopped, resources reclaimed, and `CANCELLED` recorded?
11. **Timeouts:** Are unfinished tasks marked `PARTIAL/UNKNOWN` instead of 0 findings?
12. **Completeness:** Is there a required-shard manifest verifying all mandatory targets?
13. **Report merge:** Are IDs stable, deduplication sound, and evidence/source–sink traces preserved?
14. **Reproducibility:** Are commit, JDK, analyzer/rule/model versions, and cache keys recorded?
15. **Baseline:** Are findings compared on identical scope; are shifts from models/scheduling identified?
16. **Metrics:** Are end-to-end latency, throughput, CPU throttling, cgroup peak memory, GC, I/O, and OOM measured?
17. **Regression:** Do positive and negative controls verify FPs/FNs, interprocedural paths, and exceptional paths?
18. **Gate:** Do incomplete or failed scans block or require review per policy?
19. **Rollout:** Were multiple concurrency levels piloted on real workloads with rollback ready?
20. **Governance:** Is there an owner for resource policies, upgrades, and precision/completeness trade-offs?

## 23. Summary

1. **Parallel analysis spans many tiers**: across tools, modules, files, rules, methods, CFG worklists, and CI jobs. Not all tiers are independent.
2. **Work, span, and critical path** bound speedup; adding workers never eliminates serial work and can increase overhead/GC/I/O.
3. **Resource costs are cumulative**: concurrent CPU, peak RAM, heap/non-heap, caches, disk, and subprocesses. Real limits may come from containers or shared hosts.
4. **Oversubscription** occurs when CI, Gradle/Maven, and analyzers each turn on parallelism; measure aggregate processes/threads rather than tweaking one flag.
5. **Module/file splitting** is safe only for suitable properties or with shared context/compositional summaries; report merging cannot reconstruct severed dataflow paths.
6. **Parallel worklists** require sound joins, synchronization, and convergence; lost updates directly create false negatives. Widening, cutoffs, and schedulers can also shift precision.
7. **Bounded queues and backpressure** protect coordinators; **weighted memory admission** prevents overlapping tasks that are too heavy, paired with real limits and monitoring.
8. **Timeouts, OOMs, crashes, and cancellations** must surface as transparent incomplete/failure states, never `0 findings` or fake `PASS` gates.
9. **Caching and report merging** need version/commit binding, stable finding identities, and accurate provenance, avoiding stale models or missing shards.
10. **Verified optimization** measures latency, throughput, peak resources, coverage, TP/FP/FN, and cross-run consistency together. Choose concurrency from real data, not “more workers is always better.”

**Conclusion:** Successful parallelization of Java static analysis is not merely shrinking runtime. It must preserve the **semantics of control flow, data flow, and abstract states**, while governing the **aggregate CPU, RAM, I/O, and time budget** of the entire build/CI pipeline. By partitioning according to true dependencies, capping concurrency intentionally, tracking scan completeness, and regression-testing finding quality across runs, teams can accelerate scans markedly without turning timeouts, stale caches, or severed data flows into an ungrounded “green” report.
