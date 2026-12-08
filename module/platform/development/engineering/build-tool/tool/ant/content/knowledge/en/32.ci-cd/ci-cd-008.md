# Propagating Failure Exit Codes and Blocking Releases When Checks Fail in Apache Ant

In a **CI/CD** workflow, a build command only protects a release if check results translate into **a pass or fail status understood by the CI system**. If a check prints an error to the console yet Apache Ant still exits successfully, the pipeline can proceed to package artifacts, upload to repositories, or deploy broken builds.

To build a reliable verification gate with Ant, connect three links properly:

1. **The check tool** returns a non-zero status or signals a failed condition.
2. **Ant** converts that signal into a build failure and skips downstream dependent targets.
3. **CI/CD** inspects Ant's exit code to block release or deployment jobs.

The examples below illustrate the mechanism using Ant commands, a small Java program, `<java>`, `<exec>`, `<fail>`, and GitHub Actions configuration. Real release publishing is left as an integration point, since each project has its own artifact repository, credentials, and release policies.

## 1. Exit Codes Are How CI Distinguishes Pass and Fail

Command-line programs normally terminate with an **exit code**. The standard convention is:

| Exit Code | Common Meaning | CI Handling |
| --- | --- | --- |
| `0` | Program completed successfully | Proceed if all other gates also pass |
| Non-`0` | Error occurred or check condition failed | Mark step failed and block release |

Specific numbers like `1`, `2`, or `7` carry program-specific meanings. CI normally only checks **zero vs. non-zero**; do not assume Ant preserves a child process's exact numeric exit code.

When running:

```bash
ant -f build.xml verify
```

If Ant finishes cleanly, the `ant` process returns a success status. If a task throws a build error—such as `<fail>` triggering or `<java failonerror="true">` receiving a non-`0` exit code—Ant prints `BUILD FAILED` and the Ant process itself exits with failure. The CI orchestrator inspects **Ant's exit code**, not merely the string `BUILD FAILED` in logs.

Ideal state flow:

```mermaid
flowchart TD
    A["CI invokes ant verify"] --> B["Compile and run checks"]
    B --> C{"All conditions met?"}
    C -->|Yes| D["Ant succeeds: exit 0"]
    C -->|No| E["Ant prints BUILD FAILED: non-0 exit"]
    D --> F["CI may proceed to release"]
    E --> G["CI blocks release branch"]
```

Key point: **printing `ERROR` to the console does not make Ant fail**. Failure status must be propagated properly by tools and Ant tasks.

## 2. When Calling External Tools, Set `failonerror="true"`

Ant frequently launches external programs via `<exec>` or Java programs via `<java>`. Inside a quality gate, explicitly ensure non-`0` exit codes fail the build.

### With `<exec>`

```xml
<target name="check-source">
    <exec executable="quality-check-tool"
          failonerror="true">
        <arg value="--check"/>
        <arg file="src"/>
    </exec>
</target>
```

`quality-check-tool` is an illustrative name; substitute the actual checking tool installed in your CI environment. Separate `<arg>` elements let Ant pass exact arguments without shell string concatenation. If the program returns non-`0`, `failonerror="true"` stops Ant with an error.

For mandatory checks, **failing to launch the executable** must also be an error. `<exec>`'s `failifexecutionfails="true"` attribute controls that case (default `true`); never disable execution-failure checks in release gates.

Omitting `failonerror="true"` can cause some tasks to merely log a message or return without failing the build when the child exits non-zero. Then `ant verify` risks being marked green by CI.

### With `<java>`

```xml
<target name="smoke-check" depends="compile">
    <java classname="demo.SmokeCheck"
          classpath="${classes.dir}"
          fork="true"
          failonerror="true">
        <arg value="${smoke.mode}"/>
    </java>
</target>
```

Here, `fork="true"` runs the check in a separate JVM. This lets Ant directly observe the Java process's exit code, even when the program calls `System.exit(...)`. `failonerror="true"` turns any non-`0` exit into an Ant failure. `classpath` must point to compiled classes and any required dependencies.

Do not use `spawn="true"` for mandatory blocking checks: detached processes do not provide reliable sequential blocking like normal invocations.

## 3. Self-Contained Example: Checking Errors Before Packaging and Release

This example requires only a **JDK and Apache Ant**, with no JUnit or external plugins. A Java class simulates a smoke check: receiving `pass` exits cleanly, while any other argument exits with code `7`. Ant must stop before building the JAR if the smoke check fails.

