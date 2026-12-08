# Executing a Tool Across Multiple Files with apply

In Apache Ant, the `<exec>` task is used to run an external program. When you need to invoke the same tool on many files, writing a separate `<exec>` for each file makes the buildfile long and hard to maintain. The `<apply>` task solves this case: it takes a set of files from a `FileSet` or `ResourceCollection`, builds command lines for the tool, and inserts each filename at a designated argument position.

`apply` is well suited for command-line tools such as formatters, linters, native compilers, image converters, schema validators, or document-processing utilities. The key points are choosing the right execution mode—one invocation per file versus batching multiple files into one invocation—and controlling source file position, output naming, working directory, exit codes, and timeouts.

## 1. How Does apply Differ from exec?

`exec` executes a program with the arguments specified by the buildfile. `apply` also executes an external program, but adds the ability to iterate over a set of files and insert filenames into the command line.

| Task | Main Purpose | How Files Are Passed to the Command |
|---|---|---|
| `exec` | Run a specific command | Declare explicit arguments with `<arg>` |
| `apply` | Run a command on one or more selected files | Take files from FileSet/ResourceCollection and add filenames to arguments |

Example using `exec` to run a tool on one fixed file:

```xml
<exec executable="validator" failonerror="true">
    <arg value="--strict" />
    <arg file="config/application.xml" />
</exec>
```

If you want to validate every XML file under `config`, `apply` expresses the input set more directly:

```xml
<apply executable="validator" relative="true" failonerror="true">
    <arg value="--strict" />
    <fileset dir="config">
        <include name="**/*.xml" />
    </fileset>
</apply>
```

In the default mode, Ant invokes `validator` once for each selected file and appends the filename as the source argument. With three XML files, the tool is invoked three times.

## 2. Basic Structure of apply

The task typically has an `executable` attribute, `<arg>` elements to configure fixed arguments, and a `ResourceCollection` to select files:

```xml
<target name="check-xml">
    <apply
        executable="validator"
        relative="true"
        failonerror="true">

        <arg value="--no-network" />
        <arg value="--schema" />
        <arg file="config/schema.xsd" />

        <fileset dir="config">
            <include name="**/*.xml" />
            <exclude name="**/examples/**" />
        </fileset>
    </apply>
</target>
```

In the example:

- `executable` is the program to run. You can use a program name found via `PATH` or a path to the executable.
- `<arg>` declares fixed arguments passed to every invocation.
- `<fileset>` defines the input XML set.
- `failonerror="true"` tells the build to fail if the tool returns a non-zero exit code.

If no source file insertion position is declared, `apply` automatically appends the source filename at the end of the argument list by default. Thus, the equivalent command for one file looks like:

```text
validator --no-network --schema config/schema.xsd application.xml
```

Ant enumerates the files matching the pattern itself. There is no need to write shell wildcards like `config/**/*.xml` into arguments and expect the program to expand them.

## 3. Running per File or Batching Multiple Files?

The `parallel` attribute determines how Ant groups source files onto the command line:

- `parallel="false"` (default): Ant invokes the program separately for each file.
- `parallel="true"`: Ant may pass multiple filenames into a single program invocation.

The name `parallel` can be misleading. It refers to batching the file list into one invocation, not automatically spawning multiple concurrent processes.

### One Invocation per File

```xml
<apply executable="image-tool" parallel="false" relative="true" failonerror="true">
    <arg value="--resize" />
    <arg value="800x600" />
    <fileset dir="src/images">
        <include name="*.png" />
        <include name="*.jpg" />
    </fileset>
</apply>
```

For `logo.png` and `cover.jpg`, Ant creates separate commands conceptually equivalent to:

```text
image-tool --resize 800x600 logo.png
image-tool --resize 800x600 cover.jpg
```

This mode fits when the tool only accepts one input file at a time or when you need to isolate each file's result and exit code.

### Batching Multiple Files into One Invocation

```xml
<apply executable="scanner"
       parallel="true"
       maxparallel="40"
       failonerror="true">
    <arg value="--check" />
    <fileset dir="src">
        <include name="**/*.java" />
    </fileset>
</apply>
```

