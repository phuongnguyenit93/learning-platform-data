# Writing a Java Task Extending `org.apache.tools.ant.Task`

Apache Ant provides many built-in tasks such as `javac`, `copy`, `jar`, `zip`, and `junit`. When a buildfile needs to perform a custom operation that built-in tasks do not directly satisfy, you can extend Ant by writing a Java class and registering it as a new task.

The most basic approach is to create a class that **extends `org.apache.tools.ant.Task`**, override the `execute()` method to perform the work, declare input attributes via setters, and use the `taskdef` task to register an XML name for the class. Once registered, the buildfile can invoke the custom task just like a standard Ant task.

## 1. What Is an Ant Custom Task?

A custom task is a Java class instantiated and invoked by Ant during buildfile execution. This class can read attributes from XML, access project information, write logs, inspect files, call Java APIs, or coordinate with other libraries.

For example, suppose a project wants a task:

```xml
<hello message="Building the application"/>
```

When Ant encounters the `<hello>` element, it needs to know which Java class corresponds to that element. You register the mapping with:

```xml
<taskdef name="hello" classname="com.acme.ant.HelloTask"/>
```

The `com.acme.ant.HelloTask` class extends `Task`. Ant instantiates the class, assigns the attributes written in XML, and then calls `execute()` to perform the work.

Overall workflow:

```mermaid
flowchart TD
    A["Ant reads build.xml"] --> B["Encounters taskdef"]
    B --> C["Registers name hello with HelloTask"]
    C --> D["Encounters <hello> element"]
    D --> E["Ant instantiates HelloTask"]
    E --> F["Calls setters to assign attributes"]
    F --> G["Calls execute()"]
    G --> H["Task runs and logs/outputs result"]
```

Custom tasks are suitable when an operation needs to be reused across multiple targets or multiple projects, needs to integrate a dedicated Java API, or needs to encapsulate complex logic into a readable XML element.

## 2. Role of the `org.apache.tools.ant.Task` Class

`org.apache.tools.ant.Task` is the base class for Ant tasks. By extending this class, a custom task gains useful capabilities from the Ant environment, such as:

- Accessing the `Project` executing the build via `getProject()`.
- Logging messages via `log(...)` at an appropriate level.
- Retrieving the buildfile location via `getLocation()` for contextual error messages.
- Receiving information configured by Ant during the task lifecycle.
- Throwing `BuildException` to inform Ant that the task could not complete.

A minimal task must implement the method:

```java
@Override
public void execute() throws BuildException {
    // Custom task work is performed here.
}
```

`execute()` is the main entry point for task logic. Ant calls this method when it is time to run the task element inside a target. If the operation succeeds, the method returns normally. If an error occurs that prevents the build from continuing properly, the task should throw `BuildException`.

### 2.1. Importing Required Classes

A simple custom task typically uses:

```java
import org.apache.tools.ant.BuildException;
import org.apache.tools.ant.Project;
import org.apache.tools.ant.Task;
```

- `Task`: the base class extended by the custom task.
- `BuildException`: the exception for errors during build execution.
- `Project`: provides log level constants such as `Project.MSG_INFO`, `Project.MSG_WARN`, and `Project.MSG_ERR`.

There is no need to create your own logger just to print simple build messages. Using Ant's `log()` ensures messages obey the Ant process's log level and configuration.

## 3. First Example: Creating `HelloTask`

Create the Java file:

```text
src/custom-task/java/com/acme/ant/HelloTask.java
```

Contents:

```java
package com.acme.ant;

import org.apache.tools.ant.BuildException;
import org.apache.tools.ant.Project;
import org.apache.tools.ant.Task;

public class HelloTask extends Task {

    private String message;

    public void setMessage(String message) {
        this.message = message;
    }

    @Override
    public void execute() throws BuildException {
        if (message == null || message.trim().isEmpty()) {
            throw new BuildException(
                "Attribute 'message' is required.",
                getLocation()
            );
        }

        log(message, Project.MSG_INFO);
    }
}
```

This class has four important parts:

1. `extends Task`: declares that this is a custom Ant task.
2. Field `message`: stores the data received from the XML attribute.
3. `setMessage(String message)`: setter used by Ant to assign the `message` value.
4. `execute()`: validates inputs and logs the message using Ant's API.

