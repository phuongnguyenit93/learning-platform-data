# Running a Matrix of Supported JDKs, Operating Systems, and Configurations with Apache Ant in CI/CD

## 1. The Goal of Matrix Testing

A Java project using **Apache Ant** might pass `ant verify` on a developer machine yet still fail on a different JDK, a different operating system, or a different application configuration. Common examples:

- Code compiles on JDK 21 yet calls an API absent on JDK 17 that the project commits to support.
- File paths work on Windows yet fail on Linux due to case sensitivity differences.
- The program uses resources from the `dev` configuration while the `prod` configuration artifact lacks a required file.
- Tests depend on timezone, locale, encoding, line endings, or script execute permissions.
- An Ant task invokes a tool available only on Linux, causing the build to fail on Windows.

A **CI/CD matrix (build/test matrix)** is the set of environment combinations the project wants to verify. Suppose a project supports:

| Axis | Values |
| --- | --- |
| JDK | 17, 21 |
| Operating system | Ubuntu, Windows, macOS |
| Configuration | `dev`, `prod` |

Running all three axes in full yields:

\[
2\text{ JDK}\times3\text{ OS}\times2\text{ profiles}=12\text{ jobs}
\]

Each job must provide an independent verdict: compiles cleanly, tests pass, and the artifact is produced and runs properly. If `Windows / JDK 17 / prod` fails, the matrix **does not pass**, even if the other 11 jobs succeed, provided that combination falls under the support commitment.

This lesson aims for four outcomes:

1. Define the scope of JDKs, operating systems, and configurations actually requiring support.
2. Build a shared `build.xml` capable of receiving configuration parameters from CI.
3. Create a pipeline running Ant across each combination, collecting test results and artifacts.
4. Aggregate results to decide whether to accept changes or release.

## 2. Dividing Responsibility Between Ant and CI

Ant focuses on **targets, tasks, and dependencies**: compiling with `<javac>`, copying with `<copy>`, testing with `<java>`/`<junit>`, packaging with `<jar>`. Ant does not provision Windows runners, allocate Linux machines, or install JDKs on CI infrastructure.

| Component | Responsibility |
| --- | --- |
| `build.xml` | Defines build, test, package, and verify logic |
| `ant -D...` | Passes profile and compilation choices for a single run |
| CI matrix | Generates jobs from the supported combinations |
| Runner | Provides the OS and architecture environment |
| Toolchain setup | Installs JDK, Ant, dependencies, and accompanying tools |
| Artifact/test reports | Records each job's results and outputs |
| Quality gate | Requires mandatory combinations to pass |

Overall flow:

```text
             Commit / Pull request
                      |
                      v
              Generate CI combinations
                      |
       +--------------+--------------+
       |              |              |
       v              v              v
   Ubuntu/17/dev  Windows/21/prod  macOS/21/dev
       |              |              |
       v              v              v
    Install JDK + Ant, invoke same verify target
       |              |              |
       v              v              v
    Compile, test, package, smoke test
       |              |              |
       +--------------+--------------+
                      |
                      v
             Aggregate status
```

The diagram illustrates only three cells; the full matrix above contains 12 cells.

## 3. Choosing Axes According to Support Policy

### 3.1. Build JDK and Runtime JDK

These two concepts differ:

- **Build JDK**: the JVM/compiler running Ant and compiling source code.
- **Runtime JDK**: the JVM that real users or deployment systems use to run the artifact.
- **Target release**: the API level and bytecode version the compiler is permitted to emit.

For example, on JDK 21 you can use `<javac release="17">` to target Java 17. That helps prevent referencing newer Java APIs in compiled code, yet **does not replace** running tests on a real JDK 17 runtime. Project dependencies must also be compatible with the lowest supported runtime.

If the project supports JDK 17 and JDK 21, run test jobs on **both JVMs**. If releasing a single JAR targeting Java 17, you can share `release=17` across jobs, provided the toolchain and dependencies are compatible.

### 3.2. Operating Systems

The OS matrix must reflect the product's target usage. An application running solely on Linux servers can prioritize Linux. A Java library published as cross-platform needs testing on Windows and macOS as well.