If the `scanner` tool supports receiving multiple paths in one command, Ant can pass a batch of up to 40 files per invocation. `maxparallel` limits how many files are batched into one invocation; it is not the number of processes running in parallel.

Batching files can reduce program startup overhead, but only use it when the tool supports multi-file syntax. If the program only accepts one file or argument interpretation is position-dependent, keep `parallel="false"`.

## 4. Positioning Filenames with srcfile

By default, `apply` appends the source file to the end of the argument list. The `<srcfile />` element lets you choose the exact position of the filename on the command line.

Example of a tool requiring the filename immediately after the `--input` option:

```xml
<apply executable="document-checker" relative="true" failonerror="true">
    <arg value="--input" />
    <srcfile />
    <arg value="--format" />
    <arg value="json" />

    <fileset dir="documents">
        <include name="**/*.xml" />
    </fileset>
</apply>
```

The command generated for one file looks like:

```text
document-checker --input report.xml --format json
```

`<srcfile />` is a placeholder handled by Ant; it is not a literal argument passed verbatim to the program. Use this placeholder when the tool requires a specific argument order.

The `addsourcefile` attribute controls whether Ant automatically appends the source filename. The default value is `true`. When you want full control over source arguments, you can set `addsourcefile="false"` and place `<srcfile />` at the desired position. Do not both disable automatic source appending and omit the placeholder, or the program will not receive any input files.

## 5. Generating Output Names with targetfile and mapper

Some tools produce one output file per source file. In that case, `apply` can use `dest`, a `mapper`, and the `<targetfile />` placeholder to determine the corresponding output path.

Example compiling each C file into an object file:

```xml
<target name="compile-native">
    <mkdir dir="build/objects" />

    <apply
        executable="cc"
        dest="build/objects"
        relative="true"
        parallel="false"
        failonerror="true">

        <arg value="-c" />
        <srcfile />
        <arg value="-o" />
        <targetfile />

        <fileset dir="src/native">
            <include name="**/*.c" />
        </fileset>

        <mapper type="glob" from="**/*.c" to="**/*.o" />
    </apply>
</target>
```

With a source file at `src/native/math/vector.c`, the mapper produces the relative target name `math/vector.o` under `build/objects`. Because `relative="true"`, the source name is passed relative to the FileSet's base directory. The command line takes the form:

```text
cc -c math/vector.c -o build/objects/math/vector.o
```

Role of each part:

- `dest` is the base directory receiving target files.
- `mapper` transforms the relative source name into the relative output name.
- `<srcfile />` inserts the source file path into the command line.
- `<targetfile />` inserts the target path produced by the mapper.

The mapper does not execute the tool and does not create output contents. It only computes target path names so Ant can pass them to the program. The external tool remains responsible for creating the file at that path.

When outputs live in subdirectories, ensure the corresponding target directories are created beforehand if the tool does not create parent directories itself. You can use an output-preparation step or configure the tool to create parent directories.

## 6. Mappers and Renaming Rules

Mappers used inside `apply` follow Ant's filename mapping mechanism. Common types include:

| Mapper | How It Maps | Example |
|---|---|---|
| `identity` | Keeps the name unchanged | `a.c` → `a.c` |
| `glob` | Replaces the wildcard match in the source pattern with the target pattern | `a.c` → `a.o` |
| `flatten` | Strips directory components | `src/math/a.c` → `a.c` |
| `regexp` | Uses a regular expression to rename | `a.source` → `a.generated` |

Example `glob` mapper:

```xml
        <mapper type="glob" from="**/*.scss" to="**/*.css" />
```

For source file `theme.scss`, the mapper generates target name `theme.css`. If the source has subdirectories, relative paths are processed according to the pattern and mapper configuration.

Example `flatten`:

```xml
<mapper type="flatten" />
```

This mapper collapses names into a single level. Watch out for collisions: `module-a/config.xml` and `module-b/config.xml` can both become `config.xml`. When multiple sources map to the same output, one file can overwrite or lose another file's result. Preserve directory structure or generate unique target names.

## 7. Selecting Files or Directories

The `apply` task can work with files or directories supplied by a `ResourceCollection`. The `type` attribute determines the kind of object to process; common values are `file` and `dir`.

Example processing files:

```xml
<apply executable="checksum-tool" type="file" failonerror="true">
    <arg value="--sha256" />
    <fileset dir="release">
        <include name="**/*" />
    </fileset>
</apply>
```

Example processing subdirectories:

```xml
<apply executable="directory-audit" type="dir" failonerror="true">
    <arg value="--inspect" />
    <fileset dir="modules">
        <include name="*/" />
    </fileset>
</apply>
```

Make sure the invoked program understands the kind of path Ant passes in. A tool that only reads files will not handle directories automatically if the task is configured with `type="dir"`.

## 8. Absolute Paths, Relative Paths, and Separators

Filenames passed to the tool can be absolute or relative paths depending on configuration. The `relative` attribute requests using paths relative to the FileSet/collection base directory in cases supported by the task. If the tool requires relative paths to produce stable output or write reproducible metadata, configure and verify this behavior explicitly.

The `forwardslash` attribute instructs Ant to use `/` in paths passed to the tool. This is useful for cross-platform tools that accept forward slashes on Windows, or when arguments are written to configuration files needing a uniform format.

Example:

```xml
<apply
    executable="source-indexer"
    relative="true"
    forwardslash="true"
    failonerror="true">
    <arg value="--index" />
    <fileset dir="src">
        <include name="**/*.java" />
    </fileset>
</apply>
```

Relative paths make results less dependent on absolute checkout locations. However, if the program needs to access files from a different working directory, verify that paths still resolve accurately.

## 9. Working Directory and Environment Variables

The `dir` attribute sets the working directory of the invoked process. This is the directory the program uses to resolve relative paths in arguments and to create files if it writes using relative paths.

```xml
<apply
    executable="node"
    dir="frontend"
    failonerror="true">

    <arg file="${basedir}/frontend/tools/check-one.js" />
    <srcfile />

    <fileset dir="frontend/src">
        <include name="**/*.js" />
    </fileset>
</apply>
```

When `dir="frontend"` is set, relative paths in arguments must be understood from that directory. Avoid mixing paths relative to the project base directory with paths relative to the process's working directory.

You can pass environment variables using `<env>` elements:

```xml
<apply executable="compiler-tool" dir="native" failonerror="true">
    <env key="BUILD_MODE" value="release" />
    <env key="TOOL_CONFIG" file="config/compiler.properties" />
    <arg value="--compile" />
    <fileset dir="native/src">
        <include name="**/*.c" />
    </fileset>
</apply>
```

`<env>` sets environment variables for the child process. If you need to replace the entire inherited environment, the task supports the `newenvironment` attribute; in that case, declare every variable the program requires. Otherwise, Ant normally preserves the existing environment and adds/overrides declared variables.

## 10. Handling Empty Input File Sets

A `FileSet` may match zero files because the directory is empty, an include pattern is wrong, or data has not been generated yet. The `skipemptyfilesets` attribute controls skipping the invocation when the input set is empty.

```xml
<apply
    executable="optional-scanner"
    skipemptyfilesets="true">
    <arg value="--scan" />
    <fileset dir="generated/reports">
        <include name="**/*.xml" />
    </fileset>
</apply>
```

This fits when having no files is a valid scenario, such as a module that produces no XML reports. If at least one file is a mandatory requirement, do not silently skip. Check existence or resource counts beforehand using `available`, `resourcecount`, `condition`, and `fail` to report clearly.

Skipping empty FileSets also does not replace validating the source directory. If the source path is wrong, the build may need to stop instead of treating it as having no work to do.

## 11. Exit Codes, Execution Errors, and Timeouts

`apply` runs an external program, so the buildfile must decide how to react to launch errors and non-zero exit codes.

Attributes to pay attention to:

| Attribute | Purpose |
|---|---|
| `failonerror` | Fails the task when the program returns a non-zero exit code |
| `failifexecutionfails` | Controls whether the task fails if Ant cannot launch the program |
| `timeout` | Execution time limit, in milliseconds |
| `resultproperty` | Saves the exit code into a property for later targets to process |

Example setting a timeout and stopping the build when a file is invalid:

```xml
<apply
    executable="schema-validator"
    timeout="60000"
    failonerror="true"
    failifexecutionfails="true">

    <arg value="--strict" />
    <fileset dir="src/config">
        <include name="**/*.xml" />
    </fileset>
</apply>
```

`timeout="60000"` limits each invoked process per task configuration to 60 seconds. In one-invocation-per-file mode, each invocation has its own limit. When batching multiple files, the processing time for the entire batch must be accounted for.

If you want to capture the exit code to make custom decisions, use `resultproperty` in an appropriate execution configuration:

```xml
<target name="check-generated-source">
    <apply
        executable="source-checker"
        failonerror="false"
        resultproperty="source.check.exit">
        <arg value="--check" />
        <fileset dir="generated">
            <include name="**/*.java" />
        </fileset>
    </apply>
</target>

<target name="report-check-result" depends="check-generated-source">
    <echo message="Source checker exit code: ${source.check.exit}" />
</target>
```

When using `resultproperty`, understand what the result means for your invocation mode and Ant version. With `parallel="true"`, a single invocation can process multiple files at once, so you cannot deduce a separate exit code per file from a single property. If per-file decisions are needed, use non-parallel mode or have the tool output a detailed report.

## 12. Collecting stdout and stderr

You can redirect the tool's output to files or properties for logging and downstream processing. Example:

```xml
<apply
    executable="xml-validator"
    output="build/logs/xml-validator.out"
    error="build/logs/xml-validator.err"
    failonerror="true">

    <arg value="--verbose" />
    <fileset dir="config">
        <include name="**/*.xml" />
    </fileset>
</apply>
```

`output` routes stdout and `error` routes stderr according to the task's redirection mechanism. If the tool runs once per file, determine how logs are appended or overwritten according to your redirector configuration and Ant version; avoid letting multiple invocations overwrite the same log and lose information.

For tools that produce per-file logs, you can use a wrapper step or appropriate redirector/mapper configuration to generate unique output names. If only a combined log for the entire run is needed, write stdout/stderr to the build log file and rely on the exit code for Ant to determine success.

## 13. Using apply to Transform Files by Source-Target Pairs

A common use case is converting each source file into a corresponding output file. For example, calling `sass` to convert `.scss` into `.css`:

```xml
<target name="compile-styles">
    <mkdir dir="build/css" />

    <apply
        executable="sass"
        dest="build/css"
        relative="true"
        parallel="false"
        failonerror="true">

        <arg value="--no-source-map" />
        <srcfile />
        <targetfile />

        <fileset dir="src/scss">
            <include name="**/*.scss" />
            <exclude name="**/_*.scss" />
        </fileset>

    <mapper type="glob" from="**/*.scss" to="**/*.css" />
    </apply>
</target>
```

For `src/scss/theme/main.scss`, the mapper creates `build/css/theme/main.css`. Partials starting with `_` are excluded from the source set because they are imported by other stylesheets and do not need standalone compilation.

Before using the example with a real tool, verify the CLI syntax of your installed tool version. Some programs take `source output` order, while others require `-o output source` flags; simply adjust the positions of `<srcfile />`, `<targetfile />`, and `<arg>` elements to match.

## 14. Do Not Confuse apply with a Shell Script

`apply` invokes the executable directly and passes arguments as configured by Ant. It does not by default run a shell to interpret `|`, `>`, `&&`, wildcards, or shell-style environment variables.

The following example does not create a shell pipeline as expected:

```xml
<apply executable="tool">
    <arg value="--check" />
    <arg value="|" />
    <arg value="grep" />
    <fileset dir="src" includes="**/*.txt" />
</apply>
```

The strings `|` and `grep` are merely arguments passed to `tool`; Ant does not create a pipeline automatically. If a shell is genuinely needed, you must invoke a specific shell executable and pass a script in that OS's syntax. However, doing so makes the buildfile platform-dependent; whenever possible, use the tool's own options directly or create a controlled standalone script.

For paths containing spaces, use `<arg value="..." />`, `<arg file="..." />`, or the `<srcfile />` placeholder so Ant passes each path as a single argument. Avoid concatenating the entire command into a single `<arg line="..." />` string when values may contain spaces or special characters.

## 15. Comprehensive Buildfile Example

