# Combining Checks with `and`, `or`, `not`, and `xor`

In Apache Ant, the **condition** task evaluates a condition and sets a property if the expression is true. A simple condition can check whether a property exists, a file is available, or a value equals an expected string. When a build decision depends on multiple factors at once, you can combine checks using four condition containers: **and**, **or**, **not**, and **xor**.

These containers let you express Boolean logic directly in the build file's XML. Instead of writing many targets with scattered checks, you can clearly describe a rule such as "publishing is allowed when in the production environment, deployment configuration exists, and the skip flag is not enabled".

## 1. Where to Use `and`, `or`, `not`, and `xor`

The **and**, **or**, **not**, and **xor** elements are condition containers. They do not perform build operations themselves; they take other conditions as child elements, combine their results, and return a true or false value.

Typically, containers are placed inside the **condition** task:

~~~xml
<condition property="build.allowed">
    <and>
        <isset property="env"/>
        <equals arg1="${env}" arg2="ci"/>
    </and>
</condition>
~~~

Ant evaluates the two child conditions:

- The **env** property must exist.
- The value of **env** must equal the string **ci**.

Only when both conditions are true is the **build.allowed** property set. That property can then be used to control subsequent targets or tasks.

A single condition can also be placed directly inside **condition**, but containers are useful when an expression has multiple parts or requires nested logical grouping.

## 2. The AND Operation: All Conditions Must Be True

**and** returns `true` when all child conditions are true. If even one child condition is false, the AND result is `false`.

Syntax:

~~~xml
<condition property="publish.allowed">
    <and>
        <isset property="deploy.config"/>
        <available file="config/production.properties" type="file"/>
        <equals arg1="${environment}" arg2="production"/>
    </and>
</condition>
~~~

The **publish.allowed** condition is only set when:

1. The **deploy.config** property already exists.
2. The file **config/production.properties** exists and is a file.
3. The **environment** property has the value **production**.

If any of the three factors is missing, the AND expression is not satisfied.

Truth table of AND with two inputs:

| A | B | A AND B |
|---|---|---|
| false | false | false |
| false | true | false |
| true | false | false |
| true | true | true |

AND fits rules that require multiple mandatory conditions to be met together, for example:

- Having both a JDK and a source directory before compiling.
- Having configuration and credentials before publishing.
- Being in the right environment and having the artifact before deploying.

### Example: Only Compile When Source Code and JDK Exist

~~~xml
<property name="src.dir" location="src/main/java"/>

<condition property="compile.ready">
    <and>
        <available file="${src.dir}" type="dir"/>
        <isset property="java.home"/>
    </and>
</condition>

<target name="compile" if="compile.ready"
        description="Compile when inputs are ready">
    <mkdir dir="build/classes"/>
    <javac srcdir="${src.dir}"
           destdir="build/classes"
           includeantruntime="false"/>
</target>
~~~

Here, the **compile** target only runs its body when the source directory exists and the **java.home** property has been set. In a real build, additional conditions can be added to check tools or more specific configuration.

## 3. The OR Operation: At Least One Condition Must Be True

**or** returns `true` when at least one child condition is true. The result is `false` only if all child conditions are `false`.

For example, the build is allowed to run the test suite if running in a CI environment or if the developer has enabled the test flag:

~~~xml
<condition property="run.tests">
    <or>
        <equals arg1="${environment}" arg2="ci"/>
        <isset property="force.tests"/>
    </or>
</condition>
~~~

When **environment** equals **ci**, the condition is already true even if the **force.tests** property does not exist. When not in CI, the **force.tests** property can enable the test suite manually.

Truth table of OR:

| A | B | A OR B |
|---|---|---|
| false | false | false |
| false | true | true |
| true | false | true |
| true | true | true |

OR fits rules with multiple alternative paths, such as:

- Using a JDK installed in the standard environment or a custom JDK path.
- Running tests if it is a CI build or the user explicitly requests them.
- Allowing packaging if at least one type of input resource is present.

### Example: Accepting Either of Two Configuration Files

~~~xml
<condition property="config.available">
    <or>
        <available file="config/local.properties" type="file"/>
        <available file="config/build.properties" type="file"/>
    </or>
