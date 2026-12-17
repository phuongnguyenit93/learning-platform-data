# Observing Compilation Decisions via Logs, JFR, and Diagnostic Tools

The JVM does not necessarily compile every Java method immediately when an application starts. In a JIT-enabled runtime, code typically starts executing in the interpreter while counters and profiling data accumulate gradually. Once a method or loop becomes hot enough, the JVM can place it in the compilation queue and pick an appropriate compiler and optimization level. Afterward, compiled code may be replaced, invalidated, or deoptimized if runtime assumptions cease to hold.

Explaining why a method compiled, why a call was inlined, why a piece of code deoptimized, or why performance shifted after warm-up requires combining multiple pieces of evidence: compilation logs, JFR, code cache info, compiler queue, and execution behavior under workload. A single log line is rarely enough for a conclusion.

This lesson belongs to the **Interpretation and JIT** chapter of module RUNTIME_JVM_RUNTIME. Its focus is observing JIT decisions on HotSpot using appropriate tools, reading key signals, and building a repeatable investigation workflow.

After this lesson, you can:

- Explain the interpreter, tiered compilation, C1/C2, and on-stack replacement (OSR).
- Collect and read output from `PrintCompilation`, `PrintInlining`, and `LogCompilation`.
- Use Java Flight Recorder to observe compilation, compiler phases, deoptimization, and code cache when supported by the runtime.
- Use `jcmd` to inspect the compiler queue, code cache, flags, and JVM state.
- Distinguish compilation events from CPU/execution samples and actual performance.
- Spot signs such as repeated compilation, deoptimization, code cache pressure, and compiler queue backlogs.
- Design an observation run with controlled workload, warm-up, capture window, and runtime conditions.

## 1. What decisions does the JIT make?

The JIT (Just-In-Time compiler) compiles bytecode into machine code while the application runs. Compilation decisions depend on runtime data, JVM policies, active compilers, and available resources.

In HotSpot, influencing factors typically include:

- **Invocation count:** how many times a method is called.
- **Back-edge count:** how many times control flow jumps backward in a loop.
- **Profiling data:** receiver types, common branches, call frequencies, and other execution info.
- **Compilation policy:** rules selecting timing and compilation level.
- **Compiler queue:** amount of work waiting for compiler threads.
- **Code cache:** capacity for compiled machine code and associated metadata.
- **Runtime assumptions:** assumptions about types, class hierarchies, branches, or common values relied upon by optimized code.

Therefore, "method called often" is not the sole condition. A method might remain uncompiled if it is not hot enough, the compiler queue is busy, compilation is capped, or the JVM chooses otherwise. Conversely, a long-running loop can be compiled mid-execution via OSR even before the method returns for the first time.

### 1.1. Interpreter and tiered compilation on HotSpot

In common HotSpot configurations with tiered compilation, a method can progress through these execution levels:

| Level | General meaning |
|---|---|
| Level 0 | Executed by the interpreter. |
| Level 1 | Compiled by C1 with basic optimizations, little or no profiling depending on compilation path. |
| Level 2 | C1 with limited profiling. |
| Level 3 | C1 with fuller profiling. |
| Level 4 | Optimizing compilation by C2 when present and used. |

This reflects how tier levels are commonly interpreted in HotSpot, not a mandatory model across all JVMs. A JVM may run with tiered compilation disabled, use another compiler, or have custom configs. Some builds/VM modes may not provide the same set of compilers.

The idea behind tiered compilation is balancing startup time and machine-code quality. C1 produces code faster to compile while gathering profiles. C2 generally takes longer to compile yet can use that data for stronger optimizations.

### 1.2. Not every method needs JIT

An application has many methods that run once or very rarely. Compiling them may cost more than the benefit. The JVM generally focuses on hot code paths while rare paths continue running in the interpreter or low compilation levels.

Consequently, the number of classes/methods in the application does not equal the number of JIT-compiled methods. Nor should you conclude the JIT "missed" a method merely because it does not appear in a short compilation log window.

## 2. OSR: compiling while a loop is running

On-stack replacement (OSR) lets the JVM transition a frame executing in the interpreter or lower-tier code into compiled code at a matching point, typically a backward branch inside a loop.

Example:

