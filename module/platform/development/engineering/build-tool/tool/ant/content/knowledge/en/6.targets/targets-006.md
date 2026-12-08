# Target Conditions if and unless

In Apache Ant, a `target` groups tasks into a step of the build process. The `depends` attribute specifies which targets must run first; the `if` and `unless` attributes allow Ant to decide whether to execute the body of the current target based on property state.

These two attributes are commonly used to enable or skip a step such as integration tests, release packaging, documentation generation, or running a task that applies only to a specific environment. To use them properly, distinguish between checking whether a property is set and checking a property's value, and understand the order in which Ant processes dependencies.

## 1. Basic syntax

`if` requires a property to be set for the target body to execute. `unless` requires the specified property not to be set for the target body to execute.

```xml
<target name="publish" if="release.enabled">
    <echo message="Publishing release" />
</target>

<target name="unit-test" unless="tests.disabled">
    <echo message="Running unit tests" />
</target>
```

In the example above:

- Target `publish` runs its inner tasks only when property `release.enabled` already exists.
- Target `unit-test` runs its inner tasks when property `tests.disabled` does not exist yet.
- If the condition is not satisfied, Ant skips the body of the corresponding target.

Both attributes can be used simultaneously:

```xml
<target name="publish" if="release.enabled" unless="release.blocked">
    <echo message="Publishing release" />
</target>
```

The target above executes only when `release.enabled` is set and `release.blocked` is not set. In other words, all declared conditions must be satisfied together.

## 2. `if` and `unless` check property existence

The most important point is that Ant checks whether the property is set, rather than parsing the content of its value as a boolean.

| Property state | `if="flag"` | `unless="flag"` |
|---|---|---|
| Property is not set | Does not execute target | Executes target |
| Property is set to `true` | Executes target | Does not execute target |
| Property is set to `false` | Executes target | Does not execute target |
| Property is set to `0` or empty string | Executes target | Does not execute target |

Example:

```xml
<project name="property-presence" default="demo">
    <property name="feature.enabled" value="false" />

    <target name="demo" if="feature.enabled">
        <echo message="This target still runs" />
    </target>
</project>
```

Even though `feature.enabled` has the string value `false`, the property is still set. Therefore, target `demo` still runs.

This also affects how flags are passed from the command line. With the target:

```xml
<target name="test" unless="skip.tests">
    <echo message="Running tests" />
</target>
```

The following command skips the target body:

```shell
ant -Dskip.tests=true test
```

Even the command below skips the target body:

```shell
ant -Dskip.tests=false test
```

The reason is that both commands set the `skip.tests` property. The value `false` does not make the property unset.

## 3. Using the `condition` task when checking values or expressions

If you want to decide based on actual values—such as running integration tests only when `test.mode` equals `integration`—use the `condition` task to create a flag property. Then use that flag property name in `if` or `unless`.

```xml
<project name="conditional-test" default="test">
    <property name="test.mode" value="unit" />

    <condition property="run.integration.tests">
        <equals arg1="${test.mode}" arg2="integration" />
    </condition>

    <target name="test">
        <echo message="Run the regular test build" />
    </target>

    <target name="integration-test" depends="test" if="run.integration.tests">
        <echo message="Run integration tests" />
    </target>
</project>
```

The `condition` task sets `run.integration.tests` when its nested condition evaluates to true. If `test.mode` differs from `integration`, the flag property is not created. In that case, target `integration-test` is skipped.

The mode can be chosen from the command line:

```shell
ant -Dtest.mode=integration integration-test
```

When running this command, `test.mode` is passed from the outside, so the default value `unit` in the buildfile does not override it. The `equals` condition is true, the `run.integration.tests` property is set, and the integration target executes.

The `condition` task supports many condition types. Some common ones:

| Condition | Meaning | Example |
|---|---|---|
| `isset` | Checks whether a property is set | `<isset property="release.enabled" />` |
| `equals` | Compares two values | `<equals arg1="${test.mode}" arg2="integration" />` |
| `available` | Checks whether a file, directory, or resource is available | `<available file="${basedir}/config" type="dir" />` |
| `os` | Checks the operating system | `<os family="windows" />` |
| `and` | All child conditions are true | `<and>...</and>` |
| `or` | At least one child condition is true | `<or>...</or>` |
| `not` | Negates a child condition | `<not>...</not>` |

