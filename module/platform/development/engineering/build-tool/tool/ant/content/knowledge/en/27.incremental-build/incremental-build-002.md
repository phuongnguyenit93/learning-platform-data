# Timestamp Comparison and Up-to-Date Checks

Apache Ant often uses the last-modified timestamp to decide whether an output needs to be regenerated. If a source file is newer than the target file, the output is considered stale; if the target file exists and is not older than the relevant sources, the work can be skipped.

This mechanism is the foundation of incremental builds. Instead of compiling or regenerating everything on every run, Ant only processes inputs identified as changed according to the task's timestamp rules.

Two mechanisms must be clearly understood:

- **Timestamp comparison:** comparing the modification times of source files and target files.
- **Up-to-date check:** checking whether an output already exists and is still fresh relative to the declared inputs; if it is still fresh, the build can skip the regeneration step.

Ant provides the `<uptodate>` task to perform this check, and many tasks such as `<javac>` use timestamps internally to select files to process. The timestamp mechanism is fast and simple, but it is not a content comparison: it does not automatically detect every change in dependencies, compiler options, or file contents if timestamps do not reflect those changes.

## 1. What Is a File Timestamp?

The operating system stores the last-modified time for each file. Ant can read this time and compare between source and output.

Example:

~~~text
src/Guide.xml           modified: 10:15
build/Guide.html        modified: 10:10
~~~

The source is newer than the output, so the HTML page may be outdated and need regeneration.

Another case:

~~~text
src/Guide.xml           modified: 10:15
build/Guide.html        modified: 10:20
~~~

The output is not older than the source, so by a simple timestamp comparison it is considered up to date.

The commonly used comparison rules are:

| Status | Conclusion |
|---|---|
| Target file does not exist | Out-of-date; output must be generated |
| Source is newer than target | Out-of-date; reprocessing needed |
| Target is newer than source | Up-to-date by timestamp |
| Source and target have equal timestamps | No source is newer; typically considered up-to-date |

Importantly, a timestamp is only an indirect indicator of change. Ant does not read and compare every byte of two files during a normal up-to-date check.

## 2. How Does an Incremental Build Work?

An incremental build typically follows these steps:

1. Identify the sources and corresponding outputs.
2. Check whether the output exists.
3. Compare timestamps of the sources and outputs.
4. Run the compiler or generator only for parts that need updating.
5. Keep outputs that are still up to date.

Example with Java:

~~~text
src/main/java/com/example/App.java
                 |
                 v
build/classes/com/example/App.class
~~~

If `App.java` is newer than `App.class`, Ant includes that source in the compilation pass. If `.class` does not exist yet, the source also needs to be compiled. If `.class` is newer than or equal to the source, Ant can skip that source.

The main benefit is reducing build time when only a small portion of sources changes. The larger the project, the more valuable it is to avoid recompiling unchanged modules or files.

However, an incremental build is only accurate within the scope of inputs and relationships known to the task. If the classpath, compiler version, compiler flags, or configuration files change while source timestamps remain unchanged, a task relying mainly on source timestamps may not automatically recognize the need to rebuild.

## 3. Using `<uptodate>` with One Source and One Target

The `<uptodate>` task checks a single source file against a single target file. If the target exists and is not older than the source, the task sets the specified property.

~~~xml
<uptodate property="page.current"
          srcfile="src/docs/index.xml"
          targetfile="build/docs/index.html"/>
~~~

In this example:

- `property` is the property name set when the target is up to date.
- `srcfile` is the source file to track.
- `targetfile` is the output file to check.

If `build/docs/index.html` does not exist or is older than `src/docs/index.xml`, the `page.current` property is not set. If the target exists and is not older than the source, Ant sets `page.current`.

This property can be used to control a target:

~~~xml
<target name="check-page">
    <uptodate property="page.current"
              srcfile="src/docs/index.xml"
              targetfile="build/docs/index.html"/>
</target>

<target name="generate-page" depends="check-page" unless="page.current">
    <mkdir dir="build/docs"/>
    <xslt in="src/docs/index.xml"
          out="build/docs/index.html"
          style="src/xsl/docs.xsl"/>
</target>
~~~

When `page.current` is set, the `generate-page` target is skipped. If the property is not set, the target runs and regenerates the HTML.

