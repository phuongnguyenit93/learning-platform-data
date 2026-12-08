# Mapping XML Attributes via Setters and Type Conversion

When writing a custom task for Apache Ant, users configure the task in `build.xml` using XML attributes. For example:

```xml
<report source="data/input.csv"
        output="build/report.txt"
        verbose="true"
        maxrows="250"/>
```

Values in XML are transferred by Ant into the task's Java object. This mechanism relies on introspection: Ant looks up the setter method matching the attribute name, converts the value from the XML string into the parameter type required by the setter, and then invokes that method. Therefore, setter names and types form part of the configuration interface that a custom task exposes to build file authors.

## 1. Mapping XML Attribute Names to Setters

For each XML attribute supported by a task, the Java class needs a `public void` method taking exactly one parameter. The method name starts with `set`, followed by the attribute name with its first letter capitalized. For example, the XML attribute `file` maps to `setFile`:

```java
package com.example.ant;

import org.apache.tools.ant.BuildException;
import org.apache.tools.ant.Task;

public class ReportTask extends Task {
    private String file;

    public void setFile(String file) {
        this.file = file;
    }

    @Override
    public void execute() throws BuildException {
        log("Reading " + file);
    }
}
```

When Ant reads:

```xml
<report file="data/input.csv"/>
```

it looks up the `setFile(...)` setter on `ReportTask` and passes the value `data/input.csv` to that method. In the build file, the attribute name is `file`; in Java, the setter name is `setFile`. Ant does not require creating a corresponding getter to receive configuration values.

The common convention is writing XML attributes in lowercase and naming setters with the first letter of the attribute capitalized, such as `output` → `setOutput`, `verbose` → `setVerbose`, `maxrows` → `setMaxrows`. Ant is not overly strict about the casing of subsequent letters in setter names, but using a consistent convention keeps code readable.

A setter must have the signature `public void setX(T value)`. Methods that return a value, non-`public` setters, or setters accepting multiple parameters do not satisfy Ant's standard introspection rules.

## 2. When Does Ant Process Attribute Values?

Tasks in a build file are parsed into an internal structure when Ant reads the project. When a target executes, Ant instantiates the task object, calls `init()`, configures attributes via the corresponding setters, and only then calls `execute()`.

The simplified flow can be pictured as follows:

```text
XML in build.xml
        |
        v
Ant recognizes task name and attributes
        |
        v
Instantiate custom task when target runs
        |
        v
Expand properties in XML values
        |
        v
Find matching setter and convert type
        |
        v
Call setX(value)
        |
        v
Call execute()
```

Ant always expands properties before passing attribute values to setters. For example:

```xml
<property name="report.file" location="data/input.csv"/>

<target name="report">
    <report file="${report.file}"/>
</target>
```

The `setFile` setter receives the value after `${report.file}` has been substituted. If a property does not exist, the unresolved expression may still appear in the received string; the task should validate required inputs and report contextual errors using `BuildException`.

Note that property expansion on attributes does not mean all XML content is expanded. For text placed directly between opening and closing tags, Ant passes that content via `addText(String)` if the task defines this method; Ant does not automatically expand properties in nested text. If needed, the task must explicitly call `getProject().replaceProperties(text)`.

## 3. Automatic Type Conversion

If a setter takes `String`, Ant passes the string after property expansion. If a setter takes another type, Ant can convert the XML value into the corresponding Java type. Common types are described below.

| Setter Parameter Type | How Ant Converts |
|---|---|
| `String` | Passes the string after property expansion |
| `boolean` | `true`, `yes`, `on` are interpreted as `true`; other values are converted to `false` |
| `char` / `Character` | Takes the first character of the value |
| Numeric primitive types such as `int`, `long`, `short`, `double` | Parses the string into the corresponding numeric type; invalid values cause a configuration error |
| `File` | Converts to a path; relative paths are resolved against the Ant project's `basedir` |
| `Resource` | Handled like `File`, then creates a `FileResource` (since Ant 1.8) |
| `Path` | Splits a path list by `:` or `;`; relative elements are resolved from `basedir` |
| `Class` | Loads the class with the specified name using the system class loader |
| Other types with a single-`String` constructor | Ant invokes that constructor with the XML value |
| `EnumeratedAttribute` | Ant instantiates the object and calls `setValue()`; the value must belong to the allowed set |
| Java `enum` | Ant looks up the enum constant matching the provided name (supported since Ant 1.7.0) |

### Strings (`String`)

This is the simplest type and fits names, descriptions, or values the task needs to parse itself:

```java
private String format;

public void setFormat(String format) {
    this.format = format;
}
```

```xml
<report format="html"/>
```

Ant does not automatically restrict the set of string values. If a task only accepts `html`, `xml`, or `text`, the task code must validate the value and report an error on invalid input, or use an `enum` / `EnumeratedAttribute` to declare the allowed value set directly in the configuration class.

### Boolean

For a setter accepting `boolean`, Ant treats `true`, `yes`, and `on` as true; other values convert to `false`:

```java
private boolean verbose;

public void setVerbose(boolean verbose) {
    this.verbose = verbose;
}
```

```xml
<report verbose="yes"/>
```

In this example, `verbose` receives `true`. Prefer `true` or `false` in build files to express intent clearly. Because strings other than `true`, `yes`, and `on` all become `false`, a typo like `verbsoe="true"` is not equivalent to setting `verbose="false"`: the former is an unsupported attribute on the task and Ant will report an error.

### Numeric and Character Types

Numeric primitives such as `int`, `long`, `float`, `double`, `short`, and `byte` are parsed from strings:

```java
private int maxrows;

public void setMaxrows(int maxrows) {
    this.maxrows = maxrows;
}
```

```xml
<report maxrows="250"/>
```

If the value is `many`, Ant cannot convert it to `int` and task configuration fails before `execute()` runs. For `char` or `Character`, Ant takes the first character—for instance `separator=","` produces the comma character. If a task requires exactly one character, validate the input string length yourself or use a `String` setter to check the length explicitly.

## 4. Path Conversion with `File` and `Path`

`File` and `Path` are very useful in custom tasks because Ant understands the project context and `basedir` during conversion.

### `File`

A setter accepting `java.io.File`:

```java
private File source;

public void setSource(File source) {
    this.source = source;
}
```

Build file:

```xml
<report source="data/input.csv"/>
```

If the value is a relative path, Ant interprets it relative to the project's `basedir`. If the value is an absolute path, Ant preserves its absolute meaning. This saves the task from having to manually prepend `basedir` to every relative path.

In `execute()`, the task should still verify that the file exists and is readable:

```java
if (source == null || !source.isFile()) {
    throw new BuildException("Source file does not exist: " + source);
}
```

Converting to `File` only constructs the path object; it does not guarantee the file actually exists.

### `Path`

`org.apache.tools.ant.types.Path` represents a list of paths, commonly used for classpaths or input directory lists:

```java
import org.apache.tools.ant.types.Path;

private Path classpath;

public void setClasspath(Path classpath) {
    this.classpath = classpath;
}
```

A build file can pass a path string:

```xml
<report classpath="lib/parser.jar;lib/formatter.jar"/>
```

Ant splits path elements on `:` or `;` and resolves relative entries against `basedir`. For complex classpaths, a nested `<classpath>` is usually easier to read than an attribute string:

```xml
<report>
    <classpath>
        <pathelement location="lib/parser.jar"/>
        <pathelement location="lib/formatter.jar"/>
    </classpath>
</report>
```

To accept a nested `<classpath>` in this manner, the custom task needs to add a method to create or accept the nested element, such as `createClasspath()` returning a `Path`, or `addClasspath(Path path)`. Attribute conversion for `classpath="..."` and nested element support are two distinct configuration mechanisms.

## 5. Using a `String` Constructor

Ant can construct an object from an XML value if the setter's parameter type has a constructor accepting a single `String`. This is useful for custom value classes or library types that already provide an appropriate constructor.

Example `Endpoint` type:

```java
public class Endpoint {
    private final String value;

    public Endpoint(String value) {
        if (value == null || value.trim().isEmpty()) {
            throw new IllegalArgumentException("Endpoint must not be empty");
        }
        this.value = value;
    }

    public String getValue() {
        return value;
    }
}
```

The task can accept that type directly:

```java
private Endpoint endpoint;

public void setEndpoint(Endpoint endpoint) {
    this.endpoint = endpoint;
}
```

```xml
<report endpoint="https://reports.example.test/api"/>
```

Ant calls the `Endpoint(String)` constructor to instantiate the object before calling `setEndpoint`. If the constructor rejects the value, the error occurs during the task configuration phase. Because the constructor is called with build file data, error messages should clearly state the invalid value and how to fix it.

## 6. Restricting Values with `EnumeratedAttribute`

When an attribute only accepts a fixed set of values, you can subclass `org.apache.tools.ant.types.EnumeratedAttribute`. This type declares the list of valid values in `getValues()`:

```java
import org.apache.tools.ant.types.EnumeratedAttribute;

public static class ReportFormat extends EnumeratedAttribute {
    @Override
    public String[] getValues() {
        return new String[] { "html", "xml", "text" };
    }
}
```

The task uses this type in its setter:

```java
private ReportFormat format;

public void setFormat(ReportFormat format) {
    this.format = format;
}
```

Build file:

```xml
<report format="html"/>
```

If a user writes `format="pdf"`, Ant reports an error because `pdf` is not in the set allowed by `ReportFormat`. This describes the XML contract directly on the Java type, instead of accepting arbitrary strings and validating them in multiple places.

## 7. Using a Java `enum` as an Attribute Type

Since Ant 1.7.0, setters can accept Java enums. Ant looks up the enum constant matching the value declared in XML:

```java
public enum ReportMode {
    compact,
    detailed
}

private ReportMode mode;

public void setMode(ReportMode mode) {
    this.mode = mode;
}
```

```xml
<report mode="detailed"/>
```

The value in the build file must match the declared enum constant name. Ant uses the constant name, not an overridden `toString()` result. Therefore, if an enum follows standard Java uppercase naming like `DETAILED`, the build file must use `mode="DETAILED"`. You can name constants in lowercase if you want more readable XML, as in the `compact` and `detailed` example.

`enum` is suitable when task code can use the enum type directly in Java logic. `EnumeratedAttribute` is useful when following Ant's traditional attribute model or controlling the value set with a dedicated class. Both reject values outside the allowed list.

## 8. Avoiding Overloaded Setters for the Same Attribute

Do not declare multiple setters with the same logical name accepting different types:

```java
public void setCount(String count) { ... }
public void setCount(int count) { ... }
```

Ant always gives lower priority to a setter taking `String` than to a setter with a more specific type. If multiple specific setters remain eligible, only one method is invoked and the choice may depend on how the JVM implements reflection; do not rely on that order.

A clearer design is choosing a single type per attribute:

```java
public void setCount(int count) {
    if (count < 0) {
        throw new BuildException("count must be zero or greater");
    }
    this.count = count;
}
```

If you need to accept multiple input forms, accept a single `String` and parse it yourself according to documented rules, or create differently named attributes with distinct meanings. Do not force Ant to choose among multiple setters for the same attribute.

## 9. Complete Custom Task Example

The following example combines several setter types in the same task. It illustrates XML attribute mapping and where data is validated before real processing:

```java
package com.example.ant;

import java.io.File;
import org.apache.tools.ant.BuildException;
import org.apache.tools.ant.Task;
import org.apache.tools.ant.types.EnumeratedAttribute;
import org.apache.tools.ant.types.Path;

public class ReportTask extends Task {
    private File source;
    private File output;
    private boolean verbose;
    private int maxrows = 100;
    private Path classpath;
    private Format format;

    public void setSource(File source) {
        this.source = source;
    }

    public void setOutput(File output) {
        this.output = output;
    }

    public void setVerbose(boolean verbose) {
        this.verbose = verbose;
    }

    public void setMaxrows(int maxrows) {
        this.maxrows = maxrows;
    }

    public void setClasspath(Path classpath) {
        this.classpath = classpath;
    }

    public void setFormat(Format format) {
        this.format = format;
    }

    @Override
    public void execute() throws BuildException {
        if (source == null || !source.isFile()) {
            throw new BuildException("source must point to an existing file");
        }
        if (output == null) {
            throw new BuildException("The output attribute is required");
        }
        if (maxrows <= 0) {
            throw new BuildException("maxrows must be greater than zero");
        }

        if (verbose) {
            log("Source: " + source);
            log("Output: " + output);
            log("Format: " + (format == null ? "html" : format.getValue()));
            log("Classpath: " + classpath);
        }

        // Perform report generation here.
    }

    public static class Format extends EnumeratedAttribute {
        @Override
        public String[] getValues() {
            return new String[] { "html", "xml", "text" };
        }
    }
}
```

Register the task once the Java class is compiled and available on Ant's classpath:

```xml
<taskdef name="report"
         classname="com.example.ant.ReportTask"
         classpath="build/ant-tasks"/>

<property name="report.source" location="data/input.csv"/>
<property name="report.output" location="build/report.html"/>

<target name="create-report">
    <report source="${report.source}"
            output="${report.output}"
            verbose="yes"
            maxrows="250"
            format="html"
            classpath="lib/parser.jar;lib/formatter.jar"/>
</target>
```