### Project Structure

```text
ant-ci-gate/
├── build.xml
└── src/
    └── main/
        └── java/
            └── demo/
                └── SmokeCheck.java
```

### Program `src/main/java/demo/SmokeCheck.java`

```java
package demo;

public final class SmokeCheck {
    private SmokeCheck() {
    }

    public static void main(String[] args) {
        String mode = args.length == 1 ? args[0] : "missing";

        if (!"pass".equals(mode)) {
            System.err.println("SMOKE CHECK FAILED: mode=" + mode);
            System.exit(7);
        }

        System.out.println("SMOKE CHECK PASSED");
    }
}
```

In a real project, replace this simulation with actual checks: health checks, configuration validation, smoke tests, or full test suites. Exit code `7` simply makes the failure path observable; Ant does not have to exit with `7` itself.

### File `build.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="ant-ci-gate" default="verify" basedir=".">

    <property name="src.dir" location="src/main/java"/>
    <property name="classes.dir" location="build/classes"/>
    <property name="dist.dir" location="build/dist"/>
    <property name="artifact.name" value="ci-demo"/>

    <!-- Override with -Dsmoke.mode=fail to test the failure gate. -->
    <property name="smoke.mode" value="pass"/>

    <target name="clean" description="Delete old outputs">
        <delete dir="build"/>
    </target>

    <target name="prepare" description="Create compilation directories">
        <mkdir dir="${classes.dir}"/>
        <mkdir dir="${dist.dir}"/>
    </target>

    <target name="compile" depends="prepare"
            description="Compile source code">
        <javac srcdir="${src.dir}"
               destdir="${classes.dir}"
               encoding="UTF-8"
               includeantruntime="false"/>
    </target>

    <target name="smoke-check" depends="compile"
            description="Run mandatory check">
        <java classname="demo.SmokeCheck"
              classpath="${classes.dir}"
              fork="true"
              failonerror="true">
            <arg value="${smoke.mode}"/>
        </java>
    </target>

    <target name="package" depends="smoke-check"
            description="Package only when checks pass">
        <jar destfile="${dist.dir}/${artifact.name}.jar"
             basedir="${classes.dir}"/>
    </target>

    <target name="verify" depends="package"
            description="Primary verification gate for CI"/>

    <target name="release" depends="verify"
            description="Release integration point after verification">
        <!-- Illustrative: replace with project-managed release tasks. -->
        <echo message="All checks passed; release gate is open."/>
    </target>
</project>
```

Dependency graph:

```text
release
   |
   v
verify
   |
   v
package
   |
   v
smoke-check
   |
   v
compile
   |
   v
prepare
```

Arrows indicate the upper target **depends on** the lower target. Calling `ant release` runs targets from `prepare` through `release`; if `smoke-check` fails, `package`, `verify`, and `release` do not run.

### Success Scenario

From `ant-ci-gate`:

```bash
ant clean
ant verify
```

Because `smoke.mode` defaults to `pass`, the Java class prints:

```text
SMOKE CHECK PASSED
BUILD SUCCESSFUL
```

These are illustrative key lines; real logs include target names and timings. Afterward, `build/dist/ci-demo.jar` is produced.

To simulate the post-gate release target:

```bash
ant release
```

This target only prints `All checks passed; release gate is open.`—it **does not actually upload or deploy a package**. Real publishing should happen in a protected CI/CD stage.

### Failure Scenario

Run with an invalid value:

```bash
ant clean
ant -Dsmoke.mode=fail verify
```

The child program prints:

```text
SMOKE CHECK FAILED: mode=fail
```

Then `<java failonerror="true">` causes Ant to print `BUILD FAILED` because the child exited with `7`. Ant returns a **non-`0` exit code** to the shell and CI. Target `package` never runs, so after `ant clean` no `build/dist/ci-demo.jar` exists.

To observe the release gate blocking:

```bash
ant clean
ant -Dsmoke.mode=fail release
```

Target `release` never reaches its `<echo>` when `smoke-check` fails. That is **blocking via Ant's target dependency graph**; at the CI level, publishing must also depend on the verification job succeeding.

**Note on stale state:** skipping `package` does not delete a JAR left over from an earlier build. CI should therefore use clean workspaces or run `clean` before `verify`, and release only the artifact produced by the current passing verification run. Never treat a leftover file in `build/dist` as proof that new checks passed.

## 4. Why `depends` Matters for Release Gates

In Ant, a `<target>` does not run automatically simply because it sits above or below another target in XML. It runs when invoked directly or as a dependency of a running target. Thus, file order alone does not ensure checks precede packaging.

A bypassable layout:

```xml
<target name="test">
    <!-- Run tests -->
