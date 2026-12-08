# Accessing `Project`, Properties, References, and Error Locations in Custom Tasks

When writing a custom task for Apache Ant, the task's Java class does not operate in isolation. Ant instantiates the task object, attaches it to the current build project, passes the attributes declared in XML, and then invokes the execute method. Through this context, a custom task can read shared configuration, retrieve data types already declared in the build file, and report errors at the exact location where the task was called.

The core APIs center on three concepts:

- **`Project`:** represents the running build project, providing properties, references, logging, and configuration details.
- **Properties and references:** properties store string configuration values; references point to Ant objects such as `Path`, `FileSet`, or other data types.
- **`Location`:** stores the position in the build file so error messages point to the problematic XML line.

Custom tasks typically extend `org.apache.tools.ant.Task`. The `Task` class extends `ProjectComponent`, so a task can call `getProject()`, `getLocation()`, and `log(...)` without creating a new project itself.

After this lesson, you will be able to:

- Understand how Ant attaches `Project` and `Location` to a custom task.
- Read properties via `Project.getProperty()` and handle undefined values.
- Create new properties via `Project.setNewProperty()`.
- Read references via `Project.getReference()` and verify object types.
- Work with `Path` and references declared in a build file.
- Log messages at appropriate levels.
- Throw `BuildException` with a task location for useful error reporting.
- Organize custom tasks to be reusable and easy to test.

## 1. Execution Context of a Custom Task

A custom task is a Java class that Ant can instantiate from a build file. For example, a build file calls:

```xml
<project name="custom-task-demo" default="run">
    <taskdef name="helloTask"
             classname="com.example.ant.HelloTask"
             classpath="build/custom-tasks.jar" />

    <target name="run">
        <helloTask />
    </target>
</project>
```

When Ant processes the `<helloTask>` element, it follows these general steps:

1. Look up the task definition registered via `taskdef`.
2. Instantiate a `HelloTask` object.
3. Attach the current project and XML position information to the task object.
4. Read XML attributes and invoke the corresponding setters on the task.
5. Configure nested elements if declared by the task.
6. Call `execute()` when the target runs.

Because Ant attaches the context before calling `execute()`, the task can obtain the current project with `getProject()` and its build file position with `getLocation()`.

### 1.1. Extending `Task`

A basic custom task class typically looks like:

```java
package com.example.ant;

import org.apache.tools.ant.BuildException;
import org.apache.tools.ant.Task;

public class HelloTask extends Task {
    @Override
    public void execute() throws BuildException {
        log("Hello from a custom Ant task");
    }
}
```

`Task` provides core capabilities:

- Binding to the running `Project`.
- Retrieving the `Location` of the task element in the build file.
- Logging at Ant log levels.
- Accessing metadata such as task name and owning target.
- Providing the execution lifecycle invoked by Ant.

There is no need to create `new Project()` in a normal custom task. Doing so creates a detached project that lacks the properties, references, and configuration declared by the user in the active build file.

### 1.2. `ProjectComponent` and `Task`

`Task` extends `ProjectComponent`. Common context methods are defined on this base class or inherited by tasks:

| API | Purpose |
|---|---|
| `getProject()` | Retrieve the `Project` attached by Ant to the task. |
| `getLocation()` | Retrieve the task's position in the build file. |
| `log(String)` | Log a message at the default info level. |
| `log(String, int)` | Log a message at the specified log level. |
| `getTaskName()` | Retrieve the task name declared or registered in Ant. |
| `getOwningTarget()` | Retrieve the target that owns the task. |

These APIs allow a custom task to operate within the active build context instead of having to receive every piece of information via XML attributes.

## 2. Accessing `Project` with `getProject()`

`getProject()` returns the `org.apache.tools.ant.Project` object bound to the task. `Project` is the central manager of a build's state, including properties, references, targets, listeners, base directory, and various services.

Example reading the project name and base directory:

```java
package com.example.ant;

import org.apache.tools.ant.BuildException;
import org.apache.tools.ant.Project;
import org.apache.tools.ant.Task;

public class ProjectInfoTask extends Task {
    @Override
    public void execute() throws BuildException {
        Project project = getProject();

        if (project == null) {
            throw new BuildException(
                "The task is not attached to an Ant Project",
                getLocation()
            );
        }

        log("Project name: " + project.getName());
        log("Base directory: " + project.getBaseDir());
    }
}
```

