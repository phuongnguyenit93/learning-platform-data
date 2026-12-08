# Distinguishing Target Dependencies from Source-to-Output File Dependencies

In Apache Ant, the word "dependency" can refer to two different relationships. The first is the dependency between targets: which target must run before which target. The second is the dependency between files: which input files produce an output file, and when the output needs to be regenerated.

These two relationships often appear together in a build, but they do not replace each other. A `<target>`'s `depends` attribute controls target execution order. It does not automatically check whether source files are newer than output files. Conversely, checking file modification times helps decide whether an output needs regeneration, but does not by itself ensure that the target producing an output ran before the target using that output.

To design a correct build, you must model both the workflow at the target level and the freshness of data at the file level.

## 1. What is a target dependency?

A target represents a unit of work in a build, such as `init`, `compile`, `test`, `package`, or `release`. The `depends` attribute declares which targets must execute before the current target.

~~~xml
<project name="sample-app" default="package">

    <target name="init">
        <mkdir dir="build/classes"/>
    </target>

    <target name="compile" depends="init">
        <echo message="Compile source code"/>
    </target>

    <target name="test" depends="compile">
        <echo message="Run tests"/>
    </target>

    <target name="package" depends="test">
        <echo message="Create application JAR"/>
    </target>

</project>
~~~

The target relationships are described as:

~~~text
init -> compile -> test -> package
~~~

When running `ant package`, Ant executes `init`, `compile`, `test`, and then `package`. When running `ant compile`, only `init` and `compile` are in the requested flow.

Key characteristics of `depends`:

- Its value is a comma-separated list of target names.
- Ant executes the dependency before the dependent target.
- A dependency can have its own dependencies; Ant traverses the entire graph.
- A target is executed only once within the same project run, even if multiple branches depend on it.
- Target dependencies express work ordering, not whether files are already up to date.

For example, `package depends="test"` means target `test` must be processed before `package`. It does not mean Ant will compare the JAR against source files to decide whether to skip `package`.

## 2. Target dependencies do not automatically check file modification times

Consider the following build file:

~~~xml
<project name="sample-app" default="compile">

    <target name="compile">
        <javac srcdir="src/main/java"
               destdir="build/classes"
               includeantruntime="false"/>
    </target>

    <target name="package" depends="compile">
        <jar destfile="dist/app.jar"
             basedir="build/classes"/>
    </target>

</project>
~~~

When invoking `ant package`, Ant always goes through target `compile` before `package` in that run. The `depends` relationship does not ask:

- Has any source code changed since the last compile?
- Do the `.class` files already exist?
- Is the current JAR older than the class files?
- Has a library on the classpath just changed?

Deciding whether to actually recompile source files belongs to the behavior of the `javac` task and compiler adapter. Deciding whether a custom output file needs regeneration belongs to file-checking tasks such as `uptodate`, `dependset`, or corresponding build logic.

Therefore, distinguish between **a target being executed** and **whether a task inside the target regenerates data**. The `compile` target may be processed by Ant, while the `javac` task inside does not need to compile any files if the corresponding classes are already newer than the sources according to the task's incremental mechanism.

## 3. What is a source-to-output file dependency?

A file dependency relationship describes that an output is produced from one or more inputs.

Example:

~~~text
src/main/java/App.java
          |
          | javac
          v
build/classes/App.class
~~~

Or with a code-generation step:

~~~text
schema/customer.xsd
          |
          | schema generator
          v
build/generated/Customer.java
          |
          | javac
          v
build/classes/Customer.class
~~~

In this relationship, `Customer.java` depends on `customer.xsd`: when the schema changes, the generated Java code may need to be regenerated. `Customer.class` in turn depends on `Customer.java`: when the Java code changes, the corresponding class needs to be recompiled.

An output is generally considered up-to-date if it exists and is not older than its relevant inputs. Ant can use last modified times to perform this comparison. This is a freshness rule based on file metadata, which is distinct from target ordering relationships.

## 4. The `javac` task and incremental compilation

Ant's `<javac>` task has a mechanism for selecting which source files need compilation. In standard usage with `srcdir` and `destdir`, Ant checks the corresponding class outputs and modification times to avoid recompiling unchanged sources.

