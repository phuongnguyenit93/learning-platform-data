# Checking Operating System, Strings, and Whether Properties Are Set

In Apache Ant, a build file often needs to change its behavior depending on the running environment. For example, a command may only work on Windows; a deployment step may only be allowed to run when `env` has the value `prod`; or an integration test target may only need to run when the caller has enabled a property.

Ant provides **condition** to check these conditions. You can check the operating system, compare strings, search for a text snippet, or determine whether a property already exists. The condition result is typically used to set a property, and then other targets rely on that property to decide whether to perform their work.

This lesson focuses on three groups of checks: operating systems, string values, and property existence. The key point is distinguishing **a property that has been set** from **a property with a true boolean value**; these two concepts are not the same in Ant.

## 1. Conditions in Ant

A condition is an expression that returns a true or false result. Ant has many condition types and allows nesting them inside the `condition` task.

Basic structure:

```xml
<condition property="condition.name">
    <!-- A condition type -->
</condition>
```

If the inner condition is true, Ant sets the `condition.name` property. If the condition is false, this property is not set by that task.

Example:

```xml
<condition property="is.production">
    <equals arg1="${env}" arg2="prod"/>
</condition>
```

If the value of the `env` property equals `prod`, the `is.production` property is set. Otherwise, this property is not set.

Then, targets can use `if` or `unless`:

```xml
<target name="deploy" if="is.production">
    <echo message="Running production deployment step"/>
</target>

<target name="show-dev-help" unless="is.production">
    <echo message="This is not a production configuration"/>
</target>
```

In Ant, `if` and `unless` on a target check **property existence**, not whether the property's string value is `true`. This is an important rule when designing conditions.

## 2. Checking the Operating System with `os`

The `os` condition checks operating system information provided by the JVM, such as the OS family, name, architecture, and version.

Example running a target only on Windows:

```xml
<condition property="is.windows">
    <os family="windows"/>
</condition>

<target name="windows-setup" if="is.windows">
    <echo message="Running configuration step for Windows"/>
</target>
```

When Ant runs on an operating system in the `windows` family, the condition is true and the `is.windows` property is set. In other environments, the property is not set, so the target is skipped.

### Attributes of `os`

The `os` condition supports attributes to identify the environment:

| Attribute | Meaning | Example |
|---|---|---|
| `family` | Operating system group | `windows`, `unix`, `mac` |
| `name` | Operating system name reported by the JVM | `Windows 11`, `Linux`, specific OS name |
| `arch` | Hardware/JVM architecture | `amd64`, `aarch64`, `x86_64` depending on environment |
| `version` | Operating system version string | Value reported by the JVM |

Multiple attributes can be combined in the same condition:

```xml
<condition property="windows-x64">
    <os family="windows" arch="amd64"/>
</condition>
```

When multiple attributes are declared, the condition must satisfy all provided criteria. Note that `arch` and `version` values depend on the JVM and operating system; the same platform may be reported with different strings across environments.

### Distinguishing `family` from `name`

`family` is useful when you only need to distinguish an operating system group. For example, if a shell script runs on Linux and compatible Unix systems, checking `family="unix"` is usually more appropriate than comparing a specific operating system name.

If separate behavior is needed for macOS, you can check `family="mac"`:

```xml
<condition property="is.mac">
    <os family="mac"/>
</condition>
```

If you need to distinguish a specific operating system name, use `name`:

```xml
<condition property="is.linux">
    <os name="Linux"/>
</condition>
```

Do not rely on a fixed `os.name` string if the goal is to support an entire operating system family. Use `family` whenever possible so the build depends less on specific version names.

### Running a Target on Every Operating System Except Windows

You can use the `not` condition:

```xml
<condition property="is.non-windows">
    <not>
        <os family="windows"/>
    </not>
</condition>

<target name="run-shell-script" if="is.non-windows">
    <echo message="Running script for non-Windows environment"/>
</target>
```

`not` inverts the result of the inner condition. For more complex conditions, Ant also provides `and` and `or`.

## 3. Checking Strings with `equals`

The `equals` condition compares two strings:

```xml
<condition property="is.production">
    <equals arg1="${env}" arg2="prod"/>
</condition>
```

If `env` has the exact value `prod`, the `is.production` property is set.

You can use the `casesensitive` attribute to specify whether the comparison is case-sensitive:

```xml
<condition property="is.production">
    <equals
        arg1="${env}"
        arg2="PROD"
        casesensitive="false"/>
</condition>
```

With `casesensitive="false"`, values such as `prod`, `PROD`, or `Prod` can be treated as equal. If letter case matters in the configuration, declare `casesensitive` explicitly so the build file is easy to read.

### Comparing Empty Strings

`equals` can also check for an empty string:

```xml
<condition property="has.no.profile">
    <equals arg1="${profile}" arg2=""/>
</condition>
```

However, if `profile` has not been set yet, the expression `${profile}` may remain literally in the string after property substitution. If the goal is to check whether a property exists, use `isset`; if the goal is to compare values, ensure the property is set beforehand.

