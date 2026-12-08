# Macro Parameters with attribute and the `@{...}` Syntax

When multiple targets in a build file need to execute the same group of tasks but with different paths, module names, or processing modes, copying the entire XML block makes the build file verbose and hard to maintain. Apache Ant provides `<macrodef>` to define a reusable task. A macro receives parameters through `<attribute>` elements; inside the macro body, parameter values are referenced using the `@{parameter-name}` syntax.

Macros consolidate task sequences that share the same structure into a single definition. Each time the macro is invoked, you pass different values to produce the corresponding action. This mechanism is useful when building multiple modules, multiple source directories, multiple configuration sets, or multiple artifacts using the same workflow.

## 1. Declaring a macro with `<macrodef>`

A basic macro has a name, a list of attributes, and a `<sequential>` section containing the tasks to execute when the macro is called:

```xml
<macrodef name="say-hello">
    <attribute name="name"/>

    <sequential>
        <echo message="Hello, @{name}!"/>
    </sequential>
</macrodef>
```

`<macrodef>` registers a task named `say-hello`. The `name` attribute is a parameter of that task. When called:

```xml
<say-hello name="Ant developer"/>
```

Ant replaces `@{name}` in the macro body with `Ant developer`, then executes the resulting `<echo>` task. The output is:

```text
Hello, Ant developer!
```

A macro can contain multiple tasks. Tasks inside `<sequential>` are executed in order when the macro is invoked:

```xml
<macrodef name="prepare-directory">
    <attribute name="directory"/>

    <sequential>
        <echo message="Preparing @{directory}"/>
        <mkdir dir="@{directory}"/>
        <echo message="Directory is ready"/>
    </sequential>
</macrodef>

<target name="prepare">
    <prepare-directory directory="build/classes"/>
    <prepare-directory directory="build/test-classes"/>
</target>
```

Both invocations use the same procedure while creating two different directories. A macro does not run automatically when defined; it executes only when a task invocation such as `<prepare-directory .../>` appears inside a target or another macro.

## 2. Required attributes and attributes with default values

An `<attribute>` element declares a parameter that the macro receives from the caller. Without `default`, the parameter is required. With `default`, the caller may omit it and the macro uses the default value.

```xml
<macrodef name="compile-source">
    <attribute name="source"/>
    <attribute name="destination" default="build/classes"/>
    <attribute name="debug" default="false"/>

    <sequential>
        <mkdir dir="@{destination}"/>
        <javac srcdir="@{source}"
               destdir="@{destination}"
               debug="@{debug}"
               includeantruntime="false"/>
    </sequential>
</macrodef>
```

In this definition:

- `source` must be passed on every invocation.
- `destination` defaults to `build/classes`.
- `debug` defaults to `false`.

The macro can be invoked in two ways:

```xml
<target name="compile">
    <!-- Uses default destination and debug. -->
    <compile-source source="src/main/java"/>

    <!-- Overrides both default values. -->
    <compile-source source="src/generated/java"
                    destination="build/generated-classes"
                    debug="true"/>
</target>
```

If a macro is invoked without a required attribute, Ant reports an error when executing the macro invocation. Default values avoid repeating common parameters, while critical attributes without defaults force the caller to supply them explicitly.

`default` can be an empty string if you want an optional parameter that defaults to having no content:

```xml
<macrodef name="copy-optional-config">
    <attribute name="source"/>
    <attribute name="destination" default="build/config.properties"/>

    <sequential>
        <echo message="Copy source @{source}"/>
        <copy file="@{source}" tofile="@{destination}"/>
    </sequential>
</macrodef>
```

In this example, if `destination` is omitted, the file is copied to `build/config.properties`. Callers can supply another path when needed. Choose defaults so that inner tasks always receive a valid value.

## 3. Substituting parameters with the `@{...}` syntax

`@{attribute-name}` is MacroDef's dedicated attribute reference syntax. When Ant instantiates a macro execution, it replaces this placeholder with the passed value or the default value.

```xml
<macrodef name="package-module">
    <attribute name="module"/>
    <attribute name="version" default="1.0.0"/>

    <sequential>
        <echo message="Packaging module @{module}, version @{version}"/>
        <mkdir dir="build/packages/@{module}"/>
        <jar destfile="build/packages/@{module}/@{module}-@{version}.jar"
             basedir="build/classes/@{module}"/>
    </sequential>
</macrodef>

<target name="package">
    <package-module module="customer" version="2.1.0"/>
    <package-module module="invoice" version="3.0.0"/>
</target>
```

