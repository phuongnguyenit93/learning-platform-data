# Choosing Clean Builds to Detect Stale Classes and Leftover Resources

Apache Ant supports incremental builds to shorten compilation time: the `<javac>` task can compile only source files that need updating, while resource-copying tasks usually process only files matching the current configuration. This is fast for daily development, but carries a risk: old outputs may remain in the build directory even after the corresponding source file has been deleted, renamed, or excluded.

A **clean build** starts by deleting outputs generated from previous builds and then recreating them from current sources. As a result, the build can detect leftover `.class` files, resources, auto-generated sources, or packaged files. This is an important step before releasing, when changing source set structure, or whenever incremental build results show signs of differing from a clean run.

## 1. Incremental Builds and Clean Builds

Incremental builds reuse existing outputs. For example, if only `Main.java` is edited, Ant can recompile just that file instead of recompiling the entire project. Clean builds delete old outputs first, then re-run the required steps.

| Characteristic | Incremental Build | Clean Build |
|---|---|---|
| Old outputs | Retained and reused when appropriate | Deleted before creating new outputs |
| Execution time | Usually faster | Usually slower because outputs must be regenerated |
| Classes from deleted sources | May remain in the classes directory | Gone if the classes directory is deleted and rebuilt properly |
| Resources removed from source | May remain in the destination resources directory | Removed when the output directory is recreated |
| Best suited for | Daily development loops | Consistency checks, CI, releases, and investigating stale outputs |

Ant does not automatically run a target named `clean` before every build. `clean` is a target defined by the buildfile. If a user runs `ant compile`, Ant executes only the `compile` target and its dependencies; whether outputs are deleted depends on the buildfile configuration.

## 2. Why Can Old Classes Remain After an Incremental Build?

Suppose a project initially has two classes:

```text
src/main/java/
└── com/example/
    ├── Main.java
    └── LegacyExporter.java
```

After compilation, the output directory has:

```text
build/classes/
└── com/example/
    ├── Main.class
    └── LegacyExporter.class
```

Later, the development team deletes `LegacyExporter.java` from source. If the compile target is simply re-run without deleting the classes directory, the old `LegacyExporter.class` can still remain. That `.class` file is no longer produced from current sources, yet it can still be found by the classloader if `build/classes` is on the classpath.

This can cause hard-to-diagnose situations:

- A deleted class still runs or gets loaded successfully by another class on a developer's machine.
- A new JAR inadvertently contains a class removed from source.
- A build on a clean machine fails because the old class does not exist there.
- A package or source root was renamed, yet bytecode under the old structure remains.

Not only top-level classes risk lingering. A single Java file can produce multiple class files, such as nested classes, anonymous classes, or inner classes. When source code changes and a nested class is removed, files like `Main$LegacyHandler.class` from a prior compilation can also remain if the output directory is not cleaned.

## 3. Stale Classes Caused by include/exclude Changes

Ant `<javac>` can restrict sources using `includes` and `excludes`:

```xml
<javac srcdir="src/main/java"
       destdir="build/classes"
       includeantruntime="false">
    <include name="**/*.java"/>
    <exclude name="**/experimental/**"/>
</javac>
```

Suppose a previous build compiled `src/main/java/com/example/experimental/Preview.java`. Later the buildfile adds the exclude `**/experimental/**`. From the new build onward, Ant no longer selects `Preview.java`; however, deselecting a source does not mean the task automatically deletes `Preview.class` already sitting in `destdir`.

Similarly, if `include` is changed from `**/*.java` to only `com/example/api/**/*.java`, classes outside the `api` package may remain behind. Therefore, when changing source sets or include/exclude patterns, a clean build is the clear way to guarantee the classes directory contains only outputs from the current source set.

## 4. Stale Resources Can Also Remain in the Output Directory

Builds often copy resources such as `.properties`, XML, JSON, templates, images, or configuration files from `src/main/resources` to an output directory. For example:

```xml
<copy todir="build/resources">
    <fileset dir="src/main/resources"/>
</copy>
```

The `copy` task places matching source files into the destination directory. If a source file is deleted or no longer matches the fileset, the destination file copied on an earlier run may still exist. Copying currently present files does not automatically mean synchronizing the entire contents of the destination directory.

