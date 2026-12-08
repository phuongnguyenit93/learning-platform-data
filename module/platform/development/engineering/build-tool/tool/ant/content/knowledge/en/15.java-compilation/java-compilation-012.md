# Handling Compilation Errors with failonerror and errorProperty

Apache Ant's `<javac>` task compiles Java source code. When the compiler detects errors, the build needs a clear response: stop immediately so subsequent steps do not run, or record the error state to perform some handling operations before failing with an appropriate message.

Two key attributes of the `<javac>` task are `failonerror` and `errorProperty`:

- `failonerror` determines whether the task fails the build immediately when compilation reports errors.
- `errorProperty` sets a property when compilation reports errors, allowing subsequent steps to inspect that status.

Understanding these two attributes properly helps choose between fail-fast and controlled error handling, while avoiding a build reporting success even though sources still have compilation errors.

## 1. Default Behavior of javac

A basic compile target:

```xml
<target name="compile">
    <mkdir dir="build/classes"/>

    <javac srcdir="src/main/java"
           destdir="build/classes"
           encoding="UTF-8"
           includeantruntime="false"/>
</target>
```

By default, `failonerror` is `true`. If the compiler reports errors, the `<javac>` task fails the build immediately. Ant displays compiler diagnostics and halts execution of subsequent tasks in the current flow.

For example, if `App.java` calls a nonexistent method, the compiler reports an error and the `compile` target does not complete. Targets depending on `compile`, such as `test` or `package`, do not run either.

This is the appropriate behavior for most standard builds: if source code fails to compile, release artifacts should not be produced.

## 2. Using failonerror to Choose How to Respond to Compile Errors

`failonerror` accepts `true` or `false`:

| Value | Behavior When Compiler Reports Errors |
|---|---|
| `true` | The javac task fails the build immediately; this is the default |
| `false` | The task does not stop the build immediately solely due to compilation errors; subsequent tasks in the target can continue |

Example allowing a target to continue after a compile error:

```xml
<target name="compile">
    <javac srcdir="src/main/java"
           destdir="build/classes"
           includeantruntime="false"
           failonerror="false"/>

    <echo message="The javac task has returned."/>
</target>
```

If sources have errors, the compiler still prints diagnostics. However, because `failonerror="false"`, that compilation error does not stop the target at the javac task itself. The subsequent `<echo>` task can still run.

This does not mean compilation succeeded. It only changes when and how the build handles the error. Without an additional check step, the build could finish successfully even though classes were not fully built. Therefore, when using `failonerror="false"`, pair it with `errorProperty` or another check so errors are never silently missed.

## 3. Using errorProperty to Record Compile Failure

The `errorProperty` attribute takes the name of a property Ant will set when the compiler reports errors:

```xml
<target name="compile">
    <javac srcdir="src/main/java"
           destdir="build/classes"
           includeantruntime="false"
           failonerror="false"
           errorProperty="compile.failed"/>

    <echo message="Compilation task completed; checking result."/>
</target>
```

If the compiler reports errors, Ant sets the `compile.failed` property. If compilation succeeds, this property is not set by that javac invocation.

`errorProperty` is only a status marker. It does not contain the full error message, filename, line numbers, or diagnostic contents. Compiler details are still printed to the log; the property helps the build decide the next step.

An important point: Ant's classic `if` and `unless` conditions check whether a property exists, not the boolean value of the property. With `errorProperty`, we leverage this exact semantics: the property is set only when compilation fails, so we can use `if="compile.failed"` or `<fail if="compile.failed">` to react.

## 4. Combining failonerror=false and errorProperty to Emit Custom Messages

This is a common pattern when you want the compiler to print diagnostics first, and then have Ant stop with a project-specific message:

```xml
<target name="compile">
    <javac srcdir="src/main/java"
           destdir="build/classes"
           encoding="UTF-8"
           includeantruntime="false"
           failonerror="false"
           errorProperty="compile.failed"/>

    <fail if="compile.failed"
          message="Compilation failed for the main source set. Review the compiler diagnostics above."/>

    <echo message="Main sources compiled successfully."/>
</target>
```

**Execution sequence:**

1. Ant invokes the compiler via the `<javac>` task.
2. If the compiler reports errors, the task sets the `compile.failed` property without stopping immediately because `failonerror="false"`.
3. Ant executes the next `<fail>` task.
4. If `compile.failed` exists, `<fail>` triggers and the build fails with the custom message.
5. If the property does not exist, `<fail>` does not trigger and the compilation success message is printed.

The `<fail>` message can mention the module, source set, or compilation phase. Compiler diagnostics above still provide file and line error details.

If you only need the build to stop with default compiler errors, there is no need to set `failonerror="false"` and `errorProperty`; keeping the default `failonerror="true"` is simpler.

## 5. Diagram of the Two Handling Approaches

**Fail-fast with the default:**