When a task is invoked by Ant from a build file, `getProject()` is normally populated. Checking for `null` is still helpful if the class is instantiated directly in a Java program or in a unit test without being attached to a project.

### 2.1. Information Commonly Retrieved from `Project`

Useful methods:

| Method | Meaning |
|---|---|
| `getName()` | Project name declared on the `<project>` element. |
| `getBaseDir()` | Project base directory. |
| `getProperty(name)` | Read a property value by name. |
| `getUserProperty(name)` | Read a user property, typically passed from the command line or high-level configuration. |
| `getReference(id)` | Retrieve an object registered under a reference ID. |
| `addReference(id, value)` | Register an object under a reference ID. |
| `replaceProperties(text)` | Expand resolvable `${...}` property expressions in a string. |
| `resolveFile(path)` | Resolve a path relative to the project's base directory. |

Do not pull the entire project state if a task only needs a single value. Accessing by property name or reference ID keeps the task's contract clear and easy to test.

### 2.2. Do Not Create Another Project to Read Configuration

The following code is usually not what was intended:

```java
Project project = new Project();
String version = project.getProperty("release.version");
```

A newly constructed `Project` does not automatically inherit properties declared in the running build file, so `version` may be `null`.

In a custom task, use:

```java
Project project = getProject();
String version = project.getProperty("release.version");
```

This is the project Ant configured for the task.

## 3. Reading Properties in a Custom Task

Ant properties are commonly used to store string configuration such as versions, paths, environment names, or feature flags.

Build file:

```xml
<project name="property-demo" default="run">
    <property name="release.version" value="2.3.0" />
    <property name="deploy.environment" value="staging" />

    <target name="run">
        <projectInfo propertyName="release.version" />
    </target>
</project>
```

A custom task can accept a property name via a setter and read its value in `execute()`:

```java
package com.example.ant;

import org.apache.tools.ant.BuildException;
import org.apache.tools.ant.Project;
import org.apache.tools.ant.Task;

public class ProjectInfoTask extends Task {
    private String propertyName;

    public void setPropertyName(String propertyName) {
        this.propertyName = propertyName;
    }

    @Override
    public void execute() throws BuildException {
        if (propertyName == null || propertyName.trim().isEmpty()) {
            throw new BuildException(
                "Attribute 'propertyName' is required",
                getLocation()
            );
        }

        Project project = getProject();
        String value = project.getProperty(propertyName);

        if (value == null) {
            log("Property '" + propertyName + "' is not defined",
                Project.MSG_WARN);
            return;
        }

        log(propertyName + " = " + value);
    }
}
```

Ant maps the XML attribute `propertyName` to `setPropertyName(...)`. The setter only stores the property name; reading the value happens when the task runs.

### 3.1. What Does `getProperty()` Return?

```java
String value = getProject().getProperty("release.version");
```

- If the property exists, the method returns its value as a `String`.
- If the property has not been declared, the method returns `null`.
- Property values are not automatically converted to other Java types. If a number or boolean is needed, the task must validate and parse the string.

Example reading a number:

```java
String raw = getProject().getProperty("retry.count");

if (raw == null) {
    throw new BuildException("Property retry.count is required", getLocation());
}

final int retryCount;
try {
    retryCount = Integer.parseInt(raw.trim());
} catch (NumberFormatException ex) {
    throw new BuildException(
        "Property retry.count must be an integer: " + raw,
        ex,
        getLocation()
    );
}
```

Do not call `Integer.parseInt()` directly on a value that could be `null` or invalid without error handling. Custom tasks should clearly report the property name and the rejected value.

### 3.2. Distinguishing Regular Properties and User Properties

Ant supports multiple property sources. For example:

```bash
ant -Drelease.version=2.4.0 package
```

A value passed with `-D` is a user property. Inside a custom task:

```java
Project project = getProject();

String version = project.getProperty("release.version");
String userVersion = project.getUserProperty("release.version");
```

`getProperty()` reads the effective property value. `getUserProperty()` only returns a value if that name was set as a user property. If a property was declared in the build file rather than as a user property, `getUserProperty()` may return `null` while `getProperty()` still has a value.