Example:

```text
src/main/resources/
└── config/
    └── application.properties
```

On an earlier build, `src/main/resources/config/legacy.properties` also existed and was copied. After deleting that source file, `build/resources/config/legacy.properties` may still remain unless the destination directory is deleted or synchronized.

Stale resources can cause problems similar to stale classes: the application loads the wrong configuration, reads a removed template, or packages a file no longer managed in source.

## 5. A Basic `clean` Target

An Ant buildfile typically defines a `clean` target to delete regenerable output directories:

```xml
<project name="inventory-app" default="compile" basedir=".">

    <property name="build.dir" location="build"/>
    <property name="dist.dir" location="dist"/>

    <target name="clean" description="Remove generated build output">
        <delete dir="${build.dir}"/>
        <delete dir="${dist.dir}"/>
    </target>

    <target name="compile">
        <mkdir dir="${build.dir}/classes"/>
        <javac srcdir="src/main/java"
               destdir="${build.dir}/classes"
               includeantruntime="false"
               encoding="UTF-8"/>
    </target>

</project>
```

`<delete dir="..."/>` deletes the specified directory and its contents. Afterward, the compile target recreates the required directory with `<mkdir>`.

Delete only output directories that the project owns and can regenerate, such as `build/`, `dist/`, or generated-output directories. Never place source directories, user input directories, or configuration directories that must be preserved into the clean list.

If a project has multiple separate output directories, declare and delete each one. For instance, `build/classes`, `build/resources`, `build/generated-sources`, `build/test-classes`, and `build/reports` can be organized under a shared `build.dir` to keep the clean target simple.

## 6. Organizing Output Directories for Easy Cleaning

Clean builds are safer and more predictable when all generated outputs reside under one or a few clearly established directories.

```text
project/
├── build.xml
├── src/
│   ├── main/java/
│   ├── main/resources/
│   └── test/java/
├── build/
│   ├── classes/
│   ├── resources/
│   ├── test-classes/
│   ├── generated-sources/
│   └── reports/
└── dist/
```

Useful principles:

- Do not compile `.class` files directly into source directories.
- Do not write processed resources over original resources.
- Place generated sources and generated resources in dedicated output directories.
- Keep test outputs separate from main outputs if they have different lifecycles.
- Use properties such as `build.dir`, `classes.dir`, and `resources.dir` so targets reference a single consistent structure.
- The clean target should delete only directories identified as regenerable outputs.

Example properties:

```xml
<property name="build.dir" location="build"/>
<property name="classes.dir" location="${build.dir}/classes"/>
<property name="resources.out" location="${build.dir}/resources"/>
<property name="test.classes.dir" location="${build.dir}/test-classes"/>
<property name="generated.dir" location="${build.dir}/generated-sources"/>
<property name="reports.dir" location="${build.dir}/reports"/>
<property name="dist.dir" location="dist"/>
```

When all outputs are grouped by convention, a single command deleting `build.dir` clears most stale build state.

## 7. Creating a `clean-build` Target

A dedicated target can be defined to run clean before a full build:

```xml
<target name="clean-build"
        depends="clean,compile,process-resources,package"
        description="Run a complete build from clean output"/>
```

Ant executes dependencies in the order listed, while respecting each target's own dependencies. Because `clean` precedes `compile`, `process-resources`, and `package`, output-generating steps run after old directories have been deleted.

You can invoke the target:

```sh
ant clean-build
```

Or run targets sequentially from the command line:

```sh
ant clean compile process-resources package
```

The `clean-build` target gives teams and CI a clear target name for a clean build. Avoid adding `clean` as a dependency of every compile target if you want to keep incremental build benefits during development.

## 8. Buildfile Example with compile, process-resources, and package

The following example separates classes, resources, and JAR creation into distinct steps. The `clean-build` target deletes outputs and then rebuilds everything:

