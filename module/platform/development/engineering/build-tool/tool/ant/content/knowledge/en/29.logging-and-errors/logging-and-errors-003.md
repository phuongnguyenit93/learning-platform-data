# Selecting Loggers and Listeners via Command-Line Options in Apache Ant

When running Apache Ant, the same build may require multiple kinds of logs: developers want to see errors in the terminal, testers need XML reports, and CI systems need to archive details for troubleshooting when a build fails. Ant allows configuring these observation methods directly on the command line without modifying `build.xml`.

The two most important options are `-logger` (selecting the primary logger) and `-listener` (registering additional event observers). Both accept **fully qualified Java class names**, yet serve different roles.

## 1. Understanding Ant's Logging Mechanism

During execution, Ant emits events such as:

- `buildStarted` / `buildFinished`: start or end of the entire build.
- `targetStarted` / `targetFinished`: start or end of a `target`.
- `taskStarted` / `taskFinished`: start or end of a task such as `<javac>`, `<copy>`, or `<echo>`.
- `messageLogged`: a task or Ant component logs a message with a specific priority level.

An object implementing `org.apache.tools.ant.BuildListener` can receive those events. `org.apache.tools.ant.BuildLogger` extends `BuildListener`, and additionally receives output/error streams, log level, and display modes configured by Ant.

```text
                       Apache Ant
                 (build, target, task)
                          |
                     BuildEvent
                          |
          +---------------+------------------+
          |                                  |
    Primary Logger                     Additional Listeners
    (default or -logger)               (-listener, multiple allowed)
          |                                  |
  Console / -logfile                Observe, collect,
  by level -verbose...              generate files or other integrations
```

**Points to distinguish:**

- **Logger** determines how the primary log is formatted and presented. If `-logger` is not specified, Ant uses `org.apache.tools.ant.DefaultLogger`.
- **Listener** observes events and performs actions defined by that class. Adding `-listener` **does not automatically replace** the primary logger.
- A single class can be both a logger and a listener, for example `org.apache.tools.ant.XmlLogger`. Specific behavior can differ depending on whether it is loaded via `-logger` or `-listener`.
- Loggers and listeners process events synchronously during the build. A logging component that is too slow can increase total build time.

## 2. Related Command-Line Options

General syntax:

```bash
ant [options] [target [target2 ...]]
```

| Option | Purpose | Notes |
|---|---|---|
| `-logger <classname>` | Select **one** primary logger | Class must implement `BuildLogger`; replaces the default logger. |
| `-listener <classname>` | Add a listener | `-listener` can be specified multiple times to register multiple classes. |
| `-logfile <file>` or `-l <file>` | Write the primary log stream to a file | Does not mean every listener writes to this file. |
| `-quiet` or `-q` | Reduce displayed messages | Suitable when only important information is needed. |
| `-silent` or `-S` | Show only task output and build errors | Less output than normal mode. |
| `-verbose` or `-v` | Show detailed messages | Useful for finding failing tasks and configurations. |
| `-debug` or `-d` | Show debugging-level information | Very large output; use purposefully. |
| `-emacs` or `-e` | Omit some log formatting decorations | Useful when reading or parsing plain-text output. |
| `-lib <path>` | Add JARs or Java classes to Ant's classpath | Required when using custom or third-party loggers/listeners. |
| `-Dname=value` | Pass a property to the build | Some loggers/listeners read properties to choose output files. |
| `-f <file>` or `-buildfile <file>` | Specify the build file | Used in examples to explicitly point to `build.xml`. |

You can view options supported by your local Ant version with `ant -help`. For `-quiet`, `-verbose`, and `-debug`, typically choose one appropriate level per run and avoid combining conflicting levels.

## 3. Creating an Example to Observe Differences

Create a `build.xml` file in a test directory:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="cli-log-demo" default="build">
    <target name="prepare">
        <echo level="info" message="Preparing project"/>
        <echo level="verbose" message="Preparation details"/>
        <echo level="debug" message="Debugging information"/>
    </target>

    <target name="build" depends="prepare">
        <echo message="Running build"/>
        <fail if="simulate.failure"
              message="Simulated build failure"/>
    </target>
