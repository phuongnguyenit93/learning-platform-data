# Accepting Nested Text with `addText` and Nested Elements with `create`, `add`, and `addConfigured`

When writing a custom task for Apache Ant, a build file can pass data into the task via XML attributes, text placed between opening and closing tags, or XML elements nested inside the task. Ant uses introspection to locate matching Java methods and turn the XML structure into method calls on the task object.

For example, a task may accept direct text content:

~~~xml
<greeting>Build completed successfully.</greeting>
~~~

Another task may accept multiple child elements with their own attributes:

~~~xml
<report>
    <item name="summary" path="reports/summary.xml" />
    <item name="detail" path="reports/detail.xml" />
</report>
~~~

To support these XML forms, custom tasks typically implement:

- `addText(String)` to receive direct text inside the element body.
- `createX()` to instantiate the object for a nested element named `x` itself.
- `addX(X)` to receive a nested element object created by Ant.
- `addConfiguredX(X)` to receive the object after Ant has finished configuring its attributes and child elements.

Understanding when these methods are called is crucial. If a task needs to validate the child element's attributes, `addConfiguredX` is usually better suited than `addX`. If the task wants to manage object creation itself, `createX` allows it to create and store the object before Ant configures that element.

## 1. How Does Ant Map XML to Java Methods?

A custom task typically extends `org.apache.tools.ant.Task`. When Ant reads a build file, it instantiates the task object, assigns XML attributes through setters, and handles nested content using the methods provided by the task.

For example:

~~~xml
<greeting message="Hello Ant" />
~~~

If the task has the method:

~~~java
public void setMessage(String message) {
    this.message = message;
}
~~~

Ant calls `setMessage("Hello Ant")` to assign the XML attribute `message`.

For a nested element:

~~~xml
<report>
    <item name="summary" path="reports/summary.xml" />
</report>
~~~

The element name `item` maps to one of the corresponding methods on the task class:

- `createItem()`
- `addItem(Item item)`
- `addConfiguredItem(Item item)`

The Java type `Item` represents the object that receives the attributes or child elements of the XML `item`. Attributes such as `name` and `path` are typically mapped to `setName(String)` and `setPath(String)` on that class.

Ant does not require every task to support all three nested element styles. Choose the approach that fits the lifecycle and how the task needs to process data.

## 2. Accepting Direct Text with `addText`

### 2.1. `addText` Receives Content Between Opening and Closing Tags

If the build file contains direct text inside a task element, Ant can pass that content into a public `addText(String)` method.

Example build file:

~~~xml
<greeting>Build completed successfully.</greeting>
~~~

Task class:

~~~java
package com.example.ant;

import org.apache.tools.ant.BuildException;
import org.apache.tools.ant.Task;

public class GreetingTask extends Task {

    private final StringBuilder text = new StringBuilder();

    public void addText(String value) {
        text.append(value);
    }

    @Override
    public void execute() throws BuildException {
        String message = text.toString().trim();

        if (message.isEmpty()) {
            throw new BuildException("Greeting text must not be empty");
        }

        log(message);
    }
}
~~~

When Ant processes the `greeting` element, the text content is passed into `addText`. The task buffers the content in a `StringBuilder` and then uses it in `execute()`.

Using `StringBuilder` safely handles cases where text is supplied in multiple chunks. If the content is just a simple string, you can still store it directly in a `String` field, though you should decide clearly how to handle multiple calls to the method.

### 2.2. Whitespace and Line Breaks

XML often contains whitespace due to build file formatting:

~~~xml
<greeting>
    Build completed successfully.
</greeting>
~~~

The received content may include newline characters and indentation spaces. If the task only needs a message, calling `trim()` before using it is usually reasonable.

If whitespace is significant—for instance, if the task receives template content or text whose formatting must be preserved—do not automatically trim or normalize it. Keep the content verbatim and let the processing policy match the task's requirements.

Do not use `addText` to accept complex structured data such as multiple items, each with its own attributes. In that case, nested XML elements and `create`, `add`, or `addConfigured` methods are easier to express and validate.

### 2.3. Text Inside a Child Element Belongs to the Child Element

Suppose the build file has:

~~~xml
<report>
    <description>Monthly billing report</description>
</report>
~~~

The text `Monthly billing report` belongs to the `description` element. If `description` is a separate nested element type, the class representing that element must support receiving text, for instance via its own `addText(String)` method.

