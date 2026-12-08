# Integrating Ant Commands in Jenkins or GitHub Actions

## 1. The Goal of Bringing Ant into CI/CD

Apache Ant is a build automation tool centered around **targets** in `build.xml`. When a developer runs `ant test` or `ant dist` locally, the outcome depends on earlier steps they took: picking the right JDK, installing Ant, pulling the latest source, preparing dependencies, running tests, and saving artifacts. Jenkins or GitHub Actions can automate all of these steps on every push or pull request.

In a CI pipeline, Ant typically owns **the project's build logic**, while the CI platform owns **scheduling, selecting runners/agents, checking out source, provisioning tools, managing access permissions, collecting reports, and storing artifacts**.

Basic workflow:

```mermaid
flowchart TD
    A["Push / Pull request"] --> B["Jenkins agent or GitHub Actions runner"]
    B --> C["Checkout repository"]
    C --> D["Set up JDK and Ant"]
    D --> E["ant -noinput -f build.xml ci"]
    E --> F{"Ant succeeded?"}
    F -->|Yes| G["Save JAR / reports / artifacts"]
    F -->|No| H["Mark pipeline failed"]
    G --> I["Artifact can enter a separate release step"]
```

The core idea is that **CI runs the same Ant targets that developers can run on their own machines**. The CI platform should not have to know individual `javac`, `jar`, or `copy` invocations inside `build.xml`; those operations are encapsulated in Ant targets. When the compilation process needs to change, only the project's build script needs updating.

After this lesson, you will be able to:

- Create an Ant target suited for CI that exits non-zero when checks fail.
- Invoke that target from a `Jenkinsfile` or a GitHub Actions workflow.
- Supply the JDK, Ant, working directory paths, and input properties explicitly.
- Collect artifacts, add test reports, and diagnose why a pipeline behaves differently from a local machine.
- Distinguish **build/test**, **artifact storage**, and **deployment (deploy)** in a CI/CD pipeline.

## 2. Preparing an Ant Project for Direct CI Invocation

Before writing Jenkins or GitHub Actions configuration, establish a working build command at the repository root. A simple layout:

```text
ant-ci-demo/
├── build.xml
├── Jenkinsfile
├── .github/
│   └── workflows/
│       └── ant-ci.yml
└── src/
    ├── main/
    │   └── java/
    │       └── example/
    │           └── App.java
    └── test/
        └── java/
            └── example/
                └── AppSmokeTest.java
```

Both `Jenkinsfile` and `.github/workflows/ant-ci.yml` can coexist in the repository for learning both platforms; real projects only enable the pipelines they intend to use.

### 2.1. A Minimal `build.xml` Reusable on Both Platforms

This example requires JDK 17 or newer and an Ant version supporting the `release` attribute on `<javac>`. It compiles source code, runs a simple check, and packages a JAR.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="ant-ci-demo" default="ci" basedir=".">

    <!-- Centralize path declarations in one place -->
    <property name="main.src" location="src/main/java"/>
    <property name="test.src" location="src/test/java"/>
    <property name="build.dir" location="build"/>
    <property name="main.classes" location="${build.dir}/classes"/>
    <property name="test.classes" location="${build.dir}/test-classes"/>
    <property name="dist.dir" location="dist"/>

    <target name="clean">
        <delete dir="${build.dir}"/>
        <delete dir="${dist.dir}"/>
    </target>

    <target name="compile">
        <mkdir dir="${main.classes}"/>
        <javac srcdir="${main.src}"
               destdir="${main.classes}"
               encoding="UTF-8"
               release="17"
               includeantruntime="false"/>
    </target>

    <target name="compile-test" depends="compile">
        <mkdir dir="${test.classes}"/>
        <javac srcdir="${test.src}"
               destdir="${test.classes}"
               encoding="UTF-8"
               release="17"
               includeantruntime="false">
            <classpath>
                <pathelement location="${main.classes}"/>
            </classpath>
        </javac>
    </target>

    <target name="test" depends="compile-test">
        <java classname="example.AppSmokeTest"
              fork="true"
              failonerror="true">
            <classpath>
                <pathelement location="${main.classes}"/>
                <pathelement location="${test.classes}"/>
            </classpath>
        </java>
    </target>

    <target name="dist" depends="test">
        <mkdir dir="${dist.dir}"/>
        <jar destfile="${dist.dir}/ant-ci-demo.jar"
             basedir="${main.classes}">
            <manifest>
                <attribute name="Main-Class" value="example.App"/>
            </manifest>
        </jar>
    </target>

    <!-- Clean first, then build, test, and package -->
    <target name="ci" depends="clean,dist"/>

