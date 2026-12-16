# Time, Memory Limits, and Handling Stopped Tasks

Static analysis of a Java program is not merely reading lines of code to match keywords. An analyzer may build an **AST**, **CFG**, and **call graph**, resolve names and types, track **data flow**, resource states, or heap aliases, or run a **fixed-point** calculation across thousands of methods. As codebase size, classpath, and analysis sensitivity grow, time and memory can become tighter constraints than emitting warnings itself.

Suppose a CI pipeline has a 20-minute budget for security analysis. After 19 minutes, a taint rule tracking data through multiple callbacks has still not finished; the system stops the task and writes a report file containing `0 findings`. If the dashboard checks only the finding count, the pipeline can show a green badge even though **critical dangerous paths were never completely checked**.

This lesson belongs to the **Analysis Optimization** chapter of module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. The goal is to understand and operate **time limits, memory limits, and task-stopping mechanisms** of Java static analysis tools—from algorithmic cost drivers and JVM/CI configuration to preserving complete analysis evidence and never turning timeouts, out-of-memory errors, or cancellations into clean results.

> **Core Message:** A task that **stops cleanly according to resource limits** has not necessarily **fulfilled its analysis obligations**. A `0 findings` result is trustworthy only within the **scope of rules and units successfully processed**, never over parts that went unanalyzed.

## Learning Objectives

After this lesson, you can:

1. Distinguish **wall-clock time, CPU time, heap, native memory, RSS, disk I/O, concurrency**, and limits at each level.
2. Explain why **path sensitivity, context sensitivity, call graphs, alias analysis, heap models, recursion, and fixed-point iteration** can consume heavy resources.
3. Recognize differences among `TIMEOUT`, `OUT_OF_MEMORY`, `CANCELLED`, `FAILED`, `SKIPPED`, `PARTIAL`, and a `COMPLETE` scan.
4. Set resource budgets with **headroom for compilation, serialization, upload, and report validation**, rather than setting only a job-wide timeout.
5. Track status per **(module, source set, file/class, rule)** so bugs are not missed when tasks stop early.
6. Analyze trade-offs among **speed optimization, memory usage, precision, and coverage** of an analyzer.
7. Apply Gradle/Maven/JVM configuration examples and controlled process management via Java `ProcessBuilder`.
8. Design quality gates and verification workflows that **never treat incomplete results as PASS**, while preserving findings discovered before stopping.

## 1. Why Can Static Analysis Be Resource-Intensive?

A rule such as “disallow empty `catch` blocks” can walk **AST nodes** and inspect each construct. On the very same codebase, a taint rule may need to:

- Identify entry points receiving untrusted data.
- Resolve polymorphic calls and build a call graph.
- Track assignments, parameters, return values, and object fields.
- Merge states across `if`, `switch`, loops, and exceptions.
- Build method summaries or iterate to a fixed point over call relationships.
- Check sanitizers, sources, and sinks for each rule.
- Retain traces detailed enough for users to understand the data-flow path.

Thus, **lines of code** are only one of many factors. Two projects both having 100,000 lines of Java can have vastly different analysis times if one has mostly independent methods while the other relies heavily on generics, callbacks, inheritance, reflection, and deep call chains.

### 1.1. Cost Depends on Algorithms and Models

| Component | Typically retained data | Why can it blow up? |
|---|---|---|
| Parser/AST | Syntax nodes, source ranges | Many files, complex syntax, AST caching |
| Symbol/type resolution | Symbol tables, hierarchies, type graphs | Large classpath, generics, many dependencies |
| CFG | Basic blocks, normal/exception edges | Branches, throws, `finally`, `synchronized` |
| Call graph | Call sites, possible callees | Polymorphic dispatch, callbacks, frameworks |
| Data-flow facts | States at each program point | Many variables, join points, rich domains |
| Points-to/aliasing | Reference → abstract object relations | Heap allocations, fields, context sensitivity |
| Taint traces | Sources, propagators, sinks, path evidence | Many sources/sinks and equivalent paths |
| Interprocedural summaries | Method/context behavior summaries | Many contexts and recursive cycles |

Not every analyzer constructs all of these structures. **Causes of memory/time growth must be verified on the specific tool and rule**, rather than guessed from a tool's name.

## 2. Measuring the Right Kind of Time: Wall-Clock, CPU, and Wait Time

**Wall-clock time** is real elapsed time from task start to finish, including I/O waits, scheduling, and GC pauses.

**CPU time** is CPU time spent executing instructions. With multiple threads, aggregated CPU time can **exceed wall-clock time** because cores execute concurrently.

Illustrative example:

```text
Wall-clock elapsed:    8 minutes
Aggregated CPU time:  23 minutes
Time waiting for I/O:  1 minute (may overlap other phases)
```

There is no contradiction: multiple workers use CPU simultaneously.

### 2.1. Why Does the Distinction Matter?

- **Wall-clock high, CPU low:** suspect disk/network waits, locks, GC, container throttling, or competing processes.
- **CPU high, wall-clock high:** suspect algorithmic complexity/sensitivity or high analysis volume.
- **Heavy GC, low throughput:** suspect heap pressure, high allocation rates, or misconfigured memory.
- **Very high I/O:** suspect repeated classpath/JAR reads, huge trace outputs, or slow disk caches.

Advice to “add CPU” makes sense only with evidence that CPU is the bottleneck. If an analyzer continuously reads/writes gigabytes of data, adding threads can worsen **I/O contention**.

## 3. Distinguishing Memory Types in a Java Environment

For JVM-based tools, looking solely at `-Xmx` is insufficient.

| Concept | Meaning | What to remember |
|---|---|---|
| **Java heap** | Region allocating most Java objects | Main cap typically set via `-Xmx` |
| **Metaspace** | Class metadata and related structures | Separate from Java heap |
| **Thread stacks** | Stacks of Java/native threads | Grows when spawning many workers/threads |
| **Direct/native buffers** | Off-heap memory or native library allocations | Out of RAM can happen even with free heap |
| **JIT/code cache, JVM internals** | Compiled code and JVM structures | Adds RAM overhead to the process |
| **RSS (resident set size)** | Physical memory pages in RAM per OS | Not identical to `-Xmx` |
| **Container memory limit** | Memory limit for container/cgroup | Covers all consumers, not just one heap |
| **Disk cache/temp/reports** | Not RAM, yet still a finite resource | Full disk also fails scans |

### 3.1. Example of an `-Xmx` Mistake

A runner has an 8 GiB RAM limit. Someone configures the analyzer with `-Xmx8g` assuming it has the full 8 GiB. In practice, the process also needs metaspace, thread stacks, native buffers, plus resources for the compiler, Gradle/Maven, and uploader. **The container can be killed before the heap even reaches its theoretical cap.**

Set `-Xmx` leaving **headroom for non-heap memory and concurrent processes**. There is no universal “70% of RAM” rule for every tool; measure peak RSS, GC, and real workloads.

### 3.2. Multiple Concurrent JVMs Exhaust RAM Even Faster

Suppose:

```text
Runner container limit:                  8 GiB
Build daemon heap target:               2 GiB
Static analyzer worker #1 heap target:  3 GiB
Static analyzer worker #2 heap target:  3 GiB
Native memory + threads + OS + caches:  >0 GiB
```

Total **heap targets** already equal 8 GiB. Running all three processes concurrently risks exceeding the limit even though each JVM believes its allocation is valid.

A rough budgeting principle:

\[
M_{\mathrm{required}}
\approx \sum_i
\left(M_{\mathrm{heap},i}
+M_{\mathrm{nonheap},i}\right)
+M_{\mathrm{other\ processes}}
+M_{\mathrm{reserve}}.
\]