```java
static long calculate(int limit) {
    long result = 0;
    for (int i = 0; i < limit; i++) {
        result += mix(i);
    }
    return result;
}

static int mix(int value) {
    return (value * 31) ^ (value >>> 2);
}
```

If `calculate()` is invoked with a large limit, the loop can run long enough to become hot during the very first call. The JVM can compile an OSR version and transfer the active frame to that code, rather than waiting for the method to exit before using compiled code on the next invocation.

In `PrintCompilation`, OSR is commonly marked with `%` on the compilation line; exact formatting varies by version. One method can have both an OSR version and a normal-entry version. Do not count these two lines as two separate Java methods.

## 3. Preparing a workload for observation

JIT logs are meaningful only when tied to a defined workload. Before enabling diagnostics, record:

- JDK vendor, version, build, and CPU architecture.
- Whether the running JVM is HotSpot or another implementation.
- JVM flags covering compilers, tiering, code cache, and recordings.
- How the application launches, classpath/module path, and container limits.
- Workload, input data, concurrency, warm-up duration, and capture window.
- Background load, GC, CPU throttling, and environment constraints.

Ensure tools attach to the right PID. `java` on your terminal PATH might differ from the service's JDK; `jcmd` should come from a compatible JDK and run with appropriate process permissions.

Inspect the runtime:

```bash
java -version
jcmd -l
jcmd <pid> VM.version
jcmd <pid> VM.command_line
```

`VM.command_line` confirms the JVM arguments seen by the process. To view active flags on HotSpot:

```bash
jcmd <pid> VM.flags -all
```

To check diagnostic commands supported by that exact JVM:

```bash
jcmd <pid> help
```

Do not assume every HotSpot command or flag exists in every JDK build.

## 4. `PrintCompilation`: watching compilations over time

`-XX:+PrintCompilation` instructs HotSpot to print info whenever a compiler compiles a method or OSR entry. It is a fast starting point to see which methods compile and at which levels.

Run the application with logging:

```bash
java -XX:+PrintCompilation -jar app.jar
```

To save to a file, redirect stdout/stderr per your shell or use the service's logging setup. Capture output both before and after the workload reaches steady state.

An illustrative line may look like:

```text
  125   42       3       com.acme.Calc::mix (18 bytes)
  132   57 %     4       com.acme.Calc::calculate @ 8 (44 bytes)
  145   63       4       com.acme.Calc::mix (18 bytes)
```

Columns and markers can differ across JDKs. Commonly readable fields include:

- **Timestamp/elapsed:** relative timestamp of the event in the process.
- **Compile ID:** identifier of the compilation task.
- **Marker:** may indicate OSR, synchronized method, or special state.
- **Compilation level:** tier level if tiered compilation is active.
- **Method:** class, method name, and sometimes descriptor.
- **Bytecode size / OSR BCI:** bytecode size or bytecode index of the OSR point.

### 4.1. What can a compilation line tell you?

Seeing a method compiled at level 3 and later at level 4 indicates HotSpot used a lower tier before producing a more optimized version. Cross-check compile IDs and timestamps to tell whether lines are compilation versions of the same method or distinct OSR entries.

Seeing a method compiled only at a low tier during the capture window does not prove the JVM never promotes it. The observation window might have ended before profiling completed, the workload might not have been hot enough, or compiler policy did not choose promotion.

### 4.2. `made not entrant` and `made zombie`

Output may include statuses such as:

```text
... made not entrant
... made zombie
```

- **Made not entrant:** the machine-code version is no longer selected for new entries. Frames already running inside it can finish or be handled by runtime mechanisms.
- **Made zombie:** the code version is no longer referenced by active frames and can be reclaimed by code cache management.

A method becoming not entrant does not automatically prove a bug. The JVM may have deoptimized due to invalidated assumptions, replaced an older version with a newer one, observed class hierarchy changes, or managed compiled code lifecycles.

### 4.3. Limits of `PrintCompilation`

`PrintCompilation` is useful for timelines yet does not fully explain why a compiler chose to inline a callee, why a branch was pruned, or why deoptimization occurred. Nor does it show directly how much CPU that method consumes in the workload. Combine `PrintInlining`, `LogCompilation`, or JFR for inline decisions and deeper details.

## 5. `PrintInlining`: understanding inline decisions

