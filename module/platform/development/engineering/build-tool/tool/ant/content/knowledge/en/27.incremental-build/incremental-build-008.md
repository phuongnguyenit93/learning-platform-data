# Designing Re-runnable Tasks Without Corrupting Outputs

In an Apache Ant project, the same target may be invoked many times: a developer runs a build locally, CI re-runs after a new commit, or a pipeline is restarted after a failure. A good build file must handle these repeated runs without creating duplicate files, unintentionally appending data, retaining stale artifacts, or corrupting previously generated results.

There are two related but distinct goals:

- **Idempotent (safe to repeat):** running the same operation multiple times with the same input state does not cause unintended changes to the final state. Subsequent runs do not create extra copies or accumulate side effects.
- **Incremental:** re-executing only the work affected by input changes, skipping portions whose results are already valid.

A task can be idempotent without being incremental: it always rewrites the same file so the result is identical, yet still spends time doing so. Conversely, a task can be incremental without being idempotent: it runs only when changes occur, yet if invoked again under the same conditions it might append lines or create duplicate records. Reliable builds should aim for both goals.

## 1. Distinguishing Idempotence, Incremental Builds, and Reproducibility

These three concepts often go together, but they answer different questions:

| Concept | Question | Example |
|---|---|---|
| Idempotence | Does re-running skew the final state or accumulate side effects? | Overwriting a configuration file with the desired content rather than appending each time |
| Incremental build | When inputs are unchanged, can already-completed work be skipped? | Compiling only Java sources newer than their corresponding `.class` files |
| Reproducible build | Do identical sources, dependencies, and configuration produce identical artifacts? | Two builds creating a JAR with identical contents and controlled metadata |

For example, `<echo file="build/version.txt">2.4.0</echo>` can write the exact same content on every run. In terms of file content, the operation is safe to repeat; however, the file may be rewritten and its timestamp updated every time, so the task is not necessarily incremental. Conversely, a task that runs only when the source is newer than the output yet uses `append="true"` can produce duplicate data if re-run because the output was deleted or tracking state was lost.

The design goal is to define target state clearly, produce outputs in a re-runnable manner, and then use dependency information to skip unnecessary work.

## 2. Ant Targets Are Not Automatically Incremental

Ant constructs a dependency graph from targets and the `depends` attribute. Within a single Ant run, targets execute in dependency order and a normal target executes at most once in that project invocation. However, on the next Ant run, Ant does not automatically compare a target's outputs against its inputs to decide whether the target needs to run.

Example:

```xml
<target name="compile">
    <javac srcdir="src"
           destdir="build/classes"
           includeantruntime="false"/>
</target>

<target name="jar" depends="compile">
    <jar destfile="build/app.jar" basedir="build/classes"/>
</target>
```

When invoking `ant jar` repeatedly, the `compile` and `jar` targets are still evaluated and executed according to the dependency graph on every run. The `<javac>` task has its own mechanism to compile only needed sources, whereas the `<jar>` task by default may recreate the archive. `depends` guarantees order; it is not a mechanism for checking whether outputs are still fresh.

`if` or `unless` conditions can be added to a target. These target-level conditions check **property existence**, rather than evaluating `true` or `false` strings in a boolean sense. For example, if property `jar.current` is set, a target with `unless="jar.current"` is skipped.

## 3. Leveraging Built-in Task Incremental Behavior

Before writing custom timestamp-checking logic, use the built-in mechanisms of Ant tasks:

| Task | Useful Behavior on Repeated Runs |
|---|---|
| `<mkdir>` | If the directory already exists, nothing needs to be recreated |
| `<delete>` | Deletes specified files/directories; calling again when the target is already gone causes no extra side effects |
| `<javac>` | Compares sources and class outputs to compile files needing updates |
| `<copy>` | By default copies only when the destination file is missing or the source is newer; `overwrite="true"` forces overwriting |
| `<sync>` | Synchronizes destination directory contents with sources and can delete destination files no longer in source |
| `<uptodate>` | Sets a property when the output is considered newer than or matching inputs per check rules |

For example, `mkdir` can appear on every run without checking beforehand:

