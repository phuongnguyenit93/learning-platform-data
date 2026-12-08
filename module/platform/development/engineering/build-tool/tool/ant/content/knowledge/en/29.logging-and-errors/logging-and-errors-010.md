# Building a Minimal Reproducible Example and Collecting Diagnostic Data in Apache Ant

An Apache Ant error is often reported with just a few trailing lines like `BUILD FAILED`, yet those lines alone are not enough to determine the cause. The same message can stem from `build.xml` configuration, relative paths, JDK version, environment variables, task libraries, or leftover files from a previous build.

Effective investigation consists of two closely linked activities:

1. **Building a minimal reproducible example** (MRE): the smallest build that still produces the exact error under study.
2. **Collecting diagnostic data**: recording the Ant invocation, relevant environment, logs, and test results so others can re-run and verify the cause.

This lesson uses Ant's built-in tasks to illustrate the entire workflow, from a failing build to a data bundle ready to share for support.

## 1. What Should a Good Reproduction Demonstrate?

A useful reproduction must answer four questions:

| Question | Required data |
|---|---|
| **What was run?** | `build.xml`, targets, full `ant` command, required properties, and working directory. |
| **What was expected?** | Intended successful behavior: creating a JAR, copying a file, compiling code, or running tests. |
| **What actually happened?** | Error message, failing target/task, process exit code, and side effects that occurred. |
| **Which condition triggers the error?** | Input files, paths, JDK/Ant, dependencies, or properties whose change makes the error appear or disappear. |

A **minimal** reproduction does not mean stripping down to one line of XML at all costs. It must preserve *all conditions necessary for the error to still appear* while removing parts that do not affect the symptom. An overly short example where the error vanishes fails to demonstrate the original problem.

An **isolated** reproduction should run from its own dedicated directory, using only explicitly listed files and tools. If a JAR, data directory, or special environment variable is required, document them clearly as mandatory inputs.

A **verifiable** reproduction needs a failing case and, whenever possible, a single small change that makes it pass. That pair of outcomes lets you test hypotheses about the cause.

## 2. Before Stripping Down: Record the Original Error

Do not start by deleting half of `build.xml`. First, pin down the exact failing run:

- The Ant command used, including `-f`, targets, `-Dname=value`, `-lib`, and influential options.
- **Working directory** when running the command. Distinguish the directory where Ant was invoked from the project's `basedir` and paths inside properties.
- Required input files and their state: existence, letter casing, permissions, encoding, creation timestamps.
- Ant version, JDK version actually used by Ant, operating system, and execution mechanism (terminal, IDE, CI).
- Whether the symptom occurs consistently, only in CI, or only after an earlier build.

Example of a sufficiently clear original error description:

```text
Working directory: /workspace/demo
Command: ant -f ant-repro/build.xml reproduce
Expected: create ant-repro/output/input.txt
Actual: BUILD FAILED at <copy> task
Condition: ant-repro/fixtures/input.txt does not exist yet
```

Note: in Ant, `-Dsource.file=...` creates a *user property* that takes precedence over a `<property name="source.file" .../>` declaration of the same name in the buildfile. Therefore, omitting a `-D` flag can cause someone else to reproduce a different scenario.

If the failure occurs only in CI, save the job name, commit or code version, runner JDK, relevant workspace paths, and exact invocation command. This information is **reproduction context**, not proof sufficient to assert a cause.

## 3. Creating a Minimal Example: Missing Source File in `<copy>`

Let's build a small example using only Ant and one input text file. Initial structure:

```text
ant-repro/
└── build.xml
```

Contents of `ant-repro/build.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="ant-repro" default="reproduce" basedir=".">
    <property name="source.file" value="fixtures/input.txt"/>

    <target name="reproduce">
        <copy file="${source.file}" tofile="output/input.txt"/>
    </target>
</project>
```

Here:

- `default="reproduce"` picks the default target if no target name is passed.
- `basedir="."` resolves the root directory relative to `build.xml`'s location. Even when invoked from a parent directory, `fixtures/input.txt` is still resolved relative to the Ant project's base directory.
- `source.file` is a property with a default value. It can be overridden via `-Dsource.file=...`.
- `<copy>` fails by default if the declared source file does not exist.

