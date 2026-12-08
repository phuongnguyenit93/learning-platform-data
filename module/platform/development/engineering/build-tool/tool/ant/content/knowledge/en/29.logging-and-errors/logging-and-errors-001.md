# Using `echo`, Log Levels, and `target`-Contextual Messages in Apache Ant

## 1. Why Design Logging for a Build?

When running Apache Ant, a project typically executes multiple `target`s in sequence: preparing directories, compiling, testing, packaging, and releasing. If every step prints messages like "Running..." or "Success" without specifying which step it is, log readers have difficulty identifying where a failure occurred. Conversely, printing too many details in every build buries real warnings and errors.

Ant provides the `<echo>` task to output messages. Each message can be assigned a **log level**; its content can also carry the **context of the target**, environment, and output being processed. Combining these three elements makes logs more consistent to read on local machines, in CI terminals, and in archived files.

After this lesson, you will be able to:

- Use `<echo>` to log single-line or multi-line messages and interpolate property values.
- Choose the `error`, `warning`, `info`, `verbose`, or `debug` level appropriately for the purpose.
- Predict which messages appear when running Ant with `-quiet`, default, `-verbose`, or `-debug`.
- Format messages by `target` name to identify the running step and its outcome.
- Distinguish between **logging an error message** and **actually halting the build due to an error**.
- Choose an appropriate way to store logs without exposing sensitive data.

## 2. How Does `echo` Work?

The simplest syntax:

```xml
<target name="hello">
    <echo message="Hello from Apache Ant!"/>
</target>
```

You can place the message inside the body of the task:

```xml
<target name="hello">
    <echo>This is a message inside the echo body.</echo>
</target>
```

For multi-line messages, use the body for better readability:

```xml
<target name="show-plan">
    <echo>Planned workflow:
1. Prepare inputs
2. Compile source code
3. Package artifacts</echo>
</target>
```

Key characteristics to remember:

1. `message` is suitable for short sentences, especially when you want to avoid accidental newlines or whitespace caused by XML indentation. The `<echo>...</echo>` body is suitable for long or multi-line content.
2. When `file` is not specified, the message is sent to Ant's logging system. The active logger/listener determines how it is displayed; the familiar `[echo]` prefix usually comes from the default logger.
3. `echo` is a task inside a `target`. It only executes when the build flow actually passes through that location; placing an `echo` inside an uninvoked `target` produces no log output.
4. Ant substitutes defined property expressions, such as `${build.dir}`, before displaying the message. Undefined properties may remain as raw `${...}` expressions in the log, so you should verify where they are declared and what values are passed in.

Example of attaching properties to a message:

```xml
<project name="build-example" default="show-config">
    <property name="build.dir" location="build/classes"/>
    <property name="profile" value="local"/>

    <target name="show-config">
        <echo level="info"
              message="[show-config][${profile}] Build directory: ${build.dir}"/>
    </target>
</project>
```

When invoking `ant -Dprofile=ci show-config`, the command-line property sets `profile` to `ci`. Properties in Ant are essentially **immutable once set**; therefore, you should not design every `target` to overwrite a shared `target.name` property and expect the value to update. The safe approach is to write the `target` name explicitly in the message or pass it as a macro parameter.

## 3. Understanding the Five Log Levels of `echo`

`<echo>` supports five values for the `level` attribute. The order from most severe to most detailed is:

| Level | When to use | Example message |
| --- | --- | --- |
| `error` | Report a severe error; usually paired with a mechanism that actually terminates the build | `[verify] Cannot create artifact` |
| `warning` | Anomaly detected, but the build can still continue | `[docs] Optional documentation missing` |
| `info` | Execution milestones and key results that should be visible in a normal run | `[compile] Starting compilation` |
| `verbose` | Supporting details only needed when investigating an issue | `[compile] Output: build/classes` |
| `debug` | Detailed diagnostic data meant for debugging sessions | `[resolve] Using configuration path X` |

**Easy-to-miss detail:** if `level` is omitted, `echo` defaults to **`warning`**. Therefore:

```xml
<echo message="Starting compilation"/>
```

is not equivalent in log level to:

```xml
<echo level="info" message="Starting compilation"/>
```

For normal progress messages, declare `level="info"` explicitly. If you leave the default `warning` for every message, quiet mode can still be flooded with non-warning messages.

### 3.1. Command-Line Visibility Modes

Assuming only Ant's default logger is used, the following table shows typical verbosity levels:

| Command run | Displayed levels | Purpose |
| --- | --- | --- |
| `ant -quiet` or `ant -q` | `error`, `warning` | Retain only noteworthy issues |
| `ant` | `error`, `warning`, `info` | Daily build monitoring |
| `ant -verbose` or `ant -v` | Adds `verbose` | Inspect steps and parameters |
| `ant -debug` or `ant -d` | Adds `debug` | Deeply investigate Ant's behavior |

