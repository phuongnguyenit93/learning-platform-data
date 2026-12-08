# Continuing independent branches with `-keep-going`

An Ant build can contain multiple independent branches of work. For example, a project might compile two separate components, generate reports for each component, or package multiple applications in a single run. If one branch encounters an error, you may still want the remaining branches to run so you can collect more results and see the full set of failing parts.

By default, Ant stops the build when an error occurs in a target. The `-keep-going` command-line option lets Ant continue executing targets that do not depend on the failed target. Its short form is `-k`.

## 1. Default behavior when a target fails

In Ant, a target can contain multiple tasks and can depend on other targets via the `depends` attribute. When a task fails, the target containing that task fails. Under default behavior, Ant stops the build instead of continuing to process remaining independent targets.

The following example buildfile has two independent targets:

```xml
<project name="multi-target-build" default="build-all" basedir=".">

    <target name="compile-api">
        <echo message="Compiling API"/>
        <fail message="Simulated API compilation failure"/>
    </target>

    <target name="compile-ui">
        <echo message="Compiling UI"/>
    </target>

    <target name="build-all" depends="compile-api,compile-ui">
        <echo message="All components have been built"/>
    </target>

</project>
```

The `compile-api` target is intentionally made to fail with the `<fail>` task for illustration. The `compile-ui` target does not depend on `compile-api`, so in terms of target relationships, these two branches are independent.

Running the default command:

```sh
ant build-all
```

When `compile-api` fails, Ant stops according to default behavior. The `compile-ui` target may not have executed yet even though it does not depend on `compile-api`.

## 2. Using `-keep-going` to continue independent targets

Add `-keep-going` to the Ant command:

```sh
ant -keep-going build-all
```

Or use the short option:

```sh
ant -k build-all
```

When an error occurs in `compile-api`, Ant continues processing targets that do not depend on the failed branch. In the example, `compile-ui` can still run. The `build-all` target cannot complete because one of its prerequisites failed.

You can visualize the target relationships as follows:

```text
                 build-all
                 /       \
                /         \
         compile-api    compile-ui
              |              |
            FAIL            PASS
              |
       build-all cannot complete
```

`-keep-going` allows Ant to proceed down the `compile-ui` branch, but it does not turn the `compile-api` branch into a success and does not cause `build-all` to be considered successfully completed.

## 3. Example with independent packaging branches

In a real project, each branch can consist of multiple steps. For example, API needs compiling then packaging, and UI also needs compiling then packaging:

```xml
<project name="multi-target-build" default="build-all" basedir=".">

    <target name="compile-api">
        <echo message="Compiling API"/>
        <fail message="API compilation failed"/>
    </target>

    <target name="package-api" depends="compile-api">
        <echo message="Packaging API"/>
    </target>

    <target name="compile-ui">
        <echo message="Compiling UI"/>
    </target>

    <target name="package-ui" depends="compile-ui">
        <echo message="Packaging UI"/>
    </target>

    <target name="build-all" depends="package-api,package-ui">
        <echo message="Build completed"/>
    </target>

</project>
```

Run:

```sh
ant -keep-going build-all
```

Ant processes the two branches according to their dependencies:

- API branch: `compile-api` fails, so `package-api` is not executed.
- UI branch: `compile-ui` succeeds, so `package-ui` can continue running.
- The `build-all` target cannot complete because its prerequisite `package-api` did not finish.

This option is useful when you need to collect results from independent branches in one build run. For instance, even though API failed, the development team still gets logs showing whether UI compiled and packaged cleanly.

## 4. Dependencies determine which targets continue

`-keep-going` does not bypass all dependencies. Ant still honors the dependency graph declared via `depends`.

| Prerequisite status | What happens to the dependent target? |
|---|---|
| All required prerequisites succeed | The target can be executed |
| A prerequisite fails | The dependent target is skipped because its precondition is not met |
| One branch fails, another branch does not depend on it | Ant can continue the independent branch when `-keep-going` is enabled |

For example, if `package-api` depends on `compile-api`, and `compile-api` fails, Ant does not run `package-api`. Enabling `-keep-going` does not mean forcing `package-api` to run despite compilation errors.

