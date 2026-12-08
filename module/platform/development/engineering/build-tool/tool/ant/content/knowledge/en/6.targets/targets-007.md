# Timing of Condition Evaluation After Processing depends

In Apache Ant, a target can use the `if` or `unless` attribute to decide whether to execute the tasks inside the target. A common point of confusion is when Ant evaluates the condition: **Ant executes the targets declared in `depends` first, and only then evaluates `if` or `unless` on the current target.**

This allows a dependent prerequisite target to prepare properties or check file state, after which the downstream target uses that result to decide whether to run its own work. At the same time, it also means that a skipped target may still have caused all of its dependencies to run.

## 1. How do target conditions work?

A target can declare `if` or `unless`:

```xml
<target name="publish" depends="prepare" if="publish.enabled">
    <echo message="Publishing artifact"/>
</target>
```

- `if="publish.enabled"`: Ant runs the tasks in the target when property `publish.enabled` is set.
- `unless="publish.enabled"`: Ant runs the tasks in the target when property `publish.enabled` is not set.

These two attributes check **whether the property exists**, rather than parsing the property's content as a boolean value. If the property exists with the string value `false`, the `if` condition is still considered satisfied; `unless` also treats that property as set.

When a target has `depends`, the processing order is:

```text
Invoke target publish
        |
        v
Execute targets in depends
        |
        v
Evaluate if / unless of publish
        |
        +---- Condition met ----> Run tasks in publish
        |
        +---- Condition not met -> Skip tasks in publish
```

The condition is evaluated when Ant prepares to execute the target, after its dependencies finish. Ant does not check `publish`'s condition first to decide whether to run `prepare`.

## 2. Properties set by dependencies can control downstream targets

The following example has a preparation target that sets a property and a target that executes work only when that property exists:

```xml
<project name="conditional-build" default="publish" basedir=".">
    <target name="prepare">
        <echo message="Preparing publish settings"/>
        <property name="publish.enabled" value="yes"/>
    </target>

    <target name="publish" depends="prepare" if="publish.enabled">
        <echo message="Publishing artifact"/>
    </target>
</project>
```

Run:

```bash
ant publish
```

The sequence of events is:

1. Ant begins processing target `publish`.
2. Because `publish` depends on `prepare`, Ant executes `prepare` first.
3. The `<property>` task inside `prepare` sets property `publish.enabled`.
4. After dependencies finish, Ant evaluates `if="publish.enabled"`.
5. The property exists, so Ant executes the `<echo>` task of target `publish`.

If target `prepare` did not set property `publish.enabled`, the tasks in `publish` would be skipped. This is an intentional use of evaluating conditions after dependencies: a dependency can detect or prepare state that the main target requires.

## 3. Dependencies still run when the main target is skipped

This is the most important consequence of the processing order above. A target's `if` or `unless` condition determines only whether the tasks belonging to that target execute. It does not stop Ant from running targets in `depends`.

Example:

```xml
<project name="conditional-build" default="publish" basedir=".">
    <target name="prepare">
        <echo message="Preparing files"/>
    </target>

    <target name="publish" depends="prepare" if="publish.enabled">
        <echo message="Publishing artifact"/>
    </target>
</project>
```

Run when the property is not set:

```bash
ant publish
```

Result in terms of execution flow:

```text
Preparing files
publish: skipped because publish.enabled is not set
```

Target `prepare` still runs and prints its message. Afterward, Ant evaluates `publish`'s condition, finds that the property does not exist, and skips the `echo` task inside `publish`.

Therefore, do not put expensive work or work with side effects into a target's dependencies hoping that the main target's condition will prevent that work. If an entire chain of work needs to be conditional, conditions must be designed for the targets that actually need to be skipped, or the target invocation flow must be reorganized.

## 4. Using condition to check values instead of only checking existence

The `if` attribute on a target does not mean the property's value must be `true`. Example:

```xml
<property name="publish.enabled" value="false"/>

<target name="publish" if="publish.enabled">
    <echo message="Publishing artifact"/>
</target>
```

