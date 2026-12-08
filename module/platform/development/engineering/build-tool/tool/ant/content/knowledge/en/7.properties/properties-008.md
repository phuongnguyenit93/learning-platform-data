# Property Expansion Timing, Unset Properties, and Escape Characters

In Apache Ant, properties are how configuration values are stored for reuse in `build.xml`. You frequently encounter the `${property-name}` syntax in paths, filenames, classpaths, or messages. However, a property is only substituted if it already has a value at the time Ant processes that reference.

This is especially important when a property is set inside a target, when one target depends on another, or when a buildfile needs to preserve a string that looks like a property reference. If you misunderstand expansion timing, you may see literal `${...}` still appearing in output, or a path receiving an unexpected value.

After this lesson, you will be able to:

- Explain how Ant expands `${property.name}` expressions.
- Determine when a property must be set so a task can use it.
- Understand what happens when referencing a non-existent property.
- Distinguish an unset property from an empty-valued property.
- Use `$${...}` to preserve a property reference as literal text.
- Distinguish Ant escaping from XML escaping and `.properties` file escaping.

## 1. Properties and reference syntax

A property stores a configuration value under a name. Properties can be declared using the `<property>` task:

```xml
<project name="property-demo" default="show">
    <property name="app.name" value="HelloApp" />
    <property name="build.dir" location="build" />

    <target name="show">
        <echo message="Application: ${app.name}" />
        <echo message="Build directory: ${build.dir}" />
    </target>
</project>
```

When Ant processes the tasks in the `show` target, the expressions:

- `${app.name}` is replaced by the value of the `app.name` property.
- `${build.dir}` is replaced by the path resolved for the `build.dir` property.

The message output looks like:

```text
Application: HelloApp
Build directory: .../build
```

The full path depends on the project directory on the machine running the build.

Property names are case-sensitive. `${build.dir}` and `${Build.dir}` are two different references. Use meaningful and consistent names, such as `src.dir`, `build.dir`, `classes.dir`, and `jar.file`.

Properties are commonly used in task attributes:

```xml
<mkdir dir="${build.dir}/classes" />
<javac srcdir="${src.dir}" destdir="${build.dir}/classes" />
```

When Ant configures a task for execution, it replaces resolvable property references with their current values. Properties thus help avoid repeating paths and configuration details across multiple places.

## 2. Property expansion timing

The key point to remember is that Ant expands property references based on the properties existing at the time the value is processed. For tasks inside a target, task configuration and execution happen when the target runs. Consequently, a task can use a property set by an earlier task in the same execution flow.

Example:

```xml
<project name="timing-demo" default="show">
    <target name="show">
        <property name="greeting" value="Hello from Ant" />
        <echo message="${greeting}" />
    </target>
</project>
```

When running `ant show`, Ant executes the `<property>` task first, then configures and executes the `<echo>` task. Because `greeting` was set before `<echo>` needed that value, the output is:

```text
Hello from Ant
```

Task order inside a target matters. If one task needs a property created by another task, the task setting the property must run before the task using it.

### 2.1. Properties set in a dependent target

A property can also be set in a separate target and then used in a target that depends on it:

```xml
<project name="timing-demo" default="package">
    <property name="build.dir" location="build" />

    <target name="define-output">
        <property name="release.dir" value="${build.dir}/release" />
    </target>

    <target name="package" depends="define-output">
        <mkdir dir="${release.dir}" />
        <jar destfile="${release.dir}/app.jar" basedir="${build.dir}/classes" />
    </target>
</project>
```

When running `ant package`, Ant resolves the `define-output` dependency first. That target sets `release.dir`; afterward, the `package` target executes the tasks using `${release.dir}`.

The sequence can be illustrated as follows:

```text
ant package
     |
     v
define-output
     |
     +-- sets release.dir
     |
     v
package
     |
     +-- expands ${release.dir}
     +-- creates directory and JAR file
```

This is why `depends` not only orders build steps, but also ensures required properties are set before a target uses them.