</target>

<target name="package">
    <!-- Build JAR without depending on test -->
</target>
```

Running `ant package` does not run `test`. If CI invokes `ant package` and pushes the artifact, the check gate effectively does not exist.

A clearer structure:

```xml
<target name="compile"/>

<target name="test" depends="compile">
    <!-- Tests must fail the build if checks do not pass. -->
</target>

<target name="package" depends="test">
    <!-- Runs only after tests pass. -->
</target>

<target name="verify" depends="package"/>
```

This is a condensed target diagram illustrating relationships, not a replacement for the full `build.xml` with concrete tasks in Section 3. If a project needs to package before running integration tests, split into `package-candidate`, `integration-test`, and `mark-verified` targets in order. The invariant is that **the release step must depend on all mandatory check gates**, regardless of artifact build order.

## 5. Capturing Exit Codes for Custom Messages with `resultproperty` and `<fail>`

Sometimes an external tool's exit code needs inspection rather than failing immediately. `<exec>` supports `resultproperty` to store the exit code in a property. Set `failonerror="false"` intentionally and **convert non-zero results into build failures yourself**.

```xml
<target name="check-external-tool">
    <exec executable="quality-check-tool"
          failonerror="false"
          failifexecutionfails="true"
          resultproperty="quality.exit.code">
        <arg value="--verify"/>
    </exec>

    <fail message="Quality check failed; exit code: ${quality.exit.code}">
        <condition>
            <not>
                <equals arg1="${quality.exit.code}" arg2="0"/>
            </not>
        </condition>
    </fail>
</target>
```

`quality-check-tool` is an illustrative name. Execution flow:

1. Ant waits for the process to exit and saves its exit code to `quality.exit.code`.
2. `<condition>` compares that code against `0`.
3. If non-`0`, `<fail>` throws a build failure with a custom message.
4. Downstream targets do not run in normal execution.

`resultproperty` only applies when Ant waits for the process to finish. Ant properties are typically immutable once set, so if the same script runs multiple checks, use distinct property names like `lint.exit.code`, `unit.exit.code`, and `integration.exit.code` rather than expecting one property to update.

For forked Java programs, `<java>` also supports `resultproperty` when needed. Still, if you only need pass/fail behavior, `failonerror="true"` is cleaner and less prone to missing an error branch.

### Checking Conditions That Are Not Command-Line Programs

Some failures do not emit a child exit code, such as a missing config file or missing mandatory artifact. Ant can combine `<available>` and `<fail>` to fail explicitly:

```xml
<target name="check-release-input">
    <available file="config/release.properties"
               property="release.config.exists"/>
    <fail unless="release.config.exists"
          message="Missing config/release.properties; release is blocked"/>
</target>
```

If the file does not exist, `release.config.exists` remains unset and `<fail>` fails Ant. For boolean-looking properties, remember that traditional `if`/`unless` attributes on targets and `<fail>` primarily test **whether the property is set**, not whether its string value is `"false"`. When comparing values, use `<condition>` with `<equals>` or an explicit condition.

## 6. Integrating the Ant Gate into a CI/CD Pipeline

Suppose the repository uses GitHub Actions and a JDK to run `build.xml` from Section 3. A pipeline can have two jobs: `verify` and `publish`. The second declares **`needs: verify`**, so it only proceeds along the success path once verification passes.

Example `.github/workflows/ant-gate.yml`:

```yaml
name: Ant verification gate

on:
  push:
  pull_request:

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - name: Install Apache Ant
        run: |
          sudo apt-get update
          sudo apt-get install -y ant

      - name: Clean and verify
        run: |
          ant -f build.xml clean
          ant -f build.xml verify

      - name: Keep verified JAR
        uses: actions/upload-artifact@v4
        with:
          name: verified-jar
          path: build/dist/ci-demo.jar
          if-no-files-found: error

  publish:
    needs: verify
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    runs-on: ubuntu-latest
    steps:
      - name: Get verified artifact
        uses: actions/download-artifact@v4
        with:
          name: verified-jar
          path: verified

      - name: Release handoff example
        run: echo "Verified artifact available in verified/ci-demo.jar"
