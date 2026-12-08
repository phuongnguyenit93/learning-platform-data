# Discovering targets with -projecthelp

Apache Ant allows a build file to declare many targets, each representing a unit of work such as preparing directories, compiling, testing, or packaging. When opening an unfamiliar Ant project, the first task is usually finding out which targets the project provides and what the default target is.

The `-projecthelp` command-line option helps accomplish that. Ant reads the project's build file and displays the list of targets along with their descriptions. This is a quick way to explore the user-facing interface of a build file before deciding which step to run.

## 1. Basic syntax

Run the following command in the directory containing `build.xml`:

~~~bash
ant -projecthelp
~~~

Ant also provides the short form `-p`:

~~~bash
ant -p
~~~

Both commands share the same purpose: asking Ant to display help information for the currently loaded project. They do not request running a specific target.

If the build file is named something other than `build.xml`, use the `-f` option to specify the file:

~~~bash
ant -f build-ci.xml -projecthelp
~~~

You can use the short form together with `-f`:

~~~bash
ant -f build-ci.xml -p
~~~

The path after `-f` is resolved from the command's current working directory. If you are outside the project directory, provide an appropriate relative or absolute path:

~~~bash
ant -f path/to/project/build.xml -p
~~~

On Windows, you can use backslashes in PowerShell paths, for example:

~~~powershell
ant -f .\build-ci.xml -projecthelp
~~~

## 2. What information does Ant display?

The help output typically divides targets into two groups:

- **Main targets**: targets that have a `description` attribute explaining their purpose.
- **Other targets**: targets without a description.

For example, a build file might declare:

~~~xml
<project name="inventory" default="package" basedir=".">

    <description>
        Build the Inventory application.
    </description>

    <target name="init">
        <mkdir dir="build/classes"/>
    </target>

    <target name="clean" description="Remove previous build output">
        <delete dir="build"/>
    </target>

    <target name="compile"
            depends="init"
            description="Compile Java source code">
        <javac srcdir="src/main/java"
               destdir="build/classes"
               includeantruntime="false"/>
    </target>

    <target name="package"
            depends="compile"
            description="Package the application as a JAR">
        <jar destfile="build/inventory.jar"
             basedir="build/classes"/>
    </target>

</project>
~~~

In this example:

- `clean`, `compile`, and `package` have a `description`, so they are placed in the Main targets group.
- `init` has no `description`, so it is placed in the Other targets group.
- `package` is the default target because the project declares `default="package"`.
- The `<description>` element directly inside `project` describes the entire build file. It is distinct from the `description` attribute placed on each target.

Actual output depends on the Ant version and build file path. Illustrative example of the grouping:

~~~text
Buildfile: /workspace/inventory/build.xml

Main targets:

 clean     Remove previous build output
 compile   Compile Java source code
 package   Package the application as a JAR

Other targets:

 init

Default target: package
~~~

The target name is what you pass to invoke a build step; the description helps readers understand the purpose of that step without immediately opening the target body.

## 3. Role of the description attribute

A target's `description` attribute provides information for human readers and help tools:

~~~xml
<target name="compile"
        depends="init"
        description="Compile Java source code">
    <javac srcdir="src/main/java"
           destdir="build/classes"
           includeantruntime="false"/>
</target>
~~~

Here:

- `name="compile"` names the target.
- `depends="init"` declares the target that must be processed first.
- `description="Compile Java source code"` explains the target's job in the help listing.
- `javac` is the task that performs compilation when the target runs.

Adding a description does not alter how the target executes. It does not automatically add dependencies, change tasks, or cause the target to run automatically.

If a target has no description, it is still valid and can still be invoked by name. Ant puts that target in the Other targets group so users know it exists.

### Target description and project description are different

There are two easily confused locations:

~~~xml
<project name="inventory" default="package">

    <description>
        Build the Inventory application for deployment environments.
    </description>

    <target name="package"
            description="Package the application as a JAR">
        <jar destfile="build/inventory.jar"
             basedir="build/classes"/>
    </target>

</project>
~~~

The `<description>` element inside `project` describes the build file as a whole. The `description` attribute on `target` describes a specific step and is the basis Ant uses to categorize targets in the help output.

When creating a build file for a development team, include both a project description and descriptions for the targets that users need to invoke directly.

## 4. Using -projecthelp to explore an unfamiliar project

You can use help following a short workflow:

1. Identify the build file to explore.
2. Run `ant -projecthelp` or `ant -f <build-file> -projecthelp`.
3. Read names and descriptions in Main targets to find user-facing operations.
4. Check Other targets to spot helper steps or undocumented targets.
5. Check the `default` attribute of the `project` element to know which target is chosen when running `ant` without a target name.
6. Open the declaration of any target you want to inspect to see its tasks, dependencies, and execution conditions.
7. Only run a target after understanding its impact, especially for delete, publish, or deploy steps.

For example, when you see this listing:

~~~text
Main targets:

 clean       Remove generated files
 compile     Compile application sources
 test        Run automated tests
 package     Create application archive
 deploy      Deploy application

Other targets:

 init
 prepare
~~~

You can recognize that the project's main steps include cleaning, compiling, testing, packaging, and deploying. However, from this list alone you cannot conclude which environment `deploy` targets or whether it overwrites resources. You must read the corresponding target in the build file before executing it.

### Selecting the right build file

A repository may contain multiple build files for different purposes, for example:

~~~text
project/
├── build.xml
├── build-ci.xml
├── build-release.xml
└── tools/
    └── build-docs.xml
~~~

