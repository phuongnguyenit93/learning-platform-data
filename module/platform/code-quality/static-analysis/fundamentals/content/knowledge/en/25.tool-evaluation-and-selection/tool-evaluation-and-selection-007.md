# Measuring Response Time, Memory, and Verification Effort

In the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module, we study static analysis of Java source code and bytecode—from control-flow graphs, data flow, and abstract interpretation to bug-detection rules and security risks. When evaluating and selecting a tool, detection accuracy is only part of the decision. One scanner may catch many issues yet respond too slowly, consume excessive memory, or emit alerts that are hard to verify; another may run fast yet lack coverage or repeatedly return incomplete results.

This lesson belongs to the **Tool Evaluation and Selection** chapter, titled **"Measuring Response Time, Memory, and Verification Effort"**. We will design reproducible measurements for three cost dimensions: **response time**, **memory/resource consumption**, and **human verification effort**.

**You cannot select a tool from a single timing figure or warning count.** Useful measurements must hold the workload constant, verify scan completeness, and tie costs to finding quality that the team can realistically verify.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **wall-clock latency**, CPU time, throughput, peak memory, and verification cost.
2. Identify the timing phases of a Java analysis run: setup, build, parsing, resolution, graph construction, solver execution, reporting, and CI overhead.
3. Design benchmarks for cold-cache, warm-cache, and incremental analysis.
4. Collect median, p95, spread, and repeated-run results instead of reporting only the fastest run.
5. Measure heap/RSS, GC, CPU concurrency, and OOM risk in IDE/CI environments.
6. Measure triage effort by finding, severity, category, reviewer, and data-flow path difficulty.
7. Separate **verification time** from fix time, CI queue wait, or waiting on external reviewers.
8. Compute total operational cost without hiding false negatives, scan incompleteness, or critical risks.
9. Compare tools under identical Java/JDK/build/scope conditions and semantically equivalent rule configurations.
10. Set acceptance thresholds and quality gates tailored to IDE, local builds, pull requests, nightly scans, and releases.
11. Spot biased benchmarks caused by shifting scopes, mismatched caches, or cherry-picked best runs.
12. Present results so engineering teams can reproduce, audit, and act on them.

## 2. Three Cost Dimensions That Must Be Measured Separately

| Dimension | Question | Common Units |
| --- | --- | --- |
| **Response time** | How long must users wait for results? | ms, seconds, minutes; p50/p95 |
| **Resources** | How much CPU and memory does the scanner consume? | CPU-seconds, core utilization, MB/GiB, GC |
| **Verification** | How long does a human take to conclude true, false, or unknown? | minutes/hours per finding; reviewer-hours |

These three dimensions interact but do not substitute for one another.

For example, Tool A finishes in 40 seconds and reports 100 findings; Tool B finishes in 75 seconds and reports 35 findings. Neither can yet be declared better. You must know how many of Tool A's 100 findings are TP/FP, whether Tool B misses known bugs, how long developers spend verifying, whether all required modules/rules/bytecode were scanned, and whether peak memory fits the CI runner.

### 2.1. Defining Response Time by User Perspective

**Response time** can start and stop at different milestones:

- **Tool execution time:** wall time of the scanner process itself.
- **Build-integrated time:** duration of the build task integrating the scanner.
- **PR feedback latency:** from opening/updating a PR until analysis results appear.
- **Time to actionable result:** time until developers receive findings with enough context to act.
- **Time to verified conclusion:** time until a finding is confirmed TP, FP, or unknown.

When reporting numbers, always state exact start and stop points. Scanner process time excludes CI queues, checkouts, builds, or artifact waits if those occur outside the scanner process.

### 2.2. Defining Verification Effort

A single finding may require:

1. Opening the reported location.
2. Reading the rule description and detection condition.
3. Tracing source, propagation, and sink.
4. Inspecting callers/callees or involved libraries.
5. Checking guards, contracts, sanitizers, or exceptional paths.
6. Reproducing via tests or runtime checks if needed.
7. Recording TP/FP/unknown, filing a ticket, or adding a justified suppression.

**Verification effort** measures the work to reach an evidence-backed disposition. It does not necessarily include writing the code fix, reviewing the fix PR, or waiting for deployment.

## 3. Define the Benchmark Workload Before Running

A benchmark is meaningful only when the work assigned to the scanner is precisely specified.

~~~text
Repository revision: pinned commit
Java: JDK 17, source/target level as configured
Build: Gradle multi-module
Targets: api, domain, worker
Source sets: main and selected test sources
Bytecode: compiled classes from the same revision
Dependencies: locked versions and classpath
Rules: approved bug/security/style profile
Models: web source, JDBC sink, library contracts
Environment: fixed CI runner class and memory limit
Cache mode: cold / warm / incremental
~~~

This is an example. A project may use Maven, a different JDK, or source-only analysis. What matters is **recording the actual configuration**, never substituting example configs for real project details.

### 3.1. Variables That Must Stay Fixed

- Commit/revision and working-tree state.
- Modules, source sets, generated code, and compiled artifacts.
- JDK/compiler versions, flags, and annotation processors.
- Dependency lockfile, classpath, and module path.
- Scanner/plugin versions, rule profiles, and custom models.
- Suppressions, baselines, and report filters.
- CPU/RAM, runner image, OS, and concurrency.
- Cache mode, timeouts, and analysis bounds.

