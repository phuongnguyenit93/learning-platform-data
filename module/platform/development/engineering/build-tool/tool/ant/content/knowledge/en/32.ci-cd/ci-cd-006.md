# Storing Test Reports, Logs, and Build Outputs as Artifacts in CI/CD with Apache Ant

## 1. What Are Artifacts in an Ant Pipeline?

When running Apache Ant on a personal machine, a developer can read logs straight in the terminal or inspect the `dist/` directory. In CI/CD, jobs typically run inside ephemeral virtual machines or containers. Once a job ends, the workspace may be wiped. Without preserving key files, it becomes very difficult to determine **which test failed, which step broke, and which JAR was built from which commit**.

An **artifact** is a file or collection of files collected by the CI platform from a run so it can be downloaded, reviewed, or passed to a downstream job. This lesson focuses on three groups:

| Group | Examples | Why Preserve? |
|---|---|---|
| **Test reports** | `TEST-example.CalculatorTest.xml`, JUnit HTML | Inspect passed/failed tests, stack traces, durations; integrate with CI UI. |
| **Logs** | `ant-build.log`, tool/test logs | Trace execution order, compiler errors, or environmental failures. |
| **Build products** | `calculator.jar`, `.war`, ZIP, checksums | Download for inspection, verification, or handoff to release after passing gates. |

Reports capture **structured results**; logs capture **execution details**; build products are **usable outputs**. When tests fail, we still want the XML reports and logs. Conversely, the existence of a built JAR does not mean it qualifies for production deployment.

There are two separate responsibilities in this design:

1. **Ant produces files** using tasks such as `<javac>`, `<junit>`, `<jar>`, `<checksum>`.
2. **The CI system stores files** using mechanisms in GitHub Actions, GitLab CI, Jenkins, or similar platforms.

Ant writing to a `dist/` directory does not automatically make those files CI artifacts. An explicit upload/archive step must be configured.

```text
Checkout + set up JDK, Ant, dependencies
                   |
                   v
           Ant compile / test / jar
                   |
          +--------+--------+
          |        |        |
          v        v        v
       reports    logs     dist
          |        |        |
          +--------+--------+
                   |
                   v
           CI stores artifacts per run
                   |
            +------+------+
            |             |
            v             v
      Investigate     Next job
       failures    (after gate passes)
```

**Principle:** preserve artifacts even when a build fails, while keeping the job's failed status intact. Never turn a test failure into a green CI run just to execute the upload step.

## 2. Planning Output Directories

A clean repository layout might look like:

```text
ant-demo/
├── build.xml
├── src/
│   ├── main/java/example/Calculator.java
│   └── test/java/example/CalculatorTest.java
├── lib/test/
│   ├── junit-4.13.2.jar
│   └── hamcrest-core-1.3.jar
├── build/                              # intermediate
│   ├── classes/
│   └── test-classes/
└── artifacts/                          # files to preserve
    ├── reports/
    │   └── junit/
    │       └── TEST-example.CalculatorTest.xml
    ├── logs/
    │   └── ant-build.log
    └── dist/
        ├── calculator.jar
        └── calculator.jar.sha256
```

`build/` holds reproducible intermediate classes. `artifacts/reports/`, `artifacts/logs/`, and `artifacts/dist/` are the three paths the pipeline collects. This avoids uploading the entire workspace, dependency caches, temp files, or source directories.

Add to `.gitignore`:

```gitignore
build/
artifacts/
```

In `build.xml`, derive paths from the project's `basedir` and shared properties; avoid hardcoding `C:\`, `/home/ci`, or personal directories. If multiple jobs share a workspace, isolate output areas per project, job, or run to avoid overwriting or deleting files accidentally.

## 3. Sample Source Code and Tests

`src/main/java/example/Calculator.java`:

```java
package example;

public class Calculator {
    public static int add(int a, int b) {
        return a + b;
    }

    public static void main(String[] args) {
        System.out.println(add(2, 3));
    }
}
```

`src/test/java/example/CalculatorTest.java`:

```java
package example;

import org.junit.Test;
import static org.junit.Assert.assertEquals;

public class CalculatorTest {
    @Test
    public void addTwoNumbers() {
        assertEquals(5, Calculator.add(2, 3));
    }
}
```

This example assumes **JDK 17 or newer, Ant 1.10.x, and JUnit 4**. The two libraries `junit-4.13.2.jar` and `hamcrest-core-1.3.jar` are placed in `lib/test/` (or provisioned by a dependency management step before invoking Ant). Depending on the Ant distribution, the `<junit>` task also requires Ant's `ant-junit` and `ant-junit4` support JARs. These library JARs are **inputs**, not output artifacts.

If the project uses JUnit 5, configure the JUnit Platform task/runner (such as `<junitlauncher>` on a compatible Ant version) and matching dependencies; do not assume this example's `<junit>` task runs every test framework.

## 4. Generating XML, JARs, and Checksums with Ant

The following `build.xml` illustrates a compile, test, and package pipeline:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="ant-ci-artifacts" default="ci" basedir=".">

    <!-- Inputs -->
    <property name="src.main.dir" location="src/main/java"/>
    <property name="src.test.dir" location="src/test/java"/>
    <property name="lib.test.dir" location="lib/test"/>

    <!-- Intermediate files -->
    <property name="work.dir" location="build"/>
    <property name="classes.dir" location="${work.dir}/classes"/>
    <property name="test.classes.dir" location="${work.dir}/test-classes"/>

    <!-- Files for CI collection -->
    <property name="artifacts.dir" location="artifacts"/>
    <property name="reports.junit.dir"
              location="${artifacts.dir}/reports/junit"/>
    <property name="logs.dir" location="${artifacts.dir}/logs"/>
    <property name="dist.dir" location="${artifacts.dir}/dist"/>
    <property name="jar.file" location="${dist.dir}/calculator.jar"/>

    <path id="test.classpath">
        <pathelement location="${classes.dir}"/>
        <pathelement location="${test.classes.dir}"/>
        <fileset dir="${lib.test.dir}" includes="*.jar"/>
    </path>

    <target name="prepare">
        <mkdir dir="${classes.dir}"/>
        <mkdir dir="${test.classes.dir}"/>
        <mkdir dir="${reports.junit.dir}"/>
        <mkdir dir="${logs.dir}"/>
        <mkdir dir="${dist.dir}"/>
    </target>

    <target name="compile" depends="prepare">
        <javac srcdir="${src.main.dir}"
               destdir="${classes.dir}"
               release="17"
               encoding="UTF-8"
               includeantruntime="false"/>
    </target>

    <target name="compile-tests" depends="compile">
        <javac srcdir="${src.test.dir}"
               destdir="${test.classes.dir}"
               classpathref="test.classpath"
               release="17"
               encoding="UTF-8"
               includeantruntime="false"/>
    </target>

    <target name="test" depends="compile-tests">
        <!-- Do not halt on an assertion failure;
             generate reports first and fail later in target ci. -->
        <junit fork="true"
               printsummary="true"
               haltonfailure="false"
               haltonerror="false"
               failureproperty="tests.failed"
               errorproperty="tests.errored">
            <classpath refid="test.classpath"/>
            <formatter type="xml"/>
            <batchtest todir="${reports.junit.dir}">
                <fileset dir="${test.classes.dir}"
                         includes="**/*Test.class"/>
            </batchtest>
        </junit>
    </target>

    <target name="package" depends="compile">
        <jar destfile="${jar.file}" basedir="${classes.dir}">
            <manifest>
                <attribute name="Main-Class" value="example.Calculator"/>
            </manifest>
        </jar>
        <checksum file="${jar.file}"
                  algorithm="SHA-256"
                  fileext=".sha256"/>
    </target>

    <!-- Package before test, then report true status. -->
    <target name="ci" depends="package,test">
        <fail if="tests.failed"
              message="Tests failed; inspect artifacts/reports/junit."/>
        <fail if="tests.errored"
              message="Errors occurred running tests; inspect artifacts/reports/junit."/>
    </target>

    <target name="clean">
        <delete dir="${work.dir}"/>
        <delete dir="${artifacts.dir}"/>
    </target>