</project>
```

In this example, `build` depends on `prepare`, and the `simulate.failure` property allows triggering an intentional failure. A command with `-Dsimulate.failure=true` activates the `<fail>` task; without that property, the build finishes normally.

Run the three basic output modes:

```bash
ant -f build.xml build
ant -f build.xml -verbose build
ant -f build.xml -debug build
```

In normal mode, Ant displays messages at level `info` and above according to the logger's policy. `-verbose` adds `verbose` messages; `-debug` reveals `debug` messages along with extensive internal details. Actual output may contain more than the `<echo>` lines because Ant and other tasks also log messages.

## 4. Selecting a Logger with `-logger`

Syntax:

```bash
ant -f build.xml -logger ten.package.LoggerClass build
```

### 4.1. Using the Default Logger

```bash
ant -f build.xml -logger org.apache.tools.ant.DefaultLogger build
```

`DefaultLogger` is the implicit choice when `-logger` is omitted. It presents targets, log lines, and `BUILD SUCCESSFUL` or `BUILD FAILED` outcomes in Ant's familiar style. Explicit declaration is usually only needed to document configuration or compare loggers.

### 4.2. Reducing Unnecessary Headers with NoBannerLogger

```bash
ant -f build.xml -logger org.apache.tools.ant.NoBannerLogger build
```

`NoBannerLogger` avoids printing target headers that have no useful output. It fits builds with many auxiliary targets where you only want to focus on activities that actually produce messages.

### 4.3. Adding Completion Timestamps with TimestampedLogger

```bash
ant -f build.xml -logger org.apache.tools.ant.listener.TimestampedLogger build
```

`TimestampedLogger` is similar to the default logger but adds a timestamp to the build completion message. It can be used when correlating multiple runs in CI history or operational logs.

### 4.4. Tracking Execution Time with ProfileLogger

```bash
ant -f build.xml -logger org.apache.tools.ant.listener.ProfileLogger build
```

`ProfileLogger` adds timestamps and execution durations for the build, targets, and tasks. Choose it when you need to find which part of the build process is taking time. This provides logger-level timing data and does not replace a dedicated JVM profiling tool.

### 4.5. Colorized Output with AnsiColorLogger

```bash
ant -f build.xml -logger org.apache.tools.ant.listener.AnsiColorLogger build
```

`AnsiColorLogger` uses ANSI color control codes to distinguish message levels. Effectiveness depends on whether the terminal supports ANSI. If combined with `-logfile`, ANSI codes may be written verbatim into the file, making the log harder to process with plain-text tools.

### 4.6. Choosing a Logger for Multi-Module Projects

For builds using `<ant>` or `<subant>` to invoke subprojects, you can use:

```bash
ant -logger org.apache.tools.ant.listener.BigProjectLogger -f build.xml build
```

`BigProjectLogger` helps identify the currently running project name, subproject boundaries, and corresponding targets. `SimpleBigProjectLogger` includes subproject information with a more compact presentation. With the simple single-project example above, the benefit of these two loggers is less apparent than in multi-project builds.

## 5. Adding Listeners with `-listener`

Syntax:

```bash
ant -f build.xml -listener ten.package.ListenerClass build
```

A listener is **added** to the list of event observers. This is the right approach to produce a secondary output, record build traces, or plug in a custom monitoring mechanism while keeping the primary log on the terminal.

### 5.1. Viewing Normal Logs While Generating an XML Report

```bash
ant -f build.xml \
    -listener org.apache.tools.ant.XmlLogger \
    -DXmlLogger.file=build-events.xml \
    build
```

> The multi-line command above uses `\` for line continuation in Unix-like shells. On Windows or when you want a command that works in any terminal, enter it on a single line as shown below.

```text
ant -f build.xml -listener org.apache.tools.ant.XmlLogger -DXmlLogger.file=build-events.xml build
```

`XmlLogger` registered as a listener collects events and writes an XML report to `build-events.xml`. If `XmlLogger.file` is not set, the default filename is `log.xml`. The default logger still prints information to the terminal.

The XML report is built from build events, including target, task, and duration information. `XmlLogger` accumulates data to finalize the content when the build finishes, so **you should not expect the complete XML to appear while the build is still running**.

### 5.2. Using XmlLogger as the Primary Logger

```bash
ant -f build.xml \
    -logger org.apache.tools.ant.XmlLogger \
    -logfile build-report.xml \
    build