### 2.2. Referencing before the property is set

If a task uses a property before that property exists, Ant cannot replace the reference with the desired value. Example:

```xml
<project name="timing-demo" default="wrong-order">
    <target name="show-version">
        <echo message="Version: ${app.version}" />
    </target>

    <target name="set-version">
        <property name="app.version" value="1.0" />
    </target>

    <target name="wrong-order" depends="show-version,set-version">
        <echo message="Build requested" />
    </target>
</project>
```

When running `ant wrong-order`, the `show-version` target is processed before `set-version`. At the time the `<echo>` task in `show-version` is configured, `app.version` does not exist yet. Ant typically leaves unresolved references intact, so the message looks like:

```text
Version: ${app.version}
```

Then `set-version` sets the `app.version` property. Setting the property late does not go back to reconfigure and re-execute the `<echo>` task that already ran earlier.

Fix the dependency order:

```xml
<target name="correct-order" depends="set-version,show-version">
    <echo message="Build requested" />
</target>
```

When running `ant correct-order`, `set-version` executes before `show-version`, so the message will be:

```text
Version: 1.0
```

In real buildfiles, declare dependencies according to the data needed by subsequent targets. Do not rely on a property being set in some target without ensuring that target runs first.

### 2.3. Project-level properties vs. target-level properties

Properties can be declared at the `<project>` level or inside a `<target>`:

```xml
<project name="demo" default="compile">
    <!-- Shared project configuration -->
    <property name="src.dir" location="src" />

    <target name="compile">
        <!-- Configuration set only when this target runs -->
        <property name="classes.dir" location="build/classes" />
        <mkdir dir="${classes.dir}" />
        <javac srcdir="${src.dir}" destdir="${classes.dir}" />
    </target>
</project>
```

Project-level properties are typically used for shared configuration needed by many targets. Properties placed inside a target are useful when a value only needs to be set if that target runs or when setup depends on an earlier step.

Do not assume that a property declared inside a target is scoped locally to that target. Standard Ant properties are project-wide and can be used by targets that run afterward. If local scope is needed, Ant has a dedicated mechanism such as the `<local>` task in supported versions; that is an advanced topic and differs from standard properties.

## 3. Unset properties: what happens?

An unset property is a property that does not exist in the current property set at the time Ant processes the reference. Example:

```xml
<target name="show">
    <echo message="Output: ${output.dir}" />
</target>
```

If no declaration set `output.dir` before the `<echo>` task is configured, Ant typically leaves the string `${output.dir}` unchanged. Ant does not replace non-existent properties with an empty string by default.

This matters when using properties in paths:

```xml
<copy file="config/app.properties" todir="${deploy.dir}" />
```

If `deploy.dir` is not set yet, the task may receive the string containing the literal reference `${deploy.dir}` as the path and fail during execution. When you see a literal property reference appear in logs or messages, check whether that property has been declared and whether the target setting it ran earlier.

### 3.1. Ways to set properties

Properties can be set from multiple sources. Some common methods:

**Declaring directly in the buildfile:**

```xml
<property name="app.version" value="1.0" />
```

**Reading from a property file:**

```xml
<property file="build.properties" />
```

Example contents of `build.properties`:

```properties
app.version=1.0
deploy.dir=build/deploy
```

**Receiving values from the command line:**

```bash
ant -Dapp.version=2.0 package
```

In the buildfile, you can reference `${app.version}`. Values passed with `-D` are set when Ant starts and are commonly used to override default values in the buildfile, since Ant properties cannot be modified once set.

**Reading environment variables:**

```xml
<property environment="env" />
<echo message="Java home: ${env.JAVA_HOME}" />
```

With the `environment="env"` declaration, Ant brings environment variables into properties prefixed with `env.`. For example, the `JAVA_HOME` environment variable is referenced with `${env.JAVA_HOME}`.

### 3.2. Declaration order and immutability

Standard Ant properties are immutable: once a property has a value, a subsequent standard declaration does not change that value.