This is an **operational estimate**, not an exact formula for RSS or virtual memory. What matters is measuring under peak load and controlling **how many workers run concurrently**.

## 4. Limit Levels: Job, Process, Module, Rule, and Operation

A workflow can have multiple nested timeouts:

```text
CI job: 30 minutes
  |
  +-- Checkout/dependency resolution: 3 minutes
  +-- Compile Java: 5 minutes
  +-- Analyzer process: max 16 minutes
  |      |
  |      +-- Module gateway: internal budget (if tool supports)
  |      +-- Module billing: internal budget (if tool supports)
  |      +-- Taint rule: per-rule budget (if tool supports)
  |
  +-- Export/validate report: 2 minutes
  +-- Upload + policy gate: 2 minutes
  +-- Reserve: 2 minutes
```

**All numbers are illustrative.** A tool may not support method/rule timeouts and may only allow stopping the whole process. In that case, design task splitting or external runner controls.

### 4.1. Deadlines Differ from Individual Timeouts

- **Timeout**: allows one operation to run for at most `D` from its start.
- **Deadline**: sets an absolute timestamp by which the entire workflow must finish.
- **Budget**: resources allocated to a phase/module/rule.
- **Grace period**: time reserved for controlled shutdown, flushing logs/reports, and cleanup.

If each step receives a 20-minute timeout inside a 30-minute job, chaining steps can blow past the job limit. **Pass remaining budget** down to downstream steps or budget the sum.

### 4.2. CI Timeouts Do Not Guarantee Valid Analyzer Reports

A job killed by the CI platform may have no chance to:

- Flush report output streams.
- Record total files/rules processed.
- Terminate child processes.
- Upload artifacts.
- Record `TIMED_OUT` status per rule.

Therefore configure an **internal timeout smaller than the hard job limit** to leave time to write status and upload evidence. Still, on abrupt OS/container kills, complete writes remain **unguaranteed**; external orchestration must recognize the failure state.

## 5. When Should Limits Be Set?

Time/memory limits serve several purposes:

1. **Protect shared CI runners** from runaway jobs or unbounded RAM usage.
2. **Keep feedback times** reasonable for IDEs and PRs.
3. **Allocate resources fairly** across modules, services, and analyzers.
4. **Preserve recoverability** when tasks hang or hit pathological inputs.
5. **Ensure diagnostic data exists** after an incomplete step.
6. **Make operations reproducible**, instead of running unpredictably until OOM.

Yet limits have a downside: if set too low, the analyzer repeatedly stops before checking dangerous paths. Choose limits based on **timing metrics, peak memory, coverage requirements, and rule risk**.

### 5.1. Operational Limits Do Not Prove Clean Code

A scan stopping after 5 minutes instead of 20 minutes may be **good for runner stability**, yet is insufficient to say security checks met policy. Ask two separate questions:

- “Did the task respect operational limits?”
- “Did the task fulfill its analysis obligations under policy?”

Answering “yes” to the first does not imply “yes” to the second.

## 6. Status Names Must Clearly Distinguish Termination Reasons

A practical state model:

| Status | Interpretation | Can treat as clean? |
|---|---|---|
| `NOT_STARTED` | Not started due to pipeline/config | No |
| `RUNNING` | Currently executing | No final conclusion yet |
| `COMPLETE` | Required scope processed per analyzer contract | Inspect findings/policy |
| `COMPLETE_WITH_FINDINGS` | Finished, findings present | Policy decides FAIL/PASS with exceptions |
| `TIMED_OUT` | Exceeded time limit before completion | **No** |
| `OUT_OF_MEMORY` | Exhausted heap/native/container memory | **No** |
| `CANCELLED` | Stopped by user, newer PR push, or scheduler | **No**, unless job is no longer a decision basis |
| `FAILED` | Parser, resolver, internal, or I/O error | No if affecting required scope |
| `PARTIAL` | Some results available, incomplete overall | **No** |
| `SKIPPED` | Module/rule did not run | No if within required scope |
| `CACHED_VALID` | Reused complete results with verified cache key | Potentially, when meeting policy and provenance |

**There is no single status vocabulary emitted by all Java tools.** This is a **suggested normalized model for a team's CI**, mapped from actual tool exit codes, logs, metadata, and completion manifests.

### 6.1. Especially Avoid Mixing `PARTIAL` with `COMPLETE`

An analyzer may have found 9 warnings in `api` and then timed out in `gateway`. Keeping those 9 warnings is helpful for remediation, yet you must report:

```text
Found findings:             9
Analysis status:      PARTIAL / TIMED_OUT
Required gateway scan:   NOT COMPLETE
Gate:                   INCOMPLETE
```

If all 9 warnings are fixed in the next run, you still cannot declare `gateway` clean while analysis keeps timing out there. Useful findings and completion **are two independent dimensions**.

## 7. Analyzer Timeouts Are Not Runtime Bugs in Analyzed Code

A tool timing out while scanning `OrderService.java` does not mean `OrderService` will hang at runtime.

Distinguish:

- **Analyzer timeout:** the code-inspection process exhausted its budget.
- **Application timeout:** an app request, transaction, or I/O call exceeded its runtime limit.
- **Real deadlock in application:** application threads cannot progress due to lock cycles.
- **Analyzer deadlock/hang:** a bug or contention inside the analysis tool itself.
- **Algorithmic blow-up:** the analyzer is actively working, yet the state space is too large.

Misdiagnosing this can lead teams to **modify unrelated application code** instead of fixing classpaths, rule complexity, or scan partitioning.

## 8. Why Can the Number of Analysis Paths Explode?

Consider a method with independent conditions:

```java
static int score(boolean a, boolean b, boolean c) {
    int result = 0;

    if (a) result += 1;
    if (b) result += 2;
    if (c) result += 4;

    return result;
}
```

If a technique **enumerates every path combination**, three independent conditions yield up to `2^3 = 8` true/false combinations. With 20 similar conditions, theoretical combinations reach:

\[
2^{20}=1\,048\,576.
\]

This is a **theoretical branch-combination estimate**, not a claim that an analyzer actually materializes a million paths. Data-flow analyses typically **join states**, apply abstractions, prune, or summarize to avoid full enumeration.

### 8.1. Choices That Raise Cost

| Choice | Benefit | Cost/risk |
|---|---|---|
| High path sensitivity | Reduces certain false positives on infeasible branches | Increases retained states/paths |
| Context sensitivity | Separates distinct callers | More method summaries/contexts |
| Field/object sensitivity | Tracks heap/aliasing more accurately | Larger points-to/state structures |
| Interprocedural analysis | Tracks flows across methods | Call graphs, recursion, and summaries |
| Rich abstract domains | Preserves variable relations, ranges, taint | Costlier transfer/join/fixpoint ops |
| Long trace retention | Easier to explain warnings | Larger memory and reports |

No “higher sensitivity is always better” rule exists. Choose per rule and criticality, then **measure precision, recall, and completion** on known fixtures.

## 9. Fixed Points, Loops, and Convergence

In data-flow analysis, many algorithms iterate equations over a CFG until abstract states stop changing.

For example, with fact sets:

\[
IN[n]=\bigvee_{p\in pred(n)}OUT[p],
\qquad
OUT[n]=F_n(IN[n]).
\]

`\(\bigvee\)` is the lattice/domain join operator. When loops exist:

```java
static int sumUpTo(int limit) {
    int sum = 0;
    for (int i = 0; i < limit; i++) {
        sum += i;
    }
    return sum;
}
```

Analyzers do not necessarily **execute every loop iteration** like the JVM. They can use intervals or other domains to find invariants at loop heads. Depending on the domain, keeping relational bounds on `i < limit` and `sum` can be much harder than inferring types alone.