### 3.1. Why Is the Setter Named `setMessage`?

Ant uses introspection to map XML attributes to Java setter methods. The attribute:

```xml
<hello message="Building the application"/>
```

maps to the method:

```java
public void setMessage(String message) {
    this.message = message;
}
```

The attribute name `message` corresponds to the JavaBean property `message` and setter `setMessage`. If a buildfile writes `text="..."` while the class only has `setMessage(...)`, Ant does not know how to assign that attribute and reports a task configuration error.

### 3.2. Why Does `execute()` Throw `BuildException`?

If `message` is not provided, the task cannot perform its required work. Throwing `BuildException` tells Ant to mark the task as failed and stop the build flow via the standard error-handling mechanism.

Using the constructor with `getLocation()` associates the error with the task's position in the buildfile. When reading logs, developers can more easily locate the offending XML element.

### 3.3. Logging with `log()`

Tasks can log information at different levels:

```java
log("Starting custom task", Project.MSG_INFO);
log("Optional input was not provided", Project.MSG_WARN);
log("Detailed diagnostic information", Project.MSG_VERBOSE);
```

Commonly used log levels:

| Level | Meaning |
|---|---|
| `Project.MSG_ERR` | Error message |
| `Project.MSG_WARN` | Warning |
| `Project.MSG_INFO` | Normal informational message |
| `Project.MSG_VERBOSE` | More detailed information |
| `Project.MSG_DEBUG` | Deep debugging information |

If an error causes the task to fail, throw `BuildException` instead of just logging a line containing the word `ERROR`. A log line alone does not notify Ant that the task failed.

## 4. Directory Structure for Custom Tasks

You can separate custom task sources and compiled classes from application sources:

```text
hello-ant/
├── build.xml
├── src/
│   └── custom-task/
│       └── java/
│           └── com/acme/ant/
│               └── HelloTask.java
├── build/
│   └── custom-task-classes/
└── src/main/java/
```

In this example:

- `src/custom-task/java`: source code for the Ant extension task.
- `build/custom-task-classes`: compiled classes of the custom task.
- `src/main/java`: regular application source code.

Separating them avoids packaging build-task classes into the application JAR. A custom task is a build-time tool; it is usually not a runtime dependency of the product.

## 5. Compiling a Custom Task Against the Ant API

The `HelloTask` class references `Task`, `BuildException`, and `Project`, so the compiler needs to see the Ant API on the compile classpath.

Ant distributes its core API in `ant.jar`, typically located under `${ant.home}/lib/ant.jar`.

In the buildfile, declare the properties and `Path`:

```xml
<property name="custom.task.src.dir" location="src/custom-task/java"/>
<property name="custom.task.classes.dir" location="build/custom-task-classes"/>

<path id="ant.api.classpath">
    <pathelement location="${ant.home}/lib/ant.jar"/>
</path>
```

Then create the compilation target:

```xml
<target name="compile-custom-task">
    <mkdir dir="${custom.task.classes.dir}"/>

    <javac srcdir="${custom.task.src.dir}"
           destdir="${custom.task.classes.dir}"
           encoding="UTF-8"
           includeantruntime="false">
        <classpath refid="ant.api.classpath"/>
    </javac>
</target>
```

`includeantruntime="false"` makes the buildfile explicitly declare the libraries needed by the compiler instead of relying on Ant automatically adding its runtime classpath. Here, the Ant API is explicitly added via `ant.api.classpath`.

If an external library is used in the custom task, add that JAR to both the compile classpath and the classpath when Ant loads the task. Adding it only at compile time without supplying it at runtime allows the task to compile, but it will fail when Ant instantiates or executes the task.

### 5.1. Checking the Ant API Location

Ant normally provides the `ant.home` property when started via the standard launcher. You can print it to check:

```xml
<target name="show-ant-home">
    <echo message="Ant home: ${ant.home}"/>
</target>
```

If the Ant runtime environment does not provide `ant.home` as expected, check how Ant is installed and launched. You can configure the Ant API path separately per environment, but avoid hardcoding personal user directory paths on one machine.

## 6. Registering the Task with `taskdef`

Once the class has been compiled, you must register the XML task name with the Java class. Ant uses the `taskdef` task for this.

Example:

```xml
<taskdef name="hello"
         classname="com.acme.ant.HelloTask"
         classpath="build/custom-task-classes"/>
```

Meaning:

- `name="hello"`: the XML element name the buildfile will use.
- `classname="com.acme.ant.HelloTask"`: the fully qualified name of the Java class.
- `classpath`: the location containing compiled classes and the libraries needed to load the task.

Once registered, you can call:

```xml
<hello message="Building the application"/>
```

The task name is chosen by the buildfile; it does not have to match the Java class name. For instance, you can register `name="say"` for `com.acme.ant.HelloTask`, then invoke `<say .../>`.

### 6.1. Using `classpathref`

When a task requires multiple libraries or is used in multiple places, declare a `Path` with an `id`:

```xml
<path id="custom.task.classpath">
    <pathelement location="build/custom-task-classes"/>
    <pathelement location="lib/custom-task/helper-library.jar"/>
</path>

<taskdef name="hello"
         classname="com.acme.ant.HelloTask"
         classpathref="custom.task.classpath"/>
```

`classpathref` references the declared `Path`. This approach is easier to maintain when the task has many dependencies.

The Ant API is typically already present in the task's parent classloader because Ant itself is running. However, if the custom task needs external libraries, those JARs must be on the classpath used by `taskdef` or supplied via an appropriate loader mechanism.

## 7. Registering at the Project Level or Inside a Target?

There are two common approaches.

### 7.1. Project-Level Registration

If the custom task is already compiled beforehand, `taskdef` can be placed outside targets:

```xml
<project name="custom-task-demo" default="run">

    <taskdef name="hello"
             classname="com.acme.ant.HelloTask"
             classpath="build/custom-task-classes"/>

    <target name="run">
        <hello message="Hello from Ant"/>
    </target>

</project>
```

Ant registers the task while processing the project configuration. The task class must be available before the buildfile is loaded. If the class directory does not yet exist, `taskdef` cannot load the class.

This approach fits when the custom task is built and installed as a separate tool, or when the task's classes were produced in an earlier step.

### 7.2. Compiling and Registering in the Same Build

If the buildfile compiles the custom task code itself, you cannot place a `taskdef` at the top of the project to load classes that have not yet been created. Instead, place `taskdef` inside a target, after the compilation step and before the task invocation:

```xml
<target name="run-custom-task" depends="compile-custom-task">
    <taskdef name="hello"
             classname="com.acme.ant.HelloTask"
             classpath="${custom.task.classes.dir}"/>

    <hello message="Hello from a task compiled in this build"/>
</target>
```

In this target:

1. The `compile-custom-task` dependency runs first.
2. `taskdef` loads the class from the output directory.
3. The `<hello>` element executes after the task name has been registered.

This is a convenient way to build and test a custom task within the same project.

## 8. Complete Buildfile for `HelloTask`

The following example combines properties, class compilation, `taskdef`, and an execution target:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="custom-task-demo" default="run-custom-task" basedir=".">

    <property name="custom.task.src.dir" location="src/custom-task/java"/>
    <property name="custom.task.classes.dir" location="build/custom-task-classes"/>

    <path id="ant.api.classpath">
        <pathelement location="${ant.home}/lib/ant.jar"/>
    </path>

    <target name="clean">
        <delete dir="build" quiet="true"/>
    </target>

    <target name="compile-custom-task">
        <mkdir dir="${custom.task.classes.dir}"/>

        <javac srcdir="${custom.task.src.dir}"
               destdir="${custom.task.classes.dir}"
               encoding="UTF-8"
               includeantruntime="false">
            <classpath refid="ant.api.classpath"/>
        </javac>
    </target>

    <target name="run-custom-task" depends="compile-custom-task">
        <taskdef name="hello"
                 classname="com.acme.ant.HelloTask"
                 classpath="${custom.task.classes.dir}"/>

        <hello message="Custom task is running"/>
    </target>

</project>
```

Run:

```bash
ant run-custom-task
```

Ant compiles `HelloTask.java`, registers the `hello` task, and then calls `execute()`. The log will show `Custom task is running`.

You can run from scratch:

```bash
ant clean run-custom-task
```

The `clean` target removes old output; the compile target regenerates the classes before the task is registered.

## 9. Receiving XML Attributes via Setters

A custom task can declare multiple attributes. Each attribute maps to a corresponding setter.

Example of a task accepting `message`, `prefix`, and `uppercase`:

```java
package com.acme.ant;