```xml
<project name="inventory-app" default="compile" basedir=".">

    <property name="build.dir" location="build"/>
    <property name="classes.dir" location="${build.dir}/classes"/>
    <property name="resources.out" location="${build.dir}/resources"/>
    <property name="dist.dir" location="dist"/>
    <property name="app.jar" location="${dist.dir}/inventory-app.jar"/>

    <path id="compile.classpath">
        <fileset dir="lib" includes="*.jar"/>
    </path>

    <target name="clean" description="Delete generated output">
        <delete dir="${build.dir}"/>
        <delete dir="${dist.dir}"/>
    </target>

    <target name="compile">
        <mkdir dir="${classes.dir}"/>
        <javac srcdir="src/main/java"
               destdir="${classes.dir}"
               includeantruntime="false"
               encoding="UTF-8">
            <classpath refid="compile.classpath"/>
        </javac>
    </target>

    <target name="process-resources">
        <delete dir="${resources.out}"/>
        <mkdir dir="${resources.out}"/>
        <copy todir="${resources.out}">
            <fileset dir="src/main/resources"/>
        </copy>
    </target>

    <target name="package" depends="compile,process-resources">
        <mkdir dir="${dist.dir}"/>
        <delete file="${app.jar}" quiet="true"/>
        <jar destfile="${app.jar}">
            <fileset dir="${classes.dir}"/>
            <fileset dir="${resources.out}"/>
            <manifest>
                <attribute name="Main-Class" value="com.example.Main"/>
            </manifest>
        </jar>
    </target>

    <target name="clean-build"
            depends="clean,package"
            description="Create the application from clean output"/>

</project>
```

In this example:

- `clean` deletes the entire `build` and `dist` directories.
- `compile` compiles Java code into `build/classes`.
- `process-resources` deletes old resource outputs and then copies current sources again.
- `package` recreates the JAR from the newly produced classes and resources.
- `clean-build` runs `clean` before `package`; `package`'s dependencies continue running `compile` and `process-resources`.

Deleting `resources.out` separately inside `process-resources` also ensures that target can run standalone after resource sources change. To preserve incremental copying, an appropriate synchronization strategy can be used, provided there is a way to remove destination files that no longer have matching sources.

## 9. Why Are Clean Builds Important When Deleting or Renaming Classes?

A concrete example:

Initially the project has:

```text
src/main/java/com/example/
├── Main.java
└── OldService.java
```

After compiling:

```text
build/classes/com/example/
├── Main.class
└── OldService.class
```

After refactoring, `OldService.java` is deleted and functionality moves to `NewService.java`. If only incremental compile is run, the output can become:

```text
build/classes/com/example/
├── Main.class
├── OldService.class
└── NewService.class
```

When running `ant clean-build`, the old classes directory is deleted. The compiler creates classes only from the remaining sources:

```text
build/classes/com/example/
├── Main.class
└── NewService.class
```

The clean result shows that `OldService.class` is no longer produced. This is especially important when the `package` target pulls the entire contents of `build/classes` into the JAR.

## 10. Detecting Stale Resources After Changing a Source Set

Like Java classes, resource outputs can retain files deleted from source or excluded by patterns.

Example source resources:

```text
src/main/resources/
├── application.properties
└── templates/
    └── legacy-email.html
```

After deleting `legacy-email.html`, a normal copy does not necessarily remove the old destination copy. If `package` uses all of `build/resources`, the new JAR may still contain the removed template.

One approach is deleting resource outputs before copying:

```xml
<target name="process-resources">
    <delete dir="build/resources"/>
    <mkdir dir="build/resources"/>
    <copy todir="build/resources">
        <fileset dir="src/main/resources">
            <include name="**/*"/>
            <exclude name="**/local/**"/>
        </fileset>
    </copy>
</target>
```

When source resources or includes/excludes change, the new output contains only currently selected files. If the destination directory holds user-generated data or files not regenerated from source, do not delete that entire directory; separate preserved data from regenerable output directories.

## 11. Auto-Generated Classes and Resources

Some builds generate Java code or resources from schemas, WSDL, OpenAPI, database models, templates, or configuration files. Auto-generated outputs can also become stale when generator inputs change.

Example source-generation target:

```xml
<property name="generated.src.dir" location="build/generated-sources"/>

<target name="generate-sources">
    <delete dir="${generated.src.dir}"/>
    <mkdir dir="${generated.src.dir}"/>
    <!-- Invoke generator to write new .java files into generated.src.dir. -->
</target>

<target name="compile" depends="generate-sources">
    <mkdir dir="build/classes"/>
    <javac destdir="build/classes"
           includeantruntime="false">
        <src path="src/main/java"/>
        <src path="${generated.src.dir}"/>
    </javac>
</target>
```

Deleting generated outputs before running the generator removes files generated in earlier versions that are no longer produced on the current run. Without cleaning, old generated sources may continue to be compiled even after schemas or generator configurations changed.

Do not delete directories containing schemas, OpenAPI files, or generator inputs. Only delete the output directory dedicated to generated results.

## 12. Classpath or Compiler Changes May Require a Clean Build

Incremental builds typically rely on source file information and modification times to decide recompilation. Several build environment changes do not manifest as content edits inside individual `.java` files, for example:

- Upgrading or switching the JDK/compiler version.
- Changing `source`, `target`, or `release`.
- Changing annotation processors or generators.
- Replacing a JAR on the compile classpath with a different version.
- Changing compiler arguments or encoding.
- Changing source roots, includes/excludes, or module configuration.

Depending on the compiler and Ant configuration, these changes do not always cause all affected classes to be recompiled as desired. A clean build regenerates bytecode under the current configuration and is a straightforward way to eliminate effects from outputs produced by a prior environment.

For example, if changing the JDK release:

```xml
<javac srcdir="src/main/java"
       destdir="build/classes"
       release="21"
       includeantruntime="false"/>
```

After switching from an older release to `21`, run a clean build at least once to ensure all outputs are produced under the new configuration. This also applies when changing dependencies that affect APIs against which source code compiles.

## 13. Clean Builds Before Packaging and Releasing

JARs are usually built from a classes directory or a staging directory. If those directories still contain stale files, release artifacts can include content that no longer exists in source.

Package example:

```xml
<jar destfile="dist/application.jar" basedir="build/classes"/>
```

If `build/classes` still contains `LegacyService.class`, the JAR task can pack that class into the archive. A clean build before packaging reduces the risk of releasing stale classes.

A release workflow can run:

```sh
ant clean-build
```

Then inspect the archive:

```sh
jar tf dist/application.jar
```

If an artifact contains multiple kinds of outputs such as classes, resources, generated metadata, and libraries, ensure each staging directory is also recreated or properly synchronized before packaging.

## 14. Using Clean Builds in CI

CI often runs on a fresh workspace or a reused workspace depending on agent configuration. If an agent reuses a workspace, outputs from a previous build may remain. Therefore, the pipeline should specify cleaning explicitly.

Example:

```sh
ant clean-build test package
```

Or if `clean-build` already includes `package`:

```sh
ant clean-build test
```

Do not run both redundantly if `clean-build` already builds the artifact and `package` repeats the same work unnecessarily. Define clear target dependencies so CI does not accidentally run `package` before `clean` or repeat expensive steps without reason.

Some pipelines use a fresh workspace per job; in that case, stale-output risk is lower. Even so, a `clean` target remains valuable because it clarifies the workflow and allows running the exact same process on developer machines, CI, and release environments.

## 15. Do Not Clean on Every Build

Clean builds have a cost because they recompile and regenerate all outputs. In large projects, running clean before every compile target eliminates the benefits of incremental builds.

A sensible organization is providing both paths:

```xml
<target name="compile">
    <!-- Incremental compile -->
</target>

<target name="clean-build" depends="clean,package"/>
```

During the development loop, developers can run:

```sh
ant compile
```

When verifying clean outputs or preparing a release:

```sh
ant clean-build
```

When suspecting a stale class or resource, you can run clean and rebuild to determine whether the issue comes from stale outputs. If the error disappears after cleaning, review incremental targets and output management rather than treating clean as a permanent workaround.

## 16. Inspecting Outputs to Identify Stale Classes and Stale Resources

Clean builds are one way to remove stale outputs; inspecting directories and archives also helps identify which files are being produced.

### Listing classes inside a JAR

```sh
jar tf dist/application.jar
```

Look for classes no longer in source or packages that were renamed. Entry lists can be compared against the current source set if the project has helper scripts.