Target names, task names, messages generated by other tasks, and line formatting may vary depending on the logger, listener, or CI environment. The table above focuses on the **message filtering threshold** of the logging system and does not guarantee identical stdout output across all machines.

Example:

```xml
<target name="inspect-log-levels">
    <echo level="error" message="[inspect] error"/>
    <echo level="warning" message="[inspect] warning"/>
    <echo level="info" message="[inspect] info"/>
    <echo level="verbose" message="[inspect] verbose"/>
    <echo level="debug" message="[inspect] debug"/>
</target>
```

Run in sequence:

```bash
ant -q inspect-log-levels
ant inspect-log-levels
ant -v inspect-log-levels
ant -d inspect-log-levels
```

In default mode, the three messages `error`, `warning`, and `info` can be displayed; the last two appear when the verbosity threshold is raised appropriately. The `echo` task is still **executed** even when the logger does not display its message.

### 3.2. `level="error"` Does Not Fail the Build

This is a critical distinction between **logging** and **execution flow control**:

```xml
<target name="wrong-error-handling">
    <echo level="error" message="[check] Missing configuration file"/>
    <echo level="info" message="[check] Ant can still reach this line"/>
</target>
```

The message has level `error`, but `echo` alone does not throw an error and does not return a failed status for the build. If a required input is missing, use `<fail>`:

```xml
<target name="check-input">
    <available file="config/app.properties"
               type="file"
               property="app.config.exists"/>

    <fail unless="app.config.exists"
          message="[check-input] Missing config/app.properties; please add it before building."/>

    <echo level="info"
          message="[check-input] Verified required configuration file"/>
</target>
```

`<fail>` halts the build flow with an error and passes the message to the logger. If `config/app.properties` does not exist, statements after `<fail>` will not run. Usually there is no need to add an `echo level="error"` right before `<fail>` with the exact same content, as it creates duplicate log entries.

## 4. Organizing Messages by `target` Context

Ant prints the `target` name in certain places in the default log, but **does not automatically insert the currently running target name into the `message` string of each `echo`**. This becomes even more important when logs are aggregated from multiple jobs, copied as short snippets, or output through a different logger.

An easy-to-search pattern is:

```text
[target][environment] Event + object + result/suggested action
```

Examples:

- `[prepare][ci] Creating build/classes directory` — identifies both the step and the environment.
- `[compile][ci] Starting compilation from src` — includes the action and source.
- `[package][ci] Created dist/demo.jar` — states the concrete result.
- `[verify][ci] Missing config/app.properties; please add the file` — states the error and remediation.

It is not necessary to put every piece of information on every line. For instance, a `verbose` message describing a path can be shorter, as long as the `target` that produced it remains identifiable.

### 4.1. Complete `build.xml` Example

The following example assumes a small Java project with source code in `src/` and run with a JDK. The `build.xml` file can be placed in the project root directory:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="ant-log-demo" default="package" basedir=".">

    <!-- Command-line -Dbuild.profile=ci takes precedence. -->
    <property name="build.profile" value="local"/>
    <property name="src.dir" location="src"/>
    <property name="classes.dir" location="build/classes"/>
    <property name="dist.dir" location="dist"/>
    <property name="artifact.name" value="demo"/>

    <target name="prepare">
        <echo level="info"
              message="[prepare][${build.profile}] Preparing ${classes.dir}"/>
        <mkdir dir="${classes.dir}"/>
        <echo level="verbose"
              message="[prepare] Output directory: ${classes.dir}"/>
    </target>

    <target name="compile" depends="prepare">
        <available file="${src.dir}"
                   type="dir"
                   property="src.dir.exists"/>

        <fail unless="src.dir.exists"
              message="[compile] Missing ${src.dir}; please create the source directory."/>

        <echo level="info"
              message="[compile][${build.profile}] Starting compilation"/>

        <javac srcdir="${src.dir}"
               destdir="${classes.dir}"
               includeantruntime="false"
               encoding="UTF-8"/>

        <echo level="info"
              message="[compile] Compilation complete"/>
    </target>

    <target name="package" depends="compile">
        <mkdir dir="${dist.dir}"/>

        <echo level="info"
              message="[package][${build.profile}] Creating JAR"/>

        <jar destfile="${dist.dir}/${artifact.name}.jar"
             basedir="${classes.dir}"/>

        <echo level="info"
              message="[package] Created ${dist.dir}/${artifact.name}.jar"/>
        <echo level="debug"
              message="[package] JAR data source: ${classes.dir}"/>
    </target>

