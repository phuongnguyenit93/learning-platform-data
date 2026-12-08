# Passing Arguments with arg and Avoiding Command String Splitting Errors in Apache Ant

When an Ant build file needs to run an external program, the `exec` task lets you specify the program to launch and pass arguments to it. How arguments are passed determines how many parameters the program receives, what each parameter contains, and how paths with spaces are handled.

A common mistake is concatenating the entire command into one string and putting it into `arg line`. When the string contains spaces, quotes, special characters, or long paths, Ant may split it into arguments different from what was intended. A more reliable approach is declaring `executable` separately and passing each argument with its own `arg` element.

This lesson focuses on the `exec` task, the forms of `arg`, handling whitespace and special characters, passing path lists, controlling exit codes, and cases where a shell needs to be invoked intentionally.

## 1. External Programs and Command-Line Arguments

A process is typically launched with two parts:

- **Executable**: the program or executable file to run.
- **Arguments**: the arguments passed to that program.

Example command:

~~~bash
java -jar "tools/report generator.jar" --output "build/reports/final report.html"
~~~

This can be broken down into parts:

| Position | Value |
|---|---|
| Executable | java |
| Argument 1 | -jar |
| Argument 2 | tools/report generator.jar |
| Argument 3 | --output |
| Argument 4 | build/reports/final report.html |

Double quotes in the shell example tell the shell to group the part with spaces into a single argument. When configuring directly in Ant, you do not need to add quotes yourself to keep a value with spaces as one argument. The `arg` element defines the argument boundaries.

Equivalent example in Ant:

~~~xml
<exec executable="java" failonerror="true">
    <arg value="-jar"/>
    <arg value="tools/report generator.jar"/>
    <arg value="--output"/>
    <arg value="build/reports/final report.html"/>
</exec>
~~~

Here, each `arg` element creates a separate argument. Arguments containing spaces are still passed as a single value.

## 2. The exec Task in Apache Ant

The `exec` task runs a program outside Ant. You specify the program with the `executable` attribute, then declare the arguments using nested `arg` elements.

Basic structure:

~~~xml
<exec executable="program-name"
      dir="working-directory"
      failonerror="true">
    <arg value="first-argument"/>
    <arg value="second-argument"/>
</exec>
~~~

Commonly used attributes:

| Attribute | Meaning |
|---|---|
| executable | Name or path of the program to run. |
| dir | Working directory of the child process. |
| failonerror | If `true`, the build fails when the program returns a non-zero exit code. |
| failifexecutionfails | Controls whether Ant fails if it cannot launch the program. |
| timeout | Execution time limit, in milliseconds. |
| output | File receiving standard output. |
| error | File receiving standard error. |
| outputproperty | Property receiving standard output. |
| errorproperty | Property receiving standard error. |
| resultproperty | Property receiving the program's exit code. |
| newenvironment | Controls whether to use a new process environment or inherit the current environment. |
| spawn | Runs the process detached from the Ant process, without waiting for the result in the normal flow. |

Example:

~~~xml
<exec executable="git"
      dir="."
      failonerror="true">
    <arg value="status"/>
    <arg value="--short"/>
</exec>
~~~

Ant runs Git in the project's working directory and passes the two arguments `status` and `--short`.

### 2.1. executable Is Not a Complete Command String

The `executable` attribute should contain only the program's name or path. Do not append arguments to the same attribute.

Do not write:

~~~xml
<exec executable="git status --short"/>
~~~

Ant will look for a program whose name matches that entire value, rather than treating `git` as the executable and the rest as arguments.

Write instead:

~~~xml
<exec executable="git" failonerror="true">
    <arg value="status"/>
    <arg value="--short"/>
</exec>
~~~

This separation also makes changing individual parameters easier.

### 2.2. Executable Paths with Spaces

If the program path contains spaces, put the entire path in the `executable` attribute:

~~~xml
<property name="tool.exe"
          location="tools/Build Utilities/formatter.exe"/>

<exec executable="${tool.exe}" failonerror="true">
    <arg value="--version"/>
</exec>
~~~

Do not wrap the `executable` value in double quotes yourself. Ant takes the path as an attribute value and handles process startup.

When possible, use a property with `location` to construct the full path. This reduces dependence on the current directory and avoids errors when the build is invoked from another location.

