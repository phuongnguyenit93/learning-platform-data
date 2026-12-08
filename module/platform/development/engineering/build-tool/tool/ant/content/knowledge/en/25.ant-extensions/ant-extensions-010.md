# Writing Tasks That Contain Child Tasks with `TaskContainer`

Apache Ant allows a custom-defined task to accept other Ant tasks as child elements. This mechanism is useful when you want to create a task that wraps multiple operations—such as running a sequence of steps in order, adding logs before and after each step, enforcing a shared policy, or orchestrating tasks according to custom rules.

To accomplish this, the Java task class can implement the **TaskContainer** interface. Ant will invoke **addTask(Task task)** for each child task declared in XML. The parent task stores these objects and then decides how to execute them inside its **execute()** method.

The key point is that `TaskContainer` only provides the mechanism to receive child tasks. Your task determines the execution order, error handling, and other orchestration behaviors.

## 1. What Problem Does `TaskContainer` Solve?

A standard task receives data through attributes or structured nested elements. For instance, the `copy` task accepts `file`, `todir`, and a `FileSet`:

~~~xml
<copy file="config/default.properties"
      tofile="build/config/application.properties"/>
~~~

Elements like `FileSet` or `Path` in Ant tasks are data structures configured according to their own rules. They are not standalone tasks to be executed sequentially.

A task container serves a different purpose: it accepts tasks such as `echo`, `mkdir`, `copy`, or `javac` as children and controls them itself:

~~~xml
<task-group label="prepare">
    <echo message="Preparing output directory"/>
    <mkdir dir="build/output"/>
    <copy file="config/app.properties"
          tofile="build/output/app.properties"/>
</task-group>
~~~

The **task-group** task can:

- Log a message before starting.
- Execute each child task in XML order.
- Stop if a child task reports an error.
- Log a completion message if all child tasks finish.
- Enforce shared policies such as checking task count or logging elapsed time.

There is no need to create a separate Java task for each child operation. Child tasks remain standard Ant tasks or already-registered custom tasks.

## 2. The `TaskContainer` Interface

The **org.apache.tools.ant.TaskContainer** interface defines the contract for accepting child tasks through a single method:

~~~java
void addTask(Task task);
~~~

A task class typically extends **org.apache.tools.ant.Task** and implements **TaskContainer**:

~~~java
package example;

import java.util.ArrayList;
import java.util.List;

import org.apache.tools.ant.BuildException;
import org.apache.tools.ant.Task;
import org.apache.tools.ant.TaskContainer;

public class TaskGroup extends Task implements TaskContainer {

    private final List<Task> nestedTasks = new ArrayList<Task>();

    public void addTask(Task task) {
        nestedTasks.add(task);
    }

    public void execute() throws BuildException {
        for (Task task : nestedTasks) {
            task.perform();
        }
    }
}
~~~

Key components:

- **extends Task** makes the class an Ant task and supplies project context, logging, location, and related utilities.
- **implements TaskContainer** tells Ant that the class can receive child tasks.
- **addTask(Task task)** is called by Ant when configuring each child task.
- **nestedTasks** stores the tasks in the order they were declared.
- **execute()** controls running the received tasks.

The list is an **ArrayList**, so it preserves insertion order. In this example, the first child task in XML executes before the second child task.

## 3. How Does Ant Convert XML into Child Tasks?

When Ant reads a task container invocation, it creates and configures the parent task, then processes the task elements nested inside it.

Example:

~~~xml
<task-group label="prepare">
    <echo message="Step one"/>
    <mkdir dir="build/output"/>
</task-group>
~~~

General process:

1. Ant recognizes the `task-group` element via the registered task name.
2. Ant instantiates `TaskGroup`.
3. The `label` attribute maps to the corresponding setter if declared on the class.
4. Ant creates and configures the `echo` task.
5. Ant calls `addTask()` on `TaskGroup` to pass the `echo` task into the container.
6. Ant creates and configures the `mkdir` task and calls `addTask()` again.
7. When it is time to run `task-group`, Ant calls `execute()` on the parent task.
8. The parent task iterates through the list and executes each child task.

Visualized:

~~~text
XML build file
    |
    v
<task-group>
    |-- <echo/>
    |-- <mkdir/>
    |-- <copy/>
    |
    v
