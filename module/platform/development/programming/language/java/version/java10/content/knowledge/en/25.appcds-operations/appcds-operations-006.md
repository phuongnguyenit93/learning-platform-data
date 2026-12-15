# `-Xshare:off` Mode for Creating a Control Baseline When Operating AppCDS (Java 10+)

## 1. Objective and Key Takeaway

**Application Class-Data Sharing (AppCDS)** is a HotSpot JVM capability that lets the JVM use pre-prepared class data from a shared archive, reducing part of class loading overhead and potentially improving startup time or memory consumption across JVMs sharing the same class data. AppCDS was introduced in **JDK 10 via JEP 310**; the underlying CDS mechanism existed earlier and continued evolving in subsequent JDKs.

To know how much benefit CDS/AppCDS **actually delivers**, you first need a control baseline. The option:

~~~bash
java -Xshare:off -jar app.jar
~~~

is used by HotSpot to **disable class data sharing** for that run. This is an important control configuration because it removes the benefit of **both the JDK's base shared archive and any custom AppCDS archive**.

**However:** `-Xshare:off` **does not turn off AppCDS alone**. Therefore, if you take the difference between an `-Xshare:off` run and an AppCDS run and claim the entire gap comes from sharing *application classes*, you have **lumped in the benefit of base CDS**.

To evaluate clearly, distinguish **three configurations**:
1. **A — CDS OFF:** `-Xshare:off` to measure without shared class data.
2. **B — Default CDS:** `-Xshare:auto` (or letting the JVM use its default) **without specifying a custom AppCDS archive**.
3. **C — CDS + AppCDS:** using the same JDK and application with a **dynamic application archive** created and verified in use.

When all other conditions stay consistent:
- **A vs. B** identifies the benefit of base CDS.
- **B vs. C** is the proper comparison for evaluating the incremental contribution of AppCDS.
- **A vs. C** reflects the **combined** benefit of base CDS and AppCDS; do not attribute that entire delta solely to application classes.

This lesson belongs to **AppCDS Operations** and dives into using `-Xshare:off` for practical benchmarks, verifying the JVM disabled CDS, avoiding confounding variables, and reading measurements accurately. Examples run standalone on **JDK 17+**, while clearly noting differences from **AOT cache in modern JDKs**.

## 2. Which Costs Does CDS/AppCDS Target?

A JVM startup involves many tasks:

~~~text
Spawn Java process
    │
    ▼
JVM bootstrap / runtime initialization
    │
    ▼
Locate classes, read class/JAR, parse and prepare metadata
    │
    ▼
Loading / linking / initialization as needed
    │
    ▼
Framework init, object allocation, I/O, network, database...
    │
    ▼
Application reaches ready state / serves first request
~~~

This is only a **conceptual model**; in practice, classes can load lazily (*lazy loading*) and preparation steps are not strictly linear as shown.

CDS/AppCDS targets reusing **prepared class data** from an archive. Classes eligible to use the archive avoid repeating part of tasks like reading and parsing class files and building metadata the traditional way.

However, traditional CDS **does not eliminate**:
- Class initialization per Java semantics; `static initializer` blocks required per process still run.
- Dependency injection, framework, configuration, and business object initialization.
- Network/database latency and reading application input data.
- JIT compilation or overall application warmup.
- All class loading operations, since some classes may be absent from the archive or ineligible for it.

Consequently, a trustworthy benchmark must measure **startup or resources at a business milestone**, rather than assuming every difference stems from a specific class.

### Effect Size Depends on Workload

If a small CLI primarily runs `main` very briefly, CDS gains can be noticeable relative to total runtime. If a service spends several seconds waiting on a database, saving tens of milliseconds in class loading may be overshadowed.

There is no speedup percentage **guaranteed by the JDK** across all applications. Only report numbers after measuring under real conditions.

## 3. `-Xshare` Options: `off`, `auto`, `on`

Per HotSpot `java` launcher documentation, the three common modes are:

| Option | Behavior | When to Use |
| --- | --- | --- |
| `-Xshare:off` | **Does not attempt to use shared class data** | Control baseline, diagnosing CDS impact |
| `-Xshare:auto` | Uses an archive if possible; usually the default | Normal runs, measuring default CDS |
| `-Xshare:on` | **Requires** an archive to be used; exits with error if unable | Testing archive validity/compatibility |

**Production note:** Oracle states `-Xshare:on` is mainly for **testing** and should not be set blindly as a production default: an unsuitable archive can prevent the JVM from **starting**. In production, typically leave `auto` or the recommended config for your release/distribution, and inspect logs to confirm real behavior.

**`-Xshare:off` is not a simulated "slow machine mode."** It simply disables using shared class data. It does not throttle CPU quota, disable JIT, change GC, limit memory, or simulate slow network conditions.

