# Running the default target, a specific target, and multiple targets in Apache Ant

Apache Ant drives a build through targets declared in a build file. When invoking the `ant` command, you can let Ant choose the default target, specify a single target, or request multiple targets in the same run. Targets can also depend on other targets, so you need to understand both command-line order and the dependency graph to accurately predict which tasks will execute.

## 1. General syntax of the Ant command

General syntax:

~~~bash
ant [options] [target [target2 [target3] ...]]
~~~

Where:

- **ant** is the Apache Ant launcher.
- **options** are options controlling the build file, properties, log level, or error handling.
- **target** is a target name declared in the build file.
- You can specify multiple target names after the options; Ant processes them in the order specified.

Examples:

~~~bash
ant
ant compile
ant clean compile
ant clean compile test package
~~~

| Command | Meaning |
|---|---|
| `ant` | Runs the project's default target. |
| `ant compile` | Runs the `compile` target and its dependencies. |
| `ant clean compile` | Runs `clean`, then runs `compile` along with its required dependencies. |
| `ant clean compile test package` | Requests running each target sequentially in the order written on the command line, while resolving each target's dependencies. |

Ant needs to find a build file to read the targets. By default, Ant looks for `build.xml` in the current working directory. If the file has a different name or is in another location, use the `-f` option to specify the file explicitly.

~~~bash
ant -f build.xml compile
ant -f build/release.xml package
~~~

On Windows or when a path contains spaces, enclose the path in double quotes:

~~~powershell
ant -f "build scripts/release.xml" package
~~~

`-f` is the short form; `-file` and `-buildfile` can also be used to specify the build file.

## 2. Running the default target

### 2.1. Declaring the default target in a project

The default target is specified using the `default` attribute of the `<project>` element:

~~~xml
<project name="sample-app" default="package" basedir=".">

    <target name="init">
        <mkdir dir="build/classes"/>
    </target>

    <target name="compile" depends="init">
        <echo message="Compile source code"/>
    </target>

    <target name="package" depends="compile">
        <echo message="Create application package"/>
    </target>

</project>
~~~

In this example:

- The project is named `sample-app`.
- The default target is `package`.
- `package` depends on `compile`.
- `compile` depends on `init`.

When running:

~~~bash
ant
~~~

Ant selects `package` as the requested target. Before executing the body of `package`, Ant executes its dependencies in order. The workflow is:

~~~text
init → compile → package
~~~

Invoking the default target does not mean Ant runs every target in the file. Ant only runs the default target along with the targets required by its dependencies.

### 2.2. The default target is a target name, not a special command

In the declaration:

~~~xml
<project name="sample-app" default="package">
~~~

`package` is still a regular named target in the build file. The `default` attribute simply tells Ant which target to choose when the user does not specify a target name on the command line.

The following two commands normally produce the same execution sequence:

~~~bash
ant
ant package
~~~

The condition is that the active build file has `default="package"` and no other options or configuration alter build file selection.

If you invoke another target:

~~~bash
ant compile
~~~

Ant runs `compile` along with its dependencies. The default target `package` does not run automatically afterward.

### 2.3. When should you use a default target?

The default target should represent the overall operation users most commonly want to perform, for example:

- `package`: creates a distributable artifact.
- `build`: performs the main build steps.
- `test`: runs the default test suite.
- `verify`: runs the pre-release verification sequence.

The default target name depends on project conventions. Ant does not require the default target to be named `default`, `build`, or `package`.

If you want to support running `ant` with no arguments, the project must declare `default` pointing to an existing target. In a project with many different operations, choose a default target with predictable behavior.

## 3. Running a specific target

You can run any target declared in the build file directly by writing the target name after the Ant command.

Example:

~~~xml
<project name="sample-app" default="package">

    <target name="clean">
        <delete dir="build"/>
    </target>

    <target name="init">
        <mkdir dir="build/classes"/>
    </target>

    <target name="compile" depends="init">
        <echo message="Compile source code"/>
    </target>

    <target name="package" depends="compile">
        <echo message="Package application"/>
    </target>

</project>
~~~

Some ways to invoke it:

~~~bash
ant clean
ant init
ant compile
ant package
~~~

Each command asks Ant to execute the corresponding target. If the target has a `depends` attribute, Ant executes the dependencies before that target.

With `compile depends="init"`:

~~~bash
ant compile
~~~

Ant runs `init` and then runs `compile`.

With `package depends="compile"` and `compile depends="init"`:

~~~bash
ant package
~~~

Ant runs `init`, `compile`, and then `package`.