### 3.1. Running and Recording the Failure State

From the directory **containing** `ant-repro/`, run:

```bash
ant -f ant-repro/build.xml reproduce
```

When `ant-repro/fixtures/input.txt` has not been created yet, the build fails at the `<copy>` task. A typical message looks like:

```text
reproduce:
     [copy] ...

BUILD FAILED
.../ant-repro/build.xml:6: Could not find file .../fixtures/input.txt to copy.
```

This is an **abbreviated illustration**; line numbers, path formatting, wording, and log volume depend on your Ant version and actual environment. Keep the verbatim message when filing a report.

This error is fully reproducible with just one `build.xml` file and the missing-file input condition. No network access, Gradle, Maven, Java source code, or external libraries are required.

### 3.2. Changing Exactly One Condition for Comparison

Create the fixture. On Linux/macOS, from the directory containing `ant-repro/`:

```bash
mkdir -p ant-repro/fixtures
printf 'hello\n' > ant-repro/fixtures/input.txt
ant -f ant-repro/build.xml reproduce
```

On Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path ant-repro/fixtures | Out-Null
Set-Content -Path ant-repro/fixtures/input.txt -Value "hello" -Encoding UTF8
ant -f ant-repro/build.xml reproduce
```

Now Ant has a source file to copy and, barring other filesystem errors, creates `ant-repro/output/input.txt` and finishes with `BUILD SUCCESSFUL`.

Compare the two runs:

| Factor | Run 1: reproduce failure | Run 2: control |
|---|---|---|
| `build.xml` | Unchanged | Unchanged |
| `ant -f ... reproduce` command | Unchanged | Unchanged |
| `fixtures/input.txt` | Does not exist | Exists |
| Expected result | `BUILD FAILED` at `<copy>` | `BUILD SUCCESSFUL`, output file present |

This is a **single-variable experiment**: the existence of the input file is the intentional difference between the two runs.

### 3.3. Demonstrating Command-Line Property Impact

Suppose you have `ant-repro/fixtures/alternate.txt`. You can specify a different source without editing XML:

```bash
ant -f ant-repro/build.xml \
    -Dsource.file=fixtures/alternate.txt \
    reproduce
