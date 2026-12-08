# Creating Conditional Properties with `condition` in Apache Ant

In Apache Ant, many build process decisions depend on the environment state or the existence of resources: whether a configuration file exists, whether the version being built is a production build, whether an optional library is available, or whether a target file is already newer than a source file. The **condition** task lets you check such conditions and create a property representing the result.

The created property can be used in subsequent tasks or as a condition for a target via the `if` and `unless` attributes. As a result, a build file can describe clear processing branches without writing a separate script for every case.

## 1. What is `condition`?

The `condition` task evaluates a conditional expression nested inside it. If the expression is true, Ant sets the specified property. If the expression is false, the property is usually not set, unless you declare an `else` value.

Example of checking the environment:

~~~xml
<target name="detect-environment">
    <condition property="is.production">
        <equals arg1="${environment}" arg2="production"/>
    </condition>
</target>
~~~

If the `environment` property has the value `production`, the `condition` task sets the `is.production` property. If the value is different, `is.production` is not created by this task.

Then, a target can use the property:

~~~xml
<target name="deploy-production" if="is.production">
    <echo message="Deploying production build"/>
</target>
~~~

This combines two mechanisms:

- **condition** evaluates a condition and creates a property.
- **if/unless** on a target checks whether the property exists to decide whether the target is executed.

Point to remember: `condition` is not a target, nor is it a property that can continuously change. It is a task that evaluates a condition at the time it is executed.

## 2. Basic Syntax of the `condition` Task

General structure:

~~~xml
<condition property="property.name"
           value="true-value"
           else="false-value">
    <!-- A condition type -->
</condition>
~~~

Main attributes:

| Attribute | Meaning |
|---|---|
| property | Name of the property that receives the condition result. |
| value | String value set when the condition is true. If omitted, the default value is `true`. |
| else | String value set when the condition is false. If omitted, the property is not set when the condition is false. |

A simple example:

~~~xml
<target name="check-config">
    <condition property="config.exists">
        <available file="config/app.properties" type="file"/>
    </condition>
</target>
~~~

If the file `config/app.properties` exists, the `config.exists` property is set to the string `true`. If the file does not exist, that property is not set.

You can also specify different values:

~~~xml
<target name="check-config">
    <condition property="config.status"
               value="found"
               else="missing">
        <available file="config/app.properties" type="file"/>
    </condition>
    <echo message="Configuration status: ${config.status}"/>
</target>
~~~

When the condition is true, `config.status` receives `found`. When the condition is false, it receives `missing`.

### 2.1. True Conditions and False Conditions

There are two common ways to handle the result.

**Only set the property when the condition is true**

~~~xml
<condition property="has.database.config">
    <available file="config/database.properties" type="file"/>
</condition>
~~~

- File exists: the `has.database.config` property is set.
- File does not exist: the property is not set.

**Set values for both cases**

~~~xml
<condition property="has.database.config"
           value="true"
           else="false">
    <available file="config/database.properties" type="file"/>
</condition>
~~~

- File exists: the property has the string value `true`.
- File does not exist: the property has the string value `false`.

These two approaches have different meanings when combined with target `if`/`unless`. The next section explains this in detail.

### 2.2. `condition` Must Be Inside a Target

`condition` is a task, so it is normally placed inside a target:

~~~xml
<target name="detect-options">
    <condition property="feature.enabled">
        <available file="config/feature.properties" type="file"/>
    </condition>
</target>

<target name="build-feature" depends="detect-options" if="feature.enabled">
    <echo message="Building optional feature"/>
</target>
~~~

When invoking the `build-feature` target, Ant executes the `detect-options` dependency first. Then, the `build-feature` target is checked against its `if` condition and only runs its body when the `feature.enabled` property has been set.

This organization separates the state-detection step from the step that performs work based on that state.

## 3. Distinguishing `condition` from `if` and `unless`

Ant has two common layers of conditional control:

| Mechanism | How it works |
|---|---|
| `condition` task | Evaluates an actual condition, then sets a property according to the result. |
| Target `if` attribute | Runs the target when the property with the specified name already exists. |
| Target `unless` attribute | Runs the target when the property with the specified name does not exist yet. |

Example:

~~~xml
<target name="detect">
    <condition property="release.ready">
        <available file="build/app.jar" type="file"/>
    </condition>