### Why Does `-Xshare:off` Differ from "No Application Archive"?

A modern JDK usually ships with a **base CDS archive** holding core JDK classes. Running:

~~~bash
java -jar app.jar
~~~

allows HotSpot to use the **default archive** even without passing `-XX:SharedArchiveFile=...`.

Thus "running without AppCDS flags" does not mean **CDS is off**. Only:

~~~bash
java -Xshare:off -jar app.jar
~~~

is explicitly **CDS off**.

**Do not attach `-Xshare:off` to a dynamic archive creation command** like `-XX:ArchiveClassesAtExit` expecting the JVM to disable sharing and create a dynamic archive normally at the same time. Create the archive in a separate training run, then use `-Xshare:off` in a separate **baseline run**. Although `-Xshare:off` appears in some workflows to **collect a class list via `-XX:DumpLoadedClassList`**, that is a data collection step distinct from runtime archive usage.

## 4. Separating the Three Benchmark Questions Precisely

**Question A: Does CDS in general help the application?**  
Compare **A = CDS off** with **B = default CDS** in the same environment. The difference reflects core JDK classes plus CDS improvements automatically utilized by the runtime.

**Question B: Does an application archive add further benefit?**  
Compare **B = base CDS** with **C = base CDS + AppCDS archive**. This is the primary comparison for a team considering deploying an application archive.

**Question C: How much total benefit does the whole sharing mechanism provide vs. no sharing?**  
Compare **A = off** with **C = AppCDS**; this is the **combined benefit**, and must not be reported as "AppCDS alone is X% faster" without breaking down scope.

| Comparison | Valid Interpretation | Invalid Conclusion |
| --- | --- | --- |
| A vs B | Impact of default CDS | Exact standalone benefit of the application archive |
| B vs C | Incremental impact of AppCDS, if C actually used the app archive | That CDS was completely off in B |
| A vs C | Combined impact of base CDS + AppCDS | That all differences come solely from application classes |
| A vs A (repeated) | Noise level of the non-CDS baseline | Zero variation from OS/JVM |
| B vs B (repeated) | Noise level of default CDS | That one faster run proves stable gain |

For solid conclusions, examine not just **mean time** but also **median, percentiles, and dispersion** across runs.

## 5. Standalone Java 17+ Program for Practice

This program is intentionally small and includes a nested class with a **static initializer** to confirm that CDS/AppCDS optimizes loading **class data**, without skipping Java class initialization side effects.

Create **AppCdsBaselineDemo.java**:

~~~java
public class AppCdsBaselineDemo {

    static final class Calculator {
        static {
            System.out.println("Calculator initialized");
        }

        static int multiply(int left, int right) {
            return Math.multiplyExact(left, right);
        }
    }

    public static void main(String[] args) {
        System.out.println("Application started");
        System.out.println("result = " + Calculator.multiply(7, 3));
        System.out.println("Application ready");
    }
}
~~~

This is a **complete program**. It uses only Java SE, requiring no external dependencies.

### Compile and Package as a JAR

Run in a **new practice directory** containing the source file above:

~~~bash
mkdir build
javac --release 17 -d build AppCdsBaselineDemo.java
jar --create --file=appcds-baseline.jar --main-class=AppCdsBaselineDemo -C build .
~~~

Breakdown:
- `javac --release 17` targets Java 17 language, APIs, and class-file format.
- `-d build` places class files in the output directory.
- `jar --create` packages **both the main class and nested class** into `appcds-baseline.jar`.
- `--main-class=AppCdsBaselineDemo` enables running via `java -jar`.
- JAR packaging is used for the AppCDS exercise because certain traditional HotSpot CDS workflows have **restrictions on classpaths containing non-empty class directories**.

`mkdir build` assumes `build` does not yet exist; if working inside an existing project, pick a dedicated output directory to avoid overwriting other data.

### Run Correctness Check

~~~bash
java -jar appcds-baseline.jar
~~~

**Application output, identical across all three modes A/B/C:**

~~~text
Application started
Calculator initialized
result = 21
Application ready
~~~

`Calculator initialized` appears when `Calculator` is first used. Each independent JVM launch must still perform valid class initialization; traditional CDS **does not snapshot a static initializer run to skip it in subsequent runs**.

**Important:** this example tests only **correctness and operational workflow**. Because the program is tiny, real timing differences can be smaller than system noise. Performance conclusions require a representative application and multi-iteration measurements.

## 6. Configuration A — `-Xshare:off` as the Baseline

Run the same JAR with CDS disabled:

~~~bash
java -Xshare:off -jar appcds-baseline.jar
~~~

**Application stdout:**