## 4. Checking Whether a String Contains Text with `contains`

The `contains` condition checks whether a string contains a substring:

```xml
<condition property="uses.json">
    <contains
        string="${dependencies}"
        substring="json"/>
</condition>
```

If the value of `dependencies` contains the string `json`, the `uses.json` property is set.

You can configure a case-insensitive comparison:

```xml
<condition property="mentions.windows">
    <contains
        string="${platform.description}"
        substring="windows"
        casesensitive="false"/>
</condition>
```

This condition is useful for descriptive strings or simple configuration values. Do not use `contains` to parse a complex format such as a dependency list with custom quoting or delimiters; in that case, use an appropriate data parsing mechanism.

## 5. Checking Whether a Property Is Set with `isset`

The `isset` condition checks whether a property exists in Ant's Project:

```xml
<condition property="has.deploy.host">
    <isset property="deploy.host"/>
</condition>
```

If the `deploy.host` property has been set, even if its value is an empty string, the condition is still true.

Example:

```xml
<property name="empty.value" value=""/>

<condition property="empty.is.set">
    <isset property="empty.value"/>
</condition>

<condition property="missing.is.set">
    <isset property="missing.value"/>
</condition>

<target name="show">
    <echo message="empty.value exists: ${empty.is.set}"/>
    <echo message="missing.value exists: ${missing.is.set}"/>
</target>
```

`empty.value` has been declared, so `empty.is.set` is set. `missing.value` does not exist yet, so `missing.is.set` is not set.

### `isset` Does Not Check Boolean Values

This is the easiest point to get confused about:

```bash
ant -Dfeature.enabled=false show
```

The command above still creates a user property named `feature.enabled`. Therefore:

```xml
<condition property="feature.was.provided">
    <isset property="feature.enabled"/>
</condition>
```

the condition is still true even though the property's value is the string `false`.

If you want to check whether the property was passed, use `isset`. If you want to check whether the value is boolean `true`, use `istrue` or compare with `equals`.

### Distinguishing `isset`, `if`, and `unless`

| Mechanism | What is checked |
|---|---|
| `<isset property="x"/>` | Whether property `x` exists |
| `<target if="x">` | Target runs if property `x` exists |
| `<target unless="x">` | Target runs if property `x` does not exist |
| `<equals arg1="PROPERTY_VALUE" arg2="true"/>` | Whether the string value of the property equals `true` |

Example:

```xml
<target name="feature-info" if="feature.enabled">
    <echo message="Property feature.enabled has been set"/>
</target>
```

The target above still runs if the caller passes `-Dfeature.enabled=false`, because Ant only checks whether the property exists.

## 6. Checking Boolean Values with `istrue` and `isfalse`

If a property is used as an on/off flag, the `istrue` and `isfalse` conditions express intent more clearly than `isset`.

Example:

```xml
<condition property="run.integration">
    <istrue value="${integration.enabled}"/>
</condition>

<target name="integration-test" if="run.integration">
    <echo message="Running integration tests"/>
</target>
```

`istrue` checks whether the value is recognized by Ant as true. The `isfalse` condition checks whether the value is recognized as false:

```xml
<condition property="skip.integration">
    <isfalse value="${integration.enabled}"/>
</condition>
```

Boolean conditions recognize several equivalent forms such as `true`/`false`, `yes`/`no`, or `on`/`off` according to Ant's rules. If the application only allows the exact two strings `true` and `false`, use `equals` to check accurately rather than accepting other boolean representations.

If a property might not exist yet, set a default value or check existence before using that value in a condition. This avoids a missing property being misinterpreted as a valid configuration.

## 7. Combining Multiple Conditions with `and`, `or`, and `not`

Conditions can be nested to express a rule consisting of multiple criteria.

### `and`: All Conditions Must Be True

Example allowing deployment only when in the production environment, having a host, and running on Windows:

```xml
<condition property="can.deploy">
    <and>
        <equals arg1="${env}" arg2="prod"/>
        <isset property="deploy.host"/>
        <os family="windows"/>
    </and>
</condition>
```

The `can.deploy` property is only set when all three child conditions are true.

### `or`: Only One Condition Needs to Be True

Example enabling a target when the environment is macOS or Unix:

```xml
<condition property="supports.posix.tools">
    <or>
        <os family="mac"/>
        <os family="unix"/>
    </or>
</condition>
```

### `not`: Inverting the Result

Example checking that the environment is not production:

```xml
<condition property="is.not.production">
    <and>
        <isset property="env"/>
        <not>
            <equals arg1="${env}" arg2="prod"/>
        </not>
    </and>
</condition>
```

### Nested Combinations

You can combine `and`, `or`, and `not` to express rules clearly:

```xml
<condition property="can.run.local.tool">
    <and>
        <not>
            <os family="windows"/>
        </not>
        <or>
            <os family="mac"/>
            <os family="unix"/>
        </or>
        <isset property="tool.home"/>
    </and>
</condition>
```

