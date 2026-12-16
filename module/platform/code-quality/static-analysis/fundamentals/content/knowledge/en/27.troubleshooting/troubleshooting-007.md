# Timeouts, Out-of-Memory Errors, and Partially Skipped Analysis

A Java static analysis run can terminate before finishing due to timeouts, out-of-memory errors, or partially skipped modules/tasks. These situations often arise as projects grow, dependencies are added, interprocedural rules increase, or pipelines move to resource-constrained runners. Seeing only a red job or an empty report makes it easy for teams to misdiagnose the cause and mistakenly conclude the code scanned cleanly.

Three questions must be separated: **did the process run, which parts did the analyzer inspect, and were results persisted completely**. A timeout does not automatically prove an analyzer bug; increasing heap does not solve every kind of OOM; a skipped task is not a successful scan; a partial report does not represent the entire repository.

The lesson **“Timeouts, Out-of-Memory Errors, and Partially Skipped Analysis”** belongs to the **Troubleshooting** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. The module helps you understand principles of static analysis for Java source code and bytecode, control flow, data flow, abstract interpretation, bug detection rules, and security risks; and learn to read warnings and integrate analyzers into IDEs, builds, and CI.

After this lesson, you will be able to:

- Classify timeouts, Java heap OOM, metaspace, native-memory/thread failures, crashes, and cancellations.
- Identify which JVM process actually ran out of resources: Gradle daemon, Maven, worker, compiler, test JVM, or analyzer process.
- Read logs, exit codes, GC logs, heap dumps, and scan manifests to pinpoint causes.
- Tune heap, worker concurrency, fork counts, scope, and timeouts with evidence.
- Distinguish task failed, skipped, up-to-date, partial, and completed.
- Preserve generated reports/logs when jobs fail.
- Avoid marking old findings as resolved when modules went unscanned.
- Build a workflow to reproduce, remediate, and verify after fixing.

## 1. Identify the Right Problem Before Changing Configuration

A Java build typically involves multiple processes and steps:

```mermaid
flowchart TD
    A["CI runner / container"] --> B["Gradle or Maven"]
    B --> C["Compile / annotation processors"]
    B --> D["Analyzer plugin or task"]
    D --> E["Analyzer worker JVM"]
    C --> F["Class files / classpath"]
    F --> E
    E --> G["Control-flow / call graph / data-flow"]
    G --> H["Rule evaluation"]
    H --> I["Report serialization"]
    I --> J["Artifact upload"]
```

Not every project spawns a dedicated worker JVM. Some analyzers run directly inside the Gradle/Maven daemon; others fork processes or use the worker API. This matters because **setting heap for Maven/Gradle does not necessarily set heap for a separately forked analyzer JVM**.

A run can fail at any step:

- Dependency resolution is slow or fails to complete.
- Compilation or annotation processing consumes excessive memory.
- The analyzer takes too long building the call graph.
- A rule generates too many paths or states.
- The JVM exhausts heap or metaspace.
- The container is constrained/terminated by the OS.
- Report serializer fails to write the file.
- Artifact upload times out after the scan finishes.
- Tasks are skipped due to failed dependencies or conditional configs.

**Do not raise every limit at once.** First identify where execution stopped, which process was involved, what resource type failed, and what scope was processed.

## 2. Distinguishing Failure Types

| Phenomenon | Common Symptoms | Initial Meaning |
| --- | --- | --- |
| **Task/job timeout** | CI reports timeout, task interrupted, or process stopped | Exceeded time limit of job/task or analyzer |
| **Java heap OOM** | `OutOfMemoryError: Java heap space` | A JVM's heap is insufficient for live objects |
| **GC overhead** | `OutOfMemoryError: GC overhead limit exceeded` | JVM spends most time in GC while reclaiming very little heap |
| **Metaspace OOM** | `OutOfMemoryError: Metaspace` | JVM class metadata space exhausted |
| **Direct buffer OOM** | `OutOfMemoryError: Direct buffer memory` | Direct buffer memory outside Java heap exhausted |
| **Native thread failure** | `unable to create native thread` | OS/container cannot allocate more threads or related resources |
| **Stack overflow** | `StackOverflowError` | Thread stack exhausted, often due to uncontrolled recursion or call cycles |
| **Process killed** | Runner loses process, sometimes exit code like 137 on Linux | May be OOM killer/container or termination signal; runner logs required to confirm |
| **Analyzer crash** | Exception/stack trace inside engine, not necessarily OOM | Internal bug, anomalous input, plugin incompatibility, or crash |
| **Partial analysis** | Some modules/rules finish, others time out/skip | Results cover only part of scope |
| **Report/upload failure** | Scan finished yet file not persisted durably | Failure at persistence step, not necessarily analysis error |