import org.apache.tools.ant.BuildException;
import org.apache.tools.ant.Project;
import org.apache.tools.ant.Task;

public class GreetingTask extends Task {

    private String message;
    private String prefix = "INFO";
    private boolean uppercase;

    public void setMessage(String message) {
        this.message = message;
    }

    public void setPrefix(String prefix) {
        this.prefix = prefix;
    }

    public void setUppercase(boolean uppercase) {
        this.uppercase = uppercase;
    }

    @Override
    public void execute() throws BuildException {
        if (message == null || message.trim().isEmpty()) {
            throw new BuildException("The message attribute is required.", getLocation());
        }

        String output = message;
        if (uppercase) {
            output = output.toUpperCase();
        }

        log("[" + prefix + "] " + output, Project.MSG_INFO);
    }
}
```

Usage in a buildfile:

```xml
<taskdef name="greeting"
         classname="com.acme.ant.GreetingTask"
         classpath="build/custom-task-classes"/>

<target name="demo">
    <greeting message="Preparing release"
              prefix="BUILD"
              uppercase="true"/>
</target>
```

Ant converts the text value `true` into a boolean for `setUppercase(boolean)`. Primitive types and several Ant-supported types can be converted when calling setters; for complex types or data needing custom validation, define a clear task API and validate inside `execute()`.

### 9.1. Default Values and Required Attributes

An attribute can have a default value in Java:

```java
private String prefix = "INFO";
```

If the buildfile omits `prefix`, the task uses `INFO`. For required attributes, check them inside `execute()` and throw a `BuildException` with a clear message.

Do not rely on setters always being called. If an attribute is omitted in XML, the corresponding setter is not invoked and the field retains its initialized value.

### 9.2. Validating Inputs in the Setter or in `execute`?

Simple format checks can be done directly in a setter, but checks that depend on multiple attributes or on the filesystem are usually better suited for `execute()`.

For example, if `message` only needs to be a non-empty string, it can be validated during `execute`. If a task has `source` and `destination`, both must be checked together before performing the operation.

## 10. Using `Project` and `log` in a Custom Task

Tasks execute within the context of an Ant project. You can access the current project:

```java
Project project = getProject();
String projectName = project.getName();
log("Project: " + projectName, Project.MSG_INFO);
```

`Project` provides build-related information and APIs, such as defined properties:

```java
String environment = getProject().getProperty("environment");
```

If a property might be missing, check for `null` before using it:

```java
String environment = getProject().getProperty("environment");
if (environment == null) {
    environment = "development";
}
```

Do not arbitrarily mutate global properties from a custom task unless the buildfile intends for that to happen. Design clearly whether a task only reads configuration or is meant to update project state.

### 10.1. Choosing the Appropriate Log Level

Normal information:

```java
log("Starting validation", Project.MSG_INFO);
```

Warning that does not fail the task:

```java
log("Optional report was not configured", Project.MSG_WARN);
```

Information only needed when running verbose:

```java
log("Resolved input directory: " + inputDir, Project.MSG_VERBOSE);
```

Error that prevents continuing:

```java
throw new BuildException("Input directory does not exist.", getLocation());
```

Avoid excessive logging inside a loop processing thousands of files. You can log a summary and only log details when the user enables verbose/debug level.

## 11. Example Task Checking an Input File

Custom tasks do more than print messages. They can perform real Java operations. The following example accepts a file path and checks that the file exists, is a regular file, and is readable.

```java
package com.acme.ant;

import java.io.File;

import org.apache.tools.ant.BuildException;
import org.apache.tools.ant.Project;
import org.apache.tools.ant.Task;

public class CheckInputTask extends Task {

    private File file;

    public void setFile(File file) {
        this.file = file;
    }

