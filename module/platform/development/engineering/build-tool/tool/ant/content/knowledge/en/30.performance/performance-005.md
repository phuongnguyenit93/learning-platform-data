# Limiting Resources and Avoiding Contention When Using `parallel` in Apache Ant

Running multiple tasks concurrently can shorten build times, especially when tasks are independent and each spends time waiting on I/O. In **Apache Ant**, the `<parallel>` task executes nested tasks concurrently using Java threads. However, increasing thread count does not guarantee proportional speedups. If multiple tasks consume too much CPU, memory, or disk bandwidth, or modify the same file simultaneously, the build can run slower, run out of memory, produce corrupted artifacts, or fail intermittently.

This lesson belongs to **Build Tool Ant → Performance**. The focus is **choosing concurrency levels based on resource budgets** and **designing tasks that do not contend over data or external resources**.

## 1. Understanding the Scope of `<parallel>`

Example:

```xml
<target name="work">
    <parallel threadCount="2" failonany="true">
        <sequential>
            <echo message="Branch A started"/>
            <sleep seconds="2"/>
            <echo message="Branch A finished"/>
        </sequential>
        <sequential>
            <echo message="Branch B started"/>
            <sleep seconds="2"/>
            <echo message="Branch B finished"/>
        </sequential>
    </parallel>
    <echo message="Both branches finished"/>
</target>
```

In this snippet:

- `<parallel>` coordinates its child tasks so they can run concurrently.
- `threadCount="2"` caps the number of threads executing **direct children of the `parallel` block**. It does not impose a system-wide limit on threads or processes.
- Each `<sequential>` block is a unit of work whose nested steps run **in order within that branch**. The two `sequential` branches can run concurrently.
- Log lines from both branches may interleave; do not infer completion order from log output order.
- Once regular tasks inside the block finish, Ant proceeds to the trailing `echo`. Tasks declared separately under `<daemons>` follow different completion semantics, so never place work there that must finish before packaging.

Ant does not inspect dependency structures to guess which tasks are safe to run concurrently. If you put two operations touching the same file inside `<parallel>`, it is the build author's responsibility to ensure they do not collide.

### Distinguishing Three Kinds of Concurrency

| Mechanism | What runs concurrently? | Limit to watch |
|---|---|---|
| `<parallel>` | Nested Ant tasks within the same build | `threadCount` governs only the tasks orchestrated by that block |
| Tasks spawning external processes: `<exec>`, `<java fork="true">` | Each task can launch its own OS process | Each process has its own heap, threads, file handles, and CPU usage |
| Tools that parallelize internally | Compilers, test runners, archivers, scripts, or external tools may spawn workers | Must account for their internal concurrency as well |

For example, setting `threadCount="2"` for two test tasks when each test task spawns four JVMs can leave the machine running eight test JVMs simultaneously. You cannot treat the number two as the total resource budget.

## 2. Two Questions to Answer Before Enabling Concurrency

**Are the tasks genuinely independent?** Two branches should run concurrently only if neither requires outputs being produced by the other, and neither writes to the same output or mutates shared state.

**Does the machine have enough resources for the planned branches?** Even without data races, two tasks saturating RAM or disk bandwidth can still increase total build time.

Classifying a simple build:

```mermaid
flowchart TD
    A["Prepare directories and dependencies"] --> B["Start independent work"]
    B --> C["Generate docs into build/docs"]
    B --> D["Copy assets into build/assets"]
    C --> E["Wait for all branches to finish"]
    D --> E
    E --> F["Package site.zip"]
```

The two middle branches can run in parallel because each owns a separate output directory. Packaging must run after **both branches**, since it consumes outputs from both.

By contrast, a typical `compile → test → package` sequence has strict dependencies. Never place those three steps side by side inside a `<parallel>` block expecting Ant to enforce the right order.

## 3. CPU, RAM, I/O, and External Resource Budgets

There is no single optimal `threadCount` across all projects. Branch count must reflect workload characteristics and actual machine or container limits.