In most custom tasks, `getProperty()` is the appropriate API to obtain the active configuration value. Only use `getUserProperty()` when the task specifically needs to distinguish externally supplied values from defaults in the build file.

### 3.3. Ant Properties Are Immutable

The `<property>` task and the `Project.setNewProperty()` API follow Ant's standard property rule: once a property is set, subsequent attempts do not overwrite it.

Example:

```xml
<property name="release.version" value="1.0.0" />
<property name="release.version" value="2.0.0" />
```

The first value remains in effect. This lets a build receive configuration from the command line and preserve that configuration throughout the run.

Therefore, custom tasks should not use properties like mutable variables that change repeatedly. If you need to store state that updates during the build, use a reference or internal task state. If you need to export a build result as a new property, use `setNewProperty()` and choose an unused name.

## 4. Creating New Properties with `setNewProperty()`

A custom task can publish results for subsequent tasks by setting a new property on the project:

```java
Project project = getProject();
project.setNewProperty("build.summary", "module=core;status=ready");
```

Afterward, the build file can use:

```xml
<inspectBuild />
<echo message="${build.summary}" />
```

`setNewProperty(name, value)` only sets the property if that name does not already have a value. If the property was already set from the command line or an earlier task, the old value is preserved.

### 4.1. Example Task Reading and Exporting a Property

```java
package com.example.ant;

import org.apache.tools.ant.BuildException;
import org.apache.tools.ant.Project;
import org.apache.tools.ant.Task;

public class BuildLabelTask extends Task {
    private String sourceProperty;
    private String resultProperty;

    public void setSourceProperty(String sourceProperty) {
        this.sourceProperty = sourceProperty;
    }

    public void setResultProperty(String resultProperty) {
        this.resultProperty = resultProperty;
    }

    @Override
    public void execute() throws BuildException {
        if (sourceProperty == null || resultProperty == null) {
            throw new BuildException(
                "sourceProperty and resultProperty are required",
                getLocation()
            );
        }

        Project project = getProject();
        String sourceValue = project.getProperty(sourceProperty);

        if (sourceValue == null) {
            throw new BuildException(
                "Property '" + sourceProperty + "' is not defined",
                getLocation()
            );
        }

        String label = "Build: " + sourceValue.trim();
        project.setNewProperty(resultProperty, label);
        log("Created property '" + resultProperty + "'");
    }
}
```

Build file:

```xml
<property name="release.version" value="2.3.0" />

<target name="show-label">
    <buildLabel sourceProperty="release.version"
                resultProperty="build.label" />
    <echo message="${build.label}" />
</target>
```

Log output:

```text
Build: 2.3.0
```

If `build.label` was already set before the task ran, `setNewProperty()` will not replace it. If the task needs to report that the result was not written because the property already existed, it can read the value first with `getProperty()` and handle it according to task policy.

### 4.2. When Not to Export Properties?

Do not push every intermediate result into properties. Properties are suited for configuration strings or small results needed by subsequent tasks. For large datasets, complex element lists, or mutable state, use files, data types, or references.

Properties should also not hold passwords, secret tokens, or sensitive content if they might be printed to logs or expanded in error messages.

## 5. Expanding Properties with `replaceProperties()`

In a build file, Ant typically substitutes `${property.name}` before calling a custom task's setter. For example:

```xml
<echo message="Version: ${release.version}" />
```

A custom task receives the already-expanded value when XML attributes are configured through the standard mechanism.

Sometimes a task receives a string constructed at runtime and needs to expand properties afterward. In that case, it can call:

```java
String expanded = getProject().replaceProperties(
    "release=${release.version};env=${deploy.environment}"
);
```

If the project has those two properties defined, the result contains the resolved values.

Example setter receiving a template:

```java
private String message;

public void setMessage(String message) {
    this.message = message;
}

@Override
public void execute() {
    String expanded = getProject().replaceProperties(message);
    log(expanded);
}
```

Build file:

```xml
<property name="release.version" value="2.3.0" />
<showMessage message="Preparing release ${release.version}" />
```

In this case, Ant has usually already expanded the value before calling the setter. `replaceProperties()` remains useful when a string is constructed by the task or obtained from another source after the configuration phase.

Do not expand a string if `${...}` syntax needs to be preserved for another tool, such as a runtime configuration template. Placeholder substitution must align with the task's goal.

## 6. Accessing References with `Project.getReference()`