These messages are signals to investigate, not final conclusions. For instance, exit code 137 often corresponds to a process receiving `SIGKILL` on Linux, yet does not prove OOM on its own; inspect memory events, runner logs, and container diagnostics. On other OSes or CI platforms, representations may differ.

## 3. Identifying the Exact JVM Running Out of Resources

A Java build can have several independent JVMs:

| Process | Responsibility | Configuration to Check |
| --- | --- | --- |
| **Gradle daemon** | Coordinates build, loads plugins, runs tasks inside daemon | `org.gradle.jvmargs` |
| **Gradle worker/forked process** | Runs forked compilers, analyzers, or plugins | Worker/plugin-specific JVM options |
| **Maven JVM** | Runs Maven core and plugins in the same process | `MAVEN_OPTS` or Maven JVM config |
| **Surefire/Failsafe fork** | Runs tests in separate JVMs | `argLine`, `forkCount`, plugin configuration |
| **Compiler/annotation processor fork** | Compiles or processes source in a separate process | Corresponding compiler/plugin config |
| **Analyzer server/CLI** | Runs standalone engine | Product/analyzer JVM options |
| **CI container/runner** | Limits total memory, CPU, processes, and time | Runner/container resource limits |

Example: Maven logs reporting OOM may originate from the Maven JVM, or from a forked test JVM. Adding heap to `MAVEN_OPTS` only increases heap for the Maven process; if a Surefire child process exhausted heap, you must tune the corresponding fork configuration.

### How to Identify the Process

- Read the stack trace and process name in logs.
- Check the JVM command line if the runner exposes it.
- Inspect Gradle daemon logs or Maven debug logs.
- Check whether the plugin has `fork`, worker processes, or an external CLI.
- Cross-check timestamps among task start, OOM, daemon termination, and job failure.
- If multiple processes exist, record PID/role and separate memory limits.

Do not collapse every incident into “the build needs more RAM”. **A JVM's heap and a container's memory limit are two different limits.**

## 4. Timeouts: Find the Slow Phase Instead of Just Raising Time

Timeouts can occur at several layers:

1. **CI job timeout:** entire job exceeds platform limit.
2. **Step/command timeout:** a command or wrapper is stopped.
3. **Build-tool task timeout:** task/plugin has its own timeout.
4. **Analyzer internal timeout:** engine stops a phase or module per budget.
5. **Dependency/network timeout:** downloading artifacts or calling services fails to complete.
6. **Report upload timeout:** scan finished yet artifact service responds slowly.

### Breaking Down Time by Phase

Record durations for:

- Checkout and JDK initialization.
- Dependency resolution.
- Main/test compilation and annotation processing.
- Indexing/source parsing.
- Classpath/type resolution.
- Control-flow and call-graph construction.
- Data-flow/taint/path exploration.
- Rule evaluation.
- Report serialization.
- Artifact upload.

If compilation takes most of the time, optimizing the analyzer will not solve the cause. If time spikes during call graph construction or a specific rule, investigate that module, entry point, framework model, and rule.

### Comparing Under Identical Conditions

To spot performance regressions, record:

- Commit SHA.
- JDK, build tool, analyzer, and ruleset versions.
- Runner image, CPU, memory limit.
- Modules/source sets and class count.
- Cold/warm cache.
- Worker count and parallelism level.
- Configured timeout and actual timeout timestamp.

Comparing two runs on different runners or different caches can yield wrong conclusions.

### When Should You Increase Timeouts?

Increasing timeouts can be reasonable when:
- Analysis progresses steadily and only slightly exceeds the budget.
- The runner has sufficient CPU/memory.
- Scope legitimately grew larger than expected.
- A network step has variable latency and appropriate retries exist.

Do not merely increase timeouts when:
- The task stalls in the same phase.
- Memory climbs continuously toward the limit.
- A rule triggers path explosion.
- Dependencies hang or retry infinitely.
- The analyzer repeats the same module without progress.
- CI uses too small a runner or excessive concurrency.

**Longer timeouts only help if the work can finish.** If the cause is path explosion or deadlock, more time just wastes resources.

## 5. Reading Java `OutOfMemoryError` Signals

Not every `OutOfMemoryError` is Java heap.

### Java Heap Space

Example:

```text
java.lang.OutOfMemoryError: Java heap space
```

The JVM cannot allocate more objects on the heap. Causes may include:

- Large project with many ASTs/IR/nodes held simultaneously.
- Excessively large call graph or data-flow states.
- Rules generating too many paths/traces.
- Plugin holding reports/findings in memory until task end.
- Too many modules or tasks running in parallel.
- Caches or objects retaining references too long.
- A loop accumulating unexpected objects.

Increasing `-Xmx` can help if the process has memory headroom and the object graph is valid. If the container only has 4 GB while heap is raised to 6 GB, the OS may kill the process before the JVM throws heap OOM.

### GC Overhead Limit Exceeded