The parent task's `addText` method receives text directly inside the parent task's body. It does not automatically receive content located inside child elements.

### 2.4. When to Use `addText`?

Use `addText` when the content is a simple block of text, such as:

- A message to print or log.
- An expression or script snippet that the task processes as text.
- A short content template.
- A text configuration block defined by the task's format.

If you need multiple named attributes, multiple child elements, or repeated structures, use nested elements rather than stuffing all data into a single string.

## 3. Accepting Nested Elements with `createX`

### 3.1. `createX` Lets the Task Instantiate the Object Itself

If XML has a child element named `item`, Ant can call `createItem()` on the task class. This method takes no parameters and returns an object representing the nested element.

Example:

~~~java
package com.example.ant;

import java.util.ArrayList;
import java.util.List;
import org.apache.tools.ant.BuildException;
import org.apache.tools.ant.Task;

public class ReportTask extends Task {

    private final List<ItemSpec> items = new ArrayList<ItemSpec>();

    public ItemSpec createItem() {
        ItemSpec item = new ItemSpec();
        items.add(item);
        return item;
    }

    @Override
    public void execute() throws BuildException {
        if (items.isEmpty()) {
            throw new BuildException("At least one item is required");
        }

        for (ItemSpec item : items) {
            if (item.getName() == null || item.getName().trim().isEmpty()) {
                throw new BuildException("Each item needs a name");
            }

            log("Report item: " + item.getName()
                + ", path=" + item.getPath());
        }
    }

    public static class ItemSpec {
        private String name;
        private String path;

        public void setName(String name) {
            this.name = name;
        }

        public void setPath(String path) {
            this.path = path;
        }

        public String getName() {
            return name;
        }

        public String getPath() {
            return path;
        }
    }
}
~~~

Build file:

~~~xml
<report>
    <item name="summary" path="reports/summary.xml" />
    <item name="detail" path="reports/detail.xml" />
</report>
~~~

When encountering each `item` element, Ant calls `createItem()`, receives the `ItemSpec` object, and configures that element's attributes through setters. Because the task already added the object to the list, it can process all items in `execute()`.

### 3.2. `createX` Is Called Before the Object Is Configured

The `createItem()` method instantiates and returns the object. Only afterward does Ant assign XML attributes such as `name` and `path`, or configure child elements of the item.

Therefore, do not inspect `name` or `path` values inside `createItem()`: they have not been assigned yet at that point. Validate them in `execute()`, or perform processing after configuration completes.

### 3.3. Naming Conventions

XML element names map to method names according to Ant's JavaBeans conventions. For example:

| XML Element | `create` Method |
|---|---|
| `<item>` | `createItem()` |
| `<source>` | `createSource()` |
| `<classpath-entry>` | Follow the corresponding element naming and introspection rules; prefer simple, clear XML names |

The `create` method must be `public`, take no parameters, and return an object type that Ant can configure. The return type is typically a bean with public setters or an appropriate Ant data type.

## 4. Accepting Nested Elements with `addX`

### 4.1. `addX` Receives an Object Created by Ant

Another approach is providing an `addItem(ItemSpec item)` method. Ant instantiates the nested element object and passes it to the task's `add` method:

~~~java
public class ReportTask extends Task {

    private final List<ItemSpec> items = new ArrayList<ItemSpec>();

    public void addItem(ItemSpec item) {
        items.add(item);
    }

    @Override
    public void execute() throws BuildException {
        for (ItemSpec item : items) {
            // Process items after configuration is complete.
        }
    }
}
~~~

The `ItemSpec` class can still be a bean with setters:

~~~java
public class ItemSpec {
    private String name;
    private String path;

    public void setName(String name) {
        this.name = name;
    }

    public void setPath(String path) {
        this.path = path;
    }

    public String getName() {
        return name;
    }

    public String getPath() {
        return path;
    }
}
~~~

The build file uses the same structure:

~~~xml
<report>
    <item name="summary" path="reports/summary.xml" />
    <item name="detail" path="reports/detail.xml" />
</report>
~~~

Unlike `createItem()`, the task does not instantiate the item in a `create` method. Ant creates an appropriate object and calls `addItem` to pass that object into the task.

### 4.2. `addX` Is Called Before Child Configuration Finishes