</condition>

<target name="inspect-config" if="config.available">
    <echo message="A supported configuration file is available."/>
</target>
~~~

As long as one of the two files exists, the **config.available** property is set. Note: the OR condition only confirms that at least one file exists; it does not automatically decide which file will be loaded. The configuration selection logic still needs to be declared separately.

## 4. The NOT Operation: Inverting the Result of a Condition

**not** inverts the result of a child condition:

- If the child condition is true, NOT returns `false`.
- If the child condition is false, NOT returns `true`.

`not` takes a single child condition:

~~~xml
<condition property="skip.deploy.not.requested">
    <not>
        <isset property="skip.deploy"/>
    </not>
</condition>
~~~

The **skip.deploy.not.requested** property is set when the **skip.deploy** property does not exist yet.

A more practical example: only perform the publish step when no skip-request property exists:

~~~xml
<condition property="publish.enabled">
    <not>
        <isset property="skip.publish"/>
    </not>
</condition>

<target name="publish" if="publish.enabled"
        description="Publish artifact when not requested to skip">
    <echo message="Publishing artifact..."/>
</target>
~~~

If the user runs:

~~~bash
ant -Dskip.publish=true publish
~~~

The **skip.publish** property exists, so the NOT condition returns `false` and the **publish.enabled** property is not set. The body of the **publish** target is therefore skipped.

If **skip.publish** is not passed, the NOT condition is true and the target can run.

### NOT Can Wrap a Complex Expression

Not only can NOT invert a single condition, it can also wrap an entire AND or OR container:

~~~xml
<condition property="not.ready">
    <not>
        <and>
            <available file="build/app.jar" type="file"/>
            <available file="config/runtime.properties" type="file"/>
        </and>
    </not>
</condition>
~~~

The **not.ready** property is set if both files do not exist together. Logical equivalent:

~~~text
NOT (A AND B)
~~~

By De Morgan's law, this expression is equivalent to:

~~~text
(NOT A) OR (NOT B)
~~~

The first form is often easier to read when you want to express that a group of conditions is not yet satisfied simultaneously.

## 5. The XOR Operation: The Number of True Conditions Must Be Odd

**xor** is the exclusive OR operation. With two inputs, XOR is true when exactly one input is true; if both are true or both are false, the result is `false`.

In Ant's condition containers, XOR with multiple child conditions returns `true` when an **odd number** of child conditions are true. Therefore, with two inputs, it corresponds to the "exactly one of two" rule.

For example, the user must choose one of two deployment profiles, **blue** or **green**:

~~~xml
<property name="deploy.blue" value="false"/>
<property name="deploy.green" value="false"/>

<condition property="deployment.choice.valid">
    <xor>
        <equals arg1="${deploy.blue}" arg2="true" casesensitive="false"/>
        <equals arg1="${deploy.green}" arg2="true" casesensitive="false"/>
    </xor>
</condition>
~~~

The selection can be passed from the command line:

~~~bash
ant -Ddeploy.blue=true deploy
~~~

Or:

~~~bash
ant -Ddeploy.green=true deploy
~~~

Results with two conditions:

| Blue | Green | XOR | Meaning |
|---|---|---|---|
| false | false | false | No profile selected yet |
| true | false | true | Only Blue selected |
| false | true | true | Only Green selected |
| true | true | false | Both selected, invalid under the exclusion rule |

With three child conditions, XOR is true when one or all three are true. Specifically, one true condition or all three true conditions yield `true`; two true conditions yield `false`. This is a parity rule (an odd count of true values), not "exactly one" in all cases with more than two inputs.

If the business requirement is **exactly one of three options**, combine counting conditions or an appropriate AND/OR expression; do not assume a three-input XOR automatically guarantees exactly one selection.

### Using XOR to Detect Conflicting Choices

A common usage is ensuring the user enables exactly one of two mutually exclusive options, such as running a local server or using a remote server:

~~~xml
<property name="use.local.server" value="false"/>
<property name="use.remote.server" value="false"/>

<condition property="server.selection.valid">
    <xor>
        <equals arg1="${use.local.server}" arg2="true" casesensitive="false"/>
        <equals arg1="${use.remote.server}" arg2="true" casesensitive="false"/>
    </xor>
