# Running Sequentially or in Parallel with `sequential` and `parallel` in Apache Ant

Apache Ant normally executes tasks inside a target in the order they appear. When a step depends on the result of a previous step, sequential execution is appropriate: create directory, copy files, then package. When there are multiple independent tasks, Ant provides the `parallel` task container to run them on separate threads. The `sequential` task lets you group a series of operations into an ordered branch inside a parallel execution block.

Three concepts to distinguish:

- **Normal task ordering:** tasks declared inside a target run sequentially from top to bottom.
- **`sequential`:** a container executing child tasks one after another; typically used to create an ordered pipeline inside a branch of `parallel`.
- **`parallel`:** a container running child tasks concurrently on separate threads, within the configured thread limit.

`sequential` and `parallel` are task containers, not targets, and they do not replace the `target depends` dependency graph. They control how the tasks nested inside them are executed.

## 1. Sequential Execution: Later Step Uses Previous Step's Result

In a standard target, Ant runs tasks in declaration order. Example:

```xml
<target name="prepare-release">
    <mkdir dir="build/stage"/>
    <copy todir="build/stage">
        <fileset dir="src/release"/>
    </copy>
    <zip destfile="build/release.zip"
         basedir="build/stage"/>
</target>
```

Execution sequence:

1. Create the `build/stage` directory.
2. Copy release files into the staging directory.
3. Create `build/release.zip` from the staged content.

The `zip` task needs files copied in the preceding step, so all three operations must run in order. If placed into separate parallel branches, `zip` could start before `copy` finishes and produce an incomplete archive.

### Using `sequential` Explicitly

You can wrap the same sequence of operations inside `<sequential>`:

```xml
<target name="prepare-release">
    <sequential>
        <mkdir dir="build/stage"/>
        <copy todir="build/stage">
            <fileset dir="src/release"/>
        </copy>
        <zip destfile="build/release.zip"
             basedir="build/stage"/>
    </sequential>
</target>
```

Inside a target, using `sequential` like this is usually unnecessary because top-level tasks already run in order. Its real value appears when this sequence is placed inside `<parallel>`: the entire sequence becomes one branch, and tasks within that branch still run sequentially.

`sequential` has no configuration attributes of its own and only accepts Ant tasks as child elements. Do not place a `<target>` element inside `sequential`; place execution or orchestration tasks instead.

## 2. Parallel Execution with `parallel`

`parallel` launches child tasks on separate threads. Ant waits for the tasks to finish before continuing to the rest of the target under normal successful execution.

For example, two independent resource groups can be staged and compressed simultaneously:

```xml
<target name="build-resource-archives">
    <mkdir dir="build/archive"/>

    <parallel threadCount="2">
        <sequential>
            <mkdir dir="build/stage/docs"/>
            <copy todir="build/stage/docs">
                <fileset dir="docs"/>
            </copy>
            <zip destfile="build/archive/docs.zip"
                 basedir="build/stage/docs"/>
        </sequential>

        <sequential>
            <mkdir dir="build/stage/config"/>
            <copy todir="build/stage/config">
                <fileset dir="config/release"/>
            </copy>
            <zip destfile="build/archive/config.zip"
                 basedir="build/stage/config"/>
        </sequential>
    </parallel>
</target>
```

There are two independent branches:

- The docs branch copies `docs/` and creates `docs.zip`.
- The config branch copies `config/release/` and creates `config.zip`.

Both branches can run simultaneously because they write to different staging directories and archives. Inside each branch, `mkdir` must finish before `copy`, and `copy` must finish before `zip`; therefore each branch is placed inside a `<sequential>`.

`threadCount="2"` limits execution to at most two concurrent child tasks. Because there are two `sequential` branches here, Ant can run both at the same time.

### Start Order and Completion Order

When limited by `threadCount`, Ant starts child tasks in declaration order, but does not guarantee which task finishes first. A fast copy branch may finish before a slow copy branch. Do not write logic that depends on the completion order of parallel branches.

If `threadCount` is omitted, child tasks may all run concurrently at once. With many heavy tasks, this can starve the machine of CPU, RAM, or disk bandwidth. Set a limit suited to system resources and workload characteristics.

