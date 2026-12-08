# How Ant Describes Work and Dependencies Using XML

Apache Ant uses an XML file to describe a project's build process. This file declares what steps the project consists of, what operations each step performs, and which step must finish before another. Ant reads those declarations to determine the execution order when a user invokes a target.

The core lies in three concepts: **project**, **target**, and **task**: `project` is the entire build process, `target` is a named step in the process, and `task` is a specific operation executed inside a target. The **depends** attribute connects targets into a dependency graph.

## 1. Structure of a Build File

Ant's default build file is usually named `build.xml`. Its basic structure is as follows:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="sample-app" default="package" basedir=".">

    <property name="src.dir" location="src/main/java"/>
    <property name="build.dir" location="build"/>

    <target name="init">
        <mkdir dir="${build.dir}"/>
    </target>

    <target name="compile" depends="init">
        <javac srcdir="${src.dir}"
               destdir="${build.dir}"
               includeantruntime="false"/>
    </target>

</project>
~~~

Important components:

| Component | Role | Example |
|---|---|---|
| `project` | Root element, representing an Ant project | `<project ...>` |
| `property` | Declares a reusable value in the build file | `<property name="build.dir" location="build"/>` |
| `target` | Declares a named build step | `<target name="compile">` |
| task | Performs a specific operation | `<javac>`, `<mkdir>`, `<jar>` |
| nested element | Provides detailed configuration for a task | `<fileset>`, `<classpath>` |

A build file is XML, so elements must be properly nested and validly closed. Targets are declared directly inside `project`; tasks are typically placed inside the target they serve.

### The project Element

The `project` element wraps all declarations:

~~~xml
<project name="sample-app" default="package" basedir=".">
    <!-- properties and targets are declared here -->
</project>
~~~

Three common attributes:

- **name** gives a recognizable name to the Ant project.
- **default** specifies the target run when invoking Ant without a target name.
- **basedir** specifies the base directory for resolving relative paths in the build file. A value of `.` means the current directory of the build project.

For example, with `default="package"`, the `ant` command is equivalent to asking Ant to run the `package` target along with its dependent targets.

### Properties and Substitution Expressions

Properties help centralize configuration values instead of repeating paths or environment names in many places.

~~~xml
<property name="src.dir" location="src/main/java"/>
<property name="test.src.dir" location="src/test/java"/>
<property name="build.dir" location="build"/>
<property name="classes.dir" location="${build.dir}/classes"/>
~~~

Values are referenced using the `${property-name}` syntax, such as `${classes.dir}`. The `location` attribute suits filesystem paths; the `value` attribute is typically used for text values:

~~~xml
<property name="application.name" value="sample-app"/>
~~~

Standard Ant properties are **set-once**: once a property has a value, a later declaration does not overwrite that value. Properties passed from the command line with `-D` are set before the build file processes declarations, so they can be used to supply environment-specific values:

~~~bash
ant -Dbuild.dir=build-ci package
~~~

## 2. Target Describes a Work Step

A target is the primary organizational unit of the build process. A target has a name so users can invoke it directly or other targets can reference it in the `depends` attribute.

~~~xml
<target name="compile" depends="init" description="Compile Java source code">
    <javac srcdir="${src.dir}"
           destdir="${classes.dir}"
           includeantruntime="false"/>
</target>
~~~

Common target attributes:

| Attribute | Meaning |
|---|---|
| `name` | Target name; should be unique within the project so it can be referenced unambiguously |
| `depends` | List of targets that must be processed before the current target |
| `description` | Short description, which can be displayed in Ant's help output |
| `if` | Executes the target body only when the specified property exists |
| `unless` | Executes the target body only when the specified property does not exist |

Target names should reflect the step's purpose, such as `clean`, `init`, `compile`, `test`, or `package`. When targets are divided by responsibility, readers easily understand the process and can run a single step to handle specific work.

## 3. Task Is the Actual Operation

A task is a command that Ant executes. A target can contain one or more tasks; normally, tasks within the same target are executed in the order they appear in the XML.

~~~xml
<target name="prepare">
    <mkdir dir="${classes.dir}"/>
    <mkdir dir="${dist.dir}"/>
    <copy todir="${build.dir}/config">
        <fileset dir="src/main/resources"/>
    </copy>
</target>
~~~

In the example above:

1. `mkdir` creates the directory for compiled classes.
2. `mkdir` creates the directory for packaged artifacts.
3. `copy` copies resources; `fileset` describes the set of source files to copy.

Some common tasks:

| Task | Work |
|---|---|
| `mkdir` | Creates a directory |
| `delete` | Deletes a file or directory |
| `copy` | Copies files |
| `javac` | Compiles Java source code |
| `jar` | Packages files into a JAR |
| `echo` | Prints a message |
| `java` | Runs a Java class |

Tasks can accept configuration via XML attributes or nested elements. For example, `javac` takes `srcdir` and `destdir`; a task processing a set of files can accept a `fileset` element. This nesting allows configuring structured data without cramming everything into a long attribute string.

## 4. `depends` Describes Dependency Relationships Between Targets

