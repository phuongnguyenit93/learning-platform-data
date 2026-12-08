# Default Parameters, doubleexpanding, and Escaping in Macros

In Apache Ant, `<macrodef>` lets you define a new task from a template sequence of tasks inside `<sequential>`. Macros are useful when multiple targets need to repeat the same group of operations, such as creating directories, copying resources, invoking a compiler, or running a tool. Instead of copying the entire task sequence in multiple places, you define the macro once and invoke it with different parameters.

A macro receives parameters through `<attribute>` elements. Inside the macro body, parameter values are inserted using `@{parameter-name}` syntax. An attribute can have a default value via the `default` attribute; property expansion inside passed values can be controlled with `doubleexpanding`; and a literal `@{...}` string can be written using the `@@` escape mechanism.

These three mechanisms solve three distinct scenarios:

- `default`: allows callers to omit a parameter and use a predefined value.
- `doubleexpanding`: controls whether property references in an attribute value are expanded once or twice.
- `@@`: prevents Ant from treating a `@{...}` sequence as a macro placeholder to be substituted.

## 1. Basic structure of `<macrodef>`

A macro consists of the new task name, input attributes, and a `<sequential>` body:

~~~xml
<macrodef name="prepare-output">
    <attribute name="directory"/>
    <sequential>
        <mkdir dir="@{directory}"/>
        <echo message="Prepared directory: @{directory}"/>
    </sequential>
</macrodef>
~~~

Once defined, the macro can be invoked like an Ant task:

~~~xml
<target name="prepare">
    <prepare-output directory="build/classes"/>
    <prepare-output directory="build/reports"/>
</target>
~~~

Each invocation of `prepare-output` executes the task sequence in `<sequential>` with the corresponding attribute value. The first invocation creates `build/classes`; the second creates `build/reports`.

Key points to remember:

- `<macrodef>` defines a new task; it does not execute its body when declared.
- `<attribute>` declares a parameter accepted by the macro.
- `@{directory}` is the insertion point for the attribute value in the template tasks.
- If an attribute has no `default`, callers must supply a value.
- `<sequential>` determines the order in which tasks execute on each macro invocation.

Attribute names are case-insensitive when referenced. Still, maintain a consistent naming convention—usually lowercase and descriptive—to keep build files readable.

## 2. Required attributes and default values

If an attribute is declared without `default`, it is required:

~~~xml
<macrodef name="compile-module">
    <attribute name="source"/>
    <attribute name="destination"/>
    <sequential>
        <mkdir dir="@{destination}"/>
        <javac srcdir="@{source}"
               destdir="@{destination}"
               includeantruntime="false"/>
    </sequential>
</macrodef>
~~~

Callers must pass both attributes:

~~~xml
<compile-module source="src/main/java"
                destination="build/classes"/>
~~~

If `source` or `destination` is missing, Ant reports an error when executing the macro because a required attribute was not provided.

To allow callers to omit an attribute, declare `default`:

~~~xml
<macrodef name="prepare-output">
    <attribute name="directory" default="build/output"/>
    <sequential>
        <mkdir dir="@{directory}"/>
        <echo message="Output directory: @{directory}"/>
    </sequential>
</macrodef>
~~~

It can be invoked without passing `directory`:

~~~xml
<prepare-output/>
~~~

In that case the macro uses `build/output`. If a custom value is passed, the caller-supplied value overrides the default:

~~~xml
<prepare-output directory="build/reports"/>
~~~

The value `build/reports` is used for this invocation. A default value is only a fallback, not a fixed value enforced on all invocations.

### 2.1. Using properties in default values

Defaults can contain Ant properties. For example:

~~~xml
<property name="build.dir" location="build"/>

<macrodef name="make-classes-dir">
    <attribute name="directory" default="${build.dir}/classes"/>
    <sequential>
        <mkdir dir="@{directory}"/>
        <echo message="Classes directory: @{directory}"/>
    </sequential>
</macrodef>

<target name="prepare">
    <make-classes-dir/>
</target>
~~~

The macro uses `${build.dir}/classes` as its default value. When `build.dir` is `build`, the directory created is `build/classes`.

A different path can be passed when needed:

~~~xml
<make-classes-dir directory="build/classes-debug"/>
~~~

When a project has multiple macros sharing a root directory, properties let you change the configuration in one place. Defaults still allow callers to customize a specific invocation.

### 2.2. Default values can reference previously declared attributes

Ant allows using a previously declared attribute to construct the default for a subsequent attribute:

~~~xml
<macrodef name="package-module">
    <attribute name="module"/>
    <attribute name="destination" default="dist/@{module}.jar"/>
    <sequential>
        <echo message="Module: @{module}"/>
        <echo message="Destination: @{destination}"/>
    </sequential>
</macrodef>

<target name="package">
    <package-module module="core"/>
    <package-module module="web" destination="dist/web-app.jar"/>
</target>
~~~

On the first call, `module` is `core`, so the default for `destination` becomes `dist/core.jar`. The second call passes `destination` explicitly and uses `dist/web-app.jar`.

**Declaration order matters.** The attribute used to construct a default must be declared before the attribute referencing it:

~~~xml
<macrodef name="example">
    <attribute name="first"/>
    <attribute name="second" default="@{first}"/>
    <sequential>
        <echo message="first=@{first}; second=@{second}"/>
    </sequential>
</macrodef>
~~~

When calling `<example first="value"/>`, both `first` and `second` have the value `value`. If the declaration order is reversed, `first` has not yet been set when Ant processes the default of `second`, so Ant cannot use its value in this way.

### 2.3. Empty defaults and optional attributes

You can set `default` to an empty string if the macro needs to allow omitting an attribute while still giving the placeholder a value:

~~~xml
<macrodef name="run-check">
    <attribute name="config" default=""/>
    <sequential>
        <echo message="Config argument: @{config}"/>
    </sequential>
</macrodef>
~~~

When calling `<run-check/>`, `@{config}` is replaced with an empty string. This differs from a missing required attribute: with an empty default, callers are permitted to omit the parameter.

Consider whether the inner task accepts an empty string. If the task expects a valid path, an empty default may cause an error to surface only at a later execution step. In such cases, a meaningful default like `config/default.xml` or an explicit required attribute is usually clearer.

## 3. Distinguishing `${property}` and `@{attribute}`

In Ant build files, these syntaxes serve different roles:

| Syntax | Meaning | Value source |
|---|---|---|
| `${build.dir}` | Property expansion | Ant property |
| `@{directory}` | Macro attribute substitution | Attribute passed to macro or default value |
| `@@{directory}` | Escape macro placeholder | Preserves literal string `@{directory}` |
| `$${build.dir}` | Escape property expansion | Preserves literal string `${build.dir}` after one expansion pass |

Example:

~~~xml
<property name="build.dir" value="build"/>

<macrodef name="show-location">
    <attribute name="directory" default="${build.dir}/classes"/>
    <sequential>
        <echo message="Ant property: ${build.dir}"/>
        <echo message="Macro attribute: @{directory}"/>
    </sequential>
</macrodef>

<show-location/>
~~~

Inside the macro:

- `${build.dir}` retrieves the project's `build.dir` property.
- `@{directory}` retrieves the `directory` attribute of the macro call; if omitted, it uses the default.

Do not use `${directory}` to reference a macro attribute. Unless the project has a property named `directory`, that expression will not receive the macro attribute's value.

## 4. What is `doubleexpanding`?

Since Apache Ant 1.8.3, `<attribute>` in `<macrodef>` supports the `doubleexpanding` attribute. This attribute determines whether property references inside an attribute value are expanded twice or only once.

The default value is `true`:

~~~xml
<macrodef name="show-message">
    <attribute name="message"/>
    <sequential>
        <echo message="@{message}"/>
    </sequential>
</macrodef>
~~~

When a macro is invoked, Ant performs property expansion before substituting macro attributes and performs another pass of property expansion after substituting `@{...}` placeholders. This two-pass behavior supports macros that need property values assembled through the attribute substitution step.

In most ordinary macros, authors simply want to insert the value supplied by the caller. However, if that value contains a string that looks like a property reference, the second expansion pass can evaluate it into a real property value. That is why understanding `doubleexpanding` is necessary when you want to pass a literal `${...}` through a macro.

### 4.1. Example of a property being expanded twice

Suppose the project has the `basedir` property provided by Ant. The following macro uses the default `doubleexpanding="true"`:

~~~xml
<macrodef name="echo-value">
    <attribute name="message"/>
    <sequential>
        <echo message="@{message}"/>
    </sequential>
</macrodef>

<target name="show">
    <echo message="Ant basedir is ${basedir}"/>
    <echo-value message="$${basedir}"/>
</target>
~~~

`$${basedir}` uses property escaping on the first pass to produce the string `${basedir}`. When the macro substitutes `@{message}`, the string `${basedir}` is placed into the `<echo>` task. Because `doubleexpanding` defaults to `true`, the subsequent property expansion pass evaluates `${basedir}` and prints the actual directory value.