The `addItem(ItemSpec item)` method is called before Ant finishes assigning attributes and nested configuration to the `item` object. Therefore, this method should only accept and store the object, rather than reading configuration values to make business decisions at that moment.

Example of what not to do:

~~~java
public void addItem(ItemSpec item) {
    if (item.getName() == null) {
        throw new BuildException("Missing item name");
    }

    items.add(item);
}
~~~

At the time `addItem` is called, `setName` may not have run yet. Validating inside `execute()` is safer:

~~~java
public void addItem(ItemSpec item) {
    items.add(item);
}

@Override
public void execute() throws BuildException {
    for (ItemSpec item : items) {
        if (item.getName() == null || item.getName().trim().isEmpty()) {
            throw new BuildException("Each item needs a name");
        }
    }
}
~~~

### 4.3. When to Use `addX`?

Use `addX` when the task only needs to receive the object and can process it after all configuration has been completed by Ant, typically in `execute()`.

If the task needs to validate immediately after the nested element is configured, `addConfiguredX` expresses that timing more clearly.

## 5. Accepting Nested Elements with `addConfiguredX`

### 5.1. `addConfiguredX` Is Called After Configuration Completes

The `addConfiguredItem(ItemSpec item)` method receives the object after Ant has configured its attributes and child elements.

Example:

~~~java
public class ReportTask extends Task {

    private final List<ItemSpec> items = new ArrayList<ItemSpec>();

    public void addConfiguredItem(ItemSpec item) {
        if (item.getName() == null || item.getName().trim().isEmpty()) {
            throw new BuildException("Item name is required");
        }

        if (item.getPath() == null || item.getPath().trim().isEmpty()) {
            throw new BuildException("Item path is required");
        }

        items.add(item);
    }

    @Override
    public void execute() throws BuildException {
        for (ItemSpec item : items) {
            log("Processing " + item.getName()
                + " from " + item.getPath());
        }
    }
}
~~~

Ant executes in this sequence:

1. Instantiate the `ItemSpec` object.
2. Assign XML attributes via setters.
3. Configure any child elements of the item, if present.
4. Call `addConfiguredItem(item)`.
5. The task stores the validated object for later processing.

Because the object is already configured, the task can check `name`, `path`, or internal state directly inside this method.

### 5.2. XML Example

~~~xml
<report>
    <item name="summary" path="reports/summary.xml" />
    <item name="detail" path="reports/detail.xml" />
</report>
~~~

The same XML can be handled by `createItem`, `addItem`, or `addConfiguredItem`, depending on which method the task class provides. The implementation determines the lifecycle point at which the object is received.

### 5.3. Validating Nested Elements at the Right Moment

If an `item` has nested structure:

~~~xml
<report>
    <item name="summary" path="reports/summary.xml">
        <option key="includeTotals" value="true" />
    </item>
</report>
~~~

Ant must configure both the item's attributes and its `option` element before calling `addConfiguredItem`. Thus, this is an appropriate place to verify that required options were provided or that interrelated values are valid.

Do not perform heavy work or side effects inside `addConfiguredItem`, such as building archives or writing data to external systems. This method should focus on validating and accepting configuration; primary work should run inside `execute()`.

## 6. Comparing `create`, `add`, and `addConfigured`

| Mechanism | Who Creates the Object? | When Does the Task Receive the Object? | Can Full Configuration Be Read Upon Receipt? |
|---|---|---|---|
| `createX()` | The task creates and returns the object | Ant calls `create` before configuring the element | No; Ant configures the object after `create` returns |
| `addX(X)` | Ant creates an appropriate object | `add` is called before element configuration completes | Avoid; store it and process later |
| `addConfiguredX(X)` | Ant creates an appropriate object | After Ant finishes configuring the element | Yes; suited for validating configuration |

Practical guidelines:

- Choose `createX` when the task wants to control object instantiation or needs to return an existing object.
- Choose `addX` when the task only needs to receive and store the object; validation can occur in `execute()`.
- Choose `addConfiguredX` when attributes or child elements need validation right after Ant finishes configuration.
- For a given nested element name, pick one clear mechanism and do not mix methods accepting the same element type without intent.

There is no rule that every task must use `addConfigured`. Choose the method based on whether the task needs to create the object, store the object, or validate the object after configuration.

## 7. Combining XML Attributes and Nested Elements

