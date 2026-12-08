# Designing Clean, Check, and Release Targets That Can Run Independently in Apache Ant

In Apache Ant, `target` is the unit for organizing steps of the build process. An easy-to-use buildfile typically provides a few clear entry-point targets: a target to clean old build artifacts, a target to check source code, and a target to create a release. Users can invoke each target directly from the command line, while Ant automatically runs dependent targets in the proper order.

"Running independently" here means that a user can choose a target as a starting point—such as `ant clean`, `ant check`, or `ant release`. A target can still declare `depends` to ensure required preparation steps are executed. Good design gives targets a clear contract that does not rely on whether the user happened to run some other target beforehand.

## 1. Goals when designing targets

A buildfile may be invoked from an IDE, a CI server, a developer's terminal, or a release script. These entry points need predictable behavior. When designing targets, define clearly:

- **Task:** what does the target clean, verify, or produce?
- **Inputs:** which sources, libraries, configs, or prior-step artifacts does the target need?
- **Outputs:** where does the target write files and what are their names?
- **Prerequisites:** which targets must run first?
- **Impact:** does the target delete data, overwrite files, or send artifacts to external systems?

Targets can be grouped into three categories:

| Group | Examples | Responsibility |
|---|---|---|
| Core operational targets | `init`, `compile`, `test`, `package` | Perform a specific stage |
| Entry-point / verification targets | `check`, `verify` | Group required checks into an easy-to-call command |
| Artifact-management targets | `clean`, `release`, `clean-release` | Clean generated outputs or prepare release outputs |

The names above are conventions chosen by the project. Ant does not force targets to follow a fixed set of names.

## 2. Targets can be invoked directly while still having dependencies

When running:

```bash
ant check
```

Ant finds target `check`, runs the targets listed in its `depends` attribute first, and then executes the body of `check`. Therefore, target `check` can serve as an independent entry point even if it only gathers other verification steps.

Example:

```xml
<target name="compile" depends="init">
    <!-- Compile main source code -->
</target>

<target name="test" depends="compile">
    <!-- Compile and run tests -->
</target>

<target name="check" depends="test"
        description="Compile and run tests">
</target>
```

Users only need to invoke `ant check`. Ant automatically follows the chain `init` → `compile` → `test` → `check`. Users do not need to be instructed to manually run each target in the right order.

Dependencies are declared by target name, separated by commas. For example, `depends="check,package"` means running `check` and `package` before the current target. Within a single Ant invocation, each target in the dependency graph executes once, even when multiple branches depend on it.

```mermaid
flowchart TD
    I["init"] --> C["compile"]
    C --> TC["test-compile"]
    TC --> T["test"]
    T --> CH["check"]
    C --> P["package"]
    CH --> R["release"]
    P --> R
    CL["clean"]
    CL --> CR["clean-release"]
    R --> CR
```

The diagram shows prerequisite targets placed ahead of dependent targets. `clean` is a separate branch; `clean-release` explicitly requests cleaning first and then releasing.

## 3. Designing the `clean` target

`clean` is responsible for deleting artifacts generated during the build, such as compiled class directories, JAR files, and staging directories. It usually does not need dependencies on `compile`, `test`, or `package`.

```xml
<property name="build.dir" location="build"/>

<target name="clean" description="Remove automatically generated build outputs">
    <delete dir="${build.dir}"/>
</target>
```

With this configuration, the command:

```bash
ant clean
```

deletes the `build` directory. If the directory does not exist yet, the `delete` task still completes normally.

When designing `clean`, follow these principles:

- Delete only directories or files that the buildfile owns and can regenerate.
- Use properties for output directories so the deletion location stays consistent with where artifacts are written.
- Do not delete `src`, `lib`, user-managed config files, or environment data.
- Do not make `clean` a default dependency of `compile`, `check`, or `release`; doing so causes every build to delete outputs before working and loses the benefits of incremental builds.
- If a release from a clean state is needed, provide a separate target such as `clean-release` or instruct users to run `ant clean release`.

`clean` should be repeatable. Running `ant clean` twice in a row should not fail simply because the output directory was already deleted on the first run.

## 4. Designing verification targets

A verification target is often an entry point invoked frequently by developers and CI. It can combine compilation, test compilation, unit test execution, formatting checks, or static analysis.