```

This workflow illustrates **release gating conditions** and does not yet upload to an artifact repository or deploy. Replace the final step with project-authorized publishing tied to review/approval controls. `ci-demo.jar` matches the Ant example; real projects must adapt both artifact names and paths.

Key guarantees of this design:

- `verify` invokes Ant directly; when `ant verify` exits non-`0`, the step fails and marks the job failed.
- Upload runs only after verification passes. `if-no-files-found: error` catches cases where Ant succeeds yet no expected JAR was produced.
- `publish` declares `needs: verify`; if `verify` fails, `publish` cannot run on the normal success path.
- The `if` condition allows releasing only on `push` to `main`, never on pull requests.
- Both jobs run in isolated environments; the artifact passes via `upload-artifact`/`download-artifact` rather than assuming files from an earlier job persist on disk.

Although this example uses GitHub Actions, the same principle applies to GitLab CI (`stages`, `needs`), Jenkins (failing check stage before deploy stage), and other CI/CD tools: **start the release branch only after mandatory verification gates succeed**. Also configure required status checks on protected branches to block merging unverified changes.

## 7. Watch Out for Shells and CI Masking Exit Codes

Even when Ant handles errors accurately, an outer shell wrapper can accidentally return a success status. This is especially dangerous when automated publishing follows.

### A Trailing Command Masks an Earlier Failure

In many shells, a script block's exit status equals the exit code of its **last** command. Unix example:

```bash
ant verify
echo "CI step finished"
```

If the runner does not exit on error, `echo` returns `0`, making the outer step look successful even though Ant just failed. Safe practice is having CI run `ant verify` directly or ensuring scripts halt immediately on errors.

In Bash:

```bash
set -e
ant verify
echo "Verification passed"
```

`set -e` helps in linear scripts, though its rules have exceptions inside conditionals, pipelines, and certain shell constructs. Do not merely glance at `set -e` and assume every failure is caught.

### Using `|| true` Turns Failures into Successes

```bash
ant verify || true
```

That pattern may suit optional tasks, yet it is **inappropriate** for pre-release quality gates: the outer step sees `true`'s success even when Ant failed.

Similarly, `continue-on-error: true` on a CI step lets the workflow continue past failures. Use error suppression only for informational checks after confirming they are **not mandatory conditions** for release.

### Piping Logs Through `tee` Can Lose Ant's Exit Code

Bash example:

```bash
ant verify | tee ant.log
```

In a standard pipeline, the pipeline's exit code can come from `tee` instead of Ant. If `tee` writes the log cleanly while Ant failed, CI risks receiving `0`.

When using Bash and wanting to save logs simultaneously:

```bash
set -o pipefail
ant verify | tee ant.log
```

`pipefail` ensures the pipeline returns a failing status if any component fails. This is Bash and compatible-shell syntax, not cross-platform for `cmd.exe` or PowerShell. On other runners, use the shell's equivalent or avoid piping in the gate invocation.

### In PowerShell, Check `$LASTEXITCODE`

When calling native programs like `ant` from PowerShell, check the return code immediately afterward:

```powershell
ant verify
if ($LASTEXITCODE -ne 0) {
    throw "Ant verification failed with exit code $LASTEXITCODE"
}
```

In multi-command scripts, check `$LASTEXITCODE` **right after the Ant call** before another native command overwrites it. Differing shell syntaxes do not alter the rule: Ant's failure status must propagate to the CI runner.

## 8. Handling Tests and Reports Without Losing Failure Status

Pipelines often need to preserve JUnit XML reports, logs, or failure snapshots even when tests fail. You can do that **without opening the release gate**.

With Ant's classic JUnit task, illustrative example:

```xml
<junit printsummary="true"
       haltonfailure="true"
       haltonerror="true"
       fork="true">
    <classpath>
        <!-- Project-supplied test classpath and JUnit libraries. -->
    </classpath>
    <batchtest todir="build/test-reports">
        <fileset dir="build/test-classes" includes="**/*Test.class"/>
    </batchtest>
    <formatter type="xml"/>
</junit>
```

This snippet merely illustrates `haltonfailure` and `haltonerror`; running it for real requires JUnit libraries, Ant's JUnit task support, report directories, and classpaths matching your test framework version. For modern JUnit, use `junitlauncher` or an appropriate test integration instead of classic `<junit>`. What stays mandatory is that **test failures must cause the build to fail**.

To collect all reports before failing, frameworks can finish running tests and set a property like `tests.failed`. After writing reports, an aggregating target runs `<fail if="tests.failed" .../>` to return a failure status to CI. Be certain the failure property is actually set based on test outcomes; never let the report-generation step alone determine the exit code.

In GitHub Actions, a report upload step can use `if: always()` to run after test failures. Apply this condition only to **preserving evidence**, never to deployment steps:

```yaml
- name: Upload test reports even on failure
  if: always()
  uses: actions/upload-artifact@v4
  with:
    name: test-reports
    path: build/test-reports/
    if-no-files-found: ignore