Each build file can declare its own set of targets and its own default target. Therefore, when you need to inspect targets of the CI workflow, specify the exact file:

~~~bash
ant -f build-ci.xml -projecthelp
~~~

If you accidentally run `ant -p` in another directory, Ant may read the wrong build file or report that no build file was found. Verify the current directory and the path passed to `-f`.

## 5. -projecthelp does not execute the build workflow

The purpose of `-projecthelp` is to display information about targets. This command does not run the bodies of targets such as `clean`, `compile`, `test`, or `package`.

You can distinguish three operations:

| Command | Purpose |
|---|---|
| `ant -help` | Displays Ant usage instructions and command-line options |
| `ant -projecthelp` | Displays targets declared in the project and their descriptions |
| `ant package` | Executes the `package` target along with its dependent targets |

For example, if the `clean` target contains a task that deletes the build directory, calling `ant -projecthelp` only lists the `clean` target; it does not perform the deletion. To actually delete, the user must invoke:

~~~bash
ant clean
~~~

Even though it does not run targets, Ant still has to load and parse the build file to generate help output. Therefore, XML syntax errors, missing imported files, or unloadable build configurations can still cause the help command to fail.

## 6. What the help listing does not tell you

The output from `-projecthelp` is useful for finding target names, but it does not replace reading the build file.

| Information needed | Can it be inferred directly from the help listing? | Where to check |
|---|---|---|
| Target name | Yes | Help output |
| Declared purpose of the target | Yes, if the target has a description | `description` attribute |
| Default target | Ant may display it; the declaration source is the `default` attribute | `project` element |
| Dependent targets | Not completely | The target's `depends` attribute |
| Tasks that will run | No | Target body |
| `if` and `unless` conditions | Does not show full conditional state | Target declaration and related properties |
| Output files and modified directories | No | Target tasks and configuration |
| Whether the target will succeed | No | Result when executing the target |

In particular, the Main targets group does not mean a target is the default target or technically the most important one. This group only reflects whether a target has a description. A target in Other targets can still be a required dependency of many main steps.

Similarly, `-projecthelp` is not a dependency-graph builder. If you want to understand why the `package` target pulls in `compile`, you need to read the `depends` declarations:

~~~xml
<target name="init">
    <mkdir dir="build/classes"/>
</target>

<target name="compile" depends="init">
    <javac srcdir="src/main/java"
           destdir="build/classes"
           includeantruntime="false"/>
</target>

<target name="package" depends="compile">
    <jar destfile="build/app.jar"
         basedir="build/classes"/>
</target>
~~~

Only from these declarations can you determine the sequence of work:

~~~text
init → compile → package
~~~

## 7. Writing good descriptions so -projecthelp is useful

The quality of the help listing depends on how the build file author names and describes targets.

### Name targets after actions

Names should express the work performed:

~~~xml
<target name="clean" description="Remove previous build output"/>
<target name="compile" description="Compile Java source code"/>
<target name="test" description="Run automated tests"/>
<target name="package" description="Create application JAR file"/>
~~~

Names like `do1`, `step2`, or `taskA` do not help users understand the purpose without reading the target body.

### Keep descriptions concise and specific

A good description answers what the target does. For example:

~~~xml
<target name="publish"
        description="Upload release package to the internal artifact repository">
    <!-- Publish tasks -->
</target>
~~~

This description is more helpful than a generic phrase like `Run publish`, because it tells the destination of the operation. For high-impact targets like `deploy`, `publish`, or `clean`, the description should clarify the target environment or affected data when possible.

### Describe user-facing targets

Targets meant to be invoked directly should have descriptions. Internal helper targets can remain without descriptions if the team wants the Main targets list to stay focused on the primary interface.

Regardless of which group a target belongs to, its name should remain clear and its dependencies must be declared explicitly. Do not omit a description just to hide an impactful step; good help output should let users see the operations they can invoke.

## 8. Common errors when using -projecthelp

| Symptom | Possible cause | How to resolve |
|---|---|---|
| Ant reports build file not found | Running in the wrong directory or incorrect filename | Move to the project directory or use `-f` |
| Listing lacks the expected target | Reading the wrong build file or target is not declared/imported in that project | Check the file with `-f` and target declarations |
| Target appears under Other targets | Target has no `description` attribute | Read the target body; add a description if you want it in Main targets |
| Target has a description but fails to run | A description is only documentation; dependencies or inner tasks may fail | Read `depends`, conditions, and tasks before running |
| Help command fails due to XML | Unclosed tag, invalid attribute syntax, or unescaped XML characters | Fix build file syntax |
| Help command fails due to import | Build file references another file that does not exist or cannot be read | Check the path and permissions of the imported file |

If Ant cannot load the build file, fix the configuration loading error first. The target list is generated only after Ant parses the project structure.

## 9. Key takeaways when working with Ant

`ant -projecthelp` is a convenient starting point for exploring a build file's interface:

- Use `ant -projecthelp` or the short form `ant -p` to list targets.
- Use `-f` when the project has multiple build files or the build file is not in the current directory.
- Read Main targets to find documented steps; also check Other targets because they can still be important helper steps.
- Check `default` in the `project` element to know the default target.
- Add clear `description` attributes to targets that users need to discover.
- Read `depends`, `if`, `unless`, and tasks inside a target before running an unfamiliar workflow.

When a build file has clear target names and complete descriptions, `-projecthelp` acts as an inline help page right in the terminal. Developers can quickly see which operations the project supports, locate the right target to read further, and choose the appropriate execution command.
