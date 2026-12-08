# Designing Macros with Clear Inputs and Local Properties

Apache Ant lets you encapsulate a frequently used sequence of tasks into a macro using **macrodef**. Macros help avoid repeating the same XML blocks across build files when multiple modules need to execute a similar workflow, such as creating directories, copying resources, compiling, or running checks.

A reusable macro needs a clear interface: which values the caller must pass, which values have defaults, which child tasks the caller may insert, and which temporary data should exist only for a single invocation. Two mechanisms support this directly:

- **attribute** and **element** of `macrodef` define the macro's inputs.
- **local** declares properties scoped to a target or `sequential` block, allowing every macro invocation to reuse the same temporary property names without polluting the project-wide property space.

## 1. What is a macro and when should it be used?

A macro is a task defined by the build-file author using the **macrodef** task. `macrodef` uses a **sequential** element as a template; when the macro is invoked, Ant substitutes parameters into the template and executes the task sequence.

Simple example:

~~~xml
<macrodef name="say-hello">
    <attribute name="name"/>
    <sequential>
        <echo message="Hello, @{name}!"/>
    </sequential>
</macrodef>
~~~

Once defined, the macro can be invoked like an Ant task:

~~~xml
<say-hello name="Inventory"/>
<say-hello name="Billing"/>
~~~

The `echo` implementation is written once; each invocation supplies its own value for the `name` attribute.

Macros fit when multiple places need to run the same task sequence with a few varying inputs. For example:

- Copying resources across modules using identical rules.
- Creating parent directories for output files.
- Preparing classpaths and running a check suite.
- Building archives with identical structure but different names, directories, or versions.
- Logging and creating markers via the same workflow.

If you need a build step that can be invoked independently by target name, has its own dependency graph, or can be selected as a default target, use a **target**. Macros focus on reusing a task sequence as a single unit of operation.

## 2. Distinguishing macro attributes from Ant properties

Inside macros, two syntaxes are easily confused:

- **@{name}** is a macro attribute parameter. Its value is substituted when the macro is called.
- **${name}** is an Ant property. Its value is looked up according to property rules and scope when the task runs.

Example:

~~~xml
<property name="build.dir" location="build"/>

<macrodef name="show-output">
    <attribute name="module"/>
    <sequential>
        <echo message="Module: @{module}"/>
        <echo message="Build directory: ${build.dir}"/>
    </sequential>
</macrodef>

<show-output module="catalog"/>
~~~

Here:

- **@{module}** takes its value from the macro invocation—in this example, `catalog`.
- **${build.dir}** reads the project-wide property declared earlier.

A handy mnemonic: **@** represents the input of the macro call; **$** represents a property in the project or local scope.

Macro attribute and element names are case-insensitive. Still, stick to lowercase consistently so the build file remains easy to read.

## 3. Declaring required attributes and default values

Every **attribute** element in `macrodef` has a name. If `default` is not declared, callers must pass that attribute. If `default` is declared, callers may omit it and the macro uses the default value.

~~~xml
<macrodef name="make-dir">
    <attribute name="dir"/>
    <attribute name="mode" default="normal"/>
    <sequential>
        <echo message="Create @{dir} with mode @{mode}"/>
        <mkdir dir="@{dir}"/>
    </sequential>
</macrodef>
~~~

Two ways to invoke:

~~~xml
<make-dir dir="build/classes"/>
<make-dir dir="build/generated" mode="generated"/>
~~~

In the first invocation, **mode** receives `normal`. In the second invocation, the caller passes `generated` to override the default.

An attribute without `default` is required. If a required attribute is missing, Ant raises an error when configuring or executing the macro instance.

### Adding descriptions for each attribute

You can add **description** to document the meaning of an input:

~~~xml
<macrodef name="package-module">
    <attribute name="module"
               description="Name of module to package"/>
    <attribute name="version"
               default="1.0.0"
               description="Artifact version"/>
    <sequential>
        <echo message="Package @{module}, version @{version}"/>
    </sequential>