You can invoke a dependency target directly even if it is not the default target. This is useful when you only want to perform one stage, such as preparing directories or compiling without packaging yet.

### 3.1. Invoking a target does not run targets written above it in the file

Ant does not automatically run a target simply because it is written above the invoked target.

Example:

~~~xml
<project name="sample-app" default="package">

    <target name="clean">
        <echo message="Clean"/>
    </target>

    <target name="compile">
        <echo message="Compile"/>
    </target>

    <target name="package">
        <echo message="Package"/>
    </target>

</project>
~~~

The command:

~~~bash
ant package
~~~

runs only `package`, because that target declares no dependencies. `clean` and `compile` do not run automatically just because they appear before `package` in the XML.

If `package` needs `compile`, you must state it explicitly:

~~~xml
<target name="package" depends="compile">
    <echo message="Package"/>
</target>
~~~

The dependency structure is what Ant uses to determine which targets must run beforehand.

## 4. Running multiple targets in one invocation

Ant lets you list multiple targets on the same command line:

~~~bash
ant clean compile test package
~~~

Targets are requested in left-to-right order. For each target, Ant resolves its dependencies before executing that target's body.

Example:

~~~xml
<project name="sample-app" default="package">

    <target name="clean">
        <echo message="1. Clean output"/>
    </target>

    <target name="init">
        <echo message="2. Prepare build"/>
    </target>

    <target name="compile" depends="init">
        <echo message="3. Compile source"/>
    </target>

    <target name="test" depends="compile">
        <echo message="4. Run tests"/>
    </target>

    <target name="package" depends="compile">
        <echo message="5. Create package"/>
    </target>

    <target name="docs">
        <echo message="6. Generate documentation"/>
    </target>

</project>
~~~

The command:

~~~bash
ant clean package test docs
~~~

is processed in the sequence:

~~~text
clean
  ↓
init
  ↓
compile
  ↓
package
  ↓
test
  ↓
docs
~~~

Explanation:

1. Ant runs `clean` first because it is the first target on the command line.
2. Ant moves to `package`. This target requires `compile`; `compile` requires `init`, so Ant runs `init` then `compile`, and afterward runs `package`.
3. Ant moves to `test`. `test` also depends on `compile`, but `compile` already ran in the same Ant invocation, so Ant does not re-execute that target. Ant runs the body of `test`.
4. Ant runs `docs` last because it is the next requested target and has no dependencies in the example.

The order of targets on the command line matters. Ant does not automatically sort independent targets by name or by their position in the build file.

### 4.1. A shared dependency runs only once

Suppose two targets both depend on `compile`:

~~~xml
<target name="compile">
    <echo message="Compile once"/>
</target>

<target name="test" depends="compile">
    <echo message="Test"/>
</target>

<target name="package" depends="compile">
    <echo message="Package"/>
</target>
~~~

When invoking:

~~~bash
ant test package
~~~

Ant executes `compile`, then `test`, then `package`. The `compile` target runs only once during that build invocation, even though it is required by two dependency branches.

Similarly, if a target is both a dependency and also listed directly on the command line, Ant does not re-execute that target in the same invocation.

This is important behavior when designing build chains where multiple targets share a preparation, compilation, or resource-generation step.

### 4.2. Dependency order inside a target

When a target has multiple dependencies, the order listed in `depends` determines the order in which those dependencies are processed:

~~~xml
<target name="package" depends="compile,copy-resources,prepare-metadata">
    <echo message="Package application"/>
</target>
~~~

