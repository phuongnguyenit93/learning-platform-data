# Passing Nested Elements, Implicit Elements, and Text Content

In Apache Ant, `macrodef` lets you define a group of tasks that can be invoked repeatedly as a new task. A macro can accept attribute values, nested XML elements from the caller, and text placed directly inside the macro element. These three ways of passing data allow a macro to reuse build logic while letting the calling target decide case-specific details.

When designing macros, clearly distinguish between:

- **Attribute**: passes a single value such as a directory name, mode, or module name.
- **Nested element**: passes an XML structure that can contain tasks or sub-configurations.
- **Implicit element**: allows the caller to place child elements directly without wrapping them in a declared tag name.
- **Text content**: passes textual content placed between the opening and closing tags of the macro.

These components are declared inside `macrodef` and then used within the macro's `<sequential>` section.

## 1. Basic structure of macrodef

A macro is defined using the `<macrodef>` task. The `name` attribute sets the new task's name; `<attribute>` declares value parameters; `<element>` declares nested element parameters; `<text>` declares a text region; `<sequential>` holds the tasks that run each time the macro is invoked.

```xml
<macrodef name="say-hello">
    <attribute name="who" />
    <sequential>
        <echo message="Hello, @{who}!" />
    </sequential>
</macrodef>

<target name="demo">
    <say-hello who="Ant" />
</target>
```

When target `demo` runs, Ant expands the macro and executes the `echo` task with the passed `who` value. The `@{who}` syntax is macro parameter substitution. It differs from `${property}`: `${...}` references an Ant property, whereas `@{...}` references an attribute or text declared in `macrodef`.

A macro can combine both kinds of values:

```xml
<property name="build.dir" value="build" />

<macrodef name="make-module-dir">
    <attribute name="module" />
    <sequential>
        <mkdir dir="${build.dir}/@{module}" />
    </sequential>
</macrodef>

<target name="prepare">
    <make-module-dir module="core" />
    <make-module-dir module="web" />
</target>
```

The `${build.dir}` property takes its value from project configuration; `@{module}` takes the value of the current macro call. Thus the same macro can create directories for multiple modules.

## 2. Passing an explicitly named nested element

When a macro needs to accept an XML structure, declare `<element name="..." />`. Inside `<sequential>`, place an element with the same name to mark where Ant inserts the content provided by the caller.

Example of a macro copying a group of files:

```xml
<macrodef name="copy-selected-files">
    <attribute name="from" />
    <attribute name="to" />
    <element name="selection" />

    <sequential>
        <copy todir="@{to}">
            <fileset dir="@{from}">
                <selection />
            </fileset>
        </copy>
    </sequential>
</macrodef>
```

The caller supplies the content for `selection`:

```xml
<target name="copy-config">
    <copy-selected-files from="src" to="build/config">
        <selection>
            <include name="**/*.xml" />
            <include name="**/*.properties" />
            <exclude name="**/draft/**" />
        </selection>
    </copy-selected-files>
</target>
```

When the macro is expanded, the content of `<selection>` at the call site is placed at the `<selection />` position inside `<fileset>`. As a result, the macro owns the overall `copy` task structure while the calling target determines the include/exclude patterns.

A nested element can hold multiple child elements, such as `<include>`, `<exclude>`, `<pathelement>`, `<fileset>`, or any configuration accepted by the task inside the macro. The macro does not need to know the details of every child element; it simply forwards the provided structure to the placeholder position.

## 3. Optional nested elements

If a nested element is not required, declare `optional="true"`:

```xml
<macrodef name="copy-tree">
    <attribute name="from" />
    <attribute name="to" />
    <element name="selection" optional="true" />

    <sequential>
        <copy todir="@{to}">
            <fileset dir="@{from}">
                <selection />
            </fileset>
        </copy>
    </sequential>
</macrodef>
```

The macro can be invoked without passing `selection`:

```xml
<copy-tree from="src/assets" to="build/assets" />
```

In that case, the optional placeholder contributes no extra content. In this example, `fileset` receives no caller-supplied includes or excludes and therefore uses its default scope.

If an element is not marked optional, the caller must supply it. Choose required vs. optional based on the macro's semantics: if missing configuration makes the operation undefined or unsafe, keep the element required so Ant fails immediately at the call site.

## 4. Passing multiple types of nested elements

A macro can declare multiple nested elements with different names. Each element is placed at its own position inside `<sequential>`. When a placeholder needs to insert child elements inside an existing nested element, place it at the exact level so that after expansion the resulting structure remains valid for the Ant task.

