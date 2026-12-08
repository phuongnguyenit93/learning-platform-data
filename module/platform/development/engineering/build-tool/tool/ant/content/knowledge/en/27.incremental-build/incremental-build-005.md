# Limitations When Sources Are Deleted, Dependencies Change, or Configurations Change

Incremental builds help Apache Ant avoid repeating unnecessary work. For Java, the **javac** task typically compiles only sources without a corresponding class file or sources newer than their class file. For resources, the copy task can skip destination files that are already newer than the source. This approach saves time, but individual file timestamps do not describe the entire state of a project.

Three changes are especially prone to making incremental outputs stale:

1. **Sources are deleted or renamed**: old outputs may remain even though the source has disappeared.
2. **Dependencies change**: a consuming class may need recompilation even though its own source did not change.
3. **Build configuration changes**: compiler options, classpath, or processing arguments can change while source timestamps stay the same.

To make incremental builds reliable, you must identify the real inputs of each step, know which changes Ant detects automatically, and proactively invalidate outputs when changes fall outside the timestamp mechanism.

## 1. How Does Ant Decide Incremental Compilation?

The **javac** task scans the source tree and the destination tree. Under the normal mechanism, a Java file is added to the compilation list when:

- No corresponding class file is found.
- The corresponding class file is older than the source.

Example:

~~~xml
<javac srcdir="src/main/java"
       destdir="build/classes"
       includeantruntime="false"/>
~~~

With the structure:

~~~text
src/main/java/
└── com/example/
    ├── App.java
    └── Service.java

build/classes/
└── com/example/
    ├── App.class
    └── Service.class
~~~

If `Service.java` is newer than `Service.class`, Ant includes that source in the compilation run. If `App.class` is already newer than or equal to `App.java`, Ant can skip `App.java`.

This mechanism relies on **file names and timestamps**. Ant neither compares the full content of sources against classes nor infers every change in the build configuration.

Therefore, incremental javac answers the question: "Does this source file need compilation based on the state of the corresponding source/class pair?" It does not fully answer questions such as:

- When a source is deleted, how should old classes be cleaned up?
- Does another class depending on a newly modified API need recompilation?
- When compiler options have changed, are all existing classes still valid?
- When a JAR on the classpath is replaced or removed, what must be done?

## 2. Deleted Sources: Old Class Files Do Not Disappear Automatically

Suppose the first build has:

~~~text
src/main/java/com/example/
├── App.java
├── LegacyService.java
└── UserService.java
~~~

After compilation, the destination directory contains:

~~~text
build/classes/com/example/
├── App.class
├── LegacyService.class
└── UserService.class
~~~

Later, a developer deletes **LegacyService.java** because the feature was removed. When running javac next time, Ant scans the sources and no longer sees LegacyService.java. There is no corresponding source to include in the compilation list.

However, the old **LegacyService.class** still remains in the `build/classes` directory. The javac task does not treat the destination directory as a mirror that must stay strictly synchronized with the source tree; it does not automatically delete class files whose sources no longer exist.

Consequences can appear at the packaging step:

~~~xml
<jar destfile="dist/application.jar"
     basedir="build/classes"/>
~~~

The JAR may still contain `LegacyService.class`, even though the source was deleted from the repository. Old classes can cause confusion, leave unmaintained APIs in the artifact, or allow the runtime to load a class that should have been removed.

### Deleting the class directory before recompiling

The simplest and surest way to eliminate orphaned outputs is to clean the destination before compiling:

~~~xml
<target name="clean-classes">
    <delete dir="build/classes"/>
</target>

<target name="compile-clean" depends="clean-classes">
    <mkdir dir="build/classes"/>
    <javac srcdir="src/main/java"
           destdir="build/classes"
           includeantruntime="false"/>
</target>
~~~

This approach recompiles all sources but guarantees no old class files remain in the destination.

If you want incremental builds when no sources are deleted, you can keep the regular compile target and invoke clean when renaming/deleting classes. However, CI pipelines or important releases should include a periodic clean build path to verify the artifact is built from the exact current source set.

### When renaming sources

Renaming a class is effectively deleting the old source and adding a new source:

~~~text
Before:
LegacyService.java

After:
ModernService.java
~~~

Incremental javac can compile `ModernService.java` because the corresponding class does not exist yet, but `LegacyService.class` remains. Hence, renaming also requires cleaning old outputs or cleaning the module.

### Deleting generated sources

If sources are generated from schemas, templates, or annotation processors, deleting an input can render previously generated sources invalid. Clearly define which step owns each generated directory and clean it when inputs are removed.

Do not delete a shared generated directory if multiple targets or modules write to it. It is better to use a separate output directory per generator or per module, then clean that exact directory.

## 3. Deleted Resources and the sync Task

The orphaned output problem does not happen only with classes. The **copy** task typically copies new or modified files, but does not automatically delete destination files that no longer exist in the source.

Example:

~~~xml
<copy todir="build/resources">
    <fileset dir="src/main/resources"/>
</copy>
~~~

If the source had **config/old.properties** in a previous build, that file was copied to `build/resources`. After the source is deleted, the next copy has no file to copy, yet the old destination copy can still remain.

If the destination directory must mirror the current resource set, use the **sync** task:

~~~xml
<sync todir="build/resources">
    <fileset dir="src/main/resources"/>
</sync>
~~~

Sync synchronizes based on the selected resource set and removes destination files that no longer have a counterpart in the source set.

Use sync with a dedicated destination directory. If multiple different sources write into one destination directory, syncing from one source may delete files created by another source. Split destinations by module or resource type so cleanup scope is clear.

| Need | Handling |
|---|---|
| Only copy new or modified files | copy |
| Destination must mirror current source set exactly | sync |
| Delete all old classes before recompiling | delete destination then javac |
| Clean a generated directory owned by one target | delete that exact generated directory then run generator |

## 4. Changed Dependencies: Consuming Sources Are Not Necessarily Newer

A Java class may depend on another class's API. If the API changes, the consuming class's source may need recompilation even if that source itself was not edited.

Example:

~~~java
// Model.java
package com.example;

public class Model {
    public String getCode() {
        return "A";
    }
}
~~~

~~~java
// Service.java
package com.example;

public class Service {
    public String describe(Model model) {
        return model.getCode();
    }
}
~~~

Initially, `Service.class` is compiled against `Model`'s API. Later, `Model` changes its return type or method signature. `Model.java` is newer than `Model.class`, so javac recognizes `Model` needs recompilation.

However, `Service.java` did not change, and `Service.class` is still newer than `Service.java`. Simple timestamp checking does not necessarily include `Service.java` in the compilation pass, even though the consuming class may no longer be compatible with the new API.

This is why **source timestamps** must be distinguished from **class dependencies**.

### Using the depend task before javac

Ant's **depend** task analyzes class files to determine which classes depend on stale classes. When it detects an affected dependency, it deletes the class file of the consuming class. Then javac sees that the corresponding class file is missing and recompiles the source.

~~~xml
<depend srcdir="src/main/java"
        destdir="build/classes"
        cache="build/depend-cache"/>

<javac srcdir="src/main/java"
       destdir="build/classes"
       includeantruntime="false"/>
~~~

The order must be:

~~~text
Source or dependency changes
            |
            v
      depend analyzes
            |
            v
  Delete affected class files
            |
            v
       javac scans sources
            |
            v
  Compile sources lacking classes
~~~

The depend task does not compile sources. It only analyzes class relationships and invalidates class files that need to be regenerated.

### Transitive dependencies and closure

Suppose:

~~~text
A uses B
B uses C
~~~

When `C` changes, `depend` by default handles only direct relationships. Set **closure="true"** to consider transitive dependencies as well:

~~~xml
<depend srcdir="src/main/java"
        destdir="build/classes"
        cache="build/depend-cache"
        closure="true"/>
~~~

Closure can delete more classes and increase the number of sources needing recompilation. Enable it only when that coverage is needed; for many projects, direct relationships are often enough.

### Tracking JARs on the classpath

If application sources depend on an internal JAR built by another module, the depend task can accept a classpath to check dependencies against external classes and JARs:

~~~xml
<path id="project.api.path">
    <pathelement location="lib/company-api.jar"/>
</path>

<depend srcdir="src/main/java"
        destdir="build/classes"
        cache="build/depend-cache">
    <classpath refid="project.api.path"/>
</depend>

<javac srcdir="src/main/java"
       destdir="build/classes"
       includeantruntime="false">
    <classpath refid="project.api.path"/>
</javac>
~~~

When the JAR is updated and has a timestamp newer than consuming class files, `depend` can invalidate dependent classes so javac recompiles them.

Include in `depend`'s classpath only libraries that may change and need tracking. Analyzing every third-party library or JDK runtime can slow down the build without commensurate benefit.

## 5. Limitations of Dependency Analysis

The `depend` task is useful, but it is not a complete source analyzer. It reads references recorded in bytecode, not Java source code. Therefore, some changes may go undetected:

- The compiler optimizes away a class reference from bytecode.
- Non-public classes make associating class files with sources difficult.
- Changes to compile-time primitive constants that the compiler already inlined directly into the consuming class's bytecode.
- Dependencies not present in the source, destination, or classpath configured for `depend` to inspect.
- A JAR replaced with a timestamp not newer than consuming classes.
- A classpath entry removed or classpath order changed; `depend` cannot infer the full meaning of the new classpath configuration from current entries alone.

Compile-time constant example:

~~~java
public final class BuildFlags {
    public static final boolean DEBUG = false;
}
~~~

When another class uses `BuildFlags.DEBUG`, the compiler may inline the value `false` directly into bytecode. If the constant changes to `true`, the consuming class might no longer reference `BuildFlags` in bytecode. `depend` will not necessarily detect that the class needs recompilation.

For such critical changes, a clean build is the safe choice. Do not treat `depend` as an absolute guarantee that every API change or every dependency change will be detected.

## 6. Compiler Configuration Changes: Source Timestamps Are Not Enough

Suppose the initial build uses:

~~~xml
<javac srcdir="src/main/java"
       destdir="build/classes"
       source="11"
       target="11"
       debug="true"
       includeantruntime="false"/>
~~~

Later the configuration changes to:

~~~xml
<javac srcdir="src/main/java"
       destdir="build/classes"
       source="17"
       target="17"
       debug="false"
       includeantruntime="false"/>
~~~

Sources may not have changed, and old class files are still newer than sources. `javac`'s timestamp mechanism does not automatically treat changes to `source`, `target`, or `debug` attributes as a reason to recompile all sources.

Configuration changes that typically require output invalidation include:

- Compiler or JDK version.
- **source**, **target**, or **release**.
- **debug**, **debuglevel**, **deprecation**, and other compiler flags.
- Source encoding.
- Annotation processors or compiler arguments.
- Classpath, module path, or library ordering.
- Generator, filter, or resource-processing tool configuration.
- Properties determining the content of generated sources or resources.

If outputs are not cleaned, the classes directory may contain classes compiled with mixed configurations. This makes results unpredictable and can cause CI to differ from developer machines.

### Approach 1: clean when configuration changes

The most direct approach is deleting the classes directory before compiling whenever compiler options or toolchains change:

~~~xml
<target name="clean-classes">
    <delete dir="build/classes"/>
</target>

<target name="compile-clean" depends="clean-classes">
    <mkdir dir="build/classes"/>
    <javac srcdir="src/main/java"
           destdir="build/classes"
           source="17"
           target="17"
           debug="false"
           includeantruntime="false"/>
</target>
~~~

This approach is easy to understand and reliable, though it foregoes incremental compilation for that run.

### Approach 2: use separate output directories per configuration

If multiple configurations need to coexist, key values can be included in the output directory name:

~~~xml
<property name="java.release" value="17"/>
<property name="debug.info" value="false"/>
<property name="classes.dir"
          location="build/classes-java${java.release}-debug-${debug.info}"/>

<target name="compile">
    <mkdir dir="${classes.dir}"/>

    <javac srcdir="src/main/java"
           destdir="${classes.dir}"
           release="${java.release}"
           debug="${debug.info}"
           includeantruntime="false"/>
</target>
~~~