Ant configures child tasks
    |
    +---- addTask(echo)
    +---- addTask(mkdir)
    +---- addTask(copy)
    |
    v
TaskGroup.execute()
    |
    +---- echo.perform()
    +---- mkdir.perform()
    +---- copy.perform()
~~~

Ant has already created and configured child tasks before the task container executes. Therefore, `addTask()` should focus on storing the task in the list. Do not execute tasks inside `addTask()`, because doing so causes the container to lose overall sequencing control and may execute tasks before the parent's full configuration is complete.

## 4. Registering the Custom Task with `taskdef`

After compiling the Java class into `.class` files or packaging it into a JAR, you must register the task name so the build file can use it.

Example registering a class inside a JAR:

~~~xml
<taskdef name="task-group"
         classname="example.TaskGroup"
         classpath="lib/ant-custom-tasks.jar"/>
~~~

Then invoke the task inside a target:

~~~xml
<target name="demo">
    <task-group>
        <echo message="First child task"/>
        <mkdir dir="build/output"/>
    </task-group>
</target>
~~~

Here:

- **name** is the XML name used by the build file.
- **classname** is the fully qualified Java class name, including package.
- **classpath** points to the JAR or directory containing the custom task classes.

If the task is packaged in a class directory rather than a JAR, `classpath` can point directly to that directory:

~~~xml
<taskdef name="task-group"
         classname="example.TaskGroup"
         classpath="build/ant-tasks"/>
~~~

The custom task must be compiled with the Ant API on the classpath. At runtime, Ant must be able to load the task class and any dependencies that class requires.

### Example Compiling the Custom Task

Suppose the source code resides in **src/ant-tasks**:

~~~xml
<property name="ant.lib" location="lib/ant"/>
<property name="task.classes" location="build/ant-tasks"/>

<target name="compile-ant-tasks">
    <mkdir dir="${task.classes}"/>

    <javac srcdir="src/ant-tasks"
           destdir="${task.classes}"
           includeantruntime="false">
        <classpath>
            <pathelement location="${ant.lib}/ant.jar"/>
        </classpath>
    </javac>
</target>
~~~

In real projects, the path to **ant.jar** depends on how Ant is installed. You can take the JAR from Ant's `lib` directory or configure a dedicated library directory for custom task development.

A simpler workflow is to compile and package the custom task beforehand, then register it with `taskdef` at the project level. When `taskdef` runs, the classpath must point to where the compiled classes reside.

## 5. Combining Attributes with `TaskContainer`

A task container does not only accept child tasks. It can still accept regular attributes via public setters.

Example extending `TaskGroup` with a `label` attribute:

~~~java
package example;

import java.util.ArrayList;
import java.util.List;

import org.apache.tools.ant.BuildException;
import org.apache.tools.ant.Task;
import org.apache.tools.ant.TaskContainer;

public class TaskGroup extends Task implements TaskContainer {

    private final List<Task> nestedTasks = new ArrayList<Task>();
    private String label = "unnamed";

    public void setLabel(String label) {
        this.label = label;
    }

    public void addTask(Task task) {
        nestedTasks.add(task);
    }

    public void execute() throws BuildException {
        log("Starting task group: " + label);

        for (Task task : nestedTasks) {
            task.perform();
        }

        log("Finished task group: " + label);
    }
}
~~~

Usage:

~~~xml
<taskdef name="task-group"
         classname="example.TaskGroup"
         classpath="lib/ant-custom-tasks.jar"/>

<target name="demo">
    <task-group label="prepare-catalog">
        <echo message="Create catalog output"/>
        <mkdir dir="build/catalog"/>
    </task-group>

    <task-group label="prepare-billing">
        <echo message="Create billing output"/>
        <mkdir dir="build/billing"/>
    </task-group>
</target>
~~~

Ant maps the **label** attribute to **setLabel(String label)** according to JavaBean introspection rules. The attribute name is converted into the corresponding setter name.

You can add other attributes such as `failOnError`, `description`, or `mode`. However, keep the interface small and only add values that genuinely change the container's behavior.

## 6. Why Call `perform()` Instead of `execute()`?

When running a child task, call:

~~~java
task.perform();
~~~

instead of calling directly:

~~~java
task.execute();
~~~

The **perform()** method is the task execution entry point within Ant's lifecycle. It handles the execution context and surrounding mechanisms such as logging, start/finish notifications, and error handling as managed by Ant.