Do not let `check` assume that the user already ran another target in the terminal beforehand. Declare all prerequisites with `depends`:

```xml
<target name="init">
    <mkdir dir="${classes.dir}"/>
    <mkdir dir="${test.classes.dir}"/>
</target>

<target name="compile" depends="init">
    <javac srcdir="${src.dir}"
           destdir="${classes.dir}"
           includeantruntime="false"/>
</target>

<target name="test-compile" depends="compile">
    <javac srcdir="${test.src.dir}"
           destdir="${test.classes.dir}"
           includeantruntime="false">
        <classpath refid="test.classpath"/>
    </javac>
</target>

<target name="test" depends="test-compile">
    <!-- Run test runner -->
</target>

<target name="check" depends="test"
        description="Compile and run tests"/>
```

Here, `check` is a composite target. It needs no direct tasks if its prerequisite targets already perform all the work. When the project adds static analysis, you can add a `static-check` target and include it in `check`'s dependency list.

```xml
<target name="check" depends="static-check,test"
        description="Run static checks and tests"/>
```

Verification targets should return a failure status when errors are detected. For example, if using the `java` task to run a test runner in a separate process, enable `failonerror="true"` so a child process error fails the build:

```xml
<target name="test" depends="test-compile">
    <java classname="org.junit.runner.JUnitCore"
          fork="true"
          failonerror="true">
        <classpath refid="test.classpath"/>
        <arg value="com.example.MainTest"/>
    </java>
</target>
```

This example uses JUnit 4.13.2 and Hamcrest 1.3 placed in the `lib` directory. If your project uses another testing framework, replace the test runner execution with the appropriate task or command while keeping the same contract: target `test` must fail the build when tests fail.

## 5. Designing packaging and release targets

Releasing should depend on quality conditions and required artifacts. You can separate `package` and `release` so the two operations can be invoked individually:

- `package`: creates the JAR file from compiled classes.
- `release`: requires checks to pass, requires the JAR file, and places that file into a staging directory.

Example:

```xml
<property name="archive.name" value="sample-app.jar"/>
<property name="archive.file"
          location="${build.dir}/libs/${archive.name}"/>
<property name="release.dir" location="${build.dir}/release"/>

<target name="package" depends="compile"
        description="Package the application into a JAR">
    <mkdir dir="${build.dir}/libs"/>
    <jar destfile="${archive.file}" basedir="${classes.dir}">
        <manifest>
            <attribute name="Main-Class" value="com.example.Main"/>
        </manifest>
    </jar>
</target>

<target name="release" depends="check,package"
        description="Verify and prepare release JAR">
    <mkdir dir="${release.dir}"/>
    <copy file="${archive.file}"
          todir="${release.dir}"
          overwrite="true"/>
</target>
```

When running `ant release`, Ant executes `check` and `package` first. If verification fails, the build stops and target `release` is not executed. If all conditions pass, the JAR file is placed in `build/release`.

The example above only prepares the release in a local directory. If the project needs to upload to a repository, registry, or server, place that operation in a separate target such as `publish`, depending on `release`. That way, creating artifacts and sending artifacts externally have distinct entry points and impacts.

## 6. Complete buildfile example

Suppose a project has the structure:

```text
project/
├── build.xml
├── lib/
│   ├── junit-4.13.2.jar
│   └── hamcrest-core-1.3.jar
└── src/
    ├── main/java/com/example/Main.java
    └── test/java/com/example/MainTest.java
```

The buildfile below provides entry points `clean`, `check`, `package`, `release`, and `clean-release`. The example uses JUnit 4 to illustrate the `test` target; a real project needs source code and the two corresponding test JAR files.