### 2.3. Working Directory with dir

The `dir` attribute specifies the child process's working directory. It affects how the external program interprets relative paths it receives.

Example:

~~~xml
<exec executable="git"
      dir="module-a"
      failonerror="true">
    <arg value="status"/>
</exec>
~~~

Git runs in the `module-a` directory. Changing the child process's working directory does not change `basedir` for the entire Ant project.

If an input path needs to point to the exact file regardless of `dir`, create a full-path property using `location` and pass that property via `arg value`.

## 3. Using arg value to Pass a Single Argument

`value` is the preferred way to pass each individual argument. Each `arg value` element represents one argument, even when the value contains spaces.

Example:

~~~xml
<exec executable="report-tool" failonerror="true">
    <arg value="generate"/>
    <arg value="--title"/>
    <arg value="Monthly Sales Report"/>
    <arg value="--format"/>
    <arg value="html"/>
</exec>
~~~

The program receives five arguments:

1. `generate`
2. `--title`
3. `Monthly Sales Report`
4. `--format`
5. `html`

The value `Monthly Sales Report` is a single argument because it resides inside a single `arg value` element.

### 3.1. No Need to Add Double Quotes Around value

Correct example:

~~~xml
<arg value="Monthly Sales Report"/>
~~~

Do not write:

~~~xml
<arg value="&quot;Monthly Sales Report&quot;"/>
~~~

In the second example, the quotes are encoded into the argument's content. The program may receive the quotes as literal characters rather than just the text inside them.

When using `arg value`, argument boundaries are already defined by the XML structure. There is no need to add quotes as you would when typing a command in a shell.

### 3.2. Passing Paths with Spaces

Suppose the project has the following structure:

~~~text
project/
├── build.xml
├── input files/
│   └── sales data.csv
└── build/
    └── monthly reports/
~~~

Declare the paths:

~~~xml
<property name="input.file"
          location="input files/sales data.csv"/>
<property name="output.file"
          location="build/monthly reports/sales summary.html"/>
~~~

Pass them to the program:

~~~xml
<exec executable="report-tool" failonerror="true">
    <arg value="--input"/>
    <arg value="${input.file}"/>
    <arg value="--output"/>
    <arg value="${output.file}"/>
</exec>
~~~

Each path is an independent argument, even if it contains multiple spaces. Ant does not require you to manually append double quotes to the value.

### 3.3. Passing an Empty Argument

Some programs distinguish between no argument and an argument with an empty value. If the program needs to receive an empty string, you can declare:

~~~xml
<arg value=""/>
~~~

This is different from omitting the `arg` element altogether. Only pass an empty argument when the program's command-line interface requires it.

## 4. Using arg line and Why It Splits Incorrectly Easily

`line` takes a command-line-like string and parses that string into multiple arguments. This can be useful for legacy configurations, but easily causes confusion when the string has spaces, quotes, or special characters.

Example:

~~~xml
<exec executable="report-tool" failonerror="true">
    <arg line="generate --format html --title &quot;Monthly Sales Report&quot;"/>
</exec>
~~~

Ant parses the `line` string into multiple arguments according to command-line splitting rules. Double quotes inside the string can be used to group words into one argument. However, when commands get complex, nesting XML quotes, command-line quotes, and shell syntax makes configuration hard to read and error-prone.

Rewrite it as:

~~~xml
<exec executable="report-tool" failonerror="true">
    <arg value="generate"/>
    <arg value="--format"/>
    <arg value="html"/>
    <arg value="--title"/>
    <arg value="Monthly Sales Report"/>
</exec>
~~~

This style expresses each argument's boundary directly in XML.

### 4.1. Why Does line Easily Produce Errors?

Suppose you write:

~~~xml
<arg line="--message Build completed successfully"/>
~~~

This string is parsed into multiple arguments:

- `--message`
- `Build`
- `completed`
- `successfully`

If the program expects a single value after `--message`, it may report an error or only read the first word.

Written with `value`:

~~~xml
<arg value="--message"/>
<arg value="Build completed successfully"/>
~~~

Now the program receives the exact single value for the `message` option.

### 4.2. When Is line Still Needed?

You may encounter legacy build files using `line`, or need compatibility with an existing command-line configuration. When keeping `line`, remember:

- The string is parsed into multiple arguments.
- Quotes used to group words belong to Ant's parsing rules.
- Outer XML quotes only delimit the attribute.
- Shell syntax is not automatically applied to `line`.
- Do not concatenate user data into a `line` string and expect splitting to always be right.

For new build files, prefer multiple separate `arg value` elements. Only use `line` when there is a clear compatibility reason and the string is controlled.

## 5. Other Forms of arg: file, path, and pathref

Besides `value` and `line`, Ant provides ways to pass data tailored to files and paths.

### 5.1. arg file

Use `file` when the argument is a file path:

~~~xml
<exec executable="file-inspector" failonerror="true">
    <arg value="--input"/>
    <arg file="${input.file}"/>
</exec>
~~~

This clearly expresses that the next argument is a file. You can use `value` if you want to pass an exact path string. Choose one consistent style in the build file so readers recognize it easily.

### 5.2. arg path

`path` passes a path as a single argument, with elements separated by the current operating system's path separator character.

Example:

~~~xml
<path id="tool.classpath">
    <pathelement location="lib/core.jar"/>
    <pathelement location="lib/reporting.jar"/>
    <pathelement location="build/classes"/>
</path>

<exec executable="java" failonerror="true">
    <arg value="-cp"/>
    <arg pathref="tool.classpath"/>
    <arg value="com.example.ReportMain"/>
</exec>
~~~

If using `path` directly, you can write:

~~~xml
<arg path="lib/core.jar;lib/reporting.jar"/>
~~~

However, path separators differ across operating systems. A path reference lets Ant handle joining the paths appropriately.

### 5.3. arg pathref

`pathref` references a `path` already declared with an `id`:

~~~xml
<path id="runtime.path">
    <pathelement location="build/classes"/>
    <fileset dir="lib">
        <include name="*.jar"/>
    </fileset>
</path>

<exec executable="java" failonerror="true">
    <arg value="-classpath"/>
    <arg pathref="runtime.path"/>
    <arg value="com.example.Main"/>
</exec>
~~~

This is useful when the same classpath is used across multiple tasks or targets. When libraries change, you update the `path` once instead of editing every command string.

### 5.4. A Path Is One Argument, Not Multiple Arguments

When using:

~~~xml
<arg pathref="runtime.path"/>
~~~

Ant produces a single joined path value and passes it as one argument. If the program requires each library as a separate argument, create corresponding individual `arg value` elements instead of using a single `path`.

Read the program's command-line interface to determine whether it expects one classpath argument or a list of separate arguments.

## 6. Example Calling a Tool with Complex Options and Paths

Suppose a packaging tool takes the parameters:

~~~text
packager build
    --source <source-directory>
    --destination <archive-file>
    --label <release-label>
    --verbose
~~~

Ant build file:

~~~xml
<project name="external-tool-demo" default="package" basedir=".">

    <property name="tool.executable"
              location="tools/Packager/bin/packager.exe"/>
    <property name="source.dir"
              location="build/distribution files"/>
    <property name="archive.file"
              location="dist/release candidate/application.zip"/>
    <property name="release.label"
              value="Release Candidate 2"/>

    <target name="package">
        <exec executable="${tool.executable}"
              dir="."
              failonerror="true"
              timeout="120000">
            <arg value="build"/>
            <arg value="--source"/>
            <arg value="${source.dir}"/>
            <arg value="--destination"/>
            <arg value="${archive.file}"/>
            <arg value="--label"/>
            <arg value="${release.label}"/>
            <arg value="--verbose"/>
        </exec>
    </target>

</project>
~~~

Values with spaces are still passed properly because each value is inside one `arg value`. `timeout` limits execution time to 120,000 milliseconds. If the program runs too long, Ant handles it according to the task's timeout configuration.

To check paths before running the tool, you can use the `available` task:

~~~xml
<target name="package" depends="check-input">
    <exec executable="${tool.executable}" failonerror="true">
        <arg value="build"/>
        <arg value="--source"/>
        <arg value="${source.dir}"/>
        <arg value="--destination"/>
        <arg value="${archive.file}"/>
    </exec>
</target>

<target name="check-input">
    <available file="${source.dir}"
               type="dir"
               property="source.exists"/>
    <fail unless="source.exists"
          message="Source directory does not exist: ${source.dir}"/>