In this invocation:

- `source` and `output` are converted to `File`, with relative paths resolved against `basedir`.
- `verbose="yes"` is converted to boolean `true`.
- `maxrows="250"` is converted to `int`.
- `format="html"` creates a `Format` object with a valid value.
- `classpath` is converted into an Ant `Path`.

The task still must verify business conditions itself, such as whether the file exists, whether the output is writable, and whether the row count is valid. Ant's successful type conversion only confirms that the value can be represented by that Java type; it does not verify that the data satisfies the application's requirements.

## 10. Dynamic Attributes and Nested Elements

Standard setters work well when the set of attributes is known in advance. If a custom task needs to accept attributes whose names are not known beforehand, it can implement `org.apache.tools.ant.DynamicAttribute` with `setDynamicAttribute(String name, String value)`. This is commonly used for tasks with user-defined attribute names. The task itself must validate names, convert types, and report errors for unsupported attributes.

When data has nested XML structure, do not cram everything into a single string attribute. Ant supports nested elements via `createX()`, `addX(...)`, or `addConfiguredX(...)` methods. Attributes on nested objects are also processed by setters following the same introspection rules.

For example, a task accepting a nested `<fileset>` typically declares a method to create or add a `FileSet`, and then uses the list of filesets in `execute()`. Choose nested elements when users need to pass multiple attributes or multiple structured child elements.

## 11. Common Errors and Troubleshooting

1. **Ant reports that the task does not support an attribute.** Check whether the XML attribute name matches a `setX` setter, whether the setter is `public`, and whether it accepts exactly one parameter.
2. **Setter is not called.** Check that the task is registered with `<taskdef>` and the class containing the setter is on Ant's classpath.
3. **Numeric value causes a configuration error.** Check whether the XML value can be parsed into the numeric type required by the setter. Provide a contextual error message when the task restricts numeric ranges.
4. **Boolean unexpectedly becomes `false`.** Ant only treats `true`, `yes`, and `on` as true. Use explicit values and double-check attribute spelling.
5. **File is looked up in the wrong directory.** Setters accepting `File` resolve relative paths against the Ant project's `basedir`. Check `basedir` or pass an absolute path using a `location` property.
6. **Classpath is not split as expected.** For `Path` setters, check separators and relative paths. For complex lists, use a nested `<classpath>`.
7. **Enum or `EnumeratedAttribute` rejects a value.** Match the exact enum constant name or values returned by `getValues()`; do not rely on a custom `toString()` on an enum.
8. **Overloaded setter selection is inconsistent.** Declare only one setter per XML attribute. Ant does not guarantee which among multiple remaining specific setters is chosen.
9. **Task receives `null` or invalid values.** Ant performs type conversion, not all business validation. Validate inputs in `execute()` and throw `BuildException` with a clear message.
10. **Properties in nested text are not substituted.** Automatic property expansion applies to attributes. If using `addText(String)`, call `getProject().replaceProperties(text)` when property expansion in text content is needed.

## 12. Workflow for Designing Custom Task Attributes

When creating a new custom task, follow this sequence:

1. List the XML attributes users need to configure and choose short, meaningful names.
2. Create one `public void setX(T value)` setter per attribute.
3. Choose appropriate Java types: `String` for free-form text, `boolean` for flags, numeric primitives for numbers, `File` for a single path, `Path` for path lists, `enum` or `EnumeratedAttribute` for bounded value sets.
4. Avoid multiple overloaded setters for the same attribute.
5. Let Ant perform standard conversions; only parse manually when the input format has custom rules.
6. Validate business conditions in the task and report errors with `BuildException`.
7. Register the task with `<taskdef>` and test calling it from a build file with property expansion.
8. Document each attribute, its data type, valid values, and how paths are resolved.

## References

- [Apache Ant Manual — Developing with Ant](https://ant.apache.org/manual/develop.html): setter rules, lifecycle, introspection, and Ant's automatic type conversions.
- [Apache Ant Manual — Tutorial: Writing Tasks](https://ant.apache.org/manual/tutorial-writing-tasks.html): custom task examples, setters, and task registration via `taskdef`.
- [Apache Ant API — IntrospectionHelper](https://ant.apache.org/manual/api/org/apache/tools/ant/IntrospectionHelper.html): API mapping XML attributes and nested elements to Java methods.
- [Apache Ant API — EnumeratedAttribute](https://ant.apache.org/manual/api/org/apache/tools/ant/types/EnumeratedAttribute.html): attribute type constrained to a list of valid values.