Properties hold string values. References store an Ant object that can be shared across multiple tasks. Common examples include `Path`, `FileSet`, `Mapper`, or a data type created by a custom task.

Build file declaring a path:

```xml
<path id="compile.classpath">
    <pathelement location="lib/commons-lang3.jar" />
    <pathelement location="lib/logging-api.jar" />
</path>
```

Custom task retrieving the reference by ID:

```java
Object value = getProject().getReference("compile.classpath");
```

The method returns `Object` because a reference can point to many different data type classes. The task must check for `null` and check the actual type before casting.

### 6.1. Validating a Reference Before Casting

```java
Object value = getProject().getReference("compile.classpath");

if (value == null) {
    throw new BuildException(
        "Reference 'compile.classpath' is not defined",
        getLocation()
    );
}

if (!(value instanceof org.apache.tools.ant.types.Path)) {
    throw new BuildException(
        "Reference 'compile.classpath' must be an Ant Path",
        getLocation()
    );
}

org.apache.tools.ant.types.Path classpath =
    (org.apache.tools.ant.types.Path) value;

log("Compile classpath: " + classpath.toString());
```

Type checking ensures configuration errors are reported with clear messages. Casting directly when the actual reference is not a `Path` throws a `ClassCastException`, producing a less helpful message.

### 6.2. Passing Reference IDs into a Custom Task

Do not hardcode reference names in Java if the task can be reused with different paths. Accept the ID via an XML attribute:

```java
private String pathRef;

public void setPathRef(String pathRef) {
    this.pathRef = pathRef;
}
```

Then:

```java
Object value = getProject().getReference(pathRef);
```

Build file:

```xml
<path id="compile.classpath">
    <pathelement location="lib/commons-lang3.jar" />
</path>

<inspectPath pathRef="compile.classpath" />
```

Ant maps `pathRef` to `setPathRef(...)`. The task can operate on different references without modifying Java code.

## 7. Working with `Path` References

`org.apache.tools.ant.types.Path` is the data type representing a classpath or list of paths as Ant understands it. A `Path` can contain files, directories, other path elements, or references to previously declared paths.

Example build file:

```xml
<path id="compile.classpath">
    <pathelement location="lib/a.jar" />
    <pathelement location="lib/b.jar" />
</path>

<path id="runtime.classpath">
    <pathelement location="build/classes" />
    <path refid="compile.classpath" />
</path>
```

Custom task:

```java
import org.apache.tools.ant.BuildException;
import org.apache.tools.ant.Task;
import org.apache.tools.ant.types.Path;

public class InspectPathTask extends Task {
    private String pathRef;

    public void setPathRef(String pathRef) {
        this.pathRef = pathRef;
    }

    @Override
    public void execute() throws BuildException {
        if (pathRef == null || pathRef.trim().isEmpty()) {
            throw new BuildException("Attribute pathRef is required", getLocation());
        }

        Object reference = getProject().getReference(pathRef);
        if (!(reference instanceof Path)) {
            throw new BuildException(
                "Reference '" + pathRef + "' is missing or is not a Path",
                getLocation()
            );
        }

        Path path = (Path) reference;
        log("Path reference '" + pathRef + "': " + path);
    }
}
```

`Path.toString()` provides the path representation managed by Ant. If you need to iterate through individual entries, `Path` also provides APIs to list path elements; use `Path`'s APIs instead of manually splitting the string by `:` or `;`, since path separators depend on the operating system.

### 7.1. Do Not Assume Every Reference Is a `Path`

A reference ID is simply a name assigned by the build file or a task. The same `getReference()` mechanism can return a `FileSet`, `FileList`, `Mapper`, `Path`, or custom object. Therefore:

- Task documentation must clearly state which reference type it expects.
- Task code must verify the type before using it.
- Error messages should state the ID and the expected type.
- Do not coerce every reference to a string and parse it manually.

## 8. Registering References from a Custom Task

A custom task can also create an object and register it with the project for later tasks to reference.

For example, a task creating a `Path` and registering it under a user-specified ID:

```java
package com.example.ant;

import org.apache.tools.ant.BuildException;
import org.apache.tools.ant.Project;
import org.apache.tools.ant.Task;
import org.apache.tools.ant.types.Path;

public class CreatePathTask extends Task {
    private String id;
    private String location;

    public void setId(String id) {
        this.id = id;
    }

    public void setLocation(String location) {
        this.location = location;
    }

    @Override
    public void execute() throws BuildException {
        if (id == null || id.trim().isEmpty()) {
            throw new BuildException("Attribute id is required", getLocation());
        }
        if (location == null || location.trim().isEmpty()) {
            throw new BuildException("Attribute location is required", getLocation());
        }

        Project project = getProject();
        Path path = new Path(project);
        path.setLocation(project.resolveFile(location));

        if (project.getReference(id) != null) {
            throw new BuildException(
                "Reference '" + id + "' already exists",
                getLocation()
            );
        }

        project.addReference(id, path);
        log("Registered Path reference '" + id + "'");
    }
}
```

A build file can use the reference after the task runs:

```xml
<target name="prepare-path">
    <createPath id="generated.path" location="build/generated" />
    <path id="compile.classpath">
        <path refid="generated.path" />
        <pathelement location="lib/api.jar" />
    </path>
</target>
```

The reference must be created before another task uses it. Because targets execute in order, declare `depends` or invoke the reference-creating task before the consuming task.

### 8.1. Do Not Overwrite References Not Owned by the Task

Reference IDs are part of the interface between tasks. If a custom task overwrites an existing reference, another task might receive a different object than expected.

Best practices:

- Use a dedicated namespace or prefix for references created by the task.
- Check whether the ID already exists before registering.
- Document the object type stored under the reference.
- Avoid mutating shared objects unless there is an explicit contract.

## 9. Error Locations with `getLocation()`

When a custom task detects invalid configuration, the error message should identify the XML element that produced the task. Ant supplies this information via `getLocation()`.

Example:

```java
if (propertyName == null) {
    throw new BuildException(
        "Attribute propertyName is required",
        getLocation()
    );
}
```

If the task was invoked on line 18 of `build.xml`, Ant can display the error linked to the corresponding file and line, rather than printing only a generic message.

### 9.1. `BuildException` with Location

`BuildException` is the exception class Ant uses to represent build failures. You can pass a message and location:

```java
throw new BuildException("Invalid deployment environment", getLocation());
```

If the underlying failure was another exception, preserve the cause:

```java
try {
    int port = Integer.parseInt(rawPort);
} catch (NumberFormatException ex) {
    throw new BuildException(
        "Property server.port must be an integer: " + rawPort,
        ex,
        getLocation()
    );
}
```

Preserving the cause shows users the underlying conversion error, while the location points to where the task was configured.

### 9.2. Why Not Just Throw `IllegalArgumentException`?

The following code works as a regular Java exception:

```java
throw new IllegalArgumentException("Missing property");
```

However, it does not clearly represent a build configuration error and does not automatically attach the task's XML location. For errors caused by how the user configured a custom task, use `BuildException` and pass `getLocation()`.

`IllegalArgumentException` can still be used internally within standalone Java classes. When an exception leaves `execute()`, convert it into a `BuildException` with a clear message and location.

### 9.3. How Does `getLocation()` Differ from a Stack Trace?

- `getLocation()` identifies the position in the build file where the task was declared or configured.
- A stack trace identifies the Java method calls leading to the error.

The two complement each other. For configuration errors, the location lets the user open the exact XML line. For programming or library errors, the stack trace helps developers locate the position in Java code.

## 10. Logging at the Appropriate Level

Custom tasks should use Ant's logging mechanism instead of `System.out.println()` or `System.err.println()`.

Common log levels:

| Level | Constant | When to Use |
|---|---|---|
| Error | `Project.MSG_ERR` | Critical error information. |
| Warning | `Project.MSG_WARN` | Suspicious configuration or a condition that could cause issues. |
| Info | `Project.MSG_INFO` | Normal operational information. |
| Verbose | `Project.MSG_VERBOSE` | Extra details when the user requests more output. |
| Debug | `Project.MSG_DEBUG` | Information for deep troubleshooting. |

Example:

```java
log("Starting custom task", Project.MSG_INFO);
log("Optional property is not set", Project.MSG_WARN);
log("Resolved path: " + path, Project.MSG_VERBOSE);
```

Ant can filter messages based on the log level chosen by the user. Using `System.out` bypasses this mechanism and can make CI logs harder to read.

