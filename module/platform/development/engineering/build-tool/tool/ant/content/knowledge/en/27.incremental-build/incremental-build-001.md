# Distinguishing the Target Graph from Task Output Regeneration Decisions

In Apache Ant, a build has two independent questions:

1. Which work must run before which other work?
2. When a piece of work's turn arrives, is its output already fresh or does it need to be regenerated?

Ant uses the target graph and the `depends` attribute to describe execution order. Determining whether a file needs to be regenerated belongs to individual tasks and input/output checking mechanisms such as timestamps, `uptodate`, or `dependset`.

If these two layers are confused, a build may have the right order yet still repeat unnecessary work. Conversely, an outdated output may be retained if the build does not model enough of its dependencies.

## 1. Two Different Questions in a Build

Suppose a project has three steps: compiling Java, generating a report from a template, and packaging a JAR. The target graph might be:

```text
compile --------+
                +----> package
generate-report-+
```

This graph states that `package` must run after `compile` and `generate-report`. It does not state whether the source has changed, whether the report is still fresh, or whether the JAR already exists with the right content.

| Aspect | Target Graph | Output Status Check |
|---|---|---|
| Question | Which target runs first? | Does the task need to redo its work? |
| Mechanism | `depends` | Timestamp, `uptodate`, `dependset` |
| Scope | Target orchestration | A task or a group of files |
| Result | Execution order | Run, skip, or invalidate output |

A target can be invoked on every build, while the task inside it skips work if the output is already up to date. This is the foundation of incremental builds in Ant.

## 2. depends Describes Order, Not Caching

Example:

```xml
<target name="compile">
    <javac srcdir="src" destdir="build/classes"/>
</target>

<target name="test" depends="compile">
    <echo message="Run tests"/>
</target>

<target name="package" depends="compile,test">
    <jar destfile="dist/app.jar" basedir="build/classes"/>
</target>
```

When running `ant package`, Ant executes prerequisites according to the graph. Because `test` also depends on `compile`, the `compile` target runs only once within the same project invocation.

That does not mean Ant caches the `compile` target across multiple runs. Each Ant command creates a new project invocation; Ant traverses the dependency graph again and invokes the tasks inside the targets. It is the tasks that decide whether actual work is needed:

- `javac` checks source files and class outputs to determine which classes need compilation.
- `copy` by default can skip destination files that are newer than or have the same timestamp as the source file.
- `uptodate` sets a property if the output is up to date relative to the declared inputs.
- `dependset` can delete a group of outputs when dependencies are outdated.

Therefore, `depends` is not a caching mechanism and does not automatically make a build incremental.

## 3. javac Checks Existing Outputs

The `javac` task inspects source files and the corresponding class files in the output directory. Classes typically need recompilation if the class output does not exist yet or the source is newer than the class output.

```xml
<property name="src.dir" location="src/main/java"/>
<property name="classes.dir" location="build/classes"/>

<target name="compile">
    <mkdir dir="${classes.dir}"/>
    <javac
        srcdir="${src.dir}"
        destdir="${classes.dir}"
        includeantruntime="false"
        encoding="UTF-8"/>
</target>
```

Each time `ant compile` runs, the target is still executed. However, if the class output exists and is newer than the corresponding source, `javac` can skip compiling those classes.

For timestamp checks to be meaningful, use a stable `destdir`, keep outputs aligned with the right source tree, and ensure source timestamps reflect actual changes.

### Limits of Incremental Compilation

Source/class timestamps do not represent every factor that affects bytecode. For example:

- A JAR on the classpath is updated while the source remains unchanged.
- Compiler options or the JDK change.
- An annotation processor or code generation tool changes.
- A configuration property that affects compiled content changes.

In these cases, old outputs may no longer be valid even though the source is still older than the class files. Proactively invalidate outputs, use a new build directory, or run the `clean` target before compiling. Do not assume `javac` automatically detects every change in the environment.

## 4. copy Also Has Its Own Update Rules

By default, the `copy` task compares source and destination timestamps. If the destination file already exists and is not older than the source, Ant typically skips the copy operation.

