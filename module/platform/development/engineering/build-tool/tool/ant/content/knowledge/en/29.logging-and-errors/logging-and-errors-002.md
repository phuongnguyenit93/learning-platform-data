# Per-Phase Logging with `record` in Apache Ant

A project using Apache Ant typically goes through multiple phases: preparing directories, compiling source code, running checks, and packaging. When a build fails, reading a long stream of messages in the terminal can make it hard to tell where the error started. The **`<record>`** task helps save messages from each phase into separate files, making it easier to look up, compare, and preserve evidence when troubleshooting errors.

This lesson explains how to start and stop logging within the proper scope, design per-phase log files, and recognize important limitations of `record`.

## 1. How Does `record` Work?

`record` is a built-in Ant task that registers a **listener** to receive messages and events emitted by Ant during a build. When a recorder is active, messages matching the selected log level are written to a file. When the recorder is stopped, Ant continues running other tasks, but that recorder stops writing.

Minimal example:

~~~xml
<target name="compile">
    <record name="compile.log" action="start" loglevel="verbose"/>

    <echo message="Bat dau bien dich"/>
    <javac srcdir="src" destdir="build/classes"
           includeantruntime="false"/>
    <echo message="Bien dich xong"/>

    <record name="compile.log" action="stop"/>
</target>
~~~

This snippet assumes the `build/classes` directory already exists. The first `record` task starts writing to `compile.log`; the last `record` task stops writing. `javac` messages occurring between the two points can be saved at the `verbose` level, even if the terminal display level differs.

**Key point to remember:** `record` captures messages that Ant emits through its logging system. It does not automatically collect everything an external program writes directly to the system, or content that a task has already redirected to another file.

### Commonly Used Attributes

| Attribute | Meaning | Notes |
|---|---|---|
| `name` | Path to the log output file | **Required**; also serves as the identifier key for the recorder. |
| `action` | `start` to write, `stop` to stop | For a new recorder, defaults to `start`; on subsequent calls, if `action` is omitted, the previous state is preserved. |
| `loglevel` | `error`, `warn`, `info`, `verbose`, or `debug` | Defaults to `info`; can be changed within the same build. |
| `append` | `true` to append to an existing file, `false` to create fresh content | Defaults to `false`; only takes effect when the recorder for that filename is first created during the build. |
| `emacsmode` | Strips task name prefixes like `[javac]` when set to `true` | Defaults to `false`; usually best kept enabled (false) to easily locate the error source. |

Example recording more detail:

~~~xml
<record name="logs/compile.log"
        action="start"
        append="false"
        loglevel="debug"/>
~~~

At the `debug` level, the number of log lines can be large. Choose `info` to track basic progress, `verbose` when analyzing task steps, and `debug` when detailed diagnostics are needed.

## 2. Per-Phase Log Organization Model

Logs can be separated as follows:

~~~text
du-an/
├── build.xml
├── src/
│   └── example/
│       └── Hello.java
├── build/                 # Generated during the build
│   ├── classes/
│   └── dist/
└── logs/
    ├── 01-prepare.log
    ├── 02-compile.log
    ├── 03-smoke-test.log
    └── 04-package.log
~~~

Each file corresponds to one phase. Numeric prefixes help sort them in execution order. Place `logs/` **outside** `build/` so that cleaning `build/` does not delete logs needed when investigating failures.

Execution flow:

~~~text
bootstrap (create logs directory)
          |
          v
prepare  ----> 01-prepare.log
          |
          v
compile  ----> 02-compile.log
          |
          v
smoke-test ---> 03-smoke-test.log
          |
          v
package  ----> 04-package.log
~~~

`bootstrap` creates the log directory before the first recorder opens a file. Each subsequent target starts a recorder at the beginning of the phase and stops it when the work is complete.

## 3. Complete Example with `build.xml`

Create a minimal structure:

~~~text
du-an/
├── build.xml
└── src/
    └── example/
        └── Hello.java
~~~

Contents of `src/example/Hello.java`:

~~~java
package example;

