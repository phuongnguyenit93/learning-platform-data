# Dependency Order, Shared Dependencies, and Target Cycles in Apache Ant

In Apache Ant, a target's `depends` attribute declares the targets that must finish before that target executes. When multiple targets share a preparation step, Ant can traverse the dependency branches while still running the shared target only once within a single build run. Conversely, if targets depend on each other in a cycle, Ant cannot determine a valid order and reports a cycle error.

Understanding these three points helps design buildfiles with predictable execution flows: identifying the right prerequisites, declaring order via the dependency list, and keeping the dependency graph acyclic.

## 1. How to declare dependency relationships

A target can declare the `depends` attribute. The attribute value is a comma-separated list of target names that must run before the current target.

~~~xml
<target name="prepare">
    <mkdir dir="build" />
</target>

<target name="compile" depends="prepare">
    <javac srcdir="src/main/java"
           destdir="build"
           includeantruntime="false" />
</target>
~~~

When running the command:

~~~bash
ant compile
~~~

Ant executes the `prepare` target first, and only then executes the tasks inside the `compile` target. This relationship can be read as: `compile` requires `prepare` to finish before starting.

If a target needs multiple prerequisites, multiple names can be listed:

~~~xml
<target name="package" depends="compile,copy-resources">
    <jar destfile="build/app.jar" basedir="build/classes" />
</target>
~~~

In the example, both `compile` and `copy-resources` must complete before `package` runs. Ant processes dependencies in the declared order; each dependency also has its own prerequisites processed first.

Target names in `depends` must match targets declared within the same project. If a nonexistent or misspelled name is referenced, Ant reports an error while building the execution order.

## 2. Dependency execution order

Dependency relationships can be visualized as a directed graph. If target B declares `depends="A"`, there is a relationship from prerequisite step A to dependent step B: A must run before B.

Example:

~~~xml
<project name="build-order" default="package">
    <target name="prepare">
        <echo message="Prepare output directory" />
    </target>

    <target name="compile" depends="prepare">
        <echo message="Compile source code" />
    </target>

    <target name="copy-resources" depends="prepare">
        <echo message="Copy application resources" />
    </target>

    <target name="package" depends="compile,copy-resources">
        <echo message="Create application package" />
    </target>
</project>
~~~

When running target `package`, the order can be read as follows:

~~~text
prepare
   |
   +----> compile --------+
   |                      |
   +----> copy-resources -+----> package
~~~

The execution sequence is:

1. `prepare` creates the output directory.
2. `compile` runs after `prepare` to compile the source code.
3. `copy-resources` runs after `prepare` to copy resources.
4. `package` runs after both `compile` and `copy-resources` have finished.

In the list `depends="compile,copy-resources"`, Ant processes the `compile` branch first and then the `copy-resources` branch. If changed to `depends="copy-resources,compile"`, the order of the two branches changes according to that list, while both must still finish before `package`.

It is important to distinguish dependency order from the declaration order of targets in the XML file. Placing the `compile` target before the `package` target in the buildfile does not automatically create a dependency relationship. For `package` to wait for `compile`, you must declare `depends` or design an appropriate relationship. Use `depends` to express the required order rather than relying on the position of `<target>` elements in the file.

Tasks inside a target also have their own order: by default, Ant executes them sequentially in the order they appear inside the target. Therefore, a dependency target finishes before Ant begins the tasks of the dependent target; then the tasks of the current target run in their declared order.

## 3. Multiple dependencies and list order

A target can depend on one or more targets. When there are multiple direct dependencies, the list in the `depends` attribute determines the order in which Ant traverses those branches.

Example:

~~~xml
<target name="first">
    <echo message="First prerequisite" />
</target>

<target name="second">
    <echo message="Second prerequisite" />
</target>

<target name="final" depends="first,second">
    <echo message="Final step" />
</target>
~~~

When running `ant final`, Ant executes `first`, then `second`, and finally `final`. If the list is changed to `depends="second,first"`, the order of the two prerequisite targets also swaps.

If targets have nested dependencies, Ant processes the prerequisite before the target that needs it. Example:

~~~xml
<target name="base">
    <echo message="Base" />
</target>

<target name="compile" depends="base">
    <echo message="Compile" />
</target>

<target name="verify" depends="compile">
    <echo message="Verify" />
</target>

<target name="package" depends="compile,verify">
    <echo message="Package" />
</target>
~~~

When `package` requires `compile` and `verify`, Ant follows the `compile` branch first. Next, when processing `verify`, its dependency `compile` has already been executed, so Ant does not run `compile` again. After that, `package` runs.

The sequence is `base`, `compile`, `verify`, `package`. This example also shows that a target referenced both directly and indirectly is still processed according to its dependency relationships, rather than causing a new execution each time its name appears in a list.

## 4. Shared dependencies: one prerequisite serving multiple targets

In real projects, multiple tasks often need the same setup step. For example, both `compile` and `copy-resources` need the build directory to exist; both `test` and `package` need compiled source code.

Instead of duplicating directory-creation tasks in each target, extract the shared step into its own target:

