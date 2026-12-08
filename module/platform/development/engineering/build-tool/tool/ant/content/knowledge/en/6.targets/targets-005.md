# Re-execution Behavior When Invoking Multiple Targets or Starting a New Ant Run

In a buildfile, multiple targets often share setup steps. For example, both `compile-api` and `compile-web` need the `prepare` target to create output directories. When both targets are invoked within the same Ant run, the shared preparation step only needs to execute once. However, if Ant is run again, Ant starts a new build run and the required targets will be executed again.

Understanding the scope of a single run helps avoid confusion between two situations: a target referenced by multiple dependency branches within one build, and a target invoked again in a new Ant process.

## 1. A target executes only once within the same project execution

Ant organizes targets by dependency relationships. When one target needs another target to run first, the `depends` declaration describes that relationship.

Example:

```xml
<project name="shared-targets" default="build-all" basedir=".">

    <target name="prepare">
        <echo message="Preparing output directories"/>
        <mkdir dir="build"/>
    </target>

    <target name="compile-api" depends="prepare">
        <echo message="Compiling API"/>
    </target>

    <target name="compile-web" depends="prepare">
        <echo message="Compiling Web"/>
    </target>

    <target name="build-all" depends="compile-api,compile-web">
        <echo message="Build completed"/>
    </target>

</project>
```

The dependency graph has the form:

```text
                  build-all
                  /       \
                 /         \
          compile-api    compile-web
                 \         /
                  \       /
                   prepare
```

When running:

```sh
ant build-all
```

Ant needs to execute `prepare` before `compile-api` and `compile-web`. Even though `prepare` is referenced by two branches, this target executes only once during the current build run. When Ant reaches the second branch, it recognizes that `prepare` has already been processed and does not run that target's body again.

This is the general rule: within the same project execution, each target is executed at most once, even when multiple dependent targets require it.

## 2. Invoking multiple targets on the same command line

Ant allows passing multiple target names in a single invocation:

```sh
ant compile-api compile-web
```

With the buildfile from the previous section, the processing order is:

1. Ant processes `compile-api`'s prerequisite `prepare`.
2. Ant executes `compile-api`.
3. Ant processes `compile-web`'s prerequisite `prepare`; since this target already ran, it is skipped.
4. Ant executes `compile-web`.

Therefore, the message `Preparing output directories` appears only once in the log of the command above.

The same happens if the same target is requested directly multiple times in the list:

```sh
ant prepare compile-api prepare compile-web
```

Within the same run, target `prepare` is not executed again at the third position. Ant records that the target has completed during the current project execution.

Targets passed on the command line are processed in the requested order while still respecting each target's prerequisites. If the second target needs a target that was already run by the first target, that shared prerequisite does not run again.

## 3. Starting a new Ant run executes targets again

The run-once rule applies only within the scope of a single project execution. Each separate `ant` command starts a new build run with fresh target execution state.

For example, running the following two commands in two separate terminal invocations:

```sh
ant compile-api
ant compile-web
```

First run:

- Ant executes `prepare`.
- Ant executes `compile-api`.
- The build run ends.

Second run:

- Ant initializes a new build run.
- Target `prepare` executes again because target execution state from the previous run is not retained for reuse.
- Ant executes `compile-web`.

Therefore, the message `Preparing output directories` appears in both invocations. The fact that `prepare` ran in the previous Ant process does not cause Ant to automatically skip the target in the new process.

Ant does not store a list of previously executed targets across command-line invocations to skip targets on the next run. If you want to skip work already completed in a prior build run, you must use output-state checking mechanisms or task-specific incremental capabilities.

## 4. Comparing target invocation scenarios

| Scenario | Does the shared target re-run? | Reason |
|---|---|---|
| A dependency target referenced by multiple branches in the same build run | No | Ant executes a target only once per project execution |
| Invoking two targets on the same command line with a shared prerequisite | No | The prerequisite already run for the first target is reused in the same run |
| Passing the same target name twice in one command's target list | No | The target is already marked as executed in the current run |
| Running `ant` commands in two separate invocations | Yes | Each invocation creates fresh execution state |
| Running a target via an `antcall` invocation | Potentially yes | `antcall` executes the target in its own project context |