Runner labels such as `ubuntu-latest`, `windows-latest`, and `macos-latest` can shift to newer images over time. If product commitments depend on specific OS versions, use explicitly versioned images and log their versions. Virtualized runners do not simulate every aspect of user environments: filesystems, CPU architectures, native libraries, and system permissions may differ.

### 3.3. Application Configurations

Configurations can include `dev`/`prod` profiles, feature flags, database engines, test modes, or distinct resource sets. Values placed into the matrix should exercise behavior that genuinely needs verification.

Never put production secrets into profile names, `matrix` definitions, or publicly committed files. The `prod` profile in this lab is purely **simulated data** to verify configuration selection.

### 3.4. Categorizing Combinations

| Group | Handling |
| --- | --- |
| Mandatory per support commitment | All must pass before merge/release per policy |
| Extended or pre-release checks | Run on scheduled CI or before releases |
| Experimental, e.g., JDK early access | Track separately; do not treat as officially supported |

Adding an axis of 3 database engines to a 12-job matrix creates **36 jobs** if running the full Cartesian product. Balance coverage against runner cost without silently dropping environments you claim to support.

## 4. Creating a Sample Ant Project with Two Profiles

So that each matrix cell checks a concrete result, we use a small Java program that reads a configuration file from the classpath. The lab needs no external test libraries; the test is a Java program throwing `AssertionError` on mismatch.

```text
ant-matrix-demo/
├── build.xml
├── config/
│   ├── dev/app.properties
│   └── prod/app.properties
└── src/
    ├── main/java/demo/App.java
    └── test/java/demo/AppTest.java
```

**`config/dev/app.properties`**

```properties
app.profile=dev
```

**`config/prod/app.properties`**

```properties
app.profile=prod
```

**`src/main/java/demo/App.java`**

```java
package demo;

import java.io.IOException;
import java.io.InputStream;
import java.util.Properties;

public final class App {
    private App() {}

    public static String configuredProfile() throws IOException {
        Properties props = new Properties();
        try (InputStream in = App.class.getResourceAsStream("/app.properties")) {
            if (in == null) {
                throw new IOException("Missing app.properties");
            }
            props.load(in);
        }
        String value = props.getProperty("app.profile");
        if (value == null || value.isBlank()) {
            throw new IOException("Missing app.profile");
        }
        return value;
    }

    public static void main(String[] args) throws IOException {
        System.out.println("profile=" + configuredProfile());
    }
}
```

**`src/test/java/demo/AppTest.java`**

```java
package demo;

public final class AppTest {
    private AppTest() {}

    public static void main(String[] args) throws Exception {
        String expected = System.getProperty("expected.profile");
        String actual = App.configuredProfile();
        if (expected == null || !expected.equals(actual)) {
            throw new AssertionError(
                "Expected " + expected + ", but got " + actual
            );
        }
        System.out.println("Profile test passed: " + actual);
    }
}
```

If a job selects `prod` yet the JAR packages `dev`'s `app.properties`, the test fails. This verifies packaged contents rather than merely checking whether an artifact file exists.

### 4.1. `build.xml` for Uniform CI Invocation

