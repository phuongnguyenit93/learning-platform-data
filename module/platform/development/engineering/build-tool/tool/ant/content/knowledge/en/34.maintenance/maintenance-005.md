# Replacing Deprecated Tasks and Checking Compatibility After Ant or JDK Upgrades

## 1. Why Must Ant Build Maintenance Be Verified?

A Java project can rely on Apache Ant for many years without major structural changes to `build.xml`. Over that time, Ant versions, JDKs, third-party libraries, operating systems, and CI tooling evolve. Tasks that once worked may become deprecated, depend on tools removed from the JDK, or change behavior under a newer toolchain.

Suppose a project builds reliably on an older Ant and JDK. After moving to a newer Ant or newer JDK, situations like these can occur:

- Tasks like `<copydir>` or `<deltree>` remain in the build even though Ant recommends replacing them with modern tasks.
- A JNI header generation target still calls `javah`, which no longer exists in modern JDKs.
- Scripts depend on `tools.jar` or `rt.jar`, while JDKs from Java 9 onward have a different module layout.
- `<scriptdef>` relies on a JavaScript engine bundled in older JDKs, but that engine no longer ships with newer JDKs.
- Legacy test suites use reflection into JDK internal APIs and fail on newer runtimes.
- Changing copy/move/delete tasks alters filenames, modification timestamps, or the entry list inside a JAR unexpectedly.
- Ant prints `BUILD SUCCESSFUL`, yet outputs are missing resources, contain stale files, or fail to launch.

**The goal of maintenance** is not simply making warnings disappear. A change is valuable when the build **still performs its required work**, output artifacts **honor the existing contract or intentional changes**, and the project can be built, tested, and packaged across all environments the team commits to support.

In this lesson, we follow a repeatable workflow:

1. Inventory toolchain versions, deprecated tasks, and JDK-dependent integrations.
2. Identify replacement tasks and semantic differences before editing XML.
3. Migrate each group of tasks to the new configuration while preserving required output layout.
4. Verify clean builds, incremental builds, tests, artifacts, and runnability.
5. Run an Ant/JDK version matrix and keep an error-handling or rollback plan.

## 2. Distinguishing Deprecated, Removed, and Incompatible

These three states are different, so they require different remedies.

| State | Meaning | Examples | Maintenance approach |
|---|---|---|---|
| **Deprecated in Ant** | Task is still recognized, but documentation advises against using it in new configurations | `<copydir>`, `<copyfile>`, `<deltree>`, `<rename>` | Replace with modern tasks and verify parameters |
| **Removed from the JDK** | Tool or command invoked by a task is no longer distributed with modern JDKs | `javah`, `rmic`, `pack200` depending on JDK release | Replace generation/packaging flow with current mechanisms |
| **Version incompatible** | Task still exists, but libraries, APIs, compiler, modules, or runtime changed | Third-party task using deep reflection; script relying on old JS engine | Upgrade libraries, switch APIs, or redesign the build step |
| **Configuration warnings** | Build runs but relies on implicit behavior that may change | Omitting `includeantruntime` or mismatched `source`/`target` | Declare explicitly and test on target toolchain |

**Do not equate "deprecated" with "broken."** A deprecated task may still work on your current Ant version. However, it carries maintenance cost: newcomers find it harder to understand, future support is weak, and clearer alternatives usually exist.

Conversely, a failure after upgrading the JDK **is not necessarily an Ant bug**. For instance, Ant merely orchestrates `javac` or `java`; the root cause may lie in source code, helper build libraries, annotation processors, removed JDK tools, or the application under test.

## 3. Inventorying the Current State Before Making Changes

### 3.1. Record Exact Toolchains in Use

On each important environment, start with:

```bash
ant -version
java -version
javac -version
ant -diagnostics
```

`ant -version` shows which version the Ant launcher invokes. `java -version` shows the Java runtime on the current path; `javac -version` catches a mismatched compiler version. `ant -diagnostics` outputs diagnostic information on the Ant environment, supporting libraries, and Java settings.

If CI runs Ant via a wrapper, script, or IDE, also inspect the **actual JDK path** used by the Ant process, since `JAVA_HOME` and the `java` binary on `PATH` may point to different installations. Record both the source and target JDK/Ant versions before diagnosing compatibility failures.

Diagnostic output may contain internal paths or machine configuration; share only necessary details in public issues or documentation.

### 3.2. Inspect Target Lists and Dependency Relationships

```bash
ant -p
ant -noinput -verbose -f build.xml verify
```

`ant -p` displays targets listable from the buildfile; visibility depends on target descriptions. `-verbose` shows which targets and tasks actually run. In large projects, do not inspect only the root `build.xml`: tasks may live in imported files, macros, antlibs, or generated configurations.

Conceptual map:

```text
build.xml
   |
   +-- import/include other XML files
   |
   +-- target compile --> javac / compiler
   |
   +-- target resources --> copy / filters / file selectors
   |
   +-- target test --> junit / java / custom test task
   |
   +-- target dist --> jar / zip / tar / signing
   |
   +-- taskdef/typedef --> JARs, antlibs, and external libraries
```

Tasks registered via `<taskdef>` may **not belong to Ant core**. Upgrading Ant alone while leaving old plugin JARs untouched can still cause class-loading errors, missing dependencies, or incompatible APIs.