</project>
```

### 4.1. Outputs of Each Target

| Target | Action | Generated Files |
|---|---|---|
| `compile` | `<javac>` compiles main source | `build/classes/` |
| `compile-tests` | Compiles JUnit tests with test classpath | `build/test-classes/` |
| `test` | `<junit>` with `<formatter type="xml"/>` | `artifacts/reports/junit/TEST-*.xml` |
| `package` | `<jar>` and `<checksum>` | `calculator.jar` and `calculator.jar.sha256` |
| `ci` | Uses `<fail>` to exit with error if tests fail/error | Exit code telling CI pass/fail |

`haltonfailure="false"` and `haltonerror="false"` give JUnit the chance to write XML even when assertions fail or errors occur. `failureproperty` and `errorproperty` signal the `ci` target. **Setting `haltonfailure="false"` without checking the result later creates the risk of a false green job.** In the example, `<fail>` runs after report-producing targets so the job still exits non-`0` when tests fail.

The order `depends="package,test"` builds the JAR before running tests. This intentionally preserves the build output of a run with assertion failures for debugging, though that JAR **is not eligible for deployment**. If compiler or setup errors prevent tests from running, XML files may not exist yet; the upload step must handle log-only failures.

`<batchtest>` illustrates matching classes suffixed with `Test.class`. Zero matching tests does not prove the test suite passed; real projects need clear test discovery rules and should fail if expected tests are missing.

### 4.2. How Are Ant Logs Captured?

JUnit XML records test outcomes, while the full Ant log captures compiler warnings, executed targets, and early failure causes. The `build.xml` above creates `artifacts/logs/` yet **does not write the log itself**. The CI step below uses `tee` to write Ant's stdout and stderr into `artifacts/logs/ant-build.log` while still streaming them to the console.

Ant also supports the `-logfile` option and the `<record>` task. When using them, create the target directory before opening the log file and keep in mind that errors occurring before the logger starts may not be captured. The CI platform's own runner log remains vital for checkout, toolchain setup, or dependency preparation failures.

## 5. Testing Manually Before Configuring CI

From the repository root:

```bash
ant -f build.xml clean
ant -f build.xml ci
```

When tests pass, Ant returns exit code `0`, writing XML, JAR, and checksum files under `artifacts/`. If you change `assertEquals(5, Calculator.add(2, 3))` to `assertEquals(99, Calculator.add(2, 3))` and re-run, JUnit records the assertion failure in XML and `ci` exits non-`0`. Files created before `<fail>` remain available for inspection.

Individual targets can be invoked separately:

```bash
# Build JAR only, without running tests:
ant -f build.xml package

# Run tests and their prerequisites:
ant -f build.xml test
```

In this example, the failure gate resides in `ci`, not in `test` when called standalone. Hence the official pipeline must invoke `ci` so the job status reflects test results.

## 6. GitHub Actions: Preserving Artifacts Even When Ant Fails

A `.github/workflows/ant-ci.yml` workflow for an Ubuntu runner:

```yaml
name: Ant CI

on:
  push:
  pull_request:

jobs:
  build-test:
    runs-on: ubuntu-latest

    steps:
      - name: Checkout source
        uses: actions/checkout@v4

      - name: Set up JDK
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'

      - name: Install Ant
        run: |
          sudo apt-get update
          sudo apt-get install -y ant ant-optional

      # Assumes lib/test already contains input JUnit 4 and Hamcrest
      # from the repository or a prior dependency step.

      - name: Clean previous output
        run: ant -f build.xml clean

      - name: Build, test and capture log
        shell: bash
        run: |
          mkdir -p artifacts/logs
          set -o pipefail
          ant -f build.xml ci 2>&1 | tee artifacts/logs/ant-build.log

      - name: Upload build evidence and product
        if: ${{ always() }}
        uses: actions/upload-artifact@v4
        with:
          name: ant-${{ github.run_id }}-${{ github.run_attempt }}
          path: |
            artifacts/reports/
            artifacts/logs/
            artifacts/dist/
          if-no-files-found: warn
          retention-days: 14