### 9.1. Widening and Iteration Caps Are Not the Same

**Widening** is an abstract-interpretation technique that accelerates convergence of ascending chains in infinite-height domains. It may **sacrifice precision** to reach a stable point within a sound model.

For instance, an expanding interval might widen its upper bound to `+∞`; warning counts can rise due to the coarser abstraction.

**Hard iteration caps or timeouts** differ: stopping before reaching the convergence condition required by the method means the tool cannot claim results are **complete**. Some tools apply conservative fallbacks; others abort the rule. Know the semantics **of the specific implementation**.

### 9.2. When Can Optimizations Create False Negatives?

A pruning optimization can:

- **Drop unexplored paths:** a bug on that path goes unreported.
- **Use overly optimistic callee summaries:** dangerous data flows can be missed.
- **Exclude modules/entry points** from scope: rules never inspect them.
- **Emit only findings from a processed prefix:** partial results cannot represent the whole.

Conversely, **more conservative** abstractions preserving all feasible states may raise **false positives**, not necessarily false negatives. Read how each tool handles bounds instead of lumping all optimizations into one error category.

## 10. Call Graphs, Reflection, and Depth Cutoffs

An analyzer tracing from `web.Controller` to `SqlGateway` might traverse:

```text
HTTP controller
   -> application service
       -> repository abstraction
           -> adapter implementation
               -> SQL sink
```

Interprocedural analysis must select call targets, handle interfaces, inheritance, callbacks, and method summaries. For frameworks using reflection or dependency injection, an under-configured call graph may **miss actual implementations**.

### 10.1. Depth Cutoff Is a Semantic Decision

Suppose a rule follows at most 3 calls, while the sink sits 5 calls away from the source. Without a conservative summary for the truncated tail, a dangerous trace can vanish.

Therefore, when capping:

- `maxCallDepth`,
- `maxContexts`,
- `maxPaths`,
- `maxHeapObjects`,
- `maxTraceLength`,

check each setting's meaning in the tool and **how truncated tails are handled**. Some settings limit only **trace presentation**, not detection; others genuinely truncate the algorithm. Never infer semantics from property names without reading the documentation.

### 10.2. Taint Boundary Example

```java
static String fromHttp(String input) {
    return input;
}

static String forward(String value) {
    return fromHttp(value);
}

static String asSql(String owner) {
    return "SELECT id FROM accounts WHERE owner='" + owner + "'";
}
```

If `input` receives untrusted data and `asSql` flows into `Statement.executeQuery`, taint analysis must model **the propagation chain and sink**. Just because a tool in “quick mode” emits nothing does not make this chain safe.

**Note:** this snippet is an intentionally unsafe example for studying static analysis; production code should parameterize values via `PreparedStatement`.

## 11. Out-of-Memory Has Many Distinct Symptoms

In Java tools, running out of memory can manifest as:

1. JVM throws `java.lang.OutOfMemoryError: Java heap space`.
2. JVM fails to allocate metaspace, threads, or direct buffers.
3. Container/OS kills the process for exceeding its memory limit.
4. Process enters heavy GC thrashing, slows dramatically, or hits a timeout.
5. Gradle daemon or worker JVM vanishes, leaving only a connection-lost error.
6. Analyzer dies mid-report, leaving a truncated JSON/XML file.
7. Runner uploads the incomplete artifact anyway because it missed the failure.

**Never diagnose solely from a single exit code.** On some Linux/container environments, exit 137 may relate to SIGKILL and 143 to SIGTERM, yet shell/supervisors vary; cross-check **logs and orchestrator metadata**. Not every nonzero exit code is OOM, and not every exit code 0 means analysis completed.

### 11.1. Questions When Investigating OOM

- Was OOM in **Java heap**, **native memory**, or **container**?
- How many JVMs/processes and workers were running?
- What were peak RSS, heap occupancy, and GC pauses?
- Which module/rule was active when memory climbed?
- Is the classpath unusually large or are artifacts being parsed repeatedly?
- Are all traces/ASTs/call graphs kept in memory until the end?
- Are generated files, duplicate JARs, or source sets scanned multiple times?
- After failure, did the pipeline record `INCOMPLETE` and preserve logs?

Raising `-Xmx` is only one lever; **reducing concurrent workers** or fixing memory retention is often more effective.

## 12. Managing Concurrency: Adding Workers Can Slow Scans Down

An analyzer can parallelize across modules or files. Yet more workers mean:

- More ASTs/states/traces live simultaneously.
- More classpaths/caches accessed concurrently.
- Higher thread-stack and native overhead.
- Greater contention on I/O and memory bandwidth.
- Higher GC or scheduler overhead.
- Higher risk of being killed for exceeding total RAM.

Hypothetical example:

| Workers | Wall time | Peak RSS | Outcome |
|---:|---:|---:|---|
| 1 | 24 minutes | 3.2 GiB | COMPLETE |
| 2 | 14 minutes | 5.4 GiB | COMPLETE |
| 4 | 12 minutes | 8.7 GiB | OOM under 8 GiB container |

**Figures illustrate the trade-off only.** Depending on the tool, ideal worker counts vary widely. Choose by benchmarking on the **actual CI runner** and representative modules.

### 12.1. Budget Total Resources Rather Than a Single Process

If CI runs:

```text
compile + unit tests + analyzer A + analyzer B
```

concurrently, peak resources can exceed running sequentially:

```text
compile -> tests -> analyzer A -> analyzer B
```

Yet sequential execution can raise wall time. Test **intentional pipeline staging**, rather than defaulting to maximum parallelism or strict serialization.

## 13. Do Not Disable Critical Rules Just to Cut Time

An easy way to speed up scans is disabling heavy taint rules. That can cut runtime from 20 to 4 minutes, yet also **eliminates all detection** of source-to-sink paths for those rules.

A sound policy distinguishes:

- **Mandatory rules:** must complete, e.g., policy-critical security rules.
- **Deferrable rules:** style/maintainability, runnable on schedules or gating only new findings.
- **Scoped rules:** e.g., test-structure checks in `src/test/java`.
- **Approved exemptions:** narrow scope with compensating controls.

Optimization is not merely making CI fastest; it is balancing **time, RAM, coverage, precision, and operability** while meeting committed checking properties.

### 13.1. Prioritize by Risk, Not Directory Names Alone

A config to “skip everything in `legacy/**`” may be faster, yet legacy code can still handle real production transactions. Folder names do not prove a module carries no risk.

When partitioning scope, explicitly identify **entry points, sinks, released artifacts, and impact**, then mandate full scans where required.

## 14. Partial Results: Keep Findings, Never Mark Complete

An analyzer may discover 12 findings before stopping. Those findings are valuable for review; never discard them just because a later phase timed out. Neither should the status become PASS.

Example:

```text
Analyzer: taint-check
Target modules: api, gateway, billing
Finished: api
Partially processed: gateway
Not started: billing

Raw findings before stop: 12
Stop reason: WALL_TIMEOUT
Final analysis status: INCOMPLETE
Findings retained: 12, labeled PARTIAL_RUN
```

A good dashboard displays **both the 12 findings and the incomplete reason**. If a finding is critical, CI can mark `FINDINGS_PRESENT + INCOMPLETE`; developers can fix visible issues immediately while tooling engineers fix scan completion.

### 14.1. Half-Written Reports May Fail to Parse

If an analyzer is writing JSON/SARIF and gets killed mid-stream, the file may be malformed. In that case:

- Never convert a malformed file into `results: []`.
- Save logs and error status for investigation.
- Write to a temp file and **rename/commit the artifact only after completion** if supported.
- Upload as a complete report only after validation.
- If valid partial results were flushed separately, save them with a **PARTIAL** label, never promoting them to an official complete report.