    @Override
    public void execute() throws BuildException {
        if (file == null) {
            throw new BuildException("Attribute 'file' is required.", getLocation());
        }

        if (!file.exists()) {
            throw new BuildException("Input file does not exist: " + file, getLocation());
        }

        if (!file.isFile()) {
            throw new BuildException("Input path is not a regular file: " + file, getLocation());
        }

        if (!file.canRead()) {
            throw new BuildException("Input file is not readable: " + file, getLocation());
        }

        log("Input file is ready: " + file.getAbsolutePath(), Project.MSG_INFO);
    }
}
```

Usage:

```xml
<taskdef name="checkinput"
         classname="com.acme.ant.CheckInputTask"
         classpath="build/custom-task-classes"/>

<target name="verify-input">
    <checkinput file="src/main/resources/application.properties"/>
</target>
```

When a setter accepts a `File` parameter, Ant resolves the path relative to the project context. The task checks the file state in `execute()` and reports errors with the buildfile location if the input is invalid.

This is a simple file-checking example. If a task needs to process multiple files using includes/excludes, consider using a nested `FileSet` or leveraging existing Ant tasks instead of reimplementing file scanning logic.

## 12. Error and Exception Handling

Tasks should distinguish between input errors, operational business errors, and technical errors from external libraries.

Example:

```java
try {
    performOperation();
} catch (IOException ex) {
    throw new BuildException("Unable to process the input file.", ex, getLocation());
}
```

The `BuildException` constructor can preserve the original cause (`cause`) so logs can provide a stack trace when needed. Do not catch all `Exception`s only to log a generic message and continue as if the task succeeded.

Useful guidelines:

- Validate required attributes before performing operations.
- Include filenames, paths, or relevant input details in error messages.
- Use `getLocation()` to associate errors with the task's location in the buildfile.
- Preserve the original exception when wrapping external API errors into `BuildException`.
- Do not swallow errors by merely calling `log()` and returning.
- Never allow stack traces or messages to expose sensitive information such as tokens or passwords.

## 13. Adding External Libraries to a Custom Task

A custom task may need a Java library outside Ant, such as a JSON library. In that case, the JAR must be present at both stages:

1. **Compile time:** the compiler needs the library's classes to compile the custom task source.
2. **Task loading/runtime:** Ant needs the library when loading or executing the custom task.

Declaring `Path`s:

```xml
<path id="custom.task.compile.classpath">
    <pathelement location="${ant.home}/lib/ant.jar"/>
    <pathelement location="lib/custom-task/json-library.jar"/>
</path>

<path id="custom.task.runtime.classpath">
    <pathelement location="build/custom-task-classes"/>
    <pathelement location="lib/custom-task/json-library.jar"/>
</path>
```

Using the compile classpath:

```xml
<javac srcdir="${custom.task.src.dir}"
       destdir="${custom.task.classes.dir}"
       includeantruntime="false">
    <classpath refid="custom.task.compile.classpath"/>
</javac>
```

Registering the task with the runtime classpath:

```xml
<taskdef name="jsoncheck"
         classname="com.acme.ant.JsonCheckTask"
         classpathref="custom.task.runtime.classpath"/>
```

If the JAR is missing at compile time, `javac` may report `package ... does not exist` or `cannot find symbol`. If the JAR is missing at runtime, `taskdef` or task execution may fail with `ClassNotFoundException` or `NoClassDefFoundError`.

Do not habitually put every application JAR onto the custom task's classpath. Declare only the dependencies actually needed by the task to reduce version conflicts and keep the Ant environment stable.

## 14. Registering Multiple Custom Tasks

A project can define multiple task classes. You can use multiple `taskdef` elements:

```xml
<taskdef name="hello"
         classname="com.acme.ant.HelloTask"
         classpathref="custom.task.runtime.classpath"/>

<taskdef name="checkinput"
         classname="com.acme.ant.CheckInputTask"
         classpathref="custom.task.runtime.classpath"/>
```

Then use them in a target:

```xml
<target name="verify-and-report">
    <checkinput file="src/main/resources/application.properties"/>
    <hello message="Input validation completed"/>
</target>
```

If there are many related tasks and you want to distribute them as an Ant library, you can organize them into a separate JAR. Advanced packaging and registration commonly uses `antlib.xml`, which is covered in another topic.

## 15. Packaging Custom Tasks into a JAR and Using antlib

When tasks are used across multiple projects, do not copy `.class` files into each repository. Package the custom tasks into a JAR:

```text
custom-ant-tasks.jar
├── com/acme/ant/HelloTask.class
├── com/acme/ant/CheckInputTask.class
└── com/acme/ant/antlib.xml
```

An `antlib.xml` file can register the tasks:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<antlib>
    <taskdef name="hello" classname="com.acme.ant.HelloTask"/>
    <taskdef name="checkinput" classname="com.acme.ant.CheckInputTask"/>
</antlib>
```