## 3. Combining `parallel` and Multiple `sequential` Branches

This is the most important pattern when a build has multiple independent pipelines. Each branch executes its own ordered sequence of work; branches run concurrently with each other.

```mermaid
flowchart TD
    A["Start target"] --> P["parallel: max 2 branches"]
    P --> B1["Branch A: sequential"]
    P --> B2["Branch B: sequential"]
    B1 --> A1["Prepare A"]
    A1 --> A2["Process A"]
    A2 --> A3["Package A"]
    B2 --> C1["Prepare B"]
    C1 --> C2["Process B"]
    C2 --> C3["Package B"]
    A3 --> Z["Both branches complete"]
    C3 --> Z
    Z --> N["Continue target"]
```

A more practical example is building two independent modules. Each module has its own buildfile with `verify` and `package` targets:

```xml
<target name="build-modules">
    <parallel threadCount="2" failonany="true">
        <sequential>
            <ant antfile="modules/catalog/build.xml"
                 target="verify"
                 inheritAll="false"/>
            <ant antfile="modules/catalog/build.xml"
                 target="package"
                 inheritAll="false"/>
        </sequential>

        <sequential>
            <ant antfile="modules/billing/build.xml"
                 target="verify"
                 inheritAll="false"/>
            <ant antfile="modules/billing/build.xml"
                 target="package"
                 inheritAll="false"/>
        </sequential>
    </parallel>
</target>
```

In the `catalog` branch, `package` is only called after catalog's `verify` finishes. The `billing` branch follows the same sequence. Both modules run in parallel because they are independent of each other.

This example assumes each module has its own output directory and child buildfiles do not write to shared files with other modules. If child buildfiles use `javac`, consider running the compiler in a separate process using `fork="true"`; do not assume every Ant task is safe when called concurrently from multiple threads.

## 4. Distinguishing Task Containers from Target Dependencies

`depends` and `parallel` solve two different types of relationships:

| Mechanism | Controls | Example |
|---|---|---|
| `depends` | Prerequisite targets must run before the requested target | `test` depends on `compile` |
| Normal tasks inside a target | Order of tasks in the target body | `mkdir`, then `copy`, then `zip` |
| `sequential` | Order of child tasks inside the same container | `copy` then `zip` in one branch |
| `parallel` | Running independent child tasks on separate threads | Build two independent modules concurrently |

Declaration example:

```xml
<target name="compile">
    <!-- Compile the application -->
</target>

<target name="test" depends="compile">
    <!-- Run tests after compile -->
</target>

<target name="release" depends="test">
    <parallel threadCount="2">
        <sequential>
            <copy todir="build/release/docs">
                <fileset dir="docs"/>
            </copy>
            <zip destfile="build/release/docs.zip"
                 basedir="build/release/docs"/>
        </sequential>
        <sequential>
            <copy todir="build/release/config">
                <fileset dir="config/release"/>
            </copy>
            <zip destfile="build/release/config.zip"
                 basedir="build/release/config"/>
        </sequential>
    </parallel>
    <echo message="Release packages created."/>
</target>
```

When running `ant release`, Ant executes `compile`, then `test`, and only then enters the body of `release`. Inside the release target, the two copy/zip branches run in parallel. The `echo` task after the container runs only after `parallel` completes successfully.

Declaring `depends="compile,test"` does not automatically turn two targets into parallel branches. Target dependencies are processed by Ant according to the target graph; to run tasks concurrently, you must use the `parallel` task container in the appropriate place.

## 5. Key Attributes of `parallel`

| Attribute | Effect |
|---|---|
| `threadCount` | Limits the number of child tasks executed concurrently; if omitted, child tasks may run all at once |
| `threadsPerProcessor` | Sets thread count based on available processors on supported JVMs; when specified, this governs the thread limit instead of `threadCount` |
| `failonany` | When `true`, the container terminates as soon as one child task fails, without waiting for other child tasks to finish; defaults to `false` |
| `timeout` | Limits the container's execution time, in milliseconds |

You do not need to set every attribute in every buildfile. Usually only `threadCount` is needed to control load and `failonany` to choose how failures are handled.