### 3.3. Search for Tasks Worth Reviewing

In a repository with `rg`, for example:

```bash
rg -n -g '*.xml' '<(copydir|copyfile|deltree|rename|javah|rmic|javadoc2)\b' .
rg -n -g '*.xml' '<(taskdef|typedef|scriptdef|import|include)\b' .
rg -n -g '*.xml' '(tools\.jar|rt\.jar|pack200|source=|target=)' .
```

These commands are **inventory hints**, not a complete XML analyzer: tasks may use XML namespaces, be generated dynamically, live inside macros, or appear in files without `.xml` extensions. Also check CI scripts, shell scripts, Dockerfiles, IDE configs, and wherever `ANT_HOME`/`JAVA_HOME` are set.

Build a tracking table:

| Location | Legacy mechanism | Dependency | Risk | Decision |
|---|---|---|---|---|
| `build.xml` / `resources` | `copydir` | Ant core | Inputs and mtime may change during migration | Switch to `copy` + `fileset` |
| `build.xml` / `clean` | `deltree` | Ant core | Deleting wrong folder during migration | Switch to `delete` and validate path |
| `native.xml` | `javah` command | Legacy JDK | Tool missing on modern JDKs | Use `javac -h` |
| `test.xml` | Custom test runner | Plugin JAR | Incompatible API/classpath | Upgrade plugin and rerun tests |

Each row should state **outputs that must remain unchanged or change intentionally**. Avoid blind search-and-replace without verifying the semantics of the old task's parameters.

## 4. Replacement Table for Common Deprecated Ant Tasks

| Legacy task | Purpose | Replacement task | Things to verify |
|---|---|---|---|
| `<copydir>` | Copy a directory tree | `<copy>` with `todir` and `<fileset>` | Includes/excludes, filters, timestamps, empty dirs, overwrite |
| `<copyfile>` | Copy a single file | `<copy file="..." tofile="..."/>` | Overwrite conditions, behavior when source file is missing |
| `<deltree>` | Recursively delete directory | `<delete dir="..."/>` | Path scope and clean target ordering |
| `<rename>` | Rename or move file | `<move file="..." tofile="..."/>` | Existing destination file handling, cross-filesystem moves |
| `<javadoc2>` | Legacy JavaDoc generation | `<javadoc>` | Tool arguments, charset/doclint, current JDK |

These cases illustrate task migration well. For any other task, consult the documentation for **the exact Ant version in use** to verify whether it is genuinely deprecated or has compatibility changes. Do not assume every long-standing task is obsolete.

### 4.1. Replacing `copydir` with `copy` and `fileset`

**Old configuration:**

```xml
<copydir src="src/resources"
         dest="build/classes"
         includes="**/*.properties"/>
```

**New configuration:**

```xml
<copy todir="build/classes"
      overwrite="false"
      preservelastmodified="true">
    <fileset dir="src/resources">
        <include name="**/*.properties"/>
    </fileset>
</copy>
```

`<fileset>` preserves relative paths of matched files. Thus `src/resources/config/app.properties` becomes `build/classes/config/app.properties`. Replacing it with `<copy file="...">` per file without preserving directory layout can prevent the application from finding resources on the classpath.

Attributes to consider carefully:

- `overwrite` controls overwriting destinations even if newer than sources; `copy`'s default does not always overwrite unconditionally.
- `preservelastmodified` keeps source mtime; if byte-reproducible archives are needed, entry timestamps must be normalized during packaging or staging.
- `filtering`, `<filterset>`, and `<filterchain>` alter file **contents**; enable them only if the old build actually did so.
- `includeEmptyDirs` affects empty directories, which can be an essential part of a distribution package.
- `flatten="true"` collapses files into one directory and risks filename collisions; do not enable it just to shorten config.

### 4.2. Replacing `copyfile` with `copy`

**Old:**

```xml
<copyfile src="config/default.properties"
          dest="build/classes/app.properties"/>
```

**New:**

```xml
<copy file="config/default.properties"
      tofile="build/classes/app.properties"
      overwrite="true"/>
```

`overwrite="true"` here is an **intentional choice** when the build must always use the current input config. For ordinary resources, you might choose `overwrite="false"` and rely on mtime to avoid redundant copies. During upgrades, compare outputs and check how the legacy configuration handled existing destination files rather than forcing one setting across every copy task.

When configuration varies by environment, do not accidentally hard-code a `dev` file for `prod`:

```xml
<property name="build.profile" value="dev"/>
<copy file="config/${build.profile}/app.properties"
      tofile="build/classes/app.properties"
      overwrite="true"/>
```

In CI, you can select it with `ant -Dbuild.profile=prod verify`. Validate profile names with `<fail>`/`<condition>` to avoid silently using the wrong configuration.

### 4.3. Replacing `deltree` with `delete`

**Old:**

```xml
<deltree dir="build"/>
```

**New:**

```xml
<target name="clean">
    <delete dir="build" quiet="true"/>
</target>
```

`<delete dir="...">` removes the entire directory tree. Never pass a path built from unvalidated or empty-default variables, or `clean` could wipe unintended data. For **selective** directory cleanup, nest a `<fileset>` inside `<delete>` to constrain patterns.

Example deleting only `.tmp` files:

```xml
<delete>
    <fileset dir="build" includes="**/*.tmp"
             erroronmissingdir="false"/>
</delete>
```

Do not confuse "clean must remove everything" with "clean may delete arbitrarily." Anchor outputs inside the project's build tree and confine deletion within that scope.

### 4.4. Replacing `rename` with `move`

**Old:**

```xml
<rename src="build/output.tmp"
        dest="build/output.txt"/>
```

**New:**

```xml
<move file="build/output.tmp"
      tofile="build/output.txt"
      overwrite="true"/>
```

`<move>` moves files and file sets. Check:

- When the destination file already exists, should it overwrite, skip, or fail per specification?
- Moves can cross filesystems; do not assume they are always atomic renames.
- Do file permissions, timestamps, and symbolic links need to be preserved?
- Does another build step still read the source path before the move happens?

For output files consumed by subsequent targets, ensure `depends` ordering reflects when the new filename becomes available.

### 4.5. Migrating Legacy JavaDoc Tasks

**Old:**

```xml
<javadoc2 sourcepath="src"
          destdir="build/docs/api"
          packagenames="demo.*"/>
```

**New:**

```xml
<javadoc sourcepath="src"
         destdir="build/docs/api"
         packagenames="demo.*"
         encoding="UTF-8"
         charset="UTF-8"
         docencoding="UTF-8"/>
```

`<javadoc>` still invokes the JDK documentation tool; switching the task only updates Ant syntax. Newer JDKs may enforce stricter doclint checks, available APIs, and HTML output layout. Check whether the build hits doclint errors or warnings that must be resolved, and if API docs are a release artifact, inspect the output structure as well.

## 5. Legacy JDK Tools Requiring Replacement or Redesign

Not every issue can be solved by swapping one Ant task for another. Several tools once bundled in the JDK have been removed or superseded.

| Legacy dependency | Change in modern JDKs | Maintenance path |
|---|---|---|
| `javah` | Tool removed since JDK 10 | Use `javac -h` to generate JNI headers |
| `rmic` | `rmic` tool removed since JDK 15 | Remove legacy static stub generation; review Java RMI design and runtime support |
| `pack200`/`unpack200` | Pack200 tools/API removed since JDK 14 | Distribute standard JAR/ZIP or use another suitable packaging mechanism |
| `tools.jar`/`rt.jar` | JAR layout removed since JDK 9 | Use official modules/APIs and update dependent libraries |
| Built-in JDK Nashorn | Nashorn engine removed since JDK 15 | Supply a compatible standalone engine or replace script tasks with Java tasks |
| Internal JDK API usage | Module system and stronger encapsulation in newer JDKs | Upgrade dependencies and switch to supported APIs |

The milestones in this table help pinpoint causes; for each project, verify source/target JDK versions and how plugins invoke tools. Not every project using RMI or JavaScript needs the exact same replacement strategy.

### 5.1. Generating JNI Headers with `javac -h`

Legacy workflows often ran `<javah>` after compiling classes. On modern JDKs, `javac` generates JNI headers directly via the `-h` option.

Java example:

```java
package demo;

public class NativeBridge {
    public native int add(int a, int b);
}
```

Running with JDK tools:

```bash
mkdir -p build/classes build/headers
javac -d build/classes -h build/headers src/demo/NativeBridge.java
```

`mkdir -p` here uses Unix shell syntax; across operating systems, let Ant create directories with `<mkdir>` before invoking the compiler. In Ant, configure `<javac>` with the corresponding compiler arguments:

```xml
<target name="compile-native-bridge">
    <mkdir dir="build/classes"/>
    <mkdir dir="build/headers"/>
    <javac srcdir="src"
           destdir="build/classes"
           includeantruntime="false"
           release="17">
        <compilerarg value="-h"/>
        <compilerarg path="build/headers"/>
    </javac>
</target>
```

This is a **mechanism pattern** for JDKs supporting `javac -h`. If the target involves multiple sources, generated files, annotation processors, or incremental compilation, ensure the compiler re-runs when native signatures change. Stale header files can linger if native methods are deleted; clean builds and header-list verification are necessary.

### 5.2. Eliminating Dependencies on Internal JDK JARs

Legacy configurations sometimes included:

```xml
<pathelement location="${java.home}/../lib/tools.jar"/>
```

On JDK 9 and newer, that directory structure may no longer exist. If code invokes the compiler API, consider `javax.tools.JavaCompiler` in module `java.compiler` or standard JDK tooling, depending on requirements. If it comes from a third-party library, upgrading to a version supporting the target JDK is far better than trying to copy `tools.jar` manually.

Do not treat adding a string of `--add-opens` flags to the JVM as a permanent fix for every reflection error. Those flags are useful for isolating issues or temporary continuity, but dependencies should be upgraded and migrated to official APIs when available.

### 5.3. Script Tasks and Language Engines

A legacy build might contain:

```xml
<scriptdef name="generate-info" language="javascript">
    // ...
</scriptdef>
```

If it previously relied on the JavaScript engine bundled in the JDK, upgrading the runtime can raise **scripting engine not found** errors. Determine which engine Ant uses and its classpath. Options include declaring a compatible script engine dependency, replacing the logic with built-in Ant tasks, or writing a custom Java Ant task for critical long-term logic.