Target `publish` still runs because `publish.enabled` is set. Ant does not convert the string `false` into boolean false when handling the classic target `if` attribute.

If you need to check a value, use the `<condition>` task so a result property is set only when the expression is true:

```xml
<project name="conditional-build" default="publish" basedir=".">
    <property name="environment" value="dev"/>

    <target name="prepare">
        <condition property="publish.enabled">
            <equals arg1="${environment}" arg2="production"/>
        </condition>
    </target>

    <target name="publish" depends="prepare" if="publish.enabled">
        <echo message="Publishing production artifact"/>
    </target>
</project>
```

Run with the default environment:

```bash
ant publish
```

Property `environment` has the value `dev`, the `equals` expression is false, and `publish.enabled` is not created. After target `prepare` finishes, `publish`'s condition is not met, so its inner task is skipped.

Run with the production environment:

```bash
ant -Denvironment=production publish
```

The command-line property is available before targets run. Inside `prepare`, the `<condition>` task compares values and sets `publish.enabled` when the environment is `production`. When Ant evaluates target `publish` after its dependency, the property exists, so the target executes.

Note: do not use `-Dpublish.enabled=false` to represent an off state if the target uses `if="publish.enabled"`. That property still exists. Pass an input value such as `environment` or `publish.mode`, then use `<condition>` to create a separate flag property.

## 5. Using unless to skip a target when a property is set

`unless` expresses the inverse condition based on property existence. For example, target `upload` runs only when property `skip.upload` does not exist:

```xml
<target name="upload" depends="package" unless="skip.upload">
    <echo message="Uploading package"/>
</target>
```

If invoked as:

```bash
ant upload
```

and `skip.upload` is not set, Ant runs the tasks inside `upload` after `package` finishes.

If invoked as:

```bash
ant -Dskip.upload=yes upload
```

Ant still runs dependency `package` first. Afterward, property `skip.upload` is detected, so the tasks inside target `upload` are skipped.

| Property `skip.upload` | `unless` condition result | Tasks in `upload` |
|---|---|---|
| Not set | Met | Executed |
| Set to `yes` | Not met | Skipped |
| Set to `false` | Not met | Skipped |
| Set to empty string | Not met because property still exists | Skipped |

The specific value does not matter with classic `unless`; merely having the property exist causes the target to be skipped.

## 6. Using dependencies to detect file state

A practical scenario is checking whether an artifact already exists before performing the next step. The `<available>` task can set a property if a file exists.

```xml
<project name="artifact-flow" default="upload" basedir=".">
    <property name="dist.dir" location="${basedir}/dist"/>
    <property name="artifact.file" location="${dist.dir}/app.jar"/>

    <target name="check-artifact">
        <available file="${artifact.file}" property="artifact.ready"/>
    </target>

    <target name="upload" depends="check-artifact" if="artifact.ready">
        <echo message="Artifact exists. Upload can start."/>
    </target>

    <target name="report-missing" depends="check-artifact" unless="artifact.ready">
        <echo message="Artifact does not exist. Nothing to upload."/>
    </target>
</project>
```

When invoking `ant upload`, Ant runs `check-artifact` first. If the file exists, `<available>` sets `artifact.ready`, and target `upload` then executes. If the file does not exist, target `upload` is skipped.

When invoking `ant report-missing`, the same dependency executes first. If the file does not exist, `artifact.ready` is not set, so target `report-missing` runs. Within the same Ant invocation, a property once set cannot be unset or changed by another property declaration; if new state must be checked after files change, run a new build process or redesign the build flow to check at the right time.

This example shows that dependencies are not only for ensuring compile/package ordering. They can also prepare information so a downstream target can decide whether to perform its work.

## 7. A target's condition does not control its dependencies

Consider the following graph:

```text
deploy (if="deploy.enabled")
   |
   +-- depends: package
                    |
                    +-- depends: test
                                   |
                                   +-- depends: compile
```