When `release` or `debug` changes, Ant uses a different destination. Classes from the old configuration are not mixed into the new output.

This suits multi-variant builds, but the directory name must include every critical configuration setting. If the classpath, compiler version, or annotation processor changes without the directory name reflecting it, stale outputs can still be wrongly reused.

### Approach 3: track configuration files with uptodate and a stamp

The **uptodate** task can compare timestamps of configuration files against a marker file. If configuration files are newer than the marker, the build deletes old classes before compiling.

Example:

~~~xml
<property name="src.dir" location="src/main/java"/>
<property name="classes.dir" location="build/classes"/>
<property name="build.dir" location="build"/>
<property name="compile.stamp" location="build/compile-config.stamp"/>

<target name="detect-compile-config">
    <uptodate property="compile.config.current"
              targetfile="${compile.stamp}">
        <srcfiles dir="${basedir}">
            <include name="build.xml"/>
            <include name="config/compiler.properties"/>
        </srcfiles>
    </uptodate>
</target>

<target name="invalidate-classes"
        depends="detect-compile-config"
        unless="compile.config.current">
    <delete dir="${classes.dir}"/>
    <delete file="${compile.stamp}"/>
</target>

<target name="compile" depends="invalidate-classes">
    <mkdir dir="${classes.dir}"/>

    <depend srcdir="${src.dir}"
            destdir="${classes.dir}"
            cache="${build.dir}/depend-cache"/>

    <javac srcdir="${src.dir}"
           destdir="${classes.dir}"
           includeantruntime="false"
           source="17"
           target="17"/>

    <!-- Only update stamp if javac completes successfully -->
    <touch file="${compile.stamp}"/>
</target>
~~~

How it works:

1. Target `detect-compile-config` compares `build.xml` and `compiler.properties` against the stamp.
2. If the stamp does not exist yet or configuration files are newer, property `compile.config.current` is not set.
3. Target `invalidate-classes` runs because the property is unset and deletes old classes.
4. Target `compile` runs `depend` then `javac`.
5. Only after `javac` completes successfully does `touch` update the stamp.

If configuration files have not changed and the stamp remains newer, `invalidate-classes` is skipped. `javac` continues using incremental checks, and `depend` handles class dependency changes it can detect.

**Limitation of the stamp approach:** `uptodate` compares declared files. It does not automatically detect property values passed directly on the command line such as changing `-Djava.release=17` to `-Djava.release=21` if no corresponding tracked file changes. Store build configuration in tracked files, encode configuration values into the output directory name, or explicitly clean when changing command-line properties.

## 7. Classpath Changes: Adding, Updating, and Removing Libraries

The classpath can change in several ways:

| Change | Risk to Incremental Build | Handling |
|---|---|---|
| Existing JAR updated with newer timestamp | Consuming classes may need recompilation | Declare the JAR in `depend`'s classpath |
| JAR replaced with new content while keeping old timestamp | `depend` may fail to notice the change | Clean or use an output/config fingerprint |
| New JAR added | Sources may resolve types against the new library | Include classpath changes in tracked configuration; clean if resolution may change |
| JAR removed from classpath | Old classes may still exist even though dependency was removed | Clean and recompile to detect missing-dependency errors |
| JAR order changed | Classes with identical names may be loaded from another source | Treat as a configuration change and invalidate outputs |
| JDK/compiler version changed | Classes may target different bytecode or APIs | Use separate outputs or clean |

The `depend` task can track classes/JARs declared in its classpath and invalidate consuming classes older than a dependency entry. However, it does not replace tracking the full classpath configuration. In particular, removing or reordering entries can change how the compiler resolves class names without any new input timestamp to compare.

## 8. Generator and Resource Processing Configuration Changes

An Ant build often has steps beyond `javac`:

~~~text
schema / template / config
          |
          v
     code generator
          |
          v
   generated Java source
          |
          v
        javac
          |
          v
     class files
          |
          v
       package
~~~

If generator templates or configurations change while generated sources do not receive updated timestamps, downstream steps may skip new inputs. Similarly, if filters or encoding of a resource copy step change, old destination files may not be rewritten if the task does not know configuration changed.

