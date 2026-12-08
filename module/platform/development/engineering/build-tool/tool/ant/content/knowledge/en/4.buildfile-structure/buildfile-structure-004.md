# Default Target and Execution Timing of Project-Level Tasks

In Apache Ant, the `default` attribute on the `<project>` tag specifies the default target: the target Ant runs when the user invokes a build without naming a target. Alongside tasks located inside targets, `build.xml` can also declare tasks directly under `<project>`. These are called **top-level tasks** (project-level tasks). Ant executes them before starting any target.

These two mechanisms solve different problems. The default target chooses the entry point of the build flow; top-level tasks perform project-level initialization before that flow begins. To understand everything an Ant command will execute, you must examine the selected target, target dependencies, and any tasks placed outside targets.

## 1. What Is the Default Target?

An Ant project typically declares a default target using the `default` attribute on the `<project>` element:

~~~xml
<project name="sample-app" default="dist" basedir=".">

    <target name="init">
        <mkdir dir="build/classes"/>
    </target>

    <target name="compile" depends="init">
        <!-- Compile source code -->
    </target>

    <target name="dist" depends="compile">
        <!-- Create the distributable artifact -->
    </target>

</project>
~~~

In this example, `dist` is the default target. When running:

~~~bash
ant
~~~

Ant selects the `dist` target. Before executing the body of `dist`, Ant executes the targets that `dist` depends on—`compile`, and then `init`—according to the dependency graph. Thus, the default target is the starting point of the build when the command line does not request a specific target.

The default target name does not have to be `dist`, `build`, or `main`. It can be any declared target, including a `help` target that simply prints usage instructions. The `default` attribute holds a target name, not a shell command or a task.

### 1.1. The Default Target Is Used Only When No Target Is Specified

If the user invokes Ant with one or more target names, Ant executes the requested targets and their dependencies. The default target does not run automatically in addition to them.

Example for a project with `default="dist"`:

~~~bash
# Runs the dist target because no target is specified
ant

# Runs only the compile target along with its dependencies
ant compile

# Runs clean and then dist in the order requested on the command line
ant clean dist
~~~

When invoking `ant compile`, Ant does not run `dist` merely because `dist` is the default target. When invoking `ant clean dist`, Ant processes the requested targets in command-line order; each target's dependencies are executed before that target. A target already executed during the same project invocation will not be executed again just because another target also depends on it.

If `default` is not declared, callers should specify a target explicitly rather than relying on Ant choosing the first target in the file. Example:

~~~bash
ant -f build.xml compile
~~~

### 1.2. The Default Target Is Not Necessarily the First Target in the File

Ant does not use the position of the first `<target>` to override the meaning of the `default` attribute. The default target is determined by the `default` value on `<project>`.

~~~xml
<project name="sample-app" default="release">

    <target name="help">
        <echo message="Use ant compile, ant test or ant release"/>
    </target>

    <target name="clean">
        <delete dir="build"/>
    </target>

    <target name="compile" depends="clean">
        <echo message="Compile application"/>
    </target>

    <target name="release" depends="compile">
        <echo message="Prepare release"/>
    </target>

</project>
~~~

Here `help` is declared first, yet running `ant` still selects `release`. To view the usage message, the user must run `ant help`. Target declaration order in XML does not replace the default configuration.

### 1.3. Default Target and Dependencies Are Two Different Selection Levels

`default` selects the root target when no target is given on the command line. `depends` specifies which targets must run before that target.

~~~xml
<project name="sample-app" default="package">

    <target name="init">
        <mkdir dir="build/classes"/>
    </target>

    <target name="compile" depends="init">
        <echo message="Compile source"/>
    </target>

    <target name="test" depends="compile">
        <echo message="Run tests"/>
    </target>

    <target name="package" depends="test">
        <echo message="Create JAR"/>
    </target>

</project>
~~~

The command `ant` selects `package`, then walks dependencies to execute `init`, `compile`, `test`, and finally `package`. The command `ant compile` only requires `init` and `compile`. No target runs automatically simply because it appears in the file.

## 2. What Are Project-Level Tasks?

A project-level task is a task declared directly inside `<project>`, outside the body of any `<target>`.

~~~xml
<project name="sample-app" default="compile">

    <property name="build.dir" location="build"/>
    <property name="classes.dir" location="${build.dir}/classes"/>
    <echo message="Preparing Ant project"/>

    <target name="compile">
        <mkdir dir="${classes.dir}"/>
        <echo message="Compile application"/>
    </target>

</project>
~~~

In the example above:

- The two `<property>` tasks are declared at the project level.
- The first `<echo>` task is also at the project level.
- The `<mkdir>` and `<echo>` tasks inside the `compile` target run only when the `compile` target is executed.