```xml
<property name="environment" value="development" />
<property name="environment" value="production" />

<echo message="Environment: ${environment}" />
```

The message remains:

```text
Environment: development
```

The second declaration does not overwrite the existing value. This rule also explains why properties passed via `-D` retain priority: when the buildfile reaches a declaration of the same name, the property already exists, so the new value does not replace it.

Therefore, if a property is not yet set, you can set it in a later step for subsequent tasks to use. However, if a property is already set, you cannot treat it as a regular variable to reassign multiple times. Use different property names for different values or choose an appropriate configuration mechanism.

## 4. Distinguishing unset properties from empty properties

These two states are not the same:

- **Unset:** Ant has no property with that name.
- **Set to empty:** the property exists, but its value is an empty string.

Example:

```xml
<property name="optional.suffix" value="" />
<echo message="Suffix=[${optional.suffix}]" />
```

The `optional.suffix` property exists and has an empty value, so the message looks like `Suffix=[]`. If the property had not been declared, the reference might still appear literally as `${optional.suffix}`.

This distinction is especially important for a target's `if` and `unless` conditions. These attributes test **property existence**, not whether the value is the string `true`.

```xml
<target name="publish" if="publish.enabled">
    <echo message="Publish target is enabled" />
</target>

<target name="local-only" unless="ci.build">
    <echo message="Local build" />
</target>
```

- The `publish` target is considered for execution when the `publish.enabled` property exists.
- The `local-only` target is considered for execution when the `ci.build` property does not exist.
- If `publish.enabled` is set to the string `false`, the property still exists; the `if="publish.enabled"` condition is still satisfied.
- A property with an empty value is still a set property.

If you need to evaluate conditions by value, use conditional tasks such as `<condition>` with appropriate nested conditions instead of treating target `if`/`unless` as boolean comparisons.

Example checking whether a property exists:

```xml
<target name="check-version">
    <condition property="version.is.set">
        <isset property="app.version" />
    </condition>
    <echo message="Version property exists: ${version.is.set}" />
</target>
```

`<isset>` checks the existence of the `app.version` property; the `<condition>` task sets `version.is.set` when the condition is true. This is a useful way to turn existence status into another property for later steps to use.

## 5. Escape characters in property references

Ant recognizes `${...}` syntax as a property reference. Sometimes you want to preserve this syntax as literal text, for instance when generating template files, writing instructions, or passing a placeholder to another tool to process later.

In modern Ant, you can use two `$` characters to escape the opening of a property reference. The common syntax is `$${property-name}`. Ant strips one escape `$` character and keeps the string `${property-name}` instead of expanding that property during the current pass.

Example:

```xml
<project name="escape-demo" default="show">
    <property name="app.version" value="1.0" />

    <target name="show">
        <echo message="Expanded: ${app.version}" />
        <echo message="Literal: $${app.version}" />
    </target>
</project>
```

Illustrative output:

```text
Expanded: 1.0
Literal: ${app.version}
```

On the first line, Ant replaces `${app.version}` with the value `1.0`. On the second line, `$${app.version}` instructs Ant to keep the `${app.version}` syntax as text.

### 5.1. When do you need to preserve `${...}`?

Some practical cases:

- Generating a template configuration file containing placeholders for an application to substitute at runtime.
- Generating another script or buildfile that has its own `${...}` syntax.
- Printing instructions for users where property syntax needs to be shown.
- Passing an expression to a downstream tool rather than having Ant substitute it immediately.

Example generating a template file:

```xml
<target name="write-template">
    <echo file="build/app-template.properties" message="api.url=$${API_URL}${line.separator}api.key=$${API_KEY}" />
</target>
```

When the `<echo>` task writes the file, the placeholders `${API_URL}` and `${API_KEY}` are preserved for the application or deployment tool to substitute later. `${line.separator}` is an Ant property, so it expands to the operating system's newline character.

Note: the example above illustrates escaping placeholders for a later processing step. If the output file requires a specific format, also check the escaping rules of that format itself.