</target>

<target name="publish" depends="detect" if="release.ready">
    <echo message="Publish artifact"/>
</target>

<target name="explain-missing" depends="detect" unless="release.ready">
    <echo message="Artifact is not available"/>
</target>
~~~

If the file `build/app.jar` exists:

- `condition` sets `release.ready`.
- The `publish` target is eligible to run.
- The `explain-missing` target is skipped.

If the file does not exist:

- `condition` does not set `release.ready`.
- The `publish` target is skipped.
- The `explain-missing` target is eligible to run.

### 3.1. `if`/`unless` Do Not Check `true`/`false` Content

This is a very common misconception. A target's `if` and `unless` attributes check **whether the property exists**, not whether the property's value is the string `true` or `false`.

Example:

~~~xml
<target name="show-feature" if="feature.enabled">
    <echo message="Feature is enabled"/>
</target>
~~~

If the `feature.enabled` property is set to the string `false`:

~~~bash
ant -Dfeature.enabled=false show-feature
~~~

The `show-feature` target is still eligible to run, because the property exists.

Therefore, if `condition` uses `else="false"`, the property is always set in both branches. A target with `if="feature.enabled"` will run even when the value is `false`.

Example:

~~~xml
<condition property="feature.enabled"
           value="true"
           else="false">
    <available file="config/feature.properties" type="file"/>
</condition>
~~~

With this configuration, you should not use `if="feature.enabled"` directly to represent a boolean check. Use a condition type like `istrue` to evaluate the value's content:

~~~xml
<condition property="run-feature">
    <istrue value="${feature.enabled}"/>
</condition>

<target name="build-feature" if="run-feature">
    <echo message="Building feature"/>
</target>
~~~

In the case where the `feature.enabled` property is the string `true`, `run-feature` is set. If the value is `false`, `run-feature` is not set.

### 3.2. When to Use `isset`, `istrue`, and `isfalse`?

These three condition types check three different meanings:

| Condition | Checks |
|---|---|
| isset | Whether the property exists. |
| istrue | Whether the provided value represents `true`. |
| isfalse | Whether the provided value represents `false`. |

Example:

~~~xml
<target name="check-flags">
    <condition property="flag.was.provided">
        <isset property="feature.enabled"/>
    </condition>

    <condition property="feature.is.true">
        <istrue value="${feature.enabled}"/>
    </condition>

    <condition property="feature.is.false">
        <isfalse value="${feature.enabled}"/>
    </condition>
</target>
~~~

If `feature.enabled` does not exist, `isset` returns `false`. `istrue` and `isfalse` are used to interpret the provided boolean value; they do not replace checking whether the property has been declared.

When you need to clearly distinguish three states—unconfigured, enabled, and disabled—check existence first and then interpret the value.

### 3.3. Dependencies Still Run When a Target Is Skipped

The `if`/`unless` attributes decide whether the body of the target is executed. The target's dependencies are processed before Ant evaluates and executes that target's body.

Example:

~~~xml
<target name="prepare">
    <echo message="Prepare build"/>
</target>

<target name="deploy" depends="prepare" if="is.production">
    <echo message="Deploy production"/>
</target>
~~~

If `is.production` is not set, the `deploy` body is skipped, but the `prepare` target still runs because it is a dependency.

This is important when designing a build: avoid placing a time-consuming operation or one with unnecessary side effects into a conditional target's dependency if you want to avoid that operation when the condition is false.

## 4. Commonly Used Condition Types

The `condition` task does not define how to check each data type itself. The specific check is described by nested condition types inside it.

### 4.1. `available`: Checking Files, Directories, or Classes

`available` checks whether a resource is available.

Checking a file:

~~~xml
<condition property="config.found">
    <available file="config/app.properties" type="file"/>
</condition>
~~~

Checking a directory:

~~~xml
<condition property="output.dir.exists">
    <available file="build/classes" type="dir"/>
</condition>
~~~

You can check whether a class can be found via a classpath:

~~~xml
<condition property="logging.available">
    <available classname="org.example.logging.Logger">
        <classpath refid="compile.classpath"/>
    </available>
</condition>
~~~

Some common attributes of `available`:

- `file`: path of the file or directory to check.
- `type`: restricts the resource type, usually `file` or `dir`.
- `classname`: name of the Java class to look up.
- `resource`: name of the resource to look up.
- `filepath` or `classpath`: search path matching the resource type.
- `classpathref`: reference to a path declared with an `id`.

`available` can also appear as a standalone task to set a property. When inside `condition`, it acts as a condition type and supplies a `true`/`false` result to the outer `condition` task.

### 4.2. `equals`: Comparing Two Values

`equals` compares two values:

~~~xml
<target name="detect-environment">
    <condition property="is.production">
        <equals arg1="${environment}" arg2="production"/>
    </condition>
</target>
~~~

If `environment` equals `production`, the `is.production` property is set.

Case differences can be ignored:

~~~xml
<condition property="is.production">
    <equals
        arg1="${environment}"
        arg2="production"
        casesensitive="false"/>
</condition>
~~~

Leading and trailing whitespace can be removed before comparing using `trim`:

~~~xml
<condition property="is.staging">
    <equals
        arg1="${environment}"
        arg2="staging"
        trim="true"
        casesensitive="false"/>
</condition>
~~~

`equals` is useful when the build needs to branch by profile, environment name, version, or configuration value.

### 4.3. `contains`: Checking Substrings

`contains` checks whether a string contains a substring.

~~~xml
<condition property="is.snapshot">
    <contains
        string="${app.version}"
        substring="SNAPSHOT"/>
</condition>
~~~

If `app.version` is `2.5.0-SNAPSHOT`, the `is.snapshot` property is set.

You can use the `casesensitive` attribute to control case sensitivity:

~~~xml
<condition property="has.release-label">
    <contains
        string="${release.label}"
        substring="release"
        casesensitive="false"/>
</condition>
~~~

`contains` is suitable for simple checks. If you need complex pattern matching, use a condition type for regular expressions if your Ant environment has the corresponding support.

### 4.4. `os`: Checking the Operating System

`os` checks information about the operating system running Ant. It is useful when you need to choose scripts, paths, or options by platform.

Example:

~~~xml
<target name="detect-platform">
    <condition property="platform.windows">
        <os family="windows"/>
    </condition>

    <condition property="platform.unix">
        <os family="unix"/>
    </condition>
</target>
~~~

Some attributes that can be used with `os`:

| Attribute | Meaning |
|---|---|
| family | Operating system family, such as `windows` or `unix`. |
| name | Operating system name according to runtime information. |
| arch | Machine architecture, such as `x86_64`. |
| version | Operating system version. |

You can check more specifically:

~~~xml
<condition property="is.windows.64bit">
    <and>
        <os family="windows"/>
        <os arch="amd64"/>
    </and>
</condition>
~~~

The actual architecture name depends on the JVM and operating system; before relying on a specific value, check the runtime information of the build environment.

### 4.5. `uptodate`: Checking Whether a Target File Is Newer Than a Source File

`uptodate` checks the modification timestamp status between a source file and a target file.

~~~xml
<condition property="report.is.current">
    <uptodate
        srcfile="src/report.xml"
        targetfile="build/report.html"/>
</condition>
~~~

If the target file exists and is not older than the source file according to Ant's timestamp comparison rules, the condition is true. If the target file does not exist yet or needs to be regenerated, the condition is false.

You can use a property to decide whether the output needs to be regenerated:

~~~xml
<target name="check-report">
    <condition property="report.needs.build">
        <not>
            <uptodate
                srcfile="src/report.xml"
                targetfile="build/report.html"/>
        </not>
    </condition>
</target>

<target name="generate-report" depends="check-report" if="report.needs.build">
    <echo message="Generating report"/>
</target>
~~~

In a real build, a report-generating task would replace `echo`. This check suits steps that generate artifacts from sources, though keep in mind that timestamps do not always fully reflect file content. If a file is modified without its timestamp being updated properly, the check result might not reflect the actual content.

## 5. Combining Conditions with `and`, `or`, and `not`

Logical condition types let you combine multiple smaller conditions into one composite condition.

### 5.1. `and`: All Conditions Must Be True

`and` returns `true` when every child condition is true.

Example allowing publishing only when the environment is `production` and the artifact already exists:

~~~xml
<target name="detect-publish-ready">
    <condition property="publish.ready">
        <and>
            <equals arg1="${environment}" arg2="production"/>
            <available file="build/app.jar" type="file"/>
        </and>
    </condition>