~~~xml
<property name="src.dir" location="src/main/java"/>
<property name="classes.dir" location="build/classes"/>

<target name="compile">
    <mkdir dir="${classes.dir}"/>
    <javac srcdir="${src.dir}"
           destdir="${classes.dir}"
           includeantruntime="false"
           encoding="UTF-8"/>
</target>
~~~

For example, suppose:

| File | Modification time |
|---|---|
| `src/main/java/App.java` | 10:00 |
| `build/classes/App.class` | 10:05 |

If no configuration or compiler change forces recompilation, the class is newer than the source, so Ant generally does not need to recompile `App.java`.

If `App.java` is edited at 10:10, the source becomes newer than the class. On the next run, the `javac` task detects that the source is newer than the output and recompiles it.

If `App.class` does not exist yet, the source must be compiled to create the output. Thus, a clean build after `clean` forces the compiler to recreate the classes.

### 4.1. Incremental compile is not a general-purpose dependency graph

`javac`'s incremental mechanism in Ant helps avoid unnecessary work for corresponding sources and classes. Do not treat it as a system that tracks every kind of application input.

For example, a source file may depend on:

- A JAR on the compile classpath.
- A configuration file read during code generation.
- A schema or API definition file.
- The compiler version or compilation options.
- Another source file or a generated source file.

If a JAR on the classpath changes while `.java` files remain older than `.class` files, simple timestamp-based source selection may not be enough to force every dependent class to recompile. Similarly, changing compiler options or JDK version does not necessarily change source timestamps.

When changes occur in inputs not tracked by the task, design an appropriate invalidation mechanism: delete old outputs, mark the build as needing a rerun, compare configuration fingerprints, or use a dedicated dependency-management task. For a major change in JDK or classpath, running `clean` and rebuilding is usually the clearest way to verify.

### 4.2. Deleting a source does not automatically delete the old class

Suppose `OldService.java` is deleted from the source tree. The file `OldService.class` may still remain in `build/classes` from a previous build. There is no newer source to trigger recompilation, and the compiler cannot infer that an old class must be deleted simply from the source no longer being present.

Therefore, the `clean` target is needed to remove generated build outputs:

~~~xml
<target name="clean">
    <delete dir="build"/>
    <delete dir="dist"/>
</target>
~~~

Afterward, a clean build recreates outputs from the exact set of existing sources. The deletion scope must be build-owned directories; do not delete directories containing source data or user-managed files.

## 5. Using `uptodate` to check input-to-output file relationships

When writing a custom code-generation or resource-processing step, you can use the `<uptodate>` task to check whether outputs are newer than inputs. This task sets a property if the output is considered up-to-date.

Example where a schema generates a Java source:

~~~xml
<project name="schema-build" default="compile">

    <property environment="env"/>
    <property name="schema.file" location="schema/customer.xsd"/>
    <property name="generated.dir" location="build/generated"/>
    <property name="generated.file" location="${generated.dir}/Customer.java"/>

    <target name="check-generated-source">
        <uptodate property="customer.source.current"
                  srcfile="${schema.file}"
                  targetfile="${generated.file}"/>
    </target>

    <target name="generate-source"
            depends="check-generated-source"
            unless="customer.source.current">
        <mkdir dir="${generated.dir}"/>
        <exec executable="${env.SCHEMA_GENERATOR}"
              failonerror="true">
            <arg value="${schema.file}"/>
            <arg value="${generated.file}"/>
        </exec>
    </target>

    <target name="compile" depends="generate-source">
        <mkdir dir="build/classes"/>
        <javac srcdir="src/main/java"
               destdir="build/classes"
               includeantruntime="false">
            <src path="${generated.dir}"/>
        </javac>
    </target>

</project>
~~~

In this example:

1. `check-generated-source` uses `<uptodate>` to compare `customer.xsd` with `Customer.java`.
2. If the output exists and is not older than the input, the task sets the `customer.source.current` property.
3. The `generate-source` target depends on `check-generated-source`. If the property is already set, the target body is skipped by `unless`.
4. If the output is missing or the input is newer than the output, the property is not set; the generator runs and recreates `Customer.java`.
5. The `compile` target depends on `generate-source`, so the compiler only starts after the source-generation step has been processed.