When invoking `ant deploy`, Ant executes `compile`, then `test`, then `package`. Only after the dependency chain finishes does Ant check `deploy.enabled` to decide whether to run `deploy`'s tasks.

If `deploy.enabled` is not set, the deploy step is skipped, yet `compile`, `test`, and `package` have still run. This is not an Ant bug; it is the designed semantics of target conditions.

If the requirement is not to run `compile`, `test`, and `package` at all when not deploying, reconsider the target graph. You can split the steps into two different entry points, or use an orchestration target that does not declare expensive steps in `depends` and instead invokes the needed branch only once the condition is met. When designing conditional branches, ensure each target's dependencies still execute properly without accidentally skipping mandatory steps.

## 8. Distinguishing target conditions from task conditions

A condition placed on `<target>` determines whether the target runs its inner tasks after dependencies complete. This is the main topic of this lesson.

Ant also has task-level condition mechanisms. Since Ant 1.9.1, you can use the `ant:if` and `ant:unless` namespaces on tasks to check property state directly at the task level. Example:

```xml
<project name="task-condition"
         xmlns:if="ant:if"
         xmlns:unless="ant:unless">
    <target name="report">
        <echo message="Optional report"
              if:set="report.enabled"/>
        <echo message="Report disabled"
              unless:set="report.enabled"/>
    </target>
</project>
```

Task conditions are evaluated when that task is executed inside the target. They do not alter the processing order of target dependencies. Namespace syntax and condition types must match your project's Ant version; do not confuse task `if:set` syntax with the classic `if="property"` attribute on targets.

## 9. Common misconceptions

| Misconception | Actual behavior | How to handle |
|---|---|---|
| If a target's `if` is false, dependencies will not run | Dependencies run before the target's condition is evaluated | Put the condition on the exact targets to skip or reorganize the invocation flow |
| `if="flag"` checks whether `flag` equals `true` | It checks whether the property exists | Use `<condition>` to compare values and create a result property only when true |
| `unless="flag"` skips only when `flag` equals `true` | Any existing property triggers skipping, regardless of value | Use separate properties with clear conventions |
| Setting a property inside a target can control `if` on that same target | Target conditions are evaluated before tasks inside the target run | Set the property in a dependency or before invoking the target |
| Skipping a target means no work was executed | Dependencies may have already finished running | Inspect the full dependency graph when analyzing side effects |
| A property can be reassigned in a dependency after being set on the command line | Ant properties are immutable; already-set values usually are not overwritten | Use separate input properties and create new result properties |

## 10. Practice exercise

Create a `build.xml` with three targets `prepare`, `publish`, and `report`:

1. Inside `prepare`, use `<condition>` to set `publish.enabled` when property `environment` equals `production`.
2. Make `publish` depend on `prepare` and use `if="publish.enabled"`.
3. Make `report` depend on `prepare` and use `unless="publish.enabled"`.
4. Run `ant publish report` with the default environment `dev`, and note which target executes its task.
5. Run `ant -Denvironment=production publish report` and compare the results.
6. Add an `expensive-check` target to `publish`'s dependencies, put an `<echo>` in that target, and run with environment `dev`. Observe that `expensive-check` still runs even though the task in `publish` is skipped.
7. Try passing `-Dpublish.enabled=false` and explain why `if="publish.enabled"` is still satisfied.

After this exercise, learners should be able to explain when Ant evaluates `if`/`unless`, the difference between an existing property and a boolean-valued property, as well as the impact of target conditions on tasks in the dependency graph.

## 11. Takeaways for build design

When reading a target with `depends`, trace its dependencies first, and only then evaluate that target's condition. Properties created by dependencies can be used to enable or disable the task body of downstream targets. However, a target condition is not a switch wrapping its entire dependency graph.

Designing with this clearly in mind helps avoid accidentally running steps with side effects, prevents misunderstandings about skipped builds, and makes `build.xml` structure more predictable. Use `depends` to express required ordering; use `if`/`unless` to control a target's work based on previously prepared state.