```

Multi-line examples in this lesson use `\` for Unix-style shell line continuation; on Windows, enter the command on one line:

```text
ant -f ant-repro/build.xml -Dsource.file=fixtures/alternate.txt reproduce
```

The `fixtures/alternate.txt` value is still resolved relative to the Ant project's base directory when used as a task path. If the alternate file does not exist, you again get a missing-source error, yet **the missing path has changed**. Document properties explicitly in reports so others do not reproduce the wrong failure.

## 4. Shrinking a Real-World Ant Failure

In a real project, the failing point might sit inside `init → resolve → compile → package → deploy`. You can narrow scope in the following order.

### Step 1 — Identify the First Failing Point

Read upward from `BUILD FAILED` to the relevant target and task. Distinguish:

- **Cannot parse buildfile**: invalid XML, invalid task name, missing `import`, or invalid task attributes.
- **Cannot resolve dependency/task**: `taskdef` cannot find class, missing JAR, or wrong classpath.
- **Runtime task failure**: missing file, `<javac>` compile failure, `<exec>` non-zero exit code, `<copy>` permission denied.
- **Dependent target failure**: a target invoked via `depends` failed before the target you intended to run.

The last printed target name is not necessarily the *source* of the error. Look for stack traces or lines with `build.xml:line` to identify the actual task/attribute.

### Step 2 — Create an Isolated Directory

Create a fresh directory holding only the trimmed `build.xml`, small data files, and JARs genuinely required by the error. Do not send the entire project source tree when only reproducing an issue in `<copy>` or `<property>`.

Example final layout:

```text
ant-repro/
├── build.xml
├── fixtures/
│   └── input.txt       # if the error requires an existing file
├── lib/
│   └── custom-task.jar # only if a custom task is actually needed
└── README-repro.md     # describes how to run and results
```

Files in the layout depend on the case; the missing-file scenario in section 3 initially needed only `build.xml`.

### Step 3 — Remove Unnecessary Pieces One by One

Start from the failing target, then progressively remove:

1. Targets not on the execution path leading to the error.
2. Tasks before/after the error that do not produce required inputs.
3. Properties that do not affect the failing task.
4. Unused `import`, `include`, `macrodef`, `presetdef`, `taskdef`, and classpath entries.
5. Large files and service connections, replacing them with small, deterministic fixtures.

**After each reduction, re-run the exact command and verify whether the error still occurs.** If the error disappears, the piece just removed may be a necessary precondition; restore it or clarify the dependency before continuing.

For a compilation failure, for instance, the minimal case may still need a small Java file, a `<javac>` target, matching `source`/`target` or `release` settings, and the JAR containing the relevant API. You cannot replace all of that with an arbitrary `<fail>`, as doing so merely fabricates a different error.

### Step 4 — Pin Execution Conditions

Keep consistent:

- `basedir` and the directory where the command is run.
- Target names, `depends` order, and `-D` properties.
- Ant/JDK versions and JARs passed with `-lib` or `taskdef` if relevant.
- File encoding, paths with spaces/Unicode characters, and case sensitivity when investigating path bugs.
- Pre-build state: whether the output directory exists; whether files generated from a prior run are present.

Many bugs surface only on a clean build. Do not wipe your entire original project just to craft a reproduction: work inside the isolated directory and delete only generated outputs in that test directory when comparing runs.

### Step 5 — Include Both a Failing and Passing Test

A strong MRE typically comes with:

- **Command A:** reproduces the recorded failure.
- **Command B:** adjusts exactly one suspected condition and re-runs.
- **Observation:** whether the error appears/disappears and what data reveals the cause.

If you have not found a passing case yet, you can still share the failing MRE with clear reproduction conditions. Mark the cause only as a *hypothesis*, never claim it is proven.

## 5. Collecting Relevant Environment Information

Apache Ant runs on a JVM, so build logs do not always reveal the full environment. Before sending a report, collect at minimum:

| Category | Examples to record | Why it helps |
|---|---|---|
| Ant | `ant -version` | Syntax and implementation differences across Ant versions. |
| Java | `java -version` and the actual JDK running Ant | `<javac>` task, class loading, module system, and JDK compatibility. |
| Directories | Working directory, `basedir`, buildfile path | Diagnosing file path errors. |
| Ant options | `-f`, `-D`, `-lib`, target names | Identifying the exact configuration executed. |
| System | OS, shell type, CI/IDE runner | Diagnosing slashes, case sensitivity, permissions, quoting. |
| Dependencies | Required JAR names and versions | Diagnosing `ClassNotFoundException` and `NoClassDefFoundError`. |
| Inputs | Filenames, small fixture contents, existence/permissions | Proving the error-triggering condition. |

Built-in commands:

```bash
ant -version
java -version
ant -diagnostics
```

`ant -diagnostics` prints Ant, JVM, and partial configuration/environment diagnostics. This data is useful for runtime or classpath bugs, yet **should never be shared verbatim before scrubbing sensitive details**. Output may contain internal paths, properties, proxy configs, or other environment specifics.

`java -version` returns the Java binary found by the current shell. When `JAVA_HOME`, Ant scripts, or CI configure a different Java installation, cross-check the Java section in `ant -diagnostics` or startup logs to confirm which JVM actually runs Ant.

There is no need to dump every environment variable if the bug is unrelated. Keep only meaningful ones such as `JAVA_HOME`, `ANT_HOME`, `ANT_OPTS`, `CLASSPATH`, or specific variables referenced by targets; redact secrets and identifying info before sharing.

## 6. Recording Logs at Ant's Detail Levels

Ant supports increasing output verbosity:

```bash
ant -f ant-repro/build.xml reproduce
ant -f ant-repro/build.xml -verbose reproduce
ant -f ant-repro/build.xml -debug reproduce
```

- **Default** mode usually shows targets, tasks, and primary error messages.
- `-verbose` or `-v` adds useful details about paths, filesets, and task behavior.
- `-debug` or `-d` emits internal details, including property and task configuration steps. Files can grow very large.
- `-quiet` or `-q` trims output, fitting daily runs yet rarely the first choice for diagnosing an unfamiliar bug.

Prefer the shortest log that still preserves evidence of the error. Start with the default log, switch to `-verbose` if details are missing, and use `-debug` only when lower-level details must be observed.

### 6.1. Redirecting the Primary Logger Stream to a File

```bash
ant -f ant-repro/build.xml \
    -verbose \
    -logfile ant-repro/ant-verbose.log \
    reproduce