```xml
<target name="copy-resources">
    <mkdir dir="build/classes"/>
    <copy todir="build/classes">
        <fileset dir="src/main/resources"/>
    </copy>
</target>
```

The `copy-resources` target still runs every time it is called. The `copy` task itself decides which files need copying based on source and destination state.

If you want to copy regardless of timestamps, use `overwrite`:

```xml
<copy
    file="config/default.properties"
    tofile="build/classes/default.properties"
    overwrite="true"/>
```

When `overwrite="true"` is enabled, the task copies the file again even when the destination is newer. This is appropriate when the intent is always to replace the output with the source content, though it forfeits the benefit of skipping unnecessary copies.

The `preservelastmodified` attribute preserves the original timestamp of the file when copying:

```xml
<copy todir="build/classes" preservelastmodified="true">
    <fileset dir="src/main/resources"/>
</copy>
```

This is useful when the destination file's timestamp is used as an input for a subsequent incremental step.

## 5. Using uptodate to Check a Single Output

The `uptodate` task compares a source resource with a target resource and sets a property if the output is already up to date.

```xml
<target name="check-report">
    <uptodate
        property="report.current"
        srcfile="src/report-template.xml"
        targetfile="build/report.xml"/>
</target>
```

If `build/report.xml` exists and is not older than `src/report-template.xml`, the `report.current` property is set. If the output does not exist yet or the source is newer than the destination, the property is not set.

### Combining uptodate with target unless

```xml
<project name="report-build" default="generate-report" basedir=".">

    <target name="check-report">
        <uptodate
            property="report.current"
            srcfile="src/report-template.xml"
            targetfile="build/report.xml"/>
    </target>

    <target
        name="generate-report"
        depends="check-report"
        unless="report.current">

        <mkdir dir="build"/>
        <xslt
            in="src/report-template.xml"
            out="build/report.xml"
            style="src/report.xsl"/>
    </target>

</project>
```

When the `generate-report` target is requested:

1. Ant runs the prerequisite `check-report` first.
2. The `uptodate` task sets `report.current` if the output is already fresh.
3. Ant checks the `unless` condition of the `generate-report` target.
4. If the property exists, the target body is skipped; if it does not exist yet, the `xslt` task regenerates the report.

The `if` and `unless` conditions on a target check **property existence**, not whether the string value is `true` or `false`.

The `uptodate` task only knows about the declared sources and targets. If the report also depends on the stylesheet `src/report.xsl` or another configuration file, you need to include those inputs in the check. Omitting a dependency can cause an output to be treated as fresh even when it is actually outdated.

## 6. Checking Multiple Sources and Mapping Outputs

An output may depend on multiple source files. The `uptodate` task supports source file sets and mappers to determine the corresponding destination names. Choose a declaration form that matches the project's output generation rules.

Example of checking an aggregate report based on multiple data files against a single representative output:

```xml
<target name="check-index">
    <uptodate
        property="index.current"
        targetfile="build/index.html">
        <srcfiles dir="src/pages" includes="**/*.xml"/>
    </uptodate>
</target>
```

This example illustrates checking a set of sources against a representative output. When multiple sources produce multiple corresponding outputs, use a mapper to describe the exact source-to-target mapping. When multiple sources combine to produce a single aggregate file, ensure all participating sources are checked; checking only one source-target pair is not sufficient.

## 7. Using dependset to Invalidate a Group of Outputs

The `dependset` task compares source sets and target sets. If it detects that dependencies are no longer valid, the task deletes the declared target files so that a downstream generation step can recreate them.

Example:

```xml
<target name="invalidate-generated">
    <dependset>
        <srcfileset dir="src/schema">
            <include name="**/*.xsd"/>
        </srcfileset>
        <targetfileset dir="build/generated">
            <include name="**/*.java"/>
        </targetfileset>
    </dependset>
</target>
```

In this example, schema files are the sources and generated Java files are the outputs. When dependencies become outdated according to the task's rules, the selected outputs are deleted. A downstream code-generation target can detect the missing outputs and regenerate them.

```xml
<target name="generate-sources" depends="invalidate-generated">
    <mkdir dir="build/generated"/>
    <!-- Invoke code generator according to project configuration -->
</target>
```