A task can support attributes on the root element and child elements at the same time.

Example:

~~~xml
<report title="Monthly billing"
        output="build/reports/monthly.xml">
    <item name="summary" path="reports/summary.xml" />
    <item name="detail" path="reports/detail.xml" />
</report>
~~~

The task class can have setters for root attributes:

~~~java
public void setTitle(String title) {
    this.title = title;
}

public void setOutput(String output) {
    this.output = output;
}
~~~

And a method to accept child elements:

~~~java
public void addConfiguredItem(ItemSpec item) {
    item.validate();
    items.add(item);
}
~~~

In this example, Ant maps:

- `title` to `setTitle(String)` on `ReportTask`.
- `output` to `setOutput(String)` on `ReportTask`.
- Each `item` to `addConfiguredItem(ItemSpec)`.
- `name` and `path` of each item to the corresponding setters on `ItemSpec`.

This allows XML to express data structures clearly instead of encoding everything into a single string.

## 8. Building a Structured Nested Element

A nested element can be a standalone Java bean. Example:

~~~java
public static class ItemSpec {

    private String name;
    private String path;
    private boolean required = true;

    public void setName(String name) {
        this.name = name;
    }

    public void setPath(String path) {
        this.path = path;
    }

    public void setRequired(boolean required) {
        this.required = required;
    }

    public String getName() {
        return name;
    }

    public String getPath() {
        return path;
    }

    public boolean isRequired() {
        return required;
    }

    public void validate() {
        if (name == null || name.trim().isEmpty()) {
            throw new BuildException("Item name is required");
        }

        if (required && (path == null || path.trim().isEmpty())) {
            throw new BuildException("Required item needs a path: " + name);
        }
    }
}
~~~

Corresponding XML:

~~~xml
<report>
    <item name="summary"
          path="reports/summary.xml"
          required="true" />
    <item name="optional-chart"
          path="reports/chart.xml"
          required="false" />
</report>
~~~

Ant converts XML values to Java types according to the setters. The boolean attribute `required` is converted to `boolean`. Supported type conversions depend on Ant's introspection and converters; for special data types, you may need a setter taking `String` and parsing it yourself or provide an appropriate conversion mechanism.

If using `addConfiguredItem`, the task can call `item.validate()` after all attributes have been assigned:

~~~java
public void addConfiguredItem(ItemSpec item) {
    item.validate();
    items.add(item);
}
~~~

This keeps the item's own validation logic inside `ItemSpec` and lets the parent task manage the list of valid items.

## 9. Nested Elements Containing Further Child Elements

A nested element can itself accept further nested elements. Example:

~~~xml
<report>
    <item name="summary" path="reports/summary.xml">
        <column name="customer" />
        <column name="amount" />
    </item>
</report>
~~~

The `ItemSpec` class can provide:

~~~java
private final List<ColumnSpec> columns = new ArrayList<ColumnSpec>();

public void addConfiguredColumn(ColumnSpec column) {
    if (column.getName() == null || column.getName().trim().isEmpty()) {
        throw new BuildException("Column name is required");
    }

    columns.add(column);
}
~~~

And the child data type:

~~~java
public static class ColumnSpec {
    private String name;

    public void setName(String name) {
        this.name = name;
    }

    public String getName() {
        return name;
    }
}
~~~

Ant configures the XML tree outside-in/bottom-up for completion: it creates the `item`, configures its attributes and `column` elements, and then calls `ReportTask`'s method to accept the `item`. Therefore, when `ReportTask` uses `addConfiguredItem`, the list of columns inside the `item` is already configured.

This is why `addConfigured` is useful for multi-level nested structures: the parent class can receive a completed object to validate relationships across fields.

## 10. Registering the Custom Task with `taskdef`

After writing the task class, compile and package it into a JAR so Ant can load it.

Example task registration:

~~~xml
<taskdef name="report"
         classname="com.example.ant.ReportTask"
         classpath="${basedir}/tools/ant-tasks/report-task.jar" />
~~~

Once registered, the build file can invoke:

~~~xml
<report title="Monthly billing"
        output="build/reports/monthly.xml">
    <item name="summary" path="reports/summary.xml" />
</report>
~~~

The custom task JAR must contain `ReportTask` and nested element classes such as `ItemSpec` if they are compiled as separate classes. If the task depends on other libraries, those libraries must also be on the `taskdef` classpath.