```xml
<target name="prepare">
    <mkdir dir="build/classes"/>
    <mkdir dir="build/reports"/>
</target>
```

There is no need to use `<available>` to check for a directory before calling `<mkdir>`. The task already handles existing directories.

With `<copy>`, Ant by default does not overwrite destination files newer than source files. Do not enable `overwrite="true"` if the goal is to avoid re-copying unchanged data:

```xml
<copy todir="build/config">
    <fileset dir="config" includes="**/*.properties"/>
</copy>
```

Enabling `overwrite="true"` makes Ant copy regardless of destination timestamps. This may be necessary when guaranteeing content synchronization, but it forfeits incremental benefits and can change output timestamps on every run.

## 4. Using `<uptodate>` to Skip Completed Work

The `<uptodate>` task compares modification times of sources and destinations. If the destination is already newer than the source according to the configured comparison, the task sets a property. The task neither executes output-generating commands nor skips targets itself; it merely supplies information for the build file to decide.

With one source and one output:

```xml
<target name="check-report">
    <uptodate property="report.current"
              srcfile="data/input.csv"
              targetfile="build/report.html"/>
</target>

<target name="generate-report"
        depends="check-report"
        unless="report.current">
    <mkdir dir="build"/>
    <exec executable="report-generator" failonerror="true">
        <arg value="--input"/>
        <arg value="data/input.csv"/>
        <arg value="--output"/>
        <arg value="build/report.html"/>
    </exec>
</target>
```

If `build/report.html` already exists and is newer than `data/input.csv`, `<uptodate>` sets the `report.current` property; the `generate-report` target is skipped. If the output does not exist yet or the source is newer than the output, the property is not set and the report-generation command runs.

When multiple source files produce a single aggregate output, nested `<srcfiles>` can be used:

```xml
<target name="check-index">
    <uptodate property="index.current"
              targetfile="build/site/index.html">
        <srcfiles dir="src/pages" includes="**/*.html"/>
        <srcfiles dir="src/templates" includes="**/*.xsl"/>
    </uptodate>
</target>

<target name="generate-index"
        depends="check-index"
        unless="index.current">
    <exec executable="site-indexer" failonerror="true">
        <arg value="--pages"/>
        <arg value="src/pages"/>
        <arg value="--templates"/>
        <arg value="src/templates"/>
        <arg value="--output"/>
        <arg value="build/site/index.html"/>
    </exec>
</target>
```

The `index.current` property is set only when the output is newer than all selected source files. If any source is newer than the output, the target regenerates the index.

### Checking multiple sources with a mapper

When each source file has a corresponding destination file, a mapper can map source names to output names. For example, an XML-to-HTML transformation step can compare `src/a.xml` with `build/html/a.html` and `src/b.xml` with `build/html/b.html`. A mapper checks pairs instead of comparing all sources against one shared output.

```xml
<uptodate property="pages.current">
    <srcfiles dir="src/pages" includes="**/*.xml"/>
    <mapper type="glob" from="*.xml" to="build/html/*.html"/>
</uptodate>
```

When using a mapper, choose patterns matching the actual directory structure and ensure each source has a corresponding output. Without a mapper, do not assume Ant infers output names according to your project's conventions.

## 5. Using `<dependset>` When One Change Invalidates an Entire Output Group

In some workflows, output files depend on each other or a change in any source requires regenerating the entire group of results. The `<dependset>` task checks source files and target files; if one source is newer than one target, the task deletes all target files so subsequent steps recreate them.

```xml
<target name="invalidate-generated-classes">
    <dependset>
        <srcfileset dir="src/main/java" includes="**/*.java"/>
        <targetfileset dir="build/classes" includes="**/*.class"/>
    </dependset>
</target>

<target name="compile-all" depends="invalidate-generated-classes">
    <mkdir dir="build/classes"/>
    <javac srcdir="src/main/java"
           destdir="build/classes"
           includeantruntime="false"/>
</target>
```

`dependset` is useful when individual sources cannot be mapped to specific outputs and you want to invalidate an entire output group upon detecting stale dependencies. Because the task deletes target files, keep `targetfileset` narrow and accurate; never point it at a directory containing files that must not be deleted.