If a variable changes, treat it as **part of the experiment**. Never change multiple variables simultaneously and attribute the outcome to a single optimization.

### 3.2. Same File Count Does Not Mean Same Workload

Two scans of 500 files can differ vastly in total tokens/LOC, class/method counts, CFG complexity, call targets, dependency classes, sources/sinks, data-flow paths, rule profiles, and solver queries. Record **input size and structural metrics** whenever tools expose them.

## 4. Decomposing Time in a Java Pipeline

An integrated run typically involves these stages:

~~~text
Checkout and environment setup
  -> dependency resolution
  -> compile / annotation processing
  -> scanner startup and configuration
  -> read and parse source / bytecode
  -> symbol and type resolution
  -> CFG / call graph / data-flow construction
  -> rule evaluation / fixpoint / solver
  -> report serialization and upload
  -> quality gate evaluation
~~~

Not every scanner performs every stage or logs granular timings. Some consume pre-built bytecode; some analyze source directly; some rely on persistent servers/caches.

### 4.1. Separating Build Time from Analysis Time

Measuring an overall build command can include compilation, tests, Checkstyle, other scanners, and dependent tasks. Do not label that entire duration **static analyzer execution time**.

You can record three figures:

| Metric | Scope |
| --- | --- |
| **Build baseline** | Build without the evaluated scanner |
| **Build + scanner** | Build with the scanner enabled |
| **Scanner task duration** | Duration of the scanner task/process alone if separable |

The difference between build+scanner and build baseline is only an **incremental overhead estimate** when both runs share identical conditions and minimal cross-task interference.

### 4.2. PR Feedback Latency Exceeds Process Time

~~~text
Queue wait                         25 s
Checkout + dependency setup        35 s
Compile                            40 s
Static analysis                    55 s
Report upload + gate                8 s
--------------------------------------
PR feedback latency               163 s
~~~

The scanner takes 55 seconds, yet the developer waits 163 seconds to see results. If the goal is improving PR turnaround, optimizing the scanner process alone may fall short when queue wait and dependency setup dominate.

## 5. Wall-Clock, CPU Time, and Throughput

**Wall-clock time** is real elapsed time from task start to completion. **CPU time** is total CPU processing time across processes/threads as reported by the OS or profiler.

With 4 threads busy for 10 wall-clock seconds, total CPU time approaches 40 CPU-seconds under full utilization. This is illustrative, not a fixed ratio.

### 5.1. When to Use Each Metric?

| Metric | Useful For | Does Not Tell You |
| --- | --- | --- |
| Wall-clock | How long developers wait | Total CPU resources consumed |
| CPU time | Compute cost | Queue wait or I/O idle time |
| Throughput | Modules/commits/cases processed per unit time | Quality of each result |
| CPU utilization | Core saturation during execution | Whether adding CPUs helps |
| Queue time | Runner or scheduler wait | Whether the scanner is efficient |

### 5.2. Throughput Needs the Right Denominator

Throughput can be measured as modules analyzed/minute, thousand source files/minute, thousand LOC/minute, findings triaged/reviewer-hour, or pull requests analyzed/hour.

These numbers are comparable only when **complexity, scope, and rule profiles are sufficiently equivalent**. Ten thousand lines of trivial code do not equal 10,000 lines dense with interprocedural paths.

### 5.3. Never Boost Throughput by Dropping Critical Work

If Tool A scans 10 modules in 2 minutes by silently skipping 3 mandatory modules, higher nominal throughput is meaningless. Always pair throughput with **coverage and completeness**.

## 6. Timing Percentiles: Median and p95

Scanner timings fluctuate due to JIT compilation, filesystem caches, GC, CI load, and dependency downloads. A single fastest run never describes steady experience.

Common summary statistics:

- **Minimum:** lowest observed time; skewed by lucky conditions.
- **Median / p50:** half of runs finish at or below this value.
- **p90/p95:** most runs finish below this threshold; captures common bad-case latency.
- **Maximum:** slowest observed run; sensitive to outliers.
- **IQR:** spread from p25 to p75, describing dispersion across the middle half.

### 6.1. Example

~~~text
Tool A, 10 runs (seconds):
  38, 39, 40, 40, 41, 41, 42, 44, 61, 90

Tool B, 10 runs (seconds):
  47, 48, 48, 49, 49, 50, 51, 51, 52, 54
~~~

Tool A has a lower median, yet suffers several very slow runs. Tool B is far more predictable. For PR feedback, p95 and timeout rates often matter more than minimum latency.

**A 10-run sample merely illustrates how to read distributions.** Reliable percentile estimates demand sufficient sample sizes and stated calculation methods; on tiny samples, p95 is unstable.

### 6.2. Repeat Runs Without Changing Conditions

- Choose repetition counts suited to benchmark runtime.
- Measure cold and warm cache modes separately.
- Never delete failed or timed-out runs from reports.
- If a runner experienced abnormal load, annotate why rather than silently discarding data.
- Report median and percentiles alongside run counts.

## 7. Cold Cache, Warm Cache, and Incremental Scans

These three modes answer three distinct questions.

| Mode | State | Question |
| --- | --- | --- |
| **Cold** | Scanner/build/dependency caches cleared per protocol | Cost when nothing can be reused |
| **Warm** | Re-run on identical revision with populated caches | Cost when caches are warm |
| **Incremental** | Small change applied on top of prior revision | Cost to update affected regions |