Custom task classes should be compiled against an Ant API compatible with the runtime environment. The Ant runtime already provides Ant's core classes; do not package another copy of `ant.jar` inside the custom task JAR because that can cause classloader conflicts or duplicate classes. When building the custom task, point the compile classpath to the appropriate Ant library of the build environment.

## 11. Separating Configuration from Work in `execute`

Methods like `setX`, `addText`, `createX`, `addX`, and `addConfiguredX` primarily accept configuration. The `execute()` method is where the task performs its main work.

A maintainable structure:

~~~java
public class ReportTask extends Task {

    private String title;
    private String output;
    private final List<ItemSpec> items = new ArrayList<ItemSpec>();

    public void setTitle(String title) {
        this.title = title;
    }

    public void setOutput(String output) {
        this.output = output;
    }

    public void addConfiguredItem(ItemSpec item) {
        item.validate();
        items.add(item);
    }

    @Override
    public void execute() throws BuildException {
        if (title == null || title.trim().isEmpty()) {
            throw new BuildException("Report title is required");
        }

        if (output == null || output.trim().isEmpty()) {
            throw new BuildException("Report output is required");
        }

        if (items.isEmpty()) {
            throw new BuildException("At least one report item is required");
        }

        log("Creating report: " + title);
        for (ItemSpec item : items) {
            log("Including " + item.getName()
                + " from " + item.getPath());
        }

        // Generate report at output.
    }
}
~~~

Benefits:

- XML is converted cleanly into objects.
- Each child element can validate its own configuration.
- The parent task checks overall conditions.
- `execute` only runs after Ant has configured the task and nested elements.
- Configuration errors can be reported via `BuildException` with specific messages.

Avoid performing side effects in setters or `create` methods whenever possible. Those methods belong to Ant's task configuration phase, which is not the right moment to run the entire business logic.

## 12. Distinguishing Configuration Errors from Execution Errors

When a custom task accepts nested data, errors can occur at different stages:

| Stage | Example Error | Resolution |
|---|---|---|
| Ant introspection | No matching `create`/`add` method found | Check method name and parameter type |
| Creating nested object | Cannot instantiate nested element class | Check constructor, visibility, and return type |
| Assigning attributes | Missing matching setter or type conversion failed | Check setter name and data type |
| `addText` | Task does not support direct text | Add public `addText(String)` or fix XML |
| `addX` | Method receives object before configuration finishes | Do not read attributes at `add` time |
| `addConfiguredX` | Validation detects missing or invalid data | Fix XML or provide a clearer error message |
| `execute` | Structurally valid data, yet operation fails | Handle `BuildException` and log the cause |

When an error occurs, Ant usually reports the task name, nested element, or attribute involved. Identify whether the error occurred during introspection, configuration, or `execute` before changing Java code.

## 13. Implementation Rules and API Notes

- Configuration-receiving methods must have `public` visibility so Ant introspection can invoke them.
- `addText` takes a `String` and processes direct text content.
- `createX` takes no parameters and returns an object for nested element `X`.
- `addX` receives an `X` object instantiated by Ant and passed to the task.
- `addConfiguredX` receives `X` after Ant has finished configuring the element.
- Nested element classes need appropriate accessibility and typically use a public no-argument constructor.
- XML attributes map to corresponding Java setters.
- Deeper child elements are configured before the parent object is passed to `addConfigured`.
- Validate data after it has been completely configured.
- Use `BuildException` to report configuration or execution errors in a way Ant understands.
- Avoid performing side-effecting work in setters, `create`, or `add`.
- Do not declare multiple ways to accept the same element name without a good reason and understanding Ant's selection rules.

Introspection details can depend on the Ant version and data types used. When implementing a custom task for a specific Ant version, consult the corresponding API documentation and test with a small build file before integrating into a large workflow.

## 14. Comprehensive Example: Task Accepting Text and an Item List

XML example:

~~~xml
<report title="Monthly billing"
        output="build/reports/monthly.txt">
    Monthly report generated by Ant.

    <item name="summary" path="reports/summary.xml" />
    <item name="detail" path="reports/detail.xml" />
</report>
~~~

The task class can combine `addText` and `addConfiguredItem`:

~~~java
public class ReportTask extends Task {

