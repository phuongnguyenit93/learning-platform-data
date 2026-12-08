# Creating a Minimal `build.xml` with `project` and a Default Target

Apache Ant reads build instructions from an XML file. This file is usually named `build.xml` and describes the project along with the tasks Ant needs to execute. In a minimal build file, the root `<project>` element declares the project, the `default` attribute specifies the default target, and `<target>` elements contain the tasks to run.

Once you have a valid `build.xml`, you can open a terminal in the directory containing the file and run `ant`. Ant will read the default build file and execute the target specified by the `default` attribute.

## 1. Role of the Build File

A build file is a description of the automation steps for a project. It is neither a Java source file nor a shell script. Ant parses the XML structure, determines which target to run, and then executes the tasks inside that target.

A minimal build file has three components:

- `<project>`: the root element, representing an Ant project and containing targets.
- `<target>`: a named group of work. A target can contain one or more tasks.
- Task: a specific action that Ant performs, such as printing a message, creating a directory, or compiling source code.

The example below uses only the `<echo>` task to print a message. The goal of this example is to understand the build file structure and the default target selection mechanism; it does not compile a Java program yet.

## 2. Minimal Structure of `build.xml`

Create a new directory, such as `ant-first-build`, then create a `build.xml` file inside it:

```text
ant-first-build/
└── build.xml
```

Put the following content into `build.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="hello-ant" default="hello" basedir=".">

    <target name="hello">
        <echo message="Hello, Apache Ant!"/>
    </target>

</project>
```

This is a complete build file. The file has an XML declaration, a `<project>` element, and a target named `hello`. When running Ant without specifying a target, Ant selects `hello` because the project's `default` attribute points to that name.

### 2.1. The Root `<project>` Element

`<project>` wraps the entire configuration of a build file. A build file has one root `<project>` element; targets are declared inside this element.

In the example:

```xml
<project name="hello-ant" default="hello" basedir=".">
```

The three attributes being used mean the following:

| Attribute | Example Value | Meaning |
|---|---|---|
| `name` | `hello-ant` | The name of the project in the build file, helping identify the project in configuration and build output |
| `default` | `hello` | The name of the target Ant runs when the user does not specify a target on the command line |
| `basedir` | `.` | The base directory for resolving relative paths in the build file; a dot denotes the build file's directory |

XML attributes are case-sensitive. Write attribute names accurately and wrap string values in quotes. If `default="hello"`, the build file must have a target named `hello` for the default run command to succeed.

`basedir` is especially useful when the build file starts referencing source directories, output directories, or other configuration files. For example, if there is a `src` directory at the same level as `build.xml`, the relative path `src` is resolved based on the declared base directory.

### 2.2. Declaring a Target with `<target>`

A target is a named unit of work in a build file. Basic structure:

```xml
<target name="target-name">
    <!-- Tasks of the target -->
</target>
```

In the initial example:

```xml
<target name="hello">
    <echo message="Hello, Apache Ant!"/>
</target>
```

The `name` attribute gives the target a name. This name is used in the `default` attribute or on the command line to tell Ant to run that specific target.

Tasks placed inside a target are executed in the order they appear in the build file. The example has only one `<echo>` task, so Ant prints one message line when the target runs.

Do not place targets outside `<project>`. Each target should have an appropriate name so it can be referenced clearly. If `default` points to a non-existent target name, Ant cannot execute the default run request and the build will fail.

### 2.3. The `<echo>` Task

`<echo>` is a built-in Ant task used to write messages to the build output. In the example:

```xml
<echo message="Hello, Apache Ant!"/>
```

`message` is the text to print. This task helps you observe whether a target actually executed without needing to prepare Java source code, compiler tasks, or external libraries.

A task can be written as a self-closing XML element when it has no child elements, such as `<echo .../>`. XML requires elements to be closed properly; if written with opening and closing tags, they must form a matching pair, such as `<target>...</target>`.

## 3. How Does the Default Target Work?

The `default` attribute of `<project>` holds the **name** of the default target. It does not hold command text, is not a task name, and is not a special keyword like `main`.

With the declaration:

```xml
<project name="hello-ant" default="hello" basedir=".">
```

Ant looks for the target with `name="hello"` when you run `ant` without specifying a target name. You can visualize the flow as follows:

```text
Run the ant command
      |
      v
Ant reads build.xml in the current directory
      |
      v
Read the project's default attribute
      |
      v
Find the target with the matching name
      |
      v
Execute tasks in the target
      |
      v
Finish the build
```

If you run `ant hello`, you have explicitly specified the target on the command line. Ant will run the requested `hello` target; the `default` attribute is only used when no target is specified.

The default target does not have to be named `default`. For example, both declarations below are valid if the corresponding target exists:

```xml
<project name="demo" default="build">
    <target name="build">
        <echo message="Running build"/>
    </target>
</project>
```

Or:

```xml
<project name="demo" default="start">
    <target name="start">
        <echo message="Starting project"/>
    </target>
</project>
```

What matters is that the value of `default` matches the name of a target declared in the project.

## 4. Running Your First Build File

Before running, make sure Apache Ant is installed and the `ant` command can be invoked from the terminal. Open a terminal in the `ant-first-build` directory, where `build.xml` is located.

### 4.1. Running the Default Target

Execute:

```bash
ant
```

Because the command specifies no target, Ant uses `default="hello"` on the `<project>` element. The output will look similar to:

```text
Buildfile: .../ant-first-build/build.xml

hello:
     [echo] Hello, Apache Ant!

BUILD SUCCESSFUL
Total time: ...
```

The build file path and execution time depend on the environment. The parts to observe are the target name `hello`, the message from the `<echo>` task, and the `BUILD SUCCESSFUL` status.

### 4.2. Specifying a Target Explicitly

You can also ask Ant to run a target by name:

```bash
ant hello
```

With the current build file, the result of this command is similar to `ant` because `hello` is also the default target. When a project has multiple targets, specifying the name explicitly lets you pick the exact job to perform.

### 4.3. Specifying a Different Build File

By default, Ant looks for a file named `build.xml` in the current working directory. If the file has a different name or is in another location, use the `-f` option:

```bash
ant -f path/to/build.xml
```

You can combine `-f` with a target name:

```bash
ant -f path/to/build.xml hello
```

Replace `path/to/build.xml` with the actual path on your machine. When a build file is specified with `-f`, Ant reads that exact file instead of automatically looking for `build.xml` in the current directory.

## 5. Trying to Change the Default Target

To clearly see the role of `default`, extend the build file to two targets:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="hello-ant" default="info" basedir=".">

    <target name="hello">
        <echo message="Hello, Apache Ant!"/>
    </target>

    <target name="info">
        <echo message="This is the default target."/>
    </target>

</project>
```

Run `ant`, and Ant executes the `info` target because `default="info"`. Run `ant hello`, and Ant executes the `hello` target as requested on the command line. Try changing `default="info"` to `default="hello"` and running `ant` again to observe the output change.

This example shows that the default target name is simply a reference to a target. You can choose a default target suited to the task you most frequently run when building the project.

## 6. Basic Errors to Recognize

| Symptom | Cause | Resolution |
|---|---|---|
| Ant reports build file not found | Terminal is in a directory without `build.xml`, or the build file has a different name | Navigate to the right directory or specify the file with `ant -f path/to/build.xml` |
| Default target does not exist | The `default` value does not match any target `name` | Fix `default` or declare a target with the matching name |
| XML parse error | Missing closing tag, mismatched quotes, malformed element structure, or invalid XML characters | Check the XML structure, especially `<project>`, `<target>` pairs, and task elements |
| Ant reports requested target does not exist | Target name on the command line is misspelled or not declared | Match the name after `ant` against the target's `name` attribute |
| `ant` command fails to run | Ant is not installed or its `bin` directory is not in `PATH` | Check Ant installation and environment variables before running the build file |

XML is case-sensitive. Therefore, `<project>`, `<Project>`, and `<PROJECT>` are not the same element name. Similarly, keep target names consistent between `default` and `name`.

## 7. Expanding from the Minimal Build File

Once you understand `<project>` and the default target, you can add other targets for specific tasks such as `clean`, `compile`, or `package`. Each target should have a clear responsibility so readers can easily understand it and invoke it independently when needed.

A target can depend on another target via the `depends` attribute. For example:

```xml
<project name="demo" default="build" basedir=".">

    <target name="prepare">
        <echo message="Preparing build"/>
    </target>

    <target name="build" depends="prepare">
        <echo message="Building project"/>
    </target>

</project>
```

When running `ant`, Ant selects the `build` target. Because `build` depends on `prepare`, Ant executes `prepare` first and then runs the tasks in `build`. This is a useful expansion once the project structure and default target are working.

However, if the goal is simply creating your first build file, an example with a single `hello` target is enough. Keep the build file simple until the project genuinely needs more automation steps.

## 8. Checklist for Creating Your First Build File

- [ ] Create `build.xml` in the project directory.
- [ ] Declare a root `<project>` element.
- [ ] Set `name` to identify the project.
- [ ] Set `default` to point to the target name to run when no target is specified on the command line.
- [ ] Declare a `<target>` whose `name` matches the `default` value.
- [ ] Place at least one valid task inside the target, such as `<echo>`.
- [ ] Run `ant` from the directory containing the build file and observe the default target executing.
- [ ] Run `ant <target-name>` to confirm targets can be invoked explicitly.

Once the `ant` command executes the default target and finishes with `BUILD SUCCESSFUL`, you have your first Apache Ant build file. The `<project>` structure along with the `default` attribute and `<target>` elements form the foundation for organizing larger build steps.