Project-level tasks are commonly used to load properties, declare extension tasks, prepare shared configuration, or print initialization messages. They do not belong to the target dependency graph and do not require other targets to depend on them.

Common configurations placed at the project level include:

- `<property>` to load configuration files, read environment variables, or set default values.
- `<taskdef>` and `<typedef>` to register custom tasks or datatypes.
- `<echo>` to print initialization info or build configuration notices.
- Other configuration tasks that must be ready before any target executes.

Datatypes such as `<path>` can also be declared at the project level with `id` so targets can reference them. Distinguish declaring a datatype/reference from executing a task: for example, `<path>` describes a set of paths, whereas `<javac>` performs compilation.

## 3. When Do Project-Level Tasks Run?

Ant executes top-level tasks before starting any target in the project. Top-level tasks execute in the order they appear at the project level in the build file.

The general sequence can be visualized as follows:

~~~text
Invoke ant command
     |
     v
Start JVM running Ant
     |
     v
Read and configure build project
     |
     v
Execute top-level tasks
(in declaration order at project level)
     |
     v
Select target(s) to run
(default if command line omits target)
     |
     v
Execute target dependencies
     |
     v
Execute tasks in target
     |
     v
Finish project run
~~~

Example:

~~~xml
<project name="sample-app" default="package">

    <echo message="A. Top-level task"/>
    <property name="build.dir" location="build"/>

    <target name="init">
        <echo message="B. init target"/>
    </target>

    <target name="compile" depends="init">
        <echo message="C. compile target"/>
    </target>

    <target name="package" depends="compile">
        <echo message="D. package target"/>
    </target>

</project>
~~~

When running `ant`, the message order is:

~~~text
A. Top-level task
B. init target
C. compile target
D. package target
~~~

If running `ant compile`, the order is:

~~~text
A. Top-level task
B. init target
C. compile target
~~~

The project-level task still runs even though the default target `package` is not selected. The `package` target does not run during `ant compile`, yet the top-level tasks have already executed before Ant runs `compile`.

The XML order of targets does not mean Ant executes all targets sequentially from top to bottom. Only the requested target, default target, and their dependencies participate in the run. The file-order rule at the project level applies among top-level tasks themselves.

## 4. Top-Level Tasks Are Not Part of the Dependency Graph

An important point is that project-level tasks are not targets. Therefore, they cannot have a `depends` attribute to require another target to run first, and targets cannot reference them directly as a dependency.

The following example is structurally invalid in concept:

~~~xml
<project name="sample-app" default="compile">

    <target name="compile" depends="prepare-config">
        <javac srcdir="src" destdir="build/classes"/>
    </target>

    <property name="build.dir" location="build"/>

</project>
~~~

`depends` only accepts target names. `prepare-config` must be an actual target if listed in a dependency. A `<property>` task at the project level does not create a target of that name.

If a step must run via dependencies, place it inside a target:

~~~xml
<project name="sample-app" default="compile">

    <target name="prepare-config">
        <echo message="Prepare configuration"/>
        <mkdir dir="build"/>
    </target>

    <target name="compile" depends="prepare-config">
        <javac srcdir="src/main/java"
               destdir="build/classes"
               includeantruntime="false"/>
    </target>

</project>
~~~

Now `prepare-config` runs only when it lies in the dependency flow of the invoked target. If the user invokes a target that does not depend on `prepare-config`, that preparation step will not run.

Conversely, if the work is shared configuration required before any target, a project-level task may be appropriate. For instance, loading a property file or registering custom tasks typically needs to be ready before targets start.

## 5. Top-Level Tasks Still Run When Explicit Targets Are Invoked

A common misconception is that only tasks inside the selected target will run. In reality, top-level tasks have already executed before Ant begins the requested target.

~~~xml
<project name="sample-app" default="release">

    <echo message="Build configuration is loading"/>
    <property file="build.properties"/>

    <target name="help">
        <echo message="Available targets: compile, test, release"/>
    </target>

    <target name="compile">
        <echo message="Compile source"/>
    </target>

    <target name="release" depends="compile">
        <echo message="Prepare release"/>
    </target>

</project>
~~~

When running `ant help`, Ant still executes `echo` and loads `build.properties` at the project level before running the `help` target. When running `ant compile`, those two project-level tasks still run before `compile`.

This has a practical consequence: do not put heavy operations or side effects at the project level if only certain targets need them. For example, avoid downloading large dependencies, deleting directories, calling remote services, or deploying the application in a top-level task just to configure one target. Those operations would execute even when the user merely invokes `help`, `clean`, or an unrelated target.

If an operation is needed only for a specific workflow, place it in a dedicated target and wire it with `depends`. That makes execution timing explicit and easier to control.

## 6. Ordering Among Top-Level Tasks and Property Effects