~~~xml
<project name="shared-prerequisite" default="release">
    <target name="prepare" description="Create build directories">
        <mkdir dir="build/classes" />
        <mkdir dir="build/test-classes" />
    </target>

    <target name="compile" depends="prepare"
            description="Compile application sources">
        <javac srcdir="src/main/java"
               destdir="build/classes"
               includeantruntime="false" />
    </target>

    <target name="copy-resources" depends="prepare"
            description="Copy application resources">
        <copy todir="build/classes">
            <fileset dir="src/main/resources" />
        </copy>
    </target>

    <target name="verify" depends="compile"
            description="Run verification steps">
        <echo message="Run verification checks here" />
    </target>

    <target name="package" depends="compile,copy-resources"
            description="Create the application JAR">
        <jar destfile="build/app.jar" basedir="build/classes" />
    </target>

    <target name="release" depends="verify,package"
            description="Prepare the release artifact">
        <echo message="Release artifact is ready" />
    </target>
</project>
~~~

The dependency graph of `release` can be represented as follows:

~~~text
release
  |
  +----> verify
  |        |
  |        +----> compile
  |                 |
  |                 +----> prepare
  |
  +----> package
           |
           +----> compile       (already executed)
           |        |
           |        +----> prepare (already executed)
           |
           +----> copy-resources
                    |
                    +----> prepare (already executed)
~~~

With the command `ant release`, the execution sequence is:

1. `prepare`: creates the required directories.
2. `compile`: compiles the source code.
3. `verify`: performs verification steps.
4. `copy-resources`: copies resources.
5. `package`: creates the JAR file.
6. `release`: completes release preparation.

The `prepare` target is a shared prerequisite of `compile` and `copy-resources`. The `compile` target is also shared by `verify` and `package`. Ant executes each target only once in the same build run, so when `package` requires `compile` again, `compile` is not run repeatedly.

This is an important organizational pattern when a buildfile has multiple branches. A preparation target can serve multiple downstream targets without duplicating the same group of tasks in multiple places.

## 5. Ant executes a target only once within the same build run

When Ant processes a target's dependencies, it tracks which targets have already been executed. If a target appears in multiple branches of the graph, Ant skips subsequent encounters within the same build run.

Example:

~~~xml
<target name="init">
    <echo message="Initialize once" />
</target>

<target name="compile" depends="init">
    <echo message="Compile" />
</target>

<target name="test" depends="init">
    <echo message="Test" />
</target>

<target name="all" depends="compile,test">
    <echo message="All done" />
</target>
~~~

When running `ant all`, the `init` target prints its message only once. Even though both `compile` and `test` depend on `init`, Ant does not execute `init` again when moving from the `compile` branch to the `test` branch.

The scope of this rule is a single Ant execution. If you run two independent Ant commands, such as:

~~~bash
ant compile
ant test
~~~

each command is a separate build run. The `init` target can run once in the first command and once again in the second command.

Similarly, if you invoke multiple targets on the same command line:

~~~bash
ant compile test
~~~

Ant processes the requested targets in command-line order; a target already executed in that run is not executed again simply because the next target also depends on it.

Do not confuse the "once per build run" rule with output-file checking mechanisms. Ant does not automatically conclude that a target does not need to run just because a destination file already exists. If a target is in the dependency graph and has not yet executed in the current run, that target is still processed. Whether a task skips work depends on that task's logic, conditions, and specific configuration.

## 6. What is a target cycle?

A valid dependency graph must be directed from prerequisite steps toward the steps that need them without circling back to a target already on the path. If a target depends directly or indirectly on itself, the buildfile creates a cycle (circular dependency).

Direct cycle:

~~~xml
<target name="compile" depends="package">
    <echo message="Compile sources" />
</target>

<target name="package" depends="compile">
    <echo message="Create package" />
</target>
~~~

Here:

- `compile` requires `package` to run first.
- `package` in turn requires `compile` to run first.

Ant cannot find which target should run first. When analyzing dependencies, Ant detects the cycle and reports a circular dependency error. The build cannot execute this target graph in any valid order.

A cycle can also involve three or more targets:

~~~xml
<target name="prepare" depends="package" />
<target name="compile" depends="prepare" />
<target name="package" depends="compile" />
~~~

Here the relationships are: `package` requires `compile`, `compile` requires `prepare`, and `prepare` requires `package`. Even though no target depends directly on itself, the path loops back to the starting point, so it is still a cycle.

## 7. How to identify and fix dependency cycles

When Ant reports a circular dependency, read the target names in the error message to trace the looping path. Then review the practical meaning of each target: which step produces input data, which step consumes that data, and which step should only run last.

A helpful troubleshooting workflow:

1. Identify the first target appearing in the cycle and trace the relevant `depends` attributes.
2. Redraw the prerequisite → target relationships to see the returning path.
3. Identify the shared setup step that was declared in the wrong direction or attached to too many targets.
4. Extract the shared work into a foundational target, and have the consuming targets depend on that foundational target.
5. Remove the reverse `depends` relationship; maintain a one-way flow from preparation, compilation, verification, to packaging.
6. Re-run the root target and inspect the order of messages or actual tasks.