The key point is identifying the run boundary. Two targets invoked sequentially in the same command are not the same as two separate Ant commands.

## 5. Distinguishing target re-execution from task re-execution

A target is a group of tasks. When a target executes, the tasks inside it are processed in their declared order. If the target does not execute again in the same build run, its tasks also do not re-run simply because another branch references that target.

Example:

```xml
<target name="prepare">
    <echo message="Prepare task runs"/>
    <mkdir dir="build"/>
    <echo message="Prepare finished"/>
</target>
```

If two different targets both depend on `prepare`, the `echo` tasks inside `prepare` run only once within the same Ant run. When a new Ant run is started, they run again.

However, a task being invoked again does not mean it always modifies files. Many Ant tasks have built-in logic to avoid unnecessary operations. For example, the copy task can skip destination files that are already newer than sources under default timestamp rules; the Java compilation task can compile only sources that need updating.

Therefore, distinguish between:

- **Target execution:** Whether Ant executes the target in the current build run.
- **Task execution:** Whether the tasks inside the target are invoked.
- **Task work:** When invoked, whether the task actually rewrites files or makes changes, or detects that outputs are already up to date.

Ant may invoke a target and its tasks in a new run, while a specific task still does not need to rewrite every output if the data is already up to date.

## 6. Targets do not automatically become incremental across runs

Suppose target `generate-report` contains a task that creates a report. After running successfully, the next Ant invocation still executes that target if it is requested or is a prerequisite of a requested target.

```xml
<target name="generate-report">
    <echo message="Generating report"/>
    <!-- Tasks that generate the report go here. -->
</target>
```

Ant does not infer that the report is still fresh simply because the target succeeded last time. If you want to avoid regenerating the report when inputs have not changed, the buildfile must express that condition using checking tasks such as `<uptodate>`, `<available>`, `<condition>`, or an appropriate task's incremental mechanism.

As a simple example, use `<uptodate>` to set a property when the output file is already newer than the source file:

```xml
<project name="incremental-example" default="build" basedir=".">

    <property name="src.file" location="src/input.txt"/>
    <property name="output.file" location="build/output.txt"/>

    <target name="check-output">
        <uptodate property="output.current"
                  targetfile="${output.file}"
                  srcfile="${src.file}"/>
    </target>

    <target name="generate" depends="check-output" unless="output.current">
        <mkdir dir="build"/>
        <copy file="${src.file}" tofile="${output.file}"/>
        <echo message="Output generated"/>
    </target>

    <target name="build" depends="generate"/>

</project>
```

In this example, target `check-output` checks the timestamp relationship between source and output. If the output exists and is newer than the source, `<uptodate>` sets the `output.current` property. The `unless` attribute on target `generate` causes the target body to be skipped when that property is set.

Note that prerequisite targets are still processed before the `if` or `unless` condition decides whether to execute the target body. A condition on a target does not prevent Ant from running that target's dependencies.

This is an example illustrating how to make decisions based on file state. For a real build, choose conditions and tasks suited to your project's input types, outputs, multiple sources, and deletion/update requirements.

## 7. `antcall` and invoking a target in a different project context

Besides `depends` relationships, Ant has the `<antcall>` task to invoke another target in the same buildfile:

```xml
<project name="antcall-example" default="main" basedir=".">

    <target name="prepare">
        <echo message="Prepare target executed"/>
    </target>

    <target name="main">
        <antcall target="prepare"/>
        <antcall target="prepare"/>
    </target>

</project>
```

`antcall` runs the specified target in a separate project context. Because each invocation creates its own execution context, target `prepare` can execute again on each `antcall` invocation, even if it already executed in the main build's project context.

Do not use `<antcall>` merely to express ordinary prerequisites. For dependency relationships between targets, prefer `depends`:

```xml
<target name="prepare">
    <mkdir dir="build"/>
</target>

<target name="compile" depends="prepare">
    <echo message="Compile after prepare"/>
</target>
```

`depends` tells Ant that the targets belong to the same execution graph and allows shared prerequisites to run only once per build run. `antcall` is appropriate for situations requiring a target to run in a separate project context, though it makes execution flow more complex and has its own property-passing rules.

## 8. Side effects to consider when a target re-runs

Because a target will execute in every new Ant run, consider tasks with side effects:

- `<mkdir>` can re-run safely if the path is already a directory.
- `<echo>` prints its message again every time the target executes.
- `<copy>` or `<move>` can modify files depending on options and source/destination state.
- `<delete>` can remove data if the target is invoked again.
- Tasks that run scripts or call external programs can repeat actions outside Ant.
- Tasks that upload/download data or call remote services can send requests again on every run.

Do not rely on a target running only once across the project's history. The run-once rule is confined to a single project execution; a new run can repeat every side effect of the target.

If a target performs operations that should not be repeated, add state-checking conditions, design operations to be safe when re-run, or separate steps that require control. For operations with external consequences, define clear execution conditions before including them in the default target.

## 9. Observing how many times a target executes

The `<echo>` task is a simple way to observe which targets execute and how many times:

```xml
<project name="execution-count" default="all" basedir=".">

    <target name="common">
        <echo message="COMMON TARGET"/>
    </target>

    <target name="first" depends="common">
        <echo message="FIRST TARGET"/>
    </target>

    <target name="second" depends="common">
        <echo message="SECOND TARGET"/>
    </target>

    <target name="all" depends="first,second"/>

</project>
```

Try running these in turn:

```sh
ant all
ant first second
ant first
ant second
```

Observe how many times `COMMON TARGET` appears:

- In `ant all`, the message appears once even though both `first` and `second` depend on `common`.
- In `ant first second`, the message also appears once because both targets are invoked within the same Ant run.
- In `ant first` followed by `ant second` as two separate commands, the message appears once in each command because each command is a new run.

You can increase log verbosity with:

```sh
ant -verbose all
```

When you need to check which targets are selected, which dependencies are processed, and which targets are skipped because they already ran, verbose logs help trace the execution order.

## 10. Common misconceptions

| Symptom | Cause | How to understand or handle |
|---|---|---|
| Setup target runs once even with two dependent branches | Ant executes a target only once within the same project execution | This is expected behavior; use `depends` to share prerequisites |
| Setup target runs again on a second Ant command | A new command creates a new project execution | If old work should be skipped, add output-checking or incremental mechanisms |
| Calling a target twice on the same command line does not run tasks a second time | The target was already executed in the current run | To run in a separate context, consider `antcall` when truly needed |
| Target re-runs yet output files do not change | The task may skip work when outputs are already up to date | Distinguish target execution from whether the task rewrites files |
| Target re-executes and repeats side effects | A new build executes the target again | Design tasks to be idempotent or check conditions before acting |
| Using `antcall` makes properties or execution order confusing | `antcall` creates a separate project context and has its own property rules | Prefer `depends` for standard prerequisite relationships |

## 11. Checklist when designing shared targets

- [ ] Identified which targets are shared prerequisites of multiple branches.
- [ ] Declared `depends` relationships accurately for steps that truly must run beforehand.
- [ ] Understood that a shared target runs only once within the same project execution.
- [ ] Understood that a new Ant command starts with fresh target execution state.
- [ ] Avoided confusing target re-execution with guaranteed rewriting of all output files.
- [ ] Added state checks or incremental behavior if work already updated in a previous run should be skipped.
- [ ] Considered side effects when a target is invoked again in subsequent builds.
- [ ] Used `antcall` only when a separate project context is needed, not as a substitute for ordinary `depends`.

When you properly distinguish the scope of a single Ant run, you can design shared targets cleanly, avoid unnecessary repeated execution within the same build, and intentionally control work that needs to repeat in subsequent builds.