Not every cache can or should be wiped identically. State explicitly which caches are retained: Gradle/Maven dependency caches, compiler/build caches, scanner server caches, AST/CFG summaries, or remote caches.

### 7.1. Cold Cache

Cold runs test fresh CI runners, initial developer clones/builds, scanner startup overhead, and initial setup. However, if a cold run downloads dependencies over the network, network time can dominate and mask analysis cost.

### 7.2. Warm Cache

Warm runs reflect steady cached environments. Ensure caches are valid for the exact revision and config; never reuse stale cached outputs from a different commit.

### 7.3. Incremental Scans

Suppose a PR modifies a single method:

~~~text
Previous revision:
  12 modules analyzed
  method summaries cached

Candidate revision:
  1 method changed
  4 callers affected
  2 module summaries invalidated
~~~

A sound incremental analyzer reuses unaffected work while recomputing dependent callers/summaries. **Scanning only modified lines is insufficient** for interprocedural rules when edits alter data flows through existing callers.

### 7.4. Cache Hit Ratio Is Not a Standalone Quality Metric

High cache hits cut runtime, yet broken cache keys or missing invalidation produce stale results. Track hit/miss counts, invalidated entries, matching tool/config/dependency versions, corresponding revision/hashes, differences between incremental and reference full scans, and completeness.

## 8. Measuring Memory: Heap, RSS, and Peak Usage

Java scanners often run on the JVM; distinguish:

- **Java heap used/committed/max:** JVM object heap allocation.
- **Process RSS/working set:** physical RAM held by the process, including heap, metaspace, code cache, native memory, and memory-mapped pages.
- **Peak memory:** highest observed value during the measurement window.
- **GC pause/activity:** garbage collection duration and frequency.
- **Allocation rate:** rate of object creation if reported by profilers.

`-Xmx` caps maximum heap, **not** total process memory. Process RSS routinely exceeds heap usage due to native buffers, threads, mapped files, and JVM overhead.

### 8.1. Why Peak Memory Matters

A job averaging 2 GiB that spikes to 7 GiB will be killed on a 6 GiB runner. If CI runs 3 jobs concurrently on one host, combined demand can breach limits even if each job passes alone.

Do not record only `-Xmx`; measure actual process memory against real container/runner limits.

### 8.2. Structures That Typically Consume Memory

| Component | Examples |
| --- | --- |
| Parser/AST | Syntax nodes, symbols, source maps |
| Bytecode/IR | Instructions, basic blocks |
| Graphs | CFG, call graph, def-use, points-to |
| Abstract states | Facts at program points |
| Interprocedural summaries | Call contexts, method effects |
| Solver | Constraints, formulas, caches |
| Reports | Findings, traces, serialized buffers |
| Runtime | JVM metaspace, JIT code, thread stacks |

### 8.3. Peak Memory and Concurrent Workers

Adding worker threads keeps more ASTs, graphs, and states live simultaneously. Wall time drops while peak memory climbs, triggering heavier GC or OOM kills.

Benchmarks should test at least **one concurrency setting matching production CI**, alongside single-worker baselines.

## 9. CPU, GC, and Resource Limits

When runtimes spike unexpectedly, scanner logs alone rarely explain why. Common signals:

- Low CPU utilization with high wall time: waiting on I/O, locks, remote services, or queues.
- Sustained high CPU: compute-bound or solver-heavy workload.
- Heavy GC pauses: allocation pressure or undersized heap.
- Peak memory near limits: risk of OOM/SIGKILL.
- More threads without speedup: lock contention or sequential bottlenecks.

### 9.1. Do Not Compare JVMs Solely by Heap Limit

Different `-Xmx` settings yield different GC profiles. Record JDK vendor/version, heap/GC flags, container memory limits, CPU quotas, and worker counts. Never vary GC, heap, and worker concurrency simultaneously while benchmarking another optimization.

### 9.2. OOM Is Not a "Fast Scan"

A job killed early has a short elapsed time and no report. That is a **failed/incomplete run**, not fast performance. Always include OOM/timeout rates in reports.

## 10. Measuring Human Verification Effort

A scanner creates value only when developers can understand and resolve its findings. Measure **verification effort** per finding or category.

~~~text
T_verify =
  time_to_open_and_understand
+ time_to_trace_source_and_sink
+ time_to_check_guards/contracts
+ time_to_reproduce_or_disprove
+ time_to_record_disposition
~~~

Not every finding requires every step. A style violation resolves in seconds; an 8-method taint flow touching a proprietary library can require deep investigation.

### 10.1. Defining Start and Stop Timestamps

Example protocol:

- **Start:** reviewer claims the finding and opens the verification task.
- **Pause:** reviewer waits on colleagues, long builds, access permissions, or environment setup.
- **Resume:** reviewer resumes technical inspection.
- **Stop:** TP, FP, unknown, or accepted risk is recorded with rationale.

Record **active review time** and **elapsed calendar time** separately. Otherwise wait delays inflate technical effort metrics.

### 10.2. Verification Outcome Categories