</project>
```

Run:

```bash
ant package
ant -Dbuild.profile=ci package
ant -q package
ant -v package
```

The dependency flow is `package → compile → prepare`: Ant executes `prepare` first, then `compile`, then `package`. In a normal build, the `echo level="info"` statements show the currently running step; `-v` adds the `verbose` messages. If the `src/` directory is missing, `<fail>` in `compile` clearly states the cause and `package` is not executed.

Notice that the "Created JAR" message comes **after** the `<jar>` task. Placing it there avoids announcing success before the operation actually finishes. You should also include the artifact path right inside the message so CI operators know which file to inspect.

### 4.2. Choosing When to Emit Messages

| Position in target | What to log | Reason |
| --- | --- | --- |
| Before a major task | `Starting compilation from src` | Makes it easy to identify the last step before an error |
| After a task completes | `Created dist/demo.jar` | Avoids announcing success prematurely |
| When an acceptable anomaly occurs | `Optional docs not found; skipping` | Helps explain why the output is partially missing |
| During detailed investigation | `Reading classes from build/classes` | Can be filtered out of normal logs |
| When a required condition fails | `<fail message="..."/>` | Halts the build and reports a clear cause |

For a `target` with `depends`, logs can interleave with messages produced by other Ant tasks. A contextual prefix in `message` makes it easy to trace events even when the reader only has an excerpt.

## 5. Avoiding Prefix Repetition with `macrodef`

In a large build, many `target`s share the same log format. You can define a macro once at the `project` level, then pass the `target` name and message at each call site:

```xml
<!-- Place inside <project>, outside the <target> elements. -->
<macrodef name="log-step">
    <attribute name="area"/>
    <attribute name="message"/>
    <attribute name="level" default="info"/>
    <sequential>
        <echo level="@{level}"
              message="[@{area}][${build.profile}] @{message}"/>
    </sequential>
</macrodef>

<target name="verify-artifact" depends="package">
    <log-step area="verify-artifact"
              message="Checking output JAR file"/>

    <available file="${dist.dir}/${artifact.name}.jar"
               property="artifact.exists"/>

    <fail unless="artifact.exists"
          message="[verify-artifact] Output JAR file not found"/>

    <log-step area="verify-artifact"
              level="verbose"
              message="JAR file is present at ${dist.dir}"/>
</target>
```

This snippet is used alongside `<project>` and the properties from the previous example; add the macro before the `target`s, then add the `verify-artifact` target to the project. Calling `ant verify-artifact` automatically runs its `package` dependency and then checks the JAR file.

Inside `macrodef`, `@{area}` syntax denotes a **macro parameter**, whereas `${build.profile}` denotes an **Ant property**. The two value-substitution mechanisms are distinct. Making `area` a parameter also solves the issue that Ant does not provide a universal property that automatically updates to the currently executing target name everywhere.

Only use a macro when multiple targets genuinely share a convention. For small builds, a direct `<echo level="info" message="[compile] ..."/>` is usually easier to understand.

## 6. Combining Logging with Conditions and Execution Paths

There are three situations to distinguish:

**Target does not run.** If a `target` is not in the dependency chain of the invoked command, the `echo` tasks inside it will not run either.

**Target is skipped by `if` / `unless`.** These attributes check **property existence** in traditional target syntax, not simply whether the string value equals `true`. Thus `-Dskip=false` still defines the `skip` property, which can cause a `target unless="skip"` to be skipped. Do not rely solely on the absence of a message to conclude that a task ran.

**Task fails before the final message.** Given the sequence:

```xml
<echo level="info" message="[compile] Starting"/>
<javac srcdir="src" destdir="build/classes"
       includeantruntime="false"/>
<echo level="info" message="[compile] Completed"/>
```

if `<javac>` fails, the "Completed" message does not appear. This is the intended behavior. For readability, never print `Completed` before the task it describes.

A conditional warning should also appear only when the anomaly actually occurs. The standalone example below uses `available` to check for the existence of optional documentation:

```xml
<project name="optional-docs" default="check-docs">
    <available file="docs/README.md" property="docs.exists"/>

    <target name="warn-missing-docs" unless="docs.exists">
        <echo level="warning"
              message="[warn-missing-docs] Missing docs/README.md; skipping documentation packaging step"/>
    </target>

    <target name="check-docs" depends="warn-missing-docs">
        <echo level="info"
              message="[check-docs] Finished checking optional documentation"/>
    </target>
</project>
```

`warning` is appropriate here because the documentation is **optional**. If documentation is a required input, switch to `<fail>` with a clear reason.

## 7. Writing Messages to a File and Collecting Full Build Logs

### 7.1. Using `echo file="..."` When Creating a Text File

`echo` can also write directly to a file:

```xml
<target name="write-status">
    <mkdir dir="build/logs"/>
    <echo file="build/logs/status.txt"
          append="true"
          encoding="UTF-8"
          message="[write-status] Processing step completed"/>