~~~text
Application started
Calculator initialized
result = 21
Application ready
~~~

Meaning:
- The JVM **does not use shared class data** from an archive.
- Classes still load, verify/link/initialize per Java/VM rules as usual.
- Calling `Calculator.multiply(7, 3)` still returns `21`.
- JIT, garbage collector, class loading, and Java modules are not disabled.

Measurement A is the **"CDS not used"** baseline, not a "JVM with zero optimizations" baseline.

### Verifying A Genuinely Uses No Shared Classes

On HotSpot supporting Unified Logging:

~~~bash
java -Xshare:off -Xlog:class+load=info -jar appcds-baseline.jar
~~~

Additional class loading lines will be printed. **Do not treat logs as fixed stdout**; formatting and line counts vary by JDK, OS, and distribution.

To verify, inspect the loading source of typical classes and ensure they are not reported as loaded from **`shared objects file`** when CDS is off. `Calculator` and `AppCdsBaselineDemo` should load from the application JAR in case A.

Another diagnostic command:

~~~bash
java -Xshare:off -Xlog:cds=info -jar appcds-baseline.jar
~~~

However, the count and content of `cds` log lines in `off` mode can vary. **Do not rely on an exact fabricated log string**; combine launch configuration, class source logs, and runtime documentation.

**Do not enable verbose class logging during primary timing runs**, as printing hundreds or thousands of lines slows startup and skews results.

## 7. Configuration B — Default CDS Without a Custom Application Archive

Run:

~~~bash
java -Xshare:auto -jar appcds-baseline.jar
~~~

Or on a JDK with CDS enabled by default:

~~~bash
java -jar appcds-baseline.jar
~~~

**Application stdout:**

~~~text
Application started
Calculator initialized
result = 21
Application ready
~~~

Here HotSpot **may use the JDK's default archive**. Core platform class data can be mapped from the shared archive, while classes in `appcds-baseline.jar` are **not necessarily** in the default archive.

If a JDK lacks a default archive, or flags/conditions prevent CDS, `auto` mode might not use an archive. Therefore:
- Do not claim "B definitely uses sharing" without verifying.
- Do not call "B full AppCDS mode."
- For the A/B comparison to be meaningful, verify that base CDS is actually active in B.

### Checking Platform Classes Loaded from the Archive

~~~bash
java -Xshare:auto -Xlog:class+load=info -jar appcds-baseline.jar
~~~

In compatible HotSpot versions, some platform classes will log a source:

~~~text
source: shared objects file
~~~

This is a **text pattern to look for in JVM logs**, not application stdout. Some VMs/JDKs may add archive region info like `shared objects file (top)` or use a different log format.

## 8. Configuration C — AppCDS with a Custom Archive

### 8.1. Creating a Dynamic Archive via a Training Run

Dynamic archive creation supported in **JDK 17+**:

~~~bash
java -XX:ArchiveClassesAtExit=appcds-baseline.jsa -jar appcds-baseline.jar
~~~

This command:
1. Starts the **actual program** in a training run.
2. Lets the VM observe which classes were used.
3. Instructs HotSpot to write a dynamic CDS archive `appcds-baseline.jsa` upon exit if eligible.

Use an **unused archive name** or refresh in a controlled way. Avoid accidentally reusing an old archive from a different JDK/JAR. Only proceed to using the archive after training succeeds and the new artifact is valid.

**During the archive creation step:**
- Do not add `-Xshare:off` to the same dynamic archive creation run in this pattern.
- Use the exact JDK, JAR, and classpath/module setup that will be used in the benchmark.
- Ensure the directory is writable for the archive.
- If the real app has multiple execution paths, training must represent the paths you want to optimize.
- Be aware that running training can trigger business side effects (sending email, calling APIs, writing DB...). Use a safe training environment.

**Application stdout during training** remains the four lines from section 5, though the JVM may emit additional diagnostic messages depending on configuration and version. **Do not include the archive creation run as a normal C runtime startup sample** in the A/B/C comparison: it performs extra work writing the archive at exit.

### 8.2. Using the Dynamic Archive in Subsequent Runs

~~~bash
java -Xshare:auto -XX:SharedArchiveFile=appcds-baseline.jsa -jar appcds-baseline.jar
~~~

When the archive is compatible and used, HotSpot can load **application classes present in the archive** in addition to platform classes. This command is configuration **C**.

**Application stdout remains:**

~~~text
Application started
Calculator initialized
result = 21
Application ready
~~~

The difference is not in the program's answer, but in the **cost of loading/preparing class data**. Never use business output directly to infer that an archive was used.

### 8.3. Confirming Application Classes Load from the Shared Archive

Run a diagnostic pass **outside the benchmark**:

~~~bash
java -Xshare:auto -XX:SharedArchiveFile=appcds-baseline.jsa -Xlog:class+load=info -jar appcds-baseline.jar
~~~

Look for classes named:
- `AppCdsBaselineDemo`;
- `AppCdsBaselineDemo$Calculator`.

If the classes load from the archive, Unified Logging in compatible JDKs will show a source like:

~~~text
source: shared objects file
~~~

This is a **log pattern**, with no guarantee of identical verbatim lines across JDKs. If only `java.lang.String` or other JDK classes show as shared, you **have not proved application classes are in the AppCDS archive**.

You can also inspect:

~~~bash
java -Xlog:cds=info -XX:SharedArchiveFile=appcds-baseline.jsa -jar appcds-baseline.jar
~~~

These log lines help detect incompatible or unmapped archives. Use logs to verify **C is genuinely active**, then turn logging off when timing.

## 9. Do Not Confuse JVM Option Position with Application Arguments

JVM flags must come **before** `-jar` (or before the main class depending on invocation):

~~~bash
# CORRECT: -Xshare:off is passed to the JVM.
java -Xshare:off -jar appcds-baseline.jar
~~~

However:

~~~bash
# WRONG if you intend to disable CDS:
java -jar appcds-baseline.jar -Xshare:off
~~~

In the second command, after `-jar appcds-baseline.jar`, the string `-Xshare:off` becomes an **argument to `main(String[] args)`**, not a JVM option. Because the example program ignores `args`, it still prints all four lines normally, misleading users into thinking the mode took effect.

**Lesson:** do not just check that the program "runs." Verify both command ordering and class loading sources when checking CDS state.

### Do Not Mix Flags for A and C

Do not construct a contradictory benchmark command meaning "both disable CDS and request an AppCDS archive":

~~~bash
# Do not use as configuration C.
java -Xshare:off -XX:SharedArchiveFile=appcds-baseline.jsa -jar appcds-baseline.jar
~~~

In intent, `-Xshare:off` says not to use shared data; specifying an archive does not turn that configuration into AppCDS. Depending on the JDK, certain flag combinations may be ignored, warned about, or rejected; **do not rely on out-of-contract behavior—keep A/B/C configurations distinct**.

## 10. How to Measure Startup So Results Are Trustworthy

### 10.1. Choose a "Ready" Milestone

A short CLI can measure **total process time** from launch to exit. A server service usually has a better milestone:
- Time from process creation until reporting **readiness**;
- Time to **first successful request**;
- Time until service registration or configuration loading completes.

`System.nanoTime()` at the start of `main()` **does not cover full JVM startup**, because many classes already loaded **before `main` ran**. To measure whole-process startup, use an external timer or appropriate tracing.

### 10.2. Minimal Timing Commands on Linux/macOS

If `/usr/bin/time` is available:

~~~bash
/usr/bin/time -p java -Xshare:off -jar appcds-baseline.jar
/usr/bin/time -p java -Xshare:auto -jar appcds-baseline.jar
/usr/bin/time -p java -Xshare:auto -XX:SharedArchiveFile=appcds-baseline.jsa -jar appcds-baseline.jar
~~~

The timing utility prints `real`, `user`, and `sys` per OS capability. **Do not hardcode fixed timing numbers**, as they depend on hardware speed, thermal state, CPU load, OS page cache, and many other factors.

In Windows PowerShell, for an equivalent wall-clock measurement:

~~~powershell
Measure-Command { & java -Xshare:off -jar appcds-baseline.jar | Out-Null }
Measure-Command { & java -Xshare:auto -jar appcds-baseline.jar | Out-Null }
Measure-Command { & java -Xshare:auto -XX:SharedArchiveFile=appcds-baseline.jsa -jar appcds-baseline.jar | Out-Null }
~~~

These are **illustrative commands**. The `java` path and working directory must match across runs, and the pipe adds small overhead that must stay consistent.

**Do not draw conclusions from three single runs.** The commands above are only an initial check; serious benchmarks require many iterations.

### 10.3. Measure Many Iterations and Avoid Order Bias

Basic procedure:
1. Pin **JDK build/vendor, JAR and dependencies, paths, classpath/module path**.
2. Keep all other JVM options **identical** across A/B/C, such as heap limits, GC, and logging. Vary only the factor under study.
3. **Never count the archive training/dump run** as a C startup sample.
4. Run **many iterations**, each spawning a new JVM process; do not treat multiple method calls inside one process as multiple startup samples.
5. Alternate or interleave A/B/C order so C does not always benefit from a warmer OS page cache than A.
6. Track **wall-clock time**, median, 90th/95th percentiles, and spread. CPU time can also be recorded, but do not substitute CPU time for startup-to-ready.
7. Avoid verbose class loading logs, heavy profiling, and `-XX:+PrintCompilation` during main timing runs unless present across all configurations.
8. Pin CPU quota/container limits; avoid uncontrolled backups, antivirus scans, and background jobs.
9. Verify the program produces the **exact same correct results** and reaches the same readiness milestone.
10. When multiple JVMs run on one host, measure shared/private/PSS memory if tools support it, not just total RSS.
11. Record **JDK version, OS, CPU architecture, archive creation method**, measurement date, and full configuration.
12. Do not attribute one faster run to CDS alone if measurement noise exceeds the difference.