**Valid JSON/SARIF syntax does not prove scan completion**; yet invalid syntax is a clear signal that must be handled before using the file as evidence.

## 15. Per-Unit and Per-Rule Status Model

To verify coverage, define:

- `E`: set of **required units** per policy, e.g., `(module, sourceSet, classOrFile, ruleId)`.
- `A`: set of units **proven successfully processed**.
- `U=E\setminus A`: set of units lacking complete results.

The completion condition is:

\[
U=\varnothing.
\]

For `|E|>0`, execution coverage is:

\[
C_{\mathrm{execution}}=
\frac{|E\cap A|}{|E|}\times100\%.
\]

**The denominator must come from an inventory independent** of the analyzer's own filters; otherwise an accidentally excluded module can make the tool report “100% of what it saw.”

### 15.1. Quantitative Example

A policy requires 180 `(class, rule)` pairs to be checked:

```text
Expected required pairs:      180
Successfully analyzed:        150
Timed out:                     18
Skipped unexpectedly:          12

Reported findings:             0
Completion coverage:        83.33%
Gate:                   INCOMPLETE
```

Calculation:

\[
C_{\mathrm{execution}}=\frac{150}{180}\times100\%\approx83.33\%.
\]

Never call these 180 pairs clean merely because **150 pairs yielded no findings**.

### 15.2. Parsing a File Does Not Mean Every Rule Completed

Suppose `AuthFilter.java` parsed cleanly and ran 5 rules, while the 6th taint rule timed out. Counting only parsed files would count that file as **falsely complete**.

Track status per:

```text
(artifact/build, module, sourceSet, classOrFile, ruleId)
```

For interprocedural analysis, also record preconditions like **entry-point/call-graph scope, classpath, and summary completeness**, since one rule's status can depend on many files.

## 16. What Fields Should a Trustworthy Manifest Contain?

Illustrative JSON for an operational report:

```json
{
  "commit": "example-commit-123",
  "buildId": "ci-2048",
  "analyzer": {
    "name": "ExampleJavaTaint",
    "version": "1.2.0",
    "rulesetHash": "example-hash"
  },
  "scope": {
    "requiredUnits": 180,
    "approvedExclusions": 0,
    "successfullyAnalyzedUnits": 150,
    "unexpectedlySkippedUnits": 12,
    "timedOutUnits": 18
  },
  "resources": {
    "wallTimeSeconds": 900,
    "peakResidentMemoryMiB": 6180
  },
  "analysisStatus": "INCOMPLETE",
  "findings": [],
  "reportStatus": "PARTIAL"
}
```

This is a **custom illustrative schema**, not SARIF or the official JSON schema of any specific tool.

A real manifest should also capture:

- Tool invocation/config hash and exit code with tool-specific interpretation.
- Classpath, JDK/compiler target, environment/container limits.
- Processed file/class/rule sets or a traceable reference to the detailed list.
- Start/end timestamps and cancellation reasons.
- Parse errors, unresolved dependencies, timeouts/OOMs.
- Partial report path/checksum and upload status.
- Expected inventory with approved policy exceptions.
- Counts of raw, suppressed, baselined, new, and unaccepted findings.

If a process is killed too abruptly to write a manifest, **the orchestrator/CI wrapper** must record `INCOMPLETE` based on the very absence of a valid completion marker.

## 17. Designing a “Completion Marker” to Prevent False Green Reports

One operational pattern accepts results only after all completion conditions are verified. For example:

```text
run-2026-12-14/
  analyzer.log
  findings.partial.json
  manifest.partial.json
  findings.final.sarif
  manifest.final.json
```

This is an **illustrative artifact naming layout**, not a request to create files outside the scope of this lesson.

Convention:

1. At startup, status is `RUNNING` with **no COMPLETE marker**.
2. The analyzer may write logs and partial findings.
3. On exit, a validator checks schema, unit counts, rule statuses, and provenance.
4. Only when all pass is a `COMPLETE` record or verified final manifest created.
5. If the process crashes, times out, or CI is cancelled, the final marker **does not exist**, and the gate is `INCOMPLETE`.
6. Never infer completion merely because a `report.sarif` file exists.

### 17.1. Atomic Writes Solve Part, Not All, of the Problem

Writing to a temp file and renaming after validation prevents consumers from reading truncated files. Yet if the analyzer **skipped a module** from the start, the report can still be valid syntax and get renamed.

Hence **file integrity** and **analysis completeness** must be verified separately.

## 18. Java `ProcessBuilder`: Managing an Analyzer Process with Timeouts

Sometimes an internal application must invoke an analyzer CLI as a **child process**. Java provides `ProcessBuilder` and `Process.waitFor(timeout, unit)` to bound wait time.

The Java 17 example below uses a `List<String>` command and redirects stdout/stderr to a log file to avoid blocking when output pipes fill up. It distinguishes **process exited** from **scan PASSED**.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.List;
import java.util.concurrent.TimeUnit;

public final class AnalyzerProcessRunner {
    private AnalyzerProcessRunner() {}

    public enum Outcome {
        EXITED,
        TIMED_OUT
    }

    public record ProcessOutcome(
            Outcome outcome,
            Integer exitCode,
            long elapsedMillis,
            Path logFile) {
    }

    public static ProcessOutcome run(
            List<String> command,
            Path workingDirectory,
            Path logFile,
            Duration budget)
            throws IOException, InterruptedException {

        if (command.isEmpty()) {
            throw new IllegalArgumentException("Empty command");
        }
        if (budget.isZero() || budget.isNegative()) {
            throw new IllegalArgumentException("Budget must be positive");
        }

        Path parent = logFile.toAbsolutePath().getParent();
        if (parent != null) {
            Files.createDirectories(parent);
        }

        ProcessBuilder builder = new ProcessBuilder(command);
        builder.directory(workingDirectory.toFile());
        builder.redirectErrorStream(true);
        builder.redirectOutput(ProcessBuilder.Redirect.to(logFile.toFile()));

        long started = System.nanoTime();
        Process process = builder.start();

        try {
            boolean exited = process.waitFor(
                    budget.toMillis(), TimeUnit.MILLISECONDS);

            if (!exited) {
                process.destroy(); // Request graceful termination.
                if (!process.waitFor(3, TimeUnit.SECONDS)) {
                    process.destroyForcibly();
                    process.waitFor(); // Reap child process.
                }
                return new ProcessOutcome(
                        Outcome.TIMED_OUT,
                        null,
                        TimeUnit.NANOSECONDS.toMillis(
                                System.nanoTime() - started),
                        logFile);
            }

            return new ProcessOutcome(
                    Outcome.EXITED,
                    process.exitValue(),
                    TimeUnit.NANOSECONDS.toMillis(
                            System.nanoTime() - started),
                    logFile);
        } catch (InterruptedException interrupted) {
            process.destroyForcibly();
            Thread.currentThread().interrupt();
            throw interrupted;
        }
    }
}
```

**Key Learning Points:**

- `waitFor(timeout, unit)` returns `false` if the child **has not exited** within the timeout; it does not stop the child itself.
- `destroy()` requests process termination; if it fails to exit within the grace period, `destroyForcibly()` escalates.
- `redirectErrorStream(true)` paired with `redirectOutput` prevents deadlocks when no thread drains output pipes.
- `System.nanoTime()` is suited for measuring **elapsed time** within a process, not wall-clock calendar time.
- If the caller thread is interrupted, clean up the child, **restore the interrupt flag**, and propagate for the caller to handle.
- `Outcome.EXITED` means only that the child exited, **not PASS**; interpret exit codes and reports according to the analyzer.

### 18.1. Limitations of the Example

This is a **pattern illustrating single-process control**, not a complete production supervision system:

- If the child spawns **multiple descendant processes**, calling `destroy()` on the direct child does not guarantee all descendants stop.
- I/O errors can occur before launching or while writing logs.
- If the runner JVM is killed abruptly, Java cleanup may not run.
- Log retention/redaction policies are needed if logs contain sensitive info.
- Stronger budget validation is needed if `Duration` is tiny or overflows millis.
- Some analyzers have dedicated graceful-shutdown protocols; prefer those when available.

Real CI systems should also rely on **process groups, container/job supervision, and platform cancellation mechanisms**.

## 19. Do Not Map Every Exit Code to PASS/FAIL with One Formula

Different Java tools follow different exit-code conventions. For example:

- One CLI returns nonzero **when findings exceed a threshold**.
- Another CLI returns zero even with findings and writes only to a report.
- Compilers return nonzero on compilation errors.
- A plugin may throw an exception or fail the build due to policy.
- OS/containers may terminate a process without returning a normal exit code to wrappers.

Therefore, mappers must know **tool/version/config** and interpret accordingly:

```text
processExit = 0
    does NOT automatically imply COMPLETE
    does NOT automatically imply no findings