Replacing it with pure Java tasks usually makes behavior and testing more deterministic, though generated outputs must still be compared before and after if they form part of an artifact.

## 6. Upgrading Compiler Settings: `source`/`target` and `release`

An older Ant build may contain:

```xml
<javac srcdir="src"
       destdir="build/classes"
       source="8"
       target="8"/>
```

`source` restricts syntax level; `target` controls class file bytecode version. However, that pair **is not enough to guarantee** code compiled on a newer JDK only calls APIs present in Java 8. A program can emit Java 8 bytecode while still calling standard-library APIs introduced after Java 8, causing runtime failures on JDK 8.

On JDK 9 and later, `javac --release N` is designed to validate language level, bytecode, and platform APIs for the target version. In Ant versions supporting the `release` attribute, configuration looks like:

```xml
<javac srcdir="src"
       destdir="build/classes"
       encoding="UTF-8"
       includeantruntime="false"
       release="17"/>
```

When using `release`, avoid specifying `source` and `target` simultaneously on the same compiler invocation; conflicting combinations can cause `javac` to error. `release=17` also requires a compiler recent enough to support level 17; a JDK 11 compiler cannot emit Java 17 bytecode.

Specifically:

- Compiling with `--release 17` on JDK 21 **does not replace** testing on a Java 17 JVM.
- APIs of **non-JDK dependencies** must still be verified separately; `--release` does not turn a Java 21 library into a Java 17 library.
- Annotation processors, compiler plugins, and custom tools may depend on the build environment's own JDK/APIs.
- `includeantruntime="false"` keeps the compiler classpath from accidentally picking up Ant's own runtime JARs.

If you still need to build for JDK 8, set `release="8"` on a compiler that supports that level, and test on an actual Java 8 runtime per project policy. Only target JDKs supported by your organization and dependencies; end-of-life Java versions without security support require explicit management policies.

## 7. Practical Example: Migrating a Legacy Build to Maintainable Ant Configuration

### 7.1. Project Layout

We use a small Java project:

```text
ant-maintenance-demo/
├── build.xml
├── src/
│   └── demo/
│       └── App.java
└── resources/
    └── app.properties
```

**`resources/app.properties`:**

```properties
app.mode=production
```

**`src/demo/App.java`:**

```java
package demo;

import java.io.InputStream;
import java.util.Properties;

public final class App {
    private App() {}

    public static void main(String[] args) throws Exception {
        Properties config = new Properties();
        try (InputStream in =
                     App.class.getResourceAsStream("/app.properties")) {
            if (in == null) {
                throw new IllegalStateException("Missing app.properties");
            }
            config.load(in);
        }

        String mode = config.getProperty("app.mode");
        if (!"production".equals(mode)) {
            throw new IllegalStateException("Unexpected mode: " + mode);
        }

        if (args.length == 1 && "--self-test".equals(args[0])) {
            System.out.println("SMOKE_TEST_OK");
        } else {
            System.out.println("Application mode=" + mode);
        }
    }
}
```

The program intentionally uses a classpath resource and a smoke-test mode. If `copy` or packaging fails, the application throws an exception, the JVM exits non-zero, and Ant can fail the build.

### 7.2. Illustrative Legacy Configuration

Part of an old build file might look like:

```xml
<target name="clean">
    <deltree dir="build"/>
</target>

<target name="resources">
    <copydir src="resources"
             dest="build/classes"/>
</target>

<target name="rename-output">
    <rename src="build/tmp/result.jar"
            dest="build/dist/app.jar"/>
</target>
```

This merely illustrates legacy task usage. When migrating, preserve the paths and files that downstream targets depend on. Do not replace it with a new XML file that drops targets required for the program to run.

### 7.3. Maintained `build.xml`

The complete example below uses `<delete>`, `<copy>`, `<javac>`, `<jar>`, and `<java>`; it avoids `copydir`, `copyfile`, and `deltree`. Run on Ant supporting `<javac release="17">` and JDK 17 or newer.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="ant-maintenance-demo" default="verify" basedir=".">
    <property name="build.dir" location="build"/>
    <property name="classes.dir" location="${build.dir}/classes"/>
    <property name="dist.dir" location="${build.dir}/dist"/>
    <property name="java.release" value="17"/>

    <target name="clean">
        <delete dir="${build.dir}" quiet="true"/>
    </target>

    <target name="prepare">
        <mkdir dir="${classes.dir}"/>
        <mkdir dir="${dist.dir}"/>
    </target>

    <target name="compile" depends="prepare">
        <javac srcdir="src"
               destdir="${classes.dir}"
               includeantruntime="false"
               encoding="UTF-8"
               release="${java.release}"
               debug="true"/>
    </target>

    <target name="resources" depends="compile">
        <copy todir="${classes.dir}"
              overwrite="false">
            <fileset dir="resources" includes="**/*"/>
        </copy>
    </target>

    <target name="package" depends="resources">
        <jar destfile="${dist.dir}/app.jar"
             basedir="${classes.dir}"
             duplicate="fail">
            <manifest>
                <attribute name="Main-Class" value="demo.App"/>
                <attribute name="Implementation-Version" value="1.0.0"/>
            </manifest>
        </jar>
    </target>

    <target name="smoke" depends="package">
        <java jar="${dist.dir}/app.jar"
              fork="true"
              failonerror="true">
            <arg value="--self-test"/>
        </java>
    </target>

    <target name="verify" depends="smoke">
        <checksum file="${dist.dir}/app.jar"
                  algorithm="SHA-256"
                  property="artifact.sha256"/>
        <echo message="Artifact SHA-256: ${artifact.sha256}"/>
    </target>