### Suggested Results Recording Table

| Run | Configuration | Java Build | JAR Hash/Version | Startup-to-Ready (ms) | Notes |
| --- | --- | --- | --- | ---: | --- |
| 1 | A — `-Xshare:off` | Fixed | Fixed | Actual measurement | Cold/warm cache |
| 2 | B — Base CDS | Fixed | Fixed | Actual measurement | Verify base archive |
| 3 | C — AppCDS | Fixed | Fixed | Actual measurement | Verify app classes |
| ... | Repeat, alternate order | Fixed | Fixed | Actual measurement | Multi-run statistics |

**This is a template table to fill in yourself**, not fabricated benchmark results.

## 11. How to Calculate Startup Differences Without Inflating Results

Suppose a **purely hypothetical dataset used only to explain the math**, not an experiment:

| Branch | Hypothetical Median Startup |
| --- | ---: |
| A: CDS off | 500 ms |
| B: Default CDS | 450 ms |
| C: CDS + AppCDS | 420 ms |

Then:

- Benefit of base CDS vs. off: `(500-450)/500 = 10%` time reduction relative to **A**.
- Incremental benefit of AppCDS vs. base CDS: `(450-420)/450 ≈ 6.67%` reduction relative to **B**.
- Total benefit from off to AppCDS: `(500-420)/500 = 16%` reduction relative to **A**.

**Do not add 10% and 6.67% and call it a 16.67% total benefit**, because those percentages use different denominators.

Also distinguish **time reduction** from **speedup factor**:
- Time reduction from 500 to 420 ms: `16%`.
- Speedup factor `500/420 ≈ 1.19x`.

**Reminder:** the numbers 500/450/420 ms are purely **arithmetic illustrations** and must never be reported as real CDS measurements.

## 12. Memory Control Comparison: RSS, PSS, and Shared Pages

CDS/AppCDS does not only affect startup; it can also reduce duplication of **read-only metadata** across JVMs using the same archive.

However, memory measurement requires care:

| Metric | Meaning | Interpretation Risk |
| --- | --- | --- |
| Java heap used/committed | Object heap and GC memory | Excludes VM metadata/shared archive regions |
| RSS | Resident physical pages attributed to a process | Shared pages can appear in the RSS of **multiple processes** |
| PSS | Splits shared resident pages proportionally across sharers | Better for measuring aggregate footprint of multiple processes |
| Private dirty / USS | Memory private to the process | Highlights unshared footprint |
| Native memory statistics | Metaspace, VM structures... | Requires version-appropriate tools and accounting |
| Mapped archive bytes | Portion of archive mapped into address space | Does not mean all pages are resident or exclusively consuming RAM |

If three JVMs map the same read-only region, each JVM may count that region in its RSS. Summing all three RSS values **does not equal** the unique physical pages in use.

To evaluate memory:
1. Compare **A/B/C** with the same instance count, workload, and heap/GC settings.
2. Inspect PSS, private/shared pages, or equivalent metrics when available.
3. Measure at the same startup/ready state and after the same representative work.
4. Never infer memory usage solely from the `.jsa` file size on disk.
5. Separate footprint for **one JVM** vs. **multiple JVMs on the same host**: CDS sharing benefits often show more clearly in the multi-JVM case.

`-Xshare:off` is a valid baseline for observing "no shared class metadata"; however, all variations in **heap objects, GC, and JIT** must still be controlled in experiments.

## 13. Conditions for Measurement C to Actually Use AppCDS

An archive named `appcds-baseline.jsa` existing **does not guarantee the JVM uses it**.

Reasons an archive may be unused or miss target classes:
- **JDK build/version** differs from archive creation time.
- JAR changed, or classpath/module options are incompatible.
- Missing read permission or corrupted archive file.
- Certain VM flags/conflicting module options disable CDS.
- Classes were not loaded during training or are ineligible for archiving.
- Dynamic class loaders/frameworks/plugins generate classes under different conditions than training.

If C falls back to running without the archive, comparing B vs. C will not reflect AppCDS gains, even if both commands look "syntactically right."

### `auto` Mode and Compatibility