processExit != 0
    could be FINDINGS_OVER_POLICY
    or INTERNAL_ERROR
    or OOM / KILLED / TIMEOUT
    or MISCONFIGURATION
```

### 19.1. Minimum Rules

A PASS verdict should require:

1. Process exited validly or cache is trustworthy.
2. Report was generated and passes schema/parsing validation.
3. Analyzer/rule config/commit/artifacts match.
4. Required scope was completely analyzed.
5. Parse errors, unresolved dependencies, OOM, and timeouts did not affect mandatory rules.
6. Findings, baselines, and suppressions were applied per policy.

If any mandatory condition is missing, emit **INCOMPLETE or explained FAIL**, never silently converting to clean.

## 20. Gradle: Tuning Workers and JVM Memory Deliberately

For Gradle Java projects, **Gradle daemon** resources can be configured in `gradle.properties`:

```properties
# Reference example; tune for actual runner capacity.
org.gradle.jvmargs=-Xmx3g -XX:MaxMetaspaceSize=512m
org.gradle.workers.max=2
```

Or adjust concurrency for a single invocation:

```bash
./gradlew --no-daemon --max-workers=2 check
```

**These settings do not automatically apply to every JVM forked by analysis plugins.** Some plugins run inside the Gradle daemon, some fork worker JVMs, and some invoke standalone executables. Inspect the plugin's architecture and configure heap **on the process that actually runs the analyzer**.

### 20.1. Diagnostic Scenario

Suppose the Gradle daemon uses a `3 GiB` heap while PMD or SpotBugs forks a separate worker. If that worker hits OOM, increasing `org.gradle.jvmargs` may not fix it, because the **worker JVM's** memory cap is the bottleneck.

Verify:

- Which tasks show `NO-SOURCE`, `SKIPPED`, `FAILED`, or `FROM-CACHE`.
- Whether the analyzer runs in the daemon or a forked process.
- Whether module and source-set scopes are accurate.
- Heap/RSS and GC of the **exact analyzer process**.
- Whether container limits cover all concurrent processes combined.
- Whether reports and manifests complete after tasks run.

### 20.2. Caching and `UP-TO-DATE`

`UP-TO-DATE` or `FROM-CACHE` tasks are not inherently wrong. Yet accept them only when cache keys and metadata ensure results **match the same tool/ruleset, classpath, source/bytecode, Java version, and key config inputs**.

If taint rules or method summaries changed while caches keep returning old reports, a “super-fast scan” may simply mean **the new check never ran**. Audit cache invalidation before accepting reused outputs as valid.

## 21. Maven: Distinguish Maven's JVM from Analyzer Plugins

With Maven, the JVM running Maven can be configured via environment variables such as `MAVEN_OPTS` (assignment syntax varies by OS/shell):

```bash
# Illustrated in POSIX shell; adapt to your environment.
MAVEN_OPTS="-Xmx3g" mvn -B -ntp verify
```

This **does not guarantee** forked Java processes launched by plugins receive the same heap. PMD, SpotBugs, or other plugins may expose their own settings for forking, Java executable, reports, and task budgets.

### 21.1. `verify` Does Not Automatically Mean All Analyzers Ran

A project may declare the PMD plugin without binding it to the lifecycle; a module may disable checks via a profile; a heavy analyzer may run only in release jobs. Check:

- Which plugin/goals actually executed.
- Active reactor modules and profiles.
- Whether tasks/goals were skipped or had no inputs.
- Which reports were generated and for which commit/goal/version.
- Whether analyzer errors are masked or ignored by build config.

If `mvn verify` runs faster than usual because an analyzer was never triggered, that is not an algorithmic speedup.

## 22. CI Timeouts: Set Limits While Preserving Accurate Status

Some CI platforms support **job-level timeouts**. Illustrative GitHub Actions example:

```yaml
name: Java Static Analysis
on:
  pull_request:

jobs:
  analyze:
    runs-on: ubuntu-latest
    timeout-minutes: 30
    steps:
      - uses: actions/checkout@v4
      - name: Build and configured checks
        run: ./gradlew --no-daemon --max-workers=2 check
      - name: Archive reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: analysis-reports
          path: build/reports/
          if-no-files-found: warn