Example of a Java compilation macro accepting a custom classpath and compiler options:

```xml
<macrodef name="compile-java">
    <attribute name="src" />
    <attribute name="dest" />
    <element name="classpath" optional="true" />
    <element name="compiler-options" optional="true" />

    <sequential>
        <mkdir dir="@{dest}" />
        <javac srcdir="@{src}" destdir="@{dest}" includeantruntime="false">
            <classpath>
                <classpath />
            </classpath>
            <compiler-options />
        </javac>
    </sequential>
</macrodef>

<target name="compile-app">
    <compile-java src="src/main/java" dest="build/classes">
        <classpath>
            <pathelement location="lib/api.jar" />
            <fileset dir="lib/runtime">
                <include name="*.jar" />
            </fileset>
        </classpath>
        <compiler-options>
            <compilerarg value="-Xlint:unchecked" />
            <compilerarg value="-Xlint:deprecation" />
        </compiler-options>
    </compile-java>
</target>
```

The content of `<classpath>` is inserted inside `javac`'s nested `<classpath>`; the `<compilerarg>` elements are inserted directly into `javac` at the `<compiler-options />` position. The `compiler-options` wrapper is only an input name for the macro; after expansion, it is no longer an element that `javac` has to understand.

In this example, callers can vary libraries and compiler options per module without rewriting the `javac` structure. The same pattern works for accepting `fileset`, `patternset`, formatters, or other nested configurations, provided the placeholder sits where the parent task accepts them.

## 5. What is an implicit element?

Normally, a nested element must be wrapped in a tag with the declared name. For example, if a macro declares `<element name="steps" />`, the caller must write `<steps>...</steps>`.

With `implicit="true"`, the macro lets callers omit that wrapper tag and place child tasks directly inside the macro invocation. This is useful when the macro is designed as a wrapper block around a caller-defined sequence of tasks.

```xml
<macrodef name="with-report-directory">
    <attribute name="dir" />
    <element name="actions" implicit="true" />

    <sequential>
        <mkdir dir="@{dir}" />
        <echo message="Preparing report directory @{dir}" />
        <actions />
    </sequential>
</macrodef>
```

The caller does not need to write `<actions>`:

```xml
<target name="generate-report">
    <with-report-directory dir="build/reports">
        <echo message="Creating XML report" />
        <xslt
            in="build/results/report.xml"
            out="build/reports/report.html"
            style="src/xsl/report.xsl" />
        <echo message="Report generated" />
    </with-report-directory>
</target>
```

The `echo` and `xslt` tasks placed directly by the caller become the content of the implicit element. Inside the macro body, the `<actions />` placeholder marks where Ant inserts that task sequence. Thus, the macro controls the common setup and teardown steps, while the caller supplies the specific work in between.

A macro should have only one element marked implicit. If you need multiple content areas with distinct names, use explicit elements such as `<before>`, `<actions>`, and `<after>` to avoid ambiguity about which content belongs where.

## 6. Comparing explicit nested elements and implicit elements

These two ways of passing elements address different needs:

| Declaration | Macro invocation | When appropriate |
|---|---|---|
| `<element name="files" />` | `<files>...</files>` | Caller passes a structure with a specific meaning, such as a fileset or classpath |
| `<element name="actions" implicit="true" />` | Place child tasks directly inside the macro call | Macro acts as a wrapper around a caller-defined task sequence |
| `<element name="options" optional="true" />` | `<options>` may be omitted | Optional supplementary configuration |

Explicit elements make build files easier to read when a macro accepts multiple configuration groups. Implicit elements make invocations shorter and more natural, but also make the name of the wrapped task group less visible. If a macro has multiple purposes or multiple insertion points, prefer named elements.

## 7. Passing text content with the text tag

When a macro needs to receive a piece of text rather than an XML element, declare `<text name="..." />`. Content placed directly between the opening and closing tags of the macro is assigned to that text name.

```xml
<macrodef name="log-message">
    <attribute name="level" default="INFO" />
    <text name="message" trim="true" />

    <sequential>
        <echo message="[@{level}] @{message}" />
    </sequential>
</macrodef>

<target name="demo-log">
    <log-message level="WARN">Disk space is low</log-message>
</target>
```

The macro receives:

- `level` from the invocation attribute, or uses the default `INFO` if omitted by the caller.
- `message` from the text content between the tags.
- `trim="true"` requests stripping leading and trailing whitespace before substitution.