</project>
```

**How to run:**

```bash
ant -version
java -version
ant -noinput clean verify
java -jar build/dist/app.jar
jar tf build/dist/app.jar
```

With the inputs above, `smoke` must print `SMOKE_TEST_OK`. The `java -jar` command must print `Application mode=production`. The JAR entry listing must contain `demo/App.class`, `app.properties`, and `META-INF/MANIFEST.MF`.

Running `clean verify` intentionally rebuilds the artifact from scratch to confirm the build does not rely on classes or resources from a previous run. In real projects, replace the sample smoke test with unit tests, integration tests, and actual artifact contract checks.

### 7.4. If an Artifact Must Be Moved, Use `move` in a Dedicated Target

The example in section 7.3 writes `<jar>` directly to its final destination, so no rename step is needed. If a real workflow requires a staging filename prior to publishing:

```xml
<target name="publish-local" depends="package">
    <mkdir dir="build/published"/>
    <move file="build/dist/app.jar"
          tofile="build/published/app.jar"
          overwrite="true"/>
</target>
```

Do not run `publish-local` before `smoke` if `smoke` still points to `build/dist/app.jar`: otherwise the build would try to verify a file that has already been moved away. Design dependencies and paths around the **actual order** of the packaging workflow.

## 8. Checking Compatibility Immediately After Upgrading Ant

### 8.1. Upgrading Ant Differs from Upgrading the JDK

Observe these two steps independently whenever possible:

| Phase | Ant | JDK | What to verify |
|---|---|---|---|
| Baseline | Old version | Old version | Current build/test/artifact are valid |
| A | New version | Old version, if supported by new Ant | Tasks, syntax, antlibs, and Ant changes |
| B | New version | Target JDK | Compiler, runtime, JDK tools, and libraries |
| C | New version | All officially supported JDKs | Compatibility matrix and releases |

**Not every combination in the table is feasible.** A newer Ant release may require a higher minimum Java version than the old JDK. In that case, choose a transition path supported by Ant and document the constraint instead of forcing new Ant onto an unsupported runtime.

Each phase should use the same source revision, same input data, and pinned dependencies. Upgrading Ant, upgrading the JDK, upgrading test plugins, and editing source code all at once makes isolating breakages far harder.

### 8.2. Checking Taskdefs and Custom Ant Libraries

Legacy configurations may contain:

```xml
<taskdef name="custom-check"
         classname="com.example.build.CustomCheck"
         classpath="tools/build-support.jar"/>
```

When upgrading Ant/JDK, verify:

- The custom task JAR was compiled for a compatible Java version.
- Bundled dependencies reside on the task classpath rather than accidentally coming from `ANT_HOME/lib` on a single machine.
- Classes do not call internal Ant/JDK APIs that have changed.
- Optional tasks such as `<junit>`, `<junitlauncher>`, SSH, Ivy, or code generators have libraries matching the Ant version.
- Updates do not introduce classpath conflicts by loading two versions of the same library.

If Ant reports `taskdef class ... cannot be found`, `NoClassDefFoundError`, `UnsupportedClassVersionError`, or `ClassNotFoundException`, inspect the task's **classpath and bytecode level** before editing XML task names. If an Ant task exists but its backing code is Java-incompatible, renaming the task will not solve the error.

### 8.3. Checking Imported Files, Properties, and Conditions

Across version upgrades, subtle shifts can break logic:

- Property assignment order: Ant properties follow **set-once** semantics, so CLI overrides can be affected if scripts redefine values via other mechanisms.
- `<import>`, `<include>`, and colliding target names: check which target ultimately executes and its dependency relationships.
- `<macrodef>` macros may wrap legacy tasks; searching only top-level XML can miss them.
- `fileset` patterns, paths, and encodings can yield different results across OSes, especially with mixed-case filenames or Unicode characters.
- Targets using `if`/`unless` may run or skip due to properties being set differently earlier; `BUILD SUCCESSFUL` does not prove a task executed.

Run `ant -noinput -verbose verify` while investigating. There is no need to leave noisy verbose logging enabled on every CI run; enable it when isolating issues.

## 9. Checking Compatibility After Upgrading the JDK

### 9.1. Compiler, Classpath, and Bytecode

When moving from JDK 8 to modern JDKs or between JDK LTS releases, inspect:

- Syntax and APIs used by source code.
- `release`/`source`/`target` values.
- Annotation processors, code generators, and external compiler tools.
- Versions of dependencies on both compile classpath and runtime classpath.
- Test execution actually running on the target JDK.

Common errors:

| Error or symptom | Possible cause | What to check |
|---|---|---|
| `invalid target release` | JDK compiler is too old for requested release level | Print `javac -version`, lower target or upgrade compiler |
| `UnsupportedClassVersionError` | Class/dependency compiled for newer Java than runtime | Check bytecode version and test runtime JDK |
| `NoClassDefFoundError` | Library missing from runtime/module path or removed from JDK | Inspect dependencies and runtime classpath |
| `InaccessibleObjectException` | Library reflecting into encapsulated JDK internals | Upgrade library, switch to supported APIs |
| `NoSuchMethodError` | Binary-incompatible dependency versions | Inspect dependency resolution and classpath |
| Task reports missing `javah`/`rmic` | JDK tool was removed | Replace build step, do not just tweak PATH |

Note: `NoClassDefFoundError` and `NoSuchMethodError` can also come from conflicting third-party dependency versions rather than the JDK upgrade itself. Read the stack trace and pinpoint the exact class/module causing the failure.

### 9.2. Java Module System and Reflective Access

Since Java 9, the JDK includes the module system. Running applications or build plugins on newer JDKs may block access to internal JDK packages that previously worked. Older libraries using reflection, instrumentation, or bytecode enhancement can fail at runtime even after compiling cleanly.

Preferred remediation workflow:

1. Identify the dependency or code performing blocked access from the stack trace.
2. Check for a version compatible with the target JDK and upgrade per that project's guidance.
3. Migrate to official APIs where possible.
4. If temporarily using `--add-opens` or `--add-exports`, document scope, rationale, removal target, and CI test coverage; never treat them as permanent substitutes for upgrading libraries.

### 9.3. Javadoc and Warnings Promoted to Errors

Builds can fail during API doc generation when a newer JDK enforces stricter checks on tags, links, or syntax. If there is a `javadoc` target, run it standalone and review warning categories. Only suppress checks once consequences are understood; the goal is valid documentation, not merely exit code 0.

### 9.4. Scripts, Encoding, and Timezone

After a JDK upgrade, differences in default locale, charset, or character handling can alter generated files. Newer JDKs use UTF-8 as the default charset, whereas older setups sometimes relied on platform native encoding.

For source files, specify explicitly:

```xml
<javac srcdir="src"
       destdir="build/classes"
       encoding="UTF-8"
       includeantruntime="false"
       release="17"/>