```

This workflow **illustrates only job limits and report archiving**; verify project setup, action versions, report paths, permissions, and actual analyzer integration. `check` runs only tasks configured in the build; job `timeout-minutes` **does not replace completeness checks**.

**Note:** `if: always()` helps artifact steps run in certain failures, yet does not guarantee a job killed by a hard timeout finishes uploading. When a job times out or cancels, the uploader may not run or finish. An external CI service must detect the **missing final report** and record `INCOMPLETE`.

### 22.1. Reserve Time for Reporting

In a 30-minute job, do not give all 30 minutes to the scanner before exporting/uploading. Example budget:

| Phase | Illustrative budget |
|---|---:|
| Checkout, dependencies | 3 minutes |
| Required compile/tests | 6 minutes |
| Static analysis | 16 minutes |
| Validate/export/upload | 3 minutes |
| Reserve | 2 minutes |
| **Total** | **30 minutes** |

These are **planning estimates**, to be adjusted from p90/p95 wall times and runner variance. Reporting budgets will not help if the analyzer produces partial outputs without writing status during cleanup.

## 23. Cancellation When a PR Is Superseded or Stopped by User

CI may cancel a scan for commit `C1` when a developer pushes `C2`. That sensibly avoids wasting compute on obsolete results. Still, preserve the relationship:

```text
C1 scan -> CANCELLED (superseded by C2)
C2 scan -> RUNNING / COMPLETE / ...
```

Never use `C1`'s partial report to certify `C2` clean. Never assume “cancelled `C1` scan counts as PASS because it's obsolete”; it is simply **no longer decision evidence for `C2`**.

### 23.1. Propagate Cancellation Properly

When an orchestrator cancels a task:

1. Record the **reason** and commit/build ID.
2. Send a controlled stop signal where supported.
3. Terminate child processes and descendants where possible.
4. Close or mark reports partial.
5. Release runner/lock/temp resources.
6. Never publish a fake completion marker.
7. Ensure the new job runs on sources/artifacts of the new commit.

If a task is writing findings, cancellation state should live **outside the process that might be killed**.

## 24. Optimizing Scope Without Missing High-Risk Regions

Instead of dropping entire modules, partition work purposefully:

| Option | Benefit | Safety condition |
|---|---|---|
| Split scans by module | Isolates failures and bounds resources | Every required module has a run/manifest |
| Split by rule group | Easy per-group budgeting | Do not drop critical rules when another task times out |
| Run quick scan on PRs | Fast feedback | Explicitly note partial scope; enforce full gate at right stage |
| Run full scan periodically/at release | Comprehensive coverage | Do not use stale reports in place of release policy |
| Cache summaries/IR | Cuts recomputation | Invalidate accurately when code/dependencies/models change |
| Prioritize high-risk entry/sinks | Focuses budget | Explicit coverage policy; never assume rest is clean |
| Limit displayed trace length | Reduces report/memory size | Confirm **detection** isn't lost, only display detail |
| Reduce concurrency | Lowers peak RAM | Re-measure wall time and latency |
| Upgrade runner RAM/CPU | Handles real workloads | Avoid masking memory leaks or algorithmic bugs |

A pipeline may allow a lightweight **PR advisory scan** and a full **release security gate**, provided each is named accurately with its conditions. Never present a changed-file `quick scan` as certifying the entire dependency graph, heap states, and security sinks of a release.

### 24.1. Interprocedural Analysis Easily Breaks When Split by File

If a taint source lives in `web` and the sink in `persistence`, running two isolated scanners without method summaries or cross-module linking may **miss the source-to-sink path**.

Thus, when splitting modules, choose one of these per tool capabilities:

- Keep the whole call graph/IR and distribute work while preserving links.
- Generate and consume method summaries with complete contracts.
- Form analysis units around **entry points/sinks**, not just directories.
- Run a whole-application security scan at mandatory gates.

**Splitting tasks to save RAM must never silently sever data dependencies needed to detect bugs.**

## 25. Caching, Incremental Analysis, and Stale-Result Risks

Incremental analysis tries to recompute only parts affected by changes. A reliable cache must know what invalidates a result:

- Source/bytecode hashes of the class and relevant callees.
- Method signatures, fields/annotations/contracts.
- Classpath, dependency versions, and toolchain.
- Rulesets, rule properties, and sanitizer/source/sink models.
- Call-graph/entry-point config, object/field sensitivity.
- Tool and plugin versions.
- Suppressions/baseline/config paths.
- Generated sources and artifact build IDs.

### 25.1. Cache Bug Example from Sanitizer Change

```java
static String sanitize(String input) {
    return input; // Does not actually sanitize.
}
```

Suppose the old `sanitize` stripped special characters per contract, while the new version returns input unchanged. If the analyzer reuses the **old summary** from cache, it may still treat data reaching an SQL sink as sanitized and **miss SQL injection**.

Do not conclude “the analyzer ran super fast” means proper optimization without verifying **dependency invalidation**.

### 25.2. Cache Hits Must Also Carry Provenance

A cached run can achieve `COMPLETE` **only when**:

1. Cache keys include all necessary inputs.
2. Reused reports/summaries match the exact versions.
3. Required scope did not change.
4. Affected modules/callees were invalidated.
5. No cache corruption or missing artifacts occurred.
6. The gate reads the current run's report/manifest.

If these conditions are unproven, the proper status is **UNKNOWN/INCOMPLETE**, never default PASS.

## 26. Procedure for Investigating a Slow or Failed Scan

An ordered diagnostic workflow:

1. **Identify the symptom:** timeout, OOM, CPU saturation, I/O wait, parser error, hang, or scheduler cancellation?
2. **Pin run provenance:** commit, modules, analyzer, version, ruleset, classpath, JDK, runner image, RAM/CPU.
3. **Verify scope:** expected vs. actual files/classes/rules.
4. **Measure resources:** elapsed, CPU time, peak RSS, heap/GC, threads, disk/temp/report size.
5. **Locate hot phases:** parsing, call graph, points-to, fixpoint, trace serialization, or upload.
6. **Form hypotheses:** duplicate classpath, heavy rules, excess workers, retention leaks, pathological inputs, cache misses.
7. **Change one variable at a time** on identical workload and reporting.
8. **Compare coverage/findings/precision** before–after, not just speed.
9. **Deploy to CI** with sufficient timeout and memory headroom.
10. **Monitor across multiple runs** to catch regressions rather than concluding from a single run.

### 26.1. Distinguishing GC Thrashing from Heavy Algorithms

If CPU is dominated by GC while heap stays near full, tuning memory or object retention can help. If heap is stable yet one rule burns CPU across many contexts, investigate algorithmic sensitivity or unit splitting.

**Do not blindly raise heap on every failure**: extra memory may reduce GC briefly, yet an unbounded state-retention bug will still hit the new ceiling. Inspect profiles, not just `-Xmx`.

## 27. Effective Benchmarks Must Preserve Equivalence

Suppose comparing two configurations:

```text
A: 4 workers, 4 GiB heap, 15-minute timeout
B: 2 workers, 4 GiB heap, 20-minute timeout
```

If B finishes and A hits OOM, you cannot compare “A returned a report after 8 minutes” vs. “B after 17 minutes” and claim A is faster. **A never finished.**

A reliable benchmark requires:

- Identical commit/source/bytecode and classpath.
- Identical ruleset, entry points, and source/sink/contract models.
- Identical required scope, or explicitly documented differences.
- Identical environmental limits or controlled parameter changes.
- Measurements of wall time, CPU time, peak RSS, GC, I/O, and report size.
- Comparison of findings/traces and coverage.
- Multiple runs capturing warm-cache, cold-cache, and jitter variance.
- Counts of timeouts/OOMs/skips.

### 27.1. Illustrative Metrics

| Configuration | P95 wall time | Peak RSS | Completion | Findings |
|---|---:|---:|---|---:|
| A | Undefined due to timeout | 7.6 GiB | 75% | 11 partial |
| B | 18 minutes | 5.3 GiB | 100% | 15 |
| C | 12 minutes | 6.2 GiB | 100% | 15 |

Since A fails required coverage, it **is not an equal candidate** despite stopping sooner. B and C can then be compared on CPU cost, runner cost, and stability.

## 28. Status Table and Retry Policy

Retries help with **transient resource failures**, but are not a silver bullet.

| Stop reason | Retryable? | Key condition |
|---|---|---|
| Runner preempted | Yes, on same commit or replacement job | Never accept partial as PASS |
| Timeout from CI load | Potentially, with suitable limits/runner | Measure and log root cause |
| OOM from concurrency | Potentially after reducing workers or raising RAM | Do not mask leaks or dropped rules |
| Parser lacks Java syntax support | Retrying as-is is usually futile | Upgrade tool / fix compatibility |
| Missing classpath | Retry after fixing inputs/config | Never treat missing callees as safe |
| Cancelled due to new commit | Re-run on **new commit** | Never publish old commit's report |
| Rule too deep | Needs optimization/custom model or higher budget | Re-compare precision/recall/completeness |

### 28.1. Bounded Retries

Do not endlessly retry a heavy rule with the exact same inputs and memory cap. A sound policy specifies:

1. At most an approved number of retries.
2. Log each attempt with run ID and cause.
3. Use backoff for infrastructure errors.
4. Never overwrite a complete report with a partial retry attempt.
5. If still insufficient, gate `INCOMPLETE` and file an incident/tooling item.

Not every analyzer supports **resuming from checkpoints**. Without it, “retry” usually means **re-running from scratch** or via cache, whose cost must be accounted for.

## 29. Boundary with Conservative Abstract-Analysis Results

Some systems can proceed safely under missing info by **widening the set of possible states**. For example, when a callee result is unknown, nullness analysis assigns `MAYBE_NULL` instead of `NON_NULL`.

This conservative approach can **increase false positives** while helping rules avoid missing real behaviors, **when models and soundness reasoning hold**.

By contrast, “ran out of time so return `NON_NULL` to cut noise” is an **optimistic assumption** that can miss NPEs. Distinguish:

- **Principled conservative fallback:** can still yield sound results within its stated premises and scope.
- **Unbounded partial/cutoff:** cannot claim the rule completed.
- **Heuristic detectors:** prioritize usefulness, accepting FPs/FNs; measure on labeled benchmarks.

**There is no rule saying every timeout invalidates all outputs.** Findings already emitted before timeout may be real bugs. Yet policy must never infer that **uninspected code has zero bugs**.

## 30. Risk Classification by Code Area and Rule

When resource budgets are genuinely tight, build a **priority matrix**:

| Area/rule | Risk if unscanned | Governance recommendation |
|---|---|---|
| Authentication/authorization | Missed access-control flaws | Prioritize completion; gate or require compensating review |
| Taint to SQL/command/path sinks | Missed injections | Preserve source-to-sink scope; timeout = incomplete |
| Resources/locks in core services | Leaks/deadlocks on rare paths | Run rules supporting exceptional flow |
| Money/transaction processing | Corrupt state, data loss | Dedicated coverage and integration tests |
| Style/formatting | Maintenance cost, not necessarily runtime bugs | Runnable faster or on separate cadence |
| Generated code | May still execute in production | Separate style policy from security policy |
| Test fixtures | Some production rules unneeded | Do not exclude all tests if rules require them |
| Legacy production | Still serves live traffic | Never skip merely because it is “legacy” |

If a critical rule cannot finish under current limits, the remedy is **raising budgets, splitting tasks validly, improving models, switching tools, or compensating reviews** per policy—never silently reporting `0 critical findings`.

## 31. Quality Gates: Time, Memory, and Findings Are Three Independent Axes

A gate must check **completeness**, **violation findings**, and **operational status**.

```text
[Commit + policy + expected inventory]
                  |
                  v
    [Analyzer started with correct inputs?]
             /                \
           no                 yes
           |                   |
      INCOMPLETE       [Stopped or errored?]
                         /         \
                       yes         no
                        |           |
                   INCOMPLETE   [Coverage full?]
                                  /      \
                                 no      yes
                                 |        |
                             INCOMPLETE [Findings]
                                         |
                                Policy violation?
                                   /        \
                                  yes       no
                                   |         |
                                  FAIL      PASS