```text
<javac failonerror="true">
        |
        v
  Compiler result
        |
   +----+----+
   |         |
 Success    Error
   |         |
 Next task  BUILD FAILED
```

**Record error then stop in a controlled way:**

```text
<javac failonerror="false" errorProperty="compile.failed">
        |
        v
  Compiler result
        |
   +----+----+
   |         |
 Success    Error
   |         |
 no flag    set compile.failed
   |         |
   +----+----+
        |
        v
<fail if="compile.failed" message="..."/>
        |
   +----+----+
   |         |
 no flag   flag exists
   |         |
 Continue  BUILD FAILED
```

In the second pattern, `<fail>` is the final decision point. Do not omit the fail step or an equivalent check if compilation failure must fail the pipeline.

## 6. Using errorProperty in a Separate Compile Target

A build may separate `init`, `compile`, `test`, and `package`. The compile target is then responsible for confirming compiler success before subsequent targets are allowed to run.

```xml
<project name="sample-app" default="package" basedir=".">
    <property name="src.main" location="${basedir}/src/main/java"/>
    <property name="classes.dir" location="${basedir}/build/classes"/>

    <target name="init">
        <mkdir dir="${classes.dir}"/>
    </target>

    <target name="compile" depends="init">
        <javac srcdir="${src.main}"
               destdir="${classes.dir}"
               encoding="UTF-8"
               includeantruntime="false"
               failonerror="false"
               errorProperty="main.compile.failed"/>

        <fail if="main.compile.failed"
              message="Main source compilation failed. Package was cancelled."/>
    </target>

    <target name="test" depends="compile">
        <echo message="Run tests after successful compilation."/>
    </target>

    <target name="package" depends="test">
        <jar destfile="dist/app.jar" basedir="${classes.dir}"/>
    </target>
</project>
```

When compilation fails, `<fail>` inside the compile target halts the build. Because `test` depends on `compile`, the test target does not run; similarly, package is not executed either.

This places the failure rule right at the boundary of the compilation step. Downstream targets do not need to re-check the compile failure property themselves.

## 7. Handling Main Source and Test Source Separately

Java applications normally have two source groups: main source code and test source code. Two separate error properties can be used to report accurately which group failed.

```xml
<project name="tested-app" default="verify" basedir=".">
    <property name="src.main" location="${basedir}/src/main/java"/>
    <property name="src.test" location="${basedir}/src/test/java"/>
    <property name="classes.dir" location="${basedir}/build/classes"/>
    <property name="test.classes.dir" location="${basedir}/build/test-classes"/>

    <path id="test.classpath">
        <pathelement location="${classes.dir}"/>
        <pathelement location="${test.classes.dir}"/>
        <fileset dir="lib">
            <include name="**/*.jar"/>
        </fileset>
    </path>

    <target name="init">
        <mkdir dir="${classes.dir}"/>
        <mkdir dir="${test.classes.dir}"/>
    </target>

    <target name="compile-main" depends="init">
        <javac srcdir="${src.main}"
               destdir="${classes.dir}"
               includeantruntime="false"
               failonerror="false"
               errorProperty="main.compile.failed"/>
        <fail if="main.compile.failed"
              message="Main source compilation failed."/>
    </target>

    <target name="compile-test" depends="compile-main">
        <javac srcdir="${src.test}"
               destdir="${test.classes.dir}"
               includeantruntime="false"
               failonerror="false"
               errorProperty="test.compile.failed">
            <classpath refid="test.classpath"/>
        </javac>
        <fail if="test.compile.failed"
              message="Test source compilation failed. Unit tests were not started."/>
    </target>

    <target name="test" depends="compile-test">
        <echo message="Run the configured test runner here."/>
    </target>

    <target name="verify" depends="test">
        <echo message="Compilation and test preparation completed."/>
    </target>
</project>
```

`main.compile.failed` and `test.compile.failed` distinguish application compilation errors from test compilation errors. The test classpath contains main classes, test classes, and test libraries. In a real project, configure test dependencies matching the framework in use.

## 8. Distinguishing Compilation Errors from Compiler Configuration Errors

`failonerror` and `errorProperty` handle compilation results reported by the compiler. They do not turn every Ant configuration issue into a compile failure handleable via a property.

Examples of issues that can fail the task via Ant's own error mechanism:

- Required compiler or JDK not found.
- Invalid or inaccessible `srcdir` or `destdir`.
- Invalid classpath or task configuration.
- Adapter/compiler unable to initialize or encountering an execution error.

In these cases, Ant may throw a task/build error directly. Do not assume `failonerror="false"` suppresses all environment errors, configuration errors, or internal compiler errors. `errorProperty` is not a general-purpose exception catcher.

Therefore, read the first diagnostics in the log. If the compiler ran and reported source errors, `errorProperty` is the right flag. If the task could not initialize the compiler or access directories, fix the environment configuration, paths, or classpath.

## 9. Error Properties Are Immutable

Ant properties are immutable: once set, a property cannot be reassigned a different value by a subsequent ordinary declaration.