As a result, the second line also prints the `basedir` value instead of printing the literal `${basedir}`. This is the behavior documented in the Ant FAQ for macro attributes.

### 4.2. Disabling double expansion

If you want property references to pass through a macro as literal text, set `doubleexpanding="false"` on the attribute:

~~~xml
<macrodef name="echo-literal">
    <attribute name="message" doubleexpanding="false"/>
    <sequential>
        <echo message="@{message}"/>
    </sequential>
</macrodef>

<target name="show-literal">
    <echo-literal message="$${basedir}"/>
</target>
~~~

With `doubleexpanding="false"`, Ant performs only the first property expansion pass. `$${basedir}` becomes `${basedir}`, and the expansion pass after macro attribute substitution is skipped for this attribute. Consequently, the printed output is the literal string `${basedir}`.

This option is useful when a macro needs to forward a property expression to a task or configuration file for processing at a later stage, or when `${...}` is content that must be preserved verbatim.

### 4.3. `doubleexpanding` is set per attribute

Different policies can be chosen for each parameter:

~~~xml
<macrodef name="write-template">
    <attribute name="output"/>
    <attribute name="template-text" doubleexpanding="false"/>
    <sequential>
        <echo file="@{output}" message="@{template-text}"/>
    </sequential>
</macrodef>
~~~

Here `output` keeps the default double expansion; `template-text` disables the second pass to preserve property-like syntax inside the template content. This allows the macro to independently control which parameters Ant should evaluate and which are strictly literal text data.

`doubleexpanding` is not an attribute of `<macrodef>` as a whole; it is declared on individual `<attribute>` elements. It has been supported since Ant 1.8.3. If builds must run on older Ant versions, you cannot rely on this attribute; verify the minimum Ant version or design an alternative way to pass the data.

## 5. Escaping macro placeholders with `@@`

Inside the macro body, `@{name}` means substitute the value of the `name` attribute. If you want to produce the literal string `@{name}` without substitution, use `@@{name}`:

~~~xml
<macrodef name="show-token">
    <attribute name="name"/>
    <sequential>
        <echo message="Expanded token: @{name}"/>
        <echo message="Literal token: @@{name}"/>
    </sequential>
</macrodef>

<target name="demo">
    <show-token name="module"/>
</target>
~~~

The first line prints `module`. The second line prints literal `@{name}`. The `@@` pair escapes the `@` character and prevents Ant from treating the following sequence as a macro placeholder.

This mechanism corresponds to property escaping with `$$`:

| Want to preserve | Escape syntax | Meaning |
|---|---|---|
| `@{name}` | `@@{name}` | Do not substitute macro attribute `name` |
| `${build.dir}` | `$${build.dir}` | Do not expand property during that expansion pass |

These are two distinct symbol sets. `@@` escapes `@` for macro attributes; `$$` escapes `$` for property expansion. Do not mix them up.

## 6. Combining defaults, doubleexpanding, and escaping

A macro can simultaneously use defaults, preserve a parameter literally, and substitute another macro attribute:

~~~xml
<property name="build.dir" location="build"/>

<macrodef name="write-config-example">
    <attribute name="file" default="${build.dir}/config/example.txt"/>
    <attribute name="property-expression" default="$${build.dir}"
               doubleexpanding="false"/>
    <sequential>
        <mkdir dir="${build.dir}/config"/>
        <echo file="@{file}"
              message="Property expression: @{property-expression}; macro token: @@{file}"/>
    </sequential>
</macrodef>

<target name="generate-example">
    <write-config-example/>
</target>
~~~

In this example:

- `file` defaults to `${build.dir}/config/example.txt`, so callers do not have to pass a path.
- `property-expression` defaults to `$${build.dir}` with double expansion disabled to keep `${build.dir}` as a literal.
- `@{file}` is substituted with the actual file path.
- `@@{file}` is preserved as the string `@{file}`.

This example illustrates three separate processing layers. In real builds, verify when properties are set and what content needs to be written to files to ensure the result matches your intent.

## 7. Attribute defaults and declaration order

When a default references another attribute, the order in the macro definition matters:

~~~xml
<macrodef name="report-paths">
    <attribute name="module"/>
    <attribute name="report-dir" default="build/reports/@{module}"/>
    <attribute name="summary-file" default="@{report-dir}/summary.txt"/>
    <sequential>
        <echo message="Module: @{module}"/>
        <echo message="Report directory: @{report-dir}"/>
        <echo message="Summary: @{summary-file}"/>
    </sequential>
</macrodef>

<target name="reports">
    <report-paths module="api"/>