The example requires JDK 17 or newer and an Ant version supporting the `release` attribute on `<javac>`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="ant-matrix-demo" default="verify" basedir=".">
    <property name="build.profile" value="dev"/>
    <property name="bytecode.release" value="17"/>

    <property name="build.dir" location="build/${build.profile}"/>
    <property name="classes.dir" location="${build.dir}/classes"/>
    <property name="tests.dir" location="${build.dir}/test-classes"/>
    <property name="dist.dir" location="${build.dir}/dist"/>

    <target name="validate">
        <condition property="supported.profile">
            <or>
                <equals arg1="${build.profile}" arg2="dev"/>
                <equals arg1="${build.profile}" arg2="prod"/>
            </or>
        </condition>
        <fail unless="supported.profile"
              message="Unsupported profile: ${build.profile}"/>
        <available file="config/${build.profile}/app.properties"
                   property="config.exists"/>
        <fail unless="config.exists"
              message="Missing config file for ${build.profile}"/>
    </target>

    <target name="clean">
        <delete dir="${build.dir}" quiet="true"/>
    </target>

    <target name="compile" depends="validate">
        <mkdir dir="${classes.dir}"/>
        <javac srcdir="src/main/java"
               destdir="${classes.dir}"
               includeantruntime="false"
               encoding="UTF-8"
               debug="true"
               release="${bytecode.release}"/>
    </target>

    <target name="resources" depends="compile">
        <copy file="config/${build.profile}/app.properties"
              tofile="${classes.dir}/app.properties"/>
    </target>

    <target name="compile-tests" depends="resources">
        <mkdir dir="${tests.dir}"/>
        <javac srcdir="src/test/java"
               destdir="${tests.dir}"
               includeantruntime="false"
               encoding="UTF-8"
               debug="true"
               release="${bytecode.release}">
            <classpath>
                <pathelement location="${classes.dir}"/>
            </classpath>
        </javac>
    </target>

    <target name="test" depends="compile-tests">
        <java classname="demo.AppTest"
              fork="true"
              failonerror="true">
            <classpath>
                <pathelement location="${classes.dir}"/>
                <pathelement location="${tests.dir}"/>
            </classpath>
            <sysproperty key="expected.profile"
                         value="${build.profile}"/>
        </java>
    </target>

    <target name="dist" depends="resources">
        <mkdir dir="${dist.dir}"/>
        <jar destfile="${dist.dir}/app.jar"
             basedir="${classes.dir}"
             duplicate="fail">
            <manifest>
                <attribute name="Main-Class" value="demo.App"/>
                <attribute name="Implementation-Version" value="1.0.0"/>
            </manifest>
        </jar>
    </target>

    <target name="verify" depends="test,dist">
        <echo message="Verified ${build.profile}: ${dist.dir}/app.jar"/>
    </target>
</project>
```

Explanation:

- `-Dbuild.profile=prod` overrides the default `dev` in the Ant file. Ant properties are not arbitrarily overwritten once set.
- `-Dbytecode.release=17` specifies the output bytecode/API level; it does not change the actual JDK running Ant.
- `validate` rejects unknown profiles or missing configs.
- `build/dev` and `build/prod` separate outputs, avoiding accidentally picking up resources from another profile.
- `test` runs in a forked JVM with `failonerror="true"` so test failures turn the build red.
- `dist` packages classes and `app.properties` into the JAR, and `verify` requires both testing and packaging.

Run manually on a machine with Ant and JDK installed:

```bash
ant -version
java -version
ant -noinput -Dbuild.profile=dev clean verify
java -jar build/dev/dist/app.jar
ant -noinput -Dbuild.profile=prod clean verify
java -jar build/prod/dist/app.jar
```

Running the JARs must print `profile=dev` and `profile=prod` respectively. Target `clean` deletes only the output directory of the selected profile.

## 5. Declaring a GitHub Actions Matrix

GitHub Actions serves as a concrete CI syntax example. Projects using Jenkins or GitLab CI can invoke the same `build.xml`, adapting only the matrix syntax and runner setup.

Create **`.github/workflows/ant-matrix.yml`**:

```yaml
name: Ant compatibility matrix

on:
  push:
  pull_request:
  workflow_dispatch:

jobs:
  build-matrix:
    name: ${{ matrix.os }} / JDK ${{ matrix.jdk }} / ${{ matrix.profile }}
    runs-on: ${{ matrix.os }}
    strategy:
      fail-fast: false
      matrix:
        os: [ubuntu-latest, windows-latest, macos-latest]
        jdk: ['17', '21']
        profile: [dev, prod]

    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Install JDK
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: ${{ matrix.jdk }}

      - name: Install fixed Ant version
        shell: pwsh
        run: |
          $v = '1.10.15'
          $filename = "apache-ant-$v-bin.zip"
          $url = "https://archive.apache.org/dist/ant/binaries/$filename"
          $archive = Join-Path $env:RUNNER_TEMP $filename
          Invoke-WebRequest -Uri $url -OutFile $archive
          Expand-Archive -LiteralPath $archive -DestinationPath $env:RUNNER_TEMP
          $antHome = Join-Path $env:RUNNER_TEMP "apache-ant-$v"
          "ANT_HOME=$antHome" >> $env:GITHUB_ENV
          (Join-Path $antHome 'bin') >> $env:GITHUB_PATH

      - name: Show toolchain
        shell: pwsh
        run: |
          java -version
          if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
          ant -version
          if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

      - name: Build and verify
        shell: pwsh
        run: |
          ant -noinput -f build.xml "-Dbuild.profile=${{ matrix.profile }}" "-Dbytecode.release=17" clean verify
          if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

      - name: Smoke test packaged JAR
        shell: pwsh
        run: |
          java -jar "build/${{ matrix.profile }}/dist/app.jar"
          if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

      - name: Upload representative artifact
        if: matrix.os == 'ubuntu-latest' && matrix.jdk == '21' && matrix.profile == 'prod'
        uses: actions/upload-artifact@v4
        with:
          name: app-ubuntu-jdk21-prod
          path: build/prod/dist/app.jar
          if-no-files-found: error

  compatibility-gate:
    name: Compatibility gate
    needs: build-matrix
    if: always()
    runs-on: ubuntu-latest
    steps:
      - name: Require all matrix jobs to pass
        shell: bash
        run: |
          test "${{ needs.build-matrix.result }}" = "success"
```

The illustrative workflow assumes GitHub-hosted runners have PowerShell `pwsh` and connectivity to the Ant archive. Installing a fixed Ant version avoids relying on whatever Ant happens to be pre-installed on the runner. In production systems, **verify the Ant distribution's checksum/signature against a trusted value or source**, and pin actions by commit SHA if the organization requires stronger supply-chain protection. `@v4` tags pin a major action version, not an immutable commit.

### 5.1. How It Works

**`matrix`** expands into 12 independent jobs. `runs-on` picks the OS. `setup-java` installs the JDK per `matrix.jdk`. The Ant install step ensures Ant is available across all three OSes, because **`setup-java` does not install Ant**.

**`fail-fast: false`** keeps remaining jobs running when one combination fails. This gathers complete compatibility coverage; this setting **does not turn failures into successes**.

**`-Dbytecode.release=17`** checks the same Java 17 output target when building with JDK 17 or JDK 21. For code or dependencies requiring Java 21, configure valid combinations and target releases accordingly; JDK 17 cannot compile for release 21.

**`Smoke test packaged JAR`** verifies artifact execution, catching cases where unit tests pass yet the JAR lacks a manifest or resources. In real products, smoke tests should assert output validity; this example checks JVM exit code while `AppTest` already verifies the profile.

**`Upload representative artifact`** saves a single representative release artifact to reduce storage overhead. If keeping artifacts per environment, give each combination a distinct name, such as including OS/JDK/profile, to prevent collisions.

**`compatibility-gate`** aggregates the matrix job group's result. This can serve as a stable required check in branch protection, provided all mandatory jobs actually belong to the aggregated group and skip/error rules do not distort status meaning.

## 6. Running a Reduced Matrix: `exclude` and `include`

Running all 12 combinations is usually cleanest. When specific combinations are genuinely unsupported, declare `exclude`:

```yaml
strategy:
  fail-fast: false
  matrix:
    os: [ubuntu-latest, windows-latest, macos-latest]
    jdk: ['17', '21']
    profile: [dev, prod]
    exclude:
      - os: macos-latest
        jdk: '17'
        profile: dev
```

This leaves **11 jobs**. Never use `exclude` just to hide a failing combination that is still part of the support commitment.

When only a specific subset of combinations is desired, use `include` on its own:

```yaml
strategy:
  fail-fast: false
  matrix:
    include:
      - os: ubuntu-latest
        jdk: '17'
        profile: dev
      - os: ubuntu-latest
        jdk: '21'
        profile: prod
      - os: windows-latest
        jdk: '17'
        profile: prod
      - os: macos-latest
        jdk: '21'
        profile: prod