In the buildfile, load the library and namespace:

```xml
<project name="antlib-demo" default="run">

    <typedef resource="com/acme/ant/antlib.xml"
             uri="antlib:com.acme.ant"
             classpath="lib/custom-ant-tasks.jar"/>

    <target name="run">
        <acme:hello xmlns:acme="antlib:com.example.ant"
                    message="Hello from antlib"/>
    </target>

</project>
```

With antlib, tasks are organized under a namespace URI to avoid name collisions with other tasks. The package structure, `antlib.xml` resource location, and classpath must be consistent in the JAR.

If there is only a single task used in a single buildfile, direct `taskdef` is usually simpler. Antlib is suited for distributing a group of tasks as a reusable library.

## 16. Distinguishing `Task` from Other Ant Extension Classes

Ant offers several extension mechanisms. Choosing the right base class keeps the task simpler and more idiomatic:

| Class / Mechanism | When Appropriate |
|---|---|
| `Task` | A standalone operation with attributes and logic inside `execute()` |
| `MatchingTask` | A task needing include/exclude support and file scanning similar to Ant's file tasks |
| `TaskContainer` or nested-element API | A task needing to accept child elements configured in XML |
| `MacroDef` / `MacroInstance` | Reusing a composition of Ant tasks in XML without writing Java |
| `ScriptDef` | Defining a task using a script via a configured engine instead of writing a separate Java class |

For a custom Java operation, extending `Task` is the foundational choice. If you only need to chain existing tasks into a workflow, a macro or target may suffice without writing additional Java code.

## 17. Nested Elements in Custom Tasks

In addition to string-like attributes, a task can accept child elements. This is an advanced feature useful when configuration requires clear structure.

Suppose a buildfile wants to write:

```xml
<messagebundle>
    <message value="Preparing sources"/>
    <message value="Running validation"/>
</messagebundle>
```

The task can provide methods to create or add child objects, such as `createMessage()` or `addConfiguredMessage(...)`. Ant uses introspection to recognize these methods according to nested element conventions.

Simplified example:

```java
public class MessageBundleTask extends Task {

    private final List<String> messages = new ArrayList<>();

    public void addConfiguredMessage(MessageElement element) {
        messages.add(element.getValue());
    }

    @Override
    public void execute() throws BuildException {
        for (String message : messages) {
            log(message, Project.MSG_INFO);
        }
    }
}
```

Child element class:

```java
public class MessageElement {

    private String value;

    public void setValue(String value) {
        this.value = value;
    }

    public String getValue() {
        return value;
    }
}
```

For Ant to recognize the child element type and corresponding method, the class structure, visibility, and method names must follow Ant's nested element rules. For your first task, start with simple setters; only add nested elements when configuration genuinely requires lists or child structures.

## 18. Debugging Custom Tasks

When a task fails to load or run as expected, classify the error by stage.

### 18.1. Java Compilation Errors

Common error message:

```text
package org.apache.tools.ant does not exist
cannot find symbol: class Task
```

The cause is usually that the compile classpath lacks `ant.jar` or the Ant API path is wrong. Check:

- Is `${ant.home}` correct?
- Does `${ant.home}/lib/ant.jar` exist?
- Is that path passed to `<javac>`?
- Is the compiler running under a compatible JDK?

### 18.2. `taskdef` Cannot Find the Class

Example error:

```text
ClassNotFoundException: com.acme.ant.HelloTask
```

Check:

1. Is the package in the source `com.acme.ant`?
2. Is the class name `HelloTask`?
3. Is the output file located at `build/custom-task-classes/com/acme/ant/HelloTask.class`?
4. Does the `taskdef` classpath point to the root directory containing the `com` package?
5. Does `taskdef` run after the compile target?

Do not point the classpath directly at the `.class` file; point it to the root directory of the package tree or the JAR containing the class.

### 18.3. Missing Runtime Dependency