</macrodef>
~~~

Descriptions do not alter macro execution; they serve as documentation for build file readers and tooling.

### Using a previous attribute in a default

An attribute's default value can reference a previously declared attribute:

~~~xml
<macrodef name="module-path">
    <attribute name="module"/>
    <attribute name="src"
               default="modules/@{module}/src"/>
    <sequential>
        <echo message="Source directory: @{src}"/>
    </sequential>
</macrodef>
~~~

When invoked:

~~~xml
<module-path module="catalog"/>
~~~

the macro uses the default path **modules/catalog/src**. Callers can still pass **src** if a module has a custom layout.

Declare referenced attributes before attributes that use them in defaults so the interface stays easy to follow.

## 4. Accepting child tasks with element

Attributes suit single values such as names, paths, versions, or toggle flags. When callers need to pass a group of tasks or a structured resource collection, declare an **element**.

Example:

~~~xml
<macrodef name="run-checks">
    <attribute name="module"/>
    <element name="checks"/>
    <sequential>
        <echo message="Checking module @{module}"/>
        <checks/>
        <echo message="Checks completed for @{module}"/>
    </sequential>
</macrodef>
~~~

The macro call supplies the `checks` element:

~~~xml
<run-checks module="catalog">
    <checks>
        <echo message="Run catalog validation"/>
        <condition property="catalog.buildfile.available">
            <available file="modules/catalog/build.xml"/>
        </condition>
    </checks>
</run-checks>
~~~

The contents inside **checks** are placed at **<checks/>** in the macro template. That way, the macro controls overall sequencing while callers supply specific tasks.

Elements are required by default. If a macro needs to accept an optional task block, declare **optional="true"**:

~~~xml
<macrodef name="prepare-module">
    <attribute name="module"/>
    <element name="before" optional="true"/>
    <sequential>
        <echo message="Preparing @{module}"/>
        <before/>
        <mkdir dir="build/@{module}"/>
    </sequential>
</macrodef>
~~~

It can be called with or without `before`:

~~~xml
<prepare-module module="catalog">
    <before>
        <echo message="Run custom preparation"/>
    </before>
</prepare-module>

<prepare-module module="billing"/>
~~~

In the second call, `before` is omitted and no optional tasks execute at that position in the template.

Without `optional`, callers must provide the defined element. This is how `macrodef` makes required parts of the input contract explicit.

## 5. Implicit elements for accepting child tasks directly

If a macro has only one area for child tasks, you can declare the element with **implicit="true"**. Callers then do not need to wrap tasks inside a separately named element tag.

~~~xml
<macrodef name="with-build-log">
    <attribute name="label"/>
    <element name="tasks" implicit="true"/>
    <sequential>
        <echo message="Start @{label}"/>
        <tasks/>
        <echo message="Finish @{label}"/>
    </sequential>
</macrodef>
~~~

Invocation:

~~~xml
<with-build-log label="compile">
    <mkdir dir="build/classes"/>
    <echo message="Compile Java sources"/>
</with-build-log>
~~~

Tasks nested directly inside **with-build-log** are inserted at the **<tasks/>** position in the macro.

A macro may have only one implicit element. Therefore, use this only when there is a single clear child-task region. If the macro has multiple regions such as `before`, `checks`, and `after`, declare explicit elements so callers place tasks in the exact right spots.

## 6. Accepting text directly with text

`macrodef` can receive direct text content through a **text** element. If a macro does not declare `text`, nested text directly inside the macro call is invalid.

~~~xml
<macrodef name="log-message">
    <text name="message" trim="true"
          description="Message to log"/>
    <sequential>
        <echo message="BUILD: @{message}"/>
    </sequential>
</macrodef>
~~~

Invocation:

~~~xml
<log-message>Preparing release</log-message>
~~~

Ant places the nested text into the macro's **message** parameter. **trim="true"** strips leading and trailing whitespace. If whitespace must be preserved, omit `trim` or set it to `false`.

Text can also be optional:

~~~xml
<text name="message" optional="true" trim="true"/>
~~~

Do not use `text` for complex task structures. If callers need to pass multiple tasks or resource collections, `element` is clearer and easier to maintain.

## 7. Controlling property expansion in attributes

When a macro receives an attribute, Ant evaluates property references inside the attribute value. By default, `macrodef` can expand properties twice to support cases where a macro value contains a property reference formed after attribute substitution.

Since Ant 1.8.3, you can set **doubleexpanding="false"** to expand only once:

~~~xml
<macrodef name="show-literal">
    <attribute name="message" doubleexpanding="false"/>
    <sequential>
        <echo message="@{message}"/>
    </sequential>
</macrodef>
~~~

Example passing a property reference as literal text to preserve:

~~~xml
<show-literal message="$${basedir}"/>
~~~

With `doubleexpanding` turned off, the macro preserves **${basedir}** as a literal string instead of expanding it on a second pass. Choose escaping appropriate to every layer the value passes through; if the macro should receive the resolved property value, use standard property syntax.

### Escaping the @ symbol in the macro body

Inside the macro template, **@{name}** is attribute substitution syntax. If you need to emit literal **@{name}** without macro substitution, use **@@{name}**:

~~~xml
<macrodef name="show-syntax">
    <sequential>
        <echo message="Macro syntax is @@{attribute-name}"/>
    </sequential>
</macrodef>
~~~

This escaping is useful when a macro generates documentation or writes another file containing macro syntax.

## 8. Why do global properties break when a macro is called multiple times?

Standard Ant properties follow write-once semantics. Once a property has a value, subsequent property tasks with the same name do not replace that value.

Consider the following macro:

~~~xml
<macrodef name="make-parent">
    <attribute name="file"/>
    <sequential>
        <dirname property="parent" file="@{file}"/>
        <mkdir dir="${parent}"/>
    </sequential>
</macrodef>
~~~

Invoked twice:

~~~xml
<make-parent file="build/catalog/catalog.jar"/>
<make-parent file="build/billing/billing.jar"/>
~~~

On the first call, the **parent** property is set to **build/catalog**. The second call tries to set the same property to **build/billing**, but the property already exists so the first value remains. The macro ends up reusing the wrong directory **build/catalog**.

This is a common pitfall when macros use fixed-name temporary properties. It may stay hidden when a macro is called only once, but surfaces as soon as the macro is reused across multiple modules or paths.

An older workaround was constructing unique property names by appending input attributes:

~~~xml
<dirname property="parent.@{file}" file="@{file}"/>
<mkdir dir="${parent.@{file}}"/>
~~~

That avoids collisions but clutters the global project property namespace with many hard-to-manage names. The **local** mechanism solves this problem directly.

## 9. Declaring local properties with local

The **local** task declares a property scoped to the current block. A local property can shadow a property of the same name in an outer scope without modifying that outer property's value.

Syntax:

~~~xml
<local name="parent"/>
~~~

`local` must be declared **before** the task that sets the property:

~~~xml
<macrodef name="make-parent">
    <attribute name="file"/>
    <sequential>
        <local name="parent"/>
        <dirname property="parent" file="@{file}"/>
        <mkdir dir="${parent}"/>
    </sequential>
</macrodef>
~~~

Now each macro invocation gets its own local scope for the **parent** property:

~~~xml
<make-parent file="build/catalog/catalog.jar"/>
<make-parent file="build/billing/billing.jar"/>
~~~

On the first call, the local property **parent** is **build/catalog**. When the macro invocation finishes, the local scope ends. The next call creates a fresh local property **parent** with value **build/billing**.

No global **parent** property is created or modified. Every call can reuse the same temporary name without collision.

### Local does not make properties mutable

`local` changes only the **lifetime scope**, not the rule that a property can only be set once within its scope.

For example, within a single macro invocation, if the local property **parent** has already been set, a subsequent property task cannot normally overwrite it. If you need another value, use a different local property name or redesign the computation sequence.