public class Hello {
    public static void main(String[] args) {
        System.out.println("Hello from Ant");
    }
}
~~~

Contents of `build.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="phase-record-demo" default="build" basedir=".">

    <!-- Use location so Ant creates absolute paths based on basedir. -->
    <property name="src.dir" location="src"/>
    <property name="build.dir" location="build"/>
    <property name="classes.dir" location="${build.dir}/classes"/>
    <property name="dist.dir" location="${build.dir}/dist"/>
    <property name="logs.dir" location="logs"/>

    <!-- Initialize the log directory before calling record. -->
    <target name="bootstrap">
        <mkdir dir="${logs.dir}"/>
    </target>

    <!-- Phase 1: prepare output directories. -->
    <target name="prepare" depends="bootstrap">
        <record name="${logs.dir}/01-prepare.log"
                action="start" append="false" loglevel="verbose"/>

        <echo message="[PREPARE] Bat dau chuan bi"/>
        <mkdir dir="${classes.dir}"/>
        <mkdir dir="${dist.dir}"/>
        <echo message="[PREPARE] Hoan tat"/>

        <record name="${logs.dir}/01-prepare.log" action="stop"/>
    </target>

    <!-- Phase 2: compile. -->
    <target name="compile" depends="prepare">
        <record name="${logs.dir}/02-compile.log"
                action="start" append="false" loglevel="verbose"/>

        <echo message="[COMPILE] Bat dau bien dich Java"/>
        <javac srcdir="${src.dir}"
               destdir="${classes.dir}"
               encoding="UTF-8"
               debug="true"
               includeantruntime="false"/>
        <echo message="[COMPILE] Hoan tat"/>

        <record name="${logs.dir}/02-compile.log" action="stop"/>
    </target>

    <!-- Phase 3: run the application for basic verification. -->
    <target name="smoke-test" depends="compile">
        <record name="${logs.dir}/03-smoke-test.log"
                action="start" append="false" loglevel="info"/>

        <echo message="[SMOKE TEST] Chay example.Hello"/>
        <java classname="example.Hello"
              fork="true"
              failonerror="true">
            <classpath>
                <pathelement location="${classes.dir}"/>
            </classpath>
        </java>
        <echo message="[SMOKE TEST] Hoan tat"/>

        <record name="${logs.dir}/03-smoke-test.log" action="stop"/>
    </target>

    <!-- Phase 4: create JAR. -->
    <target name="package" depends="smoke-test">
        <record name="${logs.dir}/04-package.log"
                action="start" append="false" loglevel="verbose"/>

        <echo message="[PACKAGE] Dong goi JAR"/>
        <jar destfile="${dist.dir}/app.jar"
             basedir="${classes.dir}"/>
        <echo message="[PACKAGE] Hoan tat"/>

        <record name="${logs.dir}/04-package.log" action="stop"/>
    </target>

    <target name="build" depends="package">
        <echo message="Build hoan tat: ${dist.dir}/app.jar"/>
    </target>

    <!-- Only delete build artifacts, keep logs for review. -->
    <target name="clean">
        <delete dir="${build.dir}"/>
    </target>

</project>
~~~

**Why declare paths using `location`?** Ant resolves values like `src`, `build`, and `logs` into absolute paths based on `basedir`. This avoids confusion between the project directory and the process's current working directory when determining log file locations.

**Why does each target use a different filename?** Ant identifies recorders by `name`. If the same `name` is used across multiple phases, the calls will control **the same recorder**, so the result may be multiple sections concatenated into one file instead of separate files.

**Why include `echo` at the beginning and end?** They create easy-to-find markers when reading the file. The completion marker appears when all tasks in the phase run successfully to the end; if a task throws an error and stops the build, the trailing line after it will not execute.

## 4. Running the Build and Inspecting Logs

Requirements: JDK and Apache Ant installed, and the `ant` command callable from the terminal. In the directory containing `build.xml`, run:

~~~bash
ant clean build
~~~

Ant executes `clean` first, then follows the dependency chain `bootstrap → prepare → compile → smoke-test → package → build`. Expected outputs:

- `build/classes/example/Hello.class`: compiled bytecode.
- `build/dist/app.jar`: packaged artifact.
- `logs/01-prepare.log` through `logs/04-package.log`: messages from each phase.

**Illustrative** example of `logs/02-compile.log` content (actual line count and messages depend on the Ant version, JDK, and source code state):

~~~text
[echo] [COMPILE] Bat dau bien dich Java
[javac] Compiling 1 source file to .../build/classes
[echo] [COMPILE] Hoan tat
~~~

Inspect logs from the terminal:

~~~bash
# macOS/Linux
cat logs/02-compile.log
grep -n "error" logs/02-compile.log
~~~

~~~powershell
# Windows PowerShell
Get-Content .\logs\02-compile.log
Select-String -Path .\logs\02-compile.log -Pattern 'error'
~~~

When you need to recompile to observe `javac` logs, run `ant clean build`. If you run `ant build` immediately after a successful build without changing source code, `javac` may see that classes are already up to date and skip recompilation; the log will then have fewer lines.

### How to Read Logs When an Error Occurs

Suppose the Java code has a syntax error and `javac` fails:

1. Check the last phase that started: `02-compile.log` has the `[COMPILE] Bat dau` marker.
2. Look for `error` messages, filenames, and line numbers provided by `javac` (if emitted by Ant).
3. If the `[COMPILE] Hoan tat` marker is missing, the work did not reach the end of the phase.
4. Since `package` depends on `smoke-test`, and `smoke-test` depends on `compile`, a compilation failure blocks subsequent phases. Log files from a previous run may still exist on disk, so never treat the presence of `04-package.log` as proof that the current run packaged successfully.

This last note is especially important: `append="false"` refreshes the file **when that recorder is created during the current run**. If a phase is never reached, Ant does not touch the old log file for that phase. To correlate logs for a single build, combine file timestamps or create a dedicated log directory per run.

## 5. Adjusting Detail Level and Appending Behavior

### Choosing Log Levels

~~~xml
<!-- Only error messages -->
<record name="${logs.dir}/errors.log"
        action="start" loglevel="error"/>

<!-- Record detailed diagnostic messages as well -->
<record name="${logs.dir}/compile-debug.log"
        action="start" loglevel="debug"/>
~~~

A project can enable **multiple recorders simultaneously**. For example, the `errors.log` and `compile-debug.log` recorders can both receive events during the compilation phase while filtering at different log levels. When you need completely isolated logs between phases, avoid overlapping unrelated recorders.

`loglevel` on `record` governs the content of **the written file**; it is separate from the terminal display level controlled by options like `ant -verbose` and `ant -debug`.

### Appending Across Runs

~~~xml
<record name="${logs.dir}/history.log"
        action="start" append="true" loglevel="info"/>
~~~

Use `append="true"` when you want to keep history in the same file. Add a run-delimiter line to distinguish sessions:

~~~xml
<tstamp>
    <format property="run.started" pattern="yyyy-MM-dd HH:mm:ss"/>
</tstamp>
<record name="${logs.dir}/history.log"
        action="start" append="true"/>
<echo message="===== BUILD BAT DAU: ${run.started} ====="/>
~~~

For per-phase logs used only to analyze the latest run, `append="false"` is usually easier to read. Remember: the `append` attribute only takes effect the first time a recorder for a filename is created in a build; calling `stop` and then `start` with the same name in the same build **does not clear and recreate the file**.

## 6. Distinguishing `record` from Other Logging Approaches

| Approach | Scope | Best-fit scenario |
|---|---|---|
| `<record name="..." action="start/stop"/>` | Active window within Ant's event stream | Creating `compile.log`, `test.log`, `package.log` per phase. |
| `ant -logfile full-build.log build` | Log of the entire Ant command, from the CLI logger's perspective | Saving an overall log, especially when errors happen before a recorder starts. |
| `<echo file="..." append="true" message="..."/>` | A single message explicitly authored by the build writer | Writing custom markers or summary info. |
| `ant -verbose build` or `ant -debug build` | Logger display level in the terminal | Viewing extra detail during manual runs. |

`record` and `-logfile` can be used together. For example:

~~~bash
ant -f build.xml -logfile full-build.log clean build
~~~

This command creates the overall log `full-build.log`, while the `record` tasks inside `build.xml` still produce separate files for each phase.

## 7. Common Implementation Pitfalls

### 7.1. Cannot Create Log File

**Symptom:** Ant reports an error when executing `record`, or the log path is not where expected.

**Common causes:** parent directory does not exist yet, insufficient write permissions, or relative paths are resolved against the command's working directory.

**Resolution:** create `logs.dir` in the `bootstrap` target, then use `<property name="logs.dir" location="logs"/>` and `name="${logs.dir}/..."`.

### 7.2. Log File Is Missing Expected Information

Check three things: whether the recorder was `start`ed before the task being monitored, whether `loglevel` is detailed enough, and whether that task actually emits messages through Ant's logging system. For external commands run via `<exec>` or `<java>`, separate output redirection may prevent those lines from reaching `record`.

### 7.3. Logs from Two Phases Are Mixed Together

This happens when the same recorder remains active across multiple phases or different recorders have overlapping active windows. Place `action="stop"` immediately after the group of tasks you want to capture and use a distinct filename for each phase.

### 7.4. Missing Closing Marker When Build Fails

Ant usually stops executing subsequent tasks in a target when a task fails. Therefore, a `<record action="stop"/>` command placed after a failing task may not run. The recorder still belongs to the build lifecycle and Ant closes the stream when the build ends, but **do not treat `stop` as a `finally` block that always executes**. Keep an overall log as well if failure investigation requires initialization steps and final build error info.

### 7.5. Log Not Refreshed Despite `append="false"`

If the file was not activated during the new run, old content stays on disk. This is why file existence should not be used as a signal that a phase ran. You can store logs in a directory named after a CI-provided run ID, or intentionally delete old logs before building if the retention policy permits.

### 7.6. Log Contains Sensitive Paths or Data

At `verbose`/`debug` levels, some tasks may print command arguments, paths, and configuration values. Avoid putting tokens, passwords, or secret keys in `echo` messages and logged parameters; set appropriate permissions on log files when publishing them to CI or shared systems.

## 8. Design Rules for Real-World Projects

A maintainable structure typically applies these principles:

- **One phase, one log file:** use descriptive names and sequence numbers to pinpoint where errors occur.
- **Open and stop intentionally:** place `start` right before the main task block; place `stop` right after it in the normal execution path.
- **Create directories before writing:** the target preparing storage locations must run before `record`.
- **Choose verbosity by need:** default to `info` or `verbose`; use `debug` only for deep investigation.
- **Mark phase start/end:** use `echo` to distinguish a run that succeeded through the end of the target from one that was interrupted.
- **Manage stale logs:** use `append` and a clear retention policy, especially in CI; never infer success from file existence.
- **Keep an overall log when needed:** errors prior to recorder activation and certain end-of-build messages must be tracked via the global logger.

## 9. Suggested Practice Exercises

After running the example, try three modifications to observe how the mechanism behaves:

1. Change `loglevel` on `02-compile.log` from `verbose` to `info`, run `ant clean build`, and observe the amount of information in the compilation log.
2. Intentionally remove a semicolon in `Hello.java`, run again, and find the filename and error line number in `02-compile.log`; check whether the `[COMPILE] Hoan tat` marker appears.
3. Fix the Java code, run successfully, then change `append="false"` to `append="true"` for one log and run twice; compare it with overwrite mode.

Through this exercise, the core takeaway is: **`record` creates a bounded observation window during Ant execution**. By placing `start/stop` boundaries properly, picking the right `loglevel`, and managing file lifecycles, you can turn a multi-step build into a set of logs that are easy to follow and troubleshoot.

**References:** [Apache Ant Manual — Record task](https://ant.apache.org/manual/Tasks/recorder.html), [Listeners & Loggers](https://ant.apache.org/manual/listeners.html).