```

For filtered copy tasks, generated docs, or config files, specify the charset on each supporting task. Text formats with fixed encodings should be verified by both content and bytes, especially with non-ASCII text such as Vietnamese.

## 10. Verifying After Replacing Tasks: Do Not Rely Solely on `BUILD SUCCESSFUL`

Thorough verification has at least four layers.

### 10.1. Clean Build

```bash
ant -noinput clean verify
```

A clean build must rebuild classes, resources, and artifacts from an emptied output state. Verify:

- The right number of source files and modules compiled.
- No resources or distribution scripts are missing.
- Test targets actually execute and failing tests fail Ant.
- JAR/WAR/ZIP has the right structure, manifest, version, filename, and path.

### 10.2. Incremental Build

```bash
ant -noinput verify
```

Also test small edits without running `clean`:

1. Edit a Java file and confirm classes/JAR update.
2. Edit a resource file and confirm the artifact includes the updated version.
3. Add a new resource file and confirm it is packaged if appropriate.
4. Delete or rename a source/resource file and verify outputs no longer contain the stale version.
5. Change compiler settings or dependencies and confirm stale classes are not wrongly reused.

Important point: incremental behavior in several Ant tasks relies on **mtime**. Changing `copy` tasks and timestamp-related flags can cause files to be skipped unexpectedly or copied on every run. If a source file is deleted while its `.class` lingers in the build folder, the JAR can include code no longer present in current sources. Clean builds and incremental builds must be verified **separately**.

### 10.3. Behavioral Testing

Run unit tests, integration tests, and smoke tests against the packaged artifact. For example, using the project in section 7:

```bash
ant -noinput clean verify
java -jar build/dist/app.jar
```

If `app.properties` is missing, the program fails instead of reporting false success. That gives direct proof for part of the product contract.

For WAR/EAR apps, verify `WEB-INF`/`META-INF` structure, libraries, and deployment descriptors; run on the target application server if committed in support scope. For library JARs, consider API compatibility or consumer tests.

### 10.4. Artifact Comparison

Inspect the entry list:

```bash
jar tf build/dist/app.jar
```

Compute the checksum:

```bash
sha256sum build/dist/app.jar
```

On PowerShell:

```powershell
Get-FileHash -Algorithm SHA256 build/dist/app.jar
```

**Matching checksums** provide strong evidence of identical output bytes. **Differing checksums** alone do not prove broken code because JARs embed metadata such as timestamps, entry order, manifests, and compression that can vary across toolchains. If release requirements mandate reproducible builds, normalize metadata and investigate hash differences. If an upgrade intentionally changes the artifact, compare entry lists, contents, APIs, and behavior against specifications.

In particular, upgrading the JDK can emit different bytecode from identical sources. When the contract only requires functional compatibility, do not force every JDK version to yield identical hashes unless the pipeline was specifically engineered for reproducibility.

## 11. Example Ant and JDK Compatibility Matrix in CI

To separate Ant issues from JDK issues, test actually supported combinations:

| Job | Ant | JDK | Goal |
|---|---|---|---|
| Baseline | Production version | Production JDK | Proof of current baseline |
| New Ant | Target Ant | Older compatible JDK | Detect Ant behavior changes |
| New JDK | Target Ant | Target JDK | Verify compiler/runtime |
| Extended compatibility | Target Ant | Other supported JDKs | Ensure users are not broken |

Not every arbitrary Ant/JDK pair is valid; check minimum Java requirements in the official docs for that Ant version. Matrix entries should reflect **product support commitments**, not a huge Cartesian product merely because CI allows it.

Condensed GitHub Actions example testing JDK 17 and 21 on Ubuntu/Windows with a pinned Ant version:

```yaml
name: Ant and JDK compatibility