```

This list creates **four jobs** because each `include` entry defines an explicit combination. This can serve as a fast pull-request matrix while pre-release pipelines still run the full official combinations.

| When | Example Scope |
| --- | --- |
| Pull request | Mandatory matrix or a representative subset if policy permits |
| Push to main branch | Broader combinations to catch platform bugs |
| Scheduled run | Extended OS/JDKs, JDK vendors, or early-access versions |
| Before release | **All** committed combinations and release artifact verification |

To cap concurrent running jobs while keeping all 12 combinations, add `max-parallel: 4` under `strategy`. This throttles runner usage without reducing test coverage.

## 7. Distinguishing Ant Properties and Java System Properties

The command:

```bash
ant -noinput -Dbuild.profile=prod -Dbytecode.release=17 clean verify
```

passes **Ant properties** readable in XML as `${build.profile}` and `${bytecode.release}`. They do not automatically become system properties of the JVM running the application.

| Parameter Type | Example | Received By |
| --- | --- | --- |
| Ant property | `ant -Dbuild.profile=prod` | `build.xml` |
| JVM option running Ant | `ANT_OPTS="-Duser.timezone=UTC"` | Ant's JVM process, launcher-dependent |
| System property for child JVM | `<sysproperty key="expected.profile" value="prod"/>` | Tests run via `<java fork="true">` |

That is why the example uses:

```xml
<sysproperty key="expected.profile" value="${build.profile}"/>
```

If an application depends on timezone, set `<sysproperty key="user.timezone" value="UTC"/>` explicitly on the test JVM. However, if the product must support multiple timezones, add tests covering them rather than forcing every test to UTC.

Never put tokens, passwords, or production access keys into `app.properties` or `-D...` flags visible in logs. Integration tests needing secrets should obtain them from the CI secret vault with least privilege; jobs testing production-like configurations should use safe test values.

## 8. Checks to Perform in Every Matrix Cell

### 8.1. Compilation and Dependencies

- Verify `java -version` and `ant -version` in logs rather than trusting job names.
- Ensure classes and resources are compiled from current sources; do not restore stale incompatible outputs from cache.
- When targeting Java 17, verify dependencies do not require a newer Java runtime.
- When using annotation processors, compiler plugins, or native libraries, verify compatibility across every supported JDK/OS.

### 8.2. Testing

- Tests must cover the required scope, and failures must cause Ant to exit non-zero.
- If using JUnit, produce XML reports and retain results per combination.
- Never configure error suppression just because a job is slow or intermittent.
- OS-specific tests may run conditionally, yet must reflect real feature characteristics rather than masking supported environments.

### 8.3. Artifacts

- Check that the JAR/WAR/ZIP contains all expected classes, resources, manifest, and layout.
- Run smoke tests against the packaged artifact, not just the classes directory.
- If scripts require execute permissions on Linux/macOS, check executable bits after packaging/extraction.
- If releasing a single artifact, verify **the exact artifact to be released** across target runtimes.

### 8.4. Operating System Differences

| Topic | What to Watch |
| --- | --- |
| Filenames | Linux is typically case-sensitive; Windows is typically case-insensitive by default |
| Paths | Use `location`, `<path>`, and cross-platform Ant tasks instead of manual path concatenation |
| Shell | Unix `rm -rf` is not PowerShell; prefer `<delete>` in Ant |
| Encoding | Set UTF-8 for sources/resources when required by contract; test Unicode filenames |
| Newlines | Scripts/text may use LF or CRLF; do not assume byte-for-byte identity |
| Symlinks/permissions | Behavior differs by OS, filesystem, and runner account |
| Native dependencies | `.dll`, `.so`, `.dylib` files and CPU architectures are not interchangeable |

## 9. Two Matrix Models to Distinguish

**Build-many:** every JDK/OS cell compiles and packages independently. This verifies the build process works in each environment, though it can produce differing JARs.

**Build-once-test-many:** one job builds the canonical artifact, and other jobs download **that exact artifact** to run runtime tests and smoke tests. This directly proves a single release file works across all announced environments.

| Question | Build-many | Build-once-test-many |
| --- | --- | --- |
| Does code compile on Windows/JDK 17? | Proves it | Not directly |
| Does a single JAR run across multiple OSes/JDKs? | Not guaranteed, as each job builds separately | Tests directly |
| Can bytes be compared across toolchains? | Possible if artifacts are saved | Not the goal |
| Does it cut redundant compilation time? | Usually less | Usually yes |

Both models can be combined: verify compilation on supported build environments while testing **the selected release artifact** on target runtimes.

Differing checksums across cells are not automatically a bug: differing JDKs, manifests, timestamps, or compression can alter bytes. If the project requires reproducible builds, control ZIP/JAR timestamps, entry ordering, metadata, dependencies, tool versions, and inputs together. If only functional compatibility is required, tests and artifact validation provide the primary evidence.

## 10. Matrix Outcomes and Root-Cause Triage

Observed patterns:

| Symptom | Likely Area to Inspect |
| --- | --- |
| Only Windows cells fail, across all JDKs/profiles | Paths, shell commands, permissions, filesystem |
| Only JDK 21 cells fail across multiple OSes | Compiler/JVM, dependency, or plugin incompatibility |
| All `prod` cells fail | Prod resources/config, target conditions, or profile tests |
| Only one cell fails | Specific OS + JDK + profile intersection |
| Many cells fail during dependency download | Repository/network/runner issue, not necessarily an app bug |

When investigating, locate the first error in logs, identify the running Ant target, record OS/JDK/Ant/profile info, and compare against a job differing along **only one axis**. Infrastructure failures that abort or prevent a job from completing should not count as compatibility evidence.

A passing report matrix might look like:

| JDK | Ubuntu dev/prod | Windows dev/prod | macOS dev/prod |
| --- | --- | --- | --- |
| 17 | Pass / Pass | Pass / Pass | Pass / Pass |
| 21 | Pass / Pass | Pass / Pass | Pass / Pass |

This is an **illustrative report template**, not measurements from a real project. For an untested cell, mark `Not run` rather than inferring success from another cell.

## 11. Reducing Cost Without Compromising Verification

1. **Cache dependencies with proper keys:** downloaded libraries can be cached, provided keys separate native/JDK/OS variants. Never blindly reuse `build/` across jobs, because timestamps can trick Ant into treating stale outputs as up to date.
2. **Limit concurrent jobs:** `max-parallel` prevents overloading shared integration test services without shrinking the combination count.
3. **Tier test suites:** run unit tests across every combination; run extended integration tests on schedule or pre-release if quality rules permit.
4. **Keep logic in Ant:** invoke the same `verify` target across all runners and vary profiles via parameters; minimize OS-specific script branches.
5. **Store reports selectively:** rather than uploading large artifacts for every cell, upload the representative release artifact alongside reports/logs for key or failing cells.

A fast matrix that skips necessary tests or reuses stale output caches **does not prove product compatibility**.

## 12. JUnit Reporting in Real Projects

The lesson example uses plain Java `AppTest` so it runs out of the box with Ant and a JDK. Real projects typically use a testing framework. With the classic JUnit task, the snippet below shows generating XML reports and halting on failures:

```xml
<junit printsummary="yes"
       haltonerror="true"
       haltonfailure="true"
       fork="true">
    <classpath refid="test.classpath"/>
    <formatter type="xml"/>
    <batchtest todir="${build.dir}/test-reports">
        <fileset dir="${tests.dir}">
            <include name="**/*Test.class"/>
        </fileset>
    </batchtest>