This message indicates the JVM is making almost no useful progress because GC runs continuously while reclaiming insufficient memory. Inspect GC logs and heap dumps to see which objects hold heap. Disabling the GC overhead limit is not a root fix; it may just delay complete heap exhaustion.

### Metaspace

```text
java.lang.OutOfMemoryError: Metaspace
```

Metaspace stores class metadata. It may relate to:
- Too many loaded classes.
- Repeatedly created classloaders/plugins.
- Frameworks or analyzers loading many implementations.
- `MaxMetaspaceSize` set too low.

Increase `MaxMetaspaceSize` only when headroom exists and data shows metadata genuinely needs more space. If a classloader leak or uncontrolled plugin class loading exists, raising the limit only postpones the failure.

### Direct Buffer Memory

Direct buffers use memory outside the heap. Analyzers or libraries may use NIO/mapped buffers. Increasing `-Xmx` does not directly raise direct memory limits. Inspect stack traces, libraries, and direct memory options if supported by the JVM/tool.

### Unable to Create Native Thread

Causes may include:
- Worker/thread count too high.
- Multiple builds running concurrently on the same runner.
- Container or OS process/thread limits.
- Per-thread stack size too large for memory budget.
- Exhausted native memory.

Lowering worker concurrency or fork counts is usually worth trying before increasing heap. This is a native/process resource error; do not blindly increase `-Xmx`.

### StackOverflowError

StackOverflow typically occurs with deep recursion or recursive call cycles. In an analyzer, it can involve plugins/rules or inputs causing abnormal recursion. Raising `-Xss` sometimes shifts the threshold yet does not replace finding the recursion. Capture the stack trace and locate the repeating method sequence.

## 6. Calculating Memory Budget for the Entire Runner

A build container holds more than a single JVM's heap.

Total usage can be estimated as:

```text
Runner memory
  >= Gradle/Maven JVM heap + metaspace + native
   + analyzer worker JVM(s)
   + compiler/test JVM(s)
   + OS/container overhead
   + file cache and other processes
```

This is a budgeting model, not an exact allocation formula. Consumption depends on workload, GC, class metadata, thread stacks, direct buffers, native libraries, and the runner.

### Example

A runner has an 8 GiB limit. The Gradle daemon is given 3 GiB heap, two analyzer workers can each use up to 2 GiB, and compiler/tests plus OS need more memory. Nominal limits already exceed the budget before counting metaspace/native. Even though each JVM looks reasonable individually, the whole container can still be killed.

Remediation:
- Reduce concurrent analyzer workers.
- Split tests and static analysis into separate jobs if appropriate.
- Provision a larger runner when the workload genuinely requires it.
- Size heap per process.
- Leave headroom for native memory and OS.
- Avoid running multiple matrix jobs on self-hosted runners with shared resources without concurrency caps.

## 7. Collecting Evidence Before Changing Heap

When suspecting OOM, collect:

- Full stack trace and timestamps.
- JVM command line/flags.
- Heap dump if available.
- GC logs.
- Container/runner memory limits.
- Process list and peak RSS if provided by the platform.
- Gradle/Maven/analyzer logs.
- Number of modules/classes and parallel tasks.
- Reports/manifests showing completed scope.

### Enabling Heap Dumps and GC Logs

With modern JDKs, illustrative JVM options include:

```text
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/path/to/diagnostics
-Xlog:gc*:file=/path/to/diagnostics/gc.log:time,uptime,level,tags
```

- `HeapDumpOnOutOfMemoryError` instructs the JVM to write a heap dump on JVM-handled OOMs.
- `HeapDumpPath` specifies where to write dumps; the directory must exist with sufficient space/permissions.
- `-Xlog:gc*` writes GC logs on JDK 9+; exact syntax may vary across JDK versions.

Heap dumps can contain source-derived data, class names, strings, test data, or sensitive information. Restrict access and retention; never upload publicly. Heap dumps can also be very large, and writing them requires disk space and time.

## 8. Gradle: Heap, Workers, and Daemon

The Gradle daemon has its own JVM options, typically configured in `gradle.properties`:

```properties
org.gradle.jvmargs=-Xmx3g -XX:MaxMetaspaceSize=768m -XX:+HeapDumpOnOutOfMemoryError -Dfile.encoding=UTF-8
org.gradle.workers.max=2
```

This is an illustrative configuration, not a default or universal recommendation for every runner. Adjust based on memory limits, forked JVMs, and measurements. Do not copy `-Xmx3g` onto a small runner without calculating total memory.

Diagnostic options:

```bash
./gradlew --version
./gradlew --status
./gradlew --no-daemon --max-workers=1 --console=plain check
```

- `--version` reports the Gradle/JVM in use.
- `--status` displays daemons of that Gradle version.
- `--max-workers=1` helps test whether the failure relates to parallelism.
- `--no-daemon` can help isolate a single reproduction, though Gradle may still spawn a single-use daemon to apply JVM settings.

