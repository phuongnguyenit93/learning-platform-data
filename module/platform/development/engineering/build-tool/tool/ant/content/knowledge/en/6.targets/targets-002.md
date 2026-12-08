# Dependency Graph Model and the `depends` Attribute

In Apache Ant, a project is typically divided into multiple targets such as `clean`, `init`, `compile`, `test`, and `package`. These targets have relationships with one another: testing requires compilation first, and packaging requires the compiled classes and needed resources.

The `depends` attribute describes those relationships in `build.xml`. Ant relies on these declarations to determine which targets must be executed before the requested target. When a project has many targets and multiple levels of dependencies, they can be represented as a **dependency graph**.

After this lesson, you will be able to:

- Explain the meaning and syntax of `depends`.
- Read a dependency graph and determine the execution order of targets.
- Distinguish direct dependencies, transitive dependencies, and shared dependencies.
- Recognize circular dependency errors or incorrectly declared target names.
- Design a clear target chain for a Java build workflow.

## 1. Why do we need a dependency model?

Suppose a Java project has the following workflow:

1. Create directories to hold build outputs.
2. Compile Java source code.
3. Run tests.
4. Package the application into a JAR file.

These steps follow a logical order. You cannot run tests without compiled classes, nor can you package classes if the compilation step has not produced them yet.

Ant does not infer this order from target names or from the order targets appear in the file. The buildfile author declares relationships using `depends` so Ant knows which targets must run first.

Example:

```xml
<project name="demo" default="package">
    <property name="build.dir" location="build" />

    <target name="init">
        <mkdir dir="${build.dir}/classes" />
    </target>

    <target name="compile" depends="init">
        <echo message="Compile source code" />
    </target>

    <target name="test" depends="compile">
        <echo message="Run tests" />
    </target>

    <target name="package" depends="test">
        <echo message="Package application" />
    </target>
</project>
```

When running:

```bash
ant package
```

Ant executes the targets along the dependency chain:

```text
init -> compile -> test -> package
```

You only requested `package`, yet Ant automatically determines and executes the targets required before it.

## 2. Syntax of the `depends` attribute

`depends` is an attribute of the `<target>` element. Basic syntax:

```xml
<target name="target-hien-tai" depends="target-phu-thuoc-1,target-phu-thuoc-2">
    <!-- Tasks of the current target -->
</target>
```

Example:

```xml
<target name="compile" depends="init">
    <javac srcdir="src" destdir="build/classes" />
</target>
```

This declaration means that target `compile` depends on target `init`. Ant must process `init` before executing the tasks inside `compile`.

If a target requires multiple other targets to run first, list their names separated by commas:

```xml
<target name="package" depends="compile,test,copy-resources">
    <jar destfile="build/app.jar" basedir="build/classes" />
</target>
```

In this example, `package` directly depends on three targets: `compile`, `test`, and `copy-resources`. Names in `depends` must be target names already declared in the project or brought in through an appropriate import mechanism. Do not put task names like `javac` or `copy` in `depends`.

`depends` takes a comma-separated list of target names, not a statement or conditional expression. You can wrap lines to keep the buildfile readable as long as the attribute value stays intact:

```xml
<target name="package"
        depends="compile,test,copy-resources"
        description="Create the application archive">
    <jar destfile="build/app.jar" basedir="build/classes" />
</target>
```

## 3. Reading a dependency graph

A dependency graph consists of **nodes** (vertices) and **edges**:

- Each node represents a target.
- Each edge represents a dependency relationship between two targets.

In this lesson, diagrams use arrows pointing from **prerequisite target → dependent target**. Thus, if `package` declares `depends="compile"`, the edge is drawn as `compile → package`.

Example:

```xml
<target name="init">
    <mkdir dir="build/classes" />
</target>

<target name="compile" depends="init">
    <javac srcdir="src" destdir="build/classes" />
</target>

<target name="test" depends="compile">
    <echo message="Testing" />
</target>

<target name="package" depends="test">
    <jar destfile="build/app.jar" basedir="build/classes" />
</target>
```

Graph:

```text
init  --->  compile  --->  test  --->  package
```

Reading from left to right, each target executes before the target to its right. `init` is the prerequisite target of `compile`; `compile` is the prerequisite target of `test`; `test` is the prerequisite target of `package`.