When designing a buildfile, describe the true relationships between steps accurately. Do not declare dependencies solely to force targets to run sequentially if they do not need each other's outputs; conversely, do not omit real dependencies just to make branches look independent.

## 5. Running multiple independent targets directly from the command line

Ant lets you specify multiple targets in a single command. `-keep-going` can also be helpful here:

```sh
ant -keep-going compile-api compile-ui
```

Ant processes the requested targets sequentially. If the first target fails, this option lets the next target continue if it does not depend on the failed target.

Without `-keep-going`:

```sh
ant compile-api compile-ui
```

Ant applies default behavior and stops upon encountering an error.

If the targets depend on one another, Ant still processes them according to their dependencies. Passing multiple target names does not remove or alter `depends` relationships in the buildfile.

## 6. `-keep-going` does not mean ignoring errors

This is an important point when using this option in a build workflow:

- Ant still records the error for the failed task and target.
- Remaining tasks inside the failed target itself do not automatically continue after the failing task.
- Targets depending on the failed target are not executed when that prerequisite fails to complete.
- Only targets independent of the failure can continue.
- The build is still considered failed if any target failed; this option does not turn an error exit code into success.

Therefore, `-keep-going` is not equivalent to ignoring errors or forcing a build to always pass. It simply allows remaining valid work to proceed after one branch fails.

## 7. When should you use `-keep-going`?

This option is helpful in situations such as:

- Building multiple independent modules or applications in a repository.
- Running multiple independent test suites and wanting to gather more results even if one suite fails.
- Generating reports for multiple components in a single run.
- Checking multiple independent output targets before summarizing build results.

Do not use it to mask errors or as a substitute for fixing the root cause of a failure. If a downstream target genuinely requires the artifact produced by an upstream target, keep the dependency relationship and let Ant skip the downstream step when its prerequisite fails.

## 8. Combining with logs to find root causes

When `-keep-going` is enabled, logs may contain errors from multiple branches. Read logs by target name and locate the first error message in each branch, then check which targets were skipped due to dependencies.

Useful commands:

```sh
ant -keep-going -verbose build-all
ant -keep-going -logfile build.log build-all
```

- `-verbose` displays extra execution info to help identify which targets and tasks are running.
- `-logfile build.log` writes logs to a file so they can be reviewed after the command finishes.

When the build finishes, distinguish three categories of information:

1. Targets that ran and succeeded.
2. Targets that failed and the failing task.
3. Targets skipped because they depended on a failed target.

This classification helps isolate root errors and avoids mistaking a skipped target for one that ran and failed.

## 9. Common errors when using `-keep-going`

| Symptom | Cause | How to resolve |
|---|---|---|
| Ant still stops at the first error | `-keep-going` or `-k` was not passed to the command | Re-run with `ant -keep-going <target>` |
| Downstream target does not run even with the option enabled | That target depends on the failed target | Check `depends`; dependent targets require successful prerequisites |
| Build runs additional targets but final status still reports failure | At least one target failed | Read the root error and fix its cause; `-keep-going` does not turn a failed build into a passing one |
| Log has many error messages and skipped targets | Ant continues processing other branches and reports dependency consequences | Separate root errors from targets skipped due to dependencies |
| Independent target does not run as expected | Dependencies were declared too broadly or target relationships were misconfigured | Review the dependency graph and link only steps that actually need each other's results |

## 10. Usage checklist

- [ ] Identified targets that can run independently.
- [ ] `depends` relationships accurately reflect actual prerequisites.
- [ ] Added `-keep-going` or `-k` to the Ant command when wanting to continue independent branches.
- [ ] Checked which targets failed and which targets were skipped due to dependencies.
- [ ] Reviewed logs from branches that continued running to collect results.
- [ ] Still treat the build's error exit code as a failed build if any target failed.

When used properly, `-keep-going` helps a single Ant run collect more results from independent branches. The buildfile preserves its dependency logic, errors are still reported, and steps requiring missing inputs will not run out of order.