When the macro runs for `customer`, the placeholders are replaced with `customer` and `2.1.0`. The invocation for `invoice` creates another JAR with version `3.0.0`. The same definition can be reused multiple times without duplicating `<mkdir>` and `<jar>` tasks.

The name inside `@{...}` must match an attribute declared in the macro. If misspelled or referencing an undeclared attribute, the macro has no matching value to substitute and usually leaves an unintended string in the task configuration, causing errors in the generated task. Keep attribute names short, meaningful, and consistent.

### Do not confuse `@{...}` with `${...}`

Ant has two substitution mechanisms that frequently appear side by side:

| Syntax | Meaning | Value source |
|---|---|---|
| `${property}` | Ant property expansion | Property declared via `<property>`, command-line `-D`, or equivalent mechanism |
| `@{attribute}` | Macro parameter substitution | Attribute declared in `<macrodef>` and passed at macro invocation |

Example:

```xml
<property name="build.dir" location="build"/>

<macrodef name="compile-module">
    <attribute name="module"/>

    <sequential>
        <javac srcdir="src/@{module}"
               destdir="${build.dir}/classes/@{module}"
               includeantruntime="false"/>
    </sequential>
</macrodef>

<target name="compile">
    <compile-module module="customer"/>
</target>
```

`module` changes per macro invocation so it uses `@{module}`. `build.dir` is a shared build configuration so it uses `${build.dir}`. Both syntaxes can appear in the same XML attribute, such as `destdir` above.

You cannot replace `${build.dir}` with `@{build.dir}` unless the macro declares an attribute named `build.dir`. Conversely, declaring an Ant property `module` does not automatically create a macro attribute `@{module}`.

## 4. Reusing macros with multiple parameters

Macros often accept multiple attributes to describe different parts of the same workflow. The following example packages a module given its name, class directory, output directory, and main class:

```xml
<property name="dist.dir" location="build/distribution"/>

<macrodef name="build-executable-jar">
    <attribute name="name"/>
    <attribute name="classes"/>
    <attribute name="main-class"/>
    <attribute name="version" default="1.0.0"/>

    <sequential>
        <mkdir dir="${dist.dir}"/>
        <jar destfile="${dist.dir}/@{name}-@{version}.jar"
             basedir="@{classes}">
            <manifest>
                <attribute name="Main-Class" value="@{main-class}"/>
                <attribute name="Implementation-Title" value="@{name}"/>
                <attribute name="Implementation-Version" value="@{version}"/>
            </manifest>
        </jar>
    </sequential>
</macrodef>

<target name="package-all">
    <build-executable-jar name="customer-service"
                          classes="build/classes/customer"
                          main-class="com.example.customer.Main"
                          version="2.1.0"/>

    <build-executable-jar name="invoice-service"
                          classes="build/classes/invoice"
                          main-class="com.example.invoice.Main"
                          version="3.0.0"/>
</target>
```

The attributes describe varying data; the tasks inside the macro describe the shared workflow. When you need to change how JARs are built, you only update the `build-executable-jar` definition instead of every call site.

If the parameter list grows too large, consider moving shared settings into Ant properties or using nested elements so callers can pass more complex structures. Macros with too many attributes become hard to read and error-prone to invoke.

## 5. Controlling property expansion with `doubleexpanding`

MacroDef attributes support a `doubleexpanding` attribute (since Ant 1.8.3) to control property expansion inside attribute values. The default is `true`: an attribute value can be expanded when the macro is invoked and again when the macro body executes. Set `doubleexpanding="false"` to disable the second expansion pass.

This matters when a macro value contains a `${...}` expression that must be preserved for a later processing stage, or when a macro is nested inside another macro. Without controlling it, a property expression may be substituted earlier than intended.

Example declaring an attribute without a second expansion pass:

```xml
<macrodef name="write-template-reference">
    <attribute name="expression" doubleexpanding="false"/>

    <sequential>
        <echo message="Template expression: @{expression}"/>
    </sequential>
</macrodef>
```

`doubleexpanding` does not change the role of `@{expression}`: the placeholder is still replaced by the attribute value. It only controls how many times Ant expands `${...}` property expressions embedded inside that value. Keep the default when normal expansion behavior is expected; only set `false` when you specifically need to preserve an expression for later processing.

When working with nested macros or strings containing literal `${...}`, create a small test case and inspect the actual output. This helps verify whether an expression is substituted at macro invocation time or during subsequent execution.

## 6. Attributes and nested elements

Attributes suit single values such as module names, versions, paths, or boolean flags. When a macro needs to accept an XML structure such as a classpath or file list, declare a nested element with `<element>` instead of trying to pack the whole structure into a string attribute.