One way to organize this is placing generator outputs in a dedicated directory and deleting it before regenerating when templates/config change:

~~~xml
<target name="generate-sources">
    <delete dir="build/generated-sources"/>
    <mkdir dir="build/generated-sources"/>

    <!-- Invoke generator with current templates and config -->
</target>
~~~

For resources that must mirror sources exactly, use `sync` into a dedicated destination:

~~~xml
<target name="sync-resources">
    <sync todir="build/resources">
        <fileset dir="src/main/resources">
            <exclude name="local/**"/>
        </fileset>
    </sync>
</target>
~~~

When resource contents or selection rules change, ensure the destination is synchronized with the exact current input set. If encoding/filters change while source timestamps remain unchanged, force the resource-processing step to re-run by tracking configuration files or cleaning the destination.

## 9. Clean Builds and Incremental Builds Serve Different Purposes

A clean build deletes outputs and recreates them from scratch. An incremental build keeps old outputs and updates only parts Ant determines are necessary.

| Criterion | Incremental Build | Clean Build |
|---|---|---|
| Speed on small changes | Usually faster | Usually slower |
| Deleted sources | May leave old classes behind | Old outputs are deleted |
| Dependency changes | Requires `depend` and proper classpath configuration | Recompiles everything |
| Compiler options change | Requires explicit invalidation | Naturally applies to all outputs |
| Stale/orphaned outputs | May remain if not cleaned | Eliminated from destination |
| Reproducibility check | Insufficient if relying only on timestamps | Better test of a clean build process |

Cleaning before every developer build is unnecessary. However, there should be a clear clean target and a clean build run in CI or before releases to catch leftover stale state.

Example:

~~~xml
<target name="clean">
    <delete dir="build"/>
    <delete dir="dist"/>
</target>

<target name="compile">
    <!-- Incremental compilation -->
</target>

<target name="compile-clean" depends="clean,compile"/>
~~~

Can be invoked via:

~~~bash
ant compile
ant compile-clean
~~~

Note target dependency ordering in real builds: the `clean` target must finish before `compile`. If `compile` also depends on `prepare` or `generate-sources`, attach those dependencies to `compile` so both invocations follow the proper sequence.

## 10. build.xml Example: Combining depend, Configuration Tracking, and Resource Sync

The following example illustrates a Java module with class outputs, resource outputs, and tracked compiler configuration files:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="inventory" default="build" basedir=".">

    <property name="src.dir" location="src/main/java"/>
    <property name="resource.src" location="src/main/resources"/>
    <property name="build.dir" location="build"/>
    <property name="classes.dir" location="${build.dir}/classes"/>
    <property name="resources.dir" location="${build.dir}/resources"/>
    <property name="depend.cache" location="${build.dir}/depend-cache"/>
    <property name="compile.stamp" location="${build.dir}/compile-config.stamp"/>

    <path id="compile.path">
        <fileset dir="lib">
            <include name="*.jar"/>
        </fileset>
    </path>

    <target name="detect-config">
        <uptodate property="compile.config.current"
                  targetfile="${compile.stamp}">
            <srcfiles dir="${basedir}">
                <include name="build.xml"/>
                <include name="config/compiler.properties"/>
            </srcfiles>
        </uptodate>
    </target>

    <target name="invalidate-output"
            depends="detect-config"
            unless="compile.config.current">
        <delete dir="${classes.dir}"/>
        <delete file="${compile.stamp}"/>
    </target>

    <target name="prepare" depends="invalidate-output">
        <mkdir dir="${classes.dir}"/>
        <mkdir dir="${resources.dir}"/>
    </target>

    <target name="compile" depends="prepare">
        <depend srcdir="${src.dir}"
                destdir="${classes.dir}"
                cache="${depend.cache}">
            <classpath refid="compile.path"/>
        </depend>

        <javac srcdir="${src.dir}"
               destdir="${classes.dir}"
               includeantruntime="false"
               source="17"
               target="17">
            <classpath refid="compile.path"/>
        </javac>

        <touch file="${compile.stamp}"/>
    </target>

    <target name="resources" depends="prepare">
        <sync todir="${resources.dir}">
            <fileset dir="${resource.src}">
                <exclude name="local/**"/>
            </fileset>
        </sync>
    </target>

    <target name="build" depends="compile,resources">
        <echo message="Incremental build completed."/>
    </target>

    <target name="clean">
        <delete dir="${build.dir}"/>
        <delete dir="dist"/>
    </target>