</target>
~~~

Here:

1. `module` is a required attribute.
2. `report-dir` has a default constructed from the previously declared `module`.
3. `summary-file` has a default constructed from the previously declared `report-dir`.
4. The macro body uses the resolved values.

If an attribute's default depends on another attribute, declare the source attribute first. This helps readers follow the value chain and prevents a default from receiving an unset placeholder.

Avoid creating overly long dependency chains across many defaults. If a macro has too many parameters derived from one another, consider using project-scoped properties or splitting the macro into smaller steps so the configuration remains readable.

## 8. Macros with nested elements and text

In addition to attributes, macros can accept nested elements so callers can insert a group of tasks at a designated place in the template:

~~~xml
<macrodef name="with-output-dir">
    <attribute name="dir" default="build/output"/>
    <element name="actions" optional="true"/>
    <sequential>
        <mkdir dir="@{dir}"/>
        <actions/>
    </sequential>
</macrodef>

<target name="generate">
    <with-output-dir dir="build/generated">
        <actions>
            <echo message="Generate files here"/>
        </actions>
    </with-output-dir>
</target>
~~~

`<element name="actions" optional="true"/>` declares a nested element that may be omitted. When the caller supplies `<actions>`, its inner content is inserted at `<actions/>` inside the macro body.

You can set `implicit="true"` so nested elements of the macro invocation are placed directly into that element without a named wrapper:

~~~xml
<macrodef name="with-output-dir">
    <attribute name="dir" default="build/output"/>
    <element name="actions" optional="true" implicit="true"/>
    <sequential>
        <mkdir dir="@{dir}"/>
        <actions/>
    </sequential>
</macrodef>

<with-output-dir dir="build/generated">
    <echo message="Generate files here"/>
</with-output-dir>
~~~

A macro can have at most one implicit element. Nested elements are the proper way to pass task structures; avoid stuffing an entire XML task sequence into a string attribute.

If you want to receive plain text placed directly inside a macro call, use `<text>`:

~~~xml
<macrodef name="write-message">
    <text name="content" trim="true"/>
    <sequential>
        <echo>@{content}</echo>
    </sequential>
</macrodef>

<write-message>
    Hello from a reusable macro
</write-message>
~~~

`trim="true"` strips leading and trailing whitespace from the text section. If `<text>` is not declared, text directly inside a macro invocation is rejected as invalid. Nested elements and text have their own mechanisms; `default` and `doubleexpanding` apply to attributes, not as universal settings for every kind of content.

## 9. When should doubleexpanding be enabled or disabled?

You can apply the following practical rules:

| Scenario | Configuration to consider | Reason |
|---|---|---|
| Attribute contains paths/properties that Ant should resolve normally | Keep default `doubleexpanding="true"` | Standard default behavior of `macrodef` |
| Want to pass literal `${property}` through a macro | `doubleexpanding="false"` and escape `$` at the call site as needed | Avoids the second property expansion pass |
| Want to output literal `@{attribute}` from macro body | Write `@@{attribute}` | Avoids macro placeholder substitution |
| Default depends on an earlier attribute | Declare the source attribute first | The source value is available when Ant builds the default |
| Macro accepts customizable task sequences | Use `<element>` | Preserves task structure instead of packing XML into strings |
| Macro accepts plain text | Use `<text>` | Defines how Ant processes nested text |

Do not set `doubleexpanding="false"` on every attribute out of habit. If a value needs normal property expansion, disabling the second pass may leave `${...}` unresolved and pass an unexpanded path to a task. Conversely, keeping `true` when trying to preserve literal property expressions can cause unintended evaluation.

Decide based on each attribute's contract: does it receive a value already expanded by Ant, or a text snippet that must be forwarded verbatim?

## 10. Common errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Ant reports missing attribute when invoking macro | Attribute lacks `default` and caller omitted it | Pass the value or declare an appropriate default |
| Default value contains `@{other}` but is not substituted | Referenced attribute was not declared earlier | Reorder attribute declarations |
| `${...}` expands to an unintended value | Macro attribute uses default double expansion | Set `doubleexpanding="false"` on attributes that must remain literal |
| Wanted to print `@{name}` but got substituted value | Macro parser treated it as a placeholder | Use `@@{name}` in the macro body |
| `${property}` appears literally in a path | Property expansion was escaped or second pass was disabled | Check `$${...}` and `doubleexpanding` |
| Ant does not recognize `doubleexpanding` | Ant version is older than 1.8.3 | Upgrade Ant or design the macro without relying on this attribute |
| Nested task causes an error | Macro lacks `<element>` declaration or required element is missing | Declare the element and set `optional` appropriately |
| Direct text inside macro invocation causes an error | `<text>` is not declared | Add `<text name="...">` or move content to a nested element |
| Macro is hard to understand due to too many interdependent defaults | Overly complex parameter design | Simplify the interface or split the macro |