This is an orchestration skeleton; the actual generation task can be an Ant task, script, or custom tool. The key point is that `dependset` performs output invalidation before the code-generation step.

Unlike `uptodate`, `dependset` does not merely set a property for a target to skip work. It can delete a group of target files when it detects that they are no longer valid. Read the documentation for the Ant version in use to understand comparison rules and behavior when the source set or target set is empty; filesets must fully cover all relevant inputs and outputs.

## 8. Combining the Target Graph with Incremental Checks

A build can use both layers:

```xml
<project name="incremental-demo" default="package" basedir=".">

    <property name="src.dir" location="src/main/java"/>
    <property name="classes.dir" location="build/classes"/>
    <property name="report.file" location="build/report.xml"/>

    <target name="compile">
        <mkdir dir="${classes.dir}"/>
        <javac
            srcdir="${src.dir}"
            destdir="${classes.dir}"
            includeantruntime="false"
            encoding="UTF-8"/>
    </target>

    <target name="check-report">
        <uptodate
            property="report.current"
            srcfile="src/report-template.xml"
            targetfile="${report.file}"/>
    </target>

    <target name="generate-report"
            depends="check-report"
            unless="report.current">
        <mkdir dir="build"/>
        <xslt
            in="src/report-template.xml"
            out="${report.file}"
            style="src/report.xsl"/>
    </target>

    <target name="package" depends="compile,generate-report">
        <mkdir dir="dist"/>
        <jar destfile="dist/app.jar" basedir="${classes.dir}">
            <fileset dir="build">
                <include name="report.xml"/>
            </fileset>
        </jar>
    </target>

</project>
```

In this pipeline:

- The target graph ensures `compile` and `generate-report` finish before `package`.
- The `javac` task decides which sources need recompilation according to its incremental rules.
- The `generate-report` target runs prerequisite `check-report`; the `uptodate` task decides whether report generation needs to run.
- The `package` target runs last and packages the results.

The target graph is not replaced by incremental checks. Conversely, incremental checks do not replace ordering relationships. The two mechanisms complement each other.

## 9. When Should clean Be Used?

Incremental builds assume that existing outputs accurately reflect the inputs and configuration used to produce them. When that assumption no longer holds, old outputs must be deleted or a new output directory must be used.

```xml
<target name="clean">
    <delete dir="build"/>
    <delete dir="dist"/>
</target>

<target name="rebuild" depends="clean,compile,generate-report,package"/>
```

Running `ant rebuild` deletes outputs and then re-executes the steps in the dependency graph.

Clean builds are useful when changing the JDK, compiler options, dependencies/classpath, code generation tools, or when verifying on CI that the build is reproducible from scratch. Do not always run `clean` before every target if the goal is an incremental build, because doing so deletes outputs and forces every task to redo its work.

## 10. Timestamps Are Not Always Enough

Most basic incremental mechanisms in Ant rely on timestamps. This approach is fast and simple, but has limitations:

- Some file synchronization tools may preserve old timestamps even when content changes.
- Clock skew between machines can distort timestamp comparisons.
- Outputs may depend on environment variables, properties, JDK version, JAR dependencies, or command-line arguments.
- A report may depend on templates, stylesheets, and configuration; checking only the template is not enough.
- An aggregate file may depend on multiple sources; missing one source causes stale output to be kept.

When timestamps are insufficient, you can use checksums, a marker file containing configuration information, or a clean/rebuild workflow. Ant has a `checksum` task to compute file digests; you must design how to compare digests and persist state appropriately.

## 11. Using Marker Files to Track Build Configuration

Suppose bytecode depends on the JDK version, release level, or compiler mode. You can create a marker representing the configuration used:

```xml
<target name="write-build-config">
    <mkdir dir="build"/>
    <echo file="build/compile-config.txt"
          message="jdk=${java.version};release=${release.version};mode=${compile.mode}"/>
</target>
```

A marker is only useful if the build compares it against the desired configuration before compiling. You can use a separate task or script to generate temporary content and compare, or delete class outputs when configuration values change.

Do not simply write the marker on every build and treat it as proof that outputs were created with the new configuration. The marker must be updated after the compile step succeeds; otherwise, a failed compilation could leave behind a misleading marker for the next run.