Timestamp comparison does not detect every structural change. For example, if a source is deleted from a directory, that file no longer appears in the fileset for comparison. An old output created from the deleted source may still remain. When adding/deleting/renaming files alters results, you need a way to track the input list or synchronize the output directory, not just compare timestamps of remaining files.

## 6. Managing Output Directories and Files Deleted from Sources

A common bug in incremental builds is leftover stale outputs after corresponding sources are deleted or renamed. `<copy>` updates new files but does not automatically delete destination files no longer in the source.

If a destination directory is dedicated solely to mirroring resources, use `<sync>` to mirror the source:

```xml
<target name="sync-resources">
    <sync todir="build/resources">
        <fileset dir="src/main/resources"/>
    </sync>
</target>
```

`<sync>` copies new or changed files and deletes files in `build/resources` if they are no longer in `src/main/resources`. Use a dedicated destination directory for this resource type only. Do not sync resources into a directory holding class files if the source fileset does not include class files, because classes could be deleted by mistake.

For complex outputs generated from multiple sources, a safe pattern is building into a separate staging directory and then replacing the old output directory after generation succeeds:

```xml
<target name="generate-site">
    <delete dir="build/site-staging"/>
    <mkdir dir="build/site-staging"/>

    <exec executable="site-generator" failonerror="true">
        <arg value="--input"/>
        <arg value="src/site"/>
        <arg value="--output"/>
        <arg value="build/site-staging"/>
    </exec>

    <delete dir="build/site-old"/>
    <move file="build/site" tofile="build/site-old" failonerror="false"/>
    <move file="build/site-staging" tofile="build/site"/>
    <delete dir="build/site-old"/>
</target>
```

This illustrates a staging-and-replacement workflow; directory rename behavior can vary across filesystems, especially if another process is using the destination directory. For critical releases, choose a deployment strategy suited to the operating system and ensure recovery steps exist if the final move fails.

## 7. Re-runnable Java Build Example

The example below demonstrates incremental compilation, syncing resources into a separate directory, freshness checking, and then packaging the JAR. Output directories are separated so deleting stale resources does not affect compiled classes.

```xml
<project name="incremental-java-build" default="jar" basedir=".">
    <property name="src.dir" location="src/main/java"/>
    <property name="resources.src.dir" location="src/main/resources"/>
    <property name="build.dir" location="build"/>
    <property name="classes.dir" location="${build.dir}/classes"/>
    <property name="resources.dir" location="${build.dir}/resources"/>
    <property name="jar.file" location="${build.dir}/libs/application.jar"/>

    <target name="prepare">
        <mkdir dir="${classes.dir}"/>
        <mkdir dir="${resources.dir}"/>
        <mkdir dir="${build.dir}/libs"/>
    </target>

    <target name="compile" depends="prepare">
        <javac srcdir="${src.dir}"
               destdir="${classes.dir}"
               includeantruntime="false"
               debug="true"/>
    </target>

    <target name="sync-resources" depends="prepare">
        <sync todir="${resources.dir}">
            <fileset dir="${resources.src.dir}"/>
        </sync>
    </target>

    <target name="check-jar" depends="compile,sync-resources">
        <uptodate property="jar.current" targetfile="${jar.file}">
            <srcfiles dir="${classes.dir}"/>
            <srcfiles dir="${resources.dir}"/>
        </uptodate>
    </target>

    <target name="jar" depends="check-jar" unless="jar.current">
        <jar destfile="${jar.file}">
            <fileset dir="${classes.dir}"/>
            <fileset dir="${resources.dir}"/>
        </jar>
    </target>
</project>
```

On each run:

1. `prepare` ensures required directories exist.
2. `compile` lets `<javac>` compile sources needing updates.
3. `sync-resources` updates resources and removes destination files deleted from source.
4. `check-jar` sets `jar.current` if the JAR is newer than all existing class and resource files.
5. The `jar` target runs only when the `jar.current` property is not set.

When Java sources change, `<javac>` updates corresponding classes and class timestamps become newer than the JAR; the JAR is recreated. When resources change or are deleted, `sync` updates the resources directory and the freshness check triggers JAR recreation. When nothing changes, the existing JAR is kept and the packaging task is skipped.