</condition>

<target name="start-tests" if="server.selection.valid">
    <echo message="Exactly one test server mode is selected."/>
</target>
~~~

If neither mode is selected or both modes are selected simultaneously, the **start-tests** target does not run. For critical choices, add a target that reports a clear error when the configuration is invalid.

## 6. Combining Multiple Containers to Create Nested Expressions

Containers can be nested according to the logical structure to be expressed. For example, an artifact is allowed to be published if:

- In the production environment and the deploy configuration file exists; **or**
- In the staging environment, the staging configuration exists, and the skip flag is not enabled.

Expression:

~~~text
(environment = production AND production-config-exists)
OR
(environment = staging AND staging-config-exists AND NOT skip-publish)
~~~

This can be expressed in Ant:

~~~xml
<condition property="publish.allowed">
    <or>
        <and>
            <equals arg1="${environment}" arg2="production"/>
            <available file="config/production.properties" type="file"/>
        </and>

        <and>
            <equals arg1="${environment}" arg2="staging"/>
            <available file="config/staging.properties" type="file"/>
            <not>
                <isset property="skip.publish"/>
            </not>
        </and>
    </or>
</condition>
~~~

The XML structure directly reflects the condition grouping:

- The outermost OR allows either of the two branches.
- The first AND requires both production conditions.
- The second AND requires all three staging conditions.
- NOT inverts the existence check for **skip.publish**.

When an expression has multiple levels, indent by group and use meaningful property names. This helps maintainers match the XML against business rules without having to manually parse a long expression.

### An Example with Three Condition Groups

Suppose a verification step is allowed to run when the build is CI, or when a developer enables local verification mode and the test directory exists:

~~~xml
<condition property="verification.enabled">
    <or>
        <equals arg1="${environment}" arg2="ci"/>
        <and>
            <equals arg1="${environment}" arg2="local"/>
            <isset property="run.local.verification"/>
            <available file="src/test" type="dir"/>
        </and>
    </or>
</condition>
~~~

This can be read in order:

1. If **environment** equals **ci**, the outermost condition is true.
2. Otherwise, Ant checks the AND branch.
3. The AND branch is only true when the environment is `local`, the verification-enabling property exists, and the test directory is available.
4. If both branches are false, **verification.enabled** is not set.

## 7. Single Conditions Commonly Combined with Containers

AND, OR, NOT, and XOR do not inspect the filesystem or property values themselves. They combine single conditions. Some commonly used conditions include:

| Condition | Purpose | Example |
|---|---|---|
| **isset** | Check whether a property exists | <code>&lt;isset property="release"/&gt;</code> |
| **equals** | Compare two values | <code>&lt;equals arg1="env" arg2="ci"/&gt;</code> |
| **available** | Check whether a file, directory, or resource is available | <code>&lt;available file="build/app.jar" type="file"/&gt;</code> |
| **os** | Check the operating system or OS family | <code>&lt;os family="windows"/&gt;</code> |
| **uptodate** | Check whether outputs are newer than inputs by timestamp | <code>&lt;uptodate targetfile="build/app.jar"&gt;...&lt;/uptodate&gt;</code> |
| **contains** | Check whether a string contains a substring | <code>&lt;contains string="message" substring="release"/&gt;</code> |

Example combining OS and tool existence:

~~~xml
<condition property="windows.tool.available">
    <and>
        <os family="windows"/>
        <available file="tools/build-helper.exe" type="file"/>
    </and>
</condition>
~~~

The property is only set when the operating system belongs to the Windows family and the tool file exists.

With **equals**, you can use **casesensitive="false"** if you do not want case sensitivity:

~~~xml
<equals arg1="${environment}"
        arg2="production"
        casesensitive="false"/>
~~~

With **available**, the **type** attribute can restrict the resource type to check, such as **file** or **dir**. If omitted, the condition checks path existence in the way supported by the task.

## 8. Passing `condition` Results to Targets with `if` and `unless`

The **condition** task sets a property when the expression is true. A target can use the **if** or **unless** attribute to decide whether its body is executed.

Example:

~~~xml
<condition property="tests.enabled">
    <or>
        <equals arg1="${environment}" arg2="ci"/>
        <isset property="force.tests"/>
    </or>
</condition>

<target name="test" if="tests.enabled"
        description="Run tests when requested">
    <junit>
        <!-- Test configuration -->
    </junit>
</target>
~~~

The **test** target only runs its body when the **tests.enabled** property exists.

You can use **unless** to express the opposite case:

~~~xml
<condition property="skip.publish">
    <or>
        <equals arg1="${environment}" arg2="local"/>
        <isset property="dry.run"/>
    </or>
</condition>

<target name="publish" unless="skip.publish"
        description="Publish when not in skip mode">
    <echo message="Publishing..."/>
</target>
~~~

The **publish** target is executed when the **skip.publish** property does not exist yet.

Important point: **if** and **unless** check the existence of the property, not evaluate its text value as a boolean. If a property is set to the string **false**, it still exists and a target with **if="property-name"** is still allowed to run. Therefore, let `condition` create the property only when the expression is true, instead of pre-declaring the result property with a value of **false**.

### A False Condition Does Not Create the Property

Example:

~~~xml
<condition property="release.ready">
    <and>
        <isset property="release.version"/>
        <available file="build/app.jar" type="file"/>
    </and>
</condition>
~~~

If the expression is false, the **release.ready** property is not set. This is the appropriate way to pair with **if="release.ready"**.

Do not write beforehand:

~~~xml
<property name="release.ready" value="false"/>
~~~

and expect the `condition` task to overwrite it to `true`, because standard Ant properties are only set once. The initial **false** value will remain.

## 9. `build.xml` Example: Checking Before Packaging and Publishing

The following example uses AND, OR, NOT, and XOR to organize conditions for a release process. The build only packages when source code and configuration exist; publishing is only allowed when in the appropriate environment, the user selects exactly one release channel, and the skip flag is not enabled.

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="inventory" default="package" basedir=".">

    <property name="src.dir" location="src/main/java"/>
    <property name="build.dir" location="build"/>
    <property name="environment" value="local"/>

    <property name="release.channel.blue" value="false"/>
    <property name="release.channel.green" value="false"/>

    <!-- Check compilation inputs -->
    <condition property="compile.ready">
        <and>
            <available file="${src.dir}" type="dir"/>
            <available file="config/build.properties" type="file"/>
        </and>
    </condition>

    <!-- Tests can run in CI or when requested -->
    <condition property="tests.enabled">
        <or>
            <equals arg1="${environment}" arg2="ci"/>
            <isset property="force.tests"/>
        </or>
    </condition>

    <!-- Exactly one of the two release channels must be selected -->
    <condition property="release.channel.valid">
        <xor>
            <equals arg1="${release.channel.blue}" arg2="true"
                    casesensitive="false"/>
            <equals arg1="${release.channel.green}" arg2="true"
                    casesensitive="false"/>
        </xor>
    </condition>

    <!-- Skipping publish must not be requested -->
    <condition property="publish.enabled">
        <and>
            <equals arg1="${environment}" arg2="production"/>
            <isset property="release.channel.valid"/>
            <not>
                <isset property="skip.publish"/>
            </not>
        </and>
    </condition>

    <target name="init">
        <mkdir dir="${build.dir}/classes"/>
        <mkdir dir="${build.dir}/dist"/>
    </target>

    <target name="compile" depends="init" if="compile.ready"
            description="Compile when inputs are ready">
        <javac srcdir="${src.dir}"
               destdir="${build.dir}/classes"
               includeantruntime="false"/>
    </target>

    <target name="test" depends="compile" if="tests.enabled"
            description="Run tests when enabled">
        <echo message="Run automated tests here"/>
    </target>

    <target name="package" depends="compile" if="compile.ready"
            description="Package application into a JAR">
        <jar destfile="${build.dir}/dist/inventory.jar"
             basedir="${build.dir}/classes"/>
    </target>

    <target name="publish" depends="package" if="publish.enabled"
            description="Publish artifact when release conditions are valid">
        <echo message="Publish the selected release channel here"/>
    </target>

</project>
~~~

Illustrative invocations:

~~~bash
# Build locally and package
ant package

# Run tests in CI
ant -Denvironment=ci test