on:
  push:
  pull_request:
  workflow_dispatch:

jobs:
  compatibility:
    name: ${{ matrix.os }} / JDK ${{ matrix.jdk }}
    runs-on: ${{ matrix.os }}
    strategy:
      fail-fast: false
      matrix:
        os: [ubuntu-latest, windows-latest]
        jdk: ['17', '21']

    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Install JDK
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: ${{ matrix.jdk }}

      - name: Install pinned Ant
        shell: pwsh
        run: |
          $antVersion = '1.10.15'
          $filename = "apache-ant-$antVersion-bin.zip"
          $url = "https://archive.apache.org/dist/ant/binaries/$filename"
          $archive = Join-Path $env:RUNNER_TEMP $filename
          Invoke-WebRequest -Uri $url -OutFile $archive
          Expand-Archive -LiteralPath $archive -DestinationPath $env:RUNNER_TEMP
          $antHome = Join-Path $env:RUNNER_TEMP "apache-ant-$antVersion"
          "ANT_HOME=$antHome" >> $env:GITHUB_ENV
          (Join-Path $antHome 'bin') >> $env:GITHUB_PATH

      - name: Identify runtime
        shell: pwsh
        run: |
          java -version
          if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
          javac -version
          if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
          ant -version
          if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

      - name: Clean build and verify
        shell: pwsh
        run: |
          ant -noinput clean verify
          if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

      - name: Run packaged JAR
        shell: pwsh
        run: |
          java -jar build/dist/app.jar
          if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