`-Xshare:auto` enables sharing **when possible**, not as a guarantee the archive is always used. When verification is required, inspect `-Xlog:cds` and `-Xlog:class+load` on a separate diagnostic run. If *fail-fast* verification is needed in test environments, `on` can help, provided you understand the risk of the JVM failing to start when the archive is unusable.

### Changing JDK or JAR After Training

Whenever application artifacts or runtimes change, regenerate the archive. Never use "the `.jsa` filename stayed the same" as proof of compatibility.

A sound deployment workflow:
- Build and package the **official JAR**.
- Create the archive using the JDK/container image used in deployment.
- Keep the **JAR + archive pair** versioned together in release artifacts.
- After upgrading the JDK or changing dependencies, regenerate the archive and verify.
- Use archives only from trusted sources; protect write permissions and integrity.

## 14. Limits of `-Xshare:off` in Newer JDKs with AOT Cache

Starting in JDK 24, HotSpot introduced **Ahead-of-Time (AOT) cache** mechanisms expanding optimizations prepared before application execution. JDK 25 added more convenient command-line options for AOT workflows. This is an evolution of the JVM, not identical to Java 10 AppCDS.

Therefore, before benchmarking on JDK 24/25+, identify **what you intend to disable/compare**:
- **Traditional CDS**, controlled by `-Xshare:off`/`auto`.
- **AOT cache**, selected via `-XX:AOTCache`, `-XX:AOTMode` options depending on version.
- Other active optimizations like JIT/GC, which are **not disabled** by `-Xshare:off`.

On JDKs supporting the new AOT modes, a related test configuration might be:

~~~bash
java -XX:AOTMode=off -jar appcds-baseline.jar
~~~

**This flag belongs to newer JDKs with `AOTMode` (such as JDK 25); do not use it on JDK 17.** Per JDK 25 documentation, `AOTMode=off` means **do not use an AOT cache**. It is used when the benchmark question concerns modern AOT cache improvements, and does not automatically replace the A/B/C AppCDS principles on JDK 17.

**Do not arbitrarily mix new AOT flags with `-Xshare:off` and old `.jsa` archives** assuming all combinations share the same semantics. Read the launcher documentation for your **exact JDK build**; on JDK 25, default AOT modes and fallback behavior differ from traditional dynamic CDS archive logic.

### Designing a Benchmark When Migrating to AOT Cache

Clearly state:
1. Which feature and artifact are measured: **base CDS archive**, **AppCDS `.jsa`**, or **AOT cache `.aot`**.
2. Which control branch disables caching per the **exact runtime contract**.
3. That the cached branch **loaded successfully** and was verified via appropriate logs (e.g., `-Xlog:aot` on newer HotSpot).
4. That training/assembly runs separately from runtime measurements, unless cache creation itself is what is being measured.
5. That application JAR, JDK, OS/CPU, and compatibility-affecting JVM flags are consistent.

**Overarching message:** a baseline called "OFF" must genuinely disable the exact **component under study** without silently altering other variables.

## 15. Things `-Xshare:off` Does Not Do

| Misconception | Reality |
| --- | --- |
| "Turning off CDS means the JVM stops loading classes" | The JVM still loads/links/initializes classes per Java semantics; it just skips class data sharing |
| "Turning off CDS also turns off JIT" | False; **`-Xint`** relates to interpreted-only mode, not `-Xshare:off` |
| "Turning off CDS also turns off GC" | False; GC runs per normal JVM configuration |
| "Turning off CDS makes the program return different results" | Must never alter correctness; if results differ, investigate bugs or other factors |
| "Turning off CDS clears all OS/JVM caches" | False; OS page cache, buffers, JIT, and other caches remain |
| "Turning off CDS measures the standalone cost of AppCDS" | Inaccurate if compared directly against C; A also disables base CDS |
| "Not passing `SharedArchiveFile` means CDS is off" | False; JDKs normally include a base CDS archive |
| "Every Java SE VM must support `-Xshare`" | No; it is a HotSpot/JVM-specific option—check your distribution |
| "Running `-Xshare:on` is always better for production" | No; risks startup failure when the archive is unusable |
| "`-Xshare:off` makes the JVM behave identically to an old JDK" | No; it only toggles class data sharing; all other JDK optimizations remain |

Another common error is accidentally placing a JVM option **after** `-jar`, turning it into an argument to `main` and invalidating the control run.

## 16. Common Pitfalls When Benchmarking AppCDS

### Pitfall 1 — Only Two Branches: `off` and `AppCDS`

Without branch **B — Default CDS**, you cannot separate savings from the JDK base archive. Include B to accurately report the application archive's contribution.

### Pitfall 2 — Failing to Verify C Actually Uses the Archive