```

The workflow uses Bash and `apt-get` because the runner is Ubuntu. On Windows or macOS, adjust the Ant installation step and shell syntax, while the artifact directory contract generated by Ant stays identical. JUnit/Hamcrest JARs in `lib/test/` must be provisioned before building; this illustrative workflow does not fetch them. In real projects, manage dependencies with fixed versions and controlled download sources.

### 6.1. Why Is `set -o pipefail` Needed?

```bash
ant -f build.xml ci 2>&1 | tee artifacts/logs/ant-build.log
```

`2>&1` redirects stderr into stdout; `tee` writes the log file while printing lines to the console. However, if the shell takes only the exit code of the last command in the pipeline, `tee` can succeed even when Ant failed, producing a false green CI status. `set -o pipefail` preserves Ant's failure signal.

Notice `ant clean` must run **before** opening the log file with `tee`. Writing `ant clean ci 2>&1 | tee artifacts/logs/ant-build.log` can make `clean` delete the very log file `tee` is writing to; on some filesystems the log vanishes from the upload path.

### 6.2. Why Does the Upload Use `always()`?

When the build/test step exits non-`0`, subsequent steps are normally skipped. `if: ${{ always() }}` tells GitHub Actions to still attempt uploading files after a failure, preserving logs and XML when tests fail. This condition does **not** mask the failure of the earlier build step.

`always()` cannot guarantee files appear if the runner is forcibly killed, runs out of disk space, or fails before producing JARs/XML. `if-no-files-found: warn` warns when no matching files exist; pipelines with strict artifact requirements should add rules that fail when mandatory outputs are missing.

The artifact name includes `github.run_id` and `github.run_attempt` to separate runs and retries. In workflows with a multi-OS/JDK matrix, add `matrix.os` and `matrix.java` labels to the name; never let two jobs upload to the exact same artifact name. With `actions/upload-artifact@v4`, each artifact name represents an immutable upload rather than merging multiple uploads under one name like older versions.

### 6.3. Saving Artifacts Does Not Mean Releasing

`upload-artifact` saves a snapshot for download or transfer to another job. It does not create a versioned release or certify that the JAR passed gates. Deploy jobs must only consume products from runs that passed tests and appropriate approvals:

```text
Build / test
   |
   +-- FAIL --> store XML, logs, and built JAR for investigation
   |            do not deploy
   |
   +-- PASS --> store XML, logs, JAR/checksum
                 |
                 v
            gate / approval
                 |
                 v
              release
```

## 7. Equivalent Declarations on GitLab CI and Jenkins

When switching CI platforms, Ant target names need no changes as long as the same `artifacts/` layout is used. Only the file archiving and test report publishing syntax changes.

### 7.1. GitLab CI

In `.gitlab-ci.yml`, with a runner that already has JDK, Ant, and dependencies installed:

```yaml
ant-test:
  stage: test
  script:
    - ant -f build.xml clean
    - mkdir -p artifacts/logs
    - ant -f build.xml ci > artifacts/logs/ant-build.log 2>&1
  artifacts:
    when: always
    paths:
      - artifacts/reports/
      - artifacts/logs/
      - artifacts/dist/
    reports:
      junit: artifacts/reports/junit/TEST-*.xml
    expire_in: 14 days