Inlining is an optimization where the compiler embeds the callee's body into the caller at the call site. This can eliminate call overhead and unlock downstream optimizations like constant folding, dead-code elimination, or scalar replacement.

On HotSpot, enable it with:

```bash
java -XX:+UnlockDiagnosticVMOptions \
     -XX:+PrintCompilation \
     -XX:+PrintInlining \
     -jar app.jar
```

`PrintInlining` typically prints inline decisions at call sites during compilation. Common messages may indicate:

- Callee was inlined because the call site was hot enough or callee small enough.
- Callee was too big or exceeded inline policy limits.
- Call site was not hot enough or lacked suitable profiles.
- Call site was polymorphic with multiple receiver types.
- Compiler could not inline due to bytecode traits, exception handling, native method, or other limits.

Exact messages depend on compiler/JDK and are not a stable API. Read them as evidence of decisions during that specific compilation, not a promise that identical decisions occur across every workload.

### 5.1. Monomorphic, polymorphic, and megamorphic call sites

A call site can see one common receiver type (monomorphic), a small number of types (polymorphic), or many diverse types (megamorphic). When profiles show one dominant receiver type, the JIT can speculatively inline that implementation and insert a guard to verify the assumption.

Example:

```java
interface PriceRule {
    long price(long base);
}

final class RegularRule implements PriceRule {
    public long price(long base) {
        return base;
    }
}

static long total(PriceRule rule, long base) {
    return rule.price(base);
}
```

If the call site in a workload mainly receives `RegularRule`, the compiler can inline `RegularRule.price()` behind a guard or suitable class hierarchy assumption. If multiple other implementations appear later, the assumption may stop holding and optimized code can deoptimize or recompile with updated profiles.

### 5.2. Not inlining does not mean slow

Inlining helps optimization, though it is not always beneficial. Excessive inlining enlarges machine-code size, pressuring the code cache and instruction cache. A small yet rarely called method may not be worth inlining. Do not force or forbid inlining from a single log line; measure with representative benchmarks.

## 6. `LogCompilation`: saving detailed compilation activity

`-XX:+LogCompilation` instructs HotSpot to write more detailed compiler logs, usually in XML format. You can specify the output file:

```bash
java -XX:+UnlockDiagnosticVMOptions \
     -XX:+LogCompilation \
     -XX:LogFile=hotspot-compilation.xml \
     -jar app.jar
```

The log can include details about:

- Compilation requests, compile IDs, and compiler levels.
- Methods, bytecodes, and OSR entries.
- Profiles or data tied to optimization decisions.
- Inline branches and reasons the compiler accepted/rejected them.
- Uncommon traps, deoptimizations, and runtime assumptions.
- Timing or status of compilation phases, depending on version.

The log format is a HotSpot implementation detail, not a JVMS standard format. Files can grow large and add overhead or I/O. Limit capture duration, store on ample disk space, and avoid leaving it continuously enabled in production without evaluating impact.

### 6.1. Analyzing with JITWatch

JITWatch is an external OpenJDK-ecosystem tool that parses HotSpot compilation logs and maps bytecode to inline/compilation decisions. It is not a mandatory JDK component and requires a version compatible with the log format.

General workflow:

1. Collect `hotspot-compilation.xml` from a reproducible workload.
2. Load the log into JITWatch.
3. Select the class/method under investigation.
4. Inspect bytecode, compile levels, inline trees, and recompilations.
5. Check runtime assumptions or inline rejection reasons at call sites.
6. Compare against CPU samples and latency for the same workload.

Do not treat an isolated inline decision as proof of performance. Determine whether the method sits on a hot path and whether changes improve measured metrics.

## 7. Java Flight Recorder for observing JIT in runtime context

Java Flight Recorder (JFR) captures runtime events over time. Compared to compiler-focused compilation logs, JFR connects compilation with CPU samples, thread activity, GC, allocations, lock contention, and other events in a single recording.

Compiler-related JFR events may include:

| Event | Observable contents |
|---|---|
| `jdk.Compilation` | A method compilation, compiler, compile level, success status, and duration/size if provided by runtime. |
| `jdk.CompilerPhase` | Compiler phase details; granularity depends on settings and version. |
| `jdk.CompilerInlining` | Some runtimes emit events describing inline decisions or callee/caller info. |
| `jdk.Deoptimization` | Deoptimization events and reason/action info when recorded. |
| `jdk.CodeCacheFull` | Indication that the code cache filled or lacked space for compilation. |
| `jdk.SweepCodeCache` / `jdk.CodeCacheStatistics` | Sweep or code cache status info if provided by the runtime. |