Note: `unless` checks whether a property exists, not whether its string value is `true` or `false`. Because `<uptodate>` only sets the property when up to date, this pattern works properly. If you manually set the property to the string `false`, it is still considered to exist, and a target with `unless="page.current"` will still be skipped.

## 4. Checking Multiple Sources Producing One Output

An aggregate output may depend on multiple source files. For example, an HTML table-of-contents page generated from multiple XML documents. In that case, the output is only up to date if no source is newer than the target.

~~~xml
<uptodate property="docs.index.current"
          targetfile="build/docs/index.html">
    <srcfiles dir="src/docs">
        <include name="**/*.xml"/>
        <exclude name="**/draft/**"/>
    </srcfiles>
</uptodate>
~~~

`<srcfiles>` selects the set of sources to compare. In this example, Ant inspects all XML files under `src/docs`, excluding content in the `draft` directory.

If any source is newer than `build/docs/index.html`, the `docs.index.current` property is not set and the table-of-contents page must be regenerated. If the target exists and is not older than any selected source, the property is set.

A complete pipeline:

~~~xml
<property name="docs.src.dir" location="src/docs"/>
<property name="docs.out.dir" location="build/docs"/>

<target name="check-docs-index">
    <uptodate property="docs.index.current"
              targetfile="${docs.out.dir}/index.html">
        <srcfiles dir="${docs.src.dir}">
            <include name="**/*.xml"/>
            <exclude name="**/draft/**"/>
        </srcfiles>
    </uptodate>
</target>

<target name="generate-docs-index"
        depends="check-docs-index"
        unless="docs.index.current">
    <mkdir dir="${docs.out.dir}"/>
    <xslt basedir="${docs.src.dir}"
          destdir="${docs.out.dir}"
          includes="**/*.xml"
          excludes="**/draft/**"
          style="src/xsl/docs-index.xsl"
          extension=".html"/>
</target>
~~~

In a real example, the stylesheet and output structure must match the goal of generating the index. If a task produces multiple separate pages, clearly define the source-to-target mapping; a single aggregate target is only appropriate when all sources jointly determine the generation of one shared output.

## 5. Pairwise File Checking and Mapping Multiple Outputs

When each source produces a separate target, each corresponding pair must be compared. For example:

~~~text
src/docs/intro.xml       -> build/docs/intro.html
src/docs/install.xml     -> build/docs/install.html
src/docs/reference.xml   -> build/docs/reference.html
~~~

You can use `<uptodate>` with a source set and a mapper to determine the corresponding target names:

~~~xml
<uptodate property="all.pages.current">
    <srcfiles dir="src/docs">
        <include name="**/*.xml"/>
    </srcfiles>
    <mapper type="glob" from="*.xml" to="*.html"/>
</uptodate>
~~~

The mapper transforms source file names into corresponding target file names. When using a mapper, ensure the mapped paths match the actual output structure. If outputs reside in another directory, the mapping must include or be configured to compare the exact destination locations in the manner supported by the task.

For complex pipelines, checks can be split by directory/module or delegated to a generator task with its own incremental mechanism. Avoid using a single generic check if sources produce multiple groups of outputs with different mapping rules.

## 6. How Do Target `if` and `unless` Check Properties?

The `if` and `unless` attributes of `<target>` check whether a property is set:

- `if="some.property"`: the target runs only when the property exists.
- `unless="some.property"`: the target runs only when the property does not exist.

They do not automatically parse property content as a boolean. For example:

~~~xml
<property name="ready" value="false"/>

<target name="publish" if="ready">
    <echo message="Publishing"/>
</target>
~~~

The `publish` target still runs because the `ready` property exists, even though its value is the string `false`.

With `<uptodate>`, the appropriate pattern is to set the property only when up to date:

~~~xml
<uptodate property="artifact.current"
          srcfile="src/input.xml"
          targetfile="build/output.html"/>

<target name="generate" unless="artifact.current">
    <!-- Generate output only when it is stale. -->
</target>
~~~

There is no need to set `artifact.current` to `false` when the target is stale. Leaving the property unset is sufficient for `unless`.

## 7. When Target Conditions Are Checked and `depends` Ordering

Ant executes dependent targets before the current target. A target's `if`/`unless` condition is evaluated when that target's turn to execute arrives, after its dependencies have already run.

Therefore, if a `generate` target depends on a `check` target, the up-to-date property must be determined inside `check`:

~~~xml
<target name="check-output">
    <uptodate property="output.current"
              srcfile="src/data.xml"
              targetfile="build/data.json"/>
</target>

<target name="generate-output"
        depends="check-output"
        unless="output.current">
    <java classname="com.example.GenerateJson" fork="true">
        <arg value="src/data.xml"/>
        <arg value="build/data.json"/>
    </java>
</target>
~~~

If the `<uptodate>` task is placed inside the very target that has `unless`, Ant must decide whether to run the target before the tasks inside the target execute. Since the property is not set yet, the target runs; then the task checks timestamps, which is too late for the `unless` condition to prevent the remaining tasks in the same target from running.

Hence, separating into a check target and an execution target is a clear pattern. Also remember that a target's dependencies still run even if that target itself is skipped by `if` or `unless`.

## 8. How Does `<available>` Differ from `<uptodate>`?

`<available>` checks whether a resource exists. It does not compare modification times.

Example:

~~~xml
<available file="build/docs/index.html"
           type="file"
           property="index.exists"/>
~~~

The `index.exists` property is set if the file exists. An old file from a previous build still satisfies this condition.

`<uptodate>` checks the relative state between source and target:

~~~xml
<uptodate property="index.current"
          srcfile="src/docs/index.xml"
          targetfile="build/docs/index.html"/>
~~~

| Task | Question Answered | Does Not Check |
|---|---|---|
| `<available>` | Does the file/directory exist? | Whether the file is newer than the source |
| `<uptodate>` | Does the output exist and is it not older than the declared sources? | Whether the byte content matches a fresh result |

Both can be used when logic needs to distinguish a nonexistent file from an existing but stale file. However, if you only need to decide whether to regenerate an output, `<uptodate>` is usually sufficient.

## 9. Incremental Compilation of `<javac>`

Ant's `<javac>` task has a mechanism to select sources to compile based on the corresponding outputs in `destdir`. Ant compares source timestamps with target class files; sources that are newer or lack a corresponding class file are passed to the compiler.

Example:

~~~xml
<target name="compile">
    <mkdir dir="build/classes"/>
    <javac srcdir="src/main/java"
           destdir="build/classes"
           encoding="UTF-8"
           includeantruntime="false"/>
</target>
~~~

For source `src/main/java/com/example/App.java`, the corresponding output is `build/classes/com/example/App.class`. If the class file does not exist yet or the source is newer than the class, Ant selects that source for compilation.

### 9.1. Not Every Change Causes Sources to Be Recompiled

The source-selection mechanism of `<javac>` relies primarily on timestamps and source-to-class relationships. Several important changes do not necessarily make source files newer than class files:

- A JAR on the compile classpath is replaced with another version.
- The JDK/compiler version changes.
- `source`, `target`, `release`, encoding, or compilerarg changes.
- An annotation processor or processor configuration changes.
- A configuration file used to generate sources changes, while the generated sources retain old timestamps.
- A superclass or external API changes without dependent source timestamps reflecting it.

In these cases, incremental builds may keep `.class` files compiled under the old configuration. If a change affects bytecode or output correctness, delete the old outputs and recompile, or create a stamp/input-marker mechanism to represent configuration inputs.

### 9.2. Deleted Source Files Do Not Automatically Remove Old Classes

If `OldService.java` is deleted from `src`, the old `OldService.class` file in `build/classes` may still remain. `<javac>` is not a complete synchronization tool between the source tree and the class output tree.

A clean build deletes the output directory before compiling:

~~~xml
<target name="clean">
    <delete dir="build/classes"/>
</target>

<target name="compile-clean" depends="clean,compile"/>
~~~

In real projects, the clean target should delete only directories produced by the build. Do not delete directories containing sources or user data.

## 10. Timestamp Comparison Is Not a Content Hash

A timestamp check only looks at modification times. It does not read the entire content to compute a checksum.

For example, if a source file is modified but its timestamp is preserved or set back to an earlier time, Ant may still treat the output as up to date. Conversely, merely touching the timestamp without changing content can cause Ant to reprocess the file.

| Change | Possible Outcome with Timestamp Check |
|---|---|
| Content changes and timestamp is newer | Detected as stale |
| Content unchanged but timestamp is newer | May rebuild unnecessarily |
| Content changes but timestamp preserved | May miss the change |
| Content changes but timestamp is older than output | May be treated as up to date |
| Target file deleted | Detected that target does not exist and must be regenerated |