Do not log sensitive values such as passwords, access tokens, or secret properties. If you need to confirm a secret is configured, log only its presence/absence without printing the value.

## 11. Complete Example: Reading Properties, References, and Reporting Errors with Location

This example brings together the APIs covered so far. The custom task `InspectBuildContext`:

- Accepts the name of a property to read.
- Accepts the ID of a `Path` reference.
- Logs the project, property, and path details.
- Optionally creates a result property.
- Reports errors using `BuildException` attached to `getLocation()`.

### 11.1. Java Code

Create `src/custom/java/com/example/ant/InspectBuildContext.java`:

```java
package com.example.ant;

import org.apache.tools.ant.BuildException;
import org.apache.tools.ant.Project;
import org.apache.tools.ant.Task;
import org.apache.tools.ant.types.Path;

public class InspectBuildContext extends Task {
    private String propertyName;
    private String pathRef;
    private String resultProperty;

    public void setPropertyName(String propertyName) {
        this.propertyName = propertyName;
    }

    public void setPathRef(String pathRef) {
        this.pathRef = pathRef;
    }

    public void setResultProperty(String resultProperty) {
        this.resultProperty = resultProperty;
    }

    @Override
    public void execute() throws BuildException {
        Project project = getProject();
        if (project == null) {
            throw new BuildException(
                "Task is not attached to an Ant Project",
                getLocation()
            );
        }

        if (propertyName == null || propertyName.trim().isEmpty()) {
            throw new BuildException(
                "Attribute propertyName is required",
                getLocation()
            );
        }

        if (pathRef == null || pathRef.trim().isEmpty()) {
            throw new BuildException(
                "Attribute pathRef is required",
                getLocation()
            );
        }

        String value = project.getProperty(propertyName);
        if (value == null) {
            throw new BuildException(
                "Property '" + propertyName + "' is not defined",
                getLocation()
            );
        }

        Object reference = project.getReference(pathRef);
        if (reference == null) {
            throw new BuildException(
                "Reference '" + pathRef + "' is not defined",
                getLocation()
            );
        }

        if (!(reference instanceof Path)) {
            throw new BuildException(
                "Reference '" + pathRef + "' must be an Ant Path",
                getLocation()
            );
        }

        Path path = (Path) reference;
        String summary = "project=" + project.getName()
            + "; property=" + propertyName + "=" + value
            + "; path=" + path;

        log("Project: " + project.getName(), Project.MSG_INFO);
        log("Property: " + propertyName + "=" + value, Project.MSG_INFO);
        log("Reference: " + pathRef + "=" + path, Project.MSG_VERBOSE);

        if (resultProperty != null && !resultProperty.trim().isEmpty()) {
            project.setNewProperty(resultProperty, summary);
        }
    }
}
```

### 11.2. Build File

```xml
<project name="inspect-context-demo" default="run" basedir=".">
    <property name="release.version" value="2.3.0" />
    <property name="build.environment" value="development" />

    <path id="compile.classpath">
        <pathelement location="lib/commons-lang3.jar" />
        <pathelement location="lib/logging-api.jar" />
    </path>

    <taskdef name="inspectBuildContext"
             classname="com.example.ant.InspectBuildContext"
             classpath="build/custom-tasks.jar" />

    <target name="run">
        <inspectBuildContext propertyName="release.version"
                             pathRef="compile.classpath"
                             resultProperty="build.context.summary" />

        <echo message="${build.context.summary}" />
    </target>
</project>
```

When target `run` executes, Ant passes the current project to the task. The task reads `release.version`, retrieves `compile.classpath` by reference ID, verifies it is a `Path`, writes logs, and exports `build.context.summary` for the `<echo>` task to use.

### 11.3. Compiling and Packaging the Custom Task

The custom task must be compiled with `ant.jar` on the classpath because the class uses `Task`, `Project`, `BuildException`, and `Path`.

Example commands on a Unix-like environment, assuming `ANT_HOME` is set:

```bash
mkdir -p build/custom-classes
javac -cp "$ANT_HOME/lib/ant.jar" \
      -d build/custom-classes \
      src/custom/java/com/example/ant/InspectBuildContext.java
jar cf build/custom-tasks.jar -C build/custom-classes .
```