### `failonany` and Branch Errors

By default `failonany="false"`. If one child task fails, tasks on other threads continue; Ant waits for the remaining tasks to finish before reporting the container failure.

When `failonany="true"`, the container stops as soon as a child task failure is detected without waiting for the remaining tasks to complete. This must not be understood as guaranteeing that every running operation is halted instantaneously. A process or task that has already started may still be performing external operations; avoid letting it continue writing to shared outputs or data that a subsequent step will delete.

Example:

```xml
<parallel threadCount="3" failonany="true">
    <sequential>
        <exec executable="tool-a" failonerror="true"/>
    </sequential>
    <sequential>
        <exec executable="tool-b" failonerror="true"/>
    </sequential>
    <sequential>
        <exec executable="tool-c" failonerror="true"/>
    </sequential>
</parallel>
```

With `exec`, set `failonerror="true"` if a non-zero exit code must count as task failure. Otherwise, the external process may return an error while the Ant task still does not report failure as the build expects.

### Timeout

You can set a timeout in milliseconds for tasks with bounded run times:

```xml
<parallel threadCount="2" timeout="300000" failonany="true">
    <!-- Independent tasks -->
</parallel>
```

`300000` milliseconds equals 5 minutes. Timeout limits how long the container waits; do not use it in place of a dedicated stop/cleanup mechanism for a server or external process.

## 6. Choosing Work Suitable for Parallel Execution

A set of tasks is only suitable for parallel execution when they are independent in inputs, outputs, and shared state. Typical good candidates:

- Creating a documentation archive and a configuration archive into two different files.
- Running independent checks on modules that have separate workspaces/outputs.
- Running a server process and a test suite needing that server, when startup, readiness wait, and shutdown mechanisms are explicitly designed.
- Invoking multiple independent external tools, each taking separate inputs and writing separate outputs.

Unsuitable situations:

- Task B needs a file produced by Task A.
- Two branches write to the same file, same staging directory, or same archive.
- Multiple tasks update the same shared property or reference.
- One task deletes a directory while another task is reading/writing inside it.
- Tasks have internal state that is unsafe when multiple instances run concurrently.

Do not parallelize solely because a machine has many CPU cores. A task may be bottlenecked by disk, network, or memory; adding threads can slow the build down due to resource contention.

## 7. Thread Safety and Ant Shared State

Ant warns that tasks nested inside `parallel` are not guaranteed to be thread-safe. Even though Ant's core is considered thread-safe, tasks have not been tested to guarantee every concurrent usage is safe. Third-party tasks can have their own behavior; some core tasks like `javac` are not re-entrant because the underlying compiler library was not designed for multiple concurrent invocations in the same process.

Therefore, be particularly cautious with:

- **`javac`:** do not run multiple instances in the same JVM in parallel by default. If concurrent independent compilation is needed, consider `fork="true"` so each compiler runs in a separate process and writes to its own `destdir`.
- **`javadoc`:** do not run concurrently with `javac` or another Javadoc task unless that task/JDK combination has been verified safe.
- **Third-party tasks:** read documentation or test thread safety before putting them inside `parallel`.
- **Properties:** standard Ant properties are immutable once set. Do not let branches race to set the same property name and depend on which branch wins.
- **Output files:** each branch needs its own output path; two branches writing the same file can corrupt or overwrite results.

Example using forked compilers for two independent modules:

```xml
<parallel threadCount="2" failonany="true">
    <javac srcdir="modules/catalog/src"
           destdir="build/catalog/classes"
           fork="true"
           includeantruntime="false"/>

    <javac srcdir="modules/billing/src"
           destdir="build/billing/classes"
           fork="true"
           includeantruntime="false"/>
</parallel>
```

This illustrates two compilations isolated in separate compiler processes. The two `destdir` paths differ and source roots are independent. You still must verify that classpaths, libraries, outputs, and other side effects do not conflict. If the compiler or an annotation processor uses a shared cache/temp directory, configure separate ones or run sequentially.

## 8. Combining Sequential Steps After a Parallel Phase

Commonly, a build runs independent steps concurrently and then performs an aggregation step after all branches complete:

```xml
<target name="assemble-release">
    <mkdir dir="build/release"/>

    <parallel threadCount="2" failonany="true">
        <sequential>
            <copy todir="build/release/docs">
                <fileset dir="docs"/>
            </copy>
            <zip destfile="build/release/docs.zip"
                 basedir="build/release/docs"/>
        </sequential>
        <sequential>
            <copy todir="build/release/config">
                <fileset dir="config/release"/>
            </copy>
            <zip destfile="build/release/config.zip"
                 basedir="build/release/config"/>
        </sequential>
    </parallel>

    <!-- Runs only after both branches complete successfully. -->
    <zip destfile="build/release/release-bundle.zip"
         basedir="build/release"/>
</target>
```

The combined archive is only created after the `parallel` container returns successfully. If one branch fails, the task container throws an error and subsequent tasks in the target do not run.

With `failonany="true"`, the other branch may still be finishing external side effects when the container returns an error. Consequently, avoid having a cleanup target automatically delete outputs of running branches right away without checking process state.

## 9. Logging and Observability

When multiple tasks run at the same time, their log messages may interleave. Do not rely on log line order to deduce exact execution order. Prefix messages to identify the branch or configure each process to write logs to a separate file:

```xml
<parallel threadCount="2">
    <sequential>
        <echo message="[catalog] Starting check"/>
        <exec executable="catalog-checker"
              failonerror="true"
              output="build/logs/catalog.log"/>
    </sequential>
    <sequential>
        <echo message="[billing] Starting check"/>
        <exec executable="billing-checker"
              failonerror="true"
              output="build/logs/billing.log"/>
    </sequential>
</parallel>
```

The example assumes `build/logs` already exists and both external tools support this invocation style. Each process writes a separate log so it is easy to review when console logs interleave.

## 10. Complete Buildfile Example

The example below stages two independent resource groups concurrently and then produces a combined archive:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="parallel-build" default="release" basedir=".">

    <property name="build.dir" location="build"/>
    <property name="stage.dir" location="${build.dir}/stage"/>
    <property name="archive.dir" location="${build.dir}/archive"/>

    <target name="clean">
        <delete dir="${build.dir}"/>
    </target>

    <target name="init">
        <mkdir dir="${stage.dir}"/>
        <mkdir dir="${archive.dir}"/>
    </target>

    <target name="stage" depends="init">
        <parallel threadCount="2" failonany="true">
            <sequential>
                <mkdir dir="${stage.dir}/docs"/>
                <copy todir="${stage.dir}/docs">
                    <fileset dir="docs"/>
                </copy>
                <zip destfile="${archive.dir}/docs.zip"
                     basedir="${stage.dir}/docs"/>
            </sequential>

            <sequential>
                <mkdir dir="${stage.dir}/config"/>
                <copy todir="${stage.dir}/config">
                    <fileset dir="config/release"/>
                </copy>
                <zip destfile="${archive.dir}/config.zip"
                     basedir="${stage.dir}/config"/>
            </sequential>
        </parallel>
    </target>

    <target name="release" depends="stage">
        <zip destfile="${archive.dir}/release-bundle.zip">
            <fileset dir="${archive.dir}" includes="docs.zip,config.zip"/>
        </zip>
    </target>