```

`when: always` saves files even if the job fails. `reports: junit` tells GitLab to parse XML and display test results. Specifying only `paths` typically just saves files for download. The illustrative script uses a Unix shell; to both stream logs to console and save the file, use `tee` and preserve exit codes just like the GitHub example.

### 7.2. Jenkins Pipeline

Inside `post` of a Jenkins Declarative Pipeline:

```groovy
post {
    always {
        archiveArtifacts artifacts: 'artifacts/**/*',
                         allowEmptyArchive: true
        junit testResults: 'artifacts/reports/junit/TEST-*.xml',
              allowEmptyResults: true
    }
}
```

`archiveArtifacts` stores workspace files for download in the Jenkins UI. The `junit` step parses XML, renders test results, and can affect build status per Jenkins policy. `allowEmpty...` prevents post-processing from obscuring the root cause when a build aborts early; real pipelines should still detect cases where zero tests ran when tests were expected.

## 8. What Remains When a Job Fails at Each Stage?

| Failing Stage | Files Likely Present | What to Check |
|---|---|---|
| Checkout / JDK / Ant setup | Runner logs only | Permissions, network, toolchain setup. |
| Source compilation | Ant log; no JAR or JUnit XML | `javac` error messages. |
| Test compilation | Logs; possibly an earlier JAR | JUnit dependencies, imports, Java release. |
| Assertion failure | JAR, checksum, JUnit XML, logs | Test cases, expected/actual, stack traces. |
| Hung test / JVM killed | Logs and partial reports if flushed | Timeouts, memory, process logs. |
| Package/checksum error | Logs; JAR may be missing or incomplete | Package target and write permissions. |
| Artifact upload failure | Files may remain on runner only | Quotas, connectivity, permissions, artifact names. |

Not every failure produces all three file groups. Uploads should preserve **whatever was produced** and make clear why XML or JARs are absent. When files are missing because compilation stopped early, do not mistake that for a broken upload pattern.

A common shell pitfall:

```bash
# Final exit code may come from echo instead of Ant.
ant -f build.xml ci > artifacts/logs/ant-build.log 2>&1
echo "Finished running"
```

If the shell does not abort on errors or save the exit code, `echo` can return `0`. Never add `|| true` on tests to avoid red builds. Preserve Ant's original exit code and run uploads in an independent post-processing phase.

## 9. XML Reports, HTML Reports, and Logs Serve Different Roles

**JUnit XML** is machine-readable data. Files typically follow `TEST-example.CalculatorTest.xml`, recording test suites, test cases, timing, failures/errors, and stack traces. CI platforms aggregate them into test dashboards when the right publisher is configured. Uploading XML as a plain file **does not automatically** populate the CI test tab.

**HTML** can help human readers when many XML files exist. Ant provides the `<junitreport>` task, though depending on the environment it may require compatible XSLT/Xalan libraries. Example optional target:

```xml
<target name="report-html" depends="test">
    <mkdir dir="${artifacts.dir}/reports/html"/>
    <junitreport todir="${reports.junit.dir}">
        <fileset dir="${reports.junit.dir}"
                 includes="TEST-*.xml"/>
        <report format="frames"
                todir="${artifacts.dir}/reports/html"/>
    </junitreport>
