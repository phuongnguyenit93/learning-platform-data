# Task-Level Conditions with the `ant:if` and `ant:unless` Namespaces

In an Apache Ant build file, there are tasks that only need to run when a feature is enabled, a property has been declared, or an input value is non-empty. Previously, conditions were usually placed at the `<target>` level. Since Ant 1.9.1, you can attach conditions directly to tasks and even to nested elements inside tasks using two special namespaces: `ant:if` and `ant:unless`.

This style allows the build file to express conditions right where the action takes place. For example, an `<echo>` task can run only when debug mode is enabled; or an `<arg>` can be added to an `<exec>` command only when the user requests extended arguments.

## 1. Declaring the Two Namespaces

Declare both namespaces on the root `<project>` element so tasks and child elements in the build file can use them:

```xml
<project name="conditional-tasks"
         default="demo"
         xmlns:if="ant:if"
         xmlns:unless="ant:unless">
    <!-- targets and tasks -->
</project>
```

The two namespace URIs must be exact:

| Prefix | Namespace URI | Meaning |
|---|---|---|
| `if` | `ant:if` | Keep the element when the condition is true |
| `unless` | `ant:unless` | Keep the element when the negated condition is true |

The `if` and `unless` prefixes are short names declared in XML. What matters for Ant to recognize the feature is the namespace URIs `ant:if` and `ant:unless`. If you use a prefixed attribute and forget to declare the corresponding namespace, the XML parser will report an error. This feature requires Apache Ant 1.9.1 or later.

## 2. Three Condition Types

Each namespace supports three suffixes: `true`, `blank`, and `set`. Combining the suffixes with the prefixes creates six attribute forms:

| Attribute | Element is kept when | Example |
|---|---|---|
| `if:true` | The attribute value evaluates to `true` | `if:true="${feature.enabled}"` |
| `unless:true` | The attribute value evaluates to `false` | `unless:true="${feature.enabled}"` |
| `if:blank` | The attribute value is `null` or an empty string | `if:blank="${report.name}"` |
| `unless:blank` | The attribute value is non-empty | `unless:blank="${report.name}"` |
| `if:set` | The property with the specified name has been declared | `if:set="feature.enabled"` |
| `unless:set` | The property with the specified name has not been declared | `unless:set="feature.enabled"` |

### `true`: Checking True or False Values

`if:true` and `unless:true` check the value after Ant performs property substitution. This is the right choice when a property carries an on/off meaning and has a clear boolean value.

```xml
<project name="boolean-condition"
         default="show"
         xmlns:if="ant:if"
         xmlns:unless="ant:unless">

    <property name="feature.enabled" value="true"/>
    <property name="debug.enabled" value="false"/>

    <target name="show">
        <echo message="Feature is enabled"
              if:true="${feature.enabled}"/>

        <echo message="Feature is disabled"
              unless:true="${feature.enabled}"/>

        <echo message="Debug info is enabled"
              if:true="${debug.enabled}"/>

        <echo message="Debug info is disabled"
              unless:true="${debug.enabled}"/>
    </target>
</project>
```

With the values above, the message about `feature.enabled` being enabled and the message about `debug.enabled` being disabled will be printed. The other two tasks are skipped. Use explicit boolean values like `true` and `false` so readers can easily understand the build file's intent.

The point to remember is that `if:true` checks the **value** of the expression, not whether the property exists. If you need to check existence, use `if:set`.

### `set`: Checking Whether a Property Has Been Declared

`if:set` and `unless:set` check the existence of a property. The current value of the property does not affect the result of this check.

```xml
<project name="property-existence"
         default="show"
         xmlns:if="ant:if"
         xmlns:unless="ant:unless">

    <property name="debug.enabled" value="false"/>

    <target name="show">
        <echo message="debug.enabled has been declared"
              if:set="debug.enabled"/>

        <echo message="publish.enabled has not been declared"
              unless:set="publish.enabled"/>
    </target>
</project>
```

The first task still runs even though `debug.enabled` has the value `false`, because this property exists. This is an important difference between the two forms:

```xml
<!-- Runs when the property exists, even if its value is false or an empty string. -->
<echo message="Property exists" if:set="feature.enabled"/>

<!-- Runs when the property's value evaluates to true. -->
<echo message="Feature is enabled" if:true="${feature.enabled}"/>
```

In the `set` form, the value is a **property name**, so write `if:set="feature.enabled"`, not `if:set="${feature.enabled}"`. Conversely, `true` and `blank` check the expression's value, so they typically use `${...}` property expansion.

### `blank`: Checking Empty Values

`if:blank` and `unless:blank` check the attribute's value after Ant processes property expansion. Use `if:blank` when you want to handle the case of missing content; use `unless:blank` when you only want to create the element when content is present.

```xml
<project name="blank-condition"
         default="show"
         xmlns:if="ant:if"
         xmlns:unless="ant:unless">

    <property name="report.name" value=""/>
    <property name="output.directory" value="build/reports"/>

    <target name="show">
        <echo message="Report name not set yet"
              if:blank="${report.name}"/>

        <echo message="Report: ${report.name}"
              unless:blank="${report.name}"/>

        <mkdir dir="${output.directory}"
               unless:blank="${output.directory}"/>
    </target>
</project>
```

Because `report.name` is an empty string, the first task runs while the second task is skipped. `mkdir` is only included in the build when `output.directory` has a value. If the goal is to check whether a property has been declared, use `if:set` or `unless:set`; `blank` checks the value's content and does not replace an existence check.

## 3. Attaching Conditions to Tasks and Nested Elements

The condition applies to the exact element carrying the attribute. If you place a condition on a task, Ant skips the entire task when the condition is not met. If you place a condition on a child element, only that child element is skipped; the parent task and sibling elements are still processed normally.

The following example illustrates a Java command with optional arguments:

```xml
<project name="conditional-arguments"
         default="run"
         xmlns:if="ant:if"
         xmlns:unless="ant:unless">

    <property name="diagnostics.enabled" value="true"/>
    <property name="application.profile" value="development"/>

    <target name="run">
        <exec executable="java" failonerror="true">
            <!-- Only add diagnostics flag when enabled. -->
            <arg value="-Xlog:gc"
                 if:true="${diagnostics.enabled}"/>

            <!-- Only add profile when a value is present. -->
            <arg value="-Dapplication.profile=${application.profile}"
                 unless:blank="${application.profile}"/>
            <arg value="-jar"/>
            <arg value="build/libs/application.jar"/>
        </exec>
    </target>
</project>
```

`<exec>` is still executed. Ant only decides whether to include each `<arg>` in the argument list. This is useful when a task has many options but only a few depend on configuration.

You can also place a condition directly on a task:

```xml
<echo message="Generating test report"
      if:set="tests.available"/>
```

If `tests.available` has not been declared, the entire `<echo>` task is skipped. There is no need to create a separate target just to wrap a simple task.

## 4. Combined Example

The following example combines all three condition types in a single target. Notice that `debug` has the value `false` yet still satisfies `if:set`, while `release.enabled` only satisfies `if:true` when its value is `true`.

```xml
<project name="conditional-build"
         default="package"
         xmlns:if="ant:if"
         xmlns:unless="ant:unless">

    <property name="release.enabled" value="true"/>
    <property name="debug" value="false"/>
    <property name="artifact.label" value="application"/>
    <property name="optional.note" value=""/>

    <target name="package">
        <echo message="Starting packaging"/>

        <echo message="Creating release build"
              if:true="${release.enabled}"/>

        <echo message="Skipping release step"
              unless:true="${release.enabled}"/>

        <echo message="Debug configuration has been declared"
              if:set="debug"/>

        <echo message="Publish configuration not set yet"
              unless:set="publish.enabled"/>

        <echo message="No additional notes"
              if:blank="${optional.note}"/>

        <echo message="Note: ${optional.note}"
              unless:blank="${optional.note}"/>

        <echo message="Artifact: ${artifact.label}"
              unless:blank="${artifact.label}"/>
    </target>
</project>
```

