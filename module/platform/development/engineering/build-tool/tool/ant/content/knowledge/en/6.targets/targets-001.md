# Designing Targets with a Clear Single Responsibility

In Apache Ant, a target is a named unit of work in a build file. A build file typically has multiple targets to perform stages such as preparing directories, compiling source code, running tests, packaging, and cleaning up old outputs. When designing targets, group tasks that serve the same goal into one target and give it a name that clearly expresses that goal.

Designing each target with a clear responsibility makes the build file easier to read, easier to invoke for individual tasks, easier to troubleshoot, and more convenient to adjust as the project grows. A target may contain multiple tasks; what matters is that those tasks work together toward a single meaningful outcome.

## 1. A target is a unit of work

A target is declared using the `<target>` element inside `<project>`. The `name` attribute sets the target's name, while the body inside contains the tasks that Ant executes.

Example:

```xml
<target name="prepare">
    <mkdir dir="build"/>
    <mkdir dir="build/classes"/>
</target>
```

The `prepare` target has two `<mkdir>` tasks, but they serve a single goal: preparing the directories needed for the build. This is still a clear responsibility even though the target contains multiple tasks.

Conversely, if a single target deletes old data, compiles source code, runs tests, packages a JAR, copies documentation, and sends notifications, it is bundling multiple stages with different purposes. When one step fails or a single stage needs to be run separately, users have difficulty identifying which unit of work to invoke and what the target modifies.

The design principle can be summarized as follows:

- A target represents a build goal that can be expressed concisely as a verb or verb phrase.
- The tasks inside the target all contribute to that goal.
- Independent goals or goals that may be invoked separately should be split into separate targets.
- Relationships between stages are expressed through dependencies instead of copying tasks from one target to another.

## 2. Distinguishing the responsibilities of targets and tasks

A task is a concrete action executed by Ant, such as `<mkdir>`, `<delete>`, `<javac>`, `<copy>`, or `<jar>`. A target is a named group of work that users can ask Ant to execute.

| Component | Role | Example |
|---|---|---|
| Task | Performs a specific action | `<mkdir dir="build"/>` creates a directory |
| Target | Groups tasks with the same goal into a named unit | `prepare` prepares build directories |
| Dependency | Declares a target that must complete before another target | `compile` depends on `prepare` |
| Orchestration target | Connects stages into a high-level workflow | `build` depends on `package` |

There is no need to create a separate target for every single task. For example, two commands that create an output directory and a classes directory can live together in the `prepare` target, because both serve the preparation of the build environment.

```xml
<target name="prepare" description="Prepare build directories">
    <mkdir dir="build"/>
    <mkdir dir="build/classes"/>
    <mkdir dir="build/dist"/>
</target>
```

Split targets when the work has independent meaning. For instance, `clean` removes old outputs, `compile` compiles source code, and `package` creates a distributable package. Users can invoke each target individually when they need to verify or execute a single stage.

## 3. Defining responsibility boundaries

Before writing a target, identify its inputs, main action, and the outcome it is responsible for producing. A practical approach is to state the goal as a sentence: "This target prepares ...", "This target compiles ...", or "This target packages ...". If you need multiple sentences describing unrelated outcomes, the target may be holding too many responsibilities.

### 3.1. Common targets

| Target | Primary responsibility | Typical work inside |
|---|---|---|
| `clean` | Remove previously generated build outputs | Delete the `build` directory or configured output directories |
| `prepare` | Prepare directory structure or input resources | Create classes and distribution directories, copy required configuration |
| `compile` | Compile source code | Invoke `<javac>` with source directory, destination, and classpath |
| `test` | Run automated tests | Invoke a test runner or configured testing task |
| `package` | Create a distributable package | Create a JAR, ZIP, or other output archive |
| `verify` | Check results or release conditions | Run quality checks, verify files, or check required conditions |
| `build` | Orchestrate the standard build workflow | Depend on the stages required to produce the build artifact |

The target names above are easy-to-understand conventions, not a mandatory Ant list. A project can use different names, but they should be consistent and accurately reflect each responsibility.

### 3.2. A target can contain multiple tasks

For example, the `clean` target can delete multiple output directories if they are all build-generated artifacts:

```xml
<target name="clean" description="Remove generated build output">
    <delete dir="build"/>
    <delete dir="reports/generated"/>
</target>
```

Both tasks share the same goal of removing generated outputs. If an operation deletes user data or source resources outside the build scope, it should not be added to `clean` just to group delete commands in one place.

Similarly, the `package` target can create a destination directory and then package a JAR. Both tasks serve the creation of the distributable artifact:

```xml
<target name="package" depends="compile" description="Create application JAR">
    <mkdir dir="build/dist"/>
    <jar destfile="build/dist/application.jar" basedir="build/classes"/>
</target>
```

In this example, the `compile` dependency ensures classes are already compiled before the `<jar>` task packages them. Creating the distribution directory belongs to the same packaging goal, so it can be placed directly inside the `package` target.

### 3.3. Avoiding overly large targets

An overly large target usually contains multiple distinct groups of work and makes it impossible to invoke individual stages separately. Example:

```xml
<!-- Example of a hard-to-maintain design -->
<target name="everything">
    <delete dir="build"/>
    <mkdir dir="build/classes"/>
    <javac srcdir="src/main/java" destdir="build/classes"/>
    <!-- Run tests -->
    <!-- Copy resources -->
    <!-- Package JAR -->
    <!-- Generate reports -->
</target>
```

The name `everything` does not tell the user what output they will get. The target also mixes cleanup, preparation, compilation, testing, packaging, and reporting. If a user only wants to recompile, they still have to invoke the entire chain of work.

Split it into targets with distinct goals and connect them using `depends`. That way, each stage can be invoked independently, while a high-level target still provides a convenient command for the full workflow.

### 3.4. Avoiding splitting targets too finely

Splitting targets does not mean every single task needs its own target. If a target only wraps one simple task and does not represent an independently meaningful piece of work, splitting it can make the build file longer without improving reusability or readability.

For example, if `prepare` only creates two directories for the same stage, keep those tasks in one target. Only split into `create-classes-dir` and `create-dist-dir` when those two tasks are genuinely invoked, configured, or managed independently in the project.

Good boundaries depend on build purpose, not on the number of XML lines or the number of tasks.

## 4. Connecting targets with dependencies

The `depends` attribute declares the targets that must run before the current target. This is the mechanism for modeling sequence between stages with distinct responsibilities.

Example:

```xml
<project name="sample-app" default="build" basedir=".">

    <target name="prepare">
        <mkdir dir="build/classes"/>
    </target>

    <target name="compile" depends="prepare">
        <javac srcdir="src/main/java"
               destdir="build/classes"
               includeantruntime="false"/>
    </target>

    <target name="package" depends="compile">
        <mkdir dir="build/dist"/>
        <jar destfile="build/dist/application.jar"
             basedir="build/classes"/>
    </target>

    <target name="build" depends="package"/>

</project>
```

Dependency flow:

```text
prepare  →  compile  →  package  →  build
```

When running `ant build`, Ant executes `prepare`, then `compile`, then `package`, and finally completes the `build` target. The `build` target does not need to contain tasks because its role is to provide a high-level entry point for the workflow already described by its dependencies.

This example assumes the project has source code in `src/main/java`. That directory must exist and contain valid source code for `<javac>` to compile. Depending on your project, you will also need to declare the corresponding classpath, libraries, and compiler configuration.

### 4.1. Dependencies instead of duplicating tasks

Suppose both `package` and `test` require compiled source code. Make both depend on `compile`:

```xml
<target name="compile" depends="prepare">
    <javac srcdir="src/main/java"
           destdir="build/classes"
           includeantruntime="false"/>
</target>

<target name="test" depends="compile">
    <!-- Place the project's test runner task here. -->
</target>

<target name="package" depends="compile">
    <jar destfile="build/dist/application.jar"
         basedir="build/classes"/>
</target>
```

When running `ant test`, Ant executes `compile` before `test`. When running `ant package`, Ant also executes `compile` before `package`. There is no need to copy the `<javac>` task into both targets.

The `test` snippet above only illustrates target boundaries and dependencies. To actually test the application, add the task or test runner integration that your project uses. A target named `test` containing only a comment does not run tests by itself.

### 4.2. Multiple dependencies

A target can depend on multiple targets. The list in `depends` can be separated by commas or whitespace. Ant processes dependencies in the declared order before executing the body of the dependent target.

Example:

```xml
<target name="release" depends="verify,package">
    <echo message="Release inputs are ready"/>
</target>
```

In this example, `verify` and `package` are completed before the `<echo>` task of `release` runs. Choose a dependency order that matches your project's actual requirements.

If a target is requested through multiple dependency branches in a single run, Ant executes that target only once during that run. Therefore, the shared `compile` target can be reused without repeating compilation tasks on every branch.

### 4.3. Avoiding circular dependencies

Dependencies must form a directed acyclic graph. If `compile` depends on `prepare`, but `prepare` also depends on `compile`, Ant cannot determine a valid execution order.

Example of an invalid design:

```xml
<target name="prepare" depends="compile">
    <mkdir dir="build/classes"/>
</target>

<target name="compile" depends="prepare">
    <echo message="Compile source"/>
</target>
```