```

This step fits inside the existing pipeline's `verify` job. Succeeding in uploading reports does not turn failed tests into passing tests. Never put `always()` on a publish step expecting `needs` alone to block every path, especially in workflows with special conditions.

## 9. Common Ways Unverified Artifacts Accidentally Get Released

| Situation | Risk | Fix |
| --- | --- | --- |
| Check tool returns non-`0`, `<exec>` lacks `failonerror="true"` | Ant keeps going and returns success | Set `failonerror="true"` or inspect `resultproperty` and call `<fail>` |
| Only printing errors via `<echo>` | Log shows `ERROR` yet exit code stays `0` | Use `<fail>` when check conditions fail |
| `package` does not depend on `test` | Running `ant package` skips tests | Design a `verify` target with explicit dependencies |
| `ant verify || true` or CI `continue-on-error` | CI treats blocking failures as non-fatal | Never suppress errors on mandatory gates |
| Piping `ant verify` to `tee` loses exit code | Shell step reports false green | Enable `pipefail` appropriately or invoke Ant directly |
| Publish job lacks `needs` on verify job | Can publish while checks fail or are incomplete | Configure explicit job dependencies |
| Using artifact from an old build | Releases a JAR not verified in the current run | Clean outputs or build in clean workspaces; pass the exact verified artifact |
| Checks run only on PRs; releases run from a separate workflow | Release branch may bypass check verdicts | Publish milestones must depend on verification of the exact commit/artifact |
| External tool missing yet execution errors ignored | Gate silently skipped | Fail build on launch errors; verify tools exist on runner |

Furthermore, successfully downloading an artifact does not mean it **was tested** if the upload grabbed the wrong file or if `verify` and `publish` point to different commits. Real pipelines should promote the exact verified artifact, carry build IDs or checksums across stages, and tag releases to the source commit.

## 10. Investigation Procedure When CI Releases Despite Failing Checks

When a pipeline releases despite failures, trace error propagation from the inside out:

1. **Check the test tool:** does it actually return non-`0` on failure, or only print a message? Run it standalone if needed and check its exit code.
2. **Check Ant tasks:** do `<exec>`/`<java>` specify `failonerror="true"`? If capturing `resultproperty`, is `<fail>` invoked on non-`0`? Do test framework tasks fail builds on test errors?
3. **Check the target graph:** did CI call `verify` properly? Do `package`, `release`, or `publish` depend on mandatory checks?
4. **Check shell wrappers:** are there trailing commands, `|| true`, `tee` pipes, scripts dropping exit codes, or error-ignoring modes masking Ant's exit status?
5. **Check CI job dependencies:** does the publish stage depend directly or indirectly on the passing verify job? Are `always`, `continue-on-error`, or manual triggers bypassing the gate?
6. **Check artifact provenance:** was the published file built by the passing verification run for that commit, or was it a leftover file?

A deliberate verification test is simulating a failure like `ant -Dsmoke.mode=fail verify` from the example and confirming in order: Java exits `7`, Ant prints `BUILD FAILED`, shell/CI receives non-`0`, the publish job is skipped, and no new artifact is released. This controlled failure drill proves **the entire error-propagation path**, not merely the test suite itself.

## 11. Principles for Implementing Release Gates with Ant

In real projects, distinguish clearly:

- **Technical targets** like `compile`, `unit-test`, `integration-test`, `package`: each has concrete work and failure conditions.
- **Aggregate `verify` target**: collects all mandatory checks and finishes only when every check passes.
- **CI release stage**: runs only after the verification job succeeds for the exact source and exact artifact, while satisfying branch and authorization rules.

Ant is responsible for propagating status from tools and conditions to **Ant's own exit code**. The CI system is responsible for **blocking release steps** when that exit code indicates failure. If either layer drops the failure signal, the pipeline can emit `BUILD SUCCESSFUL` or a false green job status.

When designed properly, a failed check halts the build at the root cause, preserves logs for diagnosis, and guarantees only artifacts passing all mandatory quality gates are eligible for release.