| Resource | Signs of exceeding the limit | Mitigation |
|---|---|---|
| CPU | CPU constantly saturated, more threads fail to reduce runtime | Reduce concurrent branches; include workers spawned by child tools |
| RAM / heap | `OutOfMemoryError`, OS swapping, processes OOM-killed | Reduce process count; set explicit heaps; reserve headroom |
| Disk / IOPS | Multiple copy, unpack, or compile jobs bogging down I/O | Limit I/O-heavy branches; separate output locations |
| File / process handles | "Too many open files" errors, inability to open files or spawn processes | Lower concurrency; close resources properly; check OS limits |
| Network / artifact repository | Slow dependency downloads, timeouts, HTTP 429 | Use valid caching; cap concurrent download requests |
| Databases / test services | Table locks, exhausted connection pools, port collisions | Isolate schemas/instances/ports or run sequentially |
| CI runners / containers | Host has many cores but container is allotted only a fraction | Size against job quota and memory limits, not raw host specs |

### For CPU-Bound Work

If each branch saturates roughly one CPU core continuously, useful concurrency generally should not far exceed the cores **actually allocated** to the build. Having eight host cores does not mean a container is granted eight cores.

Conversely, if branches spend most of their time waiting on network or disk, you can test slightly higher concurrency than core count, but measure real times: too many parallel requests can easily overwhelm external services.

### For Memory-Bound Work

Estimate using the **peak memory** of concurrent branches, not idle startup RAM.

Suppose a CI runner is allocated:

- Total RAM: **4 GiB**.
- Baseline memory for Ant, the OS, and other background work: **0.8 GiB**.
- Safety headroom: **0.5 GiB**.
- Each test worker measured at peak uses roughly **1.1 GiB**.

Then:

\[
N_{\text{RAM}} =
\left\lfloor
\frac{4 - 0.8 - 0.5}{1.1}
\right\rfloor
= 2
\]

If CPU quota allows up to four CPU-heavy workers, a sensible initial branch count considering both CPU and RAM is:

\[
N_{\text{initial}} = \min(N_{\text{CPU}}, N_{\text{RAM}}) = \min(4,2)=2
\]

This is an **estimate for picking an initial setting**, not a proof that two workers can always run safely. Account for native memory, thread stacks, other JVMs, caches, simultaneous peaks, and container limits. Then validate with real builds.

### Use Tunable Configuration

Instead of hardcoding thread counts in multiple places, declare a property with a conservative default:

```xml
<property name="parallel.workers" value="2"/>

<target name="run-independent-work">
    <parallel threadCount="${parallel.workers}" failonany="true">
        <sequential>
            <echo message="Worker A"/>
        </sequential>
        <sequential>
            <echo message="Worker B"/>
        </sequential>
    </parallel>
</target>
```

Callers can override it:

```bash
ant -Dparallel.workers=1 run-independent-work
ant -Dparallel.workers=2 run-independent-work
```

Ant properties passed via `-D` take precedence over defaults in `build.xml`. Supply only positive integers compatible with machine limits. Do not blindly pick a high thread count simply because `Runtime.availableProcessors()` reports many processors; CI may enforce tighter quotas.

## 4. Safe Build Example with Two Independent Branches

The following example copies static assets and documentation into two separate directories, then packages the results. Copying is used for illustration: in real projects, the two branches can be replaced with heavier tasks while keeping **independent inputs and isolated outputs**.

Minimal structure:

```text
ant-parallel-demo/
├── build.xml
├── src/
│   ├── assets/
│   │   └── logo.txt
│   └── docs/
│       └── guide.txt
└── build/                # Created by Ant during execution
```

**`build.xml`:**

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="ant-parallel-demo" default="package" basedir=".">
    <property name="parallel.workers" value="2"/>
    <property name="build.dir" location="build"/>
    <property name="assets.out" location="${build.dir}/assets"/>
    <property name="docs.out" location="${build.dir}/docs"/>
    <property name="dist.dir" location="${build.dir}/dist"/>

    <target name="prepare">
        <mkdir dir="${assets.out}"/>
        <mkdir dir="${docs.out}"/>
        <mkdir dir="${dist.dir}"/>
    </target>

    <target name="package" depends="prepare">
        <parallel threadCount="${parallel.workers}"
                  failonany="true">
            <!-- Branch A writes only to build/assets. -->
            <sequential>
                <copy todir="${assets.out}">
                    <fileset dir="src/assets"/>
                </copy>
                <echo message="Assets are ready"/>
            </sequential>

            <!-- Branch B writes only to build/docs. -->
            <sequential>
                <copy todir="${docs.out}">
                    <fileset dir="src/docs"/>
                </copy>
                <echo message="Docs are ready"/>
            </sequential>
        </parallel>

        <!-- Runs only after both branches inside parallel complete. -->
        <zip destfile="${dist.dir}/site.zip"
             basedir="${build.dir}"
             includes="assets/**,docs/**"/>
    </target>

    <target name="clean">
        <delete dir="${build.dir}"/>
    </target>