On Windows, use the corresponding `ant.jar` path in the Ant installation directory, such as `%ANT_HOME%\lib\ant.jar`, and command syntax suitable for Command Prompt or PowerShell.

When running the build file, Ant already has its own core classes on the classpath. The custom task JAR only needs to be provided via `taskdef` along with any additional dependencies the task actually uses.

## 12. Error Handling in Custom Tasks

Custom tasks should distinguish configuration errors, input data errors, and system errors.

### 12.1. Build File Configuration Errors

Examples:

- Missing required attribute.
- Required property not declared.
- Reference ID does not exist.
- Reference has the wrong type.
- Invalid numeric or boolean value.

For these errors, use `BuildException` and `getLocation()` so the user knows which task element caused the error.

```java
if (pathRef == null) {
    throw new BuildException("Attribute pathRef is required", getLocation());
}
```

### 12.2. I/O or Library Errors

If a custom task reads files or calls an API that can throw an exception, preserve the original cause:

```java
try {
    // Perform I/O operation.
} catch (java.io.IOException ex) {
    throw new BuildException(
        "Unable to read the configured input file",
        ex,
        getLocation()
    );
}
```

Do not catch `Exception`, log a single line, and continue as if the task succeeded. That can cause downstream targets to operate on incomplete output.

### 12.3. Non-Failing Warnings

If a condition is optional, you can log a warning:

```java
if (optionalValue == null) {
    log("Optional property is not set; using the default behavior",
        Project.MSG_WARN);
}
```

Only use warnings when the task genuinely has a valid way to proceed. If missing configuration prevents a correct result, throw `BuildException`.

## 13. Notes on Task Lifecycle and Reusability

Ant configures a task object and then calls `execute()`. In some situations, the same instance can be reused or reconfigured in ways where a task should not assume its state is always fresh.

Useful principles:

- Store setter values in simple fields; validate them inside `execute()`.
- Do not retain a `Project` from one build run in a static variable.
- Do not share mutable state between unrelated tasks.
- Reinitialize temporary data at the appropriate moment.
- Do not perform heavy work inside setters; setters should primarily store configuration.
- Do not depend on the order in which Ant calls setters.
- Report errors with clear messages and locations.

If a task needs to support repeated configuration on the same instance or complex nested elements, review appropriate lifecycle hooks such as `init()` or `execute()` and how Ant creates/configures tasks. For simple custom tasks, placing primary processing in `execute()` is usually clearest.

## 14. Testing Custom Tasks

Because custom tasks depend on `Project`, unit tests can create an Ant project, attach it to the task, and call `execute()`.

Illustrative example:

```java
import org.apache.tools.ant.Project;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class BuildLabelTaskTest {
    @Test
    void readsProjectPropertyAndCreatesResult() {
        Project project = new Project();
        project.init();
        project.setNewProperty("release.version", "2.3.0");

        BuildLabelTask task = new BuildLabelTask();
        task.setProject(project);
        task.setSourceProperty("release.version");
        task.setResultProperty("build.label");

        task.execute();

        assertEquals("Build: 2.3.0", project.getProperty("build.label"));
    }
}
```

In the test, `setProject(project)` simulates Ant attaching the project context. If the task requires a specific location, you can configure a location via the corresponding API in tests or verify error messages appropriately.

At a minimum, test these scenarios:

- Property exists and has a valid value.
- Property is not declared.
- Reference exists and has the right type.
- Reference does not exist.
- Reference exists but has the wrong type.
- Required attribute is left blank.
- Result property already exists before the task runs.

In addition to unit tests, have a sample build file run the task via real Ant to verify that `taskdef`, setter mapping, property expansion, and locations work in an actual execution context.