</project>
~~~

In this example:

- **detect-config** checks whether compiler configuration files changed relative to the stamp.
- **invalidate-output** deletes classes when tracked configuration inputs change.
- **depend** invalidates consuming classes when tracked dependency classes/JARs change.
- **javac** compiles sources lacking classes or whose classes are older than sources.
- **touch** updates the stamp after `javac` succeeds.
- **sync** synchronizes resources and deletes destination resources no longer in the source.
- **clean** deletes all outputs to rebuild from scratch.

This is an illustrative skeleton. If the classpath varies by JAR files, record the library list or versions in a configuration file tracked by the stamp. If classpath entries are removed or reordered, explicitly invalidate outputs. If compiler properties are passed from the command line, record those values in tracked configuration or select destinations by configuration.

## 11. Signs That Incremental Outputs Are Stale

When an incremental build produces different results from a clean build, check these symptoms:

| Symptom | Likely Cause |
|---|---|
| Class deleted from source still appears in the JAR | Old class file remained in destination |
| Class renamed yet both old and new names appear in the artifact | Old output was not cleaned |
| Library API changed yet consuming classes remain stale | `depend` did not run or dependency is not in the tracked classpath |
| `source`/`target`/`release` changed yet bytecode is unchanged | `javac` skipped sources because timestamps did not show staleness |
| JAR removed yet build succeeds or runtime loads old class | Old class in output or classpath change was not invalidated |
| Source resource deleted yet resource still appears in output | `copy` does not clean orphaned destination files |
| Template edited yet generated sources unchanged | Generator did not re-run or config/template was not declared as input |
| Clean build succeeds while incremental build fails | Missing dependency or invalidation in the build model |

A helpful diagnostic technique is comparing the file lists of incremental output versus clean output. If a clean build eliminates classes or resources that an incremental build keeps, that signals orphaned outputs or incomplete invalidation rules.

## 12. Principles for Designing Reliable Incremental Builds

- Treat outputs as the result of a specific set of inputs, including sources, dependencies, configurations, and tools.
- Remember that `javac` selects sources by the existence and timestamps of corresponding class files; it does not automatically delete classes of deleted sources.
- Clean destinations or use a synchronization workflow when sources are deleted or renamed.
- Use `sync` for resources when the destination directory must mirror the current source set exactly.
- Place `depend` before `javac` when consuming classes affected by changed class dependencies must be invalidated.
- Declare `depend`'s classpath for internal JARs that may change.
- Do not rely on `depend` to detect every classpath change, compile-time constant, or source relationship.
- Treat compiler options, JDK, encoding, annotation processors, and generator configuration as build inputs.
- Track configuration files using `uptodate`/stamps or separate output directories by configuration.
- For properties passed via command line, persist values into tracked configuration or clean when values change.
- Provide a clean target and run clean builds periodically in CI or before releases.
- Inspect final artifacts to ensure no classes or resources deleted from sources remain.

Incremental builds are reliable only when every change capable of altering outputs can trigger reprocessing. Timestamps catch many modified sources, `depend` handles part of class dependency changes, and `clean`, `sync`, and configuration stamps cover the changes those two mechanisms do not encompass. When inputs and output scopes are explicitly modeled, Ant can preserve incremental build speed while avoiding stale classes or resources.

## References

- [Apache Ant — Javac Task](https://ant.apache.org/manual/Tasks/javac.html)
- [Apache Ant — Depend Task](https://ant.apache.org/manual/Tasks/depend.html)
- [Apache Ant — UpToDate Task](https://ant.apache.org/manual/Tasks/uptodate.html)
- [Apache Ant — Sync Task](https://ant.apache.org/manual/Tasks/sync.html)
- [Apache Ant — Copy Task](https://ant.apache.org/manual/Tasks/copy.html)