### Targeted Parallelism Reduction

If `unable to create native thread` or container OOM occurs when many tasks run concurrently, try lowering `org.gradle.workers.max` or `--max-workers`. You can temporarily disable parallel project execution to isolate the relationship. Once the cause is known, set parallelism appropriate for the runner rather than keeping an unnecessarily slow config.

### Using `--continue` Properly

```bash
./gradlew --no-daemon --continue check --console=plain
```

`--continue` lets Gradle attempt independent tasks after another task fails. It does not make a timing-out analyzer finish, does not revive a dead JVM, and does not turn skipped tasks into passes. If the analyzer OOMs, independent tasks may still run; overall results must still record analysis incomplete/failed.

## 9. Maven: `MAVEN_OPTS` Does Not Configure Every Child JVM

`MAVEN_OPTS` passes JVM options to the Maven process. Example:

```bash
export MAVEN_OPTS="-Xmx3g -XX:MaxMetaspaceSize=768m -XX:+HeapDumpOnOutOfMemoryError"
mvn -B -e -Dstyle.color=never verify
```

This example uses Unix-style shell syntax; on Windows use the corresponding environment variable syntax. Heap values are illustrative only.

If Surefire/Failsafe forks JVMs for tests, `argLine`, `forkCount`, and plugin versions affect child processes. Analyzer plugins may also fork separately. Inspect logs to see whether OOM occurred in Maven core, test forks, or the analyzer process.

### Reducing Concurrency While Investigating

For multi-module reactors, Maven can run in parallel using `-T`. To diagnose, run sequentially:

```bash
mvn -B -e -T 1 verify
```

If failures appear only when increasing `-T`, check total JVMs/workers and runner memory. Once fixed, increase concurrency gradually and re-measure.

### `--fail-at-end` Is Not a Timeout Fix

`--fail-at-end` lets Maven continue eligible independent reactor projects after an error, while still reporting build failure. It does not automatically run later phases in the failed module, does not extend timeouts, and does not revive a dead analyzer process.

## 10. Investigating Slow Analyzers Due to Scope or Path Explosion

An analyzer's time/memory usage can grow rapidly when:
- The call graph is too large or entry points are not reasonably bounded.
- Reflection/dynamic dispatch inflates target counts.
- A rule generates too many paths across conditionals.
- Taint propagation traverses many wrappers/collections.
- Framework models are overly broad or lack summaries, forcing wide expansion.
- A module contains huge generated sources.
- Dependencies/classpath have multiple versions or unstable resolution.

### How to Isolate

1. Compare duration across modules and tasks.
2. Check whether the analyzer logs phase/progress or per-rule timing.
3. Run the same commit on a smaller module to check scaling.
4. Check which rule spikes runtime or finding/path counts.
5. Verify entry points, exclusions, and framework models.
6. Check classpath, duplicate classes, and generated sources.
7. Try lower parallelism to separate memory contention.
8. If supported by the tool, enable profiling/diagnostic mode in a bounded run.

### Do Not Drop Security Rules Just to Make Jobs Green

You may temporarily narrow scope to isolate issues, yet you must record which rules/modules were excluded and mark results partial. Before removing a rule from CI, evaluate impact, owner, deadline, and alternative checks. Never call a scan missing critical rules a full scan.

## 11. Partially Skipped Analysis: Reading Task States

A build can finish without every analyzer running.

| Task Outcome | Meaning | Can We Conclude Clean Scan? |
| --- | --- | --- |
| `SUCCESS` / `COMPLETED` | Task executed and finished | Only within verified scope/rules |
| `SUCCESS_NO_FINDINGS` | Analyzer completed and report valid, zero findings | Can conclude no findings in scanned scope |
| `FAILED` | Task ran yet failed | No |
| `SKIPPED` | Build tool did not execute task | No |
| `UP_TO_DATE` | Build tool determined output needs no regeneration | Acceptable only if input/output/cache identity is valid and policy permits |
| `NO_SOURCE` | Task had no matching sources per configuration | Do not infer another source set was scanned |
| `PARTIAL` | Only part of modules/rules/paths finished | No |
| `TIMED_OUT` | Exceeded time budget | No |
| `CANCELLED` | Cancelled by user/CI | No |
| `REPORT_INVALID` | File exists yet parsing/validation failed | No |
| `UPLOAD_FAILED` | Local report may exist yet was not durably stored | Cannot claim artifact was saved |

`UP_TO_DATE` can be a valid incremental build outcome when the build system verifies inputs/outputs and caches. However, if cached outputs came from another commit or configuration, or if the task is misconfigured, do not treat it as evidence for the current revision. Document caching and reproducibility policies clearly.

### Causes of Skipped Tasks