For example, if an old buildfile declared `compile` depending on `package` because `compile` needed a directory created by `package`, while `package` depended on `compile`, extract the directory-creation operation out of `package`:

~~~xml
<target name="prepare">
    <mkdir dir="build/classes" />
</target>

<target name="compile" depends="prepare">
    <javac srcdir="src/main/java"
           destdir="build/classes"
           includeantruntime="false" />
</target>

<target name="package" depends="compile">
    <jar destfile="build/app.jar" basedir="build/classes" />
</target>
~~~

Now `prepare` creates the required input, `compile` uses that directory to produce bytecode, and `package` uses the bytecode to build the JAR. Dependencies flow in one direction and no target needs a downstream target to loop back to it.

If two pieces of work genuinely need each other's data, do not solve this by making two targets depend on each other in a circle. Split the workflow into smaller stages: the first target creates intermediate data, the second target processes it, and an orchestration target invokes the stages in order. If the work is inherently an iterative algorithm, implement the loop inside a specialized task or program instead of modeling a loop with `depends`.

## 8. Distinguishing dependencies from other mechanisms

The `depends` attribute only describes ordering between targets. It is not a tool for managing all build state.

| Mechanism | Purpose | Example |
|---|---|---|
| `depends` | Ensure prerequisite targets run before the current target | `package` depends on `compile` |
| `if` / `unless` on target | Condition determining whether the current target is executed | Run target only when a property is set or not set |
| Conditions and properties | Determine configuration values or check state | Check property, file, directory |
| Task | Perform concrete work | `javac`, `copy`, `jar`, `delete` |
| Tasks sensitive to input/output files | Decide how to process based on data and file state | `javac` skips some sources that do not need recompilation |

A target can have dependencies even when the target itself is skipped by an `if` or `unless` condition. Targets declared in `depends` remain prerequisites that Ant must process according to the graph. Therefore, do not use conditions on a target as a substitute for designing dependencies in the right direction.

Similarly, declaring `depends` does not by itself guarantee that output files are always up to date, does not download libraries, and does not resolve library dependency conflicts. Those requirements need the appropriate tasks, configuration, and tools.

## 9. Common design mistakes

### 9.1. Repeating the same preparation task in multiple targets

If both `compile` and `test` need to create a build directory, copying the same `mkdir` task into both targets duplicates configuration. Extract a shared `prepare` target and have the targets that need it declare `depends="prepare"`.

### 9.2. Declaring `depends` in the reverse direction

If `package` needs class files produced by `compile`, `package` must depend on `compile`. Declaring `compile` as depending on `package` reverses the data relationship and can create a cycle.

### 9.3. Assuming a target appearing earlier in XML will automatically run first

The order of `<target>` elements in a buildfile does not replace `depends` relationships. Explicitly declare prerequisites so both readers and Ant understand the required order.

### 9.4. Declaring a prerequisite multiple times expecting it to run again

A target is executed only once within the same build run. If the same operation needs to run at two different times, split it into two targets with distinct purposes, or redesign the task flow; you cannot force Ant to re-run the same target simply by listing its name on multiple branches.

### 9.5. Arbitrarily using the `clean` target as a shared dependency

If every target depends on `clean`, every run of `compile` or `test` deletes previous outputs. This can slow down builds and destroy outputs that could be reused. Normally, `clean` should be a target users invoke explicitly when they want to clean up, or placed inside an intentional composite target.

### 9.6. Creating an orchestration target while still declaring reverse dependencies

An `all` or `release` target can gather multiple work branches. However, component targets should not depend backward on the orchestration target. Only the orchestration target should depend on the component targets, in one clear direction.

## 10. Principles for organizing maintainable dependencies

- **Model after data flow.** The step that creates inputs runs before the step that consumes those inputs.
- **Extract shared prerequisites.** If multiple targets need the same step, create a foundational target with a name expressing its purpose.
- **Keep dependencies one-way.** Organize along stages such as `prepare → compile → verify → package → release`.
- **Use the `depends` list intentionally.** The order of target names in the list is the order in which Ant processes direct branches.
- **Do not rely on declaration position in XML.** Declare relationships with `depends` so the execution flow is explicit.
- **Avoid overly large targets.** A target should represent a single stage with an easy-to-understand goal.
- **Verify using a realistic root target.** Run the composite target and observe task order to catch missing or misdeclared prerequisites.
- **Keep supporting targets independent of orchestration targets.** Child targets should not depend backward on `all` or `release`.

## 11. Conclusion

The `depends` attribute builds the execution graph of an Ant buildfile. Ant processes prerequisites before the targets that need them, preserves order along the dependency list, and executes each target only once within the same build run, even when that target is a shared prerequisite across multiple branches. A valid dependency graph must have no cycles; if a target directly or indirectly depends on itself, Ant reports an error and cannot complete the execution order.

When designing a buildfile, start from data flow and the actual order of work. Separate shared setup steps, declare relationships in one direction, and place orchestration targets downstream of component targets. This organization makes the build easy to read, easy to extend, and easy to diagnose when a step runs in the wrong order.