Event names, fields, and defaults vary across JDK vendors/builds. Not every event is enabled in every recording profile. Use `jfr metadata` on the file or check the runtime's event list to verify available events.

### 7.1. Starting a recording on a running process

With a JFR-capable JDK and appropriate attach permissions:

```bash
jcmd <pid> JFR.start name=jit-observe settings=profile duration=90s filename=jit-observe.jfr
```

Check recordings:

```bash
jcmd <pid> JFR.check
```

If no duration was specified, stop manually:

```bash
jcmd <pid> JFR.stop name=jit-observe filename=jit-observe.jfr
```

JFR options and capabilities vary by JDK. Run `jcmd <pid> help JFR.start` or `jcmd <pid> help JFR.stop` on the exact runtime to confirm syntax. For a new process, launch a recording from the command line:

```bash
java -XX:StartFlightRecording=filename=jit-observe.jfr,settings=profile,dumponexit=true -jar app.jar
```

`profile` typically captures more data than `default`; recordings still carry overhead and may contain sensitive info like class/method names, stack traces, or environment data. Follow your system's data storage and access policies.

### 7.2. Reading a recording

Summarize the file:

```bash
jfr summary jit-observe.jfr
```

Print compiler events if present:

```bash
jfr print --events jdk.Compilation,jdk.Deoptimization,jdk.CodeCacheFull jit-observe.jfr
```

To inspect phase or inlining events as well, check metadata first:

```bash
jfr metadata jit-observe.jfr
```

Then request only events actually present in the recording/runtime. `jfr print` cannot display an event that was never recorded or does not exist in the active JDK.

### 7.3. Start with the JFR profile or a custom configuration?

`settings=profile` is a convenient starting point for capturing broad performance events. When focusing specifically on JIT, you can create or customize a JFC configuration to enable particular compiler events, set suitable thresholds, and enable stack traces where supported.

Avoid enabling every event at maximum verbosity by default. Excessively dense events produce huge files and perturb the workload. Capture enough data to answer specific questions, then iterate with finer settings if needed.

## 8. Distinguishing compilation events from execution samples

Two data types are frequently confused:

- **Compilation event:** indicates the compiler compiled a method or OSR entry.
- **Execution sample:** indicates which method/stack a thread was running at sampling time.

A method can compile and then barely run afterward. A method can consume heavy CPU without yet being compiled to the optimal tier during the capture window. Nor does a compilation event indicate how much faster the method became.

When reading JFR, combine:

1. `jdk.Compilation` to see which methods compiled and at which levels.
2. CPU/execution samples to see which code consumes CPU.
3. Deoptimization and compiler events to check whether optimized code was invalidated.
4. GC, allocation, thread park, and lock events to rule out other causes.
5. Application latency/throughput metrics to confirm real-world impact.

## 9. Deoptimization: when optimized code no longer fits

The JIT can optimize based on assumptions supported by profiles or class hierarchies. When the runtime detects an assumption no longer holds, the JVM can deoptimize: exit optimized machine code and return to the interpreter or another execution tier, potentially re-profiling and recompiling afterward.

Common scenarios:

- A previously monomorphic call site receives an additional receiver type.
- The class hierarchy changes because a new class loads, invalidating a type assumption.
- A rare branch executes even though the compiler optimized for the common branch.
- Guards/speculations involving null, types, ranges, or runtime conditions fail.
- An uncommon path executes and requires falling back to general handling.

In JFR or compilation logs, `reason`/`action` can identify the cause category. Reason names are HotSpot details and can vary by JDK. Examine deoptimizations alongside stack traces, compile IDs, methods, call sites, and when the workload shifted.

### 9.1. Deoptimization does not necessarily mean an application bug

Deoptimization is a mechanism preserving semantics when optimization assumptions cease to hold. A few deoptimization events can be completely normal. What warrants investigation is frequency, timing, and impact: a hot path repeatedly deoptimizing and recompiling can cause CPU overhead or latency jitter.

### 9.2. Spotting compile/deoptimize loops

When a method repeatedly recompiles:

- Trace compile IDs and compile levels along the timeline.
- Look for deoptimizations/uncommon traps on the same method or call site.
- Check whether the workload shifts receiver types or data distributions.
- Check whether class loading alters class hierarchy assumptions.
- Check whether multiple class/loader versions or agent instrumentation are involved.
- Compare CPU, throughput, and tail latency before and after the event.

Do not just raise thresholds or disable tiered compilation to "quiet" logs. First understand which assumption is invalidated and whether it causes a measurable issue.

## 10. Code cache and compiler queue

JIT-generated machine code is stored in the code cache. The code cache is bounded; under rising pressure, the JVM must manage old nmethods, sweep, or reject/throttle compilation in some cases.

Signs to watch for:

- Events or logs warning the code cache is nearly full/full.
- Compiled method counts climbing rapidly.
- Many methods turning not entrant or being swept.
- Compilation delayed or failing to progress as expected.
- Performance dropping after long runs despite no obvious heap pressure.

On HotSpot, inspect the code cache with `jcmd` if commands are available:

```bash
jcmd <pid> Compiler.codecache
jcmd <pid> Compiler.codelist
```

To see commands actually supported by the runtime:

```bash
jcmd <pid> help Compiler
```

The compiler queue reflects pending compilation work. If the queue builds up, hot methods may not compile in time; this can lengthen warm-up or keep the application running longer in lower tiers. Queue diagnostic command names can vary by build; check `jcmd <pid> help` before running.

### 10.1. Checking code cache flags

View active flags:

```bash
jcmd <pid> VM.flags -all
```

Relevant HotSpot flags can include `ReservedCodeCacheSize`, `InitialCodeCacheSize`, `UseCodeCacheFlushing`, and `TieredCompilation`. Values, flag types, and mutability depend on the JDK. Do not adjust code cache sizing without evidence that it is the bottleneck.

### 10.2. Do not confuse the code cache with the Java heap

The code cache is a JVM-managed native memory region, not the object heap. Increasing `-Xmx` does not directly enlarge the code cache. When a container nears memory limits, account for heap, Metaspace, code cache, thread stacks, and other native allocations together.

## 11. Other JIT diagnostic tools

### 11.1. `jcmd`

`jcmd` attaches to send diagnostic commands to a running JVM. Useful commands can include:

```bash
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags -all
jcmd <pid> Compiler.codecache
jcmd <pid> Compiler.codelist
jcmd <pid> Compiler.queue
```

Not every JDK provides all the commands above. Always check:

```bash
jcmd <pid> help
```

These commands provide point-in-time snapshots, not replacements for continuous JFR or compilation log timelines.

### 11.2. `PrintTieredEvents`

Some HotSpot builds provide `-XX:+PrintTieredEvents` to print details on tiered compilation events. This diagnostic output is detailed and can grow very large. Use it only when investigating tier transition decisions after confirming the flag on the target runtime.

### 11.3. `PrintAssembly` and disassemblers

To inspect generated machine code, HotSpot can support `-XX:+PrintAssembly` in builds equipped with a matching disassembler, typically the `hsdis` library. This is low-level analysis whose output depends on CPU, compiler, and build. Do not start with assembly before identifying hot methods or compile IDs; use JFR/compilation logs first to narrow the scope.

### 11.4. Compiler directives

HotSpot provides compiler directives to adjust compilation behavior for specific methods in certain cases. This is an advanced tool that alters runtime behavior and complicates benchmark comparisons. Use it only with a clear hypothesis, document directives explicitly, and compare against defaults.

## 12. Investigation workflow for compilation decisions

A repeatable workflow:

1. **Ask a concrete question.** For example: "Why didn't method X reach C2?", "Why didn't call site Y inline?", or "Why are there many deoptimizations after loading a plugin?"
2. **Confirm runtime details.** Record JDK vendor/build, VM mode, flags, PID, and compiler configuration.
3. **Drive a representative workload.** Use matching data, concurrency, and request pacing; distinguish warm-up and steady state.
4. **Capture a high-level timeline.** Use `PrintCompilation` or JFR to locate methods, compile levels, OSR, and timestamps.
5. **Gather targeted details.** For inline trees, use `PrintInlining`/`LogCompilation`; for correlation, use JFR events.
6. **Check compiler state.** Use `jcmd` to inspect queues, code cache, and flags if supported by the runtime.
7. **Correlate execution.** Compare compilation against CPU samples, GC, allocations, thread activity, and app metrics.
8. **Form a hypothesis.** For example: polymorphic call site prevented inlining; code cache pressure delayed compilation; or workload wasn't hot enough.
9. **Test one controlled change.** Adjust workload, data, or one purposeful flag while keeping all else fixed.
10. **Re-measure.** Compare latency, throughput, CPU, warm-up duration, and stability—not just compilation log line counts.