- Upstream compile/test dependency failed.
- Condition such as `onlyIf` or profile was not enabled.
- Plugin was not applied to that module.
- Source set does not exist or mismatches patterns.
- Analyzer task is not bound to `check`/`verify` lifecycle.
- CI matrix runs only certain modules.
- Job cancelled or timed out before reaching the task.
- Build cache/incremental state marks task up-to-date.
- Module excluded in settings or reactor.

Read the task graph and build logs to determine the cause. Do not look solely at the final summary.

## 12. Using Scan Manifests to Represent Scanned and Unscanned Parts

For multi-module projects, finding reports should accompany a manifest showing scope.

Example:

```yaml
run:
  commit: "REPLACE_WITH_COMMIT"
  analyzer: "ExampleAnalyzer 5.2.1"
  expected_modules: 4
  analysis_status: "PARTIAL"
  modules:
    api:
      compile: "COMPLETED"
      analysis: "COMPLETED"
      report: "STORED"
    service:
      compile: "COMPLETED"
      analysis: "COMPLETED_WITH_FINDINGS"
      report: "STORED"
    worker:
      compile: "FAILED"
      analysis: "NOT_RUN"
      report: "NOT_PRODUCED"
      reason: "BYTECODE_UNAVAILABLE"
    integration:
      compile: "COMPLETED"
      analysis: "TIMED_OUT"
      report: "PARTIAL"
      reason: "ANALYSIS_BUDGET_EXCEEDED"
```

This is an illustrative schema, not a mandatory tool format. Meaning:

- `api` was scanned and report stored.
- `service` completed analysis, has findings, and report is stored.
- `worker` lacked valid bytecode so the analyzer did not run.
- `integration` has only partial results due to timeout.

Overall status must be `PARTIAL` or `INCOMPLETE`. Do not use reports from two completed modules to conclude all four modules are clean.

## 13. Why Missing Reports Do Not Mean Zero Findings

A missing or empty report can result from:

- Analyzer did not run.
- Task was skipped.
- Analyzer crashed before serialization.
- Timed out before writing report.
- Report written to a different path.
- Report format disabled.
- File deleted by `clean` or cleanup.
- Upload glob did not match.
- Report parsing/conversion failed.
- Analyzer genuinely completed with zero findings.

Only the final case supports concluding zero findings within verified scope. Therefore combine **task outcome, report validity, scan scope, and upload status**.

### Partial Reports Still Have Value If Labeled Properly

If the analyzer finished three of five modules and generated reports for those three, save the report with `partial` status. It helps triage observed findings. However, it must not be used to:
- Mark the remaining two modules clean.
- Update baselines as if a full scan ran.
- Compute project-wide recall.
- Pass a quality gate requiring full coverage.

## 14. Preserving Reports on Timeout or OOM

A pipeline should collect evidence after a check step fails:

- Console/build logs.
- Analyzer logs.
- Test reports if tests ran.
- Generated static-analysis reports.
- Heap dumps/GC logs if permitted.
- Scan manifest and task outcomes.
- CI metadata: commit, run ID, runner, timeouts, and retries.
- Upload status.

### GitHub Actions: Collecting After Failure

Conceptual example:

```yaml
- name: Run static analysis
  id: analysis
  continue-on-error: true
  run: |
    mkdir -p ci-reports/logs
    set -o pipefail
    ./gradlew --no-daemon --continue check --console=plain 2>&1 \
      | tee ci-reports/logs/gradle-check.log

- name: Upload diagnostics
  if: always()
  uses: actions/upload-artifact@v4
  with:
    name: static-analysis-diagnostics
    path: |
      ci-reports/**
      **/build/reports/**
      **/build/test-results/**
      **/build/diagnostics/**
    if-no-files-found: warn
    retention-days: 14

- name: Restore analysis failure
  if: always() && steps.analysis.outcome == 'failure'
  run: exit 1
```

This example uses illustrative action versions; organizations should pin actions per supply-chain policy. `continue-on-error` lets the upload step run after failure; `outcome` still reflects the original step failing; the final step restores the failure so successful upload does not turn the check into a pass. `pipefail` preserves non-zero exit codes across `tee`.

### Limits When the Runner Is Killed

If the container or runner is terminated abruptly, `always()` upload steps may not execute. No in-process mechanism guarantees uploads once the machine is gone. For critical pipelines, consider log streaming or platform-level diagnostic persistence before job termination. Explicitly record any artifacts not saved.

### Protecting Heap Dumps and Logs

Heap dumps can contain sensitive data. Do not broadly upload the entire workspace. Restrict read permissions, retention, and downloads; keep only files needed for investigation. If sizes are large, verify quotas and disk space before enabling dumps on all jobs.

## 15. Retries: When Should You Re-Run?

Retries help with transient infrastructure failures, yet are not a solution for deterministic recurring failures.