</junit>
```

This snippet **requires integrating** a classpath, report directory, libraries, and a compatible JUnit task. Do not paste it verbatim into a project lacking JUnit setup and expect it to run. For JUnit 5, use a compatible launcher/task.

Uploading reports from each GitHub Actions job:

```yaml
- name: Upload test reports
  if: always()
  uses: actions/upload-artifact@v4
  with:
    name: tests-${{ matrix.os }}-jdk${{ matrix.jdk }}-${{ matrix.profile }}
    path: build/${{ matrix.profile }}/test-reports/
    if-no-files-found: warn
```

The artifact name includes every axis so parallel jobs do not collide. `if: always()` retrieves reports even when tests fail, provided the runner is intact and reports were written.

## 13. Common Mistakes

**Changing only `JAVA_HOME` by job label.** The actual `java`/`javac` on `PATH` may differ from expectations. Log versions inside every job.

**Assuming `release=17` equals testing on a Java 17 runtime.** You must actually run code/tests on JDK 17, not merely cross-compile for Java 17 on JDK 21.

**Using non-portable shell commands.** Raw Bash scripts may fail on Windows. Prefer Ant tasks or cross-platform shells.

**Treating `fail-fast: false` as “allow failures”.** This option only stops other jobs from cancelling early; failing cells still stay red.

**Setting `continue-on-error` on mandatory combinations.** This can cause the gate to misreport the status of supported commitments.

**Skipping the packaged artifact.** Tests running from a classes directory can pass while the JAR lacks resources or a manifest. Add smoke tests against the real package.

**Sharing caches without distinguishing OS/JDK/profile.** Stale classes or resources from another combination can leak in and produce false greens.

**Hiding failing combinations with `exclude`.** Exclude only when the support policy intentionally changes; keep support commitments and release criteria synchronized.

**Treating all runner failures as application bugs.** Distinguish test failures, tooling errors, network/dependency outages, and cancelled jobs; all must be resolved before claiming a combination is verified.

## 14. Practice Exercises

1. Create the files in Section 4. Run `ant -noinput -Dbuild.profile=dev clean verify` and `ant -noinput -Dbuild.profile=prod clean verify`; inspect each profile's JAR.
2. Create the workflow in Section 5 in a repository permitted to run GitHub Actions; observe job names and counts across the three axes.
3. Temporarily change `config/prod/app.properties` to `app.profile=dev` and verify that `prod` cells fail in tests. Restore the file.
4. Try `-Dbuild.profile=staging` and observe `validate` rejecting the unsupported profile.
5. Try changing `bytecode.release=17` to `21` in a JDK 17 job; explain why that release level is invalid for a JDK 17 compiler.
6. Create a reduced matrix with `include` and explain which combinations are missing before release. Restore the full matrix for release verification.
7. If the product ships a single JAR, add an artifact upload/download flow to test the exact same JAR on JDK 17/21 and target OSes.

## 15. Key Takeaways

With Apache Ant, **a CI/CD matrix verifies compatibility commitments**. The CI platform selects runners, JDKs, and configurations; `build.xml` supplies consistent build/test/package logic. Each combination must verify the real JDK, run tests whose exit code reflects failures, and validate artifacts in that environment.

A pipeline meets expectations when **all mandatory combinations** run and pass, and tests/reports/artifacts are archived for traceability. If the release is a single artifact, verify that exact artifact across all supported runtimes rather than relying solely on separately built per-job artifacts.

## References

- [Apache Ant — Running Ant](https://ant.apache.org/manual/running.html): CLI options and properties.
- [Apache Ant — Buildfile](https://ant.apache.org/manual/using.html): targets, dependencies, projects.
- [Apache Ant — Javac](https://ant.apache.org/manual/Tasks/javac.html): `release`, classpath, and compilers.
- [Apache Ant — Java](https://ant.apache.org/manual/Tasks/java.html): `fork`, `failonerror`, `sysproperty`.
- [Apache Ant — Jar](https://ant.apache.org/manual/Tasks/jar.html): packaging and manifests.
- [Apache Ant — JUnit](https://ant.apache.org/manual/Tasks/junit.html): testing and XML reports.
- [GitHub Actions — Matrix strategy](https://docs.github.com/en/actions/using-jobs/using-a-matrix-for-your-jobs): `matrix`, `include`, `exclude`, and `fail-fast`.
- [GitHub Actions — Workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax): jobs, runners, triggers, `needs`, conditions.
- [GitHub Actions — Building Java with Ant](https://docs.github.com/en/actions/tutorials/build-and-test-code/java-with-ant): CI configuration for Apache Ant projects.