| Outcome | Meaning | Action |
| --- | --- | --- |
| **Confirmed TP** | Real property violation | Fix/file issue per severity |
| **Confirmed FP** | Rule misapplied or path infeasible | Improve rule/model or apply narrow suppression |
| **Unknown / needs investigation** | Insufficient evidence | Add contracts/tests/models |
| **Accepted risk** | Real violation temporarily accepted | Assign owner, rationale, expiration date |
| **Duplicate** | Same root cause as an existing issue | Link/merge per policy |
| **Out of scope** | Outside rule objectives | Record rationale and bounds |

Never fold accepted risks into FP. An accepted true positive remains a TP.

## 11. Why Verification Effort Varies

Easy-to-verify findings provide clear rule IDs and descriptions, pinpoint exact locations, highlight sources/sinks, supply clear propagation traces, explain path/guard conditions, cite library contracts, and justify severity/confidence.

Hard-to-verify findings omit call targets, show only the sink, emit vague messages, or blur normal and exceptional paths.

### 11.1. Example: Two Reports for the Same SQL Injection

**Report A:**

~~~text
Possible SQL injection at Repository.java:84
~~~

**Report B:**

~~~text
Rule: SQL injection
Source: request parameter "name"
Flow: Controller.handle(name)
       -> UserService.search(name)
       -> Repository.find(name)
Sink: Statement.executeQuery(query)
Reason: untrusted value is concatenated into SQL text
~~~

Report B provides far richer verification context. Still, longer traces do not automatically mean valid traces; cross-check source/sink semantics and query structure.

### 11.2. Localization Quality

Measure separately whether primary locations point to the exact expression, whether source/sink methods are right, whether traces include key steps, whether considered guards/sanitizers are shown, and whether reviewers can reconstruct path conditions.

Never fold localization accuracy into detection recall silently. A tool can detect the right root cause while reporting an awkward location.

## 12. Measuring Triage Effort via Controlled Sampling

When a tool emits hundreds of findings, reviewing all of them is unnecessary to estimate effort—provided sampling is documented.

Protocol:

1. Stratify findings by category/severity/module and sample randomly within strata.
2. Assign reviewers of comparable experience or record seniority explicitly.
3. Hide tool names where feasible to reduce bias.
4. Use identical classification guidelines and evidence forms.
5. Track active minutes, elapsed time, and follow-up questions needed.
6. Record TP/FP/unknown/duplicate/accepted risk.
7. Report sample sizes, sampling design, and uncertainty bounds.

### 12.1. Avoiding Selection Bias

Reviewing only easy findings artificially lowers average effort. Reviewing only controversial findings artificially inflates effort for the whole tool.

Stratify by rule category, severity/confidence, local vs interprocedural, trace length or graph depth, module/team, and finding age/duplicate status.

### 12.2. Reviewer Skill Is a Confounding Variable

A senior security engineer verifies taint paths faster than a junior developer. When comparing tools, use the same reviewers if feasible, randomize finding order, blind tool identities where appropriate, log reviewer experience, and report effort by skill tier/category.

Never conclude Tool A is better simply because reviewers already knew Tool A's UI.

## 13. Effort Formulas and Triage Load

Simple metrics:

~~~text
Average verification time =
  total active verification minutes / findings reviewed

Median verification time =
  median(active minutes per finding)

Verification throughput =
  findings with final disposition / reviewer hour

FP review burden =
  total active minutes spent confirming false positives
~~~

Example:

~~~text
Findings sampled: 40
Active review time: 240 minutes
Confirmed TP: 24
Confirmed FP: 12
Unknown: 4

Average review time = 240 / 40 = 6 minutes/finding
TP share among reviewed = 24 / 40 = 60%
~~~

Sample TP share does not automatically equal tool-wide precision if sampling was non-random or unweighted.

### 13.1. Weighted Verification Effort

Critical findings demand deeper verification than style findings. Stratify timings by naming/formatting, local nullness, resource leaks, SQL/command taint, interprocedural/heap, and concurrency. Do not hardcode assumed minutes per group as ground truth; **measure empirically on representative samples**.

### 13.2. Unknown Rate Is a Critical Signal

High unknown rates caused by missing traces, library models, or contracts signal that the tool needs custom models, reports lack detail, datasets lack evidence, reviewers lack access, or rules exceed current analytical power.

Unknowns are neither automatic FPs nor TPs; report them separately.

## 14. Effort Is More Than Minutes per Finding

One tool may emit few findings taking 30 minutes each to verify. Another emits more findings with crisp traces that resolve quickly.

Alongside average time, examine median/p90 verification time, time to first actionable finding, time to final disposition, reviewer disagreement rate, unknown rate, reopen/reclassification rate, duplicate rate, time spent on false positives, and time spent validating true positives.

### 14.1. Do Not Optimize for One-Click "FP" Dismissal

A UI offering a single-click suppress button shrinks logging time without proving the reviewer understood the data flow. Require minimal rationale/evidence when gating out findings.

### 14.2. Separate Verification Time from Fix Time

~~~text
Finding received:             09:00
Reviewer understands path:    09:12
Confirmed TP:                 09:20
Developer implements fix:     10:15
Regression test passes:       10:30
PR merged:                    11:00
~~~

Verification effort covers active reviewer investigation; repair time and PR lead time are separate metrics. You can measure the full lifecycle, but never call the entire 2 hours "triage time."

## 15. Combining Performance and Verification into Operational Cost

A conceptual model:

~~~text
Operational cost per period =
    CI compute cost
  + developer waiting cost
  + reviewer verification cost
  + false-positive handling cost
  + maintenance/model update cost
  + incomplete-scan recovery cost
~~~

Items can overlap unless defined cleanly. For example, CI compute cost and developer wait cost capture different angles and should not be summed in currency without an explicit conversion model.

### 15.1. Comparison Example

| Metric | Tool A | Tool B |
| --- | ---: | ---: |
| Median scanner time | 45 s | 70 s |
| p95 scanner time | 110 s | 82 s |
| Peak RSS | 5.8 GiB | 3.2 GiB |
| Findings/PR | 80 | 35 |
| Median verify time | 7 min | 4 min |
| Unknown rate | 12% | 3% |
| Required scope complete | 98% | 100% |

Figures are illustrative. Tool A has a faster median yet slower p95, higher memory, and lower completeness. Tool B has a slower median yet stays predictable and faster to verify. Selection hinges on latency budgets, memory limits, and risk tolerances.

**Never add metrics with incompatible units into an arbitrary score.** Apply hard constraints first, then use weighted scoring for tradable factors.

## 16. Hard Constraints and Weighted Scoring

Selection can follow two stages.

### 16.1. Stage 1: Hard Constraints

Examples:

- Supports the project's Java source/bytecode versions.
- Analyzes all mandatory production modules.
- Covers defined critical rule categories.
- Fits within CI runner memory limits.
- Meets scan completeness and timeout rate thresholds.
- Integrates with build/CI reporting and suppression workflows.
- Complies with licensing and security policies.

If a tool fails a mandatory constraint, **a high total score cannot compensate**.

### 16.2. Stage 2: Weighted Score

| Criterion | Illustrative Weight |
| --- | ---: |
| Detection quality by category | 30% |
| Completeness/coverage | 15% |
| Verification effort/usability | 20% |
| Response time | 15% |
| Memory/resource stability | 10% |
| Integration/maintenance | 10% |

These are **illustrative weights**, not universal standards. Financial systems may weight detection/completeness higher; IDE linters may prioritize latency.

### 16.3. Normalize Metrics Before Scoring

Seconds, GiB, and triage minutes cannot be summed directly. Use explicit threshold scales or target-based normalization. Example:

~~~text
Latency score:
  <= 60 s  -> 5
  <= 90 s  -> 4
  <= 120 s -> 3
  <= 180 s -> 2
  > 180 s  -> 1
~~~

This is illustrative. Thresholds must derive from workflow requirements and be locked before viewing results.

**Never let a composite score hide a critical failure.** Hard constraints remain independent gates.

## 17. Setting Workflow-Specific Budgets

A tool suited for nightly runs may fail on-save IDE checks. The same scanner can run different rule profiles per stage, provided scope and conclusions are documented clearly.

| Workflow | Latency Target | Resource Considerations | Effort |
| --- | --- | --- | --- |
| **IDE/on-save** | Near-interactive feedback | Developer machine CPU and memory | Findings must be clear, low-noise |
| **Local build** | Completes inside build cycle | Avoid bogging down local builds | Detailed reports acceptable |
| **Pull request CI** | Fast enough not to stall reviews | Runner quota, concurrency, p95 | Blocking findings need strong traces |
| **Nightly/full scan** | Deep codebase-wide analysis | Higher memory/compute acceptable | Scheduled backlog triage available |
| **Release gate** | High confidence pre-release | Completeness and evidence | Critical findings require clear verification |

### 17.1. Never Set Thresholds Using Averages Alone

If a PR gate averages 45 seconds with a p95 of 8 minutes, developers frequently hit painful stalls. p95 thresholds and timeout rates set more realistic expectations.

### 17.2. Budgets Must Account for Concurrency

A scanner taking 4 GiB standalone looks fine; if runners run 3 jobs concurrently, account for total demand and container headroom. Never benchmark memory solely on an idle laptop.

## 18. Java Benchmark Example: Designing a Fair Measurement

Suppose a team has a Gradle multi-module project and is evaluating two static analysis tools.

**Pinned settings:**

~~~text
Commit: pinned revision
JDK: 17
Modules: api, domain, worker
Source sets: main
Build output: compiled from the pinned commit
Dependencies: lockfile unchanged
Runner: same CI image and resource limits
Rules: mapped to the same target properties
Models: same documented source/sink contracts where supported
Timeout: same operational budget
~~~

**Run each tool:**

1. Cold run after resetting caches per protocol.
2. Warm run on the same revision.
3. Incremental run after a defined small edit.
4. Reference full scan to verify incremental accuracy.
5. Repeat runs to measure timing distribution.
6. Sample findings for reviewer verification effort.

### 18.1. What Must Be Saved

~~~text
Tool and plugin version
Rule profile and model version
Build command and exit status
Scanner process duration
End-to-end CI latency
CPU time/utilization if available
Peak RSS/heap and GC
Analyzed modules/files/classes
Timeouts, unresolved targets, skipped rules
Raw and normalized findings
Reviewer disposition and active minutes
~~~

Never save only dashboard screenshots. Preserve structured results/logs so metrics can be recomputed.

## 19. Gradle/Maven: Measuring the Right Task

In Gradle, a project might run:

~~~bash
./gradlew clean check
~~~

However, `check` may depend on compilation, tests, Checkstyle, and other verification tasks. To measure a scanner alone, inspect the exact task and its task graph. Never assume every plugin hooks into `check`.