## 13. Practical example: observing a hot method

Create a small program:

```java
public class JitObservation {
    static long calculate(int limit) {
        long result = 0;
        for (int i = 0; i < limit; i++) {
            result += mix(i);
        }
        return result;
    }

    static int mix(int value) {
        return (value * 31) ^ (value >>> 2);
    }

    public static void main(String[] args) {
        long checksum = 0;
        for (int round = 0; round < 200; round++) {
            checksum += calculate(100_000);
        }
        System.out.println(checksum);
    }
}
```

Compile:

```bash
javac JitObservation.java
```

### Step 1: View compilation timeline

```bash
java -XX:+PrintCompilation JitObservation
```

Find lines for `calculate` and `mix`. Observe compile levels, compile IDs, and OSR markers if present. Do not expect line-by-line identical output across different JDKs or machines.

### Step 2: View inline decisions

```bash
java -XX:+UnlockDiagnosticVMOptions \
     -XX:+PrintCompilation \
     -XX:+PrintInlining \
     JitObservation
```

Locate the `calculate -> mix` call site. If `mix` is inlined, the compiler can further optimize expressions inside the loop. If not inlined, read the reason logged and check size/profile/compile tier.

### Step 3: Save compilation log

```bash
java -XX:+UnlockDiagnosticVMOptions \
     -XX:+LogCompilation \
     -XX:LogFile=jit-observation.xml \
     JitObservation
```

Open the log with JITWatch if available. Match compile IDs and inline trees against `PrintCompilation` output.

### Step 4: Capture JFR

```bash
java -XX:StartFlightRecording=filename=jit-observation.jfr,settings=profile,dumponexit=true \
     JitObservation
```

After running:

```bash
jfr summary jit-observation.jfr
jfr print --events jdk.Compilation,jdk.Deoptimization jit-observation.jfr
```

If an event is absent from the recording, inspect `jfr metadata` and runtime event settings. Compare the compilation timeline against CPU samples and program execution duration.

### Step 5: Compare warm-up and steady state

Re-run with varying data and iteration counts. Time individual batches to observe initial versus stabilized phases. The demo program illustrates mechanisms rather than serving as a formal benchmark; timings can be skewed by process startup, JIT, GC, CPU frequency, and background system activity.

For serious performance benchmarks, use JMH to manage warm-up iterations, measurement iterations, forks, and dead-code elimination. Avoid writing custom timing loops and drawing conclusions from a single run.

## 14. Interpreting common scenarios

| Observation | Hypothesis to check | Additional evidence |
|---|---|---|
| Method appears only at a low level | Insufficient hotness, incomplete profile, tiered policy, or compiler didn't promote. | Workload duration, compile logs, tiered events, compiler queue. |
| Method has OSR compile but no matching entry compile | Hot loop in a long invocation; method may not have been invoked enough times. | OSR marker, bytecode index, call count, and timeline. |
| Callee does not inline | Too large, polymorphic call site, insufficient hotness, or compiler constraint. | `PrintInlining`, `LogCompilation`, receiver profile. |
| Method repeatedly turns not entrant/deoptimizes | Speculative assumption invalidated or compiled version replaced. | Deoptimization reason, class loading, compile IDs, and workload shifts. |
| Compilation queue grows | Compilers cannot keep up with requests or compilation burst occurred. | Queue snapshots, compiler threads, CPU saturation, and warm-up. |
| Code cache nearly full | Too much compiled code or cache pressure. | `Compiler.codecache`, `jdk.CodeCacheFull`, flags, and compiled method count. |
| High CPU in compiler threads | JIT compiling heavily or running complex optimizations. | JFR thread samples, compilation events, compiler phase durations. |
| Slow startup yet good steady state | Initial warm-up/compilation cost or class loading. | JFR startup recording, compilation timeline, class loading, and GC. |