```

If a run both finds a critical bug and times out, the report should record:

```text
analysisComplete: false
findingsPresent: true
criticalFindings: 1
stopReason: TIMEOUT
gate: INCOMPLETE_WITH_FINDINGS
```

**Never let an incomplete status erase discovered findings** or flip to PASS. Some systems label this `FAIL_AND_INCOMPLETE`; exact naming matters less than preserving all evidence.

### 31.1. Gate Pseudocode

```text
function evaluate(run, report, inventory, policy):
    if not run.started:
        return INCOMPLETE("Analyzer not started")

    if not report.isValidOrCurrent:
        return INCOMPLETE("Missing, invalid or stale report")

    if not sameCommitRulesetClasspathAndArtifact(run, report):
        return INCOMPLETE("Run provenance mismatch")

    if run.stopReason in [TIMEOUT, OUT_OF_MEMORY, CANCELLED, ERROR]:
        return INCOMPLETE_WITH_FINDINGS_IF_ANY(run.findings)

    expected = inventory.requiredUnitsAndRules()
    analyzed = report.successfullyCompletedUnits()

    if expected unexpectedly empty:
        return INCOMPLETE("Empty expected scope")

    if expected minus analyzed not empty:
        return INCOMPLETE_WITH_FINDINGS_IF_ANY(run.findings)

    if report.hasUnacceptedFindingsExceedingPolicy:
        return FAIL("Policy findings present")

    return PASS("Complete for declared scope and rules")