In Maven:

~~~bash
mvn clean verify
~~~

`verify` runs lifecycle goals bound in the POM. Having a plugin in dependencies does not guarantee its goal ran. In multi-module builds, profiles and module selectors can shift scope.

### 19.1. Measuring Incremental Overhead

Compare:

~~~text
Baseline build without scanner
Build with scanner enabled
Scanner task duration (if separately observable)
~~~

Use build-time delta as an **overhead estimate** only when both runs share identical conditions with minimal task interference. If enabling the scanner alters compilation or cache behavior, the delta does not belong solely to the scanner.

### 19.2. Do Not Mix Style Outputs with SAST

Checkstyle checks source style; it does not verify taint/nullness analysis ran. Multi-tool benchmarks must log **each task and rule category separately**.

## 20. Measuring Effort on Findings: Practical Example

Suppose 30 sampled findings are stratified by category and reviewers track active minutes:

~~~text
Category                  Cases   Active minutes
Nullness local              8          24
SQL taint                   8          72
Resource leak               6          48
Interprocedural/heap        5          75
Style                       3           6
----------------------------------------------
Total                      30         225
~~~

Average active verification time:

~~~text
225 / 30 = 7.5 minutes per finding
~~~

Yet this average hides stark category gaps: style takes 2 min/case while interprocedural/heap takes 15 min/case. When selecting tools, report both **total effort and per-category distribution**.

### 20.1. TP and FP Effort Differ

An FP can take long path tracing to prove infeasibility. A TP can take time verifying impact and reproducing. Never assume FPs are always faster to review than TPs.

Track active minutes separately across TP, FP, unknown, duplicate, and by severity/category.

### 20.2. Unknown Rate Is a Critical Signal

High unknown rates caused by missing traces, library models, or contracts signal that the tool needs custom models, reports lack detail, datasets lack evidence, reviewers lack access, or rules exceed current analytical power.

Unknowns are neither automatic FPs nor TPs; report them separately.

## 21. Measuring Report Usefulness

Beyond timing, grade finding quality with a checklist:

| Criterion | Question |
| --- | --- |
| **Rule clarity** | Does the rule accurately describe what was violated? |
| **Location** | Does it pinpoint the exact expression/call site? |
| **Trace** | Does it show needed sources, propagation, and sinks? |
| **Path condition** | Does it highlight guards/branches making the finding feasible? |
| **Context** | Does it display key callers/callees? |
| **Evidence** | Does it reference APIs/contracts/models applied? |
| **Remediation** | Are fix suggestions semantically sound? |
| **Dedup** | Does it avoid spamming multiple warnings for one root cause? |
| **Export** | Does it export structured data for triage and auditing? |

You can score on a 0/1/2 rubric if levels are defined and calibrated across reviewers. Report quality scores complement verification time rather than replacing ground truth.

### 21.1. Long Traces Are Not Always Better

A 20-step trace can carry more noise than a 6-step trace if it obscures root cause. The standard is **sufficient evidence to verify**, not maximum node count.

### 21.2. Remediation Advice Must Be Checked

If a scanner recommends replacing `Statement` with `PreparedStatement`, reviewers still verify value binding and dynamic identifier handling. Generic or context-mismatched suggestions can reduce apparent effort while raising cost via broken fixes.

## 22. Stability and Operational Failure Rates

A tool that runs fast when it succeeds yet fails frequently is poor for CI.

Track success rate, timeout rate, OOM/process-killed rate, missing dependency/model rate, unresolved call targets, partial/truncated analysis rate, report upload/API failure rate, retry frequency, and nondeterministic finding churn.

### 22.1. Completion Rate

~~~text
Completion rate =
  completed runs / all scheduled runs
~~~

For example, 98 completions out of 100 scheduled runs yields 98%. Classify the 2 failures: scanner crash, infrastructure, timeout, or invalid input. Each calls for different fixes.

### 22.2. Never Drop Failed Runs from the Denominator

If you report medians over successful runs only, you must report the success/completion rate alongside them. Otherwise, a tool that frequently times out looks artificially fast because its slowest runs vanished from statistics.

## 23. Calculating an Illustrative Scorecard

Suppose after clearing hard constraints, a team scores on a 1–5 scale:

| Criterion | Weight | Tool A | Tool B |
| --- | ---: | ---: | ---: |
| Detection quality | 30% | 4.5 | 4.2 |
| Completeness | 15% | 3.5 | 4.8 |
| Verification effort | 20% | 3.0 | 4.5 |
| Response time | 15% | 4.8 | 3.8 |
| Memory stability | 10% | 3.0 | 4.5 |
| Integration/maintenance | 10% | 4.0 | 4.0 |

Weighted score:

~~~text
Tool A =
  0.30×4.5 + 0.15×3.5 + 0.20×3.0
  + 0.15×4.8 + 0.10×3.0 + 0.10×4.0
= 3.91

Tool B =
  0.30×4.2 + 0.15×4.8 + 0.20×4.5
  + 0.15×3.8 + 0.10×4.5 + 0.10×4.0
= 4.29
~~~

These scores are purely illustrative. They mean nothing unless the 1–5 rubric was defined in advance and graders rely on real evidence.

**A total score is not an automatic decision.** If Tool B violates a critical hard constraint, 4.29 cannot compensate for that gap.