Inside the macro body, `@{message}` is replaced with the text passed by the caller. Text is suitable for messages, labels, descriptions, or simple value snippets. If you need to pass a structure of multiple tasks or nested configuration, use a nested element.

## 8. Multiline text and whitespace

Text content can span multiple lines:

```xml
<macrodef name="write-notice">
    <attribute name="file" />
    <text name="content" trim="true" />

    <sequential>
        <echo file="@{file}" message="@{content}" />
    </sequential>
</macrodef>

<target name="create-notice">
    <write-notice file="build/NOTICE.txt">
        This artifact is generated by the build.
        Check the release metadata before distribution.
    </write-notice>
</target>
```

With multiline text, line breaks and whitespace can become part of the passed value. If the output format needs exact whitespace preservation, do not enable `trim` carelessly; test with content containing blank lines, indentation, and trailing spaces.

`trim` controls stripping whitespace at both ends of the text region, not formatting multiline content. It does not replace newline normalization or encoding conversion.

If the text content contains XML special characters such as `<`, `>`, or `&`, they must be escaped according to XML syntax:

```xml
<log-message level="INFO">Use &lt;target&gt; to declare a target.</log-message>
```

You cannot place an arbitrary XML tag inside a text region and expect the macro to treat it as a plain string. If you need to pass markup or tasks, declare an appropriate nested element.

## 9. Combining attributes, nested elements, and text

A macro can accept multiple input types simultaneously. For example, a report-generating macro receives the report name via an attribute, classpath via a nested element, test group via another element, and description via text:

```xml
<macrodef name="run-test-suite">
    <attribute name="suite" />
    <attribute name="reportdir" default="build/reports" />
    <element name="classpath" optional="true" />
    <element name="test-files" />
    <text name="description" optional="true" trim="true" />

    <sequential>
        <echo message="Running suite @{suite}: @{description}" />
        <mkdir dir="@{reportdir}" />

        <junit fork="true" haltonfailure="true" printsummary="yes">
            <classpath>
                <pathelement location="build/classes/main" />
                <classpath />
            </classpath>
            <formatter type="plain" />
            <batchtest todir="@{reportdir}/@{suite}">
                <test-files />
            </batchtest>
        </junit>
    </sequential>
</macrodef>
```

The caller provides each part:

```xml
<target name="unit-tests">
    <run-test-suite suite="unit" reportdir="build/reports">
        <classpath>
            <pathelement location="build/classes/unit" />
            <pathelement location="lib/junit.jar" />
        </classpath>

        <test-files>
            <fileset dir="build/classes/unit">
                <include name="**/*Test.class" />
            </fileset>
        </test-files>

        Fast unit test suite for the core module.
    </run-test-suite>
</target>
```

Here:

- `suite` and `reportdir` are attributes.
- `classpath` is an explicitly named nested element.
- `test-files` is a nested element containing a fileset.
- The text at the end of the invocation is `description`.
- `sequential` defines how those values are assembled into the `junit` task.

This example demonstrates how to pass data into a macro; actual JUnit configuration must be compatible with the JUnit/Ant versions in use and the project's test class selection rules.

## 10. Distinguishing macro text from property expansion

Ant has multiple value substitution layers, which can be easy to confuse when using macros:

| Syntax | Meaning | Example |
|---|---|---|
| `${name}` | Ant property | `${build.dir}` |
| `@{name}` | Macro attribute or text parameter | `@{module}` |
| `<element-name />` inside macro body | Insertion point for nested element content | `<classpath />` |
| XML text between macro tags | Content captured by a `<text>` declaration | `<log>Build started</log>` |

Example combining a property and a macro attribute:

```xml
<property name="output.root" value="build/output" />

<macrodef name="make-output">
    <attribute name="module" />
    <sequential>
        <mkdir dir="${output.root}/@{module}" />
    </sequential>
</macrodef>
```

Property expansion and macro expansion occur while Ant configures and expands macros. When passed values contain strings shaped like `${...}` or `@{...}`, understand the expansion rules of your Ant version and the `doubleexpanding` attribute if the macro passes values through multiple layers. Avoid passing strings with nested expansion syntax without clearly knowing which layer is meant to expand them.

## 11. Implicit elements and content scope

An implicit element collects the direct child elements of a macro invocation into a declared content area. This does not mean every XML element at any nesting depth inside the call becomes implicit content; only direct child elements of the macro call belong to this area.