These are investigative hypotheses, not automatic conclusions. Always verify against application metrics and environmental conditions.

## 15. Common interpretation errors

| Misconception | Accurate understanding |
|---|---|
| A compiled method means the method consumes heavy CPU. | Compilation events show only compilation; execution samples are needed to know whether it is hot. |
| Not seeing a method in logs means the JVM didn't compile it. | Logging may have started late, stopped early, been filtered, or the runtime used another compiler. |
| Level 4 is always better in every case. | Higher tiers optimize deeper yet incur compile cost, code size, and assumptions; measure first. |
| `made not entrant` is an application error. | It is an nmethod lifecycle state; check reason, frequency, and impact. |
| Every deoptimization is abnormal. | Deoptimization is a valid mechanism; worry only when frequency or cost impacts the workload. |
| Inlining always makes things faster. | Over-inlining enlarges code size and pressures instruction/code caches. |
| JFR records every compiler decision by default. | Events and fields depend on JDK, profile, and recording configuration. |
| `PrintCompilation` explains why inlining failed. | Use `PrintInlining` or `LogCompilation` for deeper details. |
| Increasing `-Xmx` fixes a full code cache. | Code cache is a separate region from the Java heap; check code cache config and status. |
| One benchmark run suffices to judge a JIT change. | Warm-up, multiple forks/iterations, and representative workloads are needed; JMH suits JVM benchmarks. |

## 16. Checklist for collecting JIT evidence

Before drawing conclusions on a compilation decision, check:

1. Are PID, JDK vendor/build, and HotSpot/VM implementation confirmed?
2. Are exact command line and active flags saved?
3. Does the workload exercise the target code paths?
4. Does the recording cover both warm-up and steady state?
5. Does `PrintCompilation` show the needed compile IDs, tiers, and OSR markers?
6. Were `PrintInlining`/`LogCompilation` used when the question involves inlining?
7. Does JFR contain required compiler/deoptimization events for the right time window?
8. Were `jcmd` compiler queue/code cache checked if compiler pressure is suspected?
9. Were compilation events distinguished from CPU samples and application metrics?
10. Do you have a baseline and re-measurement with a single controlled change?

## 17. Self-check

**Scenario 1:** `PrintCompilation` shows a method with an OSR line. What does that tell you?

**Hint:** The JVM compiled an entry to transition an active frame, usually in a hot loop, to compiled code. This is not necessarily the normal-entry version of the method.

**Scenario 2:** `PrintCompilation` shows a method compiled at level 4. Can you conclude that method consumes most of the CPU?

**Hint:** No. You need CPU/execution samples or a profiler to determine actual CPU consumption.

**Scenario 3:** `PrintInlining` reports a callee is too big. Should you force inlining right away?

**Hint:** No. Verify whether the call site is hot and critical, measure code size/CPU impact, and only then consider directives.

**Scenario 4:** A method deoptimizes after a new plugin class loads. Which hypothesis should you check?

**Hint:** The JIT may have relied on a prior class hierarchy or receiver type; loading a new class can invalidate a speculative assumption.

**Scenario 5:** JFR has `jdk.Compilation` but lacks `jdk.CompilerInlining`. Does that mean zero inlining happened?

**Hint:** No. The inlining event may be unsupported or disabled in the recording; check metadata, settings, and use `PrintInlining`/`LogCompilation` if needed.

**Scenario 6:** Code cache reports full while the Java heap still has plenty of room. Why?

**Hint:** The code cache is a separate native memory region for JIT machine code, not part of the Java heap.

**Scenario 7:** Extending warm-up makes a benchmark faster. Can you conclude the production app will speed up proportionally?

**Hint:** No. Production-like workloads, forks, concurrency, environment, and process lifetimes are required; JMH supports controlled measurement.

## Conclusion

JIT decisions should be read as a sequence of events over time: a method gets hot, enters the compiler, may get inlined and optimized, and may later deoptimize or be replaced when runtime assumptions change. `PrintCompilation` supplies the timeline, `PrintInlining` and `LogCompilation` explain compiler reasoning, JFR puts those events alongside CPU/GC/thread context, and `jcmd` offers queue, flag, and code cache snapshots. Only by combining these sources with workload and application metrics can you determine whether a compilation decision genuinely impacts performance.