The `depends` attribute indicates which targets the current target needs completed before running its body.

~~~xml
<target name="init">
    <mkdir dir="${classes.dir}"/>
</target>

<target name="compile" depends="init">
    <javac srcdir="${src.dir}"
           destdir="${classes.dir}"
           includeantruntime="false"/>
</target>

<target name="package" depends="compile">
    <jar destfile="${dist.dir}/sample.jar"
         basedir="${classes.dir}"/>
</target>
~~~

When invoking the `package` target, Ant processes the dependency chain in this direction:

~~~text
init → compile → package
~~~

- `init` creates the required directory.
- `compile` runs after `init` finishes.
- `package` runs after `compile` finishes.

Thus, the user only needs to request the final target; Ant follows `depends` relationships to execute preparation steps.

### A Target Can Depend on Multiple Targets

Target names in `depends` are separated by commas:

~~~xml
<target name="verify" depends="test,check-style">
    <echo message="Verification completed"/>
</target>
~~~

Ant processes dependencies in the order they appear in the list. If a dependent target itself depends on another target, Ant continues resolving that relationship before returning to the target under consideration.

Example:

~~~xml
<target name="init">
    <echo message="Prepare directories"/>
</target>

<target name="compile" depends="init">
    <echo message="Compile sources"/>
</target>

<target name="test" depends="compile">
    <echo message="Run tests"/>
</target>

<target name="check-style" depends="init">
    <echo message="Check source style"/>
</target>

<target name="verify" depends="test,check-style">
    <echo message="Verification completed"/>
</target>
~~~

The dependency graph can be visualized as follows:

~~~mermaid
flowchart TD
    I["init"] --> C["compile"]
    C --> T["test"]
    I --> S["check-style"]
    T --> V["verify"]
    S --> V
~~~

When running `verify`, a valid order according to the dependency list is `init`, `compile`, `test`, `check-style`, and then `verify`. The `init` target is executed only once within the same build run, even though multiple branches depend on it.

### Dependencies Are Not Equal to Declaration Order in XML

By default, Ant does not run all targets from top to bottom in the order they appear in the file. Ant starts from the requested target, or the default target, and then follows `depends`.

For example, the `package` target can be declared before the `compile` target in the file and still depend on `compile`:

~~~xml
<target name="package" depends="compile">
    <jar destfile="build/sample.jar" basedir="build/classes"/>
</target>

<target name="compile">
    <javac srcdir="src" destdir="build/classes"/>
</target>
~~~

When running `ant package`, Ant still processes `compile` before `package`. Task order comes from dependency relationships, not line position in the file.

### Circular Dependencies Are an Invalid Configuration

A dependency graph must allow Ant to determine a completion order. If A depends on B while B depends on A, Ant cannot find a valid order:

~~~xml
<target name="A" depends="B"/>
<target name="B" depends="A"/>
~~~

This configuration forms a cycle and causes the build process to fail. When encountering circular dependency errors, review the responsibilities of the targets and extract the shared step into a third target if appropriate.

## 5. Complete `build.xml` Example

The following example describes a small Java application with preparation, compilation, and packaging steps. The `clean` target is declared separately so the user explicitly requests removing old build artifacts.

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="sample-app" default="package" basedir=".">

    <!-- Shared paths -->
    <property name="src.dir" location="src/main/java"/>
    <property name="build.dir" location="build"/>
    <property name="classes.dir" location="${build.dir}/classes"/>
    <property name="dist.dir" location="${build.dir}/dist"/>

    <!-- Delete old build outputs when requested -->
    <target name="clean" description="Delete build directory">
        <delete dir="${build.dir}"/>
    </target>

    <!-- Create output directories -->
    <target name="init" description="Prepare build directories">
        <mkdir dir="${classes.dir}"/>
        <mkdir dir="${dist.dir}"/>
    </target>

    <!-- Compile source code; requires init to finish first -->
    <target name="compile" depends="init"
            description="Compile Java source code">
        <javac srcdir="${src.dir}"
               destdir="${classes.dir}"
               includeantruntime="false"/>
    </target>

    <!-- Package compiled classes; requires compile to finish first -->
    <target name="package" depends="compile"
            description="Create JAR file">
        <jar destfile="${dist.dir}/sample-app.jar"
             basedir="${classes.dir}"/>
    </target>

</project>
~~~

In this build file, `default="package"` causes the `ant` command to run the `package` target. Ant sees that `package` depends on `compile`, and `compile` depends on `init`, so the execution order is:

1. `init`: creates `build/classes` and `build/dist`.
2. `compile`: compiles source code in `src/main/java` into `build/classes`.
3. `package`: packages the contents of `build/classes` into `build/dist/sample-app.jar`.

The `clean` target is not in `package`'s dependency chain. Therefore, running `ant` does not automatically delete the `build` directory. The user can explicitly request `clean` before packaging with the command `ant clean package`.

## 6. Running and Observing Targets

Ant allows invoking the default target or specifying target names:

| Command | Result |
|---|---|
| `ant` | Runs the target declared in the `default` attribute |
| `ant compile` | Runs the `compile` target along with its dependencies |
| `ant clean` | Requests only the `clean` target and its dependencies, if any |
| `ant clean package` | Runs the requested targets in order on the command line; `package` still processes its dependencies |
| `ant -p` | Displays help and targets with descriptions |
| `ant -f build-ci.xml package` | Uses a build file with a name other than `build.xml` |
| `ant -verbose package` | Displays more detailed information while processing the build |

Properties can be passed from the command line to change a build run's configuration:

~~~bash
ant -Denv=ci package
~~~

The build file can declare the `env` property to use that value in appropriate configurations or conditions. Passing arguments does not automatically create new targets; targets are still selected by name as usual.

When you need to understand why one task runs before another, trace from the invoked target, inspect its `depends` attribute, and then trace the dependent targets. When you need to know what a specific operation does, read the tasks inside the target in XML order.

## 7. Conditional Target Execution with `if` and `unless`

Ant supports target-level conditions through `if` and `unless`. These two attributes check **whether a property exists**, rather than interpreting the property's contents as a boolean value.

~~~xml
<target name="integration-test" depends="compile" if="run.integration">
    <echo message="Integration test target is enabled"/>
</target>

<target name="publish" depends="package" unless="skip.publish">
    <echo message="Publish step is enabled"/>
</target>
~~~

With the example above:

- `integration-test` executes its body when the `run.integration` property has been set.
- `publish` executes its body when the `skip.publish` property has not been set.
- If the property is set to the string `false`, it is still considered to exist. Therefore, `if="run.integration"` still allows the target to run when the property has the text value `false`.

A property can be set from the command line:

~~~bash
ant -Drun.integration=true integration-test
~~~

**Note on `depends`:** the condition only determines whether the target's body is executed. Targets listed in `depends` are still processed beforehand. Therefore, if `run.integration` has not been set, the body of `integration-test` is skipped, but the `compile` target still runs because it is a dependency of this target.

If a condition based on a complex expression or check result is needed, create a property using an appropriate condition task and then use that property in `if` or `unless`.

## 8. Distinguishing Target Dependencies from File Dependencies

`depends` describes an ordering relationship between **targets**. It is not a path declaration to a file, nor is it a mechanism that automatically analyzes all changes in a project to build a build graph.

Example:

~~~xml
<target name="package" depends="compile">
    <jar destfile="build/app.jar" basedir="build/classes"/>
</target>
~~~

This declaration means the `compile` target must be processed before the `package` target. It does not mean Ant only runs `package` when a source file changes.

Some tasks, such as `javac`, can check the state of inputs and outputs themselves to avoid recompiling unnecessary files. That is task behavior. The `depends` relationship still serves to determine the order between targets in the build run.

Therefore, when designing a build file, you need to declare all work relationships completely: which target needs to prepare first, which target uses which step's output, and which step is the endpoint of the process.

## 9. XML Rules and Common Errors

A build file must be valid XML before Ant can interpret the declarations. Some rules to remember:

- Each XML document has one root element, here `project`.
- Elements must be properly closed and nested in the right order.
- Attribute values are enclosed in single or double quotes.
- Element and attribute names are case-sensitive.
- Special characters in attribute contents must be XML-escaped. For example, use `&amp;` for `&`, `&lt;` for `<`, and `&gt;` for `>`.

For example, if a message needs to contain `&`, write:

~~~xml
<echo message="Compile &amp; package"/>
~~~

Some common configuration errors:

| Symptom | Common Cause | How to Fix |
|---|---|---|
| Ant reports it cannot find a dependent target | Typo in `depends` or target not declared in build scope | Check spelling and target name |
| Build reports a circular dependency error | Targets reference each other in a cycle | Redraw the graph and extract shared work |
| Task runs before output directory exists | Missing preparation target in the dependency chain | Add the preparation target to `depends` |
| Target does not run when calling `ant` | That target is not the default target or not in the dependency chain | Invoke the target directly or fix `default` / `depends` |
| Target with `if` still runs even though property has value `false` | Ant checks property existence | Only set the property when you actually want to enable the condition |
| Ant cannot read the build file | Invalid XML syntax or mismatched open/close tags | Check XML structure and special characters |

## 10. How to Design an Understandable Build Process

When writing a build file, organize targets according to work steps that developers can invoke and understand:

- Name by purpose: `clean`, `init`, `compile`, `test`, `package`, `publish`.
- Each target should focus on a group of operations with a single goal.
- Declare `depends` according to actual work requirements. If packaging requires compiled classes, `package` depends on `compile`.
- Extract shared configuration into properties so source directories, output directories, or artifact names are easy to change.
- Use `description` so others can understand targets from the help command.
- Keep the dependency graph acyclic and avoid creating relationships merely to rely on line order in XML.
- Only include cleanup steps in the chain when the process truly requires it; the `clean` target is usually invoked intentionally.

A good build file lets readers quickly answer three questions: **which steps can be run, what each step does, and which steps must finish before running the next step**. XML provides the structure to declare steps; targets and tasks organize work; `depends` describes the order between steps. When these three components are combined properly, Ant can orchestrate a clear Java build process that can be re-invoked for each purpose.