Example combining multiple conditions:

```xml
<property name="test.mode" value="unit" />

<condition property="run.integration.tests">
    <and>
        <equals arg1="${test.mode}" arg2="integration" />
        <available file="${basedir}/src/integration-test" type="dir" />
    </and>
</condition>

<target name="integration-test" if="run.integration.tests">
    <echo message="Integration test sources are available" />
</target>
```

The target executes only when the mode is `integration` and the integration test source directory exists. If either condition is false, `run.integration.tests` is not set.

## 4. Combining with target dependencies

`if` and `unless` only determine whether the body of the current target executes. Targets declared in `depends` are still processed before Ant evaluates the dependent target's condition.

Example:

```xml
<target name="prepare">
    <echo message="Preparing build environment" />
</target>

<target name="integration-test" depends="prepare" unless="skip.integration">
    <echo message="Running integration tests" />
</target>
```

When running:

```shell
ant -Dskip.integration=true integration-test
```

Ant still executes target `prepare` first. Afterward, Ant sees that `skip.integration` is set, so it skips the tasks inside `integration-test`.

Therefore, do not think of `unless` on a target as an off switch for that target's entire dependency graph. If you want to skip a branch of work, place the condition on each target belonging to the controlled branch, or design dependencies so shared steps and optional steps are clearly separated.

Example placing the same flag on the dedicated steps of the integration test branch:

```xml
<target name="prepare-integration" if="run.integration.tests">
    <echo message="Preparing integration test data" />
</target>

<target name="integration-test"
        depends="prepare-integration"
        if="run.integration.tests">
    <echo message="Running integration tests" />
</target>
```

When `run.integration.tests` is not set, the bodies of both targets are skipped. If `prepare-integration` also depends on other targets, those dependencies are still processed under the same rule; you must place conditions on each step belonging to the optional branch if you want to skip their bodies.

A shared dependency like `compile` can remain unconditional if other work also needs the compilation output. Skipping a test target does not mean compilation must also be skipped.

## 5. Properties must be set at the right time

Ant evaluates the condition when preparing to execute a target. Because dependencies execute before the current target, a dependency can set a property that a downstream target uses in `if` or `unless`.

```xml
<target name="detect-platform">
    <condition property="is.windows">
        <os family="windows" />
    </condition>
</target>

<target name="windows-package" depends="detect-platform" if="is.windows">
    <echo message="Creating the Windows package" />
</target>
```

The processing sequence is:

1. Ant runs `detect-platform` because it is a dependency of `windows-package`.
2. The `condition` task checks the operating system and sets `is.windows` if running on Windows.
3. Ant evaluates the condition on `windows-package`.
4. If `is.windows` is set, the target body runs; if not, the body is skipped.

Conversely, if a property is set only inside a target that is not on a dependency path already run before the target checking it, you cannot assume that property already exists. Declare dependency relationships so the order of flag initialization is explicit.

## 6. Ant properties are set-once

Ant properties are essentially immutable once set. A subsequent declaration typically does not change an existing value. This is important when combining default properties, command-line properties, and properties produced by `condition`.

Example:

```xml
<property name="test.mode" value="unit" />
```

If the user runs:

```shell
ant -Dtest.mode=integration integration-test
```

The `integration` value from the command line already exists before the buildfile applies the default value. Because properties are not overwritten, `test.mode` remains `integration`.

With `condition`, the target property is set only when the expression is true. If the target property was already set earlier, the task cannot use it to change state to a different value. Therefore:

- Choose purposeful flag property names, such as `run.integration.tests` or `skip.documentation`.
- Do not reuse one property as a flag for multiple conditions with different meanings.
- Place default values in appropriate locations and allow users to override them via `-D` when needed.
- If state must be computed across multiple cases, create separate result properties instead of trying to reassign the same property.

## 7. Complete buildfile example