Top-level tasks execute in the order they appear at the project level. This order is especially important for the `<property>` task because Ant properties are write-once: once a property is set, a later `<property>` task with the same name normally does not overwrite the existing value.

Example:

~~~xml
<project name="sample-app" default="show-version">

    <property file="build.properties"/>
    <property name="release.version" value="0.1.0-SNAPSHOT"/>

    <target name="show-version">
        <echo message="Version: ${release.version}"/>
    </target>

</project>
~~~

If `build.properties` contains:

~~~properties
release.version=2.3.0
~~~

then the property file is loaded first and the value `2.3.0` is kept. The default value `0.1.0-SNAPSHOT` is used only if the file does not supply that property.

If you reverse the order:

~~~xml
<property name="release.version" value="0.1.0-SNAPSHOT"/>
<property file="build.properties"/>
~~~

then the default value has already been set first; the property file does not replace it. Therefore, when designing configuration, load higher-priority sources first and declare fallback defaults afterward.

Properties passed from the command line, such as `-Drelease.version=2.4.0`, are user properties and take precedence over values set by normal `<property>` tasks. You can run:

~~~bash
ant -Drelease.version=2.4.0 show-version
~~~

In that case the target uses `2.4.0`, even if the property file or default declaration specifies a different version.

Common configuration precedence order:

~~~text
Property passed from command line (-D)
              |
              v
Property loaded from configuration file
              |
              v
Default value in build.xml
              |
              v
Target uses property
~~~

This is an order of precedence to design intentionally; keep in mind that Ant's property mechanism is first-value-wins for normal assignments, while user properties passed from the command line have higher priority.

## 7. Using Top-Level Tasks to Load Configuration and Register Extension Tasks

A build file can use top-level tasks to prepare capabilities needed by multiple targets.

Example loading environment variables and a property file:

~~~xml
<project name="sample-app" default="compile">

    <property environment="env"/>
    <property file="build.properties"/>
    <property name="build.dir" location="build"/>

    <target name="show-environment">
        <echo message="JAVA_HOME=${env.JAVA_HOME}"/>
        <echo message="Build directory=${build.dir}"/>
    </target>

    <target name="compile">
        <mkdir dir="${build.dir}/classes"/>
        <javac srcdir="src/main/java"
               destdir="${build.dir}/classes"
               includeantruntime="false"/>
    </target>

</project>
~~~

The `<property environment="env"/>` task imports environment variables under the `env` prefix, allowing references such as `${env.JAVA_HOME}`. The property file can supply project-specific settings. Targets share the prepared values.

The `<taskdef>` task is also commonly declared at the project level to register extension tasks before targets use them:

~~~xml
<project name="sample-app" default="verify">

    <path id="custom.tasks.classpath">
        <fileset dir="tools">
            <include name="*.jar"/>
        </fileset>
    </path>

    <taskdef resource="com/example/ant/tasks.properties"
             classpathref="custom.tasks.classpath"/>

    <target name="verify">
        <!-- Invoke custom task registered at project level. -->
        <checkconfiguration/>
    </target>

</project>
~~~

This example illustrates registering tasks via a resource; the resource name, JAR, and task name must match the actual extension library. If a target uses a task before it is registered, Ant may report an unrecognized task. Placing registration at the project level ensures the task is ready before any target runs.

Not every declaration needs to be a top-level task. Elevate configuration to the project level only when it truly serves as shared project setup. Configuration serving only one target should stay close to that target so readers can see its scope.

## 8. Target Conditions Do Not Control Top-Level Tasks

Targets can use `if` or `unless` to decide whether tasks inside the target are executed. These attributes check whether a property exists. They do not apply retroactively to top-level tasks.

Example:

~~~xml
<project name="sample-app" default="build">

    <condition property="is.windows">
        <os family="windows"/>
    </condition>

    <echo message="Project configuration initialized"/>

    <target name="windows-setup" if="is.windows">
        <echo message="Run Windows-specific setup"/>
    </target>

    <target name="build" depends="windows-setup">
        <echo message="Build application"/>
    </target>

</project>
~~~

The `<condition>` and `<echo>` tasks at the project level still execute before targets begin. Only if the `is.windows` property is set will the tasks inside `windows-setup` execute. If the property is unset, the body of `windows-setup` is skipped.

Keep in mind that `if`/`unless` on a target does not turn the target into an optional dependency: targets declared in `depends` are still evaluated and processed along the dependency graph; the condition governs execution of the tasks inside the target. Therefore, if you need to skip an entire branch of work, design the dependency graph and target conditions carefully rather than assuming `if` prevents the target from appearing in the execution flow.

## 9. Top-Level Tasks and Targets When Multiple Targets Are Invoked

A single Ant invocation can specify multiple targets:

~~~bash
ant clean compile test
~~~

Within one project invocation, top-level tasks run first. Ant then processes the targets in the order requested on the command line, executing dependencies before each target. A target that has already run will not run again in the same invocation merely because a subsequent target also depends on it.