Ant processes `compile`, then `copy-resources`, then `prepare-metadata`, before running the tasks inside `package` (while still honoring each target's own dependencies).

You should list dependencies in the order the workflow actually needs. Even if steps do not depend on each other for data, the order still determines how Ant traverses the target graph, though you should not rely on incidental ordering to substitute for a missing dependency.

## 5. How do command-line target order and dependencies differ?

These two mechanisms are often confused:

- The target list on the command line specifies the root targets the user wants to run and the order in which they are requested.
- The `depends` attribute specifies which targets a target needs completed before it runs itself.

Example:

~~~xml
<target name="compile" depends="init">
    <echo message="Compile"/>
</target>

<target name="package" depends="compile">
    <echo message="Package"/>
</target>
~~~

The command:

~~~bash
ant package clean
~~~

requests `package` first and then `clean`. Because `package` depends on `compile`, and `compile` depends on `init`, the order is:

~~~text
init → compile → package → clean
~~~

Conversely:

~~~bash
ant clean package
~~~

has the order:

~~~text
clean → init → compile → package
~~~

If `clean` deletes the output directory, these two commands produce different final outcomes: the first may delete the artifact just created; the second cleans first and then creates the artifact.

Therefore, when combining targets with opposing effects like `clean` and `package`, place them in the intended order explicitly.

## 6. Using properties and options with targets

Besides target names, the Ant command can accept properties from the command line to alter build configuration.

### 6.1. Passing properties with -D

Syntax:

~~~bash
ant -Dproperty.name=value target
~~~

Example build file:

~~~xml
<project name="sample-app" default="package">

    <property name="environment" value="local"/>
    <property name="app.version" value="1.0.0"/>

    <target name="package">
        <echo message="Environment: ${environment}"/>
        <echo message="Version: ${app.version}"/>
    </target>

</project>
~~~

If you run:

~~~bash
ant package
~~~

Ant uses the default values `local` and `1.0.0`.

If you run:

~~~bash
ant -Denvironment=staging -Dapp.version=2.5.0 package
~~~

Ant uses the values passed from the command line. A property that is already set will not be overwritten by ordinary default declarations in the build file, following Ant's first-definition-wins rule.

You can combine properties with multiple targets:

~~~bash
ant -Denvironment=production clean package deploy
~~~

In this example, Ant receives the `environment` property for the entire build run, then processes the targets in the requested order along with their corresponding dependencies.

### 6.2. Specifying a build file with -f

When there are multiple build files or you are in a directory different from the one containing the build file, use `-f`:

~~~bash
ant -f path/to/build.xml package
~~~

You can combine `-f`, `-D`, and multiple targets:

~~~bash
ant -f build/release.xml -Denvironment=production clean package deploy
~~~

Options should be placed before the target list so the command is easy to read and parse.

### 6.3. Viewing the target list with -projecthelp

When you do not yet know which targets a build file provides, use:

~~~bash
ant -projecthelp
~~~

Or the short form:

~~~bash
ant -p
~~~

Ant displays help information and targets that have descriptions. For a target to appear with a clear description, declare the `description` attribute:

~~~xml
<target name="compile" description="Compile application source">
    <echo message="Compile"/>
</target>
~~~

`-projecthelp` helps discover the operations a build file exposes. It does not execute regular build targets.

## 7. What happens when a target fails?

By default, Ant stops the build run when an error causes a target to fail. Targets that depend on the result of the failed target cannot proceed normally.

Example:

~~~xml
<target name="compile">
    <fail message="Compilation failed"/>
</target>

<target name="test" depends="compile">
    <echo message="Test"/>
</target>

<target name="docs">
    <echo message="Generate docs"/>
</target>
~~~

Command:

~~~bash
ant test docs
~~~

If `compile` fails, the `test` target cannot execute because its dependency did not complete. Under default behavior, Ant stops the build run when an error occurs, so `docs` is also not executed in this run.

### 7.1. The -keep-going option

Ant provides `-keep-going` (or `-k`) to continue executing targets that do not depend on the failed target:

~~~bash
ant -keep-going test docs
~~~

With this option:

- Ant still reports the error of the failed target.
- Targets depending on the failed target will not be executed as if the dependency had succeeded.
- Independent targets not depending on the failing branch can continue to run.
- The final result still reflects that the build had errors.

`-keep-going` is useful when a run has multiple independent targets and you want to gather more results. It does not turn a failed dependency into a success and does not guarantee all targets can run.

## 8. Complete example of target selection

The following `build.xml` file illustrates default target, specific targets, dependencies, multiple targets, and command-line properties:

~~~xml
<project name="sample-app" default="package" basedir=".">

    <property name="build.dir" location="build"/>
    <property name="environment" value="local"/>
    <property name="app.version" value="1.0.0"/>

    <target name="clean"
            description="Remove previous build output">
        <delete dir="${build.dir}"/>
    </target>

    <target name="init"
            description="Create build directories">
        <mkdir dir="${build.dir}/classes"/>
        <mkdir dir="${build.dir}/dist"/>
    </target>

    <target name="compile"
            depends="init"
            description="Compile application source">
        <echo message="Compile for ${environment}"/>
    </target>

    <target name="test"
            depends="compile"
            description="Run application tests">
        <echo message="Run tests"/>
    </target>

    <target name="package"
            depends="compile"
            description="Create application package">
        <echo message="Package version ${app.version}"/>
    </target>

    <target name="deploy"
            depends="package"
            description="Deploy packaged application">
        <echo message="Deploy to ${environment}"/>
    </target>

    <target name="docs"
            description="Generate project documentation">
        <echo message="Generate documentation"/>
    </target>

</project>
~~~

Typical commands:

| Goal | Command |
|---|---|
| Run the default target `package`. | `ant` |
| Run only the `compile` target and its dependencies. | `ant compile` |
| Clean output then package. | `ant clean package` |
| Run tests then package. | `ant test package` |
| Package then deploy. | `ant deploy` |
| Run multiple independent targets in order. | `ant docs clean` |
| Package for the staging environment. | `ant -Denvironment=staging package` |
| Clean, package, and deploy to production. | `ant -Denvironment=production clean deploy` |
| View the target list. | `ant -projecthelp` |

In this example, the `echo` task is used to illustrate control flow. In a real build, you can replace it with `javac`, `copy`, `jar`, a testing task, or the corresponding deployment task. Target relationships and command-line invocation remain the same.

### 8.1. Analyzing the command ant -Denvironment=production clean deploy

This command combines multiple mechanisms:

1. `-Denvironment=production` sets a property for the build run.
2. `clean` is the first target requested; it deletes the build directory.
3. `deploy` is the next target. `deploy` depends on `package`.
4. `package` depends on `compile`; `compile` depends on `init`.
5. Ant executes `init`, `compile`, `package`, and then `deploy`.
6. Tasks using the `environment` property receive the value `production`.

Execution sequence:

~~~text
clean → init → compile → package → deploy
~~~

The `test` target is not in the dependency chain of `deploy`, so this command does not automatically run `test`. If testing is required before deployment, declare `deploy` to depend on `test` or explicitly include the `test` target in the command according to the project's workflow.

## 9. Common misconceptions

### 9.1. Thinking that running ant runs every target

A command with no target name only runs the target specified in the project's `default` attribute and its required dependencies. Other independent targets do not run automatically.

### 9.2. Thinking that the default target is always named default or build

`default` is an attribute name on the `project` element. Its value is the name of an actual target, such as `package`, `build`, or `verify`.

### 9.3. Thinking that targets appearing earlier in XML run first

Declaration order in XML does not cause independent targets to execute automatically. Ant relies on the invoked targets and their dependencies.

### 9.4. Thinking that multiple targets on the command line can run in any order

Ant processes root targets in the order written on the command line. Each target's dependencies execute before that target. Therefore, changing the position of `clean`, `package`, or `deploy` can change the final result.

### 9.5. Thinking that a shared dependency runs again

A target that has already been executed in the current Ant invocation will not be executed a second time just because another target also depends on it.

### 9.6. Thinking that -keep-going ignores all errors

`-keep-going` allows Ant to continue branches that do not depend on the failed target. Targets needing results from a failed dependency still cannot run properly.

### 9.7. Thinking that -D is a target name

`-Dname=value` is an option for setting a property. Target names are separate arguments after the options, for example `ant -Denv=staging package`.

## 10. How to choose the right command

When deciding which Ant command to run, clearly determine the desired outcome:

1. If you want to execute the project's default workflow, run `ant`.
2. If you only need a single stage, invoke that target directly, e.g., `ant compile`.
3. If you need to clean previous output before building, place `clean` before the build target, e.g., `ant clean package`.
4. If you need multiple independent steps, list the targets in the exact order desired, e.g., `ant compile test docs`.
5. If a target already declares all its dependencies, you only need to invoke the final target, e.g., `ant deploy`.
6. If environment-specific configuration is needed, pass properties with `-D`, e.g., `ant -Denvironment=staging deploy`.
7. If you are unsure which targets are available, check `ant -projecthelp`.
8. If you need to continue independent branches after an error, consider `ant -keep-going ...` and read the error output carefully.

Before running a command containing `clean`, `delete`, or deployment operations, read the target body to understand its impact. Target order is part of the command's meaning, especially when one target deletes output that another target just created.

## 11. Key takeaways

- **`ant`** with no target selects the target declared in the project's `default` attribute.
- **`ant targetName`** runs a specific target and its required dependencies.
- **`ant targetA targetB`** requests multiple targets in left-to-right order; dependencies execute before their respective target.
- A target executes only once within a single Ant invocation, even if multiple targets depend on it.
- **`depends`** describes relationships between targets; the target list on the command line describes the operations the user wants to invoke.
- **`-f`** selects a build file; **`-D`** passes a property; **`-projecthelp`** lists help; **`-keep-going`** allows continuing independent branches after an error.
- Place `clean`, `package`, and `deploy` in the desired order because invocation order can alter the final result.

Once you understand the difference between the default target, directly invoked targets, the command-line target list, and dependencies, you can control Ant builds accurately without manually invoking every step already described in the project's dependencies.