## 10. Local scopes in Ant

Ant supports local properties in block scopes such as:

- **target**: the property exists within the target where it is declared.
- **sequential**: the property exists within the `sequential` block.
- **macrodef body**: a macro's `sequential` body provides a scope so each invocation gets isolated temporary properties.
- **parallel/sequential task containers**: these blocks can also establish local property scopes per execution structure.

A local property can shadow a same-named property in a higher scope. Upon exiting the block, the local property is no longer visible from other targets or blocks.

Example of `local` inside a target:

~~~xml
<target name="prepare-report">
    <local name="report.dir"/>
    <property name="report.dir" location="build/reports"/>
    <mkdir dir="${report.dir}"/>
    <echo message="Report directory: ${report.dir}"/>
</target>
~~~

The **report.dir** property is used only within this target. Another target can declare a local property of the same name with a different value without affecting the target above.

Note: if `local` is declared at the project level, it belongs to the anonymous target used for top-level operations; it does not become a shared property across targets. Therefore, declare `local` inside the exact target or block that uses it.

## 11. Combining macro attributes and local properties in a practical macro

The following example defines a macro to copy a module's resources. The caller provides source directory, destination directory, and pattern. The macro counts selected resources using a local property and logs the count.

~~~xml
<macrodef name="copy-module-resources">
    <attribute name="from"
               description="Source resource directory"/>
    <attribute name="to"
               description="Output directory"/>
    <attribute name="pattern"
               default="**/*"
               description="Resource selection pattern"/>
    <attribute name="overwrite"
               default="false"
               description="Whether to overwrite destination files"/>

    <sequential>
        <!-- Property exists only for this macro invocation -->
        <local name="resource.count"/>

        <mkdir dir="@{to}"/>

        <copy todir="@{to}" overwrite="@{overwrite}">
            <fileset dir="@{from}">
                <include name="@{pattern}"/>
            </fileset>
        </copy>

        <resourcecount property="resource.count">
            <fileset dir="@{from}">
                <include name="@{pattern}"/>
            </fileset>
        </resourcecount>

        <echo message="Selected @{pattern} from @{from}: ${resource.count} resource(s)"/>
    </sequential>
</macrodef>
~~~

Invoking the macro for two modules:

~~~xml
<copy-module-resources
    from="modules/catalog/src/main/resources"
    to="build/catalog/resources"
    pattern="**/*"/>

<copy-module-resources
    from="modules/billing/src/main/resources"
    to="build/billing/resources"
    pattern="**/*.properties"
    overwrite="true"/>
~~~

Each invocation shares the same interface with different data:

- **from** and **to** are required inputs.
- **pattern** defaults to selecting all resources if omitted.
- **overwrite** defaults to `false`.
- **resource.count** is declared local, so the count for `catalog` does not affect the `billing` call.

The macro centralizes copy rules in one place. If filters or logging format need changing later, only the macro needs updating instead of every module.

## 12. Combining nested elements so callers can customize a step

A macro can preserve a standard workflow while letting callers inject custom tasks via an element:

~~~xml
<macrodef name="build-module">
    <attribute name="name"/>
    <attribute name="src"/>
    <attribute name="dest"/>
    <element name="before-compile" optional="true"
             description="Tasks to run before compilation"/>

    <sequential>
        <local name="module.classes"/>
        <property name="module.classes" location="@{dest}"/>

        <echo message="Building module @{name}"/>
        <before-compile/>

        <mkdir dir="${module.classes}"/>
        <javac srcdir="@{src}"
               destdir="${module.classes}"
               includeantruntime="false"/>
    </sequential>
</macrodef>
~~~

One module can add a custom step:

~~~xml
<build-module name="catalog"
              src="modules/catalog/src"
              dest="build/catalog/classes">
    <before-compile>
        <echo message="Generate catalog sources"/>
        <!-- Catalog-specific source generation tasks -->
    </before-compile>
</build-module>
~~~

Another module needs no custom step:

~~~xml
<build-module name="billing"
              src="modules/billing/src"
              dest="build/billing/classes"/>
~~~

The macro controls the standard sequence; the optional element permits extension at the exact right point. The local property **module.classes** prevents one invocation from leaking the previous module's path into the next invocation.

## 13. Designing user-friendly macro interfaces

A well-designed macro makes its inputs and usage contract clear.

### Name attributes by role

Prefer names that express purpose, such as:

- **src** or **from** for inputs.
- **dest** or **to** for outputs.
- **module** for module names.
- **version** for versions.
- **pattern** for resource selection patterns.
- **overwrite** for overwrite policies.

Avoid overly generic names like **x**, **value1**, or **param** when a macro has multiple inputs.

### Set defaults only when values are genuinely common

Defaults shorten invocations, yet a poor default can silently produce unintended build outputs. Default values should be safe and sensible across most calls.

For instance, **overwrite="false"** can be a conservative default; **pattern="\*\*/\*"** is only appropriate if the macro genuinely intends to copy all resources.

### Use attributes for values, elements for structure

If an input is a path, name, or flag, use an attribute. If an input is a set of tasks or nested resource collections, use an element. Do not turn a large XML block into an unreadable text attribute.

### Do not parameterize every detail

A macro with too many attributes and optional elements becomes a confusing API. If two groups of calls follow substantially different workflows, consider splitting into two smaller macros with clearer interfaces.

### Keep temporary logic in local scope

Properties used only for computing paths, storing counts, or building temporary names should be declared with `local`. Shared configuration properties such as `build.dir`, `version`, or compiler options can remain project-level properties if targets need to access them.

## 14. Common errors

| Symptom | Common cause | Resolution |
|---|---|---|
| Macro call fails due to missing parameter | Attribute without `default` is required | Pass the attribute or set a sensible default |
| Macro does not accept nested tasks | Corresponding element is not declared or element name is wrong | Declare the element and use the matching tag at the call site |
| Macro errors due to missing element | Elements are required by default | Set `optional="true"` if the element is truly optional |
| Direct nested tasks are rejected | Macro has no implicit element or `text` declared | Declare an implicit element or appropriate `text` element |
| Second invocation uses the path from the first | Temporary property is global and already set | Declare `local` before the task that sets the property |
| Local property still sees old value | `local` was declared after the property was already set in the same scope, or value came from another scope | Place `local` before the property-defining task and verify shadowing |
| Local property is unavailable in another target | Property went out of scope when target/block ended | Pass values via proper inputs or use project-level properties if sharing is truly needed |
| Macro value containing `${...}` expands unexpectedly | Attribute uses default `doubleexpanding` | Consider `doubleexpanding="false"` and proper escaping |
| `@{...}` in text gets substituted | Macro interprets it as attribute substitution | Use `@@{...}` to write it literally |
| Macro is too hard to understand | Too many parameters or responsibilities in one macro | Split the macro by task and keep interfaces small |

## 15. Complete example: multi-module packaging macro