</project>
```

Put any content into `src/assets/logo.txt` and `src/docs/guide.txt`, then run:

```bash
ant clean package
```

When the build succeeds:

```text
build/
├── assets/
│   └── logo.txt
├── docs/
│   └── guide.txt
└── dist/
    └── site.zip
```

In this example, `prepare` runs first to create the directories; each `sequential` branch copies only into the directory it owns; `zip` runs after `parallel` finishes. Because the two branches' output file sets are disjoint, they do not contend over writing the same artifact.

**Why does this example keep `<zip>` outside `<parallel>`?** Because `zip` consumes the results of **both** branches. Placing it alongside the two `copy` steps creates a race condition: some runs would archive all files, while others would miss files.

## 5. Detecting Data Contention Before Execution

For each branch, list two sets:

- **Read set:** files, directories, properties, database tables, and services read by the branch.
- **Write set:** files, directories, state, and resources that the branch may modify.

Two branches A and B risk conflicting whenever:

\[
W_A \cap W_B \neq \varnothing
\]

or:

\[
W_A \cap R_B \neq \varnothing
\quad\text{or}\quad
W_B \cap R_A \neq \varnothing
\]

Here `R` denotes the read resource set and `W` denotes the write resource set. If one branch writes data that another branch reads, enforce ordering or create a stable input snapshot before running both concurrently. Two branches reading only **immutable** shared data are generally safe.

This is an analysis model, not an automatic check computed by Ant. Remember that the write set also includes less obvious items such as log files, caches, temporary directories, network ports, database schemas, test reports, and Ant properties.

### Common Conflicts

| Conflict | Possible symptom | Redesign approach |
|---|---|---|
| Two `<javac>` tasks writing to `build/classes` | Class files overwritten; timing-dependent results | Use `build/classes/module-a` and `module-b`; merge afterward |
| Two `<jar>` tasks writing `build/app.jar` | Artifact changes depending on which branch finishes last | Each branch produces its own JAR; a final step packages |
| `<delete dir="build"/>` running alongside `<copy>` or `<javac>` | Files disappear while other tasks still use them | Run `clean` before all parallel work |
| Two test suites writing `build/reports/result.xml` | Reports overwritten or unreadable | Give each suite its own report directory; merge sequentially |
| Two integration tests binding port 8080 | "Address already in use" and flaky tests | Assign distinct ports or run the test group sequentially |
| Two branches mutating the same database/schema | Data wiped or test outcomes corrupted | Isolate databases/schemas/containers or isolate transactions |
| Two branches updating shared config/properties | Readers observe timing-dependent values | Set configuration upfront; treat as read-only in branches |
| Two branches writing to a fixed temp directory | Temp files deleted or overwritten | Assign per-branch temp directories and clean afterward |

### Unsafe Pattern: Dependent Steps Run Concurrently

```xml
<!-- WRONG: compile, package, and clean contend over build/. -->
<target name="unsafe">
    <parallel threadCount="3">
        <delete dir="build"/>
        <javac srcdir="src" destdir="build/classes"/>
        <jar destfile="build/app.jar" basedir="build/classes"/>
    </parallel>
</target>
```

Here, `<jar>` can run before `<javac>` finishes generating classes; `<delete>` can remove data that the other two tasks are using. Increasing or decreasing `threadCount` cannot fix broken dependency order.

The right design is:

```xml
<target name="clean">
    <delete dir="build"/>
</target>

<target name="compile">
    <mkdir dir="build/classes"/>
    <javac srcdir="src"
           destdir="build/classes"
           includeantruntime="false"/>
</target>

<target name="package" depends="compile">
    <jar destfile="build/app.jar" basedir="build/classes"/>
</target>
```

Run `ant clean package` to execute stages in order. Place only **independent branches within the same stage** inside `<parallel>`.

## 6. Isolating Outputs per Branch and Merging at a Single Join Point

A maintainable design assigns each branch its own namespace inside the build directory:

```text
build/
├── compile/
│   ├── library-a/
│   └── library-b/
├── tests/
│   ├── unit/
│   └── integration/
├── generated/
│   ├── schema-a/
│   └── schema-b/
└── dist/
    └── final-artifact.jar