In this example, the property is set if the environment belongs to macOS or Unix, is not Windows, and the `tool.home` property already exists. When building nested conditions, separate each group into a clear purpose so readers can easily understand and maintain it.

## 8. Complete Example: Selecting Targets by Operating System and Configuration

The following build file chooses a different preparation target depending on the operating system:

```xml
<project name="platform-build" default="build" basedir=".">

    <property name="env" value="dev"/>
    <property name="output.dir" value="build"/>

    <condition property="is.windows">
        <os family="windows"/>
    </condition>

    <condition property="is.unix">
        <os family="unix"/>
    </condition>

    <condition property="is.production">
        <equals arg1="${env}" arg2="prod"/>
    </condition>

    <target name="prepare-windows" if="is.windows">
        <echo message="Preparing Windows environment"/>
        <mkdir dir="${output.dir}/windows"/>
    </target>

    <target name="prepare-unix" if="is.unix">
        <echo message="Preparing Unix environment"/>
        <mkdir dir="${output.dir}/unix"/>
    </target>

    <target name="build" depends="prepare-windows,prepare-unix">
        <echo message="Build environment: ${env}"/>
    </target>

    <target name="deploy" if="is.production">
        <echo message="Deploying production"/>
    </target>

</project>
```

Default run:

```bash
ant
```

Ant sets `env=dev`, detects the operating system, and runs the appropriate preparation target.

Running for production:

```bash
ant -Denv=prod deploy
```

The `is.production` condition is evaluated based on the `env` value supplied from the command line. If the value equals `prod`, the `deploy` target is executed.

This example illustrates separating environment detection from target logic. When a rule needs to change, you can adjust the condition in one place instead of repeating conditions across many tasks.

## 9. Diagnosing When Conditions Do Not Behave as Expected

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Target `if` still runs even though property equals `false` | `if` checks existence, not value | Use `istrue` or `equals` to create the conditional property |
| Target is skipped even though property was passed | Wrong property name or condition creates the wrong property | Print input values and verify the property name |
| `os` condition does not match | JVM reports `os.name`, `os.arch`, or family differently than expected | Print system properties and use the appropriate `family` |
| String comparison fails | Letter case mismatch, whitespace, or unexpected actual value | Print strings inside quotes and check `casesensitive` |
| `isset` returns true for value `false` | Property exists even though content is the string `false` | This is expected behavior; use a condition that checks value |
| Condition property already existed beforehand so result never changes | Properties are immutable or a user property was passed | Use a distinct result property name and do not pass it externally |
| Condition uses a property that has no value yet | Property was not loaded before evaluation time | Set a default value or load configuration before the condition |

You can print environment information for inspection:

```xml
<target name="show-platform">
    <echo message="os.name=${os.name}"/>
    <echo message="os.arch=${os.arch}"/>
    <echo message="os.version=${os.version}"/>
    <echo message="env=${env}"/>
</target>
```

`os.name`, `os.arch`, and `os.version` are system properties provided by the JVM. They help explain why an OS-detection condition does not match as expected.

To check a property passed from the command line, run:

```bash
ant -Dfeature.enabled=false show-platform
```

Then use `isset` to check existence and `istrue`/`equals` to check content. These two steps help distinguish input errors from errors in the conditional expression.

## 10. Principles to Apply

- Use `os family` when you only need to recognize an operating system group; only use `name`, `arch`, or `version` when specific differentiation is needed.
- Use `equals` for exact string comparison; declare `casesensitive` explicitly if casing rules matter.
- Use `contains` when you need to check whether a piece of text appears in a string.
- Use `isset` when you need to know whether the caller provided a property.
- Use `istrue` or `isfalse` when a property carries an on/off meaning.
- Remember that `if` and `unless` on targets check whether a property exists.
- Use `and`, `or`, `not` to combine conditions; name result properties after business meaning.
- Do not use a condition result property as an input flag that callers can pass arbitrarily, because a previously passed property can affect the result due to immutability.
- Print actual values when diagnosing, especially for OS names, architectures, and configuration strings.

## 11. Key Takeaways

- `<condition property="...">` evaluates child conditions and sets the result property when the expression is true.
- `<os>` checks the family, name, arch, or version of the operating system.
- `<equals>` compares two strings; `<contains>` checks whether a string contains a substring.
- `<isset>` checks whether a property exists, even when its value is an empty string or `false`.
- `<istrue>` and `<isfalse>` check content according to Ant's boolean rules.
- `if` and `unless` on targets rely solely on property existence, without interpreting values as booleans.
- `<and>`, `<or>`, and `<not>` help combine multiple conditions.
- Ant properties are immutable; set inputs before conditions are evaluated and use distinct names for computed results.

When writing build files, clearly separate environment detection, configuration value checks, and checking whether a property was provided. Using the right condition type for each purpose keeps target execution predictable across Windows, macOS, Linux, and other CI environments.