If the archive is incompatible or target classes are missing from it, "mode C" may not reflect AppCDS as intended. Verify class sources via logs.

### Pitfall 3 — Counting the Training Run as a Mode C Performance Sample

Training with `ArchiveClassesAtExit` adds archive collection/dumping overhead, so it does not represent runtime **reading** of the archive on subsequent runs.

### Pitfall 4 — Different JDKs or JARs Across Branches

When JDK builds, classpaths, dependencies, or flags differ, claims like "CDS saves X ms" fail to isolate cause. Pin artifacts and configuration, varying only CDS flags.

### Pitfall 5 — Measuring Only Once

Startup is affected by JIT/OS page cache, frequency scaling, CPU quota, I/O, and background load. Run many iterations, vary ordering, and report distribution metrics.

### Pitfall 6 — Printing Heavy Logs During Benchmarks

`-Xlog:class+load=info` can slow down the process. Enable logging on diagnostic runs and disable it during timing runs.

### Pitfall 7 — Measuring Only Inside `main`

JVM bootstrap and early class loading happen before `main`. To measure full startup, use external timers or readiness/launcher milestones.

### Pitfall 8 — Confusing Reduced Startup Time with Higher Throughput

Lower startup-to-ready time does not automatically prove higher steady-state throughput. Benchmark post-warmup workloads separately.

### Pitfall 9 — Summing RSS Across Multiple JVMs as Unique Physical RAM

Shared archive pages may be counted in each process's RSS. PSS/shared-private memory metrics are more appropriate for measuring memory sharing.

### Pitfall 10 — Reusing an Old Archive with a New JDK/JAR

Archives depend on build and classpath. Regenerate the archive whenever changing JDK, JAR, dependencies, or key runtime conditions.

### Pitfall 11 — Concluding CDS Is Active Just Because `-Xshare:auto` Is Present

`auto` means **use when possible**, not a guarantee it was actually used. Check logs and verify archive status.

### Pitfall 12 — Placing `-Xshare:off` After the JAR Name

There the flag may simply become `args` for `main`, tricking the benchmark into thinking CDS was off when JVM configuration never changed.

### Pitfall 13 — Treating All New AOT Optimizations as Legacy AppCDS

On JDK 24/25+, AOT cache has its own mechanisms and flags. Choose baselines matching the cache under test rather than mixing arbitrarily.

### Pitfall 14 — Reporting a Speedup Percentage Without Environment or Variance

A report claiming "20% faster" without JDK, OS, CPU, JAR, iteration count, spread, and startup definition is **not reproducible**.

## 17. Practical Workflow Template for Operations Teams

A deployment/measurement workflow can include these steps.

**Step 1 — Pin artifacts and runtime.**  
Verify `java --version`, JAR version, CPU/OS, and JVM options. With containers, pin the image digest or equivalent release.

**Step 2 — Define the measurement milestone.**  
For CLIs: process time from launch to exit. For web services: readiness or first successful response. Never swap milestones without noting it explicitly.

**Step 3 — Create the archive.**  
Run `ArchiveClassesAtExit` training once in a safe environment using the right JAR/runtime.

**Step 4 — Validate the archive.**  
Enable `-Xlog:cds` and `-Xlog:class+load` in a separate pass; verify application classes appear in the shared archive.

**Step 5 — Measure A/B/C.**  
Run all three configurations with all other options unchanged. Alternate execution order, repeat enough iterations, and record raw data.

**Step 6 — Analyze.**  
Compute medians, percentiles, absolute difference (ms), and relative difference (%), clearly stating which baseline is the denominator. Supplement with PSS/private pages when needed.

**Step 7 — Verify correctness.**  
The application must complete the same tasks, pass the same tests, and yield equivalent business results across all three branches.

**Step 8 — Operational decision.**  
If B is close to C, an application archive may offer negligible extra gain for that workload. If C consistently beats B and training/deploy overhead is acceptable, consider deploying AppCDS. Never decide from a single run.

**Step 9 — Re-verify after changes.**  
When JDK, JAR, dependencies, or startup paths change, rebuild the archive and re-benchmark.

**Step 10 — Preserve fallback capability.**  
Production should have a safe strategy when an archive is invalid, avoiding startup outages caused by mandatory sharing flags.

## 18. Knowledge Self-Check

**Question 1.** What does `-Xshare:off` do?

**Answer:** Instructs HotSpot **not to attempt to use shared class data**, disabling CDS for that run. The JVM still executes the program normally.

**Question 2.** Does `-Xshare:off` disable only the application archive while keeping base CDS?

**Answer:** No. It disables both base CDS and AppCDS, serving as the **no class data sharing** baseline.

**Question 3.** Why does comparing A = off with C = AppCDS fail to isolate the standalone benefit of AppCDS?