```xml
<project name="sample-app" default="check" basedir=".">

    <!-- Paths and artifact names are declared centrally. -->
    <property name="src.dir" location="src/main/java"/>
    <property name="test.src.dir" location="src/test/java"/>
    <property name="lib.dir" location="lib"/>
    <property name="build.dir" location="build"/>
    <property name="classes.dir" location="${build.dir}/classes"/>
    <property name="test.classes.dir" location="${build.dir}/test-classes"/>
    <property name="archive.name" value="sample-app.jar"/>
    <property name="archive.file"
              location="${build.dir}/libs/${archive.name}"/>
    <property name="release.dir" location="${build.dir}/release"/>

    <path id="test.classpath">
        <pathelement location="${classes.dir}"/>
        <pathelement location="${test.classes.dir}"/>
        <pathelement location="${lib.dir}/junit-4.13.2.jar"/>
        <pathelement location="${lib.dir}/hamcrest-core-1.3.jar"/>
    </path>

    <!-- Remove build-generated artifacts. -->
    <target name="clean"
            description="Remove the entire build directory">
        <delete dir="${build.dir}"/>
    </target>

    <!-- Create required output directories. -->
    <target name="init">
        <mkdir dir="${classes.dir}"/>
        <mkdir dir="${test.classes.dir}"/>
    </target>

    <!-- Compile main source code. -->
    <target name="compile" depends="init">
        <javac srcdir="${src.dir}"
               destdir="${classes.dir}"
               includeantruntime="false"/>
    </target>

    <!-- Compile test source code. -->
    <target name="test-compile" depends="compile">
        <javac srcdir="${test.src.dir}"
               destdir="${test.classes.dir}"
               includeantruntime="false">
            <classpath refid="test.classpath"/>
        </javac>
    </target>

    <!-- Run JUnit; failing tests fail the build. -->
    <target name="test" depends="test-compile">
        <java classname="org.junit.runner.JUnitCore"
              fork="true"
              failonerror="true">
            <classpath refid="test.classpath"/>
            <arg value="com.example.MainTest"/>
        </java>
    </target>

    <!-- Entry point for the verification workflow. -->
    <target name="check" depends="test"
            description="Compile and run unit tests"/>

    <!-- Create JAR; can be invoked separately via ant package. -->
    <target name="package" depends="compile"
            description="Package the application into a JAR">
        <mkdir dir="${build.dir}/libs"/>
        <jar destfile="${archive.file}" basedir="${classes.dir}">
            <manifest>
                <attribute name="Main-Class" value="com.example.Main"/>
            </manifest>
        </jar>
    </target>

    <!-- Stage only when both checks and packaging succeed. -->
    <target name="release" depends="check,package"
            description="Verify and prepare release JAR">
        <mkdir dir="${release.dir}"/>
        <copy file="${archive.file}"
              todir="${release.dir}"
              overwrite="true"/>
    </target>

    <!-- Optional entry point to produce a release from clean outputs. -->
    <target name="clean-release" depends="clean,release"
            description="Clean build and create a new release"/>

</project>
```

In this buildfile, `default="check"` means running `ant` without a target name executes the verification workflow. Users can still invoke each public target directly. `clean-release` is an explicit choice when you want to delete the entire build directory before checking and recreating the release.

## 7. Common commands

| Command | Behavior |
|---|---|
| `ant` | Runs the default target `check` |
| `ant clean` | Deletes the `build` directory |
| `ant check` | Compiles and runs unit tests |
| `ant package` | Compiles and creates the JAR |
| `ant release` | Verifies, packages, and stages the JAR |
| `ant clean-release` | Cleans old outputs and runs the release workflow |
| `ant clean release` | Runs the two specified targets sequentially within the same Ant invocation |
| `ant -f path/to/build.xml release` | Selects a specific buildfile and invokes target `release` |
| `ant -p` | Lists targets with help descriptions |

When providing a buildfile to a team, document public targets and their meanings in the README or developer documentation. The `description` attribute lets Ant's help command display each target's purpose.

## 8. Dependencies, ordering, and independence

### Dependencies describe prerequisites

`depends` is a dependency graph, not a regular function call. Ant resolves dependencies before running the body of the requested target. If a target needs compiled classes, make that target depend on `compile`; do not require users to remember to run `ant compile` first.

### Order in the dependency list matters

With `depends="check,package"`, Ant processes dependencies in the declared order, along with each target's transitive dependencies. This ensures `release` runs only after both verification and packaging complete. Avoid having two targets write to the same file or directory in a way that relies on an undocumented ordering.

### Each target runs once per invocation

If both `check` and `package` depend on `compile`, when invoking `ant release`, target `compile` is not run repeatedly just because it appears in two branches. This lets the dependency graph share foundational steps.

