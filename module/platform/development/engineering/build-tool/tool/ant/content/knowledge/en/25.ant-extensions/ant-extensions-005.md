# Task Lifecycle, `init`, and `execute` Methods

When writing a custom task for Apache Ant, the two most important methods are `init()` and `execute()`. They are called at two different points in a task's lifecycle: `init()` prepares the task when Ant begins executing it, while `execute()` runs the main work after Ant has configured the task's attributes and nested XML elements.

Understanding this ordering helps avoid mistakes such as reading XML attributes too early, calling `getProject()` in a constructor, or storing state in a task instance under the assumption that it persists across the entire build.

## 1. Tasks Are Not Created Immediately When Ant Reads the Build File

When Ant reads `build.xml`, it parses the XML structure and records the task elements inside targets. At this stage, Ant typically represents each task element with an intermediate `UnknownElement` object. The actual Java task is not necessarily instantiated yet.

When the target is executed, Ant creates the task instance, attaches project and target metadata, configures XML data, and then invokes execution.

```text
Read and parse build.xml
          |
          v
Create UnknownElement tree
          |
          v
Target starts running
          |
          v
Instantiate task instance
          |
          v
Attach Project, Location, Target
          |
          v
Call init()
          |
          v
Configure attributes and nested elements
          |
          v
Call execute() via Task.perform()
          |
          v
Task completes or throws BuildException
```

Because the task is created when the target runs, a custom task's constructor is not an appropriate place to access the project or read configuration values from XML.

## 2. Task Lifecycle Sequence in Ant

According to Ant's task lifecycle, the main steps occur in this order:

1. Ant parses the XML and creates an `UnknownElement` corresponding to the task in the build file.
2. When the target runs, Ant executes `UnknownElement`; the task instance is instantiated at runtime.
3. Ant attaches the `Project` and the element's position in the build file (`Location`) to the task.
4. If the task element has an `id` attribute, Ant registers the corresponding reference in the project.
5. Ant attaches the owning target to the task instance.
6. Ant calls `init()`.
7. Nested elements are created via `createXXX()` or instantiated and passed to `addXXX()`; for `addConfiguredXXX()`, the child object is created, though the `addConfigured` callback is not invoked at this step yet.
8. Attributes of the parent task are assigned via `setXXX()` methods.
9. Direct text content inside the task element is passed via `addText(String)` if the task defines that method.
10. Attributes and nested elements inside each child object are configured.
11. `addConfiguredXXX()` callbacks are invoked after each child object has been configured.
12. Ant triggers task execution: `Task.perform()` invokes `execute()` and handles corresponding build events.

Two points to remember about this order:

- `init()` runs before the task's XML attributes are assigned. Do not read `message`, `file`, `mode`, or other user-declared attributes inside `init()`.
- Do not rely on the call order between setters such as `setFile()` and `setMode()`. Validate related values together inside `execute()` once configuration is complete.

## 3. Constructor: Only Initialize Basic Java State

Ant normally instantiates tasks using a no-argument constructor. At the moment the constructor runs, the task is not yet attached to a project.

Example of what not to do:

```java
public class GreetingTask extends Task {

    public GreetingTask() {
        // Avoid: getProject() has not been attached to the task yet.
        log(getProject().getName());
    }
}
```

`getProject()` may return `null` inside the constructor. The constructor should only set default values for Java fields or initialize internal collections:

```java
public class GreetingTask extends Task {

    private String message;
    private String level = "INFO";
}
```

Ant attaches the project and configures XML attributes after the instance is created. If you need the project, location, logger, or build properties, access them after the task has been attached to the project, typically in a setter or in `execute()`.

## 4. `init()`: Task Initialization Hook Before XML Configuration

`init()` is a lifecycle method called by Ant after the task instance has its project, location, and target attached, but before XML attributes and nested elements are configured.

You can override it to prepare state that does not depend on XML attributes:

```java
package com.example.ant;

import org.apache.tools.ant.BuildException;
import org.apache.tools.ant.Project;
import org.apache.tools.ant.Task;

public class GreetingTask extends Task {

    private String message;

    @Override
    public void init() throws BuildException {
        super.init();
        log("GreetingTask initialized", Project.MSG_VERBOSE);
    }

    public void setMessage(String message) {
        this.message = message;
    }

    @Override
    public void execute() throws BuildException {
        if (message == null || message.trim().isEmpty()) {
            throw new BuildException("Attribute 'message' is required.", getLocation());
        }

        log(message, Project.MSG_INFO);
    }
}
```