```

Parallel branches modify only what they own. A post-join step verifies all expected outputs exist, applies explicit merge rules, and produces the final artifact. That way, if duplicate filenames occur, the build applies deterministic precedence or fails clearly instead of depending on OS write timing.

If two tasks read from the same repository or fixed library set, shared reading is normally fine. However, if one branch concurrently regenerates a file that another branch reads, the input is no longer stable. Complete generation first before fanning out.

### `<sequential>` Is Not a Synchronization Lock

`<sequential>` guarantees **ordering only among tasks within the same branch**. It does not stop another branch from touching the same file. For example, two `<sequential>` blocks both calling `<echo file="build/log.txt" append="true">` can still interleave writes; log output order remains non-deterministic.

When exclusive access to a resource is truly required, there are three options:

1. **Partition the resource:** give each branch its own output, schema, or port—usually the most predictable approach.
2. **Move the contested step outside `parallel`:** produce independent files concurrently, then merge or publish serially.
3. **Use resource-appropriate locking** if partitioning is impossible, such as OS-level or service-level locks, defining timeouts and stale-lock recovery. Never treat `<mkdir>` or `<sequential>` as a general inter-process mutex.

## 7. Contention at the JVM and Ant Task Level

Even when output paths are disjoint, tasks may still share mutable state inside Ant's process: project properties, references, classloaders, system properties, libraries, or JVM-wide environment settings.

Key cautions:

- Do not assume all Ant core or third-party tasks are **thread-safe**. Tasks holding global mutable state or modifying Java system properties can collide under concurrent execution.
- Ant properties generally have **write-once** semantics, not thread-safe accumulators across branches. Avoid having multiple branches set the same property and basing control flow on it.
- Two tasks can still share caches, temp paths, or reference IDs even if their primary output directories differ. Audit all side effects.
- When a third-party task does not document thread safety, run it sequentially or isolate it into separate processes with separate inputs and outputs.
- If one branch fails, other branches may already have written partial results. Do not treat a failed build as an automatic rollback.

**Process isolation** reduces Java-state contention inside Ant's JVM, at the cost of extra startup and RAM overhead. It still does not eliminate file, port, or database conflicts; those external resources must still be partitioned.

## 8. Understanding Limits of `threadCount` and Nested Parallelism

Consider a two-level script:

```xml
<parallel threadCount="2">
    <sequential>
        <parallel threadCount="4">
            <!-- Four independent tasks in group A -->
        </parallel>
    </sequential>
    <sequential>
        <parallel threadCount="4">
            <!-- Four independent tasks in group B -->
        </parallel>
    </sequential>
</parallel>
```

The outer limit of two governs only **two groups**. Each group can run up to four inner tasks, pushing active tasks well beyond two. If those tasks fork JVMs or create thread pools, total resource consumption multiplies further.

To prevent oversubscription:

- Designate **one primary owner of the concurrency budget**: the CI pipeline, Ant, the test runner, or a child tool.
- If Ant runs multiple branches concurrently, cap child tools' internal workers; if a test runner already shards across workers, have Ant run fewer suites simultaneously.
- Avoid nesting multiple `<parallel>` levels without calculating worst-case task and process counts.
- Group workloads by profile: CPU-heavy, memory-heavy, I/O-heavy, and integration tests sharing external services.

A reference formula for pipeline-wide concurrency:

\[
N_{\text{actual}}
\approx
N_{\text{CI jobs}}
\times N_{\text{Ant branches per job}}
\times N_{\text{internal workers per branch}}
\]

This estimates the case where every layer hits its concurrency cap simultaneously; not every branch always saturates all workers. Still, it shows why setting `threadCount="4"` in Ant rarely means "only four workers total."

## 9. Memory Limits for Ant and Child Processes

Lowering `threadCount` helps curb memory pressure, but you must also distinguish **Ant's JVM heap** from **heaps of JVMs forked by tasks**.

For instance, on a Unix shell, callers can configure Ant's JVM heap via an environment variable prior to launch:

```bash
export ANT_OPTS="-Xmx1g"
ant -Dparallel.workers=2 package
```

`ANT_OPTS` configures the JVM running Ant. It **does not automatically impose `-Xmx1g` as a shared cap across all child JVMs**. When `<java fork="true">` or a test runner spawns child JVMs, those processes may need their own heap limits:

```xml
<java classname="com.example.TestRunner"
      fork="true" failonerror="true">
    <jvmarg value="-Xmx512m"/>
    <classpath>
        <pathelement location="build/test-classes"/>
        <pathelement location="build/classes"/>
    </classpath>