</target>
~~~

This example illustrates validating the source directory before running an external program. In a real build, ensure the target that creates the source directory is declared in dependencies if that directory is the output of a previous step.

## 7. Distinguishing exec from java

Ant has the `java` task specifically for running a Java class or Java module. The `exec` task is used to run external programs in general, including the Java executable if you intentionally invoke the `java` command.

Example using the `java` task:

~~~xml
<java classname="com.example.Main"
      fork="true"
      failonerror="true">
    <classpath>
        <pathelement location="build/classes"/>
    </classpath>
    <arg value="--config"/>
    <arg value="config/application settings.xml"/>
</java>
~~~

Example using `exec` to invoke the Java launcher:

~~~xml
<exec executable="java" failonerror="true">
    <arg value="-cp"/>
    <arg pathref="runtime.path"/>
    <arg value="com.example.Main"/>
    <arg value="--config"/>
    <arg value="config/application settings.xml"/>
</exec>
~~~

If the goal is to run a Java class, the `java` task is usually more convenient because Ant natively understands class names, modules, and classpaths. Use `exec` when you need to invoke a specific executable or closely simulate how an external tool is run.

Whichever task is used, the principle for passing arguments remains the same: each `arg value` is a separate argument, and values with spaces do not need extra quotes added manually.

## 8. Ant Does Not Automatically Run Commands Through a Shell

An important point: the `exec` task normally launches the executable directly. Ant does not by default send the entire string through a shell for the shell to interpret operators such as pipes, redirects, or wildcards.

Example:

~~~xml
<exec executable="echo">
    <arg value="hello &amp;&amp; goodbye"/>
</exec>
~~~

The argument is passed to the `echo` program. The `&&` characters do not automatically mean running two chained commands through a shell.

Similarly, the following characters are not automatically processed by a shell when passed directly to an executable:

- `|`
- `>`
- `&`
- `*`
- `$()`
- `;`

The exact result depends on the invoked program. Some programs may interpret these characters using their own syntax, but that is the program's behavior, not the operating system shell's.

### 8.1. If Pipes or Redirects Are Needed, Invoke the Shell Explicitly

If a shell is genuinely needed, specify the shell as `executable` and pass shell syntax to it.

Example on Unix systems:

~~~xml
<exec executable="sh" failonerror="true">
    <arg value="-c"/>
    <arg value="printf '%s\n' 'build started' | tee build.log"/>
</exec>
~~~

Here `sh` is the executable. The first argument is `-c`, and the second argument is the entire command string that the shell will parse.

On Windows, you can invoke `cmd.exe` with `/c`, though cmd's quoting and escaping rules differ from Unix shells:

~~~xml
<exec executable="cmd.exe" failonerror="true">
    <arg value="/d"/>
    <arg value="/c"/>
    <arg value="echo Build started"/>
</exec>
~~~

`/d` disables running cmd's AutoRun commands, while `/c` tells cmd to execute the command string and exit. For complex Windows pipelines, put commands in a separate `.cmd` or `.bat` file and call that file from Ant instead of building a multi-level nested quote string.

### 8.2. Do Not Concatenate Untrusted Data into a Shell Command

When calling `sh -c` or `cmd /c`, the shell parses the command string. If arbitrary external data is inserted into this string, special characters can become command syntax.

For example, a filename containing a semicolon or `&` can change how the shell interprets the string if concatenated directly into the command.

When you only need to pass data to a program, invoke the executable directly and use individual `arg value` elements. Only use a shell when shell features are truly required and the data placed into the shell string is controlled or properly escaped according to that shell's rules.

## 9. Special Characters in XML and in Arguments

There are two syntax layers to distinguish:

1. XML syntax used to read the build file.
2. How the target program interprets the argument after Ant passes it.

Certain characters must be escaped in XML:

| Character to Pass | How to Write in an XML Attribute |
|---|---|
| & | `&amp;` |
| < | `&lt;` |
| > | `&gt;` |
| " inside a "-delimited value | `&quot;` |
| ' | `&apos;` (when needed) |

Example:

~~~xml
<exec executable="search-tool" failonerror="true">
    <arg value="--query"/>
    <arg value="sales &amp; inventory"/>
    <arg value="--expression"/>
    <arg value="amount &gt; 100"/>