Determine dependency direction according to data and workflow: the preparation step creates inputs for the compilation step, so `compile` depends on `prepare`. Do not make the preparation step depend backward on the output of the compilation step.

## 5. Designing orchestration targets and standalone targets

Build files often need both targets that perform a specific stage and orchestration targets. An orchestration target may contain no tasks; it gathers dependencies so users can invoke a single command.

For example, `compile` and `package` can run individually, while `build` represents the standard build workflow:

```xml
<project name="sample-app" default="build">

    <target name="prepare">
        <mkdir dir="build/classes"/>
    </target>

    <target name="compile" depends="prepare">
        <javac srcdir="src/main/java"
               destdir="build/classes"
               includeantruntime="false"/>
    </target>

    <target name="package" depends="compile">
        <mkdir dir="build/dist"/>
        <jar destfile="build/dist/application.jar"
             basedir="build/classes"/>
    </target>

    <target name="build" depends="package"
            description="Compile and package the application"/>

</project>
```

The following commands serve different purposes:

```bash
# Run the full default build workflow
ant

# Request only the compilation stage and its dependencies
ant compile

# Request packaging, including required dependencies
ant package
```

Standalone targets allow users to work at a granular level when needed. Orchestration targets provide a simple interface for the common workflow.

### 5.1. Keeping `clean` separate

The `clean` target is usually designed as a standalone target so users decide when old outputs should be deleted:

```xml
<target name="clean" description="Remove generated build files">
    <delete dir="build"/>
</target>
```

Every `build` run should not depend on `clean` by default if the project wants to benefit from incremental compilation based on file modification times. If `clean` is placed in the dependency chain of `build`, outputs will be deleted before every build and all necessary steps will have to run again.

If you want to provide a command to build from scratch, create a separate orchestration target:

```xml
<target name="rebuild" depends="clean,build"
        description="Clean and build from scratch"/>
```

Because the declared dependency order is `clean` followed by `build`, Ant cleans the outputs first and then runs the build workflow. Users can choose between `ant build` and `ant rebuild` depending on their needs.

## 6. Target naming conventions

Target names form the interface used by users and other targets. Good names help readers understand the work without opening the target body.

Use short, purposeful, and consistent names:

| Clear name | Unclear name | Reason |
|---|---|---|
| `prepare` | `step1` | Expresses the preparation goal rather than a position in a sequence |
| `compile` | `run2` | Clearly states the compilation task |
| `package` | `doJar` | Expresses the packaging stage without tying the name to a specific implementation detail |
| `clean` | `removeStuff` | Clearly defines the build cleanup scope |
| `verify` | `checkAll` | Expresses an intentional verification goal |
| `rebuild` | `again` | Indicates a workflow that builds again from scratch |

Verbs such as `prepare`, `compile`, `test`, `package`, `verify`, and `clean` are usually well suited for targets. When multiple variants are needed, add a scope qualifier such as `compile-main`, `compile-test`, or `package-dist`.

Avoid overly generic names like `task1`, `process`, `execute`, or `everything`, because they do not convey the target's effect. Also avoid naming targets after temporary implementation details if that name does not reflect the goal of the work.

## 7. Using description to document targets

The `description` attribute provides a short description for a target. It helps users understand the target's goal when listing targets with `ant -p`:

```xml
<target name="clean" description="Remove generated build output">
    <delete dir="build"/>
</target>

<target name="compile" depends="prepare"
        description="Compile main Java sources">
    <javac srcdir="src/main/java"
           destdir="build/classes"
           includeantruntime="false"/>
</target>
```

A description should describe the result or purpose rather than repeating the target name verbatim. For example, `Compile main Java sources` clearly explains the scope of `compile`.

For orchestration targets that contain no tasks, `description` is especially useful because it helps users understand why the target exists and which stages it connects.

## 8. Verifying target design

After writing a build file, you can list targets and their descriptions using:

```bash
ant -p
```

To view Ant diagnostic information when investigating the execution environment:

```bash
ant -diagnostics
```

Try invoking each standalone target to confirm that responsibility boundaries are practical:

```bash
ant prepare
ant compile
ant package
ant build
ant clean
```

The commands above are examples matching the declared build file. Not every project will have all of those targets. If a target is designed as a standalone stage, verify that it can be invoked directly and that its dependencies prepare all required inputs.

When reviewing logs, pay attention to the order in which targets execute. If a target does unrelated things or needs to run another target by copying tasks, consider separating responsibilities and using `depends`.

## 9. Common target design mistakes