### 5.2. Escaping is not done with a backslash

Do not assume a backslash escapes a property reference in a buildfile:

```xml
<echo message="${app.version}" />
```

This is a standard property reference. Writing `\${app.version}` is not a reliable way to escape a property reference in Ant syntax; use `$${app.version}` when you want to keep the placeholder literal.

In XML, the `$` sign is not a special character. `$` escaping is a rule of Ant's property expansion mechanism, not an XML rule.

## 6. Distinguishing escaping in Ant, XML, and `.properties` files

An XML buildfile may pass through multiple processing layers. Each layer has its own rules:

| Context | Notation or syntax | Meaning |
|---|---|---|
| Ant property expansion | `${name}` | References the property named `name`. |
| Ant property expansion escape | `$${name}` | Preserves the literal string `${name}` as text. |
| XML attribute | `&amp;` | Represents the `&` character in XML content. |
| XML attribute | `&lt;` and `&gt;` | Represents the `<` and `>` characters in XML content. |
| XML attribute | `&quot;` and `&apos;` | Represents double and single quotes when needed. |
| Java properties file | `\n`, `\t`, `\\`, `\uXXXX` | Escapes according to Java properties file syntax. |

Example:

```xml
<echo message="A &amp; B" />
<echo message="Literal placeholder: $${user.name}" />
```

The first line uses `&amp;` so XML represents the `&` sign. The second line uses `$${user.name}` so Ant does not expand the property reference. The two escaping styles solve two different problems.

If loading a file with `<property file="build.properties" />`, file contents are read according to Java properties rules. Example:

```properties
message=Line one\nLine two
windows.path=C:\\tools\\java
```

Here `\n` and `\\` belong to properties file syntax; they are not Ant `${...}` escape syntax.

## 7. Scenarios requiring attention regarding expansion timing

### 7.1. Property values are expanded when the property is set

When a `<property>` task sets a value based on another property, references inside that value are processed at the time the property task sets that value. Example:

```xml
<property name="base.dir" location="project" />
<property name="classes.dir" location="${base.dir}/build/classes" />
```

`classes.dir` is constructed from the value of `base.dir` present at the time the second declaration is processed. Therefore, place base properties before derived properties.

If a reference does not exist yet at the time a property is set, do not expect it to be automatically recomputed after another property appears. Reorder the declarations or set the derived property in a target that runs after the base values are ready.

### 7.2. Property values do not automatically update when sources change

Properties are immutable, so a derived value does not behave like a spreadsheet formula recalculated whenever an input changes. Example:

```xml
<property name="root.dir" value="build" />
<property name="output.dir" value="${root.dir}/classes" />
```

Once `output.dir` is set, it retains the set value. Having another declaration for `root.dir` later does not cause `output.dir` to recalculate.

### 7.3. Values coming from the command line

When a user passes a property via `-D`, that value is available from the moment Ant launches:

```bash
ant -Dbuild.dir=build-ci package
```

In the buildfile:

```xml
<property name="build.dir" value="build" />
<target name="package">
    <echo message="Output directory: ${build.dir}" />
</target>
```

The `build-ci` value from the command line is kept because the property was already set before the `<property>` task in the buildfile tried to set the default value `build`. This is the standard way to allow changing paths or build modes without modifying the buildfile.

### 7.4. Values set by a property file

You can combine default values with a configuration file:

```xml
<property name="build.dir" value="build" />
<property file="build.properties" />
```

If `build.properties` contains `build.dir=build-local`, the default value was already set first, so the properties file does not overwrite it. If you want the configuration file to supply values first, place `<property file="build.properties" />` before default declarations or use an appropriate fallback structure. Because properties are immutable, the order of configuration sources affects the result.

## 8. Comprehensive example: managing configuration and placeholders

The following example combines project-level properties, target-set properties, command-line properties, unset properties, and placeholder escaping:

```xml
<project name="property-lifecycle" default="show">
    <!-- Default values; can be replaced with -D from the command line -->
    <property name="app.name" value="SampleApp" />
    <property name="build.dir" value="build" />

    <target name="define-release">
        <property name="release.dir" value="${build.dir}/release" />
        <property name="app.version" value="1.0" />
    </target>

    <target name="show" depends="define-release">
        <echo message="Application: ${app.name}" />
        <echo message="Version: ${app.version}" />
        <echo message="Release directory: ${release.dir}" />
        <echo message="Template placeholder: $${DEPLOY_ENV}" />
        <echo message="Optional value: ${optional.value}" />
    </target>
</project>
```

Run:

```bash
ant show
```

Illustrative output:

```text
Application: SampleApp
Version: 1.0
Release directory: build/release
Template placeholder: ${DEPLOY_ENV}
Optional value: ${optional.value}
```

Explanation:

- `app.name` and `build.dir` are set at the project level.
- `release.dir` and `app.version` are set when the `define-release` target runs.
- `show` depends on `define-release`, so the properties from that target already exist when the `echo` tasks need them.
- `$${DEPLOY_ENV}` preserves the placeholder for another system to substitute later.
- `optional.value` is not set yet, so its reference still displays literally.

Try passing different values:

```bash
ant -Dapp.name=TrainingApp -Dbuild.dir=out show
```

The `app.name` and `build.dir` values from the command line take precedence because they were set before the default declarations in the buildfile were processed. Then `release.dir` is set based on `build.dir` having the value `out`.

## 9. Practice exercises

### Exercise 1: Is the property set before or after use?

Given the buildfile:

```xml
<project name="timing" default="run">
    <target name="print">
        <echo message="Name=${app.name}" />
    </target>

    <target name="set-name">
        <property name="app.name" value="AntDemo" />
    </target>

    <target name="run" depends="print,set-name" />
</project>
```

Predict the message printed when running `ant run`. Then change the order to `depends="set-name,print"` and explain the difference.

### Exercise 2: Unset property vs. empty property

Consider two cases:

```xml
<property name="empty.value" value="" />

<target name="inspect">
    <echo message="Empty=[${empty.value}]" />
    <echo message="Missing=[${missing.value}]" />
</target>
```

Explain why the two messages produce different results. Then try using `if="empty.value"` and `if="missing.value"` on two separate targets to observe how existence checks behave.

### Exercise 3: Preserving a placeholder

Given the requirement to create a template file with content:

```text
server.url=${SERVER_URL}
```

Write an `<echo>` task using Ant to write that content to a file, even when the `SERVER_URL` property is not set. Use the appropriate escape syntax.

### Exercise 4: Order of configuration sources

Consider the buildfile:

```xml
<property name="mode" value="development" />
<property file="build.properties" />
<echo message="Mode: ${mode}" />
```

If `build.properties` contains `mode=production`, predict the final value. Then swap the order of the two property declarations and explain why the result changes.

### Suggested answers

- Exercise 1: With `print,set-name`, the `echo` task runs when `app.name` does not yet exist, so the reference may remain unexpanded. Changing to `set-name,print` ensures the property has the value `AntDemo` before `echo` runs.
- Exercise 2: `empty.value` exists with an empty string value; `missing.value` does not exist, so the reference usually remains literal. `if` checks property existence.
- Exercise 3: Use `server.url=$${SERVER_URL}` in the written content so Ant preserves `${SERVER_URL}`.
- Exercise 4: With the original order, `mode` was already set to `development`, so the properties file does not overwrite it. If the file is loaded first, `mode=production` is set first and the later default declaration does not replace the value.

## Conclusion

Ant expands property references based on values already present at the time the task or configuration value is processed. Therefore, declaration order and `depends` relationships determine whether a task sees a property. Unset properties are typically kept literally as `${name}`, whereas empty-valued properties are still considered set. When you need to pass a literal placeholder to a later processing step, use `$${name}` to escape Ant property expansion. At the same time, distinguish this rule from XML character escaping and `.properties` file escaping.