| Incident | Might Retry Help? | Action Needed |
| --- | --- | --- |
| Transient runner/network | Yes | Bounded retry, save attempts separately |
| Flaky dependency repository | Possibly | Check cache, repository status, and checksums |
| Timeout due to busy runner | Possibly | Select suitable runner, record resources and duration |
| Heap OOM repeating in same phase | Usually not with same config | Collect dumps/logs, tune memory/scope/parallelism |
| Reproducible analyzer bug on same input | Should not loop endlessly | Save minimal reproducer, version, and stack trace |
| Ruleset causing path explosion | No without changing conditions | Isolate rule/model, fix config with review |
| Module compilation failure | Will not self-heal | Fix build/source/dependencies first |
| Transient report upload | Possibly | Retry artifact upload separately if file still exists |

Each retry needs its own `attempt_id`. Do not mix attempt 1's partial report with attempt 2's complete report without recording origins.

## 16. Optimize in Order of Lowest Risk

When an analyzer is slow or resource-starved, proceed in order:

1. **Verify scope:** are generated/vendor/test code scanned by mistake? Are there duplicate modules or extra source roots?
2. **Verify build graph:** do tasks run repeatedly, recompile unnecessarily, or re-resolve dependencies?
3. **Reduce concurrency to diagnose:** do OOMs/native thread errors drop with fewer workers?
4. **Measure phases and rules:** find the real bottleneck.
5. **Tune the exact process JVM:** heap/metaspace/native sized to memory budget.
6. **Split workload:** large modules or jobs can be split if supported while keeping coverage.
7. **Refine rules/models:** only after understanding detection coverage impact.
8. **Tune timeouts/runners:** based on measured durations.
9. **Re-run full scope:** confirm complete final results and stored reports.

Do not skip verifying scan completeness after optimizing. A run that is faster because it dropped half the modules is not an improvement.

## 17. Incremental Analysis and Caching

Incremental analysis saves time by processing only changes or reusing prior results. However, caches are only safe when keys reflect all relevant inputs.

Verify:
- Commit/source revision.
- Analyzer and plugin versions.
- Ruleset/config hash.
- JDK/compiler flags.
- Dependencies/classpath.
- Modules/source sets.
- Generated source inputs.
- Analyzer cache schema/version.

If these factors change without updating the cache key, stale results can be reused erroneously.

### When to Try a Clean Analysis?

A full/clean analysis is useful when:
- Upgrading analyzer/ruleset.
- Suspecting stale or corrupted cache.
- Reports mismatch current source.
- Findings vanish unexpectedly.
- Modules/tasks are marked up-to-date despite changed inputs.
- Creating a fresh auditable baseline.

Clearing caches can slow builds and re-download dependencies. Do not wipe caches across all runners to treat an unverified bug; test in an isolated workspace or clean job first.

## 18. Diagnosing When One Module Always Times Out

If only one module times out, compare:

- Class/source file counts and generated code.
- Dependency count and classpath size.
- Entry point count and framework integrations.
- Module-specific rules applied.
- Path/finding/trace counts.
- Module-level analyzer configuration.
- Separate compile and analysis times.
- Peak memory of the task/worker.

A module with heavy generated code or framework callbacks can produce a huge call graph. You can split the module or configure tighter entry points/models if supported. Before excluding a module from CI, record an exception with owner, deadline, and alternative scan plan.

### Minimal Reproducer

If suspecting an analyzer bug:
1. Keep minimal source/bytecode and dependencies needed to reproduce.
2. Keep analyzer/plugin/ruleset versions.
3. Record JVM options and resource limits.
4. Re-run with one small module or fixture.
5. Save stack traces, heap/GC evidence, and last phase.
6. Confirm whether the error repeats or occurs only on a specific runner.

A small reproducer separates tool bugs from scale or project configuration issues.

## 19. Quick Decision Table

| Signal | First Check | Typical Appropriate Action |
| --- | --- | --- |
| `Java heap space` | Which process/JVM OOMed? Heap dump/GC logs? | Tune heap for exact process, reduce parallelism, find object/path growth |
| `Metaspace` | Class loading/classloaders, metaspace limit | Inspect plugins/class loading, raise limit with headroom |
| `Direct buffer memory` | Stack trace and native/direct allocations | Check libraries, direct-memory limit, and container headroom |
| `unable to create native thread` | Worker count, OS/container thread/process limits | Reduce concurrency/fork count, check runner limits |
| `StackOverflowError` | Stack trace repeating methods | Investigate recursion/cycles; do not just raise `-Xss` |
| CI timeout | Which phase dominates time? | Profile phases, reduce bottleneck, or raise budget with evidence |
| Analyzer internal timeout | Module/rule/path counts | Isolate rule/model/scope, optimize with verification |
| Task `SKIPPED` | Dependency graph, conditions, plugin/lifecycle | Fix wiring or mark `NOT_RUN` |
| Unexpected `UP_TO_DATE` | Input/output/cache identity | Check incremental/cache and try clean run |
| Empty/missing report | Task outcome, report path, serialization | Do not conclude clean; find why report was not written |
| Partial module | Manifest and module statuses | Keep `PARTIAL`, re-run missing parts |
| Upload failed | Local file, glob, quota, permissions | Retry upload or report persistence failure |
| Exit 137 | Runner/container memory events, process logs | Confirm SIGKILL/OOM killer before raising heap |