In this example, `init()` only logs at the verbose level. It does not read `message` because `setMessage()` is called later by Ant. `execute()` runs once `message` has been assigned.

Always call `super.init()` when overriding to preserve parent class initialization behavior. Do not use `init()` to perform primary business logic or read task attributes.

## 5. `execute()`: Where Primary Work Runs

`execute()` is the method a custom task must implement. Ant invokes it after configuring the task and its nested elements.

A typical signature:

```java
@Override
public void execute() throws BuildException {
    // Validate configuration and execute task work.
}
```

Inside `execute()`, a task can:

- Read fields assigned by setters.
- Read nested elements that have been created and configured.
- Access the project via `getProject()`.
- Write logs via `log()`.
- Inspect files, properties, or references.
- Perform its main work.
- Throw `BuildException` if configuration or execution is invalid.

Example validating inputs and reporting errors with a build file location:

```java
@Override
public void execute() throws BuildException {
    if (message == null || message.trim().isEmpty()) {
        throw new BuildException(
            "The message attribute must not be empty.",
            getLocation()
        );
    }

    log("Project: " + getProject().getName(), Project.MSG_VERBOSE);
    log(message, Project.MSG_INFO);
}
```

`getLocation()` lets Ant attach the error to the XML task element's position. This is helpful when the same custom task is invoked multiple times across different targets.

## 6. Complete Example: Custom Task with `init` and `execute`

Assume the custom task is packaged in `build/ant-tasks.jar`. Java class:

```java
package com.example.ant;

import org.apache.tools.ant.BuildException;
import org.apache.tools.ant.Project;
import org.apache.tools.ant.Task;

public class GreetingTask extends Task {

    private String message;
    private String prefix = "INFO";

    @Override
    public void init() throws BuildException {
        super.init();
        log("init() called", Project.MSG_VERBOSE);
    }

    public void setMessage(String message) {
        this.message = message;
    }

    public void setPrefix(String prefix) {
        this.prefix = prefix;
    }

    @Override
    public void execute() throws BuildException {
        if (message == null || message.trim().isEmpty()) {
            throw new BuildException(
                "The 'message' attribute is required.",
                getLocation()
            );
        }

        log("[" + prefix + "] " + message, Project.MSG_INFO);
    }
}
```

Declaring and using the task in `build.xml`:

```xml
<project name="custom-task-demo" default="run" basedir=".">

    <target name="register-task">
        <taskdef name="greet"
                 classname="com.example.ant.GreetingTask">
            <classpath>
                <pathelement location="build/ant-tasks.jar"/>
            </classpath>
        </taskdef>
    </target>

    <target name="run" depends="register-task">
        <greet prefix="DEMO" message="Hello from a custom Ant task"/>
    </target>

</project>
```

When running:

```bash
ant -verbose run
```

Ant executes the `register-task` target, registers the task name `greet`, and then runs the `run` target. Upon reaching `<greet>`, Ant instantiates `GreetingTask`, invokes `init()`, assigns `prefix` and `message`, and then calls `execute()`.

At verbose log level, you can observe the `init() called` message. The main message is printed at info level:

```text
[greet] [DEMO] Hello from a custom Ant task
```

If you omit the `message` attribute, the task is still instantiated and initialized; when `execute()` runs, it detects the missing configuration and throws a `BuildException` with the build file location.

## 7. Why Should `init` Not Read Task Attributes?

Consider the build file:

```xml
<greet prefix="DEMO" message="Hello"/>
```

A newcomer might assume Ant reads `message` first and then calls `init()`. In reality, the task lifecycle invokes `init()` before the parent task's setters run.

If you write:

```java
@Override
public void init() throws BuildException {
    super.init();
    log("Message: " + message);
}
```

then `message` is still `null` at that time. XML values are only assigned afterward via `setMessage()`.

Move configuration-dependent logic into `execute()`:

```java
@Override
public void execute() throws BuildException {
    log("Message: " + message);
}
```

If you need to normalize a single value as soon as Ant assigns the attribute, a setter can process that value. However, if logic combines multiple attributes, validates relationships between them, or depends on nested elements, perform it after configuration finishes in `execute()`.

## 8. Setter Order Is Not a Contract to Rely On

Ant uses introspection to find setters matching XML attributes. Do not assume that attribute order in XML determines setter call order or that Ant always invokes setters in a specific sequence.

Example:

```xml
<archive source="build/classes" destination="dist/app.jar"/>
```

Ant may invoke `setSource()` and `setDestination()` in its own internal configuration order. A task must not require `setSource()` to run before `setDestination()`.

Safe design:

```java
private File source;
private File destination;

public void setSource(File source) {
    this.source = source;
}

public void setDestination(File destination) {
    this.destination = destination;
}

@Override
public void execute() throws BuildException {
    if (source == null) {
        throw new BuildException("Attribute 'source' is required.", getLocation());
    }
    if (destination == null) {
        throw new BuildException("Attribute 'destination' is required.", getLocation());
    }

    // Only use source and destination after both have been assigned.
}
```

Setters merely store configuration. `execute()` verifies completeness and consistency of the full configuration before executing the work.

## 9. Nested Elements and `create` / `add` / `addConfigured`

Custom tasks can accept nested XML elements. Ant supports three common callback styles:

| Declaration Style | When Ant Calls It | Characteristics |
|---|---|---|
| `createX()` | When a nested element needs to be created | The task creates the object itself and returns it for Ant to configure |
| `addX(X child)` | When the child object is created | The task receives the object immediately after its constructor runs, before child attributes are configured |
| `addConfiguredX(X child)` | After the child object and its attributes/nested elements have been configured | The task receives a fully configured object for validation or storage |

Example task accepting multiple `<rule>` elements:

```java
package com.example.ant;

import java.util.ArrayList;
import java.util.List;

import org.apache.tools.ant.BuildException;
import org.apache.tools.ant.Task;

public class RuleTask extends Task {

    private final List<Rule> rules = new ArrayList<>();

    public void addConfiguredRule(Rule rule) {
        if (rule.getName() == null || rule.getName().trim().isEmpty()) {
            throw new BuildException("Each rule requires a name.", getLocation());
        }
        rules.add(rule);
    }

    @Override
    public void execute() throws BuildException {
        for (Rule rule : rules) {
            log(rule.getName() + " = " + rule.getValue());
        }
    }

    public static class Rule {
        private String name;
        private String value;

        public void setName(String name) {
            this.name = name;
        }

        public void setValue(String value) {
            this.value = value;
        }

        public String getName() {
            return name;
        }

        public String getValue() {
            return value;
        }
    }
}
```

Build file:

```xml
<rules>
    <rule name="environment" value="production"/>
    <rule name="region" value="ap-southeast-1"/>
</rules>
```

Ant creates each `Rule`, assigns `name` and `value`, and then calls `addConfiguredRule()` after the child object is configured. Thus, the callback can safely validate `name` and `value`.

If you use `addRule()` instead of `addConfiguredRule()`, the callback receives the object before the nested element's attributes are assigned. When you need to validate the child object upon receipt, `addConfigured` is generally more appropriate.

## 10. `addText` and Direct Text Content

If a task allows direct text content inside its XML element, it can implement `addText(String)`:

```java
public class NoticeTask extends Task {

    private String text;

    public void addText(String text) {
        this.text = text;
    }

    @Override
    public void execute() throws BuildException {
        if (text == null || text.trim().isEmpty()) {
            throw new BuildException("Text content is required.", getLocation());
        }
        log(text.trim());
    }
}
```

Usage:

```xml
<notice>
    This is a notice from the build file.
</notice>
```

Ant passes the text content to `addText()` during the configuration phase. Note: Ant does not automatically expand properties in text passed to `addText()`. If property substitution is needed in the text content, the task must handle it explicitly, for instance using `getProject().replaceProperties(text)` when appropriate.

## 11. Task Instances Have a Per-Execution Lifecycle

Do not treat a custom task as a singleton that lives across the entire build. Ant instantiates the task when the corresponding element executes. If the same target runs multiple times within a single invocation, the task instance of a subsequent run does not reliably carry over state from a previous run.

For example, two targets both depending on a `prepare` target:

```xml
<target name="prepare">
    <greet message="Preparing"/>
</target>

<target name="build-app" depends="prepare">
    <echo message="Build app"/>
</target>

<target name="build-docs" depends="prepare">
    <echo message="Build docs"/>
</target>
```

When running:

```bash
ant build-app build-docs
```

Ant may execute the `prepare` target twice because each requested target has that dependency. Tasks inside `prepare` are created and executed per target run.

Therefore:

- Do not rely on instance fields to retain state across multiple target invocations.
- Do not store shared build data in mutable static fields.
- If state sharing is needed, use `Project` properties or references with clear conventions.
- If you want to avoid repeated dependency execution, restructure the target graph instead of relying on the task remembering it already ran.

## 12. How Do `perform()` and `execute()` Differ?

In a custom task, the method to override is `execute()`. Ant actually calls `Task.perform()` to run the task; `perform()` wraps configuration/execution and fires build events such as task started and task finished.