</exec>
~~~

After XML is parsed, the program receives content containing `&` and `>` as normal characters within the argument.

XML escaping is not the same as shell escaping. `&amp;` keeps the XML valid; it does not turn `&` into a shell operator or special character.

### 9.1. Are Quotes Data or Syntax?

When writing:

~~~xml
<arg value="A report for finance"/>
~~~

The double quotes at both ends are merely XML attribute delimiters, not part of the argument.

If the program actually needs to receive double quotes as data characters, you can write:

~~~xml
<arg value="&quot;A report for finance&quot;"/>
~~~

Then the argument value includes both double quotes. Only do this if the program's interface requires quotes as part of the data.

## 10. Controlling Program Exit Codes

An external program normally returns an exit code. By common convention, code `0` indicates success and a non-zero code indicates an error state or special result. However, the exact meaning depends on the program.

### 10.1. Using failonerror to Fail the Build

If every non-zero exit code is treated as an error, set:

~~~xml
<exec executable="validator"
      failonerror="true">
    <arg value="--check"/>
    <arg value="build/classes"/>
</exec>
~~~

When the program returns a non-zero code, Ant reports an error and the build does not continue the target along the normal flow.

This is the right choice for compilers, formatters, or packaging tools whose execution failure must fail the build.

### 10.2. Capturing the Exit Code with resultproperty

There are cases where a non-zero exit code is a meaningful result rather than a fatal error. In that case, set `failonerror="false"` and capture the exit code with `resultproperty`:

~~~xml
<exec executable="validator"
      failonerror="false"
      resultproperty="validator.exit.code">
    <arg value="--check"/>
    <arg value="build/classes"/>
</exec>
~~~

Then check the exit code:

~~~xml
<target name="verify-validator">
    <exec executable="validator"
          failonerror="false"
          resultproperty="validator.exit.code">
        <arg value="--check"/>
        <arg value="build/classes"/>
    </exec>

    <condition property="validator.passed">
        <equals arg1="${validator.exit.code}" arg2="0"/>
    </condition>

    <fail unless="validator.passed"
          message="Validator reported a problem. Exit code: ${validator.exit.code}"/>
</target>
~~~

In this example, Ant itself decides whether the build fails based on the property created from the exit code.

Note that standard Ant properties are set only once within a project. If a target can be run multiple times with different results in the same build run, do not rely on overwriting the same `resultproperty`.

### 10.3. Distinguishing Launch Failure from Program-Returned Error

There are two different situations:

- **Unable to launch the executable**: for example, wrong path, missing file, or operating system refuses to start it.
- **Executable ran but returned a non-zero code**: the program executed and actively returned an error state or special result.

`failifexecutionfails` controls behavior when Ant cannot launch the process. `failonerror` controls the reaction to a non-zero exit code.

Explicit configuration example:

~~~xml
<exec executable="${tool.executable}"
      failifexecutionfails="true"
      failonerror="true">
    <arg value="--version"/>
</exec>
~~~

If the tool is mandatory, let a launch failure fail the build. If the tool is optional, you can choose another policy and check whether the executable exists before calling it.

## 11. Collecting Standard Output and Standard Error

When running an external tool, you may want to save what the program prints for diagnostics or use in subsequent steps.

### 11.1. Writing Output to Files

~~~xml
<exec executable="compiler"
      failonerror="true"
      output="build/logs/compiler.out"
      error="build/logs/compiler.err">
    <arg value="--compile"/>
    <arg value="src"/>
</exec>
~~~

`output` receives standard output, and `error` receives standard error. Create the log directory before running:

~~~xml
<mkdir dir="build/logs"/>
~~~

### 11.2. Storing Output in Properties

You can use `outputproperty` and `errorproperty`:

~~~xml
<exec executable="version-tool"
      failonerror="true"
      outputproperty="tool.version.text"
      errorproperty="tool.version.error">
    <arg value="--version"/>
</exec>

<echo message="Tool information: ${tool.version.text}"/>
~~~

This is useful when output is short and needed later in the build. For large outputs, write to a file to avoid putting long content into properties and logs.

Standard output and standard error are two separate streams. Some programs write progress messages to stderr even when the operation succeeds, so do not assume that stderr always means the program failed.