### Listing outputs on Windows PowerShell

```powershell
Get-ChildItem -Recurse -File build\classes
Get-ChildItem -Recurse -File build\resources
```

### Listing outputs on Linux/macOS

```sh
find build/classes -type f
find build/resources -type f
```

If outputs were produced in an older workspace, inspect modification times and relative file paths. A class whose name corresponds to a deleted source is a sign to investigate, though not every class file shares a direct one-to-one name with a `.java` file: inner classes and generated classes can have distinct names.

## 17. Clean Targets for Multi-Module Projects

In multi-module projects, each module may have its own output directory:

```text
project/
├── build.xml
├── core/
│   ├── build.xml
│   └── build/
├── web/
│   ├── build.xml
│   └── build/
└── integration-tests/
    ├── build.xml
    └── build/
```

The parent project can invoke each sub-build's clean target:

```xml
<target name="clean-all">
    <ant antfile="build.xml" dir="core" target="clean" inheritAll="false"/>
    <ant antfile="build.xml" dir="web" target="clean" inheritAll="false"/>
    <ant antfile="build.xml" dir="integration-tests" target="clean" inheritAll="false"/>
</target>
```

Each module is responsible for deleting its own outputs. This frees the parent project from needing to know every intermediate directory inside each module. If `<import>` is used instead of sub-builds, remember imported targets run in the main project and are affected by the main project's `basedir`.

When cleaning multiple modules, clearly define shared outputs. Do not let two modules write to the same directory and have one module delete that directory while the other module still needs it.

## 18. Common Pitfalls

| Symptom | Common Cause | Resolution |
|---|---|---|
| Class deleted from source still appears in JAR | Old `.class` remained in `destdir` and `package` takes the whole classes directory | Run a clean build or manage outputs from recreated source sets |
| Old inner class is still loaded | `Outer$OldInner.class` remained from an earlier compilation | Delete the classes directory before recompiling |
| Deleted resource still appears in JAR | `copy` task does not delete destination files lacking sources | Delete resource output before copying or use controlled synchronization |
| Class from excluded package still appears | Exclude only stops selecting sources, it does not delete old outputs | Clean `destdir` when source selection changes |
| Developer machine builds succeed while CI fails | Developer has accidental leftover helper classes; CI starts from clean output | Run a clean build and fix the genuinely missing dependencies/sources |
| JDK changed yet bytecode is inconsistent | Old outputs were created by prior compiler/options | Clean then compile with the new JDK and options |
| Old generated sources still get compiled | Generator does not delete obsolete output files | Delete generated outputs before running the generator |
| Clean target deletes wrong data | Outputs and inputs share a directory or property is misconfigured | Separate output directories from sources/data and delete only defined paths |
| Clean build takes too long | `clean` target was added to every compile or package | Separate incremental and `clean-build` targets; clean only when needed |
| JAR still contains old entries even though classes are clean | Stale archive or staging resources remained, or `package` did not recreate the archive | Delete target JAR and recreate staging/output before packaging |

## 19. Checklist for Choosing a Clean Build

- [ ] Were source roots, packages, includes, or excludes changed?
- [ ] Were classes, inner classes, or generated sources deleted or renamed?
- [ ] Were resources, templates, or configuration files deleted or renamed?
- [ ] Were the JDK, compiler options, classpath, or annotation processors changed?
- [ ] Are there signs of stale classes/resources remaining in outputs or JARs?
- [ ] Are output directories separated from sources and data that must be kept?
- [ ] Does the `clean` target delete only regenerable outputs?
- [ ] Does the `clean-build` target ensure clean runs before compile, resource processing, and packaging?
- [ ] Does CI or the release workflow have a path running from clean outputs?
- [ ] Were JAR contents and resource directories inspected after a clean build when needed?

A clean build is a way to regenerate outputs from current sources instead of continuing to use leftovers from previous runs. In Ant, define a `clean` target to delete regenerable outputs, organize separate classes/resources/generated directories, and create a `clean-build` target that runs clean before compiling, processing resources, and packaging. Use incremental builds for fast iteration; use clean builds when changing source sets, compiler environments, preparing releases, or verifying that artifacts contain no stale classes and resources.