</target>
~~~

Result:

| environment | JAR file exists | publish.ready |
|---|---|---|
| production | Yes | Set |
| production | No | Not set |
| staging | Yes | Not set |
| staging | No | Not set |

`and` is suitable when an operation requires multiple prerequisites to be satisfied together.

### 5.2. `or`: Only One Condition Needs to Be True

`or` returns `true` if at least one child condition is true.

Example allowing a debug build in the `development` or `testing` environment:

~~~xml
<condition property="debug.allowed">
    <or>
        <equals arg1="${environment}" arg2="development"/>
        <equals arg1="${environment}" arg2="testing"/>
    </or>
</condition>
~~~

As long as one of the two comparisons is true, `debug.allowed` is set.

### 5.3. `not`: Inverting the Result

`not` inverts the result of a child condition:

~~~xml
<condition property="config.missing">
    <not>
        <available file="config/app.properties" type="file"/>
    </not>
</condition>
~~~

If the file does not exist, `available` returns `false`; `not` inverts it to `true` and the `config.missing` property is set.

`not` usually contains a single child condition. If you need to negate a group of conditions, place `and` or `or` inside `not`.

### 5.4. Multi-Level Combinations

Logical conditions can be nested to describe business conditions:

~~~xml
<condition property="deploy.allowed">
    <and>
        <equals arg1="${environment}" arg2="production"/>
        <available file="build/app.jar" type="file"/>
        <or>
            <equals arg1="${release.channel}" arg2="stable"/>
            <equals arg1="${release.channel}" arg2="hotfix"/>
        </or>
    </and>
</condition>
~~~

The condition above is true when:

1. The environment is `production`.
2. The file `build/app.jar` exists.
3. The release channel is `stable` or `hotfix`.

This nesting is easier to read when you separate logical groups with `and` and `or`. For complex expressions, split them into intermediate properties so maintainers can easily understand and verify them.

## 6. Creating Conditional Properties for Multiple Scenarios

### 6.1. Checking Optional Configuration

A project may have a separate configuration file for each developer machine. If the file does not exist, the build uses default values; if it exists, the build loads that configuration.

~~~xml
<target name="load-local-config">
    <condition property="local.config.exists">
        <available file="config/local.properties" type="file"/>
    </condition>
</target>

<target name="use-local-config" depends="load-local-config" if="local.config.exists">
    <loadproperties srcFile="config/local.properties" prefix="local"/>
</target>

<target name="use-default-config" depends="load-local-config" unless="local.config.exists">
    <echo message="Using default configuration"/>
</target>
~~~

Here `condition` creates the `local.config.exists` flag. The two subsequent targets use the same property to select a branch.

If the file is required, do not silently fall back to a default branch. Fail the build with a clear message when the file is missing.

### 6.2. Checking the Release Version

Suppose the project uses the `app.version` property:

~~~xml
<target name="detect-release-type">
    <condition property="release.is.final">
        <and>
            <not>
                <contains string="${app.version}" substring="SNAPSHOT"/>
            </not>
            <not>
                <contains string="${app.version}" substring="alpha"/>
            </not>
        </and>
    </condition>
</target>

<target name="publish-final" depends="detect-release-type" if="release.is.final">
    <echo message="Publishing final release"/>
</target>
~~~

This example illustrates combining string conditions. For complex versioning rules, use a dedicated version parser rather than relying on a few simple substrings.

### 6.3. Checking the Operating System to Choose Tasks

You can create a property for each platform:

~~~xml
<target name="detect-platform">
    <condition property="is.windows">
        <os family="windows"/>
    </condition>

    <condition property="is.unix">
        <os family="unix"/>
    </condition>
</target>

<target name="prepare-windows" depends="detect-platform" if="is.windows">
    <echo message="Prepare Windows environment"/>
</target>

<target name="prepare-unix" depends="detect-platform" if="is.unix">
    <echo message="Prepare Unix environment"/>
</target>
~~~

In a real project, the two targets can contain tasks that run scripts or prepare tools specific to each operating system. OS detection only creates conditional flags; it does not install the required tools itself.

### 6.4. Checking Output Files Before Packaging

You can use `available` to check that an artifact already exists before running packaging or deployment tasks:

~~~xml
<target name="check-artifact">
    <condition property="artifact.exists">
        <available file="build/app.jar" type="file"/>
    </condition>
</target>

<target name="deploy" depends="check-artifact" if="artifact.exists">
    <echo message="Deploying build/app.jar"/>
</target>

<target name="missing-artifact" depends="check-artifact" unless="artifact.exists">
    <fail message="Artifact build/app.jar does not exist"/>
</target>
~~~

This produces a clear message if the artifact has not been created yet. In a real build, add appropriate compilation or packaging dependencies so the artifact is created before the check step.

## 7. Evaluation Timing of `condition` and Property Scope

### 7.1. Properties Are Created When the `condition` Task Runs

The `condition` task only evaluates when Ant executes the target containing that task. Therefore, a target using a conditional property must depend on the target that creates the property:

~~~xml
<target name="detect">
    <condition property="has.source">
        <available file="src/Main.java" type="file"/>
    </condition>
</target>

<target name="compile-optional" depends="detect" if="has.source">
    <javac srcdir="src" destdir="build/classes"/>
</target>
~~~

If `depends="detect"` is omitted, the `compile-optional` target may be checked before the `has.source` property is created. Declare dependencies so the execution order is explicit.

### 7.2. Properties Are Immutable

Standard Ant properties are set once. If a property already exists, the `condition` task cannot overwrite it with a new result.

Example:

~~~xml
<condition property="is.production">
    <equals arg1="${environment}" arg2="production"/>
</condition>
~~~

If `is.production` has already been passed on the command line:

~~~bash
ant -Dis.production=false deploy
~~~

then `condition` does not replace the existing `false` value. Moreover, a target with `if="is.production"` still checks whether the property exists, so it remains eligible to run.

If you want to let the build runner choose a mode, design property names and value checks consistently. You can use a separate input property and then create another result property using `condition` and `istrue`/`equals`.

### 7.3. Conditional Property Names Should Be Meaningful

Choose names that express a true or false state, for example:

- `is.production`
- `has.database.config`
- `artifact.exists`
- `report.needs.build`
- `deploy.allowed`
- `debug.enabled`

Names like `flag1` or `check2` force readers to trace back through the entire build file to understand their meaning.

## 8. Complete Example: Environment-Based Conditional Build

The example below combines `equals`, `available`, `os`, `and`, `or`, and targets with `if`/`unless`.

~~~xml
<project name="inventory-app" default="build" basedir=".">

    <property name="environment" value="development"/>
    <property name="build.dir" location="build"/>
    <property name="artifact.file" location="${build.dir}/inventory-app.jar"/>

    <target name="detect-environment">
        <condition property="is.production">
            <equals
                arg1="${environment}"
                arg2="production"
                casesensitive="false"
                trim="true"/>
        </condition>

        <condition property="is.development">
            <equals
                arg1="${environment}"
                arg2="development"
                casesensitive="false"
                trim="true"/>
        </condition>
    </target>

    <target name="detect-platform">
        <condition property="is.windows">
            <os family="windows"/>
        </condition>

        <condition property="is.unix">
            <os family="unix"/>
        </condition>
    </target>

    <target name="prepare">
        <mkdir dir="${build.dir}/classes"/>
        <echo message="Preparing ${environment} build"/>
    </target>

    <target name="compile" depends="prepare">
        <echo message="Compile application"/>
        <!-- Replace echo with the javac task in a real project. -->
    </target>

    <target name="package" depends="compile">
        <echo file="${artifact.file}" message="Placeholder artifact"/>
        <!-- Replace echo with the jar task in a real project. -->
    </target>

    <target name="detect-artifact" depends="package">
        <condition property="artifact.exists">
            <available file="${artifact.file}" type="file"/>
        </condition>
    </target>

    <target name="verify-production"
            depends="detect-environment,detect-artifact">
        <condition property="production.deploy.allowed">
            <and>
                <istrue value="${is.production}"/>
                <isset property="artifact.exists"/>
            </and>
        </condition>
    </target>

    <target name="deploy-production"
            depends="verify-production"
            if="production.deploy.allowed">
        <echo message="Deploying production artifact"/>
    </target>

    <target name="show-development-message"
            depends="detect-environment"
            if="is.development">
        <echo message="Development build: deployment is optional"/>
    </target>

    <target name="build" depends="package,detect-platform">
        <echo message="Build completed"/>
    </target>