## 12. Environment Variables and Working Directory

A child process inherits Ant's environment under the default configuration. You can add or override environment variables using `env` elements.

Example:

~~~xml
<exec executable="node"
      dir="."
      failonerror="true">
    <env key="NODE_ENV" value="production"/>
    <env key="BUILD_LABEL" value="release candidate"/>
    <arg value="scripts/build.js"/>
    <arg value="--output"/>
    <arg value="build/web assets"/>
</exec>
~~~

In the example, Node runs in the project directory, receives two environment variables, and gets the arguments passed separately.

The `newenvironment` attribute affects inheritance of the current environment. If `newenvironment="true"` is set, the process uses a newly declared environment instead of inheriting Ant's entire environment by default. When using this mode, declare all environment variables the tool needs, such as `PATH` if the program depends on other executables.

Do not set `newenvironment="true"` if you only want to add one or two variables. Keeping default inheritance and adding `env` elements is usually simpler.

## 13. Handling Timeouts and Background Processes

### 13.1. Limiting Execution Time

You can set `timeout` to prevent the build from hanging indefinitely:

~~~xml
<exec executable="integration-test-runner"
      timeout="300000"
      failonerror="true">
    <arg value="--suite"/>
    <arg value="smoke"/>
</exec>
~~~

The value `300000` is 300,000 milliseconds, equivalent to 5 minutes.

Choose `timeout` based on the tool's normal execution time and the CI environment. Too short a timeout can cause false build failures; too long a timeout delays detecting a hung process.

### 13.2. spawn Runs a Process Detached from Ant

The `spawn="true"` attribute tells Ant to launch the process in a way that does not wait for the process to finish normally. This fits certain background programs that need to keep running after Ant moves on to the next step.

Example:

~~~xml
<exec executable="local-server"
      spawn="true">
    <arg value="--port"/>
    <arg value="8080"/>
</exec>
~~~

When using `spawn`, Ant cannot monitor completion results in the normal way. Do not use `spawn` for compilers, test runners, or packaging tools where the next target needs to know for sure that the process has completed.

If you need to launch a server for integration tests, there must be a way to wait for the server to become ready and stop the server after tests finish. Simply setting `spawn` and immediately running tests can fail because the server has not finished starting up.

## 14. Common Argument-Splitting Pitfalls

### 14.1. A Single Value Gets Split into Multiple Arguments

Cause: using `line` with a string containing spaces without grouping words according to proper syntax.

Fix: use one `arg value` per argument to pass.

### 14.2. Paths Containing Spaces Are Misinterpreted

Cause: embedding the path in a command-line string and letting the parser split on spaces.

Fix:

~~~xml
<arg value="${output.file}"/>
~~~

Do not manually append double quotes to the value.

### 14.3. Putting Arguments into executable

Cause: writing `executable` as `tool --option value`.

Fix: put only the program name in `executable`, then declare each argument with `arg`.

### 14.4. Confusing XML Syntax with Shell Syntax

Cause: assuming `&amp;`, quotes, or `>` in XML have the same meaning as in a shell.

Fix: escape XML to keep the build file valid; only invoke a shell when you genuinely need the shell to interpret operators.

### 14.5. Using Wildcards Expecting the Shell to Expand Them

When invoking an executable directly, a string like `*.jar` is usually passed verbatim to the program. The shell does not automatically expand wildcards if Ant does not invoke a shell.

If you want to pass a specific list of files, use `fileset` or `path` so Ant resolves the list, then build arguments in the format expected by the target tool.

### 14.6. Command Works Locally but Fails in CI

Possible causes:

- `executable` is not on CI's `PATH`.
- Relative paths are resolved from a different working directory.
- File or directory names contain spaces.
- The tool depends on an unset environment variable.
- Path separators differ between Windows and Unix.
- Tool version in CI differs from the developer's machine.

Use `location` properties for important paths, set `dir` explicitly, and verify the executable in the CI environment.

### 14.7. Misinterpreting Exit Codes

Some programs use non-zero exit codes for results like "no changes" or "not found". If `failonerror="true"`, Ant will treat that as a build error.

Read the program's documentation to understand exit codes. If a non-zero code is a valid status, use `resultproperty` and inspect each case explicitly.

## 15. Practical Build File Pattern