### 3.1. Direct dependencies

If target `A` declares `depends="B"`, then `B` is a direct dependency of `A`.

```xml
<target name="compile" depends="init">
    <echo message="Compile" />
</target>
```

Here:

- Target under consideration: `compile`.
- Direct dependency: `init`.
- Relationship in the diagram arrow direction: `init → compile`.

Direct dependencies are written directly in the target's `depends` attribute.

### 3.2. Transitive dependencies

A target can depend on another target across multiple levels. Example:

```xml
<target name="init">
    <mkdir dir="build" />
</target>

<target name="compile" depends="init">
    <echo message="Compile" />
</target>

<target name="test" depends="compile">
    <echo message="Test" />
</target>

<target name="package" depends="test">
    <echo message="Package" />
</target>
```

Target `package` depends directly on `test`. However, to execute `test`, Ant needs `compile`; and to execute `compile`, Ant needs `init`. Therefore, `init` and `compile` are also in the set of dependencies needed to run `package`, even though they do not appear directly in `package`'s `depends`.

These are **transitive dependencies**. When a target is requested, Ant evaluates its entire dependency chain, not just the list written directly on that target.

### 3.3. Multiple direct dependencies and shared branches

A target may require multiple branches of work before running. For example, the packaging step needs both compiled classes and copied resources:

```xml
<target name="init">
    <mkdir dir="build/classes" />
</target>

<target name="compile" depends="init">
    <javac srcdir="src" destdir="build/classes" />
</target>

<target name="copy-resources" depends="init">
    <copy todir="build/classes">
        <fileset dir="resources" />
    </copy>
</target>

<target name="package" depends="compile,copy-resources">
    <jar destfile="build/app.jar" basedir="build/classes" />
</target>
```

Dependency graph:

```text
                  +--> compile --------+
                  |                    |
init -------------+                    +--> package
                  |                    |
                  +--> copy-resources -+
```

`package` needs both `compile` and `copy-resources`. Both of these targets need `init`. When invoking `ant package`, Ant processes `init` first, then processes each dependency branch in the declared order, and finally executes `package`.

Within a single Ant invocation, a target is executed at most once. Therefore, `init` does not run twice just because it is required through both the `compile` branch and the `copy-resources` branch.

## 4. Target execution order

Ant processes targets according to these rules:

1. Identify the target requested by the user (or the default target if running `ant` without specifying a target name).
2. Inspect the targets listed in that target's `depends`.
3. Process each target's dependencies before executing the current target.
4. Once its dependencies have been processed, execute the tasks inside the target.

### 4.1. Order of items in `depends`

When there are multiple dependencies, Ant processes them in the order listed in `depends`, after processing the transitive dependencies of each item.

Example:

```xml
<target name="prepare-db">
    <echo message="Prepare database" />
</target>

<target name="prepare-ui">
    <echo message="Prepare UI" />
</target>

<target name="build" depends="prepare-db,prepare-ui">
    <echo message="Build application" />
</target>
```

When calling `ant build`, the declared order between the two direct dependencies is `prepare-db`, then `prepare-ui`, and finally `build`.

If changed to:

```xml
<target name="build" depends="prepare-ui,prepare-db">
    <echo message="Build application" />
</target>
```

the order of the two dependent targets is reversed. You should rely on this list order only when the steps are genuinely independent or when you intentionally want a specific sequence. If target `prepare-ui` needs the output of `prepare-db`, declare that direct dependency with `depends` instead of relying solely on position in the list.

### 4.2. Order of tasks inside a target

`depends` determines the order between targets. Inside a target, tasks are executed in the order they appear in the target's body.

```xml
<target name="prepare">
    <echo message="Step 1" />
    <mkdir dir="build" />
    <mkdir dir="build/classes" />
    <echo message="Step 4" />
</target>
```

When the `prepare` target runs, Ant executes the four tasks sequentially in file order. There is no need to declare `depends` between these tasks.

Distinguish between the two levels:

```text
Target graph:
init -> compile -> package

Tasks inside target compile:
echo -> javac -> copy
```

The target graph orchestrates groups of work; task order orchestrates operations inside each group.

## 5. Requested target and default target