The example below has two steps: a formatter running individually on each Java file, and a scanner batching multiple files into a single invocation if the program supports batching.

```xml
<project name="external-tools" default="check-source">

    <property name="source.dir" value="src/main/java" />

    <target name="format-source">
        <apply
            executable="java-formatter"
            parallel="false"
            failonerror="true"
            timeout="120000">

            <arg value="--write" />
            <srcfile />

            <fileset dir="${source.dir}">
                <include name="**/*.java" />
                <exclude name="**/generated/**" />
            </fileset>
        </apply>
    </target>

    <target name="check-source" depends="format-source">
        <apply
            executable="source-scanner"
            parallel="true"
            maxparallel="50"
            failonerror="true"
            timeout="180000">

            <arg value="--rules" />
            <arg file="config/source-rules.yml" />

            <fileset dir="${source.dir}">
                <include name="**/*.java" />
                <exclude name="**/generated/**" />
            </fileset>
        </apply>
    </target>

</project>
```

The example assumes `java-formatter` supports one source file per invocation with `--write` modifying files in place, and `source-scanner` accepts multiple paths in one invocation. If the formatter produces a separate output file instead of modifying sources, configure `dest`, a `mapper`, and `<targetfile />` as in the native compilation example above. `apply` does not automatically infer an output directory merely from a directory name in the buildfile.

## 16. Common Pitfalls and Troubleshooting

| Symptom | Common Cause | Resolution |
|---|---|---|
| Tool runs but receives no source files | `addsourcefile="false"` without `<srcfile />`, or empty FileSet | Check placeholders and include/exclude patterns |
| Filename appears at the end of the command instead of the required position | Missing `<srcfile />` | Place the placeholder at the position required by the CLI |
| Tool reports too many arguments | `parallel="true"` batches multiple files while tool accepts only one file | Use `parallel="false"` |
| Tool runs far more times than expected | `parallel="false"` invokes once per file | Use `parallel="true"` if the tool supports batching |
| Incorrect output path | Mapper or `dest` does not match source structure | Verify relative input names and mapper output |
| Multiple files overwrite the same output | Mapper produces duplicate target names, common with `flatten` | Preserve directory structure or generate unique output names |
| Tool cannot find file when paths have spaces | Paths concatenated into an improper argument string | Use `<arg value>`, `<arg file>`, and `<srcfile />` |
| Commands with `|` or `>` do not work | Ant invokes executable directly without a default shell | Use tool options or invoke a shell explicitly when truly needed |
| Build hangs while tool processes a file | Process does not exit or waits for input | Set `timeout`, check stdin, and inspect tool lifecycle |
| Build still succeeds even though tool returned an error | `failonerror` not enabled | Set `failonerror="true"` for mandatory steps |
| No files exist yet task still invokes tool | Source set is empty and skipping/checking not configured | Use `skipemptyfilesets` or `fail` as required |

When debugging, inspect the actual command line Ant generates, the invocation count, source/target paths, and exit codes. If an issue occurs only on certain files, test a small FileSet with one path containing spaces and one path in a subdirectory to determine whether the bug is in argument handling or the mapper.

## 17. Workflow for Designing apply

When you need to run an external tool across multiple files, follow this sequence:

1. Identify the tool's exact executable and CLI syntax.
2. Select source files with `FileSet` or `ResourceCollection`, using sufficiently narrow includes/excludes.
3. Decide whether the tool takes one file at a time or multiple files in one invocation; choose `parallel` accordingly.
4. Place `<srcfile />` at the right position; if the tool creates output per source, use `dest`, `mapper`, and `<targetfile />`.
5. Choose appropriate absolute/relative paths, separators, working directory, and environment variables.
6. Set timeout, exit-code policy, and stdout/stderr collection.
7. Decide behavior when the input set is empty: skip if valid or fail early if missing data is an error.
8. Test on a small subset, inspect generated command lines, and verify outputs before applying to the entire project.

`apply` connects a set of files to an external program. `FileSet` determines which files are processed, `parallel` determines how files are batched into invocations, `<srcfile />` and `<targetfile />` control argument positions, and `mapper` determines output names. Combining these parts with clear working directory, environment, timeout, and error policies lets a buildfile automate command-line tools across many files in a controllable way.