</project>
~~~

In the example, `echo` creates a placeholder file with a `.jar` extension to illustrate the `available` check. This is not a valid JAR; in a real project, replace this part with the `jar` task after compiling real source code.

Commands you can run:

~~~bash
# Build with the default development environment
ant

# Specify the production environment and check deployment conditions
ant -Denvironment=production deploy-production

# Run the target that displays the development message
ant show-development-message

# Inspect project targets and descriptions
ant -projecthelp
~~~

Conditional flow of `deploy-production`:

~~~text
detect-environment ─┐
                    ├──> verify-production ──> deploy-production
package ──> detect-artifact ┘
~~~

The `verify-production` target only sets `production.deploy.allowed` when the environment is `production` and the artifact exists. The `deploy-production` target only runs its body when this property is set. The dependencies of `deploy-production` are still executed before Ant checks the condition of that target itself.

## 9. Common Misconceptions

### 9.1. Thinking `condition` Creates a Mutable Boolean Variable

`condition` creates a string property according to Ant's property rules. A property that has already been set cannot be overwritten by a normal declaration.

### 9.2. Thinking `if="flag"` Checks Whether `flag` Has the Value `true`

`if` and `unless` check whether a property exists. A property with the value `false` still exists. Use `istrue` or `isfalse` when you need to interpret boolean content.

### 9.3. Forgetting the Property-Creating Dependency

If a target uses a property created by `condition`, make sure that target depends on the target containing `condition`. Otherwise, the property may not exist yet when the target is checked.

### 9.4. Using `available` as a File Content Check

`available` checks the presence and type of a resource; it does not read the contents to validate values inside. If you need to check content, read the file with an appropriate task and then compare values.

### 9.5. Overly Complex Nested Conditions

A deeply nested `and`/`or` expression can be hard to maintain. Split it into clearly named intermediate properties if multiple targets need to share part of a condition.

### 9.6. Using `else` and Then Checking with `if`

If `condition` sets a property to `true` or `false` using `else`, a target with `if` still runs in both cases because the property always exists. Use an intermediate condition that is only set when the expression is true, or use `istrue` to check the value.

## 10. Designing Maintainable Conditions

When creating conditional properties in a build file, follow these steps:

1. Identify the exact state to check: whether a file exists, whether a value equals a string, whether the OS matches, or whether multiple conditions are true together.
2. Choose an appropriate condition type such as `available`, `equals`, `contains`, `os`, `uptodate`, or `isset`.
3. Use `and`, `or`, and `not` to combine smaller conditions when needed.
4. Set the result property with a name describing the state, such as `artifact.exists` or `deploy.allowed`.
5. Place the `condition` task in a separate target if multiple targets need to use the result.
6. Declare `depends` so targets using the property run after the target creating the property.
7. Use `if`/`unless` for checking property existence; use `istrue`/`isfalse` when checking boolean values.
8. Avoid reusing the same property name for multiple purposes or expecting a property to be recomputed within the same project.

Conditions should reflect a determinable state. If an important operation such as releasing or deploying requires multiple conditions, represent each condition as a separate property and combine them in an aggregate condition. This makes logs, dependencies, and target execution decisions easier to understand.

## 11. Key Takeaways

- **condition** evaluates a condition type and creates a property based on the result.
- **property** is the name of the property receiving the result; **value** is the value when true; **else** is the value when false.
- If `else` is not declared, the property is normally only set when the condition is true.
- **isset** checks whether a property exists; **istrue** and **isfalse** check boolean content.
- **available** checks resources; **equals** compares values; **contains** searches for substrings; **os** checks the platform; **uptodate** compares timestamp status.
- **and**, **or**, and **not** let you combine multiple conditions.
- Target `if`/`unless` checks property existence, not the strings `true`/`false`.
- A target's dependencies still run even when the target body is skipped by `if`/`unless`.
- A target using a conditional property must depend on the target that creates the property.
- Ant properties are immutable; choose distinct property names for each result that needs to be stored.

By using `condition` to turn environment states into meaningful properties, you can build clear, reusable, and easy-to-understand conditional targets in Apache Ant.
