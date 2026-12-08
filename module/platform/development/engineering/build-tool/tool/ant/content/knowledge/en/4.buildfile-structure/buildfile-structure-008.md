# XML Character Escaping, CDATA, and Property Expressions in Text

## Objective

When writing Apache Ant buildfiles, we frequently place messages, paths, code snippets, or fragments of XML configuration inside buildfile elements. This content may include XML special characters such as less-than signs, greater-than signs, and ampersands. It may also contain Ant property expressions such as `${build.dir}`.

To keep the buildfile valid and produce the intended text, you must distinguish three mechanisms:

- **XML escaping** tells the XML parser to treat special characters as data rather than markup syntax.
- **CDATA** lets you write a block of text containing many XML special characters without converting each character into an entity.
- **Property expansion** replaces `${...}` expressions with property values managed by Ant.

These three mechanisms operate at different layers. Understanding the exact processing order prevents subtle bugs, especially when a piece of text contains both XML and property expressions.

## 1. An Ant Buildfile Is an XML Document

An Ant buildfile usually has a `project` root element containing properties, targets, and tasks:

~~~xml
<project name="sample" default="show">
    <property name="build.dir" value="build"/>

    <target name="show">
        <echo message="Build directory: ${build.dir}"/>
    </target>
</project>
~~~

Before Ant executes tasks, the buildfile contents must be parsed as a valid XML document. Accordingly, XML rules still govern element names, attributes, and text content.

Processing can be viewed in three layers:

| Layer | Responsibility | Example |
|---|---|---|
| XML parser | Recognizes elements, attributes, text, entities, and CDATA | `&amp;` is read as the character `&` |
| Ant | Processes task configuration and expands properties where supported by the task | `${build.dir}` is replaced with `build` |
| Task | Executes its work with the received values | `echo` prints the message to the log |

The key point is that XML must be valid before Ant can execute any task work. XML escaping does not substitute for property expansion; property expansion cannot repair a buildfile with invalid XML syntax either.

## 2. Escaping XML Special Characters

In XML, certain characters have syntactic meaning. When you want to use them as data, write the corresponding entity.

| Character to display | XML entity | Reason |
|---|---|---|
| `&` | `&amp;` | Start of an entity or character reference |
| `<` | `&lt;` | Start of an XML tag |
| `>` | `&gt;` | Can be written directly in many cases, though escaping keeps text consistent and avoids CDATA closing sequences |
| `"` | `&quot;` | Must be escaped when double quotes enclose the attribute value |
| `'` | `&apos;` | Must be escaped when single quotes enclose the attribute value |

XML has five built-in entities: `amp`, `lt`, `gt`, `quot`, and `apos`. Entity names are case-sensitive. Spell them accurately and always end each entity with a semicolon.

### 2.1. Inside Attribute Values

XML attribute values are usually enclosed in double quotes or single quotes. If a value contains the same quote character used to delimit it, that character must be escaped.

~~~xml
<echo message="Research &amp; Development"/>
<echo message="Condition: count &lt; 10"/>
<echo message="Notice: &quot;Build succeeded&quot;"/>
<echo message='It&apos;s ready'/>
~~~

If an attribute is enclosed in double quotes, single quotes can appear directly. Likewise, if an attribute is enclosed in single quotes, double quotes can appear directly:

~~~xml
<echo message="It's ready"/>
<echo message='The result is "OK"'/>
~~~

Do not write a bare ampersand inside an attribute. The following example is invalid because the XML parser attempts to interpret what follows the ampersand as an entity name:

~~~xml
<!-- Invalid: unescaped & -->
<echo message="Research & Development"/>
~~~

Correct form:

~~~xml
<echo message="Research &amp; Development"/>
~~~

### 2.2. Inside Element Text Content

In a text node, the less-than sign must still be escaped because it can be interpreted as the start of a tag. The ampersand must also be escaped. Double quotes and single quotes normally do not need escaping in text nodes.

~~~xml
<echo>
    The counter must satisfy count &lt; 10.
    Team name: Research &amp; Development.
    Displayed phrase: "Build is ready".
</echo>
~~~

Ant receives the text after the XML parser decodes entities. The `echo` task can therefore print:

~~~text
The counter must satisfy count < 10.
Team name: Research & Development.
Displayed phrase: "Build is ready".
~~~