Example:

```xml
<macrodef name="compile-with-extra-classpath">
    <attribute name="source"/>
    <attribute name="destination" default="build/classes"/>
    <element name="extra-classpath" optional="true"/>

    <sequential>
        <mkdir dir="@{destination}"/>
        <javac srcdir="@{source}"
               destdir="@{destination}"
               includeantruntime="false">
            <classpath>
                <pathelement location="lib/common.jar"/>
                <extra-classpath/>
            </classpath>
        </javac>
    </sequential>
</macrodef>

<target name="compile">
    <compile-with-extra-classpath source="src/main/java">
        <extra-classpath>
            <pathelement location="lib/database-driver.jar"/>
            <pathelement location="lib/logging-api.jar"/>
        </extra-classpath>
    </compile-with-extra-classpath>
</target>
```

The macro receives `source` and `destination` via attributes, while `extra-classpath` is a nested element that can contain multiple `pathelement` tags. `optional="true"` allows omitting that nested element; if `optional` is omitted, the element is required by default.

You can set `implicit="true"` on an element so direct child elements of the macro call are placed at that element's position without a wrapper tag of the same name. This is convenient, though it makes invocation structure less explicit; use it only when the macro has one clear nested content area.

## 7. Scope and organization of macros

MacroDef is a way to create custom tasks at the build-file level. It does not create targets, does not add target dependencies, and does not decide on its own when to run. A macro invocation runs wherever it appears inside a target or executed build logic.

Place shared macros near the top of the build file or in an imported build file so readers see the definitions before their call sites. Macro names should describe actions, such as `compile-module`, `copy-config`, or `build-executable-jar`; attribute names should describe the data callers must supply.

When a macro becomes complex, split the workflow into smaller macros or targets with clear dependencies. Macros are ideal for reusing a group of tasks with a uniform structure; targets are better suited for describing named build stages that can be invoked independently and participate in `depends` relationships.

## 8. Common errors and solutions

1. **Using `${name}` instead of `@{name}` inside a macro.** `${name}` looks up an Ant property; it does not reference a macro attribute. Use `@{name}` for parameters declared with `<attribute>`.
2. **Invoking a macro without a required attribute.** Supply the value at the call site or declare a `default` if a sensible default exists.
3. **Mismatched placeholder names.** Ensure `@{sourceDir}` matches `<attribute name="sourceDir"/>` accurately.
4. **Setting an unsuitable default.** An empty default value may cause child tasks to receive an invalid path. Only set a default when the macro can safely handle that value.
5. **Duplicating XML instead of parameterizing.** If only module names or paths differ, turn those differences into attributes to share the workflow.
6. **Macros with too many attributes.** When parameters become unwieldy, move shared configuration into properties or use nested elements for structured data.
7. **Properties expanding at the wrong time.** Check `doubleexpanding`; set `false` if you need to skip the second expansion pass and preserve expressions for a later stage.
8. **Confusing macros with targets.** A macro is a custom task invoked where it appears; a target is a named execution unit that can declare `depends`, `if`, and `unless`.
9. **Passing nested elements without declaring `<element>`.** If a macro needs to accept nested XML, declare the element in the definition and place the corresponding placeholder element in the macro body.
10. **Using a macro to hide an overly large workflow.** Keep macros focused on an operation with a stable structure so invocations remain easy to read.

## 9. Process for designing parameterized macros

When converting a repeated XML block into a macro, you can follow these steps:

1. Identify tasks with identical structure and determine which parts actually vary across uses.
2. Turn each varying single value into an `<attribute>` with a clear name.
3. Decide whether each attribute should be required or have a `default` based on task requirements.
4. Replace varying values inside `<sequential>` with `@{attribute-name}`.
5. Keep shared configuration as Ant properties `${property}`.
6. If you need to accept lists or XML structures, declare `<element>` and use nested element placeholders.
7. Invoke the macro from targets with concrete values; verify that each invocation produces the expected paths and artifacts.
8. Only adjust `doubleexpanding` when there is a clear requirement regarding property expansion timing.

## References

- [Apache Ant Manual — MacroDef Task](https://ant.apache.org/manual/Tasks/macrodef.html): macro definitions, attributes, default values, nested elements, and `@{...}` syntax.
- [Apache Ant Manual — Property Task](https://ant.apache.org/manual/Tasks/property.html): declaring and expanding Ant properties with `${...}` syntax.
- [Apache Ant Manual — Javac Task](https://ant.apache.org/manual/Tasks/javac.html): example task reused inside macros for compiling Java code.