## 20. End-to-End Investigation Example

A Gradle project has three modules. CI fails after 18 minutes. Final logs show `OutOfMemoryError: Java heap space`. Checkstyle reports for `api` and `service` were generated; SpotBugs on `worker` has no report.

Do not conclude `worker` has zero findings. Investigation workflow:

1. Determine from stack trace/process logs whether OOM occurred in the Gradle daemon or worker JVM.
2. Check `org.gradle.jvmargs`, worker count, and runner memory limit.
3. Read the scan manifest: `api` and `service` completed; `worker` timed out/OOMed or did not run.
4. Check whether SpotBugs depended on fresh bytecode for `worker`.
5. Save generated reports, logs, and heap dumps/GC logs if available.
6. Re-run with lower worker concurrency to isolate memory contention.
7. If `worker` still OOMs when run alone, analyze its classpath, generated sources, rules, and heap dump.
8. Tune the exact process JVM or split workload as supported by the tool.
9. Run full scope on the same commit and confirm all three modules completed.
10. Only evaluate quality gate/baseline when reports are valid and the scan manifest is complete.

The first run must be recorded as `PARTIAL` or `FAILED`; the re-run can be `COMPLETED` if all conditions are met. Both runs need distinct artifact/run IDs.

## 21. Anti-Patterns to Avoid

| Anti-Pattern | Consequence | Right Approach |
| --- | --- | --- |
| Raising `-Xmx` on every JVM | Can push container past memory limit | Identify failing process and build a memory budget |
| Disabling GC overhead limit | Prolongs near-exhausted heap state | Analyze GC/heap dumps and object retention |
| Raising timeouts indefinitely | Ties up runners with no progress | Profile phases and set evidence-based budgets |
| Dropping security rules to speed up scans | Loses critical coverage | Isolate rules, review impact, and mark partial if scope changes |
| Treating skipped tasks as pass | Unchecked modules still show green | Gate on completeness |
| Treating empty reports as zero findings | False negatives on dashboards | Check task outcomes and report validity |
| Running bytecode analyzer on stale classes | Findings untied from current commit | Verify compiled artifact freshness |
| Infinite retries | Repeats config errors or OOMs | Bounded retries, classify transient/permanent |
| Merging artifacts from multiple attempts | Old and new reports get mixed | Name by distinct run/attempt ID |
| Uploading entire workspace | Leaks data and wastes quota | Upload only needed diagnostics |
| Increasing worker count during OOM | Increases process/thread counts and peak memory | Reduce concurrency to isolate |
| Updating baselines from partial scans | Findings in missing modules look resolved | Update baselines only from qualifying complete scans |
| Ignoring chronically timing-out modules | Hides analysis debt | Assign owner, deadline, and alternative plan |
| Wiping caches immediately on error | Destroys evidence and slows all builds | Test in a controlled clean workspace |

## 22. Practice Exercises

### Exercise 1 — Heap or Container?

The Gradle daemon is given `-Xmx4g`, the runner has a 4 GiB limit, and two analyzer workers also run. Why can the runner be killed even if heap has not reached 4 GiB?

### Exercise 2 — OOM in Child Process

Maven logs show a Surefire fork hit `Java heap space`, while the Maven JVM stays alive. Will increasing `MAVEN_OPTS` alone fix it? Which configs should be inspected?

### Exercise 3 — Native Thread

The analyzer reports `unable to create native thread`. Should `-Xmx` be raised first? List three factors to check.

### Exercise 4 — Phase Timeout

The build takes 4 minutes and call graph takes 2 minutes, yet taint analysis jumps from 3 to 40 minutes after enabling a new rule. What should be investigated before raising the CI timeout?

### Exercise 5 — Exit Code 137

A Linux job ends with exit code 137. Can we conclude with certainty that the OOM killer stopped the process? What evidence is needed?

### Exercise 6 — Module Skipped

`compileJava` on module `worker` failed, SpotBugs was skipped, and two other modules have valid reports. What should the overall analysis status be?

### Exercise 7 — Empty Report

A task returns exit code 0 yet no report exists. Can we conclude zero findings? List possibilities to verify.

### Exercise 8 — Metaspace

The JVM reports `OutOfMemoryError: Metaspace`. Why might raising heap `-Xmx` not solve it? What data should be inspected?

### Exercise 9 — Stack Overflow

An analyzer plugin produces a stack trace with the same group of methods repeating many times. What should be checked before raising `-Xss`?

### Exercise 10 — Partial Report