```

When selecting `XmlLogger` via `-logger`, it becomes the primary logger and sends XML content to the logger output stream. `-logfile build-report.xml` redirects that stream to the corresponding file.

Key difference:

| Usage | Terminal log | XML file |
|---|---|---|
| `-listener org.apache.tools.ant.XmlLogger` | Default logger still runs | `log.xml` or `XmlLogger.file` |
| `-logger org.apache.tools.ant.XmlLogger -logfile build-report.xml` | Primary log redirected to file | `build-report.xml` |

Therefore, if you want **both readable text logs and an XML report**, it is usually best to use `XmlLogger` in the listener role.

### 5.3. Registering Multiple Listeners

```bash
ant -f build.xml \
    -listener org.apache.tools.ant.XmlLogger \
    -listener com.example.ant.AuditListener \
    -DXmlLogger.file=events.xml \
    -lib tools/ant-audit.jar \
    build
```

This example assumes `tools/ant-audit.jar` contains the compiled `com.example.ant.AuditListener` class and all required dependencies. Ant will register both listeners. Each listener processes events according to its own logic; do not assume they produce the same log format or write to the same file.

**Note:** `-logger` selects only one primary logger; repeating `-logger` to specify two classes is invalid usage. To add parallel recording mechanisms, consider `-listener`.

## 6. Combining Logger, Listener, and Log File

Options can be combined to meet multiple needs in a single run:

```bash
ant -f build.xml \
    -logger org.apache.tools.ant.NoBannerLogger \
    -listener org.apache.tools.ant.XmlLogger \
    -DXmlLogger.file=events.xml \
    -logfile console.log \
    -verbose \
    build
```

In this configuration:

1. `NoBannerLogger` creates the text build log at `verbose` level.
2. `-logfile console.log` redirects the primary log into `console.log`.
3. `XmlLogger` receives events and creates `events.xml` independently.
4. The build still returns a success or failure exit code according to execution results; changing the logger does not turn a failed build into a successful one.

To test the failure case:

```bash
ant -f build.xml \
    -listener org.apache.tools.ant.XmlLogger \
    -DXmlLogger.file=failed-build.xml \
    -Dsimulate.failure=true \
    build
```

At that point, the `build` target reaches `<fail>` and ends with `BUILD FAILED`. The listener still gets the opportunity to record the build completion event along with error details. This is useful when testing CI failure reporting systems.

## 7. Loading Custom Loggers or Listeners with `-lib`

Ant's built-in loggers and listeners do not require extra JARs. For classes written by your development team, Ant's classpath must see the class before the build starts.

For example, suppose you packaged:

```text
tools/
└── audit-listener.jar
    └── com/example/ant/AuditListener.class
```

Run:

```bash
ant -lib tools/audit-listener.jar \
    -listener com.example.ant.AuditListener \
    -f build.xml build