</java>
```

This snippet illustrates only where to place heap arguments, assuming `com.example.TestRunner` is on the classpath. In practice, account for native memory and thread stacks; a process's total RSS can **exceed `-Xmx`**. Beyond heap settings, container/job memory limits enforce the final ceiling, and exceeding them can cause the OS to abruptly kill processes.

On Windows or in CI, configure environment variables using the platform's mechanisms. Do not hardcode a single heap size across all runners if allocated resources vary; document the applied limits in the pipeline configuration.

## 10. Controlling Errors, Timeouts, and Partial Results

In sequential runs, a failure occurs in a straightforward execution trace. With `<parallel>`, multiple branches may already be underway when one fails, requiring explicit failure-handling rules.

### `failonany` Fails Fast, Not as Safe Cancellation

```xml
<parallel threadCount="2"
          failonany="true"
          timeout="300000">
    <sequential>
        <!-- Independent task A -->
        <echo message="A"/>
    </sequential>
    <sequential>
        <!-- Independent task B -->
        <echo message="B"/>
    </sequential>
</parallel>
```

Here:

- `failonany="true"` instructs the parallel block to react as soon as any child fails, rather than treating it as normal completion.
- `timeout="300000"` sets a **300,000 millisecond (5-minute)** limit on the `parallel` block, useful when a branch risks hanging.
- Neither timeout nor failure guarantees that external tasks, child processes, or I/O operations terminate cleanly immediately. Some tasks ignore interrupts; pipelines should still enforce overall job timeouts and cleanup.
- Publish, signing, or release steps must run only after all required inputs complete successfully.

Never treat `<parallel>` as a transaction: if one branch writes files and another fails, the written files remain on disk. For critical outputs, build into a per-run staging directory, promote final outputs only after full success, and clean staging on the next build using an explicit rule.

### Avoiding Flaky Tests

Integration tests run concurrently often collide over shared resources that unit tests never touch:

- Default HTTP server or database ports.
- Docker container names and volumes.
- Schemas or tables inside a shared database.
- Shared test user/account credentials and cleanup routines.
- Snapshot, fixture, or report directories.
- External API rate limits.

Before raising concurrency here, assign **isolated namespaces per test worker** or group incompatible suites to run sequentially. Tests that start failing intermittently after raising `threadCount` signal race conditions to diagnose—not a reason for endless automatic retries.

## 11. Measuring Performance After Capping Concurrency

Concurrency helps only when **total completion time** drops and outputs remain stable. Checking CPU percentage or thread count alone is insufficient.

A practical measurement workflow:

1. Run a baseline with `-Dparallel.workers=1` on the same runner type.
2. Measure total time, per-stage times, peak RAM, CPU, disk I/O, and process count.
3. Try `2`, then `3` or `4` if resource headroom remains; keep source, toolchain, data, and runner type constant.
4. Watch for OOMs, timeouts, file contention, port conflicts, and overwritten reports—even if average duration looks good.
5. Select a stable concurrency level with **headroom** for load variance, rather than the fastest single lucky run.

Illustrative results (**hypothetical**, not a general Ant benchmark):

| `parallel.workers` | Build time | Peak RAM | Observation |
|---:|---:|---:|---|
| 1 | 12 min | 1.4 GiB | Baseline reference |
| 2 | 7 min | 2.3 GiB | Clear improvement |
| 4 | 6 min 30 s | 3.8 GiB | Diminishing returns; near 4 GiB limit |
| 6 | OOM failure | Exceeds limit | Unacceptable |

In an environment like this example, two workers can be wiser than four: runtime is only slightly slower while preserving RAM headroom for unpredictable spikes.

Speedup is also bounded by inherently sequential portions. If the parallelizable fraction of time is `p` using `N` workers, Amdahl's Law defines the theoretical upper bound:

\[
S(N) \le \frac{1}{(1-p) + \frac{p}{N}}
\]

For instance, with `p = 0.8` and `N = 4`, the maximum theoretical speedup is `1/(0.2+0.8/4) = 2.5x`, even before scheduling overhead and resource contention. Never expect doubling threads from two to four to cut build time in half.

### Separating Log Ordering from Artifact Determinism

During concurrent execution, the order of `echo` lines or logs may vary between builds even when outputs are valid. By contrast, if generated JARs, reports, or files vary because branches overwrite one another, that is a serious race/determinism bug.

For readable logs, prefix branch names and write per-task logs; after the join point, aggregate logs in a deterministic order if desired. Do not cite shuffled log lines as proof that tasks ran incorrectly.

## 12. When Should You Keep Execution Sequential?

Parallelism is not the optimal default for every target. Keep execution sequential when:

- A later task needs newly generated output from an earlier task (e.g., compile then package).
- Multiple tasks must share a DB schema, port, directory, or non-concurrent tool.
- A single task already saturates nearly all machine resources on its own.
- Third-party tasks mutate shared JVM state without guaranteed thread safety.
- Publishing or release operations require exclusivity or strict ordering.
- Thread/process creation and coordination overhead exceed actual task duration.

For example, if two tasks take only a few milliseconds each, parallel orchestration rarely pays off. Reserve `<parallel>` for substantial, independent workloads with controllable resource budgets.

## 13. CI Operational Pattern

A pipeline can be structured into three phases:

```text
1. Prepare (sequential)
   - Check out source, resolve JDK/Ant/dependencies
   - Clean old outputs, create staging directories
   - Pass configuration and worker limits to the job