| Issue | Consequence | How to improve |
|---|---|---|
| One target does everything | Hard to run individual stages, long logs, and hard to pinpoint failures | Split independent stages into separate targets and connect them with dependencies |
| Every task has its own target | Build file has too many tiny targets, creating noise in names and dependencies | Group tasks serving the same goal into one target |
| Duplicating tasks across targets | Same work must be updated in multiple places, easily causing drift | Move shared work into a separate target and declare a dependency |
| Generic target names | Users cannot guess what the target will do | Use goal-oriented verbs such as `compile`, `package`, `clean` |
| Circular dependencies | Ant cannot determine a valid execution order | Redraw the input-to-output flow so dependencies point in one direction only |
| `clean` always inside `build` | Every build deletes previous outputs, losing incremental benefits | Keep `clean` separate and create `rebuild` when cleaning before building is needed |
| Orchestration target full of implementation details | High-level workflow is hard to read and hard to change | Keep orchestration targets focused primarily on connecting stage targets |
| Target does not clearly describe its outcome | Users do not know when to invoke it | Add `description` and name it according to its responsibility |

Not every target needs to be split or orchestrated. Base your decisions on whether it needs to be invoked separately, reusability, output independence, and how easy the build file is to understand.

## 10. Complete responsibility-based example

The following example illustrates how to separate responsibilities in a small build file:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="sample-app" default="build" basedir=".">

    <property name="src.dir" value="src/main/java"/>
    <property name="build.dir" value="build"/>
    <property name="classes.dir" value="${build.dir}/classes"/>
    <property name="dist.dir" value="${build.dir}/dist"/>

    <target name="clean" description="Remove generated output">
        <delete dir="${build.dir}"/>
    </target>

    <target name="prepare" description="Create build directories">
        <mkdir dir="${classes.dir}"/>
        <mkdir dir="${dist.dir}"/>
    </target>

    <target name="compile" depends="prepare"
            description="Compile main Java sources">
        <javac srcdir="${src.dir}"
               destdir="${classes.dir}"
               includeantruntime="false"/>
    </target>

    <target name="package" depends="compile"
            description="Create the application JAR">
        <jar destfile="${dist.dir}/${ant.project.name}.jar"
             basedir="${classes.dir}"/>
    </target>

    <target name="build" depends="package"
            description="Compile and package the application"/>

    <target name="rebuild" depends="clean,build"
            description="Clean and build from scratch"/>

</project>
```

Responsibilities of each target:

| Target | Responsibility | Main outcome |
|---|---|---|
| `clean` | Remove build-generated outputs | The `build` directory is removed |
| `prepare` | Create directories needed for later steps | Classes and distribution directories exist |
| `compile` | Compile Java source code | `.class` files in `build/classes` |
| `package` | Package classes into a JAR | JAR in `build/dist` |
| `build` | Orchestrate the standard workflow | Completes compilation and packaging |
| `rebuild` | Clean outputs and then run build | Artifacts are recreated from scratch |

Dependency flow:

```text
                    ┌──────────────┐
                    │    clean     │
                    └──────┬───────┘
                           │
                           v
                    ┌──────────────┐
                    │    rebuild   │
                    └──────┬───────┘
                           │ depends on clean, build
                           v
┌─────────┐   ┌─────────┐   ┌─────────┐   ┌─────────┐
│ prepare │ → │ compile │ → │ package │ → │  build  │
└─────────┘   └─────────┘   └─────────┘   └─────────┘
```

The diagram emphasizes that `clean` is not a dependency of `build`. The `rebuild` target is a separate choice for cases where outputs need to be deleted before running the build workflow. Running `ant build` does not invoke `clean` automatically.

The example requires `src/main/java` with Java source files to compile. Depending on the application, add the corresponding classpath, resources, compiler configuration, and testing steps. Targets should still maintain distinct goals as the build file grows.

## 11. Target design checklist

- [ ] Each target has a name describing a specific goal or stage.
- [ ] The tasks within a target all serve that goal.
- [ ] Stages that need to be invoked individually are separated into their own targets.
- [ ] Shared work is reused through dependencies instead of copying tasks.
- [ ] Orchestration targets express the high-level workflow through clear dependencies.
- [ ] Dependencies flow from inputs to outputs without forming cycles.
- [ ] `clean` is kept separate from the regular build workflow when incremental builds are desired.
- [ ] Targets have a `description` when a description helps users understand their purpose.
- [ ] Stage targets can be invoked directly and their execution order can be observed in the logs.

Designing targets with a clear single responsibility turns an Ant build file into a structured workflow description. Users can invoke a single stage when needed, while orchestration targets connect stages into a unified process. As a project grows, this organization lets you modify individual steps without rewriting or duplicating the entire build logic.