</project>
```

Run:

```bash
ant stage
ant release
```

`ant stage` performs only the two staging branches and builds the two separate archives. `ant release` invokes `stage` first via dependency, then builds the combined archive. During the `release` run, the `stage` target executes only once in that invocation.

This example demonstrates splitting a target into independent branches. In a real project, verify thread safety of the selected tasks and ensure no two branches write to the same path.

## 11. Common Pitfalls and Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Archive missing files | `zip` ran in parallel with `copy` rather than after it | Group `copy` then `zip` into the same `sequential` |
| One branch reads a file before another branch finishes creating it | Two dependent tasks placed in parallel branches | Move them into the same sequential branch or create a separate prerequisite target |
| Build fails randomly under parallel execution | Task is not thread-safe or uses shared state | Run sequentially, isolate process with `fork` where appropriate, or replace the task |
| Output file overwritten/corrupted | Two branches write to the same file or directory | Separate output directories and artifact names per branch |
| Property gets inconsistent values | Multiple branches try to set the same property | Compute properties before `parallel`; use distinct names for per-branch data |
| Build stops immediately when one branch errors | `failonany="true"` is set | Use default if you need to wait for all branches to finish before failing |
| Build reports error only after all branches finish | `failonany` defaults to `false` | Set `failonany="true"` if policy requires exiting the container immediately on error |
| Machine slows down with parallel enabled | Too many threads, CPU/RAM/disk contention, or tasks bound by shared I/O | Limit `threadCount` and benchmark on real workloads |
| Logs hard to read | Multiple threads write to console simultaneously | Tag log messages or write each branch's output to a separate file |
| Compiler fails when multiple modules build concurrently | `javac` runs in the same JVM and is not re-entrant | Use `fork="true"` with separate outputs or compile sequentially |

## 12. Buildfile Organization Rules

- Let dependent tasks in the same target run in declaration order or wrap them in a `sequential`.
- Use `parallel` only for tasks/branches independent in inputs, outputs, and state.
- Use one `sequential` per pipeline that must maintain internal ordering while running concurrently with other pipelines.
- Set `threadCount` to cap concurrent child tasks; do not assume more threads always means faster.
- Choose `failonany` according to build failure policy and understand that other tasks may still have active external side effects when the container returns early.
- Do not run multiple `javac` tasks in the same JVM concurrently without isolation or verified thread safety; consider `fork="true"`.
- Do not let branches update the same property, reference, file, or output directory.
- Use `depends` for ordering across targets; do not expect a dependency list to execute in parallel automatically.
- Keep aggregation steps after `parallel` so outputs are consumed only after all branches finish successfully.
- Inspect per-branch logs when diagnosing errors.

## 13. Self-Check Exercises

**Exercise 1.** A target needs to run `mkdir`, `copy`, then `zip`. Is `parallel` needed?

**Answer:** No. This is a dependent sequence; tasks inside a target already run sequentially. `sequential` can be used to express a sequence explicitly, especially if it will be nested inside `parallel`.

**Exercise 2.** There are two independent modules, and each needs to run `verify` then `package`. What structure fits?

**Answer:** Use one `parallel` containing two `sequential` blocks. In each branch, invoke `verify` before `package`; the two module branches can run concurrently if their outputs and tasks are independent and thread-safe.

**Exercise 3.** Does `threadCount="2"` guarantee the first branch finishes before the second branch?

**Answer:** No. It limits the number of concurrently running child tasks. Ant may start tasks in declaration order, but does not guarantee completion order.

**Exercise 4.** When one child task fails, what does `failonany="false"` do?

**Answer:** The remaining tasks keep running; the container waits for them to complete before reporting the error. With `failonany="true"`, the container finishes as soon as an error is detected without waiting for the other tasks to complete.

**Exercise 5.** Should two `javac` tasks be run inside the same `parallel`?

**Answer:** Not by default. `javac` is not re-entrant in the same JVM; if concurrent compilation is needed, consider `fork="true"` and ensure each compiler has a separate output directory.

**Exercise 6.** Why shouldn't two parallel branches both write `build/release.zip`?

**Answer:** Two threads could write the same archive concurrently, leading to overwrites or file corruption. Each branch must create its own artifact; an aggregation step runs after all branches finish.

## References

- [Apache Ant Manual: Parallel Task](https://ant.apache.org/manual/Tasks/parallel.html)
- [Apache Ant Manual: Sequential Task](https://ant.apache.org/manual/Tasks/sequential.html)
- [Apache Ant Manual: Java Task](https://ant.apache.org/manual/Tasks/java.html)

## Conclusion

`sequential` preserves order among tasks within a single pipeline; `parallel` runs independent tasks or pipelines on separate threads. Combining both containers lets each branch execute dependent steps in order while other branches run concurrently. For stable builds, cap thread counts, isolate outputs, select an appropriate failure policy, and verify task thread safety. Keep using `depends` for target-level relationships, and use `parallel` intentionally for independent work inside a target.