This matters when multiple `<javac>` tasks share the same `errorProperty` within one build run. If the first compilation sets `compile.failed`, that property persists for subsequent checks in the same project. A later successful compilation does not automatically clear the error flag.

For example, do not reuse one shared property across independent steps if their states must be distinguished:

```xml
<!-- Use separate properties for each source group. -->
<javac ... errorProperty="main.compile.failed"/>
<javac ... errorProperty="test.compile.failed"/>
```

If multiple independent compilation passes must run with fresh state, split them into separate build invocations or design per-step properties. Do not assume Ant automatically resets error properties between task calls.

## 10. Combining errorProperty with Post-Error Processing Steps

One valid reason to set `failonerror="false"` is needing to run extra diagnostic steps before stopping. For example, logging module info or saving an auxiliary report:

```xml
<target name="compile-module">
    <javac srcdir="modules/catalog/src/main/java"
           destdir="modules/catalog/build/classes"
           includeantruntime="false"
           failonerror="false"
           errorProperty="catalog.compile.failed"/>

    <echo message="Compiler diagnostics for module catalog are available in the build log."/>

    <fail if="catalog.compile.failed"
          message="Module 'catalog' could not be compiled. Stop the release pipeline and fix the reported source errors."/>
</target>
```

Tasks after javac should perform only safe work when compilation fails, such as logging messages or saving reports. Do not continue packaging, publishing, or deploying incomplete class outputs only to fail at the end.

If errors across multiple modules need to be collected before stopping, record separate error flags per module and aggregate them in a final target. However, design this carefully to avoid a failing module causing dependent modules to use invalid outputs.

## 11. How Do failonerror and errorProperty Differ?

| Attribute | Role | Automatically Stops Build? | When to Use? |
|---|---|---|---|
| `failonerror="true"` | Instructs javac to fail the build immediately on compile errors | Yes | Standard builds wanting fail-fast |
| `failonerror="false"` | Allows the task to continue after compile errors | Not solely due to compile errors | Need to process status before stopping |
| `errorProperty="compile.failed"` | Sets a property flag if the compiler reports errors | No, does not stop the build by itself | Need to inspect or classify errors in subsequent tasks |
| `<fail if="compile.failed">` | Stops the build if the error flag exists | Yes | Want a custom message or intentional stop point |

These two attributes do not replace each other. `failonerror` controls failure behavior of the javac task; `errorProperty` provides status information to the build script. When using `failonerror=false`, include a step to process the error flag if compile failures must still fail the build.

## 12. Common Errors

| Symptom | Common Cause | Resolution |
|---|---|---|
| Build stops immediately without running custom `<fail>` | `failonerror` is `true` | Set `failonerror="false"` if you need to control the stop point after javac |
| Build reports success even though compiler printed errors | Using `failonerror="false"` without checking `errorProperty` | Add `<fail if="...">` or an equivalent check step |
| `<fail if="compile.failed">` does not run | Property name differs from `errorProperty` or compiler did not report a compile error | Check property spelling and javac diagnostics |
| Build still fails before reaching property check | Task/configuration/compiler adapter error instead of recorded compile error | Check JDK, `srcdir`, `destdir`, classpath, and original error log |
| Later compilation is still treated as failed | Property was set by an earlier compilation and is not auto-cleared | Use separate properties per compile step or invocation |
| Message does not state which module failed | One generic message used across multiple source sets | Include module/source set name in message |

## 13. Hands-On Exercises

1. Create a Java class with a syntax error and run the compile target with default settings. Observe Ant stopping immediately when the compiler reports the error.
2. Set `failonerror="false"` and run again. Observe the compiler still printing diagnostics while subsequent tasks can run.
3. Add `errorProperty="compile.failed"` and then add `<fail if="compile.failed">` with a custom message.
4. Fix the source error and run again. When compilation succeeds, the error property is not set in a new invocation and the target can continue.
5. Separate main sources and test sources, using two different error properties to identify which group failed to compile.
6. Test an invalid `srcdir` path to distinguish task configuration errors from source errors reported by the compiler.
7. Create a `package` target depending on `compile`, confirming package does not run when the compile target ends with `<fail>`.
8. Write messages containing the module name, source set, and blocked step so log readers can identify what needs fixing.

## 14. Principles for Applying in CI

For normal pipelines, keep `failonerror="true"` so compilation errors fail the job immediately. Only use `failonerror="false"` when there is a clear need to run extra actions after the compiler reports errors. In that case, always declare `errorProperty` and include a fail or status-aggregation step before dependent targets continue.

Place compile checks at the boundary between `compile` and `test`/`package`. Do not allow release steps to consume incomplete outputs. Keep compiler diagnostics in the log and add contextual Ant messages to distinguish the failing module or source set.

What matters is that the final build status accurately reflects compiler results. An Ant run should only be considered successful when all required source groups have compiled cleanly and subsequent verification steps have completed.