A simple workflow:

1. Generate the desired configuration string.
2. Compare it against the existing marker.
3. If different, delete class outputs or switch to a new output directory.
4. Compile.
5. Only after compilation succeeds, write the corresponding marker.

## 12. Observing Incremental Builds

To understand whether a task is actually doing work, run the same target multiple times and inspect the logs:

```bash
ant -verbose compile
ant -verbose compile
```

On the first run, if outputs do not exist yet, the compiler compiles the classes. On the subsequent run, if sources and class outputs have not changed, `javac` can skip some or all sources.

To observe a target condition:

```xml
<target name="check-report">
    <uptodate
        property="report.current"
        srcfile="src/report-template.xml"
        targetfile="build/report.xml"/>
    <echo message="Report current: ${report.current}"/>
</target>
```

The property may remain unset if the output does not exist or the source is newer. In that case, the log will not display the property value; use that information to determine why the output-generating target will run.

A testing procedure:

1. Delete outputs and run the build for the first time.
2. Run again without modifying sources.
3. Modify one source file and run again.
4. Modify another dependency such as a stylesheet or configuration file.
5. Delete a single output and run again.
6. Run a clean build and compare results.

The goal is to confirm whether each type of change causes the right output to be regenerated.

## 13. Common Pitfalls

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Target runs every time even though output is unchanged | Confusing target invocation with a task needing to redo work | Check the up-to-date mechanism of the task inside the target |
| Target does not run even though output is stale | Check property is set incorrectly or check prerequisite did not run | Inspect `depends`, `uptodate`, `if`, and `unless` |
| javac skips sources that need recompilation | Dependency or compiler option changed but is not in timestamp check | Clean output or add configuration invalidation |
| Copy does not replace destination file | Destination file has a timestamp newer than or equal to source | Check timestamps; use `overwrite` if always copying is truly needed |
| Old generated outputs still exist | Missing invalidation step for changed dependencies | Use `dependset` or an up-to-date check before code generation |
| Report is not regenerated when stylesheet changes | Only checking the template, omitting the stylesheet | Declare all inputs in the check rule |
| Build always redoes everything | Clean target is invoked before every build or task always overwrites | Separate incremental targets from clean/rebuild |
| Output is treated as fresh even though content is wrong | Timestamps do not reflect changes or dependencies were omitted | Check full inputs, consider checksums or clean build |
| CI runs produce different results | Shared workspace/output or differing environments | Isolate outputs, standardize JDK and build configuration |

## 14. Principles for Designing Incremental Builds

- Use `depends` to describe prerequisite ordering between targets.
- Do not treat `depends` as a caching or output-checking mechanism.
- Leverage the built-in up-to-date rules of `javac`, `copy`, and other tasks.
- Use `uptodate` when you need to set a property to condition a target.
- Use `dependset` when you need to invalidate a group of outputs related to multiple sources.
- Declare every input that affects the output, including stylesheets, configurations, and dependencies.
- Use `clean` or a new output directory when environment changes make timestamp checks unreliable.
- Keep the clean target separate so it does not break the default incremental build.
- Inspect logs on the initial build, repeated builds, and after changing each kind of input.

## 15. Takeaways

- The target graph answers what runs first; up-to-date checks answer whether a task needs to regenerate outputs.
- `depends` orders prerequisites and does not cache across Ant invocations.
- A target may still be invoked in every build while the task inside skips work if outputs are already fresh.
- `javac` and `copy` have their own incremental rules based on file state.
- `uptodate` sets a property when the target file is up to date relative to declared sources.
- `if` and `unless` on a target check property existence.
- `dependset` can delete a group of target outputs when dependencies become outdated.
- Timestamps are reliable only when all inputs affecting the result are modeled completely.
- A clean build is necessary when configurations or dependencies change in ways incremental checks cannot detect.

An Ant build can have both a clear dependency graph and regenerate only the outputs that truly need updating. Use `depends` to orchestrate targets, leverage task-level incremental checks, and declare input/output relationships completely. When these two layers are designed separately and coordinated properly, builds become easier to follow and faster to run.