```

`-logfile` (short form `-l`) directs Ant's primary log to the specified file. With the default logger configuration, this suits capturing messages and errors for a build run.

Do not assume `-logfile` captures **everything** from child processes, extra listeners, or libraries writing directly to stdout/stderr. When you need all output visible to the shell, use shell redirection.

### 6.2. Capturing stdout, stderr, and Exit Code on Linux/macOS

From the directory containing `ant-repro/`:

```bash
mkdir -p ant-repro/evidence
ant -version > ant-repro/evidence/ant-version.txt 2>&1
java -version > ant-repro/evidence/java-version.txt 2>&1
ant -diagnostics > ant-repro/evidence/ant-diagnostics.txt 2>&1

ant -f ant-repro/build.xml -verbose reproduce \
    > ant-repro/evidence/reproduce-verbose.txt 2>&1
printf 'Ant exit code: %s\n' "$?"
```

`2>&1` merges stderr into the stdout stream so process error messages are preserved. `$?` must be read **immediately after** the Ant command under test; inserting another command in between changes its value.

In the missing-file `<copy>` example, the expected exit code is non-zero. On success, Ant normally returns `0`. Exit codes are valuable evidence in CI, where looking solely at the end of a log can mislead.

### 6.3. Capturing Equivalent Data in Windows PowerShell

```powershell
New-Item -ItemType Directory -Force -Path ant-repro/evidence | Out-Null
ant -version > ant-repro/evidence/ant-version.txt 2>&1
java -version > ant-repro/evidence/java-version.txt 2>&1
ant -diagnostics > ant-repro/evidence/ant-diagnostics.txt 2>&1

ant -f ant-repro/build.xml -verbose reproduce > ant-repro/evidence/reproduce-verbose.txt 2>&1
$antExitCode = $LASTEXITCODE
Write-Output "Ant exit code: $antExitCode"
```

`$LASTEXITCODE` holds the exit code of the last native application executed, so assign it right after the Ant command. In PowerShell, `$?` represents PowerShell's boolean success status of the last command rather than Ant's raw numeric exit code.

When using Command Prompt (`cmd.exe`), you can run similar commands with `> file 2>&1` and inspect `%ERRORLEVEL%` right after the Ant command.

### 6.4. When Structured Event Reports Are Needed

Some automated pipelines inspect targets and tasks in structured form rather than plain text:

```bash
ant -f ant-repro/build.xml \
    -listener org.apache.tools.ant.XmlLogger \
    -DXmlLogger.file=ant-repro/evidence/ant-events.xml \
    reproduce