```

If the path contains spaces, wrap the path in quotes:

```text
ant -lib "C:/build tools/audit-listener.jar" -listener com.example.ant.AuditListener -f build.xml build
```

The selected class must be compatible with the corresponding interface: `BuildLogger` for `-logger`, `BuildListener` for `-listener`, instantiable as required by Ant, and not missing dependency JARs. Typically these classes need a public no-argument constructor.

For custom listeners, avoid writing directly to `System.out` or `System.err` inside the `messageLogged` callback. Ant may redirect standard output into log events; writing to it from that callback risks creating an infinite logging loop. Custom loggers should use the streams Ant provides via the `BuildLogger` mechanism.

## 8. Message Levels and Choosing the Right Combination

Common message levels in Ant ordered from least to most detailed are: `error`, `warning`, `info`, `verbose`, `debug`. The chosen output level determines **which messages are presented by the logger**, while which events a listener receives and how it handles them depends on each implementation.

| Goal | Suggested command | Reason |
|---|---|---|
| Daily build run | `ant -f build.xml build` | The default logger is usually readable enough. |
| Monitor only critical info | `ant -q -f build.xml build` | Reduces message volume. |
| Investigate config or task errors | `ant -v -f build.xml build` | Displays additional operational details. |
| Deep analysis needed | `ant -d -f build.xml build` | Emits more debug info to output. |
| Find slow targets/tasks | `ant -logger org.apache.tools.ant.listener.ProfileLogger -f build.xml build` | Includes timing duration per part. |
| Save machine-readable report | `ant -listener org.apache.tools.ant.XmlLogger -f build.xml build` | Produces both normal logs and XML. |
| Redirect primary log to file | `ant -logfile build.log -f build.xml build` | Suitable when archiving run history. |

When publishing logs to CI, consider that `-debug` can expose paths, properties, or environment details printed by tasks. Enable only the necessary level, manage log access permissions, and avoid putting passwords or tokens into task messages.

## 9. Common Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Ant cannot find logger/listener | Wrong fully qualified class name, missing JAR, or missing dependency | Verify FQCN; add to classpath via `-lib`. |
| Build fails due to multiple `-logger` flags | Ant allows only one primary logger | Keep one `-logger` and use `-listener` for additional components. |
| Using `-listener` does not change terminal formatting | Listeners receive events without replacing the primary logger | Use `-logger` if the goal is to change primary log formatting. |
| `events.xml` not found in expected location | `XmlLogger.file` not set, looking in wrong working directory, or build not finished yet | Set explicit file path; wait for Ant to finish before checking. |
| Using `-logfile` but listener writes a different file | `-logfile` applies to the primary logger's stream | Configure the listener's own output target, such as `XmlLogger.file`. |
| Color log file contains strange control characters | `AnsiColorLogger` writes ANSI codes into the file | Use a plain-text logger when saving/parsing logs. |
| `verbose` or `debug` messages are missing | Log level is lower than the message level | Use `-verbose` or `-debug` when needed. |
| Duplicate logs or noticeably slower build | Loading multiple listeners writing the same content or heavy listener I/O | Review the number of listeners and event-writing cost. |

When encountering listener/logger initialization errors, inspect the earliest exception message in the run, especially `ClassNotFoundException` and `NoClassDefFoundError`. `ant -version`, `ant -help`, and `ant -diagnostics` are also helpful to confirm the Ant version and environment in use.

**Do not use `org.apache.tools.ant.listener.Log4jListener` based on Log4j 1.x for new configurations:** that version of Log4j has reached end-of-life and has known security vulnerabilities. If an existing system requires integrating a logging library, evaluate a compatible, actively maintained alternative and its dependencies.

## 10. Practice: Choosing Configuration by Requirement

**Scenario A — Small project:** Only need to know if the build succeeded or failed and view task messages. Run `ant -f build.xml build`. No special logger needed yet.

**Scenario B — Multi-subproject build:** Logs mix across subprojects. Choose `BigProjectLogger` to distinguish context and quickly identify the subproject causing an error.

**Scenario C — CI needing two kinds of evidence:** Humans read `console.log`, tools process `events.xml`. Combine `-logger` or the default logger with `-logfile`, while registering `XmlLogger` via `-listener`.

**Scenario D — Slow build:** Use `ProfileLogger` to find time-consuming targets and tasks before deciding whether deeper profiling with another tool is needed.

You can experiment with the `build.xml` from section 3: enable `-verbose`, `-debug`, use `XmlLogger` in both roles, and then add `-Dsimulate.failure=true`. Observe the differences between terminal output, output files, and Ant's exit code.

## 11. References

- [Apache Ant Manual — Running Apache Ant](https://ant.apache.org/manual/running.html): command-line syntax, `-logger`, `-listener`, `-logfile`, `-lib`, and verbosity levels.
- [Apache Ant Manual — Listeners & Loggers](https://ant.apache.org/manual/listeners.html): event mechanism, built-in loggers, and configuring `XmlLogger`.
- [Apache Ant API — BuildListener](https://ant.apache.org/manual/api/org/apache/tools/ant/BuildListener.html) and [BuildLogger](https://ant.apache.org/manual/api/org/apache/tools/ant/BuildLogger.html): interfaces for custom extensions.

When selecting tools, start with the question of **who will read the log and where**: the terminal needs readable text, CI may need archived files, and automated processing systems need structured formats. Using `-logger` for the primary log and adding `-listener` when extra observation or data export is needed is the most controllable configuration pattern.