The following example combines `executable`, arguments with spaces, a path reference, output, exit codes, and target dependencies.

~~~xml
<project name="external-command-build" default="verify" basedir=".">

    <property name="tool.executable"
              location="tools/Report Generator/report.exe"/>
    <property name="input.file"
              location="data/monthly sales.csv"/>
    <property name="output.file"
              location="build/reports/monthly summary.html"/>
    <property name="log.dir"
              location="build/logs"/>

    <path id="tool.runtime.path">
        <pathelement location="lib/report-core.jar"/>
        <pathelement location="lib/report-format.jar"/>
    </path>

    <target name="prepare">
        <mkdir dir="${log.dir}"/>
        <mkdir dir="build/reports"/>
    </target>

    <target name="run-report" depends="prepare">
        <exec executable="${tool.executable}"
              dir="."
              failifexecutionfails="true"
              failonerror="true"
              timeout="180000"
              output="${log.dir}/report.out"
              error="${log.dir}/report.err">
            <arg value="generate"/>
            <arg value="--input"/>
            <arg file="${input.file}"/>
            <arg value="--output"/>
            <arg file="${output.file}"/>
            <arg value="--classpath"/>
            <arg pathref="tool.runtime.path"/>
            <arg value="--title"/>
            <arg value="Monthly Sales Summary"/>
        </exec>
    </target>

    <target name="verify" depends="run-report">
        <available file="${output.file}"
                   type="file"
                   property="report.exists"/>
        <fail unless="report.exists"
              message="Report was not created: ${output.file}"/>
        <echo message="Report created: ${output.file}"/>
    </target>

</project>
~~~

Execution flow:

~~~text
prepare
   |
   v
run-report
   |
   v
verify
~~~

Target `prepare` creates output directories. Target `run-report` calls the external program with separate arguments and records logs. Target `verify` checks that the report file was created.

Paths containing spaces remain single arguments thanks to `arg file`. The classpath is joined according to the operating system's path rules via `pathref`. If the tool reports an error or returns a non-zero exit code, Ant stops at the `run-report` target.

The JAR and executable paths in this example are illustrative structures. Replace them with your project's actual tool locations.

## 16. Workflow for Choosing How to Pass Arguments

When writing an `exec` task, you can follow this sequence:

1. Identify the exact executable to run.
2. Put only the executable in the `executable` attribute.
3. List arguments in the exact order required by the program.
4. Use one `arg value` for each argument.
5. Use `arg file` for file paths or `arg pathref` for path lists.
6. Use `location` properties for stable paths and to avoid depending on the current directory.
7. Set `dir` if the program needs to run in a specific directory.
8. Choose `failonerror` or `resultproperty` according to the meaning of the program's exit codes.
9. Only invoke a shell if pipes, redirects, or other shell features are needed.
10. If using a shell, pass the command string as a single separate argument to the shell and avoid concatenating untrusted data into that string.
11. Run the build on the target operating system to verify executable, paths, environment variables, and path-splitting rules.

The most important point is keeping a clear boundary between `executable` and each `argument` in the build file. When configuration is represented as separate XML elements, you can read, edit, and diagnose commands without manually parsing a long command-line string.

## 17. Key Takeaways

- The `exec` task runs a program external to Ant.
- `executable` contains only the program's name or path, while arguments are declared separately.
- Each `arg value` passes a single argument, even when the value contains spaces.
- `arg line` parses a string into multiple arguments and easily causes errors with multi-layer quoting; prefer `arg value` elements.
- `arg file` fits file paths; `arg path` and `arg pathref` pass path lists using operating system rules.
- `dir` sets the working directory of the child process.
- Ant does not use a shell by default to interpret pipes, redirects, wildcards, or operators.
- Special characters must be properly escaped at the XML layer; that does not replace shell escaping rules.
- `failonerror` handles non-zero exit codes; `failifexecutionfails` handles inability to launch the program.
- `resultproperty`, `outputproperty`, and `errorproperty` help collect results from the process.
- Only use `spawn` when you do not need to wait for the process to complete in the normal flow.
- When a shell is required, invoke the shell explicitly and control the command string's contents.

When passing arguments via separate `arg` elements, Ant build files suffer fewer string-splitting bugs, handle paths with spaces reliably, and run consistently between developer machines and CI environments.