</project>
```

Here, `ci` is the pipeline's **unified entry point**. Running `ant ci` causes Ant to execute `clean`, followed by the dependencies of `dist` in the required order: `compile`, `compile-test`, `test`, `dist`. A target executes only once within a single build run even if multiple targets depend on it.

Two noteworthy choices:

- `encoding="UTF-8"` and `release="17"` prevent the compiler from guessing charset or target Java version.
- `failonerror="true"` on `<java>` makes a test program exiting non-zero fail the Ant target. This is how CI knows the build **did not pass**.

The demo uses no external test libraries, so it runs without Maven, Ivy, or JUnit. When a project uses JUnit/TestNG, keep the same pipeline structure while swapping the `test` target for the appropriate test task and XML report configuration.

### 2.2. Source Code and Smoke Test

Contents of `src/main/java/example/App.java`:

```java
package example;

public final class App {
    private App() {
    }

    public static String message() {
        return "Ant CI OK";
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
```

Contents of `src/test/java/example/AppSmokeTest.java`:

```java
package example;

public final class AppSmokeTest {
    private AppSmokeTest() {
    }

    public static void main(String[] args) {
        if (!"Ant CI OK".equals(App.message())) {
            throw new AssertionError("Unexpected application message");
        }
        System.out.println("Smoke test passed");
    }
}
```

An uncaught `AssertionError` terminates the Java process unsuccessfully; because `failonerror="true"`, Ant fails and Jenkins/GitHub Actions receive the failure status. This example demonstrates **the error-reporting mechanism**, not a replacement for a formal unit test suite.

### 2.3. Defining a Shared Command for Local Machines and CI

From the directory containing `build.xml`:

```bash
java -version
ant -version
ant -noinput -f build.xml ci
java -jar dist/ant-ci-demo.jar
```

Meaning of the options:

| Syntax | Effect |
|---|---|
| `ant ci` | Runs target `ci` of the default `build.xml` in the current directory |
| `-f build.xml` | Selects the exact build file; `-buildfile` can also be used |
| `-noinput` | Disallows interactive prompts; suited for automated CI environments |
| `-Dname=value` | Passes an Ant property to adjust allowed build settings |
| `-q` / `-verbose` | Adjusts log verbosity when troubleshooting |
| `-version` | Prints the running Ant version |

If the build file lives in a subdirectory such as `backend/build.xml`, the pipeline must pass the right path or change the working directory:

```bash
ant -noinput -f backend/build.xml ci
```

With `-f`, Ant resolves the project base directory relative to the build file according to project configuration; for relative paths used by shell scripts or external programs, actual **working directory** still matters. Therefore, document working-directory assumptions clearly in the pipeline.

## 3. Integrating Ant in Jenkins

Jenkins typically uses **Pipeline as Code**: a `Jenkinsfile` stored alongside source code describing the stages to run. The Jenkins controller orchestrates work, while the **agent** actually checks out code, runs Ant, and produces artifacts.

### 3.1. Preparing the Jenkins Agent and Tools

Before running the example:

1. Create a Pipeline or Multibranch Pipeline with repository read access that recognizes `Jenkinsfile`.
2. Ensure a Linux agent labeled `linux` exists, can access source code, and has write permission in its workspace. If the label differs, adjust `agent` to match your environment.
3. In Jenkins tool configuration (**Manage Jenkins → Tools**; exact menu names vary by version/UI), configure a JDK named `JDK_17` and an Ant installation named `ANT_1_10`. Names in `Jenkinsfile` must **exactly** match the configured names.
4. Install or enable Pipeline and Ant tool installation plugins per your organization's Jenkins setup. If the agent already has JDK/Ant installed on a fixed image, you can use `PATH` directly instead of `tools`, though stick to one consistent approach.

Having a JDK on the Jenkins controller machine **does not guarantee** the job-executing agent has that JDK. Logging `java -version` and `ant -version` on the agent is what matters for the build.

### 3.2. Complete Declarative Pipeline Example

Contents of `Jenkinsfile` at the root directory:

```groovy
pipeline {
    agent { label 'linux' }

    options {
        skipDefaultCheckout(true)
        timeout(time: 20, unit: 'MINUTES')
    }

    tools {
        jdk 'JDK_17'
        ant 'ANT_1_10'
    }

    stages {
        stage('Checkout') {
            steps {
                checkout scm
            }
        }

        stage('Toolchain') {
            steps {
                sh 'java -version'
                sh 'ant -version'
            }
        }

        stage('Build and test') {
            steps {
                sh 'ant -noinput -f build.xml ci'
            }
        }
    }

    post {
        success {
            archiveArtifacts artifacts: 'dist/*.jar',
                             fingerprint: true
        }
    }
}
```

Key components:

- `agent { label 'linux' }` picks an agent with the matching label. `sh` requires a compatible shell environment; do not use `sh` on Windows-only agents.
- `skipDefaultCheckout(true)` disables the automatic checkout so the `Checkout` stage explicitly calls `checkout scm`. This makes the flow transparent and avoids checking out twice.
- `tools` injects the JDK and Ant registered in Jenkins into the pipeline's execution environment.
- `timeout` protects the job against hanging indefinitely.
- `sh 'ant -noinput -f build.xml ci'` runs the prepared Ant target. If Ant exits non-zero, the `sh` step normally fails and marks the stage/job as failed.
- `post { success { archiveArtifacts ... } }` archives the JAR in Jenkins after a successful build. `fingerprint: true` enables Jenkins to record artifact fingerprints via Jenkins's fingerprinting mechanism.

`checkout scm` works smoothly in SCM-bound Jenkins Pipelines. If creating a standalone Pipeline not bound to an SCM repository, configure checkout explicitly for the source type.

There is no need to call Jenkins from Ant: Jenkins invokes Ant via a shell command, while `build.xml` only describes build logic.

### 3.3. Windows Agents and Subdirectories

On a Windows agent, replace the shell step with a batch command:

```groovy
stage('Build and test') {
    steps {
        bat 'ant -noinput -f build.xml ci'
    }
}
```

If the repository holds multiple projects and the Ant project resides in `legacy-app/`, use the `dir` step:

```groovy
stage('Build and test') {
    steps {
        dir('legacy-app') {
            sh 'ant -noinput -f build.xml ci'
        }
    }
}
```

Then adjust the `archiveArtifacts` path to locate the artifact **relative to the workspace root** (for instance, `legacy-app/dist/*.jar`). Paths in `archiveArtifacts` do not automatically change just because an earlier step ran inside `dir(...)`.

### 3.4. Bringing Unit Test Reports into Jenkins

The demo uses a plain Java smoke test and produces no XML. For JUnit projects, configure the Ant test target to emit JUnit XML reports, e.g., to `build/test-reports/TEST-*.xml`. Jenkins can read the reports with:

```groovy
post {
    always {
        junit testResults: 'build/test-reports/TEST-*.xml',
              allowEmptyResults: false
    }
    success {
        archiveArtifacts artifacts: 'dist/*.jar',
                         fingerprint: true
    }
}
```

This is a **replacement/adjustment example for the `post` block** in the earlier pipeline, applicable **only when the Ant target actually writes XML files**. The `junit` step does not run tests itself; it only reads results produced by the test runner. `allowEmptyResults: false` catches wrong paths or cases where tests should have run yet produced no reports. When running tests that do not emit XML, rely on logs and exit codes to determine pass/fail.

## 4. Integrating Ant in GitHub Actions

GitHub Actions declares workflows under `.github/workflows/`. A workflow is triggered by repository events, contains one or more **jobs**, and each job runs **steps** on a runner; every `run` command executes inside that runner environment.

### 4.1. Workflow for Push, Pull Request, and Manual Triggers

Contents of `.github/workflows/ant-ci.yml`:

```yaml
name: Ant CI

on:
  push:
  pull_request:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  build:
    name: Build with Apache Ant
    runs-on: ubuntu-24.04
    timeout-minutes: 20

    steps:
      - name: Checkout source
        uses: actions/checkout@v4

      - name: Set up JDK 17
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'

      - name: Install Apache Ant
        run: |
          sudo apt-get update
          sudo apt-get install -y ant

      - name: Show tool versions
        run: |
          java -version
          ant -version

      - name: Compile, test and package
        run: ant -noinput -f build.xml ci

      - name: Upload JAR artifact
        uses: actions/upload-artifact@v4
        with:
          name: ant-ci-demo-jar
          path: dist/*.jar
          if-no-files-found: error
```

In this workflow:

- `on` defines **when** CI runs. `push` and `pull_request` validate changes, while `workflow_dispatch` enables manual runs.
- `permissions: contents: read` restricts the default token to read-only source checkout.
- `runs-on: ubuntu-24.04` selects a specific Linux runner label. This stabilizes OS choice, though images and installed packages still update over time.
- `actions/checkout` retrieves source code; `actions/setup-java` installs the target JDK.
- Installing Ant via the runner's OS package is a **simple starting point**, not a way to pin an exact Ant version for reproducible builds.
- `run: ant -noinput -f build.xml ci` propagates Ant's exit status to the step. When it fails, normal subsequent steps do not run.
- `actions/upload-artifact` stores the JAR for download from the workflow run page. `if-no-files-found: error` catches cases where the build target succeeds yet writes no file at the expected path.

The YAML uses major versions of GitHub Actions; in real deployments, choose organization-approved action versions and consider pinning by commit SHA for supply-chain control.

### 4.2. Runners, `PATH`, and Installing Ant

GitHub-hosted runners come with some pre-installed tools, yet **their list or versions should not be treated as an immutable contract**. The workflow above explicitly installs `ant` and prints `java -version` and `ant -version` for traceability.

If a project needs an exact Ant release—for example, to guarantee task or plugin behavior—choose one of these options:

1. Use a container image containing the exact controlled JDK, Ant, and system tools; for high immutability, pin the image by digest.
2. Download the specified Ant release archive, verify its checksum/signature, and set `ANT_HOME`/`PATH` in the step.
3. Use a self-hosted runner with strictly managed software versions.

Pin both the **JDK** and dependencies, not Ant alone. Identical `ant -version` output does not guarantee identical JDKs or libraries.

### 4.3. Preserving Test Reports Even When the Build Fails

If the Ant target produces JUnit XML reports, add a report upload step:

```yaml
      - name: Upload test reports
        if: ${{ always() }}
        uses: actions/upload-artifact@v4
        with:
          name: junit-test-reports
          path: build/test-reports/TEST-*.xml
          if-no-files-found: warn
```

`always()` ensures this step is evaluated even if the preceding build/test step failed. For more complex workflows, add conditions to avoid uploading when a job is cancelled if operations require it. `if-no-files-found: warn` fits when reports might be absent due to an early build failure; if a report is always mandatory, use `error` to catch configuration mistakes.

Importantly, **uploading XML does not automatically render test result UI**. Jenkins has the `junit` step to display test reports; GitHub Actions only stores artifacts in this example. To get annotations or test summary tables directly in GitHub, add an action or tool that parses JUnit XML.

### 4.4. Ant Projects in Subdirectories

GitHub Actions supports `working-directory` per step or as a job default. Example:

```yaml
      - name: Build backend
        working-directory: legacy-app
        run: ant -noinput -f build.xml ci

      - name: Upload backend JAR
        uses: actions/upload-artifact@v4
        with:
          name: backend-jar
          path: legacy-app/dist/*.jar
          if-no-files-found: error
```

Artifact paths in `upload-artifact` resolve relative to the checked-out workspace unless otherwise configured. Thus, specify `legacy-app/dist/*.jar` rather than `dist/*.jar`.

## 5. How Jenkins and GitHub Actions Compare

Both need the exact same Ant command:

```bash
ant -noinput -f build.xml ci
```

Differences lie mainly in how each CI platform manages environments and data:

| Requirement | Jenkins | GitHub Actions |
|---|---|---|
| Config location | `Jenkinsfile` in the repository (common) | `.github/workflows/*.yml` |
| Execution machine | Jenkins agent / agent label | GitHub-hosted or self-hosted runner |
| Triggers | SCM webhooks, multibranch, schedules, or job config | `on: push`, `pull_request`, `workflow_dispatch`, schedules... |
| JDK & Ant setup | Jenkins Tools, `PATH`, container, or agent image | `setup-java`, packages, containers, or runner image |
| Running Ant | `sh 'ant ...'` or `bat 'ant ...'` | `run: ant ...` |
| Collecting JARs | `archiveArtifacts` | `actions/upload-artifact` |
| Rendering JUnit XML | `junit` step (with plugin) | Upload artifact or use a report-parsing tool/action |
| Secrets | Jenkins Credentials and pipeline scoping | GitHub Actions secrets/variables and permissions |
| Success condition | Step exit status and stage status | Step exit status and job status |

Neither platform inherently understands what `dist` or `ci` means: they only execute commands. Ant must accurately define targets, dependencies, and failure reporting.

## 6. Passing Parameters from the Pipeline to Ant

A reusable Ant script often exposes a few properties for environment configuration without altering core build behavior. Example:

```xml
<project name="ant-ci-demo" default="ci">
    <property name="build.profile" value="local"/>

    <target name="show-profile">
        <echo message="Selected profile: ${build.profile}"/>
    </target>

    <target name="ci" depends="show-profile"/>
</project>
```

This is a **standalone snippet illustrating Ant properties**, not a replacement for the full `build.xml` in Section 2. Invocation:

```bash
ant -noinput -Dbuild.profile=ci show-profile
```

An Ant property set via `-D` on the command line overrides defaults defined by `<property>`. Thus Jenkins can call:

```groovy
sh 'ant -noinput -Dbuild.profile=ci -f build.xml ci'
```

And GitHub Actions:

```yaml
- name: Build with CI profile
  run: ant -noinput -Dbuild.profile=ci -f build.xml ci
```

Use only properties with **clear semantics and controlled values**, such as environment names, output paths, or permitted check toggles. Any property that swaps test targets for no-op targets should be treated carefully, as it can produce green pipelines without testing the code.

### 6.1. Never Put Secrets Directly in `build.xml`

If a build requires tokens to download dependencies from an internal repository, use the CI platform's secret mechanism:

- Jenkins: store tokens in **Credentials**, restrict their scope, and pass them to commands inside `withCredentials` blocks when needed.
- GitHub Actions: use **repository/environment secrets**, injected into the environment of only the authorized step; never hardcode tokens in YAML.

Example accessing a secret in GitHub Actions via a step environment variable:

```yaml
      - name: Resolve private dependencies
        env:
          REPOSITORY_TOKEN: ${{ secrets.REPOSITORY_TOKEN }}
        run: ant -noinput -f build.xml resolve-private
```

Here `resolve-private` is only an **illustrative target name**; define it in your actual `build.xml`. The Ant task or invoked tool must read that environment variable compatibly, e.g., via `${env.REPOSITORY_TOKEN}` after `<property environment="env"/>`. Keep in mind that secrets mapped to properties can still be printed to logs if `echo` or verbose mode exposes them. Minimize secret logging and avoid passing secrets as command-line arguments when safer alternatives exist.

Workflows triggered by pull requests from forks usually do not receive repository secrets like trusted workflows; exact access rules depend on event types and repository settings. Design CI so **public pull request checks require no release secrets**.

## 7. Dependency Caching, Artifacts, and Deployment Are Three Separate Things

### 7.1. Caching to Speed Up Subsequent Builds

If an Ant project uses Apache Ivy or another library fetcher, downloading dependencies on every run slows CI down. Jenkins or GitHub Actions can cache download directories, such as Ivy's cache, given appropriate paths and cache policies.

An example **only for projects actually using Ivy** in GitHub Actions:

```yaml
      - name: Cache Ivy dependencies
        uses: actions/cache@v4
        with:
          path: ~/.ivy2/cache
          key: ${{ runner.os }}-ivy-${{ hashFiles('ivy.xml') }}
```

The key incorporates the OS and a hash of the dependency descriptor to avoid restoring stale caches when dependencies change. If dependencies are declared across multiple files, include all relevant files in the key. Caching is a performance optimization; for mutable dependencies, verify versions and package integrity rather than trusting the cache blindly.

**Never use a cache as the official release source of a JAR.** The `dist/*.jar` artifact is the output of the current build; dependency caches only assist in building it.

### 7.2. Saving Artifacts After a Build Does Not Make a Release

In Jenkins:

```groovy
archiveArtifacts artifacts: 'dist/*.jar', fingerprint: true
```

In GitHub Actions:

```yaml
- uses: actions/upload-artifact@v4
  with:
    name: ant-ci-demo-jar
    path: dist/*.jar
    if-no-files-found: error
```

These steps **preserve and allow downloading a job/run's build outputs**, yet do not automatically push the JAR to production servers, Maven repositories, or GitHub Releases. When CD is needed, add a **separate release job/stage** gated by approved branches/tags, minimal write permissions, artifact verification, and proper approvals.

A CI pipeline that only compiles, tests, and archives artifacts already provides value even before deployment is configured.

## 8. Stability and Reproducibility of Ant Pipelines

Moving Ant commands to CI improves consistency, but reproducible results require controlling additional inputs and environment settings:

| Component | Recommended Practice |
|---|---|
| JDK | State JDK version/line; if byte-identical builds are needed, pin the exact JDK release |
| Ant | Use a known Ant version; do not blindly rely on whatever Ant happens to be on `PATH` |
| Plugins and libraries | Pin versions; avoid floating latest or snapshots that change continually |
| Encoding | Specify UTF-8 in `<javac>` and text I/O operations |
| Locale, timezone | Fix when generated data depends on formatting; use fixed input timestamps if needed |
| Line endings | Standardize LF/CRLF for sources and text artifacts by file type |
| Paths | Use clean workspace layouts; never embed local personal absolute paths |
| Build metadata | Avoid embedding current wall-clock time, runner names, random workspaces, or uncontrolled env vars into artifacts |
| ZIP/JAR archives | If identical JAR hashes are required, control entry metadata, ordering, and timestamps as supported by the toolchain |
| Access permissions | Grant tokens minimum required rights; pull request builds should be read-only and never auto-release |

At the CI level, a simple improvement is having the top-level `ci` target run `clean` before `compile`. This prevents stale files from previous runs from masking errors. On ephemeral runners workspaces start clean, yet **never assume** that for long-lived Jenkins agents or self-hosted runners.

Some large projects run targets in parallel for speed. Do this only if targets have disjoint output paths and strict dependencies; two processes writing to `build/classes` or `dist` simultaneously produce unpredictable results.

## 9. Troubleshooting Common Errors in Jenkins and GitHub Actions

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `ant: command not found` | Ant not installed or `ant` missing from `PATH` | Configure Jenkins Tools, install Ant in workflow, check `ant -version` |
| `JAVA_HOME is not defined correctly` | Wrong JDK selected or Ant launcher cannot locate Java | Verify `java -version`, `JAVA_HOME`, and agent/runner JDK setup |
| `Target "ci" does not exist` | `build.xml` lacks `ci` or pipeline points to wrong file | Inspect targets in `build.xml` and `-f` argument |
| `srcdir does not exist` | Incomplete checkout or wrong working directory | Check checkout stage and directory containing `build.xml` |
| Jenkins reports `No such DSL method 'ant'` or ignores tool | Missing plugin/tool type or incorrect DSL | Verify plugins and Jenkins Tools config; use `sh 'ant ...'` if on `PATH` |
| Jenkins `sh: not found` on Windows agent | Using Unix shell step on Windows | Use `bat` or select a Linux agent |
| Ant tests fail yet pipeline stays green | Target ignores exit code or script swallows error | Set `failonerror="true"`, avoid `|| true` or exit-code suppression |
| `archiveArtifacts` / `upload-artifact` finds no JAR | Target produced no file, wrong relative path, or job stopped before packaging | Check `dist.dir`, working directory, and `dist` target logs |
| Tests ran yet no reports appear | No JUnit XML produced or wrong report path | Configure test runner for XML output; only use Jenkins `junit`/upload when files exist |
| Fails only on CI | Different JDK/Ant/dependency versions, env vars, timezone, paths, or permissions | Compare version logs and inputs; reproduce full command locally |
| Build hangs waiting for keyboard input | Interactive task or external tool prompting | Use `-noinput` and pass non-interactive flags to invoked tools |
| Two builds write to the same folder | Shared workspace or script writes outside project dir | Isolate workspaces/outputs per job and manage concurrency |

### 9.1. Investigating Failures from Ant's Exit Code

Ant follows a basic rule: a failed target makes the `ant` process exit non-zero. Jenkins `sh` and GitHub Actions `run` treat non-zero exit codes as step failures by default. Therefore, never accidentally **swallow failures**:

```bash
# Avoid in steps that must enforce success:
ant -noinput ci || true
```

To inspect why Ant failed, increase log verbosity for a diagnostic run:

```bash
ant -noinput -verbose -f build.xml ci
```

Avoid enabling verbose mode broadly when secrets or sensitive configuration are present. In CI, prefer clear contextual error messages right inside Ant targets or tasks so logs pinpoint which file or condition stopped the build.

### 9.2. Verifying Tests Actually Run

In the demo, the `test` step runs `example.AppSmokeTest` with `fork="true"` and `failonerror="true"`. To verify failure propagation, temporarily change the expected string in the smoke test to a wrong value and re-run `ant -noinput ci` on a test branch. Ant should halt at `test`, never complete `dist`, and the CI job must report failure.

With JUnit or TestNG, confirm that the Ant task turns test failures into a build failure; depending on the runner, generating an XML report alone may not fail Ant. Where needed, configure failure controls such as `haltonfailure`, `haltonerror`, or failure-property checks specific to the task.

## 10. Extending the Pipeline Once Basic CI Works

Once a standard command is working, extend as needed:

- **Multiple JDKs:** Create matrix jobs or separate stages running the same Ant target on JDK 17 and JDK 21 when compatibility testing is required.
- **Multiple OSes:** Run on Linux and Windows, adapting `sh`/`bat` while sharing the Ant target; helpful if the application handles paths, encodings, or line endings.
- **Quality checks:** Add `checkstyle` or `static-analysis` targets to `ci`'s dependencies after integrating the tools.
- **Artifact versioning:** Inject application versions into artifact names or metadata using managed properties rather than arbitrary current timestamps.
- **Conditional releases:** Execute release jobs only on designated tags/branches, using verified artifacts and minimal write permissions.
- **Failure notifications:** Use built-in Jenkins/GitHub Actions notifications once build failure detection and report collection are reliable.

Do not rewrite all Ant logic into Groovy/YAML just to run on CI. Jenkins or GitHub Actions only need to know **which target to invoke and how to handle outputs**; `build.xml` remains the home for compilation, testing, packaging, and project-owned build steps.

## 11. Practice Exercise

Follow these steps in order to observe both passing and failing outcomes:

1. Create the directory layout, `build.xml`, `App.java`, and `AppSmokeTest.java` from Section 2.
2. Install JDK 17+ and Ant locally. Run `ant -noinput -f build.xml ci`; observe `Smoke test passed` and `dist/ant-ci-demo.jar`.
3. Add `Jenkinsfile` if using Jenkins or `.github/workflows/ant-ci.yml` if using GitHub Actions. Update Jenkins tool/agent labels if needed for your environment.
4. Commit and push; open the job/run. Confirm the `Build and test` stage/step passes, then inspect the `ant-ci-demo.jar` artifact.
5. On a test branch, intentionally break the smoke test and push again. Confirm the pipeline fails at the Ant step without showing a false success.
6. Restore the test; update target `ci` to include any extra project quality checks, and re-verify the full flow.

**Practical takeaway:** the bridge between Ant and a CI platform can be as simple as `ant -noinput -f build.xml ci`. For reliable outcomes, target `ci` must define the complete build/test sequence and fail accurately; Jenkins or GitHub Actions must provision the proper environment, run strictly against checked-out sources, and store artifacts/reports at agreed paths.