```

`XmlLogger` writes an XML file from Ant events when the build finishes, while the primary logger continues showing normal text. This is **supplementary data**; XML does not replace error logs and reproduction commands. Before running, ensure the `evidence/` directory already exists.

Both `-logfile` and XML files may be overwritten in new runs; name them purposefully or back them up with timestamps/attempt IDs when comparing multiple runs.

## 7. Reading Diagnostic Data to Narrow Down the Cause

There is no need to read thousands of `-debug` lines top to bottom. Search in this order:

1. **First error:** the first meaningful error line, not just `BUILD FAILED` at the end.
2. **Location:** `build.xml` path, XML line number, target, and task; cross-check against the current file.
3. **Actual inputs:** what values properties resolved to, which directory the task searched, what entries are on the classpath.
4. **Error source:** Ant itself, a custom task/plugin, the JVM, a child tool, or the operating system.
5. **Impact:** which output files were or were not created; whether downstream targets ran.

Common diagnostic indicators:

| Symptom | Data to find | Hypothesis direction |
|---|---|---|
| `Could not find file ... to copy` | Resolved source path, `basedir`, file existence | Wrong relative path, missing fixture, or wrong property. |
| `Problem: failed to create task or type ...` | Task name, `taskdef`, Ant classpath, JARs | Task not loaded or incompatible library. |
| `ClassNotFoundException` | Class name, JARs present, class-loading mechanism | Missing JAR or wrong classpath used. |
| `NoClassDefFoundError` | Indirect dependency, JAR version, classloader | Class may exist somewhere yet runtime dependency is missing. |
| `<javac>` fails | First compiler message, JDK, `srcdir`, `classpath` | Source code bug, JDK, or compile config. |
| `<exec>` reports non-zero exit code | Child command, arguments, child process output | Failure may lie in the external program, not Ant. |
| Fails only on Windows/Linux | Slash style, letter casing, encoding, permissions, quoting | Filesystem or shell differences. |
| Fails only after a prior build | Generated files, caches, timestamps, target order | Output state or incremental build behavior. |

The table above gives **investigation directions**, not final conclusions. For instance, `ClassNotFoundException` can result from a wrong class name, missing classpath, corrupted JAR, or classloader mechanics; verify against actual evidence.

### Distinguishing Primary Errors from Secondary Errors

A target may invoke an external tool via `<exec>` and then report `BUILD FAILED`. In that case, the real cause may be the error printed by the child tool on stderr. Likewise, a `target` depending on multiple targets may be reported as failing simply because the first prerequisite stopped.

If you use `-keep-going` (or `-k`), Ant can continue running targets independent of the failed part and collect additional failures. This **alters the execution path compared to a default run**, so use it only for further exploration and explicitly note that `-k` was enabled; never substitute its output for the baseline reproduction log.

## 8. Designing Conclusive Control Tests

Avoid changing JDK, paths, properties, and input files simultaneously and claiming you found the cause. Build a small test matrix where each row changes only one factor:

| Test | Changed condition | What to verify |
|---|---|---|
| A — baseline | No `fixtures/input.txt` | Does the `<copy>` error appear exactly as described? |
| B — add fixture | Only create `fixtures/input.txt` | Does the error vanish? Does the output file have expected content? |
| C — override property | Only add `-Dsource.file=fixtures/alternate.txt` | Does Ant access the updated path? |
| D — change working directory | Keep `-f ant-repro/build.xml` yet vary working directory intentionally | Is `basedir` configuration stable enough? |
| E — change Ant/JDK | Keep files and inputs identical | Are there signs of tool compatibility issues? |

In test D, the relative `-f ant-repro/build.xml` flag must be adjusted or replaced with an absolute path so it still points to the same buildfile. Otherwise you accidentally change **two conditions**: the working directory and which buildfile Ant locates.

If you only need to isolate a path issue, there is no need to run all the way through test E. Expand the matrix only when prior evidence is insufficient.

A change that makes an error vanish is not necessarily a valid fix. For example, disabling `failonerror` on a task can make the build report success even when the required file was never copied. Control tests must verify **expected outputs**, not just the `BUILD SUCCESSFUL` string.

## 9. Packaging Data for Others to Reproduce

A useful diagnostic bundle should be small and self-contained. Example:

```text
ant-repro/
├── build.xml
├── fixtures/                  # contains only minimal mock data needed
│   └── input.txt
├── evidence/
│   ├── ant-version.txt
│   ├── java-version.txt
│   ├── ant-diagnostics.txt    # reviewed and scrubbed of sensitive info
│   ├── reproduce-verbose.txt
│   └── ant-events.xml        # if XmlLogger was used
└── README-repro.md
```

You do not need to include every single item in the diagram. For errors needing only `build.xml` and an empty input, send just what the recipient needs to reproduce it themselves. If a missing file is the trigger, give instructions to *omit the file* for the failing run and *create the fixture* for the control run.

Suggested content for `README-repro.md`:

```markdown
# Reproduce: Ant copy fails when source file is missing

## Environment
- Ant: <version from ant -version>
- Java used by Ant: <version>
- OS / shell: <system and shell>
- Working directory: <path or relative layout>

## Steps to reproduce
1. Keep fixtures/input.txt absent.
2. Run: ant -f ant-repro/build.xml reproduce

## Expected
The build copies the configured source file when that file exists.

## Actual
BUILD FAILED at <copy>; see evidence/reproduce-verbose.txt.
Exit code: <value recorded immediately after Ant>