## 24. Guarding Against Gaming and Measurement Bias

| Flawed Practice | Why It Misleads | Control |
| --- | --- | --- |
| Reporting only fastest run | Hides variance and outliers | Report median/p95 and run counts |
| Dropping timed-out runs | Makes unstable tools look fast | Report completion rate |
| Disabling rules for speed | Loses detection capability | Record rule profile and hard requirements |
| Excluding modules | Shrinks workload | Compare analyzed scope vs expected scope |
| Reviewing only easy findings | Artificially low effort | Stratified/random sampling |
| Reviewing only critical findings | Inflates effort for all findings | Report strata and weights |
| Counting duplicates independently | Inflates finding counts | Report finding-level and root-cause-level |
| Folding unknown into FP or TN | Distorts precision/recall | Report unknowns separately |
| Measuring only process time | Ignores queue/build/report | Report end-to-end latency separately |
| Recording only heap limit | Ignores native/RSS | Measure peak process memory |
| Reusing mismatched stale cache | Stale results and fake speed | Versioned cache keys/invalidation |
| Using a single reviewer | Personal bias and skill skew | Reviewer protocol/adjudication |

## 25. Scaling Cost to Team Size

A weekly operational estimate:

~~~text
Weekly review effort =
  findings per week
  × average active verification minutes
  / 60
~~~

For example, 240 findings/week at 5 average verification minutes:

~~~text
240 × 5 / 60 = 20 reviewer-hours per week
~~~

This covers verification effort only, excluding bug fixing, code reviews, adjudication meetings, or exception handling.

### 25.1. FP Burden Can Dictate Deployment Viability

If 100 findings contain 60 FPs averaging 8 verification minutes each:

~~~text
FP verification burden = 60 × 8 = 480 minutes
                         = 8 reviewer-hours
~~~

Reducing FPs delivers major operational gains even as total finding counts drop, provided **false negatives do not rise** in critical categories.

### 25.2. Never Trade Critical Recall for Average Cost

A critical rule may emit few findings that take long to verify individually. Never disable that rule merely because triage time is high. Invest in better models, traces, or reviewer expertise to preserve detection.

## 26. Benchmark Result Reporting Template

A report can follow this structure:

~~~text
Evaluation:
  Dataset/version:
  Commit and environment:
  Tool/plugin/rule/model versions:
  Required scope:

Performance:
  cold p50/p95:
  warm p50/p95:
  incremental p50/p95:
  end-to-end PR latency:
  CPU time/utilization:
  peak RSS/heap:
  GC and OOM/timeout counts:

Completeness:
  expected vs analyzed modules/files:
  executed rules:
  unresolved targets:
  truncated/unknown paths:
  completion rate:

Verification:
  findings sampled:
  TP / FP / unknown / duplicate:
  active review minutes:
  median/p90 time per finding:
  reviewer disagreement:
  root-cause dedup policy:

Decision:
  hard constraints passed:
  category strengths/limitations:
  accepted tradeoffs:
  conditions for rollout:
~~~

Never enter 0 for unmeasured fields. Record **not measured/not available** and state why.

### 26.1. Scope-Bounded Conclusions

A sound conclusion:

> Across 12 pinned Java modules, Tool B had p50 70 s, p95 82 s, and peak RSS 3.2 GiB. On 40 reviewer-verified findings, median effort was 4 min/finding. The scanner completed all mandatory modules; reflection-heavy paths left 3 unresolved cases.

An invalid conclusion:

> Tool B is the fastest and most accurate tool for all Java projects.

The first includes scope, metrics, and limitations. The second overreaches beyond the evidence.

## 27. Pre-Selection Checklist

1. Does the benchmark workload represent real modules, frameworks, and dependencies?
2. Are commit, JDK, source level, classpath, and bytecode pinned?
3. Are build time, scanner time, and PR feedback latency separated?
4. Are cold, warm, and incremental runs measured separately?
5. Are there enough runs to report median/p95 and variance?
6. Are peak RSS, heap, CPU, GC, and concurrency recorded?
7. Are OOM, timeouts, skipped, and partial runs included in the report?
8. Is expected scope cross-checked against analyzed scope?
9. Are findings sampled fairly to measure verification effort?
10. Are TP, FP, unknown, duplicate, and accepted risk kept distinct?
11. Are reviewer skill and sampling bias controlled?
12. Do reports contain sufficient source/sink/trace/location context to verify?
13. Is FP cost weighed alongside FN risk?
14. Were hard constraints locked before weighted scoring?
15. Are rule profiles, models, scanner versions, and cache invalidation logged?
16. Are results reproducible from manifests, logs, and structured reports?
17. Does the conclusion clearly state unmeasured categories/modules?

## 28. Practice Exercises with Answers

### Exercise A — Scanner Time and PR Latency

A PR job spends 30 s in queue, 20 s in checkout/setup, 50 s compiling, 45 s scanning, and 5 s uploading/reporting.

**Question:** What are scanner execution time and end-to-end latency?

**Answer:** Scanner time is 45 seconds. End-to-end latency is `30+20+50+45+5=150` seconds. Cutting developer wait time may require optimizing queue, build, or upload outside the scanner.

### Exercise B — Median and p95

Tool A runs 10 times: 8 runs take 38–42 s, one takes 61 s, and one takes 90 s. Tool B runs steadily at 47–54 s.