The `default` attribute on `<project>` specifies the default target when a user runs Ant without naming a target.

```xml
<project name="demo" default="package">
    <target name="compile">
        <echo message="Compile" />
    </target>

    <target name="package" depends="compile">
        <echo message="Package" />
    </target>
</project>
```

With the buildfile above:

| Command | Requested target | Result |
|---|---|---|
| `ant` | `package` | Ant runs `compile` first, then `package`. |
| `ant compile` | `compile` | Ant runs only target `compile` and its dependencies (if any). |
| `ant package` | `package` | Ant runs `compile`, then `package`. |

Ant does not automatically run all targets just because they are declared in `build.xml`. Only the requested target and its dependencies participate in that run.

You can also request multiple targets from the command line:

```bash
ant clean package
```

Ant processes the requested targets in the listed order while resolving each target's dependencies. If a target has already executed during the same invocation, Ant does not run it again simply because it is requested again via another branch.

## 6. Dependency graphs must be acyclic

Target dependency relationships must form a Directed Acyclic Graph (DAG). This means there must not be a dependency chain that loops back to the starting target itself.

Example of an invalid declaration:

```xml
<target name="compile" depends="test">
    <echo message="Compile" />
</target>

<target name="test" depends="package">
    <echo message="Test" />
</target>

<target name="package" depends="compile">
    <echo message="Package" />
</target>
```

Corresponding graph:

```text
compile -> test -> package
   ^                  |
   +------------------+
```

`compile` requires `test`, `test` requires `package`, and `package` requires `compile`. Ant cannot find any target that can start while respecting all of those relationships. When detecting a circular dependency, Ant reports a circular dependency error and stops processing the build.

To fix it, determine the correct logical workflow order. A typical sensible flow is:

```text
init -> compile -> test -> package
```

Then declare:

```xml
<target name="compile" depends="init">...</target>
<target name="test" depends="compile">...</target>
<target name="package" depends="test">...</target>
```

Do not try to fix the error by arbitrarily deleting a dependency. Check which target genuinely needs which target's output and keep only the required relationships.

## 7. Common errors when using `depends`

| Error | Why it happens | How to fix |
|---|---|---|
| Putting a task name in `depends` | `depends` only accepts target names. | Create a target wrapping the task and reference that target's name. |
| Misspelling a target name | The name in `depends` does not match any declared target. | Check spelling and target names, including imported buildfiles. |
| Forgetting to declare a dependency | A target needs data from another target without a `depends` relationship. | Declare the direct dependency so Ant can determine the order automatically. |
| Creating a dependency cycle | A target depends back on itself through one or more intermediate targets. | Draw the graph and remove the wrong dependency according to the actual workflow order. |
| Assuming Ant runs every target | Only the requested target and its dependencies are processed. | Specify a target explicitly or configure an appropriate `default`. |
| Relying on target order in the file | Target declaration position does not replace dependency relationships. | Use `depends` to explicitly express required relationships. |
| Repeating the same work in multiple targets | Multiple targets share the same setup step without proper organization. | Extract the shared step into a separate target and make the dependent targets depend on it. |

### 7.1. Depending on a nonexistent target

Example:

```xml
<target name="compile" depends="init-build">
    <javac srcdir="src" destdir="build/classes" />
</target>
```

If the buildfile has no `init-build` target and no corresponding target imported from another buildfile, Ant cannot resolve this dependency. Check the target name in `depends` against the name in `<target name="...">`.

### 7.2. Depending on a target that does not produce required data

Syntactically valid `depends` declarations do not guarantee a correct workflow. For instance, `package` depends on `compile`, but the task in `compile` writes its output to a different directory than the one used by the `jar` task. In that case, the target order is valid, yet the output data does not match.

When designing a buildfile, verify both:

- Do the target relationships reflect the true work order?
- Is the output of the preceding target actually the input expected by the following target?

## 8. Designing a maintainable dependency graph

A readable buildfile typically divides the workflow into targets with clear responsibilities. Example:

```xml
<project name="sample-app" default="package" basedir=".">
    <property name="src.dir" location="src" />
    <property name="build.dir" location="build" />
    <property name="classes.dir" location="${build.dir}/classes" />

    <target name="clean" description="Remove generated files">
        <delete dir="${build.dir}" />
    </target>

    <target name="init" description="Create build directories">
        <mkdir dir="${classes.dir}" />
    </target>

    <target name="compile" depends="init" description="Compile Java sources">
        <javac
            srcdir="${src.dir}"
            destdir="${classes.dir}"
            encoding="UTF-8"
            includeantruntime="false" />
    </target>

    <target name="test" depends="compile" description="Run tests">
        <echo message="Run test suite here" />
    </target>

    <target name="package" depends="test" description="Create application JAR">
        <jar destfile="${build.dir}/sample-app.jar" basedir="${classes.dir}" />
    </target>
</project>
```

Main graph:

```text
clean       (invoked separately when outputs need to be removed)

init -> compile -> test -> package
```

Several useful principles:

1. **Each target has one clear job.** For instance, `compile` focuses only on compiling; `package` focuses on packaging.
2. **Declare dependencies where needed.** If `test` needs compiled classes, `test` should depend on `compile`.
3. **Extract shared steps.** If both `compile` and `copy-resources` need output directories, create a shared `init` target.
4. **Avoid circular dependencies.** Keep workflow direction one-way from preparation through artifact creation.
5. **Do not use a target to bundle unrelated operations.** Small, meaningful targets help others understand and invoke individual stages easily.
6. **Use consistent naming.** Names like `clean`, `init`, `compile`, `test`, and `package` are immediately clear in Java projects.

In this example, `clean` is not on the dependency chain of `package`, because packaging does not necessarily need to delete all prior build outputs first. Users can explicitly call `ant clean` when they want to clean up. If a workflow requires deleting before building, you can design a dedicated target such as `clean-build` depending on `clean` and `package`, while considering whether a full rebuild is really the desired default behavior.

## 9. Practice exercises

### Exercise 1: Reading a linear graph

Given the targets:

```xml
<target name="init">
    <echo message="Init" />
</target>

<target name="compile" depends="init">
    <echo message="Compile" />
</target>

<target name="test" depends="compile">
    <echo message="Test" />
</target>

<target name="package" depends="test">
    <echo message="Package" />
</target>
```

Draw the dependency graph, then determine the target execution order when running `ant package` and `ant compile`.

### Exercise 2: Reading a graph with a shared branch

```xml
<target name="init">
    <mkdir dir="build" />
</target>

<target name="compile" depends="init">
    <echo message="Compile" />
</target>

<target name="resources" depends="init">
    <echo message="Copy resources" />
</target>

<target name="package" depends="compile,resources">
    <echo message="Package" />
</target>
```

Answer:

1. What are the direct dependencies of `package`?
2. Is `init` a direct dependency of `package`?
3. When running `ant package`, does `init` execute twice because it appears in two branches?
4. If `depends="compile,resources"` is changed to `depends="resources,compile"`, how does the order of the two branches change?

### Exercise 3: Finding and fixing a cycle

```xml
<target name="compile" depends="test">
    <echo message="Compile" />
</target>

<target name="test" depends="package">
    <echo message="Test" />
</target>

<target name="package" depends="compile">
    <echo message="Package" />
</target>
```

Draw the cycle, explain why Ant cannot perform the build, and fix the relationships to achieve the sensible order `compile`, `test`, `package`.

### Suggested answers

- Exercise 1: graph `init → compile → test → package`. Running `ant package` executes all four targets in that order; running `ant compile` only requires `init` followed by `compile`.
- Exercise 2: `package` directly depends on `compile` and `resources`; `init` is a transitive dependency. `init` runs only once in the same Ant invocation. Changing the list order swaps the processing order of the two direct branches if there are no additional dependency constraints between them.
- Exercise 3: the cycle is `compile → test → package → compile` along the declared dependency edges. This can be fixed with `test depends="compile"` and `package depends="test"`, while removing the reverse dependency from `compile` to `test`.

## Conclusion

The `depends` attribute tells Ant which targets must execute before the target being evaluated. When targets are represented as a graph, each target is a node and each prerequisite relationship is an edge. Ant resolves both direct and transitive dependencies, processes dependencies in the declared order, and executes a target at most once within a single build invocation. Make sure the graph is acyclic, target names are valid, and dependencies accurately reflect the data each step requires.