When debugging, print macro attribute values with `<echo>` inside the macro body, verify whether properties exist prior to the macro call, and test each case individually: explicit passing, omitting to trigger defaults, passing literal `${...}`, and outputting literal `@{...}`.

## 11. Complete example: compile macro with defaults and customizable parameters

The following example defines a compile macro with a required source directory, default destination, default encoding, and an optional parameter to toggle debug:

~~~xml
<project name="macro-build" default="compile-all">

    <property name="build.dir" location="build"/>

    <macrodef name="compile-java">
        <attribute name="source"/>
        <attribute name="destination" default="${build.dir}/classes"/>
        <attribute name="encoding" default="UTF-8"/>
        <attribute name="debug" default="true"/>
        <sequential>
            <mkdir dir="@{destination}"/>
            <echo message="Compile @{source} -> @{destination}"/>
            <javac srcdir="@{source}"
                   destdir="@{destination}"
                   encoding="@{encoding}"
                   debug="@{debug}"
                   includeantruntime="false"/>
        </sequential>
    </macrodef>

    <target name="compile-main">
        <compile-java source="src/main/java"/>
    </target>

    <target name="compile-test" depends="compile-main">
        <compile-java source="src/test/java"
                      destination="${build.dir}/test-classes"
                      debug="true"/>
    </target>

    <target name="compile-all" depends="compile-test"/>

</project>
~~~

The `compile-main` call passes only `source`; `destination`, `encoding`, and `debug` use defaults. The `compile-test` call passes a custom `destination` while still using default `encoding` and `debug`. Both share a single macro so the compilation task sequence is defined once.

This example illustrates task sequence reuse. In real projects, compiling tests usually requires a classpath containing main classes and test libraries; you can extend the macro with a nested element for the classpath or create a separate macro if the interface starts getting too complex.

## 12. Ant version compatibility notes

`<macrodef>` has been available since Ant 1.6. Several features were added in later releases:

| Feature | Minimum version per Ant documentation |
|---|---|
| `<macrodef>` | Ant 1.6 |
| `<attribute description="...">` | Ant 1.6.1 |
| `<element implicit="true">` | Ant 1.6.2 |
| `<attribute doubleexpanding="...">` | Ant 1.8.3 |
| `<text>` | Ant 1.6.1 |

If builds must run across multiple agents, agree on a minimum Ant version. A build file that uses `doubleexpanding` on an older Ant installation may not be accepted. Document the required Ant version in project guidelines and check `ant -version` on CI.

## 13. Principles for designing maintainable macros

- Declare only the attributes the macro genuinely needs.
- Use defaults for common, stable, and meaningful values.
- Keep attributes required when no safe default exists.
- Declare source attributes before attributes whose defaults reference them.
- Use `@{name}` for macro attributes and `${name}` for Ant properties.
- Disable double expansion only for attributes that must preserve literal property references.
- Use `@@{...}` when the macro body must generate literal placeholder-like strings.
- Use nested `<element>` to receive task sequences and `<text>` to receive plain text.
- Give each macro one clear responsibility; do not turn it into an overly complex build language.
- Document attribute descriptions when macros are shared across teams or build files.

Well-designed macros make build files shorter and more consistent. If every invocation has to pass too many parameters or deal with multiple escaping layers, the macro interface may be overly complex. In that case, move shared values into properties/references or split the macro into smaller units.

## Conclusion

In `<macrodef>`, attributes without `default` are required; with `default`, callers may omit them and rely on fallback values. Macros substitute attributes using `@{name}` syntax. The `doubleexpanding` attribute on individual attributes controls whether property references are expanded twice or once; the default is `true`, while `false` is useful when literal `${...}` must be preserved after passing through a macro. To keep a macro placeholder `@{name}` literal inside the macro body, use `@@{name}`. Mastering these three mechanisms helps create reusable macros with clear interfaces and prevents unintended property or placeholder expansion.

## References

- [Apache Ant MacroDef Task](https://ant.apache.org/manual/Tasks/macrodef.html)
- [Apache Ant FAQ – Properties are expanded twice in my macrodef'ed tasks](https://ant.apache.org/faq.html)
- [Apache Ant Property Expansion](https://ant.apache.org/manual/properties.html)