</target>
```

Here:

- `file` specifies the destination file instead of the logger system's normal output destination.
- `append="true"` appends content to the end of the file; without `append`, the default behavior is to overwrite the destination file's content.
- `encoding="UTF-8"` explicitly selects the character encoding for the written file content on Ant versions that support this attribute.

This is a way to create a status file or a few formatted lines of text. It **does not automatically capture** all messages from `<javac>`, `<copy>`, `<jar>`, and other tasks. Furthermore, messages redirected to `file` should not be expected to appear simultaneously on the console.

### 7.2. Collecting Logs for an Entire Run

If you want to save the entire build process to read later, use the command-line option:

```bash
ant -Dbuild.profile=ci -logfile build.log package
```

The `-logfile` option (short form `-l`) directs Ant's log output into the specified file. In CI environments, `build.log` can be saved as a diagnostic artifact according to the project's retention policy.

Ant also has a `<record>` task to start or stop logging during a portion of the build process. Choose `echo file="..."` when you need a **file whose content you control**, and choose a logger, `-logfile`, or `record` when you need to **capture the build's event stream**. Do not confuse these two purposes.

## 8. Logging Conventions for Pipelines and Security

To keep a project's logs readable across multiple environments, you can apply the following rules:

| Event | Recommended level | Notes |
| --- | --- | --- |
| Start / end of a major target | `info` | Include target name and artifact if applicable |
| Build paths, non-sensitive config choices | `verbose` | Enable only when investigating |
| Deep diagnostic parameters | `debug` | Can produce a very large number of lines |
| Skipping an optional step due to missing input | `warning` | State what was skipped and its impact |
| Missing a required condition | `fail` with error message | Do not use `echo level="error"` alone |
| Normal conditions not useful to track | Logging may not be needed | Avoid excessive printing |

Keep log content concise while still answering three questions: **which target? what happened? what to do next?** For example, `[verify] Missing output` is less helpful than `[verify] Could not find dist/demo.jar; please check the package step`.

Do not print passwords, tokens, API keys, environment variables containing secrets, or full command lines containing credentials. `echo` is not a secret-masking mechanism; neither `debug` level nor writing logs to a file makes that data safe. When sharing `build.log`, review what **other tasks** have output, not only the `echo` lines you wrote yourself.

## 9. Diagnosing Missing or Excessive Messages

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `info` messages are missing | Running with `-quiet` or another logger filtering `info` | Try default `ant`; check logger configuration |
| `verbose` / `debug` messages are missing | Log threshold is not detailed enough | Use `-v` or `-d` when needed |
| No messages from a target appear at all | Target is not in the run chain, was skipped by a condition, or build failed early | Check `default`, `depends`, `if`, `unless`, and earlier errors |
| Normal messages still appear under `-q` | `echo` is using the default `warning` level | Specify `level="info"` |
| Console prints raw `${some.property}` | Property was not declared with the right name or does not exist at the time of use | Check name, declaration order, and `-D` values |
| Build still succeeds after an `error`-level message | `echo` only logs messages | Use `<fail>` or let the task actually throw an error |
| Multiple targets all print "Done" | Messages lack context | Add target prefix and artifact name |
| Log file is missing messages from other tasks | Using `echo file="..."` for a single message | Use `-logfile` or an appropriate recorder |
| CI log is too long | Overusing `info`/`warning` for repetitive details | Move details to `verbose`/`debug`, reduce logging in loops |

If neither `echo` nor messages from other tasks appear, check the actual Ant command and the logger/listener used by the environment before editing `target` contents.

## 10. Short Practice Exercises

**Exercise 1 — Observe log levels.** Create a `build.xml` with the `inspect-log-levels` target from section 3. Run it with `-q`, default, `-v`, and `-d`. Note which log levels are displayed. Then remove `level` from one `echo` and observe why it still appears in `-q` mode.

**Exercise 2 — Add target context.** Using the `ant-log-demo` example from section 4:

1. Run `ant -Dbuild.profile=local package` and identify the messages from each `target`.
2. Run `ant -Dbuild.profile=ci -v package`; find the line stating the output directory.
3. Temporarily rename or remove the `src/` directory, run again to observe the `<fail>` message, and verify that the "Created JAR" line is not printed.
4. Add `macrodef log-step` to the project, use it in another `target`, and compare the formatting of the log lines.

When designing real builds, use `info` for milestones needed every day, `verbose`/`debug` for investigative data, `warning` for recoverable anomalies, and `<fail>` when an error must block the build. Every message should be tied to a `target` and a specific event so readers can follow progress even from a partial log excerpt.