## Control case
Create fixtures/input.txt and run the same command.
The file is copied to output/input.txt.

## Notes
No network connection or external Ant task is required.
```

Also include **verbatim** log excerpts, `build.xml` line numbers, and non-default properties if they govern reproduction. For real bugs, `Expected` should describe the exact technical or business behavior expected rather than merely saying "build should pass".

### Redacting Sensitive Information While Preserving Investigability

Before sharing logs—especially `-debug` logs and `ant -diagnostics`:

- Redact tokens, passwords, access keys, URLs containing credentials, and secret `-D...` or environment variable values.
- Replace customer data, hostnames/usernames, and unnecessary internal paths with consistent placeholder names.
- If the issue involves paths with spaces, Unicode characters, or unusual length, **preserve those properties** in the anonymized path.
- Inspect attached files, XML, child task logs, and proxy settings as well.
- Use dummy fixtures instead of real data if the error still reproduces.

Partial redaction can break reproduction; in that event, craft synthetic data matching the required structure, encoding, length, or character patterns and re-verify the failure trigger.

## 10. Mistakes That Make Reproductions Unhelpful

**Sending only the trailing `BUILD FAILED` line.** The recipient cannot tell which target ran, which task failed, or what input values were used. Include the invocation command and log lines leading up to the first cause.

**Running `-debug` without recording the command.** Huge logs do not make up for missing `-D` flags, target names, working directory, or JDK version.

**Accidentally deleting preconditions.** While shrinking, dropping `taskdef` or `path` turns the original bug into a "task does not exist" error. That is a new bug; restore the needed element.

**Copying the whole repository along with real data.** This is hard to run, obscures required inputs, and risks leaking secrets. Build an isolated directory with tiny fixtures.

**Changing multiple factors at once.** If you upgrade the JDK, change `basedir`, and alter properties together, a passing result does not prove which factor caused the issue.

**Checking only the exit code without checking the output.** A task might be configured not to fail on error. Always verify target outputs, e.g., that `output/input.txt` actually holds the expected data.

**Overlooking environment differences.** A build passing locally yet failing in CI can stem from filename case sensitivity, write permissions, missing external tools, or differing JDKs.

**Failing to preserve baseline evidence.** Editing the buildfile and re-running repeatedly overwrites old logs. Save the baseline log before experimenting.

## 11. Practical Investigation Workflow

You can follow this cycle whenever an Ant build failure report arrives:

```text
Build failure report
     |
     v
Record command + environment + expected/actual
     |
     v
Re-run and save baseline log
     |
     v
Identify first failing target/task
     |
     v
Trim build.xml + needed fixtures
     |
     v
Original error still reproduces? -- No --> Restore just-removed precondition
     | Yes                               |
     v                                   |
Change one condition    <----------------+
     |
     v
Compare fail / pass, exit code, and output
     |
     v
Send MRE + command + scrubbed logs
```

For the section 3 example, the outcome of this cycle is a `build.xml` with one target and one `<copy>` task, a clear Ant command, a missing-file error log, and a fixture-adding test that succeeds. That data alone suffices to establish the failing input condition in that case.

Conversely, when bugs involve classpaths, custom tasks, or multi-target interactions, the MRE must retain those exact dependencies. The goal of trimming is enabling others to **repeat the same issue and observe the same evidence**, not achieving the fewest possible lines of XML.

## 12. Further Reading

- [Apache Ant Manual — Running Apache Ant](https://ant.apache.org/manual/running.html): `-f`, `-D`, `-verbose`, `-debug`, `-logfile`, `-diagnostics`, and output levels.
- [Apache Ant Manual — Writing a Simple Buildfile](https://ant.apache.org/manual/using.html): projects, targets, dependencies, and using properties.
- [Apache Ant Manual — Copy Task](https://ant.apache.org/manual/Tasks/copy.html): file sources, copy destinations, and behavior when files are missing.
- [Apache Ant Manual — Loggers and Listeners](https://ant.apache.org/manual/listeners.html): extending logging and event collection.

When handling Ant errors, a strong diagnostic bundle usually needs just three things: **an isolated reproduction, an exact invocation command, and evidence showing how the error changes when one condition changes**. That shifts troubleshooting from guessing causes to verifying with repeatable results.