Example:

~~~xml
<project name="sample-app" default="release">

    <echo message="Project-level initialization"/>

    <target name="clean">
        <echo message="Clean"/>
    </target>

    <target name="compile">
        <echo message="Compile"/>
    </target>

    <target name="test" depends="compile">
        <echo message="Test"/>
    </target>

    <target name="release" depends="test">
        <echo message="Release"/>
    </target>

</project>
~~~

The command `ant clean release` has the following overall order:

~~~text
Project-level initialization
clean
compile
 test
release
~~~

`compile` and `test` run due to `release`'s dependencies; `clean` runs first because it was listed first on the command line. The project-level task runs only once before the targets, not repeatedly before each listed target.

If a target invokes another build using `<ant>` or `<subant>`, the sub-build has its own project context. The sub-build reads its own project configuration, runs its own top-level tasks, and selects a target based on the requested target or the sub-build's default. Do not confuse the parent build's top-level tasks with the sub-build's top-level tasks.

## 10. When to Place a Task at the Project Level vs. Inside a Target

Choose placement based on execution timing and scope.

| Need | Suitable location | Reason |
|---|---|---|
| Load shared property files | Project level | Targets need configuration before starting |
| Register custom Ant tasks used across multiple targets | Project level | Tasks must be recognized before targets use them |
| Print general configuration info | Project level | Desired to appear on every project run |
| Create build directory only during compile | `init` or `compile` target | Needed only when the compile flow is invoked |
| Delete output directory | `clean` target | Should not delete data when users run `help` or another target |
| Compile source code | `compile` target | A distinct build step that can be explicitly selected and depended upon |
| Run tests | `test` target | Runs only when the test/verify flow requires it |
| Upload or deploy | Dedicated conditional target | Has side effects; should be invoked explicitly or via a controlled pipeline |

A practical rule of thumb: if a task must run before every target so the project can be configured properly, place it at the project level. If a task is needed only for a particular build workflow, place it inside a target and use `depends` to express relationships.

Avoid using top-level tasks as a dumping ground for all build commands. Doing so can cause commands like `ant help` or `ant clean` to trigger unrelated steps, making builds unpredictable and side effects difficult to control.

## 11. How to Trace Execution Order When Reading `build.xml`

When you need to determine what a specific command will execute, analyze it in sequence:

1. Inspect the `<project>` tag to find `default`, `name`, and `basedir`.
2. List the tasks declared directly under `<project>`; note their order of appearance.
3. Determine whether the Ant invocation passes targets on the command line. If not, the default target is selected.
4. For each requested target, trace `depends` to identify dependent targets and their execution order.
5. Check `if`/`unless` on targets to see whether each target's body executes; remember that dependencies are still processed.
6. Read tasks inside each target in their declared order.
7. Check tasks that invoke sub-builds such as `<ant>` or `<subant>`, as they initiate a separate project configuration and execution pass.

You can use the following command to list targets and descriptions:

~~~bash
ant -p
~~~

To view detailed logs when running a target:

~~~bash
ant -verbose compile
~~~

`-p` helps inspect the targets available in a build file; it does not replace reading top-level tasks and dependencies. `-verbose` helps trace execution, though you must read the log sections corresponding to the specific project and target under investigation.

## 12. Common Design Mistakes

| Issue | Consequence | Redesign approach |
|---|---|---|
| Assuming the first target is the default | Running `ant` executes an unexpected target or misses the intended one | Declare `default` explicitly on `<project>` |
| Putting deletion or upload at the project level | Side effects occur even when invoking unrelated targets | Move into dedicated `clean`, `publish`, or `deploy` targets |
| Treating a project-level task as a dependency | `depends` cannot find a corresponding target | Place the step requiring orchestration inside a named target |
| Placing default properties before property files | File values cannot override already-set properties | Load files first, declare fallbacks afterward |
| Assuming `ant compile` skips top-level tasks | Project-level setup or messages still run | Move compile-only work into a target |
| Assuming `if` skips all dependencies | Dependencies may still be executed | Design the graph and per-target conditions intentionally |
| Mixing parent and child build target runs | Execution order and configuration state become hard to follow | Track the separate project invocations of `<ant>`/`<subant>` |

## Conclusion

`default` on `<project>` determines which target is selected when the Ant command omits a target. That target still executes according to the dependency graph: dependent targets run first, followed by tasks inside the target. Tasks declared directly under `<project>` are top-level tasks; they execute in declaration order before Ant begins any target, even when the user specifies a target explicitly. Because top-level tasks do not belong to the dependency graph and are not governed by target `if`/`unless` conditions, reserve them for shared setup needed from the start of the project; place compile, test, clean, publish, and flow-specific operations inside their respective targets.