Calling `execute()` directly bypasses part of that lifecycle. Some tasks may still run, yet a container should not bypass Ant's standard execution framework.

Consequently, the common pattern is:

~~~java
for (Task task : nestedTasks) {
    task.perform();
}
~~~

You do not need to instantiate child tasks via constructors, nor assign `Project` or `Location` to each task manually. Ant already created and configured the child tasks while processing XML before passing them to the `TaskContainer`.

## 7. Execution Order and Error Handling

`TaskContainer` does not impose a sequential or parallel execution policy on its own. The custom task's `execute()` implementation decides that.

For a sequential container, iterate through the list in insertion order:

~~~java
public void execute() throws BuildException {
    for (Task task : nestedTasks) {
        task.perform();
    }
}
~~~

If the second child task fails and throws **BuildException**, the exception propagates out of `execute()`. The loop stops there, subsequent child tasks do not run, and Ant marks the build as failed.

XML example:

~~~xml
<task-group>
    <echo message="This task runs"/>
    <fail message="Stop the task group"/>
    <echo message="This task is skipped"/>
</task-group>
~~~

When running the container using the default sequential pattern, the `fail` task halts the sequence. The final message is not printed.

This is usually the right behavior for interdependent build steps: if directory creation fails, copying should not proceed; if compilation fails, packaging should not proceed.

### Should You Catch `BuildException`?

If you want the container to continue running remaining tasks even if one child task fails, you can catch the exception and record the error. However, never swallow the error and return as if it succeeded.

Example of an error-collecting policy:

~~~java
public void execute() throws BuildException {
    BuildException firstFailure = null;

    for (Task task : nestedTasks) {
        try {
            task.perform();
        } catch (BuildException ex) {
            if (firstFailure == null) {
                firstFailure = ex;
            }
            log("Nested task failed: " + ex.getMessage());
        }
    }

    if (firstFailure != null) {
        throw firstFailure;
    }
}
~~~

With this approach, later tasks are still attempted, yet the container still reports failure to Ant at the end. This policy only makes sense when child tasks are independent and continuing is meaningful, such as collecting multiple check results. Do not use it for a pipeline where a later step relies on valid output from an earlier step.

If cleanup is needed on failure, use `try`/`finally`:

~~~java
public void execute() throws BuildException {
    try {
        for (Task task : nestedTasks) {
            task.perform();
        }
    } finally {
        log("Task group execution finished");
    }
}
~~~

The `finally` block runs when a child task throws `BuildException`. However, real cleanup must be designed carefully: if cleanup also throws an error, it can mask the original failure. For operations involving resources outside the JVM such as servers or containers, consider a dedicated cleanup task or explicit error handling.

## 8. Validating Container Inputs

A custom task can validate the number of child tasks or attributes before execution.

Example requiring at least one child task:

~~~java
public void execute() throws BuildException {
    if (nestedTasks.isEmpty()) {
        throw new BuildException(
            "task-group requires at least one nested task",
            getLocation()
        );
    }

    for (Task task : nestedTasks) {
        task.perform();
    }
}
~~~

Using **getLocation()** when creating `BuildException` lets Ant tie the error to the task's location in the build file. This is helpful when a project has multiple invocations of the same custom task.

Attributes can also be validated before running:

~~~java
public void execute() throws BuildException {
    if (label == null || label.trim().isEmpty()) {
        throw new BuildException(
            "Attribute label must not be empty",
            getLocation()
        );
    }

    for (Task task : nestedTasks) {
        task.perform();
    }
}
~~~

If a value is required, you can validate it directly in the setter or in `execute()`. Validating in `execute()` keeps validation consolidated in one place and ensures consistent error messages.

## 9. How `TaskContainer` Differs from Regular Nested Elements

Not every child element in Ant XML is a task. Two groups must be distinguished:

1. **Nested tasks** are executable tasks, such as `echo`, `mkdir`, `copy`, or `javac`.
2. **Nested data elements** are data structures configured by the parent task, such as `fileset`, `path`, or `mapper`.

`TaskContainer` is designed to accept the first group via `addTask(Task task)`. If a custom task needs to accept a structured data element, use Ant's nested element conventions such as **createX()**, **addX()**, or **addConfiguredX()**.