If exact content checking is needed, a checksum/content-hash mechanism or a build tool with deeper input tracking is required. Ant core can invoke scripts or custom tasks to compute hashes, but `<uptodate>` itself is not a content-based incremental engine.

## 11. Timestamp Accuracy Issues

Timestamps can produce unexpected results in certain environments:

- **Filesystem granularity:** some filesystems or storage tools only retain timestamps at one-second resolution or coarser. Two writes close together may receive the same timestamp.
- **Clock skew:** the clocks of the build machine, file server, or network filesystem may drift apart. A newly updated source may carry a timestamp no greater than the target's.
- **Copy/archive:** some copy or extraction operations preserve original timestamps; content is replaced while mtime stays unchanged.
- **Generated files:** a generator may write outputs while setting timestamps based on sources or a custom rule.
- **Future timestamps:** a file with an mtime in the future may continuously appear newer than outputs until subsequent builds pass that point in time.

Ant provides a `granularity` attribute on some file-handling tasks like `<copy>` to account for filesystem timestamp resolution when comparing source and destination. The appropriate value depends on the environment; do not set a large interval without understanding its impact, as real changes could be skipped.

To reduce risk:

- Use filesystems and synchronized clocks on CI.
- Avoid changing file contents while preserving timestamps if the build relies on mtime.
- Standardize how dependencies and sources are extracted/copied so timestamps have consistent meaning.
- Use clean builds after changing the compiler, classpath, or critical configuration.
- Use checksums when exact content change detection is needed.

## 12. Using `<copy>` with Timestamps

The `<copy>` task can also skip destination files if they are already newer than the source, rather than overwriting every time.

Example:

~~~xml
<copy todir="build/resources">
    <fileset dir="src/main/resources">
        <include name="**/*"/>
    </fileset>
</copy>
~~~

By default, Ant only copies when the source is newer than the destination or the destination does not exist, unless configuration such as `overwrite` forces overwriting. As a result, unchanged resources can be left intact.

Related attributes:

- `overwrite`: forces overwriting the destination file even if the destination is newer.
- `preservelastmodified`: preserves the source modification timestamp on the destination file after copying.
- `granularity`: adjusts the timestamp comparison threshold to match filesystem resolution.

Example:

~~~xml
<copy todir="build/resources"
      preservelastmodified="true"
      granularity="1000">
    <fileset dir="src/main/resources">
        <include name="**/*"/>
    </fileset>
</copy>
~~~

`preservelastmodified="true"` is useful when the destination file's timestamp needs to reflect the source timestamp, for instance so a subsequent incremental step does not artificially treat the freshly copied file as newer. `granularity` in the example is 1000 ms; use only a value suited to the actual environment.

If `overwrite="true"` is set, copy may re-run even when the destination is newer than the source. This is appropriate when content synchronization is required by a specific policy, but it forfeits incremental benefits and may overwrite a destination file with newer content.

## 13. Organizing Up-to-Date Checks for Multiple Outputs

A generator task may produce multiple files from a group of sources. Input/output relationships must be clearly defined:

~~~text
src/templates/a.xml  ---> build/generated/a.java
src/templates/b.xml  ---> build/generated/b.java
src/templates/c.xml  ---> build/generated/c.java
~~~

If all sources produce a single aggregate archive, the entire source set can be compared against that archive. If each source produces a separate file, check each pair or use a mapper matching the output structure.

An aggregate check may skip the whole group if the archive is newer than every source, but it does not reveal whether any individual output file is missing or stale. When a single target represents multiple outputs, deleting one sub-output may not make the target archive older. Therefore, do not rely on a single stamp file or aggregate archive as the sole proof if individual outputs must also exist.

A stamp file can be used to represent step completion, but only when the dependency graph and clean process ensure the stamp is always deleted whenever any critical input changes. Otherwise, an old stamp can mask missing outputs.

## 14. When Should a Clean Build Be Run?

Incremental builds provide speed, while clean builds verify the ability to reproduce all outputs from current inputs.

Run a clean build when:

- Changing the JDK, compiler, or Ant version.
- Changing compiler flags, encoding, or `--release`.
- Upgrading or replacing dependencies on the classpath.
- Changing annotation processors or code generators.
- Deleting or renaming sources/packages where old outputs might linger.
- Changing include/exclude rules or output structure.
- Investigating a bug that only appears on one machine or after several incremental builds.
- Preparing important release artifacts.

A composite target can be defined:

~~~xml
<target name="clean">
    <delete dir="build"/>
    <delete dir="dist"/>
</target>

<target name="clean-build" depends="clean,package"/>
~~~

In Ant, targets in `depends` are processed in dependency declaration order. Ensure `clean` actually runs before `package` in the composite target; if a more complex flow is needed, split into intermediate targets to express the order explicitly.

It is not necessary to clean before every compile during active development. Use incremental builds for fast iteration and clean builds at appropriate checkpoints, on CI, or for releases.

## 15. Common Errors in Up-to-Date Checks

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Task skips even though source content changed | Source timestamp is not newer than target | Check mtime; use clean or content hash if needed |
| Task re-runs even though content is unchanged | Source timestamp is newer than target | Review whether copy/generator touches timestamps |
| Output is missing but stamp is still up to date | Checking only an aggregate stamp, not individual outputs | Check individual targets or regenerate when sub-outputs are missing |
| `unless` does not work when property has value `false` | `unless` checks property existence, not boolean value | Set property only when condition holds or use an appropriate condition |
| `<uptodate>` never sets property | Target missing, source newer, or wrong path | Check `srcfile`, `targetfile`, FileSet, and basedir |
| `<uptodate>` reports up to date but output is wrong | Timestamps do not reflect content or secondary inputs were undeclared | Declare all inputs, use clean or checksums |
| Javac does not recompile after changing JAR dependency | Source timestamps did not change | Delete classes output or use a marker for classpath/configuration |
| Old class still exists after deleting source | Javac does not synchronize output deletion | Clean output before compile or add a matching class cleanup step |
| Build differs across filesystems | Timestamp resolution / clock skew | Synchronize clocks, configure suitable granularity, verify with clean build |
| Copy overwrites newer file | `overwrite="true"` | Remove overwrite or redefine synchronization policy |

When investigating, print absolute paths and timestamps of sources/targets. You can use `<echo>` to confirm path properties, or inspect files with OS tools. Running the check target separately helps verify whether the up-to-date property is set before the generator runs.

## 16. Procedure for Debugging an Up-to-Date Check

A short sequence helps pinpoint the cause:

1. Confirm that source and target point to the right files.
2. Check whether the target exists.
3. Compare the modification time of each source against the target.
4. Confirm that the FileSet neither over-selects nor omits files.
5. Check the mapper if each source produces a separate target.
6. Check whether the property was already set earlier in the same project.
7. Confirm that the check target runs before the target with `if`/`unless`.
8. Check whether the target's dependencies run even when the target is skipped.
9. If timestamps are insufficient to describe inputs, add a dependency marker or run clean.

Verbose logging can be enabled:

~~~bash
ant -verbose generate-docs-index
ant -debug generate-docs-index
~~~

In a large project, you can create a diagnostic target that simply prints basedir, source paths, target paths, and property state. Avoid manually altering timestamps in CI as a long-term fix; fix the root cause preventing timestamps from reflecting real inputs.

## Conclusion

Ant uses timestamps to decide whether many tasks need to run again. `<uptodate>` sets a property when the target exists and is not older than the declared sources; targets can use `unless` to skip the output-generation step when that property exists. `<javac>` also uses timestamp comparison between sources and corresponding classes for incremental compilation. This mechanism is fast, but reliable only to the extent that inputs are declared and timestamps accurately reflect changes. Dependency changes, compiler options, deleted files, preserved timestamps, or low-resolution filesystems can lead to unexpected results. Separate check targets from output-generation targets, control properties and dependencies clearly, run clean builds at appropriate milestones, and consider checksums when content verification rather than just mtime is required.

## References

- [Apache Ant – UpToDate Task](https://ant.apache.org/manual/Tasks/uptodate.html)
- [Apache Ant – Javac Task](https://ant.apache.org/manual/Tasks/javac.html)
- [Apache Ant – Copy Task](https://ant.apache.org/manual/Tasks/copy.html)
- [Apache Ant – Targets and Buildfile Basics](https://ant.apache.org/manual/using.html)