The analyzer completes 7/10 modules and then times out. Should the 7-module report be uploaded? What status and limits must be attached?

### Exercise 11 — Gradle `--continue`

An analyzer task OOMs, while independent test tasks still pass thanks to `--continue`. Should the overall job pass? Why?

### Exercise 12 — Retries

A task times out three times in a row in the same module and phase. When should retries stop and deep investigation begin?

### Exercise 13 — Cache

After upgrading a ruleset, the task is marked `UP_TO_DATE` and emits no new report. What must be verified before trusting the output?

### Exercise 14 — Scope Reduction

The team disables interprocedural taint rules to make CI faster. What must be recorded in the manifest and quality gate?

### Suggested Answers

1. `-Xmx4g` limits only one JVM's heap. The runner must also allocate metaspace, native memory, thread stacks, direct buffers, OS, and two workers; total RSS can exceed 4 GiB before heap fills.
2. No. `MAVEN_OPTS` configures the Maven JVM. Check `argLine`, `forkCount`, Surefire/Failsafe settings, and child process JVM options.
3. Check worker/thread counts, OS/container process/thread limits, and native memory headroom or per-thread stack size. Lower concurrency to check correlation.
4. Check whether the new rule triggers path explosion or changes models/scope; enable per-rule timing/profiling if available; compare path counts, modules, and entry points. Raise timeouts only if the process can finish within a reasonable budget.
5. No. 137 usually corresponds to 128+SIGKILL on Linux, yet runner/container memory events, kernel/OOM logs, and process diagnostics are needed to confirm the kill reason.
6. `PARTIAL` or `INCOMPLETE`. Two modules have useful results; `worker` is `NOT_RUN`/`SKIPPED`, not a pass.
7. The task may have produced no report due to disabled output format, wrong path, no source, serializer not running, wrong report upload/cleanup, or the analyzer genuinely having zero findings. Check task outcome, logs, paths, and report config.
8. Heap and metaspace are separate regions. Inspect class loading, classloader lifecycles, plugin/framework loading, `MaxMetaspaceSize`, GC/class unloading, and process identity.
9. Check method cycles/recursion in the stack trace, plugin/rule code, and triggering inputs. Raising `-Xss` only shifts the threshold without fixing the loop.
10. Yes. Upload for triage while marking `PARTIAL`, listing the 7 completed modules and 3 incomplete modules; do not use as a full-scan pass or complete baseline.
11. No. `--continue` only lets independent tasks continue; the analyzer failed so analysis scope is incomplete and the job/gate must preserve failure or incomplete per policy.
12. When the same failure repeats in the same phase/input with no changed conditions; stop automatic retries, collect logs/dumps, and build a reproducer. Retries are only for bounded transient errors.
13. Check input/output snapshots, cache key, commit, ruleset hash, analyzer/plugin versions, source sets, and report freshness. Run an isolated clean analysis if uncertain.
14. Record disabled rules, modules/source sets, reason, approver, deadline, risk impact, and alternative scan plan. Overall status must reflect changed/partial scope; do not claim full coverage.

## 23. Checklist When Investigating Timeouts, OOMs, or Partial Analysis

- [ ] Record commit, JDK, build tool, analyzer, plugin, and ruleset versions.
- [ ] Identify the last completed phase and the phase where failure occurred.
- [ ] Identify the exact JVM/process that timed out or OOMed.
- [ ] Record exit codes, stack traces, and runner/container events.
- [ ] Check heap, metaspace, native memory, threads, and container limits appropriately.
- [ ] Collect GC logs/heap dumps when safe and permitted.
- [ ] Check worker count, fork count, and parallelism level.
- [ ] Measure duration by module/rule/phase.
- [ ] Verify classpath, generated sources, entry points, and scope.
- [ ] Record `FAILED`, `SKIPPED`, `UP_TO_DATE`, `PARTIAL`, or `NOT_RUN` accurately.
- [ ] Save generated reports/logs with run/attempt ID.
- [ ] Verify report validity and upload success.
- [ ] Do not treat missing/empty reports or skipped tasks as zero findings.
- [ ] Do not update baselines from incomplete scans.
- [ ] Keep retries bounded and justified.
- [ ] After tuning, re-run full scope and confirm completeness.
- [ ] Flip quality gate to pass only when both scan conditions and policy are met.

**Key Takeaways:** Timeouts, OOMs, and partial analysis are three related yet non-identical problems. Find the exact failing phase and JVM; distinguish heap from metaspace, native memory, and container limits; tune concurrency, scope, JVM options, and timeouts based on evidence. Always record clearly which tasks completed, failed, skipped, or ran partially, save generated reports/logs, and preserve incomplete status when modules were not scanned. **A pipeline is only considered fully analyzed when the expected scope finishes, reports are valid, and evidence is preserved**; a green job or empty report alone does not prove that.