**Question:** Is minimum time enough to select Tool A?

**Answer:** No. Inspect median, p95/dispersion, and completion rate. Tool A is faster on typical runs yet exhibits a worse latency tail.

### Exercise C — CPU Time

A scanner runs for 20 wall-clock seconds with an average of 3 cores saturated continuously.

**Question:** Estimate CPU time under ideal assumptions.

**Answer:** Roughly `20×3=60` CPU-seconds. This is an estimate from utilization; measure directly via process/runner metrics where available.

### Exercise D — Heap and RSS

A JVM uses 2 GiB of heap while process RSS reads 4.5 GiB.

**Question:** Is this a contradiction?

**Answer:** No. RSS includes metaspace, code cache, native memory, thread stacks, and mapped pages. Heap limit is not total process memory.

### Exercise E — Warm Cache Is Faster

Cold scan takes 120 s; warm scan takes 35 s.

**Question:** Can we announce incremental analysis takes 35 s?

**Answer:** No. Warm re-runs on the same revision and incremental scans after edits are distinct modes. Measure incremental runs on modified commits separately and verify against reference full scans.

### Exercise F — Verification Effort

30 findings require 225 total active minutes.

**Question:** What is average verification time?

**Answer:** `225/30=7.5` minutes/finding. Pair this with median/p90 and per-category breakdowns because averages can mask hard findings.

### Exercise G — Reviewer Waiting on Environment

A finding takes 2 hours from assignment to disposition, yet the reviewer spent 15 minutes actively inspecting code; the rest went to waiting on permissions and service owners.

**Answer:** Active verification effort is 15 minutes; elapsed time is 2 hours. Report both to distinguish technical effort from organizational lead time.

### Exercise H — Biased Triage Sample

Tool A emits 100 findings; the team picks the 10 easiest findings to review and reports 1 minute/finding average.

**Answer:** Unrepresentative of the full finding set. Use stratified/random sampling, disclose selection rules, and report unknown rates.

### Exercise I — Peak Memory Under Concurrency

A scanner peaks at 4 GiB RSS alone. A CI runner has 12 GiB RAM and runs 3 concurrent jobs.

**Question:** Can we assume RAM is guaranteed sufficient?

**Answer:** No. Peak demand alone already reaches 12 GiB before OS, agent, build, and other processes. Measure real concurrency and reserve headroom.

### Exercise J — Fast but Incomplete Tool

Tool A has p50 40 s yet skips 2/10 modules; Tool B has p50 65 s and scans all 10 modules.

**Answer:** Do not compare timings as identical workloads. Tool A fails the completeness constraint; resolve scope before fair timing comparisons.

### Exercise K — FP Cost

There are 60 false positives averaging 8 minutes each to verify.

**Answer:** `60×8=480` minutes, or 8 reviewer-hours. This is the FP verification burden, excluding downstream work.

### Exercise L — Hard Constraint vs Weighted Score

Tool A scores 4.6/5 overall yet lacks support for the project's Java source level. Tool B scores 4.1/5 with full support.

**Answer:** If source-level support is a hard constraint, Tool A is eliminated before weighted scoring. Total scores never compensate for mandatory requirements.

### Exercise M — Finding with a Long Trace

Tool A displays 18 steps; Tool B displays 6 steps including source, sink, and key path conditions. Reviewers verify B faster.

**Answer:** Longer traces are not automatically better. Measure verifiability, correctness, and evidence sufficiency rather than trace node counts.

### Exercise N — Computing Completion Rate

Out of 200 scheduled runs, 190 complete, 6 time out, and 4 hit OOM.

**Answer:** Completion rate is `190/200=95`%. Report 3% timeout and 2% OOM separately; never drop failed runs from the denominator.

### Exercise O — Choosing Workflows

A full interprocedural scan takes 12 minutes; a local style scan takes 5 seconds.

**Question:** Should the full scan run on every IDE file save?

**Answer:** Typically unsuitable for interactive feedback. Layer fast local rules in the IDE, critical security/correctness checks in PRs, and deep full scans nightly/pre-release per policy—without dropping critical rules from the overall pipeline.

## 29. Key Takeaways

- **Response time, memory, and verification effort are three distinct cost dimensions.** Tool execution time is not PR latency; heap is not RSS; elapsed time is not active review time.
- **Measure consistent workloads:** pinned revision, Java toolchain, dependencies, scope, rule profile, models, and resource limits.
- **Report median/p95 and completion rate**, not just the fastest run; separate cold, warm, and incremental modes.
- **Track peak memory, CPU, GC, and concurrency** so CI runners do not OOM under parallel jobs.
- **Verification effort requires fair protocols and sampling:** separate TP, FP, unknown, duplicate, and accepted risk; record active minutes alongside elapsed time.
- **Report quality shapes human cost:** clear rule IDs, locations, sources/sinks, traces, and path conditions cut verification time when accurate.
- **FP costs and FN risks are asymmetric.** Never disable critical rules merely because triage takes time; invest in better models, evidence, and workflows.
- **Hard constraints precede weighted scores.** A tool lacking Java version support or skipping mandatory modules cannot win via a high composite score.
- Across **IDE, build, and CI**, the right tool satisfies detection targets, finishes within resource budgets, and supplies reviewable evidence so teams can verify, fix, and audit reliably.