When running the `package` target, Ant always prints the starting message. Because `release.enabled=true`, the release message is printed and the skip-release message is not printed. Because the `debug` property has been declared, the message about debug configuration is still printed even though its value is `false`. `publish.enabled` does not exist yet, so the `unless:set` condition is true. `optional.note` is empty, so only the no-notes message is printed. Finally, `artifact.label` has content, so the artifact name message is printed.

## 5. Distinguishing from `if` and `unless` on `<target>`

Ant has supported target-level conditions since earlier versions. That syntax still serves its own purpose:

```xml
<target name="publish" if="publish.enabled">
    <echo message="Publishing artifact"/>
</target>
```

`if="publish.enabled"` on `<target>` is a target condition, usually checking whether a property with that name has been declared. It is not the same as `if:true="${publish.enabled}"` on a task: the `true` form checks a boolean value, while the `set` form checks property existence.

In addition, a target condition does not prevent targets listed in `depends` from running. Ant executes dependencies first, and only then checks whether the current target satisfies `if` or `unless`. Namespace conditions on tasks let you directly control a task or nested element right where it appears.

You can choose the syntax according to the scope that needs control:

| Need | Appropriate Usage |
|---|---|
| Skip or run an entire target based on a property | `if` / `unless` on `<target>` |
| Skip a task based on a boolean value | `if:true` / `unless:true` |
| Skip a task based on property existence | `if:set` / `unless:set` |
| Include a child element only when content is present or absent | `if:blank` / `unless:blank` |

## 6. Common Mistakes and How to Avoid Them

1. **Forgetting to declare the namespaces.** Attributes `if:true` or `unless:set` require declared prefixes. Place `xmlns:if="ant:if"` and `xmlns:unless="ant:unless"` on `<project>` to use them throughout the file.
2. **Confusing `set` and `true`.** A property with the value `false` is still a declared property. Use `if:set` if you need to check existence; use `if:true` if you need to check an on/off value.
3. **Passing property expansion into `set`.** Write `if:set="feature.enabled"` because Ant expects a property name. For `if:true` or `if:blank`, use the expanded value, such as `if:true="${feature.enabled}"`.
4. **Putting the condition on the wrong scope.** A condition on a parent task can skip the entire task and all nested content inside. If you only want to omit one argument or child element, place the condition on that child element itself.
5. **Confusing task conditions with target conditions.** Non-namespaced `if`/`unless` on `<target>` has its own rules and scope. Do not replace `if:true` with `if` on a task or vice versa.
6. **Using too old an Ant version.** Conditional namespaces on tasks and nested elements are only available since Ant 1.9.1. If the build runs on an older Ant version, upgrade or use a conditional organization compatible with the active version.
7. **Using XML syntax in the Gradle DSL.** `xmlns:if`, `if:true`, and `unless:set` are XML build file syntax parsed by Apache Ant. When invoking Ant tasks from the Gradle Groovy DSL, conditions belong to Groovy/Gradle syntax and these XML namespace attributes cannot be copied verbatim into `ant.*` calls.

## 7. Workflow for Choosing a Condition

When writing a conditional task, determine exactly what needs to be checked first:

1. If you need to know whether a property exists, choose `if:set` or `unless:set` and pass the property name.
2. If you need to know whether a flag is on or off, choose `if:true` or `unless:true` and pass the property value via `${...}`.
3. If you need to know whether a value is empty, choose `if:blank` or `unless:blank` and pass the expression to check.
4. Place the condition on the task if you want to toggle the entire action; place it on a nested element if you only want to toggle one component of the action.
5. Verify the actual Ant version in the build environment to ensure 1.9.1 or newer is supported.

## References

- [Apache Ant Manual — If and Unless](https://ant.apache.org/manual/ifunless.html): namespace syntax and the three condition types `true`, `blank`, `set`.
- [Apache Ant Manual — XML Namespace Support](https://ant.apache.org/manual/Types/namespace.html): how Ant processes namespaces on elements and attributes.
- [Apache Ant Manual — Properties](https://ant.apache.org/manual/properties.html): semantics of target `if`/`unless` conditions and property expansion.