2. Parallel work (bounded)
   - Each branch owns separate output, temp, and report dirs
   - Read only stable inputs
   - Monitor RAM/CPU/I/O, failures, and timeouts

3. Join / Verify / Publish (sequential)
   - Wait for and verify all branches succeeded
   - Merge reports/artifacts using explicit rules
   - Publish only complete, verified results
```

When CI runs multiple jobs concurrently on the same runner or against shared external services, the budget extends beyond a single `build.xml`. Four Ant jobs each running three test branches can hit a shared database with twelve concurrent test suites unless partitioned or capped at the CI level.

To enforce hard resource limits, combine OS/container/CI CPU/memory quotas, concurrency caps, and timeouts with Ant's `threadCount`. Ant itself is not a system-wide resource manager.

## 14. Quick Troubleshooting Scenarios

**Raising `threadCount` made the build slower.** Check CPU saturation, swapping, disk I/O, and whether branches are downloading dependencies or launching too many JVMs simultaneously. Lower concurrency and re-measure per stage rather than looking only at thread counts.

**Build fails randomly, passes on retry.** Check for colliding output paths, shared test databases, ports, reports, shared writable caches, and non-thread-safe tools. Test `-Dparallel.workers=1` to isolate concurrency effects, then partition shared resources before raising concurrency again.

**`threadCount="2"` is set, yet dozens of threads appear.** Ant's JVM and child tools spawn their own threads; `threadCount` caps only the direct child tasks orchestrated by that `parallel` block. Audit total JVMs, test-runner thread pools, and nested parallel blocks.

**One branch fails, leaving files from another branch.** Failures do not roll back the filesystem. Use isolated staging/output directories and proceed to publishing only after the parallel block succeeds; never publish potentially incomplete artifacts.

**Only some integration tests can run in parallel.** Partition suites by shared resources: run suites needing exclusive server/DB access sequentially, and run suites with isolated instances/ports concurrently within measured limits.

**Want step A strictly before step B inside `parallel`.** If B depends on A, place both inside the same `<sequential>` block or model them as sequential targets. `<parallel>` should represent work **with no relative ordering requirement**.

## 15. Final Design Principles

A sound `<parallel>` configuration satisfies three conditions simultaneously:

1. **Valid dependencies:** tasks run concurrently only when none depends on unfinished results of another.
2. **Budgeted resources:** branch counts, child JVMs, and internal workers fit real CPU, RAM, I/O, and service capacity.
3. **No write contention:** each branch owns isolated outputs and mutable resources; merging or publishing happens after the join barrier and success checks.

Treat `threadCount` as an **orchestration cap**, not an automatic guarantee of speed or safety. Reliable performance comes from isolating genuinely independent work, measuring real load, and controlling every resource branches could contend over.