```

This example uses PowerShell Core (`pwsh`) on both OSes to avoid differences between Unix and Windows shells. In real CI, **verify checksums or signatures** of downloaded Ant archives against trusted values, consider pinning actions by commit SHA, and use organization-approved runners/images. The value `1.10.15` illustrates an explicitly pinned Ant version; do not assume it is always the latest release.

If the project commits to macOS or multiple JDK vendors, add corresponding matrix entries. Also test targets beyond `verify` if API docs, native packaging, database migrations, or release publishing are critical to the upgrade.

## 12. Common Errors After Replacing Tasks and Upgrading Toolchains

| Symptom | Possible cause | What to check |
|---|---|---|
| `Problem: failed to create task or type ...` | Invalid task name, missing antlib or plugin | XML namespaces, `taskdef`, classpath, Ant version |
| `ClassNotFoundException`/`NoClassDefFoundError` | Missing or mismatched custom task library | Task JAR and its dependencies |
| `UnsupportedClassVersionError` | Class built for newer JDK than runtime | Compiler, `release`, and executing JVM version |
| `invalid target release` | `javac` too old for target release level | `javac -version` and `release` value |
| Missing `javah` | JDK removed the tool | Generate headers with `javac -h` |
| JavaScript script test fails | Missing scripting engine | `scriptdef`, JDK, and script engine classpath |
| Clean build passes, incremental fails to update | Mtime, `uptodate`/`copy`, stale class/resource | Modify files and compare outputs before/after |
| JAR exists but app crashes | Wrong resource/manifest layout or runtime dependency | `jar tf`, `java -jar` smoke test |
| Fails only on Windows | Paths, shell, encoding, filesystem | Compare with Linux job on same JDK |
| Fails only on newer JDK | JDK API, module encapsulation, dependencies | Stack trace, compiler/runtime version |
| JAR hash differs after upgrade | Timestamps, entry ordering, bytecode, manifest, compression | Inspect archive and class/resource contents |
| Target skipped even though build is green | `if`/`unless` condition or wrong dependency | `ant -verbose`, target graph, properties |

Read **the first meaningful error** in the log and compare against the closest environment differing by just one factor. If JDK, Ant, source code, and dependencies all changed together, create an isolated test branch to pinpoint which change caused the breakage.

## 13. Safe Maintenance Strategy for Large Projects

### 13.1. Separate Structural Changes from Functional Changes

A pull request changing only `copydir` to `copy` is far easier to review than one simultaneously changing tasks, altering artifact contents, switching JDKs, and upgrading business libraries. When version dependencies force combined changes, clearly document those dependencies and impacts.

Example phased plan:

1. Record baseline: test results, artifact list, checksums, Ant/JDK versions.
2. Replace simple deprecated tasks: copy/delete/move; compare outputs.
3. Upgrade custom task libraries and optional tasks.
4. Upgrade Ant; verify targets.
5. Upgrade JDK/`release` and replace removed tools.
6. Run CI matrix, verify final artifacts, and document intentional changes.

Actual ordering may vary with Ant/JDK compatibility; choose a path where every stage remains buildable and testable.

### 13.2. Keep a Rollback Plan

Record previous Ant/JDK versions and CI config so you can revert quickly if a release issue surfaces. For `build.xml` edits, version control lets you revert individual changes. When upgrading dependencies, use pinned versions or locks/checksums so rolling back the buildfile does not leave modified libraries behind.

Rollback is not a long-term solution for unsupported JDKs, but it is a practical operational safeguard during controlled incident response.

### 13.3. Prefer Cross-Platform Core Tasks

Many operations are handled cleanly by Ant core tasks:

- `<copy>` instead of shell `cp`/`copy`.
- `<delete>` instead of OS-specific delete commands.
- `<mkdir>` for creating directories.
- `<move>` for moving files.
- `<path>`/`<pathelement>` for constructing classpaths.

Ant tasks do not eliminate all OS differences, but they standardize path interpretation and exit codes. When external commands via `<exec>` are unavoidable, document OS assumptions, required tools, and error handling.

### 13.4. Document Decisions

For each task or toolchain change, record:

| Field | Example |
|---|---|
| Old component | `<copydir>` in `resources` target |
| Replacement | `<copy>` + `<fileset>` |
| Reason | Old task deprecated, harder to maintain |
| Key differences | `includes`, `overwrite`, mtime |
| Verification results | Clean/incremental build, resource list, smoke test |
| Verified environments | Specific Ant version, JDK 17/21, target OSes |
| Remaining risks | E.g., not yet tested on Windows ARM64 |

Such a record lets future maintainers continue upgrades without guessing why an attribute was set to `true` or `false`.

## 14. Practice Exercises

### Exercise 1: Migrate a Task While Preserving Output

Set up the project from section 7, then add a temporary target using `copydir` to copy resources (solely to observe legacy behavior). Migrate to `copy` + `fileset`. Compare file counts, relative paths, contents, and JAR runnability.

### Exercise 2: Catch Stale Output Files

Run `ant clean verify`, then delete or rename `resources/app.properties` and run `ant verify` without cleaning. Observe why the previously copied file can remain in `build/classes`. Resolve this with an appropriate clean/prune strategy before packaging, and compare against a clean build from the same sources.

### Exercise 3: Test JDK Levels

Run the sample build on JDK 17 and JDK 21 while keeping `release=17`. Try setting `-Djava.release=21` when compiling with a JDK 17 compiler and record the error. Explain the difference between the actual runtime/compiler and the target Java level.

### Exercise 4: Test Exit Codes

Temporarily change `app.mode=production` to an invalid value in the exercise source file. Run `ant clean verify` and confirm `smoke` fails because of `failonerror="true"`. Restore the config, rerun, and confirm the build succeeds.

### Exercise 5: Audit an Active Ant Project

Pick a project using multiple XML files, `taskdef`, or antlibs. Inventory deprecated core tasks, custom tasks, and legacy JDK tools. Propose replacements, test/output checks, and the needed Ant/JDK matrix. Do not replace any task whose semantics or expected output you have not yet verified.

## 15. Key Takeaways

Maintaining Apache Ant after an Ant or JDK upgrade requires separating two efforts:

- **Replace deprecated tasks with modern tasks that have clear semantics**, such as `copydir` → `copy`, `copyfile` → `copy`, `deltree` → `delete`, `rename` → `move`, and `javadoc2` → `javadoc`.
- **Verify real toolchain and artifact compatibility**, covering compiler level, removed JDK tools, modules/APIs, custom tasks, clean/incremental builds, tests, and execution on supported runtimes.

A build reporting success proves only that executed tasks did not error out. Maintenance is complete only when **produced artifacts remain valid**, all committed environments have been tested, and intentional behavior changes are documented for future maintainers.

## References

- [Apache Ant Manual — Deprecated Tasks](https://ant.apache.org/manual/deprecated.html): list of deprecated tasks and replacement guidance.
- [Apache Ant — Copy](https://ant.apache.org/manual/Tasks/copy.html): copying files/resources, `fileset`, mtime, and filters.
- [Apache Ant — Delete](https://ant.apache.org/manual/Tasks/delete.html): deleting files or directory trees.
- [Apache Ant — Move](https://ant.apache.org/manual/Tasks/move.html): moving and renaming.
- [Apache Ant — Javac](https://ant.apache.org/manual/Tasks/javac.html): `release`, `source`, `target`, and compiler options.
- [Apache Ant — Javadoc](https://ant.apache.org/manual/Tasks/javadoc.html): generating API documentation.
- [Apache Ant — Java](https://ant.apache.org/manual/Tasks/java.html): running child JVMs, classpaths, and exit code handling.
- [Apache Ant — Running Ant](https://ant.apache.org/manual/running.html): Ant commands and diagnostic flags.
- [OpenJDK JEP 247 — Compile for Older Platform Versions](https://openjdk.org/jeps/247): the `javac --release` mechanism.
- [OpenJDK JEP 313 — Remove the Native-Header Generation Tool](https://openjdk.org/jeps/313): moving from `javah` to `javac -h`.
- [OpenJDK JEP 367 — Remove the Pack200 Tools and API](https://openjdk.org/jeps/367): Pack200 removal.
- [OpenJDK JEP 372 — Remove the Nashorn JavaScript Engine](https://openjdk.org/jeps/372): impact on script engines.
- [OpenJDK JEP 403 — Strongly Encapsulate JDK Internals](https://openjdk.org/jeps/403): changes in accessing JDK internal APIs.