The following example defines a macro that packages a module's classes. Each call has its own module name, class directory, and destination directory. Temporary properties **module.jar** and **module.name** are confined to the macro's scope.

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="multi-module" default="package-all" basedir=".">

    <property name="build.dir" location="build"/>
    <property name="dist.dir" location="dist"/>
    <property name="version" value="1.0.0"/>

    <macrodef name="package-module">
        <attribute name="name"
                   description="Module name"/>
        <attribute name="classes"
                   description="Input classes directory"/>
        <attribute name="dest"
                   default="${dist.dir}"
                   description="Output JAR directory"/>

        <element name="extra-resources" optional="true"
                 description="Extra resources for JAR"/>

        <sequential>
            <local name="module.jar"/>
            <local name="module.name"/>

            <property name="module.name" value="@{name}"/>
            <property name="module.jar"
                      location="@{dest}/@{name}-${version}.jar"/>

            <mkdir dir="@{dest}"/>

            <jar destfile="${module.jar}"
                 duplicate="fail"
                 whenmanifestonly="fail">

                <fileset dir="@{classes}">
                    <include name="**/*.class"/>
                    <exclude name="**/*Test.class"/>
                </fileset>

                <extra-resources/>

                <manifest>
                    <attribute name="Implementation-Title"
                               value="${module.name}"/>
                    <attribute name="Implementation-Version"
                               value="${version}"/>
                </manifest>
            </jar>

            <echo message="Created ${module.jar}"/>
        </sequential>
    </macrodef>

    <target name="package-all"
            description="Package all modules">

        <package-module name="catalog"
                        classes="${build.dir}/catalog/classes">
            <extra-resources>
                <fileset dir="modules/catalog/src/main/resources">
                    <include name="**/*"/>
                </fileset>
            </extra-resources>
        </package-module>

        <package-module name="billing"
                        classes="${build.dir}/billing/classes">
            <extra-resources>
                <fileset dir="modules/billing/src/main/resources">
                    <include name="**/*"/>
                </fileset>
            </extra-resources>
        </package-module>

    </target>

</project>
~~~

In this example:

1. **package-module** defines an interface consisting of `name`, `classes`, `dest`, and `extra-resources`.
2. **dest** defaults to `dist.dir`, so callers do not need to pass it when using the shared distribution directory.
3. **extra-resources** is an optional element letting each module add custom resources.
4. **module.jar** and **module.name** are local properties, so each invocation has independent values.
5. **version** is a project-level property because all modules share it.
6. **duplicate="fail"** makes the build catch entry conflicts.
7. **whenmanifestonly="fail"** prevents creating a JAR with no application content.

When running **ant package-all**, the macro is invoked twice. Both the `catalog` and `billing` runs can use the same local property names without mixing up JAR paths.

## 16. Ant version notes

Several macro and `local` capabilities were added across Ant versions:

| Feature | Ant version |
|---|---|
| `macrodef` | 1.6 |
| Attribute/element descriptions and `text` in `macrodef` | 1.6.1 |
| Implicit elements | 1.6.2 |
| `macrodef` backtrace control | 1.7 |
| `local` task | 1.8.0 |
| `doubleexpanding` attribute | 1.8.3 |

If builds must run on an older Ant version, verify feature support before using these attributes. In particular, **local** did not exist in Ant prior to 1.8.0; older builds must use unique property naming or upgrade Ant to gain local scoping.

## 17. Usage principles

- Use `macrodef` to encapsulate task sequences sharing the same workflow but varying inputs.
- Declare required attributes for data the macro cannot infer; use defaults for common, safe values.
- Use `element` when callers need to inject tasks or resource collections; use `implicit` only when the macro has a single child-task region.
- Use `text` when the macro genuinely needs to receive direct text.
- Distinguish **@{attribute}** from **${property}** to avoid confusing macro inputs with Ant properties.
- Declare **local** before tasks that set temporary properties.
- Use `local` for intermediate paths, counts, and temporary names within each invocation.
- Keep project-level properties for configuration genuinely shared across multiple targets.
- Use `doubleexpanding="false"` when an attribute must preserve unexpanded property references.
- Use `@@` to escape literal attribute syntax inside the macro body.
- Design macros with small interfaces, clear names, and a single primary responsibility.

`macrodef` creates a reusable interface for task sequences; attributes and elements specify what data callers can pass in. Local properties keep temporary data confined to the proper target or macro call, preventing bugs caused by write-once global properties. When both mechanisms are used together, build files can share workflows across modules while keeping inputs, intermediate state, and outputs isolated per invocation.

## References

- [Apache Ant — MacroDef Task](https://ant.apache.org/manual/Tasks/macrodef.html)
- [Apache Ant — Local Task](https://ant.apache.org/manual/Tasks/local.html)
- [Apache Ant — Properties and PropertyHelpers](https://ant.apache.org/manual/properties.html)
- [Apache Ant — Frequently Asked Questions](https://ant.apache.org/faq.html)