# Publish Blue channel in production
ant -Denvironment=production -Drelease.channel.blue=true publish

# Publish Green channel in production
ant -Denvironment=production -Drelease.channel.green=true publish

# Request skipping publish
ant -Denvironment=production -Drelease.channel.blue=true -Dskip.publish=true publish
~~~

In the example, the two channel properties default to **false**; user properties passed via **-D** are set by Ant beforehand and retain their values when the build file processes declarations. XOR ensures exactly one channel has the value `true`. AND combines the production environment, a valid selection, and the non-skip condition.

This is an example illustrating how to organize conditions. In a real release process, you need to add credential checks, artifact verification, and publish tasks matching your deployment system.

## 10. Comparison Table of the Four Logical Operations

| Container | Result is true when | Common phrasing |
|---|---|---|
| **and** | All child conditions are true | All mandatory requirements must be met |
| **or** | At least one child condition is true | At least one valid option is present |
| **not** | The single child condition is false | Condition does not occur or flag does not exist |
| **xor** | Number of true child conditions is odd | Two choices: exactly one choice; multiple inputs: odd parity |

For two inputs, you can remember:

| A | B | AND | OR | XOR |
|---|---|---|---|---|
| false | false | false | false | false |
| false | true | false | true | true |
| true | false | false | true | true |
| true | true | true | true | false |

NOT inverts each value: **NOT false = true** and **NOT true = false**.

Some useful equivalent expressions:

- **NOT (A AND B)** is equivalent to **(NOT A) OR (NOT B)**.
- **NOT (A OR B)** is equivalent to **(NOT A) AND (NOT B)**.
- With two inputs, **A XOR B** is equivalent to **(A OR B) AND NOT (A AND B)**.

These equivalences help verify whether container grouping in XML matches the intended rule.

## 11. Common Mistakes When Combining Conditions

| Symptom | Cause | Solution |
|---|---|---|
| Target with `if` still runs even though property has value `false` | `if` checks property existence | Only create the property when the condition is true; do not use the string `false` as an off flag |
| AND is always `false` | At least one child condition is not satisfied | Check each child condition independently |
| OR is always `false` | All child conditions are `false` | Review property values, paths, and comparison conditions |
| NOT produces the opposite of what is expected | Confusing property existence with property value | Use `isset` to check existence; use `equals` to compare values |
| XOR fails when both options are enabled | XOR does not mean "at least one" | If you need exactly one of two, XOR fits; if you need at least one, use OR |
| XOR with three inputs accepts all three options true together | Multi-input XOR checks whether the count of `true` is odd | If you need exactly one of many options, build a dedicated checking expression |
| Condition does not see a newly set property | Property was declared in another target that has not executed yet or name is wrong | Ensure the property is set before the condition runs |
| Condition checks the wrong path | Relative path is resolved against a base directory or working directory different from expected | Use explicit `basedir`/`location` and verify the path |

When debugging a long expression, you can split branches into intermediate properties with clear names. For example, compute **production.config.ready** and **staging.config.ready** separately, then combine those two properties with OR. This makes the build file slightly longer but usually much easier to follow when conditions have multiple levels.

## 12. Principles for Organizing Conditional Expressions

- Use **and** for mandatory requirements that must all be true together.
- Use **or** for alternative choices where only one option needs to be true.
- Use **not** to invert a condition, especially when checking a skip flag or the absence of a factor.
- Use **xor** when an odd number of true conditions is required; with two options, that means exactly one option is enabled.
- Name result properties after business meaning, such as **compile.ready**, **tests.enabled**, or **publish.allowed**.
- Use single conditions like **isset**, **equals**, **available**, and **os** to check each specific factor.
- Indent XML by logical group so nested expressions remain readable.
- Remember that **if** and **unless** check property existence, whereas **equals** compares text values.
- Do not pre-declare a result property with a default value if you expect `condition` to set it later.

When combining AND, OR, NOT, and XOR properly, an Ant build file can express complex selection rules with a clear XML structure. Single conditions check individual factors, containers combine them into Boolean expressions, and the `condition` task converts the result into a property for targets to use. As a result, the build process can automatically decide which steps fit the current configuration and environment.