For example, a task accepting a `FileSet` can declare:

~~~java
private FileSet sourceSet;

public void addFileset(FileSet fileset) {
    this.sourceSet = fileset;
}
~~~

Corresponding XML:

~~~xml
<my-copy-task>
    <fileset dir="src">
        <include name="**/*.properties"/>
    </fileset>
</my-copy-task>
~~~

`FileSet` is not an independent task executed with `perform()`. It is configuration describing a resource set for the parent task.

Conversely:

~~~xml
<task-group>
    <copy file="src/a.txt" tofile="build/a.txt"/>
    <echo message="Copy completed"/>
</task-group>
~~~

`copy` and `echo` are child tasks, so they fit `TaskContainer`.

Do not implement `TaskContainer` just to accept a `FileSet`, `Path`, or other data structure. Choose the nested element mechanism that matches the type of XML content the task needs to receive.

## 10. When to Use `TaskContainer`, `macrodef`, or `sequential`?

Ant already has the **sequential** task to run a sequence of tasks in order. Before writing a custom `TaskContainer`, determine whether custom Java logic is truly needed.

| Mechanism | Purpose | When to Use |
|---|---|---|
| **sequential** | Run a group of tasks sequentially | Only need to group tasks in order |
| **macrodef** | Reuse a task template with input attributes/elements | Need the same task sequence in multiple places |
| **TaskContainer** | Write a Java task that receives and orchestrates child tasks | Need custom orchestration logic, validation, or Java integration |
| **target** | Organize build steps as a dependency graph | Need to invoke by target name, declare target dependencies, or control build flow |

Example using `sequential` if only sequential execution is needed:

~~~xml
<sequential>
    <echo message="Prepare"/>
    <mkdir dir="build/output"/>
    <copy file="config/app.properties"
          tofile="build/output/app.properties"/>
</sequential>
~~~

Use `macrodef` if the same sequence needs to run for multiple modules with different inputs:

~~~xml
<macrodef name="prepare-module">
    <attribute name="name"/>
    <sequential>
        <echo message="Prepare @{name}"/>
        <mkdir dir="build/@{name}"/>
    </sequential>
</macrodef>
~~~

Use `TaskContainer` when you need Java code to orchestrate child tasks under a policy that built-in declarative mechanisms cannot express clearly, such as validating task counts, logging with Java context, or collecting errors under custom rules.

## 11. Complete Example: Custom Task Wrapping Preparation Steps

Suppose you need a **task-group** task to:

- Accept a `label` attribute.
- Accept multiple child tasks.
- Log start and completion messages.
- Require at least one child task.
- Stop immediately if any child task fails.

Java class:

~~~java
package example;

import java.util.ArrayList;
import java.util.List;

import org.apache.tools.ant.BuildException;
import org.apache.tools.ant.Task;
import org.apache.tools.ant.TaskContainer;

public class TaskGroup extends Task implements TaskContainer {

    private final List<Task> nestedTasks = new ArrayList<Task>();
    private String label;

    public void setLabel(String label) {
        this.label = label;
    }

    public void addTask(Task task) {
        if (task == null) {
            throw new BuildException(
                "Nested task must not be null",
                getLocation()
            );
        }
        nestedTasks.add(task);
    }

    @Override
    public void execute() throws BuildException {
        if (label == null || label.trim().isEmpty()) {
            throw new BuildException(
                "Attribute label is required",
                getLocation()
            );
        }

        if (nestedTasks.isEmpty()) {
            throw new BuildException(
                "At least one nested task is required",
                getLocation()
            );
        }

        log("Starting group: " + label);

        for (Task task : nestedTasks) {
            task.perform();
        }

        log("Completed group: " + label);
    }
}
~~~

Register the task:

~~~xml
<taskdef name="task-group"
         classname="example.TaskGroup"
         classpath="lib/ant-custom-tasks.jar"/>
~~~

Use in a build file:

~~~xml
<target name="prepare-catalog">
    <task-group label="catalog">
        <echo message="Create catalog directories"/>
        <mkdir dir="build/catalog/classes"/>
        <mkdir dir="build/catalog/resources"/>
        <copy file="modules/catalog/config/app.properties"
              tofile="build/catalog/resources/app.properties"/>
    </task-group>
</target>