## 15. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `getProject()` returns `null` | Task was instantiated directly in Java without calling `setProject()`. | Run the task via Ant or attach a `Project` in tests. |
| `getProperty()` returns `null` | Wrong name or property was not declared before the task ran. | Check property spelling and target/task execution order. |
| Property value unchanged after `setNewProperty()` | Property was already set earlier; Ant properties are immutable. | Use a new property name or choose a different state storage mechanism. |
| `getUserProperty()` returns `null` while `getProperty()` has a value | Property was set in the build file, not as a user property. | Use `getProperty()` if you only need the effective value. |
| `getReference()` returns `null` | ID not yet declared or task ran before the reference-creating step. | Check `id`, `refid`, and dependencies between targets. |
| `ClassCastException` when reading a reference | Actual reference is not the type the task assumed. | Check `instanceof` and report the expected type via `BuildException`. |
| Task cannot find property in a sub-build | Sub-project has a separate context or property was not passed down. | Pass the property via nested `<property>` or appropriate inheritance settings. |
| Error does not indicate build file line | Exception thrown without `getLocation()`. | Use a `BuildException` constructor taking a location. |
| Logs do not respect Ant log levels | Used `System.out.println()` or `System.err.println()`. | Use `log(message, Project.MSG_...)`. |
| `${...}` property placeholder remains unexpanded | Property does not exist or string was not expanded at the appropriate stage. | Verify the name and use `replaceProperties()` when dynamic expansion is needed. |
| Custom task overwrites another task's reference | Shared ID or failed to check whether reference already existed. | Use namespaced IDs and check before calling `addReference()`. |

## 16. Practice Exercise

Create a custom task named `InspectBuildContext` with the following requirements:

1. Extend `org.apache.tools.ant.Task`.
2. Accept a `propertyName` attribute specifying which property to read.
3. Accept a `pathRef` attribute specifying which reference to retrieve.
4. Accept an optional `resultProperty` attribute to output a summary string.
5. Use `getProject()` to retrieve the current project.
6. Read the property with `Project.getProperty()` and report an error if the required property does not exist.
7. Read the reference with `Project.getReference()` and confirm the object is a `Path`.
8. Log the project name, property value, and path using `log()`.
9. If `resultProperty` is set, call `setNewProperty()` to output the result.
10. All configuration errors must use `BuildException` with `getLocation()`.

Test build file:

```xml
<project name="custom-task-lab" default="run" basedir=".">
    <property name="app.version" value="1.5.0" />

    <path id="app.classpath">
        <pathelement location="lib/example.jar" />
    </path>

    <taskdef name="inspectBuildContext"
             classname="com.example.ant.InspectBuildContext"
             classpath="build/custom-tasks.jar" />

    <target name="run">
        <inspectBuildContext propertyName="app.version"
                             pathRef="app.classpath"
                             resultProperty="context.summary" />
        <echo message="${context.summary}" />
    </target>
</project>
```

After a successful run, test these cases:

- Change `propertyName` to an undeclared name.
- Change `pathRef` to a nonexistent ID.
- Reference an object that is not a `Path`.
- Omit `propertyName` or `pathRef`.
- Declare `context.summary` before the task runs and observe property immutability.
- Invoke the task from another target and check the location in the error message.

### Self-Check Questions

1. Why do custom tasks typically extend `Task`?
2. What object does `getProject()` return?
3. What does `Project.getProperty()` return when a property has not been declared?
4. What is the difference between `getProperty()` and `getUserProperty()`?
5. Why does `setNewProperty()` not overwrite an existing value?
6. What return type does `Project.getReference()` have?
7. Why is an `instanceof` check needed before casting a reference to `Path`?
8. What information does `getLocation()` provide?
9. Why throw `BuildException` instead of just `IllegalArgumentException` for task configuration errors?
10. Why should a custom task use `log()` instead of `System.out.println()`?

### Suggested Answers

- `Task` provides the execution lifecycle and Ant context such as project, location, and logging.
- The `Project` attached by Ant to the running task.
- `null`.
- `getProperty()` retrieves the effective property value; `getUserProperty()` only retrieves values set as user properties.
- Standard Ant properties are immutable once set; `setNewProperty()` sets a value only if the name has no value yet.
- `Object`, because references can hold many kinds of data types.
- To prevent `ClassCastException` and report a clear configuration error.
- The position of the task element in the build file, usually including filename and line number.
- `BuildException` represents a build failure and can carry the task's location.
- `log()` respects Ant's log levels and logging framework, making it suitable for terminals and CI.

## Conclusion

Custom tasks can use `getProject()` to access the current project, read properties with `getProperty()`, create new outputs with `setNewProperty()`, and retrieve shared data types with `getReference()`. Because references return `Object`, tasks must validate types before using them. When configuration is invalid, throw `BuildException` with `getLocation()` so Ant points to the exact build file line. Combining these APIs with `log()` allows custom tasks to integrate seamlessly with Ant, be reused across projects, and simplify diagnostics when builds fail.