    private String title;
    private String output;
    private final StringBuilder description = new StringBuilder();
    private final List<ItemSpec> items = new ArrayList<ItemSpec>();

    public void setTitle(String title) {
        this.title = title;
    }

    public void setOutput(String output) {
        this.output = output;
    }

    public void addText(String text) {
        description.append(text);
    }

    public void addConfiguredItem(ItemSpec item) {
        item.validate();
        items.add(item);
    }

    @Override
    public void execute() throws BuildException {
        if (title == null || title.trim().isEmpty()) {
            throw new BuildException("Report title is required");
        }

        if (output == null || output.trim().isEmpty()) {
            throw new BuildException("Report output is required");
        }

        if (items.isEmpty()) {
            throw new BuildException("At least one item is required");
        }

        log("Title: " + title);
        log("Description: " + description.toString().trim());

        for (ItemSpec item : items) {
            log("Item " + item.getName() + ": " + item.getPath());
        }

        // Write report to output.
    }

    public static class ItemSpec {
        private String name;
        private String path;

        public void setName(String name) {
            this.name = name;
        }

        public void setPath(String path) {
            this.path = path;
        }

        public String getName() {
            return name;
        }

        public String getPath() {
            return path;
        }

        public void validate() {
            if (name == null || name.trim().isEmpty()) {
                throw new BuildException("Item name is required");
            }

            if (path == null || path.trim().isEmpty()) {
                throw new BuildException("Item path is required: " + name);
            }
        }
    }
}
~~~

This example combines three ways of receiving data:

- Setters receive attributes of the root element.
- `addText` receives direct text inside the task body.
- `addConfiguredItem` receives each child element after it has been configured.

If the task needs to instantiate each item itself, you can replace `addConfiguredItem` with `createItem()` and store the created object. If you want to receive the object upfront and process it later, use `addItem`. There is no need to implement all three approaches for the same element unless there is a clear purpose.

## 15. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Ant reports the task does not support nested text | Missing `addText(String)` method | Add `addText` or move the content to an attribute/child element |
| Received text contains extra whitespace | XML includes line breaks and indentation | Trim if formatting does not need to be preserved; otherwise keep verbatim |
| Nested element `item` not recognized | Missing `createItem`/`addItem`/`addConfiguredItem` or wrong name | Check XML-to-Java method name mapping rules |
| `createItem` returns object, but attributes are always `null` in `create` | Ant calls `create` before assigning attributes | Only create/store the object in `create`; validate after configuration |
| `addItem` sees `name` or `path` as `null` | `add` is called before nested element configuration completes | Only store the object and validate in `execute`, or use `addConfiguredItem` |
| `addConfiguredItem` is not called | Method name or parameter type does not match element | Verify exact XML name, method name, and class type |
| Cannot instantiate nested object | Class is inaccessible or lacks a suitable constructor | Use a public class and a suitable no-argument constructor |
| Unable to assign XML attribute | Missing setter or type cannot be converted | Add a public setter and verify the type |
| Deeper child elements lack data during validation | Validation ran at too early a stage | Validate the parent object inside `addConfigured` at the parent level |
| `ClassNotFoundException` at `taskdef` | Custom task JAR or dependency missing from classpath | Check `taskdef` classpath and JAR contents |
| Task works locally but fails on CI | Inconsistent Ant version or custom task JAR | Pin toolchain and run the same build file on CI |

## 16. Design Principles

- Use `addText(String)` for simple, direct text content.
- Use nested elements when data is structured or has multiple attributes.
- Use `createX()` when the task needs to instantiate the nested element object itself.
- Use `addX(X)` when the task only needs to accept the object and process it later.
- Use `addConfiguredX(X)` when you need to validate the object after Ant finishes configuring it.
- Understand configuration ordering so attributes are not read too early.
- Separate setters and data-receiving methods from the main work in `execute`.
- Use `BuildException` with specific messages for configuration and execution errors.
- Keep nested element classes public, with appropriate setters and a constructor Ant can invoke.
- Register custom tasks with `taskdef` using a complete classpath and a compatible Ant version.

The mechanisms for accepting text and nested elements let Ant build files express custom task data in natural XML. By choosing accurately among `addText`, `create`, `add`, and `addConfigured`, a task can receive configuration cleanly, validate data at the right moment, and keep the execution logic in `execute` readable and maintainable.