Example:

```xml
<macrodef name="around-task">
    <attribute name="label" />
    <element name="body" implicit="true" />
    <sequential>
        <echo message="Begin @{label}" />
        <body />
        <echo message="End @{label}" />
    </sequential>
</macrodef>

<target name="demo">
    <around-task label="compile">
        <mkdir dir="build/classes" />
        <javac srcdir="src" destdir="build/classes" />
    </around-task>
</target>
```

The `mkdir` and `javac` tasks are implicit content. They are inserted right at `<body />`, between the two `echo` tasks. The macro does not turn child elements inside another explicit nested element into its own implicit content.

Because an implicit element directly receives tasks supplied by the caller, place it in the macro body at a location compatible with the type of content callers are allowed to pass. For instance, if the macro places `<body />` inside `<sequential>`, the caller can pass a task sequence. If the placeholder is placed inside `<fileset>`, the caller's content must match the nested elements accepted by `fileset`.

## 12. When to use each data-passing approach?

Choose the approach based on the nature of the data:

| Need | Approach | Example |
|---|---|---|
| A single value | `<attribute>` | Module name, path, mode |
| A strongly typed XML configuration | `<element>` | Classpath, fileset, formatter |
| A custom task sequence decided by the caller | `<element implicit="true">` | Before/after steps in a wrapper macro |
| A piece of text | `<text>` | Message, description, notice content |
| Configuration that may be omitted | `optional="true"` on element/text or `default` on attribute | Additional classpath or optional description |

Avoid using `text` to pass an XML structure meant for Ant to execute. Avoid using an implicit element when a macro has multiple independent insertion areas. Use explicitly named elements when readers need to see clearly what kind of configuration the caller is providing.

## 13. Common errors

| Symptom | Common cause | Resolution |
|---|---|---|
| Ant reports missing nested element | Element is not optional and macro call omitted it | Add the required element or declare `optional="true"` if truly optional |
| Nested content does not appear in task | Placeholder name in `sequential` does not match declared name | Use the same name in `<element name>` and the placeholder |
| Caller has to write a wrapper even when wanting to pass tasks directly | Element is not marked `implicit="true"` | Mark one element as implicit if the macro design only needs one unwrapped content area |
| Caller-supplied tasks are placed in the wrong position | Placeholder is at the wrong nesting level in macro body | Place the placeholder where the parent task actually accepts those nested elements |
| Text loses leading/trailing whitespace | `trim="true"` is enabled | Remove `trim` if the content needs to preserve boundary whitespace |
| Text containing `<` or `&` breaks XML | Special characters are not escaped | Use `&lt;`, `&gt;`, `&amp;`, or CDATA as appropriate |
| `${...}` is replaced with an unintended property value | Confused property expansion with macro parameters | Use `@{...}` for macro attributes/text and control nested expansion |
| Macro is hard to invoke due to too many nested elements | Macro accepts multiple configuration areas without clear names or responsibilities | Split the macro by responsibility or use clearly named elements |
| Implicit content receives unsuitable tasks | Macro allows overly unrestricted caller content | Use explicit nested elements to constrain structure and clarify the contract |

When a macro does not expand as expected, check the input declarations first: are the attributes, elements, and text defined; do placeholder names match; are `optional` and `implicit` set appropriately; and is the inserted content valid at the receiving task's position?

## 14. Process for designing macros with nested elements and text

When creating a macro for reuse in a build file, you can proceed as follows:

1. Identify the fixed build logic and the data that varies across invocations.
2. Use `<attribute>` for single values such as names, directories, flags, or modes; set `default` when a reasonable default exists.
3. Use `<element>` for structured XML configuration and place a matching placeholder inside `<sequential>`.
4. Set `optional="true"` only when the macro has valid behavior when the element is absent.
5. Use `implicit="true"` when the caller needs to pass a task sequence directly into a single region of the macro.
6. Use `<text>` for textual content and explicitly decide whether `trim` is needed.
7. Place placeholders at the exact nested element positions accepted by the inner tasks.
8. Test calling the macro with a minimal case, a case with all optional elements, and a case with multiline text.

`macrodef` lets you encapsulate build workflows while keeping configuration control with the caller. Attributes pass single values, nested elements pass XML structures, implicit elements accept task sequences directly, and `text` receives textual content. Choosing the right input mechanism keeps macros readable, reusable, and explicit about the contract between shared logic and the target using it.