<target name="prepare-billing">
    <task-group label="billing">
        <echo message="Create billing directories"/>
        <mkdir dir="build/billing/classes"/>
        <mkdir dir="build/billing/resources"/>
        <copy file="modules/billing/config/app.properties"
              tofile="build/billing/resources/app.properties"/>
    </task-group>
</target>
~~~

Each `task-group` invocation gets its own instance and its own list of child tasks. The container executes the tasks in XML order. If `copy` fails, `BuildException` propagates outward and subsequent steps in the same group do not run.

## 12. Notes on State and Reusability

A task container should keep state to a minimum. The child task list is data belonging to a single task instance, so never store the list in a `static` field.

Example to avoid:

~~~java
private static final List<Task> nestedTasks =
    new ArrayList<Task>();
~~~

A `static` list can mix child tasks from different invocations or create unintended shared state.

Use an instance field:

~~~java
private final List<Task> nestedTasks =
    new ArrayList<Task>();
~~~

In addition:

- Do not store child tasks in project-wide properties.
- Do not execute tasks inside `addTask()`.
- Do not call `execute()` directly on child tasks.
- Do not run the same child task multiple times unless that is explicitly designed behavior.
- Do not retain task references after the container completes without a specific reason.
- Do not catch and ignore `BuildException` if the failure must be reported back to Ant.

`TaskContainer` should have a clear single responsibility: accepting child tasks and applying a consistent execution policy.

## 13. Common Errors

| Symptom | Common Cause | Resolution |
|---|---|---|
| Ant reports custom task does not exist | `taskdef` not registered or wrong classpath | Check `name`, `classname`, and `classpath` |
| Ant reports child task is invalid | Child element is not a registered or supported task | Use a valid Ant task or register the custom task first |
| No child tasks run | `addTask()` does not store the task or `execute()` does not iterate the list | Store in `addTask` and execute in `execute` |
| Child task runs immediately when reading XML | `addTask()` calls `perform()` too early | Only store the task in `addTask`; execute in `execute` |
| Child task lacks expected logging/lifecycle behavior | Called `execute()` directly | Call `perform()` |
| Child tasks run in the wrong order | Used an unordered collection or reordered the list | Use an ordered `List` preserving insertion order and iterate sequentially |
| Build still succeeds after a child task fails | Caught `BuildException` without rethrowing | Let the error propagate or aggregate and throw `BuildException` |
| `FileSet` is not accepted as a child task | `FileSet` is a nested data element, not a task | Use `addFileset`/`createFileset` or standard nested element mechanisms |
| Multiple invocations mix tasks | Used a static collection or shared state | Use a separate instance collection per task |
| Error message lacks XML location | Created `BuildException` without location | Use a constructor accepting `getLocation()` |

## 14. Implementation Principles

- Implement **TaskContainer** when a Java task needs to accept other Ant tasks as children.
- Use **addTask(Task task)** to store each task configured by Ant.
- Use an insertion-ordered `List` if the container runs sequentially.
- Wait until **execute()** to orchestrate child tasks.
- Call **perform()** to execute child tasks through Ant's lifecycle.
- Let `BuildException` propagate if a child task fails and the build should stop.
- Only continue after an error when child tasks are independent and the error policy is clearly defined.
- Use public setters for attributes and `taskdef` to register the custom task class.
- Use `create`/`add`/`addConfigured` for nested data elements; `TaskContainer` is for nested tasks.
- Avoid static state and keep task lists per-instance.
- Choose `sequential` or `macrodef` if you only need to group or reuse tasks without custom Java logic.

`TaskContainer` turns a custom Ant task into a receiver and coordinator of child tasks. Ant handles creating and configuring each task; the custom task stores them via `addTask()` and decides how to execute them in `execute()`. Maintaining this boundary allows a task container to add validation, logging, ordering, and error-handling policies while leveraging Ant's built-in tasks.

## References

- [Apache Ant — Writing Tasks](https://ant.apache.org/manual/develop.html)
- [Apache Ant API — TaskContainer](https://ant.apache.org/manual/api/org/apache/tools/ant/TaskContainer.html)
- [Apache Ant API — Task](https://ant.apache.org/manual/api/org/apache/tools/ant/Task.html)
- [Apache Ant — TaskDef Task](https://ant.apache.org/manual/Tasks/taskdef.html)