The example below runs unit tests by default. Users can opt to run integration tests with `-Dtest.mode=integration`. The integration target runs only when the mode matches and the integration source directory exists.

```xml
<project name="conditional-build" default="build">

    <!-- Default value; can be overridden with -Dtest.mode=... -->
    <property name="test.mode" value="unit" />

    <!-- Set the flag only when both conditions are true -->
    <condition property="run.integration.tests">
        <and>
            <equals arg1="${test.mode}" arg2="integration" />
            <available file="${basedir}/src/integration-test" type="dir" />
        </and>
    </condition>

    <target name="compile">
        <mkdir dir="build/classes" />
        <echo message="Compile application sources" />
    </target>

    <target name="unit-test" depends="compile" unless="tests.disabled">
        <echo message="Run unit tests" />
    </target>

    <target name="prepare-integration" if="run.integration.tests">
        <echo message="Prepare integration test environment" />
    </target>

    <target name="integration-test"
            depends="compile,prepare-integration"
            if="run.integration.tests">
        <echo message="Run integration tests" />
    </target>

    <target name="build" depends="unit-test,integration-test" />

</project>
```

Several ways to run:

```shell
# Run build with the default unit mode
ant build

# Select integration mode
ant -Dtest.mode=integration build

# Set flag to skip the unit-test target body
ant -Dtests.disabled=true unit-test
```

When running `ant build`, `test.mode` defaults to `unit`, so `run.integration.tests` is not set and the bodies of `prepare-integration` and `integration-test` are skipped. Target `compile` still runs because it is a declared dependency.

When running with `-Dtest.mode=integration`, if the integration test source directory exists, the condition successfully creates `run.integration.tests`. Both the preparation and integration test targets execute. If the directory does not exist, the integration branch is skipped.

In this example, both `unit-test` and `integration-test` depend on `compile`. Ant only needs to execute `compile` once within the same build run. The `tests.disabled` flag controls only the `unit-test` body; the `compile` dependency still runs.

## 8. Common mistakes and how to fix them

| Usage or symptom | Why it happens | How to fix |
|---|---|---|
| `if="feature.enabled"` yet property has value `false` and target still runs | `if` checks whether the property exists | Use `condition` to check the value and create a flag set only when the condition is true |
| `unless="skip.tests"` yet passing `-Dskip.tests=false` still skips the target | The property is set even though its value is `false` | Do not use the string `false` as an unset state; create a dedicated condition flag or pass the property only when enabling the flag |
| Writing `if="${feature.enabled}"` | Ant treats the expanded property value as the name of the property to check; that is not how boolean checks work | Use `if="feature.enabled"` if you only need an existence check, or use `condition` if you need value comparison |
| Target is skipped yet dependencies still run | Dependencies are processed before Ant evaluates `if`/`unless` of the current target | Place conditions on each target in the optional branch or separate shared dependencies from the optional branch |
| Target does not run even though condition should be true | The flag property was not set at the time the target was evaluated | Check whether the target creating the flag is in a dependency that ran beforehand |
| Property value does not change after a new declaration | Ant properties are set once | Choose separate flag names and establish defaults/overrides clearly from the start |
| Complex conditions are hard to read when encoded in target attributes | `if` and `unless` accept only a property name, not logical expressions | Extract the expression into a `condition` task, then reference the result property |

## 9. Sequence for designing target conditions

When adding a condition to a target, clearly identify what state allows that step to run. Then:

1. Decide whether the condition only needs to check property existence or must compare values, files, operating system, or multiple expressions.
2. If only checking existence, use `if="property.name"` or `unless="property.name"` directly.
3. If an expression is needed, use the `condition` task to set a flag property when the expression is true.
4. Ensure the flag property is set before Ant evaluates the target, usually by placing the flag-creating task at top level or in an appropriate dependency.
5. Inspect the dependency graph: a target's condition does not automatically prevent its dependencies from running.
6. Run the build with both the property set and unset to observe both branches.

`if` and `unless` help buildfiles describe conditional steps using properties, keeping targets clear and reusable. When complex logic is needed, the `condition` task is responsible for computing state; `if` and `unless` simply use the resulting property to decide whether the target body executes.