In real projects, account for other inputs affecting the JAR, such as manifests, packaging config files, embedded dependencies, or compiler options. If an input is excluded from the freshness check, changes to it may not trigger JAR regeneration.

## 8. Timestamps and Limitations of Up-to-Date Checks

Common incremental mechanisms in Ant rely on file modification times. This is fast and works for many builds, but has limitations:

- If file content changes while the timestamp is preserved or rolled back, tasks may fail to detect the change.
- Clocks across machines or filesystems with different timestamp granularity can make comparisons inaccurate.
- Some copy, checkout, or archive-extraction operations preserve old timestamps.
- Adding or deleting files may not be reflected by comparisons that examine only currently existing files.
- An output having a newer timestamp than sources does not prove it was built from the current dependency versions or configuration.

When accuracy matters more than speed, checksums or input manifests can be used to track content. For example, generate a file describing inputs and their hashes; skip the build step only when the current manifest matches the manifest saved alongside the output. Update the manifest after output creation succeeds, never beforehand, otherwise a failed build could leave a false signal that the output is fresh.

A simple option for releases is running a clean build in a fresh workspace or deleting the output directory before creating artifacts. Clean builds are slower than incremental builds, yet they catch missing dependency declarations and leftover stale files. CI can often use incremental builds for fast feedback loops and clean builds during verification or release stages.

## 9. Designing File Operations to Be Safe to Repeat

File-writing operations should have a deterministic target state:

### Overwrite instead of appending when creating result files

If a file is an output regenerated from scratch, write complete content rather than appending:

```xml
<echo file="build/version.txt" encoding="UTF-8">${app.version}</echo>
```

Do not use `append="true"` for files regenerated completely on each build, unless the true intent is an accumulated log. For logs, use build-number-based filenames or delete old logs before starting to avoid mixing multiple runs.

### Do not use timestamp markers as an unconditional side effect

The `<touch>` task updates file timestamps. If a marker target is touched on every run, timestamp-dependent steps may always appear in need of re-running. Update markers only after output-generating tasks complete successfully and only when input state actually changed.

### Create a temporary file then replace the final output

For external programs that might write partial files before failing, instruct the program to write to a temporary file. Move the temporary file to the final name only after a successful exit code:

```xml
<target name="generate-config">
    <delete file="build/app.properties.tmp"/>

    <exec executable="config-generator" failonerror="true">
        <arg value="--output"/>
        <arg value="build/app.properties.tmp"/>
    </exec>

    <move file="build/app.properties.tmp"
          tofile="build/app.properties"
          overwrite="true"/>
</target>
```

If the command fails, the final output file retains its previous version; the `<move>` task is not executed. Whether file replacement is atomic depends on the operating system and filesystem, but staging helps prevent an incomplete result file from taking the official name.

## 10. External Actions and Side Effects

The `<exec>` task invokes an external program. Ant cannot automatically know whether that program is idempotent. For example, `upload --file app.zip` might create a new release on every run; `append-log` might duplicate lines; `deploy` might create duplicate resources if the API does not support updates.

To make external commands safe to repeat:

- Prefer `replace`, `upsert`, `sync`, or `--overwrite` modes if supported by the tool and semantically appropriate.
- Use stable resource identifiers, such as version or artifact ID, so subsequent runs update the same object.
- Pass explicit output paths rather than relying on unspecified temporary directories.
- Check exit codes and mark completion only after the program exits successfully.
- If an operation can produce irreversible side effects, inspect current state before invoking or require idempotency-key support from the tool.
- Separate artifact creation from publish/deploy steps so creation can be re-run without duplicate publishing.

For instance, instead of calling upload on every build, check whether the artifact already exists in the release repository with a dedicated tool and upload only when that version is absent. If the repository supports uploading the same version with safe-overwrite semantics, use that mechanism and verify digests after upload.

## 11. Avoiding Stale Outputs and Omitted Dependencies

A build may repeat without errors yet still produce wrong artifacts if the freshness check's inputs are incomplete. For example, a JAR depends on:

- class files;
- resources;
- manifest;
- packaging configuration files;
- embedded dependency JARs;
- compiler options or environment variables affecting content.

If `<uptodate>` checks only class files, changes to the manifest or dependencies will not invalidate the up-to-date property. Include every input affecting the output in the dependency model or persist a configuration manifest for comparison.

Similarly, if a source is renamed, the old class may remain in the output directory. `javac` compiles the new file but does not necessarily delete the class corresponding to the deleted source. You can use clean compilation, a rebuilt dedicated output directory, or an explicitly mapped synchronization mechanism to remove stale files.

Do not rely on a single marker if the actual output consists of multiple files and the marker could persist even when part of the output was deleted. Freshness checks should confirm that all required outputs exist and are newer than relevant inputs.

## 12. Common Pitfalls and Fixes

1. **Assuming `depends` skips unchanged targets.** `depends` only orchestrates ordering and prerequisite relationships. Use incremental tasks or `<uptodate>` to decide whether outputs need regeneration.
2. **Re-running a target duplicates files.** Check whether the task uses `append`, generates random filenames, or calls creation APIs every time. Use stable output paths and appropriate replace/upsert operations.
3. **JAR is repackaged on every build.** Add a freshness check before `<jar>` or use a task with appropriate incremental behavior. Ensure all JAR inputs are checked.
4. **Old files still appear after deleting sources.** `<copy>` does not automatically delete stale destination files. Use `<sync>` with a dedicated destination directory or clean/rebuild outputs.
5. **`<uptodate>` misses changes.** Check timestamps, filesystem granularity, and input lists. If needed, use checksums or content manifests.
6. **Build misses manifest or configuration changes.** Add those configuration files to `srcfiles` or the dependency-tracking mechanism.
7. **Output is corrupted after a failed run.** Write files into staging or temporary names, then move to final locations only after the command succeeds.
8. **Marker reports up-to-date even though an output is missing.** Check existence of all required outputs; do not check only a single marker file if an artifact has multiple components.
9. **Using `<touch>` as a marker every time a target runs.** Continuously changing timestamps cause dependent steps to always appear stale. Update markers only after processing succeeds and when needed.
10. **Local machine build works while CI fails.** Check external dependencies, environment variables, timezone/clock, filesystem timestamps, and differences between clean workspaces and reused workspaces.

## 13. Process for Designing Re-runnable Tasks

When adding a new step to a build file, identify:

1. Which exact files, properties, dependencies, and environment variables are inputs.
2. Which files or side effects constitute final outputs, and whether paths are stable.
3. When re-run with identical inputs, whether the task overwrites, appends, duplicates, or alters external resources.
4. Whether the task has built-in incremental mechanisms or requires `<uptodate>`, `<dependset>`, or checksums.
5. Whether adding, deleting, or renaming inputs is reflected in the dependency model.
6. If the task fails partway through, whether old outputs remain intact and the next run can recover.
7. Whether a clean build is needed at a CI stage to catch stale outputs or omitted dependencies.
8. Whether the final result can be verified by checking files, checksums, or service state.

A task well designed for incremental builds can be re-run safely, recognizes when outputs are stale, and updates only affected parts. That makes builds faster, easier to recover after errors, and more reliable in CI.

## References

- [Apache Ant Manual — UpToDate Task](https://ant.apache.org/manual/Tasks/uptodate.html): checks time relationships between sources and targets, using properties to control targets.
- [Apache Ant Manual — DependSet Task](https://ant.apache.org/manual/Tasks/dependset.html): invalidates output groups when dependency sources are newer.
- [Apache Ant Manual — Javac Task](https://ant.apache.org/manual/Tasks/javac.html): compiles Java according to source/class output state.
- [Apache Ant Manual — Copy Task](https://ant.apache.org/manual/Tasks/copy.html): copies files, overwrites, and preserves timestamps.
- [Apache Ant Manual — Sync Task](https://ant.apache.org/manual/Tasks/sync.html): synchronizes directories and deletes destination files no longer in source.
- [Apache Ant Manual — Exec Task](https://ant.apache.org/manual/Tasks/exec.html): invokes external processes and manages command output.