This example assumes the `SCHEMA_GENERATOR` environment variable points to the code generator executable and that the tool accepts two arguments in input, output order. In a real build, replace this with the command, classpath, and parameters of your generator. If the generator produces multiple outputs, all necessary outputs must be checked; checking only one representative file can miss missing outputs.

`<uptodate>` is a file-freshness checking task. `depends` in the example still has its own role: it ensures the check target and source-generation target are processed before `compile`. If you omit `depends="check-generated-source"`, the property might not be computed yet when Ant decides whether to skip `generate-source`.

## 6. `if` and `unless` do not replace file checks

A target can use `if` or `unless` to decide whether to execute the target's body:

~~~xml
<target name="generate" unless="output.current">
    <!-- Generate output -->
</target>
~~~

However, `unless` only checks whether a property exists. It does not compare input files with output files on its own. The `output.current` property must be set by an earlier task, such as `<uptodate>`.

A complete structure typically has two targets:

~~~xml
<target name="check-output">
    <uptodate property="output.current"
              srcfile="src/input.xml"
              targetfile="build/output.dat"/>
</target>

<target name="generate" depends="check-output" unless="output.current">
    <!-- Recreate build/output.dat when it is missing or stale. -->
</target>
~~~

The dependency ensures the check step runs before the generate step. `uptodate` determines the property according to the input/output relationship. `unless` uses that result to skip the `generate` body when regeneration is unnecessary.

Keep in mind that a target's condition does not eliminate that target's dependencies. When `generate` has `depends="check-output"`, the `check-output` target is still processed first; only then does Ant decide whether to run the tasks inside `generate`.

## 7. Combining target dependencies and file dependencies in one build

A build can use both layers:

- Target dependencies determine step ordering.
- File dependencies determine whether an output-generating step needs to be redone.

Example resource-processing and compilation flow:

~~~text
Target dependency:

check-schema -> generate-source -> compile -> package
      |                |              |          |
      v                v              v          v
   check input      create .java   create .class  create JAR

File dependency:

customer.xsd -> Customer.java -> Customer.class -> app.jar
~~~

In the diagram above, the arrows on the target line represent target ordering. The arrows on the file line represent data-production relationships. A target may inspect files and then perform no output-generation work; yet subsequent targets are still allowed to run because the dependency graph has been satisfied.

If you declare only a target dependency:

~~~xml
<target name="compile" depends="generate-source"/>
~~~

then `generate-source` is processed before `compile` every time `compile` is invoked. That does not automatically make the generation step incremental.

If you check file freshness without connecting target dependencies, the build might check output in one target while `compile` has no guarantee that the generation step ran beforehand. Both layers must work together to ensure both correct ordering and avoidance of unnecessary work.

## 8. Choosing checking tools by input/output type

Ant has many tasks that support file operations. Choose according to the actual relationship you need to describe.

| Need | Commonly used mechanism | Meaning |
|---|---|---|
| Target B needs target A to run first | `depends` | Target orchestration, does not compare files |
| Compiling Java from source to class | `<javac>` | Compiler task that selects sources to compile based on output state |
| Comparing one input with one output | `<uptodate srcfile="..." targetfile="...">` | Sets property when output is current according to freshness criteria |
| Comparing a set of inputs with outputs | `<uptodate>` with nested `<srcfiles>` and appropriate mapper | Checks multiple input files via output mapping |
| Deleting old outputs before a clean build | `<delete>` inside target `clean` | Removes leftover outputs, including outputs of deleted sources |
| Copying files only when updates are needed | `<copy>` with suitable default configuration | Avoids rewriting destination when unnecessary per Ant's copy rules |

For multiple sources and multiple outputs, define the mapping clearly. If each input produces a correspondingly named output, a mapper can express that relationship. If multiple inputs together produce one composite output, check the entire input set against the composite output. Do not use a single representative output if the remaining outputs can be deleted or corrupted independently.