</target>
```

This target is **optional** and is not invoked by `ci` in the main example. To enable it, provision task dependencies and add the HTML directory to the upload paths. Keep XML as well because CI parses XML automatically.

**Logs** preserve context missing from XML: JDK version, compiler warnings, Ant targets, auxiliary tool output, and setup errors. However, logs can grow very large and risk containing sensitive data; pick suitable verbosity, limit size, and set retention windows. Do not indiscriminately upload the entire workspace in the name of “debugging”.

## 10. Artifact Naming and Traceability

An artifact should link back to its **commit, environment config, and run**. A naming convention:

```text
<project>-<commit-short>-<run-id>-<attempt>-<os>-<jdk>
```

For example, `calculator-a91f2b3-284-2-linux-jdk17`. In a CI matrix, names must distinguish every job that can run concurrently.

| Metadata | Meaning |
|---|---|
| Commit SHA | Identifies the exact source that built the product, rather than a moving branch name. |
| Run ID / attempt | Distinguishes runs and retries, preventing overwrites. |
| JDK / Ant / dependency versions | Enables reproducing builds and explaining runner differences. |
| SHA-256 checksum | Compares downloaded files against job outputs to detect corruption/tampering. |
| Gate verdict | Indicates whether the artifact is for investigation only or release-eligible. |

You can generate a `build-info.json` or `manifest.properties` file recording CI metadata; never put secrets in it. If aiming for byte-for-byte reproducible builds, avoid embedding changing timestamps or run IDs inside the JAR itself; keep per-run metadata in an accompanying file. Checksums alone do not establish trusted provenance: release processes also need controlled upload permissions, trusted sources, pipelines, and verification policies.

## 11. Retention Policies, Access Control, and Storage Limits

Artifacts consume storage and may contain internal data. When designing pipelines, specify **who can download them, how long they are kept, what may be uploaded, and when they expire**.

| File Group | Suggested Policy |
|---|---|
| Test XML/HTML | Keep long enough to investigate regressions, flaky tests, and PR comparisons. |
| Debug logs | Keep shorter; enable high verbosity only when troubleshooting incidents. |
| Pull request JARs | Tie to run/commit, keep short-term for testing; never treat as official releases. |
| Approved releases | Store per release policy or in a dedicated artifact repository with access control. |

`retention-days: 14` and `expire_in: 14 days` in the examples are illustrative; real retention depends on project policy and CI platform limits.

**Never upload secrets.** Tokens, URLs containing credentials, `.env` files, private keys, environment variables, or real test data can leak into logs or copied files. CI masking secrets in **console output** does not guarantee downloaded log files or artifacts are scrubbed. Restrict upload paths, filter sensitive output, and enforce download permissions.

**Artifacts differ from caches.** Dependency caches are reused across runs to speed up builds; artifacts are evidence of a single run and must remain tied to that run. Never use caches to store traceable reports or JARs. If archives grow too large, include only required files, compress sensibly, and apply retention instead of uploading the entire workspace.

## 12. Common Pitfalls

| Symptom | Possible Cause | Fix |
|---|---|---|
| Tests fail, no XML downloadable | Upload skipped on failure or tests never ran | Upload in `always` post-step; check early-stage logs. |
| CI green despite JUnit failures | `haltonfailure="false"` alone or `tee` hiding exit code | Use properties + `<fail>`, enable `pipefail`. |
| Log file disappears | `clean` deleted open `tee` file; directory not created | Run `clean` first, then create directory and open log. |
| XML uploaded yet no test UI tab | Uploaded raw files without configuring JUnit publisher | Enable the CI platform's test report publisher. |
| Artifact contains files from older runs | Runner reused workspace without cleaning outputs | Clean job-owned directories; isolate dirs per parallel run. |
| `<junit>` fails to run | Missing JUnit 4, Hamcrest, or Ant optional task | Provision right dependency versions and classpath. |
| Artifacts too large | Uploaded workspace/cache/unnecessary logs | Include only reports/logs/dist, set limits and retention. |
| Artifact name collision across jobs | Missing run/attempt or matrix dimensions | Name uniquely by run and configuration. |
| JAR exists yet pipeline is red | Tests failed after package step | Keep JAR for debugging; block release until gate passes. |

## 13. Lab Exercise with Two Runs

1. Run `ant -f build.xml clean` then `ant -f build.xml ci`. Inspect the JUnit XML, JAR, and checksum under `artifacts/`.
2. Change the assertion expected value from `5` to `99`, clean, and re-run. Open the XML to view the failure and note `ci` exiting non-`0`.
3. Run the CI workflow with `tee` and `always()` upload. Download the failing run's artifact, locate the assertion in XML, and cross-reference Ant logs. The JAR may exist yet must not be released automatically.
4. Restore the valid assertion and re-run. Compare artifact names across runs/attempts; two runs must never collide.
5. Introduce a compile error to observe a run where no XML is produced. Runner and Ant logs become the primary evidence; the pipeline should still attempt to archive whatever was generated.

For real projects, include module names in paths, empty-test detection rules, commit metadata, and artifact download permissions. Sound design maintains three invariants: **Ant writes outputs to predictable locations, CI always tries to preserve evidence on failure, and only outputs passing all gates are released**.