Do not override `perform()` for normal business logic. If your task creates or wraps another task and invokes it manually, call `perform()` on that task so Ant processes build events properly, rather than calling `execute()` directly.

Key point:

```text
Ant calls Task.perform()
        |
        +--> ensures task is configured
        |
        +--> fires build events
        |
        +--> calls execute()
        |
        +--> fires completion event, even on error
```

Thus, `execute()` is where task behavior belongs; `perform()` belongs to Ant's lifecycle orchestration mechanism.

## 13. Proper Logging and Error Reporting

Custom tasks should use `log()` instead of writing directly to `System.out` or `System.err`. Ant's log has different levels:

| Level | Constant | Purpose |
|---|---|---|
| Error | `Project.MSG_ERR` | Errors requiring attention |
| Warning | `Project.MSG_WARN` | Warnings |
| Info | `Project.MSG_INFO` | Normal informational output |
| Verbose | `Project.MSG_VERBOSE` | Details when `-verbose` is enabled |
| Debug | `Project.MSG_DEBUG` | Deep diagnostics when `-debug` is enabled |

Example:

```java
log("Starting archive generation", Project.MSG_INFO);
log("Using source directory: " + source, Project.MSG_VERBOSE);
```

When inputs are invalid or the operation cannot complete, throw `BuildException`:

```java
throw new BuildException("Source directory does not exist: " + source,
                         getLocation());
```

If catching an exception from a Java API, wrap the cause and build file location:

```java
try {
    // Perform the operation.
} catch (IOException ex) {
    throw new BuildException("Could not process the input file.", ex, getLocation());
}
```

Never catch an exception, print its stack trace, and let the task return as if it succeeded. Ant must receive a `BuildException` to mark the build as failed and stop dependent steps.

## 14. Common Mistakes in the Task Lifecycle

| Symptom | Cause | Solution |
|---|---|---|
| `getProject()` returns `null` | Called in constructor | Access after Ant attaches the project, typically in `execute()` |
| XML attribute is still `null` in `init` | `init()` runs before setters | Only use `init()` for initialization independent of XML |
| One setter depends on another setter | Assumed fixed setter order | Only store values in setters; validate combinations in `execute()` |
| Nested element lacks attributes when received | Used `addX()` expecting a configured object | Use `addConfiguredX()` if a finished object is needed |
| Task runs again and fields hold unexpected state | Assumed task instance is long-lived or reused | Design per-execution state; use project properties/references if sharing is truly needed |
| Build listeners do not receive expected task events | Called `execute()` directly or overrode `perform()` improperly | Let Ant call `perform()` and override `execute()` |
| Java error is swallowed and build continues | Only logged exception without throwing an Ant error | Wrap errors in `BuildException` |
| Logs appear even in quiet mode | Wrote directly to `System.out` | Use `log()` with an appropriate level |

## 15. Practice Exercises

1. Create a `GreetingTask extends Task` class with a `message` attribute.
2. Override `init()` to log a message at verbose level; do not read `message` in this method.
3. Write `setMessage()` and `execute()` to validate the message and log it.
4. Package the class into a JAR and register it with `<taskdef>`.
5. Run the task from XML with and without the `message` attribute; observe when `BuildException` is thrown.
6. Add a `prefix` attribute, set a default value on the field, and confirm the setter can change it before `execute()`.
7. Create a nested `rule` element and implement `addConfiguredRule()`; verify the child object already has all attributes when the callback runs.
8. Add `addText()` to another custom task and observe the XML text content passed in.
9. Run two targets that depend on a shared target containing a custom task; observe that the target and task may execute multiple times.
10. Throw a `BuildException` with `getLocation()` and inspect Ant's log indicating the build file and error location.

## 16. Custom Task Design Principles

Keep the constructor simple and do not access the project in it. Use `init()` for initialization needed before XML configuration, without reading task attributes at that stage. Setters should only receive and store configuration; nested elements should be received with callbacks matching when the child object needs to be processed. Place full validation and business logic in `execute()`.

When a task fails, throw a `BuildException` with a clear message and build file location. Use `log()` to integrate with Ant's log levels. Do not assume task instances are singletons or that dependency targets run only once. Following this lifecycle order makes custom tasks easier to understand, debug, and align with Ant's execution engine.

## 17. References

- [Apache Ant Manual: Writing Your Own Task](https://ant.apache.org/manual/develop.html)
- [Apache Ant Manual: Tutorial – Writing Tasks](https://ant.apache.org/manual/tutorial-writing-tasks.html)
- [Apache Ant API: Task](https://ant.apache.org/manual/api/org/apache/tools/ant/Task.html)