## 9. What are the limitations of timestamps?

Modification-time-based freshness is simple and fast, but it is not absolute proof that output content corresponds to input content.

Situations to keep in mind:

- A file's content changes, but a tool preserves its timestamp.
- A filesystem has coarse timestamp resolution, causing two close writes to share the same timestamp.
- Build machine or filesystem clocks are out of sync.
- Outputs are restored from cache or archive with timestamps that do not accurately reflect build history.
- Compiler options, JDK, classpath, or environment variables change without changing source timestamps.
- A source is deleted, leaving an old output with no input to compare against.

When these factors matter, you can use fingerprints or checksums of inputs and build configuration, stored alongside outputs. If the fingerprint changes, force output regeneration. Another simple approach is running `clean` in release pipelines to eliminate any effect of stale outputs, at the cost of longer build times.

Timestamps also do not describe content relationships between two files. They are only a pragmatic decision rule: if an input is newer than an output, assume the output is stale. For pipelines requiring strict reproducibility, manage tool versions, dependencies, and output-generation parameters as well.

## 10. How to diagnose when a target runs but files are not updated

When a build appears to run the expected target yet outputs do not change, identify exactly which layer is responsible:

1. **Is the target in the invocation?** Check the Ant command, default target, and `depends`.
2. **Is the target skipped by `if`/`unless`?** Find the condition property and the task that sets it.
3. **Does the task actually execute?** Enable `-verbose` or `-debug` to see which tasks are called and which files are selected.
4. **Are the input/output paths correct?** Check `srcdir`, `destdir`, `srcfile`, `targetfile`, mappers, and working directory.
5. **Do timestamps make the output appear up-to-date?** Compare modification times of each input and output.
6. **Are there other unmodeled inputs?** Check classpath, compiler options, JDK, generator version, and environment variables.
7. **Are there stale outputs from deleted sources?** Run a safe `clean` target and rebuild, then inspect the output directory.

Useful commands:

~~~bash
ant -verbose compile
ant -debug compile
~~~

You can use PowerShell to inspect timestamps:

~~~powershell
Get-Item 'src/main/java/App.java' | Select-Object FullName, LastWriteTime
Get-Item 'build/classes/App.class' | Select-Object FullName, LastWriteTime
~~~

On Linux/macOS:

~~~bash
stat src/main/java/App.java
stat build/classes/App.class
~~~

If the output does not exist, determine which task is responsible for creating it. If the output exists but is not refreshed, inspect the freshness property and actual inputs. If a source was deleted while its class remains, a timestamp check alone cannot resolve it; `clean` or a manifest-based output management mechanism is needed.

## 11. Principles for designing predictable builds

A clear Ant build should follow these principles:

- Use `depends` to express ordering relationships between named steps.
- Use file-freshness tasks to decide when outputs need to be regenerated.
- Give each target a clear responsibility and keep tasks close to the target that owns the work.
- Do not treat target dependencies as an incremental mechanism.
- Do not treat timestamps as a complete dependency graph for all inputs.
- Ensure generator failures fail the build so `compile` does not use improperly generated outputs.
- Provide a `clean` target that deletes only build-owned outputs.
- Track changes to compilers, classpaths, parameters, and code generators if they affect results.
- Keep logs detailed enough to see which targets ran, which tasks were invoked, and which outputs were produced.

When a target must always run in the workflow while the work inside may not need to be repeated, keep the target in the dependency graph and place freshness logic in the appropriate task. This organization keeps the build flow easy to understand while leveraging incremental processing at the file level.

## Conclusion

Target dependencies describe the execution order of build steps: `depends` ensures prerequisite targets are processed before dependent targets. Source-to-output file dependencies describe which data produces which data and whether outputs need regeneration. The `javac` task has an incremental mechanism for sources and classes; `<uptodate>` helps check freshness for file pairs or file sets; `clean` removes stale outputs, including outputs left behind after a source is deleted. A reliable Ant build combines both target-level dependency graphs and file-level freshness control, while accounting for inputs such as classpaths, compiler options, and code generators that simple timestamps cannot track automatically.