**Answer:** Because C may use both base CDS and the app archive, whereas A disables both. You need B = base CDS to isolate the incremental contribution of the app archive.

**Question 4.** Which mode is more appropriate for running real applications when an archive might be unusable?

**Answer:** `-Xshare:auto` or HotSpot's equivalent default, because it uses sharing when possible; avoid abusing `-Xshare:on` in production.

**Question 5.** Can `-Xshare:on` be used to verify an archive?

**Answer:** Yes, for testing/diagnostic purposes. However, if the archive is unusable the JVM can exit at startup, so do not use it as a production default.

**Question 6.** When `-Xshare:off` is enabled, are classes still initialized and do `static initializer` blocks still run?

**Answer:** Yes. CDS is a class data optimization; disabling it does not alter Java semantics.

**Question 7.** Which command creates a dynamic AppCDS archive in a way usable on JDK 17+?

**Answer:** `java -XX:ArchiveClassesAtExit=appcds-baseline.jsa -jar appcds-baseline.jar` with a matching JAR and runtime.

**Question 8.** How do you verify that application classes load from the shared archive?

**Answer:** Enable `-Xlog:class+load=info` on a diagnostic run and look for the specific classes along with the shared archive source; also check `-Xlog:cds=info`.

**Question 9.** Why shouldn't you measure startup with verbose class logging enabled?

**Answer:** Logging adds I/O and processing overhead, distorting the timing you want to measure.

**Question 10.** Why shouldn't you treat each JVM's RSS as unique physical memory when using CDS?

**Answer:** Read-only shared pages can be counted in the RSS of multiple processes. Use PSS/private/shared metrics where available.

**Question 11.** If program output is identical across all three branches, can you conclude C definitely used AppCDS?

**Answer:** No. Business output only proves partial functional correctness; you must verify class loading sources and CDS logs.

**Question 12.** When benchmarking on JDK 25 with the new AOT cache, should `-Xshare:off` and `-XX:AOTMode=off` be treated as exact synonyms?

**Answer:** No. They control different mechanisms/branches. Choose and verify baselines according to the specific feature under study, consulting target JDK docs.

**Question 13.** For A = 500 ms and C = 420 ms, what is the proportional time reduction?

**Answer:** `(500-420)/500 = 16%` time reduction relative to A. This is an arithmetic example, not a real benchmark.

**Question 14.** If C is not consistently faster than B over repeated runs, what should you conclude?

**Answer:** For the measured workload/JDK/conditions, incremental benefit from the application archive **has not been clearly demonstrated**, so no gain should be claimed.

**Question 15.** If you omit `-Xshare:off` from `java -jar app.jar`, is that a non-CDS baseline?

**Answer:** No. Modern JDKs can use the **default base CDS archive** even without specifying a custom archive.

## 19. Final Takeaways

1. **`-Xshare:off` is the CDS off-switch on HotSpot**, very useful for creating a **no shared class data baseline**.
2. It disables **both base CDS and AppCDS**, not just the application archive.
3. To evaluate AppCDS's incremental gain, include **A (off), B (base CDS), and C (CDS + AppCDS)**.
4. Use **`ArchiveClassesAtExit`** in a separate training run and **`SharedArchiveFile`** in C runs; never count training as runtime startup.
5. Verify state using **`-Xlog:class+load`** and **`-Xlog:cds`**, not merely by checking `.jsa` existence.
6. Measure **multiple iterations**, keeping JDK/JAR/workload/VM flags consistent and alternating run order to curb noise.
7. Distinguish **startup, throughput, and memory footprint**; CDS does not eliminate static initialization, I/O, JIT, or GC.
8. When measuring RAM across multiple JVMs, watch **shared pages/PSS**, not just RSS.
9. **`-Xshare:on` is mainly for testing**, as it can fail startup; production should adopt an appropriate fallback policy.
10. JDK 24/25+ includes **AOT cache**; pick control flags matching the specific modern feature rather than mechanically applying all Java 10 measurement conventions.
11. Report only **measured speedup numbers with provenance**, never illustrative figures as deployment conclusions.

**Official and Applicable References:**
- [Oracle Java SE 17 — `java` launcher, `-Xshare` modes and AppCDS](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html).
- [Oracle Java SE 17 — Class Data Sharing](https://docs.oracle.com/en/java/javase/17/vm/class-data-sharing.html).
- [Oracle Java SE 25 — `java` launcher, CDS archives and AOT modes](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html).
- [OpenJDK — JEP 310: Application Class-Data Sharing](https://openjdk.org/jeps/310).
- [OpenJDK — JEP 483: Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483).
- [OpenJDK — JEP 514: Ahead-of-Time Command-Line Ergonomics](https://openjdk.org/jeps/514).