### Avoiding circular dependencies

Do not make `compile` depend on `check` while `check` depends on `compile`. A dependency cycle prevents Ant from scheduling targets validly. Establish direction from foundational steps to composite steps: `init` → `compile` → `test` → `check` → `release`.

### An independent target does not mean a target without dependencies

`ant release` is an independent command for the user because it pulls in `check` and `package` automatically. `release` still has dependencies; those very dependencies make this entry point safe and easy to use.

## 9. Common design mistakes

| Design pattern | Problem | How to adjust |
|---|---|---|
| `compile` depends on `clean` | Every compile deletes all outputs; loses incremental builds | Keep `clean` independent; create `clean-release` if clean builds are needed |
| `release` does not depend on `check` | Can create a release even if tests have not run or failed in a previous invocation | Put the verification target in `release`'s dependencies |
| `check` assumes the user already ran `compile` | Running `ant check` directly may lack classes or output directories | Declare dependencies from `check` through `test` to `compile` |
| Verification target ignores failing exit codes | CI may report success even when tests fail | Configure tasks or child processes to propagate errors back to Ant |
| `clean` deletes shared data directories | Can lose data created by users or the environment | Delete only build-owned directories, declared via dedicated properties |
| `release` packages, uploads, and notifies all at once | Hard to identify which step failed and hard to reuse local artifacts | Separate `package`, `release` (staging), and `publish` (external delivery) |
| Multiple targets write to the same output | Result depends on execution order or which target was called | Assign a single target to own each output |
| Circular dependencies exist | Ant cannot resolve the target graph | Reorder dependencies from foundational steps toward composite steps |

## 10. Repeatability and predictable outputs

An operable target should produce outputs in fixed locations and be safe to re-invoke. Some helpful practices:

- Centralize output paths such as `build.dir`, `classes.dir`, `archive.file`, and `release.dir` in the property section at the top of the buildfile.
- Have `init` create required directories; do not require users to create them beforehand.
- Ensure verification tasks return appropriate error codes when conditions fail.
- Clearly specify which targets are permitted to delete or overwrite artifacts.
- Make `release` always stage from the exact file produced by `package`.
- Use `clean-release` when leftover stale classes must be removed, such as after a source file has been deleted.

Standard Ant properties are immutable once set. Therefore, declare configuration such as source directories, build directories, and archive names at project level rather than trying to mutate properties inside targets according to execution order. If builds need multiple environments, design input properties explicitly via config files or command-line parameters.

## 11. Self-check exercises

**Exercise 1.** Why should `compile` not depend on `clean`?

**Answer:** Because every invocation of `compile` would delete outputs before compiling, losing incremental build benefits and giving the target a destructive side effect outside its compilation responsibility. Invoke `clean` separately or create a `clean-release` target.

**Exercise 2.** A developer runs `ant release`. Which steps should be guaranteed to run beforehand?

**Answer:** Target `release` should depend on a verification target such as `check` and an artifact-creating target such as `package`. Those targets in turn declare their own dependencies, for example `test` → `test-compile` → `compile` → `init`.

**Exercise 3.** Can `check` be an empty target?

**Answer:** Yes. If `check` serves only as a composite target and all work resides in its dependency targets, its body can be empty. `depends` still causes Ant to run the necessary steps.

**Exercise 4.** When should `clean-release` be used instead of `release`?

**Answer:** Use `release` for normal release workflows when dependencies ensure the necessary outputs. Use `clean-release` when you want to delete all old build artifacts first, avoiding leftover classes or extra files.

**Exercise 5.** Should the `release` target upload the JAR to a server by itself?

**Answer:** That depends on project conventions. An easy-to-control design typically separates preparing local artifacts (`release`) from sending artifacts externally (`publish`), so artifacts can be verified before causing external side effects.

## Conclusion

Designing independent targets starts from entry points with clear responsibilities. `clean` removes build artifacts, `check` gathers verification steps, `package` creates the artifact, and `release` prepares the artifact only after required conditions succeed. Dependencies describe ordering and prerequisites, while the default target gives the `ant` command predictable behavior. Separating these responsibilities lets developers and CI invoke each workflow directly, repeatably, and with predictable results.