You do not need to escape every greater-than sign mechanically, though using `&gt;` when displaying the character keeps examples clear and consistent. In particular, the sequence `]]>` must not appear verbatim inside CDATA content because it terminates the CDATA section.

### 2.3. Escaping Does Not Change the Final Value

An entity is merely a way of writing data in an XML document. After the XML parser processes the entity, the task receives the actual character.

Example:

~~~xml
<property name="team.label" value="Research &amp; Development"/>
<echo message="Team: ${team.label}"/>
~~~

The `team.label` property holds the value `Research & Development`. When `echo` prints the property, the ampersand appears normally. There is no need to re-escape `&amp;` inside values substituted by Ant, because XML parsing has already happened beforehand.

## 3. Ant Property Expressions in Text

Ant uses `${property.name}` syntax to reference properties. Properties can be declared with the `property` task, supplied on the command line, or loaded from other configuration sources.

~~~xml
<project name="property-demo" default="show">
    <property name="app.name" value="Build Helper"/>
    <property name="build.dir" value="build"/>

    <target name="show">
        <echo message="Application: ${app.name}"/>
        <echo>Output directory: ${build.dir}</echo>
    </target>
</project>
~~~

With the `echo` task, properties can appear in the `message` attribute or in the text content of the `echo` element. Ant replaces the expression with the corresponding property value before the task uses that content.

### 3.1. Properties and XML Entities Are Two Different Syntaxes

The following two lines serve different purposes:

~~~xml
<echo message="A &amp; B"/>
<echo message="Build directory: ${build.dir}"/>
~~~

- `&amp;` is an XML entity. The XML parser processes it when reading the document.
- `${build.dir}` is an Ant property expression. Ant processes it when configuring or executing tasks that support property expansion.

Do not use XML entities to replace property expressions. Nor do you need to escape a dollar sign simply because it appears in a buildfile. A dollar sign has special meaning to Ant only when it begins a valid property expression.

### 3.2. Undeclared Properties

If Ant cannot find the referenced property, the expression is typically left intact in the expanded string. For example, if `release.name` has not been declared:

~~~xml
<echo message="Release: ${release.name}"/>
~~~

The log will literally display `${release.name}`. When you encounter such output, check:

1. Whether the property name is spelled correctly.
2. Whether the property has been declared or passed into the build.
3. Whether the target runs after the step that sets the property.
4. Whether a property file needs to be loaded before the task uses the value.

Ant properties are typically write-once: the first assignment takes effect and subsequent assignments do not overwrite the existing value. Therefore, if the displayed value is unexpected, check where the property is first set.

### 3.3. When You Need to Print a Literal Property Expression

Sometimes the text to print is a configuration template, documentation, or code snippet containing `${customer.name}`. If Ant expands that string, the template content is altered.

In places where property expansion occurs, you can use Ant's escaping syntax `$${...}` to keep the expression as literal text:

~~~xml
<project name="literal-property-demo" default="show">
    <property name="customer.name" value="An"/>

    <target name="show">
        <echo message="Value: ${customer.name}"/>
        <echo message="Template to display: $${customer.name}"/>
    </target>
</project>
~~~

The first line displays the property value. The second line preserves `${customer.name}` so the reader sees the reference syntax.

Use this escaping form wherever Ant performs property expansion. If a task has its own text-processing mechanism, verify how that task receives and processes content.

### 3.4. Distinguishing Properties from Macro Attributes

Inside `macrodef`, Ant also has macro attribute substitution syntax `@{attribute}`. This syntax differs from `${property}` properties.

~~~xml
<macrodef name="greet">
    <attribute name="who"/>
    <sequential>
        <echo>Hello @{who}; project is ${ant.project.name}</echo>
    </sequential>
</macrodef>

<target name="show">
    <greet who="team"/>
</target>
~~~

In this example, `@{who}` retrieves the attribute value passed into the macro, while `${ant.project.name}` references an Ant property. Do not confuse the two syntaxes when reading or writing buildfile content.

## 4. Using CDATA for Text with Many XML Characters

CDATA is a text section in XML. Its opening and closing syntax is:

~~~xml
<![CDATA[
Text content
]]>
~~~

Inside a CDATA section, characters such as `<`, `>`, and `&` are read as ordinary text. This is useful when embedding code snippets, XML examples, conditional expressions, or content with many special characters inside a buildfile element.

For example, instead of escaping every symbol in a code snippet:

~~~xml
<echo>
    if (count &lt; 10 &amp;&amp; ready) {
        print("Build is ready");
    }
</echo>
~~~

You can write it with CDATA:

~~~xml
<echo><![CDATA[
if (count < 10 && ready) {
    print("Build is ready");
}
]]></echo>
~~~

The XML parser converts the CDATA section into text content of the `echo` element. The `echo` task receives that text and prints it to the log.

### 4.1. CDATA Applies Only to Element Content

CDATA must reside inside the content of an XML element. You cannot use CDATA syntax inside an attribute value.

The following is invalid:

~~~xml
<!-- Invalid: CDATA is not an escaping syntax for attributes -->
<echo message="<![CDATA[count < 10]]>"/>
~~~

If you want to place a condition in an attribute, use XML entities:

~~~xml
<echo message="Condition: count &lt; 10"/>
~~~

If the text is long and has many special characters, move it into the element's body:

~~~xml
<echo><![CDATA[
Condition:
    count < 10 && ready
]]></echo>
~~~

### 4.2. Entities Are Not Decoded Inside CDATA

CDATA causes the XML parser to treat the content as raw text. Consequently, entities written inside CDATA are not decoded as normal XML entities.

~~~xml
<echo>A &amp; B</echo>
<echo><![CDATA[A &amp; B]]></echo>
~~~

The first line produces `A & B`. The second line literally retains `A &amp; B`.

Keep this in mind when migrating text from a normal text node into CDATA. If the text should display an ampersand character, write `&` directly inside CDATA; do not write `&amp;` unless you genuinely want to display the literal entity string.

### 4.3. CDATA Cannot Directly Contain Its Closing Sequence

The sequence `]]>` closes a CDATA section. Therefore, if the text itself must contain this exact sequence, you cannot place it intact inside a single CDATA section.

You can split the text into two adjacent CDATA sections. The XML parser concatenates their text into one continuous string:

~~~xml
<echo><![CDATA[Before: ]]]]><![CDATA[> after.]]></echo>
~~~

The first CDATA section ends after two right brackets, and the second begins with the greater-than sign. When reading the document, the XML parser joins the two parts into text containing `]]>`.

CDATA also cannot be nested inside another CDATA section. If content has multiple sections to handle, split them into separate sections or use XML entities where appropriate.

### 4.4. CDATA Does Not Disable Ant Property Expansion

This is the most common source of confusion: CDATA only governs how the XML parser reads characters. It is not a mechanism to disable Ant's property processing.

Example:

~~~xml
<project name="cdata-property-demo" default="show">
    <property name="build.dir" value="build"/>

    <target name="show">
        <echo><![CDATA[
Build directory: ${build.dir}
Property template: $${customer.name}
        ]]></echo>
    </target>
</project>
~~~

With the `echo` task, `${build.dir}` is still replaced by the property value. The escaped expression `$${customer.name}` is preserved as `${customer.name}`.

Therefore, when using CDATA, make two separate decisions:

- Do you need to protect XML characters from being interpreted as markup syntax? If so, use CDATA.
- Do you need to keep Ant property expressions unexpanded? If so, escape the property expression using Ant syntax wherever Ant performs expansion.

These two decisions are independent of each other.

## 5. Combining XML Escaping, CDATA, and Properties in One Buildfile

A buildfile can use all three mechanisms in different places. The following example declares a property containing an ampersand, prints a condition containing a less-than sign, and prints a sample XML snippet containing properties:

~~~xml
<project name="text-handling-demo" default="show">
    <property name="app.name" value="Research &amp; Build Tools"/>
    <property name="build.dir" value="build"/>
    <property name="limit" value="10"/>

    <target name="show">
        <!-- XML entity is decoded before echo uses the value -->
        <echo message="Application: ${app.name}"/>

        <!-- Less-than sign is escaped in the text node -->
        <echo>Check condition: count &lt; ${limit}</echo>

        <!-- CDATA preserves XML syntax inside text -->
        <echo><![CDATA[
Sample XML snippet:
<target name="compile">
    <mkdir dir="${build.dir}/classes"/>
</target>

Property to expand: ${app.name}
Property to display literally: $${customer.name}
        ]]></echo>
    </target>
</project>
~~~

In this example:

1. `&amp;` makes the `value` attribute valid XML. The `app.name` property then holds a value containing an actual ampersand character.
2. `&lt;` allows writing a less-than sign in the text node. When `echo` prints it, the output displays `<`.
3. CDATA allows embedding `target` and `mkdir` tags inside the text without causing the XML parser to mistake them for the outer buildfile structure.
4. Properties `${build.dir}` and `${app.name}` inside the CDATA content are still expanded by Ant because `echo` supports property expansion there.
5. `$${customer.name}` preserves the property expression so the sample snippet can be read or used in a later step.

When writing similar examples, verify both the outer XML structure and the final text received by the task. A buildfile can be valid XML yet still produce incorrect text because a property was expanded unexpectedly.

## 6. Common Errors and How to Fix Them

| Symptom | Cause | Fix |
|---|---|---|
| XML parser reports an error near an ampersand | Unescaped ampersand or nonexistent entity name | Write `&amp;` when you want to display an ampersand |
| XML parser reports an error near a less-than sign in an attribute or text | Less-than sign written as literal data | Use `&lt;` or move appropriate text into CDATA |
| Attribute value breaks XML structure | Quote inside value matches the delimiter enclosing the attribute | Switch outer quote style or use `&quot;` / `&apos;` |
| CDATA has no effect inside an attribute | CDATA is only valid in element content | Escape characters using XML attribute rules |
| Text inside CDATA still has properties replaced | CDATA does not disable Ant property expansion | Use `$${...}` for expressions that must remain literal |
| Log displays `&amp;` instead of an ampersand | An entity was placed inside CDATA | Write the ampersand directly if you want to display that character |
| XML parser reports an error near `]]>` | CDATA content contains the CDATA closing sequence | Split the content into two adjacent CDATA sections |
| Log shows an unexpanded property expression | Property does not exist, is misspelled, or was not loaded in time | Check declaration, load order, and property name |
| Log fails to preserve a template property expression | Ant expanded the property before the task used the content | Escape as `$${name}` where property expansion applies |

### 6.1. Distinguishing XML Errors from Property Errors

When a build fails, identify which layer caused the error:

- **XML syntax error:** Ant cannot read the buildfile at all. Check opening/closing tags, attribute quotes, entities, and CDATA. Messages usually include a line or column number.
- **Property has an unexpected value:** The XML may be valid, yet the expanded string is wrong. Check the property name, declaration site, load order, and which value was set first.
- **Task produces unexpected content:** Verify whether the task supports property expansion in that text position, then check the actual content received by the task.

You can add a temporary `echo` task to inspect values:

~~~xml
<echo message="app.name=[${app.name}]"/>
<echo message="build.dir=[${build.dir}]"/>
~~~

Square brackets help reveal leading or trailing whitespace. When more detail about build execution is needed, run Ant with the verbose option:

~~~text
ant -verbose -f build.xml show
~~~

This option provides additional logging to trace how the build is read and executed. Once the cause is found, remove any temporary diagnostic messages.

## 7. Best Practices for Writing Text Content in Buildfiles

- Escape ampersands and less-than signs in text nodes or attribute values.
- Use XML entities when content is short and contains only a few special characters.
- Use CDATA for code snippets or long text containing many characters such as less-than signs, greater-than signs, and ampersands.
- Never place CDATA inside an attribute value.
- Never assume CDATA prevents Ant from expanding properties.
- Use `$${...}` when you need to preserve literal property syntax in places where Ant performs property expansion.
- Verify that a property is set before a task uses it; keep Ant's write-once property behavior in mind.
- When a buildfile fails to parse, fix XML errors first. Once the XML is valid but output is wrong, check property expansion and task behavior.
- Use `echo` with values wrapped in delimiters to inspect whitespace and actual content.
- Keep XML examples inside CDATA clearly separated and distinguishable from the real buildfile structure so maintainers do not confuse illustrative snippets with tasks Ant will execute.

## 8. Self-Check

Before finalizing a text block in a buildfile, answer the following questions:

1. Is the content in an attribute value, a text node, or CDATA?
2. Are any ampersands or less-than signs written as unescaped literal data in regular XML?
3. Does the quote character enclosing an attribute reappear inside its value?
4. Should property expressions be replaced with their values or displayed literally?
5. If using CDATA, does the content contain the CDATA closing sequence `]]>`?
6. Does the task being used support property expansion in that text position?
7. Does the final output printed or passed to the task match what was intended?

Answering these questions makes choosing between XML entities, CDATA, and property escaping straightforward.