```

This is **architectural pseudocode**, not an API of Gradle, Maven, SpotBugs, PMD, or any specific CI platform.

## 32. Synthesis Scenario: Same Warning Count, Vastly Different Statuses

A system has three production modules:

```text
api       80 Java classes
gateway   40 Java classes
billing   30 Java classes
-------------------------
total    150 Java classes
```

Suppose a mandatory taint rule applies by policy to all 150 classes, or their corresponding analysis units.

### 32.1. Run A — Completed Within Budget

```text
Wall time:                    14 minutes
Peak memory:                  5.1 GiB
Expected units:               150
Completed units:              150
Findings:                       0
Exit/report status:        COMPLETE
Gate:                         PASS
```

Accurate statement: no findings in the ruleset exceeded policy **within the verified model and scope**. Does not prove every conceivable flaw is absent.

### 32.2. Run B — Timed Out in `gateway`

```text
Wall time:                    16 minutes (limit)
Peak memory:                  4.7 GiB
Completed units:               95
Timed out/remaining units:     55
Reported findings:             0
Analysis status:          TIMED_OUT / PARTIAL
Gate:                   INCOMPLETE
```

If the dashboard shows only `0 findings`, it risks **hiding that 55 units were never fully checked**.

### 32.3. Run C — Out of Memory Yet Retained One Finding

```text
Wall time:                    10 minutes
Peak memory:                  exceeded container limit
Completed units:               70
Reported findings:              1 critical
Analyzer termination:      OUT_OF_MEMORY
Gate:           INCOMPLETE + FINDINGS_PRESENT
```

Triage the critical finding immediately, while also fixing the memory issue and rescanning missing units. Never treat `1 critical` as “the complete result” or finding one bug as proof the scan finished.

### 32.4. Run D — Sped Up by Disabling the Rule

```text
Wall time:                     3 minutes
All files parsed:             yes
Required taint rule:      DISABLED
Reported findings:             0
Gate for required taint: INCOMPLETE
```

This is not an optimization success for **taint analysis**. Faster compiling/parsing does not prove mandatory rules ran.

### 32.5. Lesson

Four runs can all display “very low bug counts,” yet only A met all conditions in the example. B lacked time, C lacked RAM, and D lacked the rule. A good reporting system **classifies causes accurately** so teams take the right action.

## 33. Self-Check Exercises

### Exercise 1 — Distinguishing Time Types

An analyzer has 10 minutes wall-clock time and 25 minutes total CPU time. Is the measurement broken? Why?

### Exercise 2 — JVM Heap vs. Container Memory

A runner has an 8 GiB limit; the Gradle daemon and two analyzer workers each set `-Xmx3g`. What risk arises? Why isn't summing heaps enough to confirm sufficient RAM?

### Exercise 3 — Budgets with Headroom

A CI job has a 30-minute limit; compiling takes 6 minutes and export/upload/gate takes 4 minutes. Someone sets the analyzer timeout to 30 minutes. What is wrong with this design? Propose a better budget.

### Exercise 4 — Understanding `waitFor`

In Java, `Process.waitFor(5, TimeUnit.MINUTES)` returns `false`. Has the child process stopped itself? What must the calling code do next?

### Exercise 5 — Out-of-Memory

A tool is killed by its container; the report shows 0 findings. Which status must be recorded? What info should be collected to distinguish heap OOM from container OOM?

### Exercise 6 — Path Explosion

With 15 independent boolean conditions, what is the maximum theoretical number of branch combinations if all combinations are enumerated? Does that prove the analyzer actually explores that many paths?

### Exercise 7 — Widening vs. Timeout

Why can widening help convergence? How does it differ from halting the whole analysis after 10,000 loop iterations?

### Exercise 8 — Interprocedural Depth

An HTTP source flows through five helpers to an SQL sink. A rule caps call depth at three with no summary for the remainder. What can happen?

### Exercise 9 — Coverage

Policy requires 200 `(file, rule)` units; 170 complete, 20 time out, and 10 are skipped. Compute coverage and the gate decision when the report shows 0 findings.

### Exercise 10 — Partial Findings

An analyzer detects three resource leaks before timing out. Should those three findings be deleted because the run was incomplete? Should the gate PASS?

### Exercise 11 — Worker Concurrency

Measurements: 1 worker takes 22 min at 3 GiB peak; 2 workers take 14 min at 5 GiB peak; 4 workers take 11 min at 9 GiB peak, yet the runner has only 8 GiB. Which config makes more sense and what else must be checked?

### Exercise 12 — Gradle Daemon vs. Forked Analyzer

You increase `org.gradle.jvmargs` yet the analyzer plugin still hits OOM. Why? Which process's memory limit must be verified?

### Exercise 13 — Incremental Cache

A sanitizer summary changed yet the cache keeps returning old results. What kind of false negative can this create? Which inputs must trigger cache invalidation?

### Exercise 14 — Task Cancellation

CI cancels commit C1's scan because commit C2 arrived. Can C1's partial report decide C2's gate? Why?

### Exercise 15 — Valid Report Yet Incomplete Scan

A SARIF file has `results: []` and passes parsing/schema validation, yet the analyzer skipped the `gateway` module. Can it PASS? Which check is missing?

### Exercise 16 — Risk Classification

A team proposes disabling all SQL taint rules due to timeouts, keeping only style rules so CI turns green. Propose a lower-risk approach.

### Exercise 17 — Retries

A rule repeatedly OOMs on the same input across three retries. Why are further retries under the same config unlikely to help? List alternative diagnostic directions.

### Exercise 18 — Preserving Both Status Dimensions

A run timed out yet detected two critical findings. What information should the gate report preserve?

### Suggested Answers

- **Exercise 1:** Not necessarily broken; multiple parallel workers make total CPU time exceed wall-clock time.
- **Exercise 2:** Combined heap targets reach 9 GiB before even counting metaspace/native/stacks and other processes, exceeding 8 GiB. Reduce concurrency/heaps or upgrade the runner, and measure actual peak RSS.
- **Exercise 3:** Leaves no time for compile/report/upload; split the job budget, e.g. analyzer ≤17–18 minutes with headroom based on real data.
- **Exercise 4:** No. `false` means only that the child is still running at timeout. Request termination, wait a grace period, force-kill if needed, record `TIMED_OUT`, and clean up resources.
- **Exercise 5:** `INCOMPLETE / OUT_OF_MEMORY`, not clean. Inspect OOME/GC logs, peak heap/RSS, cgroup/OS kill events, worker counts, and memory limits.
- **Exercise 6:** `2^15 = 32768` combinations; analyzers can join states, prune paths, or use summaries without enumerating all of them.
- **Exercise 7:** Widening accelerates convergence on suitable abstract domains, possibly reducing precision. Hard-stopping before fixpoint offers no completion/soundness guarantee.
- **Exercise 8:** The source-to-sink flow can be missed if truncated tails are assumed safe or left unanalyzed; use conservative summaries, raise limits, or mark unknown.
- **Exercise 9:** `170/200=85%`, gate `INCOMPLETE` because 30 required units did not complete.
- **Exercise 10:** Do not delete; keep findings and label partial. The gate must not PASS because required scope remains unchecked.
- **Exercise 11:** 2 workers look safer if stable under 8 GiB; check multiple runs, non-heap/other processes, p95 time, quality, and GC.
- **Exercise 12:** The analyzer may run in a separate worker JVM; `org.gradle.jvmargs` affects the daemon, not necessarily worker heap. Inspect task/plugin and actual process.
- **Exercise 13:** The analyzer may treat input as safe when the sanitizer no longer cleans it, missing taint. Invalidate on changes to source/bytecode, callees, rules, summaries, classpath, tool/versions, or configs.
- **Exercise 14:** No. C1 is a different commit/artifact; cancelled reports are partial. C2 needs runs/evidence bound to C2.
- **Exercise 15:** No. Valid JSON/SARIF differs from complete analysis. Require an expected inventory checked against analyzed units/rules and module scope.
- **Exercise 16:** Partition rules/modules validly, improve models/caches, raise budgets/runner size, lower concurrency, or run a dedicated security gate; timeouts must surface as incomplete rather than disabling critical rules.
- **Exercise 17:** Deterministic root causes rarely vanish on retry. Inspect memory profiles, worker counts, classpaths, rule/path explosion, retention leaks, heap vs. container limits, and model/sensitivity settings.
- **Exercise 18:** Preserve `analysisComplete=false`, `stopReason=TIMEOUT`, `criticalFindings=2`, the list of missing units, and status `INCOMPLETE_WITH_FINDINGS`.

## 34. Operations and Optimization Checklist

- [ ] Separate budgets exist for **compile, analyzer, report/export, upload, and reserve**.
- [ ] Clear distinction whether timeouts apply to **CI job, process, module, or rule**.
- [ ] Distinguishes wall-clock, CPU, heap, RSS, native memory, GC, and I/O bottlenecks.
- [ ] Measured peak resources of **all concurrent processes**, not just the main JVM.
- [ ] `-Xmx` leaves headroom for non-heap, container overhead, and other workers.
- [ ] Handling defined for `TIMED_OUT`, `OUT_OF_MEMORY`, `CANCELLED`, and `FAILED`.
- [ ] Never treats exit code 0, `results: []`, or report file existence as proof of COMPLETE.
- [ ] Independent expected inventory exists at **module/file/class/rule** granularity per policy.
- [ ] Manifest records **completed, skipped, timed out, errored**, plus source/bytecode provenance.
- [ ] Findings discovered before stopping are **retained with partial status**, never dropped.
- [ ] Path/context/heap/call-depth caps are evaluated for **false positives/false negatives**, not speed alone.
- [ ] Interprocedural task splitting never severs needed source-to-sink/callee edges.
- [ ] Cache invalidation verified for source, classpath, contracts, rules, and tool changes.
- [ ] `ProcessBuilder` wrappers handle timeouts, cleanup, stdout/stderr, and interrupts properly.
- [ ] On abrupt job kill, orchestrator detects the **missing final completion marker**.
- [ ] Before/after optimization comparisons check **rule IDs, findings, coverage, traces**.
- [ ] Benchmarks use multiple runs and p95/peak memory on equivalent runners.
- [ ] Mandatory security rules are never silently disabled/excluded to turn pipelines green.
- [ ] CI gates distinguish **PASS, FAIL, INCOMPLETE** and preserve findings alongside incomplete reasons.
- [ ] Retry/rollback/investigation plan exists when limits are repeatedly hit.

## 35. Summary

**Time and memory limits are operational controls**, not mechanisms proving a Java program safe. They protect CI runners and govern resource allocation, yet can halt analysis mid-CFG, mid-call-graph, mid-propagation, or mid-fixpoint. An empty report can therefore reflect **unfinished inspection** rather than **absence of bugs**.

Optimizing static analysis must solve two goals together: **run fast enough and reliably**, while **preserving scope and guarantees per policy**. That demands measuring wall time, CPU, heap, RSS, and GC accurately; controlling worker concurrency; understanding path/context/heap sensitivity costs; managing caches and retries; and above all **never turning cutoffs, OOMs, cancellations, or parser failures into clean results**.

A trustworthy workflow budgets the whole pipeline, stores **auditable per-unit/rule manifests**, keeps partial-run findings, binds reports to exact commits/artifacts, and grants PASS only after all mandatory checks finish. Thus Java static analysis optimization genuinely improves efficiency without **silently eroding detection of bugs, security risks, or false negatives**.