If the task class is found but a library it uses is missing, an error may appear when Ant loads or runs the task. Check the `taskdef` classpath, not just the compile classpath.

### 18.4. Ant Does Not Recognize an XML Attribute

For example, the buildfile has:

```xml
<hello text="Hello"/>
```

but the Java class only has `setMessage(...)`. Ant cannot map `text` to a setter. Either change the XML to:

```xml
<hello message="Hello"/>
```

or provide a corresponding `setText(...)` setter if that is the desired API.

### 18.5. Task Runs but Does Not Fail the Build

If the task only logs:

```java
log("Input is invalid", Project.MSG_ERR);
```

Ant can still continue because the task has not thrown an exception. If that condition is a real error, use:

```java
throw new BuildException("Input is invalid.", getLocation());
```

## 19. Design Mistakes to Avoid

- **Putting main logic in the constructor:** Ant has not finished configuring the task when the constructor runs. Keep the constructor lightweight and do the work in `execute()`.
- **Failing to validate required attributes:** the task may run with `null` data and produce confusing errors deep inside execution.
- **Only logging errors without throwing an exception:** the build may be marked successful even though the operation failed.
- **Using personal machine absolute paths:** the task will not work on CI or other machines.
- **Bundling the Ant API into the application JAR:** Ant supplies the API in the build environment; do not package `ant.jar` into your product just because a custom task extends `Task`.
- **Forgetting dependencies at `taskdef`:** successful compilation does not guarantee Ant can load the task if runtime libraries are missing.
- **Storing state in shared static variables:** easily causes unpredictable side effects across calls or projects.
- **Overusing custom tasks:** if a combination of built-in tasks or macros solves the problem, a new Java task may make the build harder to maintain.
- **Swallowing the original exception:** loses information needed to diagnose errors.

## 20. Workflow to Create a Custom Task from Scratch

Follow this sequence:

1. Identify the operation the task needs to perform and the inputs it must accept.
2. Create a `public` Java class extending `org.apache.tools.ant.Task`.
3. Declare fields and setters for XML attributes.
4. Override `execute()` to validate inputs and perform the work.
5. Use `log()` to record information; throw `BuildException` when the task fails.
6. Compile the source with the Ant API and required dependencies.
7. Use `taskdef` to map the XML name to the Java class.
8. Invoke the task inside a target and verify logs/results.
9. When reuse across multiple projects is needed, package classes and dependencies into a JAR and consider antlib.

## 21. Useful Commands When Developing Tasks

```bash
# Check Ant version
ant -version

# Inspect Ant environment diagnostics
ant -diagnostics

# List targets with descriptions in the buildfile
ant -p

# Run target with verbose logging
ant -verbose run-custom-task

# Run with deeper debug information
ant -debug run-custom-task
```

`ant -diagnostics` is useful when checking `ant.home`, the Java runtime, and related libraries. `-verbose` or `-debug` lets you observe task loading and execution. When sharing logs, redact any sensitive environment details if present.

## 22. Conclusion

To write a custom Java task for Apache Ant, create a class extending `org.apache.tools.ant.Task`, declare setters for XML attributes, and place execution logic inside `execute()`. The task uses `log()` to record messages at Ant's log levels and throws `BuildException` when unable to complete its work.

After compiling the class against the Ant API, use `taskdef` to register the XML name and Java class. If the task is compiled within the same buildfile, place `taskdef` inside a target after the compile step; if the class already exists, it can be registered at the project level. When the task requires external libraries, provide those dependencies both at compile time and when Ant loads and executes the task.

Custom tasks encapsulate custom Java logic into reusable buildfile elements. Keep the API small, validate inputs clearly, report errors properly, and write a new task only when Ant's built-in tasks or configuration mechanisms cannot meet the requirement.

## References

- [Apache Ant — Writing Your Own Task](https://ant.apache.org/manual/develop.html)
- [Apache Ant — Task Definition](https://ant.apache.org/manual/Tasks/taskdef.html)
- [Apache Ant — Typedef Task](https://ant.apache.org/manual/Tasks/typedef.html)
- [Apache Ant — BuildException API](https://ant.apache.org/manual/api/org/apache/tools/ant/BuildException.html)
- [Apache Ant — Task API](https://ant.apache.org/manual/api/org/apache/tools/ant/Task.html)
