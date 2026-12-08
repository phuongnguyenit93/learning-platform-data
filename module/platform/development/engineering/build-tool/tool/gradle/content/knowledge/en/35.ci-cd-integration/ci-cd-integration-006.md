# Integrating Gradle into GitLab CI or Jenkins Following the Same Principles

## Lesson Objectives

A Gradle project can run on a developer's machine, GitLab CI, and Jenkins **without writing three different build processes**. The core requirement is treating **source code + Gradle Wrapper + JDK/toolchain + build configuration + dependency metadata** as the source of truth, while GitLab or Jenkins simply **orchestrates Gradle tasks**, provisions the environment, and manages reports, caches, artifacts, and access permissions.

The two pipelines use different DSLs:

- **GitLab CI** uses **.gitlab-ci.yml**, defining **jobs**, **stages**, **image**, **script**, **cache**, **artifacts**, and **rules**.
- **Jenkins Pipeline** uses **Jenkinsfile** in Declarative or Scripted syntax, with **agent**, **tools**, **stages**, **steps**, **post**, **junit**, **archiveArtifacts**, and Jenkins Credentials when needed.

Yet the principles are the same:

1. **One consistent Gradle version** via the **Gradle Wrapper**, independent of whatever Gradle happens to be installed on the runner/agent.
2. **One valid JDK, pinned/verified**; source/target/toolchain matching the Java code.
3. **The same Gradle tasks** for lint, compile, test, package, quality verification, and publish; CI never duplicates Gradle logic with manual shell scripts.
4. **Test steps must block package/release steps** when failed.
5. **Cache is for acceleration**, whereas **artifacts and reports are for evidence or delivering products**; never confuse the two mechanisms.
6. **JUnit XML test results** are published even when tests fail, while the pipeline itself still fails.
7. **Never place secrets in the repository, public Gradle User Home caches, or logs**.
8. **Build from an identified commit**, never relying on stale JARs or a developer's machine.
9. **Separate PR/MR verification from deployment**; release operations run only on authorized branches/tags/approvals.
10. **Verify with real builds**, never treating YAML/Groovy parsing success as sufficient.

After this lesson, you will be able to create a two-module Java 17 lab, run the exact Gradle tasks locally, set up a GitLab pipeline and a Jenkins Declarative Pipeline with equivalent semantics, analyze success/failure states, inspect test results, download distributions, and debug caching/permissions/toolchains.

Examples use **Gradle Groovy DSL**, with Kotlin DSL noted for dependency/test configuration. The lab requires **JDK 17+**, a **JDK 17-compatible Gradle Wrapper**, and access to fetch JUnit Jupiter dependencies from Maven Central or an internal repository mirror. CI examples run on **Linux/POSIX agents**; Windows uses `gradlew.bat` and Jenkins `bat` steps—never copy `sh`/`chmod` directly onto a Windows agent.

---

## 1. What Is Gradle Responsible For, and What Is CI Responsible For?

### 1.1. Responsibility Boundaries

| Task | Gradle Build | GitLab CI / Jenkins |
| --- | --- | --- |
| Declare Java modules | `settings.gradle(.kts)` | Check out the exact commit |
| Select Java compiler | Java toolchain/`options.release` | Provide/auto-provision the matching JDK |
| Declare dependencies | `dependencies` + `repositories` | Supply network/credentials to repositories |
| Compile Java | `compileJava` | Invoke the Gradle task |
| Unit/integration tests | `Test` tasks and test suites | Invoke tasks, publish JUnit XML |
| Create JAR/distribution | `jar`, `assemble`, `distZip` | Store/download/promote artifacts |
| Quality gate | Gradle `test`/`check`/verification rules | Block subsequent stages on non-zero exit code |
| Incremental/up-to-date/build cache | Task fingerprints, cache inputs/outputs | Provide persistent/local/remote cache storage |
| Version release | Gradle coordinates/release conventions | Approval, protected branches, publishing credentials |
| CI scheduling | Not in `build.gradle` | Jobs/stages/agents/rules/triggers |
| Secret management | Providers reading env/credentials safely | Vault/GitLab variables/Jenkins credentials |
| Historical reports | Generate XML/HTML/scans | Upload, display, and retain per policy |

**Do not put half the compilation recipe in `.gitlab-ci.yml` and the other half in `Jenkinsfile`**. If CI A runs `javac` manually while CI B runs `./gradlew test`, results from the two platforms are not comparable.

### 1.2. A Unified Entrypoint

In this lesson:

~~~bash
./gradlew --no-daemon --console=plain :core:test :app:test
./gradlew --no-daemon --console=plain :app:distZip
~~~

These two commands form the **Gradle contract interface**. Both GitLab and Jenkins invoke them. The only differences are how each platform:
- Prepares the JDK and workspace.
- Invokes the shell.
- Stores JUnit XML.
- Stores the distribution ZIP.
- Manages caching.
- Protects credentials/releases.

### 1.3. The Wrapper Is the Source of the Gradle Version

A standard repository includes:

~~~text
gradlew
gradlew.bat
gradle/wrapper/gradle-wrapper.jar
gradle/wrapper/gradle-wrapper.properties
~~~

`gradle-wrapper.properties` declares the distribution URL and can include `distributionSha256Sum`. **Gradle Wrapper** keeps local/CI on the same Gradle version without needing an arbitrary Gradle installed on the Jenkins agent or Docker image.

**Do not create `gradle-wrapper.jar` as a text file or download an arbitrary JAR**. Generate it via a valid Gradle `wrapper` task, commit all Wrapper files, and verify JAR integrity and distribution checksums per security policy.

### 1.4. JDK and Gradle Version Are Two Separate Contracts

**Gradle Wrapper version** determines the Gradle runtime. The **JDK running the Gradle daemon** can differ from the **JDK toolchain used to compile code**. Java 17 code should declare:

~~~groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

And when locking the Java API/bytecode target:

~~~groovy
tasks.withType(JavaCompile).configureEach {
    options.release = 17
}
~~~

CI must supply a matching toolchain or configure auto-provisioning from a trusted source. Never assume every Gradle version runs on every JDK; consult the Gradle Compatibility Matrix and pin the Wrapper.

### 1.5. Why Not Run the Agent's Preinstalled `gradle` Command?

~~~bash
gradle build
~~~

can pick up a Gradle version outside the repository. A developer runs Gradle 8.x, GitLab runs Gradle 9.x, and Jenkins runs yet another version. When upgrading plugins or Gradle APIs, this drift causes hard-to-reproduce failures.

Prefer:

~~~bash
./gradlew --version
./gradlew :core:test :app:test
~~~

On Windows, use `gradlew.bat`. Jenkins has a built-in Gradle tool under **Tools**, yet when a project already has a Wrapper, do not replace the Wrapper with a Jenkins Gradle installation.

---

## 2. Standard Verification Flow for Both Platforms

A clean CI contract:

~~~text
git push / merge request / pull request
                 |
                 v
        Checkout fixed commit
                 |
                 v
      Prepare JDK + Wrapper
                 |
                 v
  Test: :core:test :app:test
      |                    |
      +-- JUnit XML -------+----> CI test report
      |
      +-- FAILED ----------> pipeline FAILED, package blocked
      |
      +-- SUCCESS
                 |
                 v
        Package: :app:distZip
                 |
                 v
   distribution ZIP stored as artifact
                 |
                 v
       (optional protected release)
~~~

### 2.1. Test Stage

- Must execute tests via Gradle.
- Do not use `--continue` to ignore failed tests and let packaging succeed.
- Must preserve a non-zero exit code if any test or compilation fails.
- Should collect JUnit XML in **always** mode, because failed tests are when reports are most useful.
- JUnit reports in `build/test-results/test` differ from HTML reports in `build/reports/tests/test`.

### 2.2. Package Stage

- Starts only after the test stage succeeds.
- Runs a meaningful Gradle artifact task, such as `:app:distZip` from the Application plugin.
- Stores outputs via **GitLab artifacts** or **Jenkins `archiveArtifacts`**.
- Never assume a JAR in the previous stage's workspace remains present if jobs run on different machines/containers.

### 2.3. Release Stage

- Must not be triggered freely from any MR/PR.
- Uses protected branches/tags, manual approvals, or deployment permissions.
- Injects credentials only during the stage that needs them.
- Publishes artifacts with provenance/SHA, version, and checksums—never an unverified old build.

### 2.4. Same Goal, Different Syntax

| Meaning | GitLab | Jenkins Declarative |
| --- | --- | --- |
| Pipeline definition | `.gitlab-ci.yml` | `Jenkinsfile` |
| Runtime/container | `image` depending on runner executor | `agent`, container/node if configured |
| Work steps | `jobs`, `stages`, `script` | `stages`, `stage`, `steps`, `sh` |
| Block next stage on test failure | Default stage gating | Default stage gating |
| JUnit XML | `artifacts:reports:junit` | `junit` step |
| Artifact ZIP/JAR | `artifacts:paths` | `archiveArtifacts` |
| Cache downloads | `cache: key/paths` | Persistent agent home or Gradle remote cache |
| Secrets | Masked/protected CI/CD variables | Credentials/`withCredentials` |
| PR/MR selection | `rules`, `workflow` | Multibranch Pipeline/`when` |
| Retention | `expire_in` or instance policy | Build discarder/artifact retention policy |

---

## 3. Java 17 Lab: Shared Source Code for GitLab and Jenkins

We create two Gradle subprojects:
- **`:core`**: library containing an integer adder.
- **`:app`**: console application depending on `:core`, with its own unit test.

JUnit 5 tests prove each module behaves correctly. The Application plugin builds `distZip`, a ZIP bundling the required JARs and launch scripts, which is better than treating a thin `app.jar` as a standalone executable.

### 3.1. Directory Tree

~~~text
gradle-ci-lab/
├── .gitignore
├── .gitlab-ci.yml
├── Jenkinsfile
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/wrapper/
│   ├── gradle-wrapper.jar
│   └── gradle-wrapper.properties
├── core/
│   ├── build.gradle
│   ├── src/main/java/lab/core/Calculator.java
│   └── src/test/java/lab/core/CalculatorTest.java
└── app/
    ├── build.gradle
    ├── src/main/java/lab/app/Main.java
    └── src/test/java/lab/app/MainTest.java
~~~

**Only copy the configuration files and sources described below**; the Wrapper must be generated by Gradle or taken from a trusted source. Both CI files can coexist in the repository; GitLab reads `.gitlab-ci.yml` and Jenkins reads `Jenkinsfile`, with no functional conflict.

### 3.2. `settings.gradle`

~~~groovy
rootProject.name = 'gradle-ci-lab'
include 'core', 'app'
~~~

### 3.3. Root `build.gradle`

~~~groovy
plugins {
    id 'base'
}
~~~

The root orchestrates the multi-project build. Each module defines its own plugins, dependencies, toolchain, and test task.

### 3.4. `core/build.gradle`

~~~groovy
plugins {
    id 'java-library'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 17
    options.encoding = 'UTF-8'
}

dependencies {
    testImplementation platform('org.junit:junit-bom:5.11.4')
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.named('test', Test) {
    useJUnitPlatform()
    reports {
        junitXml.required = true
        html.required = true
    }
}
~~~

**JUnit BOM** aligns versions across JUnit artifacts. **`junit-platform-launcher`** is placed in `testRuntimeOnly` per modern Gradle recommendations. Maven Central downloads the framework; production projects can substitute an internal proxy/mirror.

### 3.5. `core/src/main/java/lab/core/Calculator.java`

~~~java
package lab.core;

public final class Calculator {
    private Calculator() {
    }

    public static int add(int left, int right) {
        return Math.addExact(left, right);
    }
}
~~~

**`Math.addExact`** throws `ArithmeticException` on integer overflow; the lab uses small values with no overflow.

### 3.6. `core/src/test/java/lab/core/CalculatorTest.java`

~~~java
package lab.core;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

public final class CalculatorTest {

    @Test
    void addsTwoNumbers() {
        assertEquals(5, Calculator.add(2, 3));
    }

    @Test
    void rejectsOverflow() {
        assertThrows(
                ArithmeticException.class,
                () -> Calculator.add(
                        Integer.MAX_VALUE, 1
                )
        );
    }
}
~~~

Both tests have concrete assertions. One tests the happy path, and the other tests a boundary/negative path.

### 3.7. `app/build.gradle`

~~~groovy
plugins {
    id 'application'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 17
    options.encoding = 'UTF-8'
}

dependencies {
    implementation project(':core')

    testImplementation platform('org.junit:junit-bom:5.11.4')
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

application {
    mainClass = 'lab.app.Main'
}

tasks.named('test', Test) {
    useJUnitPlatform()
    reports {
        junitXml.required = true
        html.required = true
    }
}
~~~

**`implementation project(':core')`** lets Gradle resolve the project dependency graph properly. Never manually reference `../core/build/libs/core.jar`, because CI jobs/agents may have clean workspaces and Java library consumers need transitive metadata/task provenance.

### 3.8. `app/src/main/java/lab/app/Main.java`

~~~java
package lab.app;

import lab.core.Calculator;

public final class Main {
    private Main() {
    }

    public static String message() {
        return "CI_OK: " + Calculator.add(2, 3);
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
~~~

### 3.9. `app/src/test/java/lab/app/MainTest.java`

~~~java
package lab.app;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

public final class MainTest {

    @Test
    void createsExpectedMessage() {
        assertEquals("CI_OK: 5", Main.message());
    }
}
~~~

Three JUnit tests total across the two modules: two in `:core` and one in `:app`. When run successfully, GitLab/Jenkins can aggregate **test counts, statuses, and durations** from XML. Never hard-code test durations; duration is an actual measurement.

### 3.10. `.gitignore`

~~~gitignore
.gradle/
**/build/
out/
.idea/
*.iml
~~~

**Do not ignore `gradle/wrapper/`**: that holds Wrapper configuration code that must be committed. `.gradle/` is used by CI as a Gradle User Home cache in some environments, yet must never be committed to the repository.

### 3.11. Running on a Developer Machine Before CI

Linux/macOS:

~~~bash
chmod +x ./gradlew
./gradlew --version
./gradlew --no-daemon --console=plain :core:test :app:test
./gradlew --no-daemon --console=plain :app:distZip
./gradlew :app:run
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat --version
.\gradlew.bat --no-daemon --console=plain :core:test :app:test
.\gradlew.bat --no-daemon --console=plain :app:distZip
.\gradlew.bat :app:run
~~~

Exact stdout line **printed by the Java program**:

~~~text
CI_OK: 5
~~~

Gradle also prints task logs, dependency downloads on the first run, and `BUILD SUCCESSFUL`; do not treat the block above as the entire console transcript.

### 3.12. Where Test Results Are Stored

By default, you typically find:

~~~text
core/build/test-results/test/TEST-lab.core.CalculatorTest.xml
app/build/test-results/test/TEST-lab.app.MainTest.xml

core/build/reports/tests/test/index.html
app/build/reports/tests/test/index.html
~~~

**XML** is data for the GitLab/Jenkins test UI. **HTML** is useful for human readers, but does not replace XML. Filenames and paths follow conventions; if the build changes `reports.junitXml.outputLocation`, CI globs must be updated.

### 3.13. Distribution ZIP

~~~text
app/build/distributions/app.zip
~~~

The actual filename may include the project name/version depending on configuration and Gradle version, so pipelines use the glob `app/build/distributions/*.zip`. An application distribution typically contains:
- Start scripts for Unix/Windows.
- The `app` JAR.
- The `core` JAR and runtime dependencies.
- Files required to run the application.

**`app/build/libs/app.jar`** is a thin JAR by default and does not necessarily contain `:core` classes or an executable manifest. If you want an artifact that can be unpacked and executed, **`distZip`** is the appropriate choice for the Application plugin.

### 3.14. Standalone Java 17 Execution with `javac`/`java`

To check the code independently of any CI system, you can compile only the production sources with JDK 17.

Linux/macOS:

~~~bash
mkdir -p out/core out/app

javac --release 17 -encoding UTF-8 \
    -d out/core \
    core/src/main/java/lab/core/Calculator.java

javac --release 17 -encoding UTF-8 \
    -cp out/core \
    -d out/app \
    app/src/main/java/lab/app/Main.java

java -cp out/app:out/core lab.app.Main
~~~

PowerShell:

~~~powershell
New-Item -ItemType Directory -Force out\core,out\app | Out-Null

javac --release 17 -encoding UTF-8 -d out\core core\src\main\java\lab\core\Calculator.java

javac --release 17 -encoding UTF-8 -cp out\core -d out\app app\src\main\java\lab\app\Main.java

java -cp "out\app;out\core" lab.app.Main
~~~

Exact stdout:

~~~text
CI_OK: 5
~~~

This command **does not run JUnit tests**, so it does not replace `./gradlew :core:test :app:test`. It only checks the Java source and why `:app` needs `:core` on the classpath.

---

## 4. GitLab CI: Complete Pipeline for the Lab

GitLab Runner with the **Docker executor** or an executor supporting container images can use `eclipse-temurin:17-jdk`. If using the **Shell executor**, the `image` directive does not supply the JDK; the JDK and Gradle Wrapper prerequisites must be installed on the host.

### 4.1. `.gitlab-ci.yml` File

~~~yaml
image: eclipse-temurin:17-jdk

stages:
  - test
  - package

variables:
  GRADLE_USER_HOME: "$CI_PROJECT_DIR/.gradle"

before_script:
  - chmod +x ./gradlew
  - ./gradlew --version

cache:
  key:
    files:
      - gradle/wrapper/gradle-wrapper.properties
  paths:
    - .gradle/wrapper/

unit_tests:
  stage: test
  script:
    - ./gradlew --no-daemon --console=plain :core:test :app:test
  artifacts:
    when: always
    reports:
      junit:
        - "core/build/test-results/test/TEST-*.xml"
        - "app/build/test-results/test/TEST-*.xml"
    paths:
      - core/build/reports/tests/test/
      - app/build/reports/tests/test/
    expire_in: 1 week

package_application:
  stage: package
  script:
    - ./gradlew --no-daemon --console=plain :app:distZip
  artifacts:
    paths:
      - app/build/distributions/*.zip
    expire_in: 1 week
~~~

**This is the complete GitLab pipeline for the lab**, provided the runner has a POSIX shell, the JDK 17 image can be pulled, the Wrapper is valid, and test dependencies resolve. No special GitLab plugin is needed on the Gradle side.

### 4.2. Explaining `image`

**`image: eclipse-temurin:17-jdk`** provides a Linux environment with JDK 17 for Docker/Kubernetes runners. This image **does not need Gradle preinstalled**: `./gradlew` automatically fetches the version declared by the Wrapper.

In production, pin the **image digest** instead of a tag to improve reproducibility and reduce the risk of tag mutation. A tag is just a name that can move to an updated image.

### 4.3. Explaining `stages` and Jobs

~~~yaml
stages:
  - test
  - package
~~~

`unit_tests` must pass for `package_application` to start by default. If `javac` or JUnit tests fail and Gradle returns a non-zero exit code, GitLab marks the job failed and does not run the package job in the next stage.

**Never add `allow_failure: true`** to the test job in a mandatory quality pipeline; it can stop failures from blocking as intended.

### 4.4. Why `clean` Is Not Needed at the Start of Every Job

On GitLab Runner containers, the workspace is usually provisioned with job isolation. `gradlew clean` is not mandatory for correctness if Gradle inputs/outputs are properly declared. Wiping everything on every run can also defeat incremental benefits and waste time.

To measure reproducibility from a clean workspace, create a separate periodic job running a `clean` build rather than applying `--rerun-tasks`/`clean` unconditionally to every PR without measurement.

### 4.5. `GRADLE_USER_HOME` Inside the Project Directory

GitLab cache paths must reside in an area the runner can cache, usually under `$CI_PROJECT_DIR`. Therefore:

~~~yaml
variables:
  GRADLE_USER_HOME: "$CI_PROJECT_DIR/.gradle"
~~~

Thus `.gradle/wrapper/` holds Gradle distribution downloads/wrapper state reusable across jobs when the runner cache has an entry. This is the **Gradle User Home for the job**, distinct from the **project-local `.gradle/`** when Gradle User Home sits in its default location.

### 4.6. Why Cache Only the Wrapper by Default?

~~~yaml
cache:
  key:
    files:
      - gradle/wrapper/gradle-wrapper.properties
  paths:
    - .gradle/wrapper/
~~~

This is a clean starting choice suited for GitLab SaaS/shared runners:
- Cache size is smaller than compressing all of `.gradle/caches`.
- The cache key changes when the Wrapper distribution changes.
- Avoids uploading/downloading a potentially huge dependency cache to/from runner storage.
- Avoids unintentionally pulling credentials/logs/init scripts into the cache.

**It does not cache JUnit dependencies**: dependencies from Maven Central may be re-downloaded in another job. For dedicated runners or expensive networks, evaluate full Gradle User Home caching or a remote build cache with a clear policy.

### 4.7. GitLab Test Report

~~~yaml
artifacts:
  when: always
  reports:
    junit:
      - "core/build/test-results/test/TEST-*.xml"
      - "app/build/test-results/test/TEST-*.xml"
~~~

**`when: always`** ensures report artifacts upload even if the test job failed, provided the XML files were generated. If compilation failed before the `Test` task ran, no XML may exist; read the build log instead of treating "no report" as 0 tests passed.

GitLab displays JUnit test results on pipeline/merge request pages. XML reports are passed via `artifacts:reports:junit`, never by pointing to HTML and calling it JUnit.

### 4.8. GitLab HTML Report

~~~yaml
paths:
  - core/build/reports/tests/test/
  - app/build/reports/tests/test/
~~~

HTML files are retained in artifacts per `expire_in` so developers can download them or view them in the GitLab UI. They **do not replace** XML test report ingestion.

### 4.9. Distribution Artifact

~~~yaml
package_application:
  stage: package
  script:
    - ./gradlew --no-daemon --console=plain :app:distZip
  artifacts:
    paths:
      - app/build/distributions/*.zip
~~~

CI retains the ZIP produced by the package job. Once the pipeline passes, users can download the artifact saved by GitLab instead of running another build just to obtain the ZIP.

**Note:** this is the artifact of the **package job**. Because the test job and package job may run in two different containers, the package job compiles the required outputs from the same commit; it does not rely on a JAR on the test job's local filesystem.

### 4.10. Do Not Treat Cache as an Artifact Transfer Mechanism

GitLab cache is for **acceleration**, and is not guaranteed to exist or stay intact across all runner configurations. If stage B must receive **the exact artifact bytes from stage A**, use `artifacts` and `needs`/`dependencies` properly—never `cache`.

The lab pipeline does not require stage B to receive a file from stage A; both run Gradle on the same source commit, and the test stage acts purely as a quality gate. This design is intentional.

---

## 5. Complete Jenkins Declarative Pipeline for the Same Lab

Jenkins requires:
- **Pipeline: Declarative** and corresponding Pipeline steps.
- A **Linux agent** with git, shell, workspace creation rights, and JDK 17 configured.
- A Jenkins JDK tool named **`jdk17`** registered by an administrator under **Manage Jenkins → Tools**.
- A `Jenkinsfile` configured in a Multibranch Pipeline or Pipeline from SCM.
- `JUnit` and `archiveArtifacts` steps/plugins available in the Jenkins instance.

### 5.1. `Jenkinsfile`

~~~groovy
pipeline {
    agent any

    tools {
        jdk 'jdk17'
    }

    options {
        timestamps()
        disableConcurrentBuilds()
    }

    stages {
        stage('Checkout') {
            steps {
                checkout scm
            }
        }

        stage('Environment') {
            steps {
                sh 'chmod +x ./gradlew'
                sh './gradlew --version'
            }
        }

        stage('Test') {
            steps {
                sh './gradlew --no-daemon --console=plain :core:test :app:test'
            }
        }

        stage('Package') {
            steps {
                sh './gradlew --no-daemon --console=plain :app:distZip'
            }
        }
    }

    post {
        always {
            junit(
                testResults: '**/build/test-results/test/TEST-*.xml',
                allowEmptyResults: true
            )
            archiveArtifacts(
                artifacts: '**/build/reports/tests/test/**',
                allowEmptyArchive: true
            )
        }

        success {
            archiveArtifacts(
                artifacts: 'app/build/distributions/*.zip',
                allowEmptyArchive: false,
                fingerprint: true
            )
        }
    }
}
~~~

**This is a complete Jenkins Declarative Pipeline** for a Linux agent with appropriate Jenkins Tools/JUnit steps. In environments where Jenkins already checks out the repo before stages, `checkout scm` may check out a second time; that optimization can be addressed later with `skipDefaultCheckout(true)`.

### 5.2. Why Does Jenkins Use `tools` JDK?

~~~groovy
tools {
    jdk 'jdk17'
}
~~~

Jenkins places the configured JDK tool onto the agent's `PATH`/`JAVA_HOME` during the Pipeline. `jdk17` is a tool name that must exist in the Jenkins instance, not an alias created automatically by Gradle.

If the agent uses a Docker image containing JDK 17, you can omit the `tools` directive and use an appropriate agent/container config instead. What matters is that the **actual JDK runtime matches the Gradle Wrapper**.

### 5.3. Jenkins `sh` and Windows `bat`

~~~groovy
sh './gradlew :app:distZip'
~~~

only runs on agents with a POSIX shell. If the Jenkins agent runs Windows:

~~~groovy
bat 'gradlew.bat :app:distZip'
~~~

and you must replace all `sh`/`chmod` steps and supply the proper JDK 17 `PATH`/`JAVA_HOME`. Do not expect the same `Jenkinsfile` with `sh` to auto-select by OS.

### 5.4. Jenkins Stages and Default Fail-Fast

The `Test` stage invokes:

~~~groovy
sh './gradlew --no-daemon --console=plain :core:test :app:test'
~~~

If Gradle exits with a non-zero code, the `sh` step fails and Declarative Pipeline skips the `Package` stage as expected. This corresponds to GitLab's `test → package` stages.

**Never use `catchError(... buildResult: 'SUCCESS')`**, `returnStatus` ignoring the exit code, or shell `|| true` to make test failures look like successes.

### 5.5. Jenkins JUnit Report

~~~groovy
post {
    always {
        junit(
            testResults: '**/build/test-results/test/TEST-*.xml',
            allowEmptyResults: true
        )
    }
}
~~~

`post.always` runs even if the `Test` stage fails, allowing Jenkins to read generated XML files and display test trends/failures. `allowEmptyResults: true` prevents adding a secondary error if the build fails at compilation before XML files appear.

**Important:** `allowEmptyResults` applies only to the report-publishing step; **it does not verify the project ran enough tests**. If policy requires XML reports to exist, add a guard verifying expected reports inside the successful `Test` stage or set `allowEmptyResults=false` once pre-test error noise is avoided; never treat zero results as a valid pass.

### 5.6. Jenkins Archiving HTML and ZIP

~~~groovy
archiveArtifacts(
    artifacts: '**/build/reports/tests/test/**',
    allowEmptyArchive: true
)
~~~

and:

~~~groovy
archiveArtifacts(
    artifacts: 'app/build/distributions/*.zip',
    allowEmptyArchive: false,
    fingerprint: true
)
~~~

Jenkins stores files under the build record. `fingerprint` helps Jenkins track artifact usage/provenance in supporting workflows. It does not replace checksum/signature verification when publishing to public repositories.

### 5.7. `post.success` Restricts the ZIP

In the example, the ZIP is archived only in the `success` block. If tests/packaging fail, the pipeline does not publish a ZIP as a successful release output. If the team needs an artifact for debugging when packaging fails, it can be archived under `always`, provided it is clearly marked as not for deployment.

### 5.8. Why `disableConcurrentBuilds`?

~~~groovy
options {
    disableConcurrentBuilds()
}
~~~

This reduces the chance of **two runs of the same Jenkins job** overwriting a shared workspace/cache unexpectedly. However, other jobs can still share Gradle User Home on an agent; separate user permissions and cache isolation are still required.

### 5.9. Using `agent docker` When Jenkins Has the Right Plugin

Alternative top-level `agent` example (do not copy alongside `agent any`):

~~~groovy
agent {
    docker {
        image 'eclipse-temurin:17-jdk'
    }
}
~~~

Depending on the Jenkins Docker Pipeline plugin/agent executor, this requires a Docker daemon and permission to pull images. If the container image already includes Java 17, you can omit `tools jdk 'jdk17'` and rely solely on the Wrapper. This is an **alternative fragment**, not a mandatory lab setup.

### 5.10. `checkout scm` and Multibranch Pipeline

`checkout scm` uses the SCM context defined by the Jenkins job. With Multibranch Pipeline, Jenkins can automatically check out the right branch/PR revision per job settings. To avoid checking out twice, add:

~~~groovy
options {
    skipDefaultCheckout(true)
    timestamps()
}
~~~

and keep `stage('Checkout')`. If the Jenkins job lacks an SCM context, configure SCM/repository/credentials in the Jenkins job; never hard-code URLs/tokens in the `Jenkinsfile`.

---

## 6. Comparing Both Pipelines Step by Step

| Action | GitLab CI | Jenkins |
| --- | --- | --- |
| Select JDK | `image eclipse-temurin:17-jdk` | `tools jdk 'jdk17'` or Docker agent |
| Checkout | GitLab Runner prepares repository automatically | `checkout scm` |
| Prepare Wrapper | `chmod +x ./gradlew` | `sh 'chmod +x ./gradlew'` |
| Verify version | `./gradlew --version` | `sh './gradlew --version'` |
| Test core | `:core:test` | `:core:test` |
| Test app | `:app:test` | `:app:test` |
| Build distribution | `:app:distZip` | `:app:distZip` |
| Test XML | `artifacts:reports:junit` | `post.always` `junit` |
| HTML test reports | `artifacts:paths` | `archiveArtifacts` |
| Distribution ZIP | `package` `artifacts:paths` | `post.success` `archiveArtifacts` |
| Stage gating | `test` before `package` | `Test` before `Package` |
| Basic caching | Wrapper-only cache | Persistent agent cache or remote cache |
| Secrets | CI/CD variables | Jenkins credentials |

### 6.1. "Same Principles" Does Not Mean "Identical Keywords"

Do not try to write YAML `cache:` in `Jenkinsfile` or `post { junit }` in GitLab. They are different orchestration languages. Only keep **Gradle tasks, inputs, dependencies, reports, exit code semantics, and release policies** equivalent.

### 6.2. Checklist to Verify Equivalence

After running both pipelines on the **same commit**:
1. Same Wrapper version.
2. Same Java bytecode target/toolchain.
3. Same `:core:test` and `:app:test`.
4. Same expected JUnit test counts/IDs (3 tests in the lab) when no different test filters apply.
5. Same `:app:distZip` and semantically identical distribution contents.
6. Both pipelines fail when an assertion is intentionally broken.
7. No secret leaks or quality gate bypasses.
8. Any artifact hash differences caused by archive timestamps/toolchains/OS must be analyzed rather than concluding a build is valid or broken from a single hash alone.

### 6.3. Jenkins and GitLab May Have Different JVM Cache States

Even with the same commit and tasks, a long-lived Jenkins agent may show `UP-TO-DATE` or a warm daemon, while an ephemeral GitLab container compiles from scratch or hits `FROM-CACHE`. **Functional results must be equivalent; durations and task outcomes do not need to match.**

---

## 7. Cache, Artifacts, and Reports: Do Not Mix Them Up

### 7.1. Three Artifacts with Distinct Purposes

| Object | Purpose | Suitable as Release Evidence? |
| --- | --- | --- |
| **Cache** | Speed up downloads or task output reuse | No; cache can miss/evict and is not a release artifact |
| **Artifact** | Retain or transfer outputs of a job/build | Yes, if produced from a trusted commit/job and verified |
| **Report** | Describe test/coverage/quality results | Yes, for evaluating quality gates within proper scope |

### 7.2. GitLab Cache Does Not Guarantee the Next Job Receives the File

GitLab Runner cache may live locally on the runner or in object storage depending on configuration. On shared runners, jobs are not guaranteed to land on the same machine; cache entries may be absent or evicted.

Therefore:

~~~yaml
cache:
  paths:
    - app/build/distributions/
~~~

is not the standard way to transfer a release ZIP from a build job to a deploy job. **Artifacts** are the proper interface for mandatory inter-job data.

### 7.3. A Persistent Jenkins Workspace Is Not an Artifact Contract

Jenkins can run stages within the same workspace, making files in `build/distributions` appear to persist. Yet if a stage moves to another agent/container, uses `cleanWs`, or the worker node is terminated, that file disappears. When outputs must cross nodes/jobs, use Jenkins `stash`/`unstash`, `archiveArtifacts`/`copyArtifacts`, an artifact repository, or release storage per policy.

### 7.4. Gradle Dependency Cache Differs from Gradle Build Cache

**Gradle dependency cache** retains downloaded external modules (Maven/Ivy descriptors, JARs). **Gradle build cache** retains outputs of cacheable tasks keyed by input snapshots, potentially yielding `FROM-CACHE`.

**GitLab cache** is a runner mechanism storing folders like `.gradle/wrapper/`. It can hold dependency caches or local build caches if configured, yet YAML caching alone does not make Gradle tasks cacheable.

### 7.5. Cache Privacy/Security

**Gradle User Home** may contain:
- Gradle wrapper distributions.
- Dependency artifacts/metadata.
- Init scripts.
- Gradle properties, potentially containing credentials.
- Daemon logs.
- Local task output cache.
- Trust/certificate configuration.

Never archive the entire `GRADLE_USER_HOME` as a publicly downloadable CI artifact. Never share a writable Gradle User Home across untrusted jobs/branches with different access levels.

### 7.6. When Is Caching Full `.gradle` Useful?

With dedicated GitLab runners and cache storage close to the worker, you might consider:

~~~yaml
cache:
  key: "$CI_COMMIT_REF_SLUG"
  paths:
    - .gradle/caches/
    - .gradle/wrapper/
~~~

**This is an alternative fragment**; do not apply it simultaneously with the wrapper-only cache in section 4 without evaluating cost and security. A full cache can grow very large; runtime/hashing/archiving overhead may exceed download time.

Never let protected branches and untrusted MRs write to the same cache keys without sufficient isolation. For workloads across many runners, **Gradle Remote Build Cache** is usually more effective at sharing task outputs.

---

## 8. Test Result Publishing and Failure Semantics

### 8.1. Outcome of a Passing Test Run

Local:

~~~bash
./gradlew --no-daemon :core:test :app:test
~~~

Gradle `Test` tasks generate XML:
- One XML file per Java test class (paths depend on output config).
- Counts matching the 3 tests in the lab.
- Success status if all three pass.
- Machine-dependent durations.

GitLab/Jenkins read this XML to display **test history**. They do not parse Java source code directly to infer there are 3 tests.

### 8.2. Experiment: Intentionally Causing a Test Failure

In `CalculatorTest.java`, only on a test branch, change:

~~~java
assertEquals(5, Calculator.add(2, 3));
~~~

to:

~~~java
assertEquals(6, Calculator.add(2, 3));
~~~

Then run:

~~~bash
./gradlew :core:test :app:test
~~~

Expect `:core:test` to fail with expected=6 / actual=5. If Gradle halts immediately on the failed task, `:app:test` might not run, yet XML has been generated for the tests that ran. On GitLab, `package_application` does not run due to stage gating; on Jenkins, the `Package` stage does not run because `sh` returned non-zero.

**Revert the assertion before merging**; never push broken code to the main branch to test CI unless using a dedicated sandbox environment.

### 8.3. Reports Must Still Be Collected on Test Failure

GitLab:

~~~yaml
artifacts:
  when: always
  reports:
    junit: "**/build/test-results/test/TEST-*.xml"
~~~

Jenkins:

~~~groovy
post {
    always {
        junit(
            testResults: '**/build/test-results/test/TEST-*.xml',
            allowEmptyResults: true
        )
    }
}
~~~

Both attempt to ingest XML after a failure. **Never force `ignoreFailures=true` on the Gradle test task** just to publish reports: the `Test` task already generates reports when tests fail, and CI must keep the build failed.

### 8.4. Missing XML Differs from Passing Tests

If Java compilation fails before tests, or the CI glob is wrong, the JUnit report may be empty. Distinguish:
- Test runner never ran.
- No tests discovered.
- No test files exist.
- XML report `outputLocation` was changed.
- Artifact upload could not find files.
- Tests ran in a different suite named `integrationTest`.

A **quality gate** should verify expected test counts and disallow missing test suites when required. Never treat missing XML as 0 failures and report green.

### 8.5. Unit and Integration Suites

If a project has an `integrationTest` suite, `:app:test` does not automatically run it. Add the right tasks:

~~~bash
./gradlew :core:test :app:test :app:integrationTest
~~~

and expand the CI glob:

~~~text
**/build/test-results/integrationTest/TEST-*.xml
~~~

This is a **fragment for projects that actually define `integrationTest`**, not a runnable command in the current two-module lab.

### 8.6. When to Use `check`?

In a Java project, `check` typically depends on `test`. An organization may use:

~~~bash
./gradlew :core:check :app:check
~~~

instead of test selectors when checks include lints, static analysis, tests, and coverage verification. To compare GitLab/Jenkins **under the same principles**, select the **exact same check tasks** on both.

If the root applies `base`, running `./gradlew check` can trigger matching tasks across the multi-project build; however, fully qualified `:core:check :app:check` is clearer about scope, especially in large monorepos.

### 8.7. Test Duration Does Not Equal Coverage

JUnit XML reports tests run/pass/fail/duration, **not JaCoCo line/branch coverage**. For a coverage gate, add the JaCoCo plugin and a dedicated verification task in Gradle, then invoke that task on both platforms and retain the appropriate XML/HTML coverage reports.

---

## 9. Jenkins Agents, GitLab Runners, and Build Environments

### 9.1. GitLab Container

When using `eclipse-temurin:17-jdk`, Maven dependencies and the Gradle distribution may need downloading during the job. Docker executor runners usually create a fresh container per job; caches are restored by GitLab Runner if available, not leftover files from a developer machine.

### 9.2. GitLab Shell Executor

Shell executors run directly on the host. The `image` directive is not treated as a Docker runtime container. JDK 17 must be installed or provided via the runner environment, and `GRADLE_USER_HOME` must be secure/isolated.

### 9.3. Long-Lived Jenkins Agents

A Jenkins agent may persist `~/.gradle` across builds, increasing reuse while also increasing:
- The risk of stale state hiding bugs.
- Disk space consumption.
- The risk of build logic/credentials from other jobs touching a shared user home.
- Gradle Daemon/JDK compatibility mismatches.

Therefore, enforce host policies, workspace isolation, Gradle User Home permissions, and periodic testing from clean checkouts.

### 9.4. Ephemeral Jenkins Kubernetes/Docker Agents

When an agent is fresh on every run, behavior resembles ephemeral GitLab runners. Do not assume `~/.gradle` persists; use volumes/cache services/remote build cache when effective and controlled. Likewise, do not rely on old workspace files.

### 9.5. Is `--no-daemon` the Only Option?

`--no-daemon` in the examples prevents reusing a long-lived daemon across invocations; if client JVM args are incompatible, Gradle can still launch a **single-use daemon**. On ephemeral runners, this reduces daemon residue. On long-lived Jenkins agents, a warm daemon can be faster; benchmark your actual workflow and apply consistent policies when comparing timings.

**Do not treat `--no-daemon` as a security sandbox**. It does not stop plugins/tasks from reading the filesystem or accessing the network with the agent's permissions.

### 9.6. `--parallel` and `--max-workers`

Gradle can execute tasks in parallel when the build is configured appropriately. In CI:
- Choose `--max-workers` based on actual CPU/RAM.
- Measure before enabling `--parallel` for every job.
- Do not run multiple Gradle processes competing for the same RAM/CPU without monitoring.
- Pin CI resource requests/limits for valid timing comparisons.

Example:

~~~bash
./gradlew :core:test :app:test --parallel --max-workers=2
~~~

This is a **performance experiment**, not always optimal. On a small two-module lab, overhead can outweigh benefits.

---

## 10. Reproducible Builds and Dependency Governance

### 10.1. Pin the Gradle Wrapper

Commit the complete Wrapper. Configure the distribution SHA-256 in `gradle-wrapper.properties` and verify the Gradle Wrapper JAR as recommended in Gradle docs. Never run arbitrary wrapper scripts from untrusted MRs with high-privilege credentials.

### 10.2. JDK 17 Is Not Enough If Dependencies Float

If using a dynamic dependency:

~~~groovy
implementation 'org.example:library:1.+'
~~~

or `latest.release`, the same commit can resolve a new binary the next day. For reproducibility:
- Use fixed versions or an appropriate platform/BOM.
- Use dependency locking/verification when needed.
- Use an internal repository proxy and manage the supply chain.
- Record plugin versions, dependency versions, and checksums.

The lab pins JUnit BOM version `5.11.4`; JUnit Jupiter/Platform artifacts inherit versions from the BOM.

### 10.3. GitLab and Jenkins May Resolve Dependencies Differently

If one side has different repository credentials, artifact repository mirrors, or network policies, resolution can diverge. Build scripts must declare repositories and versions clearly; CI only supplies the environment/credentials securely.

### 10.4. `--offline` and `--refresh-dependencies` Are Not CI Defaults

`--offline` only uses cached artifacts and can fail on clean runners. `--refresh-dependencies` forces revalidating dependencies, costing network/time; do not enable it by default on every build without reason.

### 10.5. Never Copy Local JARs from `build/libs` as Dependencies

Use `implementation project(':core')` internally. If `:app` instead declares:

~~~groovy
implementation files('../core/build/libs/core.jar')
~~~

a clean CI job without that JAR will fail compilation; even if an old JAR exists, task dependencies and transitive metadata are not guaranteed. Project dependencies are the proper contract for multi-project builds.

### 10.6. Builds Can Run Across Multiple Operating Systems

JVM Java code is usually portable, whereas scripts and output packaging can differ between Unix and Windows:
- Different classpath separators.
- No `chmod` on Windows.
- Different path case sensitivity.
- File permissions/archive timestamps can differ.
- Native dependencies, shell tasks, and locale affect reproducibility.

When a pipeline requires binary reproducibility, pin the container/OS toolchain and inspect checksums/archive normalization, rather than assuming all ZIP bytes match between two machines.

---

## 11. Designing Pipelines for Merge/Pull Requests and Main Branches

### 11.1. Verification Runs for Untrusted Changes

PR/MR pipelines typically run:
- Compile/test/quality checks.
- Without publishing credentials.
- Without production deployments.
- Without write access to privileged shared remote caches if code is untrusted.
- Without triggering destructive release operations.

### 11.2. Sample GitLab Rules

A separate release job (fragment, not runnable standalone in the lab):

~~~yaml
release_application:
  stage: deploy
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
    - when: never
  script:
    - ./gradlew --no-daemon publish
~~~

**You must add `deploy` to `stages`**, configure publishing tasks/repositories, protected variables, permissions, and approvals. This block cannot simply be pasted into the lab pipeline and run immediately, because the lab lacks `publish`. It only illustrates branch gating and manual approval.

### 11.3. Jenkins `when` for Branches

Declarative Pipeline fragment:

~~~groovy
stage('Release') {
    when {
        branch 'main'
    }
    steps {
        input message: 'Approve release?'
        sh './gradlew --no-daemon publish'
    }
}
~~~

**When using Multibranch Pipeline**, the `branch` directive follows corresponding semantics. To make it runnable, define the publishing task, credential bindings, access controls, and stage order; `main` may not be the default branch in every repository.

### 11.4. Do Not Rely Solely on Script `if` Conditions

Branch rules are one layer, yet do not replace server-side protected branches/tags, Jenkins job permissions, GitLab protected variables, protected environments, and repository credential permissions. CI code can be edited in a PR; secrets must never be passed to untrusted fork code just because YAML/Jenkinsfile promises not to print them.

### 11.5. Test Branch Pipelines Differ from Release Pipelines

A two-track design:
- MR/PR: **test + preview package artifact**, no publish.
- Protected branch/tag: **test + package + signing/publish/deploy** with approval and provenance.

Both still run the same Gradle tasks wherever possible; release differs in permissions and output promotion.

---

## 12. Secure Credentials for Gradle in CI

### 12.1. Never Hard-Code Tokens

Wrong:

~~~groovy
publishing {
    repositories {
        maven {
            credentials {
                password = 'real-token-here'
            }
        }
    }
}
~~~

Never commit credentials in `build.gradle`, `.gitlab-ci.yml`, `Jenkinsfile`, or repository `gradle.properties`. Never enable debug logs containing `Authorization` headers, and never `echo` tokens.

### 12.2. Gradle Reads the Environment via the Provider API

Fragment in a project using `maven-publish`:

~~~groovy
def repoUser = providers.environmentVariable('REPO_USER')
def repoPassword = providers.environmentVariable('REPO_PASSWORD')

publishing {
    repositories {
        maven {
            url = uri('https://repo.example.invalid/releases')
            credentials {
                username = repoUser.getOrElse('')
                password = repoPassword.getOrElse('')
            }
        }
    }
}
~~~

**This is a fragment showing how to read credentials**, not a real publish endpoint: the URL is an unreachable placeholder for the lab. In production, supply a real repository URL and keep tokens out of logs. Some Gradle plugin/configuration APIs accept `Provider` directly; check configuration for your exact version to avoid resolving secrets eagerly.

### 12.3. GitLab Variables

Create `REPO_USER` and `REPO_PASSWORD` under GitLab **Settings → CI/CD → Variables**, enabling masked/protected/hidden per instance capabilities and team policy. Expose them only to protected branches/tags during deployment.

Do not place token values in YAML; the job process receives environment variables supplied by GitLab when `rules`/permissions permit.

### 12.4. Jenkins `withCredentials`

Fragment in a release stage with a publishing task:

~~~groovy
withCredentials([
    usernamePassword(
        credentialsId: 'maven-release',
        usernameVariable: 'REPO_USER',
        passwordVariable: 'REPO_PASSWORD'
    )
]) {
    sh './gradlew --no-daemon publish'
}
~~~

Jenkins injects credentials only within the authorized block; Jenkins credential ID `maven-release` must exist. Never print env dumps, never enable shell tracing `set -x`, and never assume masking stops every form of secret exfiltration.

### 12.5. Secret Exposure in Gradle User Home

Gradle User Home can hold `gradle.properties`, init scripts, and logs. Never share the full user home across untrusted jobs or archive it as a publicly downloadable artifact. Enforce private filesystem permissions and restrict remote cache writes.

### 12.6. If Signing Keys Are Needed

Never store signing key text in Git. Use a CI-supplied secret file/variable in the release stage, clean up after use, and verify artifact signatures. Separate production keys from preview builds.

---

## 13. Gradle Improvements Should Stay in Build Scripts

### 13.1. Create a Unified Quality Gate Task

In a real application, you might use:

~~~bash
./gradlew :core:check :app:check
~~~

instead of the pair of test tasks when checks include lints, static analysis, tests, and coverage verification. Both GitLab and Jenkins then update the command together.

### 13.2. Never Write Shell `grep` to Count Errors Instead of Gradle

Design flaw:

~~~bash
./gradlew test | grep FAILED
~~~

A shell pipeline may return `grep`'s exit code instead of Gradle's, accidentally swallowing compile/test failures depending on the shell. Run Gradle directly so CI receives the true exit code, then use JUnit XML/reporting APIs to inspect test results.

If log capture is needed, use proper shell `pipefail` and preserve exit codes rather than parsing `"BUILD SUCCESSFUL"` text yourself.

### 13.3. Do Not Run `--continue` to Release When Tests Fail

`--continue` tells Gradle to execute additional independent tasks after a failure, useful for collecting multiple errors in a single CI verification run, yet **the build must still fail**. Never set `ignoreFailures=true` or GitLab `allow_failure: true` on mandatory quality gates.

### 13.4. Place Quality Checks Before Publishing

Publishing tasks have the side effect of writing to a repository and cannot be treated as ordinary cacheable tasks. Only invoke `publish` on trusted, gated branches/tags after tests/quality checks pass. If **the exact tested artifact** must be published, design the pipeline to build once and pass the verified artifact through an artifact repository or CI artifacts with checksums/provenance.

### 13.5. Task Names Can Vary by Plugin

The core Java plugin has `test`, `check`, and `jar`. The Application plugin has `run`, `distZip`, and `distTar`. Android, Kotlin Multiplatform, and custom Test Suites have different task names. Always verify:

~~~bash
./gradlew tasks --all
./gradlew :app:tasks --all
~~~

Do not assume `:app:distZip` exists in a project that applies only `java-library` without the Application/Distribution plugin.

---

## 14. Optimizing Pipeline Performance Without Sacrificing Reliability

### 14.1. Measure a Baseline First

Record:
- Total GitLab/Jenkins job wall time.
- Gradle startup/configuration/task execution.
- Wrapper download time.
- Dependency cache hits/downloads.
- Build cache hits (`FROM-CACHE`).
- Counts of `UP-TO-DATE` tasks and tests.
- Runner CPU/RAM.
- Artifact upload/download time.

**Do not equate GitLab job duration with Gradle task execution time**: job duration also includes image pull, checkout, cache restore, script overhead, and artifact upload.

### 14.2. Cache the Wrapper First

On GitLab shared runners, a wrapper-only cache is easy to measure and avoids re-downloading the distribution. If too small to matter, you can omit it; never force caching everything.

### 14.3. Gradle Remote Build Cache

When multiple ephemeral runners or Jenkins agents compile the same inputs, a **Gradle Remote Build Cache** can share cacheable task outputs. Prerequisites:
- Build logic models inputs/outputs accurately.
- Toolchain/Gradle versions are sufficiently consistent.
- Outputs are deterministic/relocatable.
- Cache service enforces TLS/access controls.
- Push access is restricted to trusted CI.
- No secrets are stored in cached outputs.

### 14.4. Configuration Cache

You can test:

~~~bash
./gradlew :core:test :app:test --configuration-cache
~~~

However, not every build script/plugin is immediately compatible. On ephemeral CI, configuration cache hits may be rare if state is not persisted, yet enabling it to verify compatibility is still valuable. Never mix metrics from before/after changing multiple flags at once.

### 14.5. Jenkins Daemon Reuse

Long-lived Jenkins agents can use the Gradle Daemon to reduce startup overhead, provided agents isolate trust domains and manage memory. Ephemeral GitLab containers commonly use `--no-daemon`. The two platforms can differ in timings while maintaining identical compile/test semantics.

### 14.6. Do Not Cache `build/` Indiscriminately

`build/` contains Gradle outputs, yet caching/uploading all of `build/` across jobs is not always safe—it can:
- Pull in stale outputs without provenance.
- Break Gradle task history assumptions.
- Risk races/overlaps.
- Waste network/archiving time.
- Cause confusion over which output should be released.

When a stage needs a specific product, use **artifacts**; when speeding up tasks, use **Gradle build cache** designed for task outputs.

### 14.7. Test Parallelism

Gradle `Test` tasks expose `maxParallelForks` and `forkEvery`; in real builds, some tests are not safe to run in parallel. Start from correctness, scale concurrency while measuring CPU/RAM, and never change concurrency between two CI vendors and blame Gradle for the difference.

---

## 15. Troubleshooting GitLab CI by Symptom

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `./gradlew: Permission denied` | Missing executable bit | `chmod +x gradlew` or commit proper executable bit |
| `gradlew: not found` | Wrong working directory/missing Wrapper | Check checkout and files |
| `Unable to find image` | Runner lacks Docker executor or image tag/network error | Check runner executor/image registry |
| `Java version not supported` | JDK incompatible with Gradle Wrapper | Pin JDK/toolchain, check Gradle compatibility |
| `No matching toolchains found` | Image lacks JDK 17 required by toolchain config | Supply right JDK or provisioning |
| `Could not resolve junit...` | Maven Central unreachable, DNS/proxy/SSL | Configure repository mirror/credentials/network |
| Empty JUnit tab | Wrong XML path glob, tests didn't run | Inspect `build/test-results/test`, CI artifacts |
| Tests failed yet package still ran | `allow_failure: true` or stages/rules not gating | Remove `allow_failure`, check stage graph |
| Cache never hits across jobs | Runner cache backend/key mismatch or eviction | Inspect cache settings and policy; treat cache as optional |
| `cache.zip` too large | Unselectively caching all of `.gradle/caches` | Wrapper-only or remote cache |
| Reports missing when job fails | `artifacts.when` is not `always` | Set `when: always` on the JUnit/report job |
| Missing ZIP artifact | `distZip` didn't run or wrong path glob | Check `:app:distZip` outputs and artifact paths |
| Runner shell ignores `image` | Shell executor does not run container images | Install JDK on host or switch to Docker executor |
| No permissions for protected variables | Job not on a protected ref | Check `rules`, protected variables/branches |
| Changes affect one module yet build is slow | CI always runs `clean`, cache miss, or broad compile scope | Measure profile, review task inputs/CI strategy |
| Artifacts expired | Short `expire_in` or retention policy | Adjust retention appropriately; store releases separately |
| MR from fork leaks token | Secrets exposed to untrusted pipeline | Restrict variables/runners/trust boundary |
| Job uses different Gradle version than dev | Running `gradle` CLI instead of Wrapper | Switch to `./gradlew` and pin wrapper |

### 15.1. Debug Commands Inside a GitLab Job

~~~bash
pwd
java -version
./gradlew --version
./gradlew :core:tasks --all
./gradlew :app:tasks --all
./gradlew --no-daemon --info :core:test :app:test
~~~

Avoid running `env` or `printenv` across everything when a job holds credentials. To debug dependencies, you can run `dependencies --configuration testRuntimeClasspath` in an environment that does not expose internal repository secrets.

---

## 16. Troubleshooting Jenkins by Symptom

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `No such DSL method junit` | Jenkins JUnit plugin/step not installed | Install/enable corresponding plugin |
| `No such DSL method archiveArtifacts` | Missing Pipeline Basic Steps/Core plugin | Check Jenkins plugins |
| `No tool named jdk17` | JDK `tools` entry not configured | Manage Jenkins → Tools, create JDK with exact name |
| `sh: command not found` | Windows agent or lacks POSIX shell | Use `bat` or switch to a Linux agent |
| `checkout scm` fails | Invalid SCM context/credentials/repo URL | Fix Pipeline from SCM/Multibranch config |
| Pipeline always `SUCCESS` despite Gradle test failure | `returnStatus` ignored, `catchError`, or shell piping | Let `sh` fail via exit code |
| JUnit report empty | Tests didn't run, wrong glob, XML at different path | Inspect files under `build/test-results` |
| Artifact archiving failed | ZIP missing because `Package` stage failed | Check `:app:distZip` and `post.success` |
| Workspace overwritten concurrently | Concurrent builds/shared agent workspace | `disableConcurrentBuilds`/isolated workspaces |
| Gradle User Home permission denied | Wrong file owner/agent permissions | Fix permissions, private agent cache |
| Java version mismatch | Jenkins tool JDK differs from toolchain/Wrapper | Check `java -version`, `./gradlew --version` |
| Failed to connect to daemon | Daemon state/JVM memory/network permissions | `--stop` in isolated env, inspect daemon logs |
| Test report shows 0 tests yet green | `allowEmptyResults=true` or test task skipped | Add test count guard, invoke real tasks |
| Pipeline checks out twice | Default checkout + explicit checkout | `skipDefaultCheckout(true)` or drop explicit checkout |
| Job uses Jenkins Gradle installation | Pipeline invokes `gradle` instead of `./gradlew` | Switch to Wrapper |
| Publishing allowed from PR | Missing branch gating/credentials policy | Protected stages/credentials/approval |
| Agent cache fills disk | `~/.gradle` persists long-term without cleanup | Cache cleanup policy/disk monitoring |
| Artifacts lost between agents | Missing `stash`/`unstash`/`archive` | Use explicit artifact handoff |
| Branches share writable cache | Missing workspace/cred isolation | Separate Gradle homes/permissions/remote cache policy |

### 16.1. Validating `Jenkinsfile` Before Merging

- Use Jenkins Declarative Pipeline linter/Replay/test branch per policy.
- Confirm all Jenkins plugins/steps are installed.
- Confirm agent type, JDK tool ID, and SCM context.
- Run the actual pipeline; parsing `Jenkinsfile` cleanly does not prove Gradle tasks can run.
- Inspect the JUnit UI and artifact archive after both success and failure.

---

## 17. Advanced Cases: Monorepos, Modules, and Splitting Jobs

### 17.1. Monorepo with Multiple Modules

In a Gradle multi-project build:

~~~bash
./gradlew :api:test :service:test :web:test
~~~

is an explicit choice. As modules grow, you can use root `check` or convention/plugin-defined aggregate verification tasks. Never guess project names solely from the filesystem; every module must be `include`d in `settings`.

### 17.2. Splitting Test Jobs by Module

GitLab can run module unit tests in parallel jobs:

~~~yaml
test_core:
  stage: test
  script:
    - ./gradlew :core:test
  artifacts:
    when: always
    reports:
      junit: "core/build/test-results/test/TEST-*.xml"

test_app:
  stage: test
  script:
    - ./gradlew :app:test
  artifacts:
    when: always
    reports:
      junit: "app/build/test-results/test/TEST-*.xml"
~~~

**Alternative fragment**; do not paste into the lab pipeline if keeping a single `unit_tests` job. When split, both jobs must pass before the package stage; this can speed up builds given sufficient runner capacity, at the cost of extra Gradle startups/cache duplication.

### 17.3. Jenkins Parallel Test Stages

Declarative Pipeline provides the `parallel` directive. Example:

~~~groovy
stage('Test Parallel') {
    parallel {
        stage('Core') {
            steps {
                sh './gradlew :core:test'
            }
        }

        stage('App') {
            steps {
                sh './gradlew :app:test'
            }
        }
    }
}
~~~

**Alternative fragment**; pay attention to Jenkins agent/workspace isolation. Two Gradle invocations **must not carelessly write to the same project `build/` directories or Gradle User Home**. It is safer for each branch to use its own agent/workspace or keep a single Gradle invocation with internal task parallelism.

### 17.4. Mandatory Artifact Handoff

If a build job produces a verified ZIP and the deploy job must use **that exact ZIP**, GitLab uses `artifacts` + `needs`; Jenkins uses `stash`/`unstash` within the same Pipeline or an artifact repository. Never let the deploy job rebuild from source if exact provenance of the tested binary is required.

### 17.5. Checksums and Provenance

Pipelines should bind artifacts to commit SHA, Gradle/JDK versions, build ID, and checksums. A filename like `app.zip` does not prove which commit produced it.

You can use OS tools `sha256sum` or `Get-FileHash` once the build artifact exists; keep a hash manifest in artifact storage/release metadata.

### 17.6. Dynamic Versions Produce Different Artifacts on the Same Commit

If dependencies use dynamic/changing versions, two jobs on the same source commit running at different times may resolve different artifacts. Dependency locking/verification, fixed versions, and artifact promotion support reproducibility.

---

## 18. Integrating Gradle Quality: From `test` to `check` and Coverage

### 18.1. A Single CI Contract Task

Once a project applies Quality plugins, it can expose a **CI entrypoint** in Gradle:

~~~groovy
tasks.register('ciVerify') {
    group = 'verification'
    dependsOn(
        ':core:check',
        ':app:check'
    )
}
~~~

This is a fragment in **root `build.gradle`** when `:core` and `:app` apply Java plugins and define `check` tasks; it illustrates keeping CI verification logic inside Gradle rather than duplicating task lists across two CI DSLs.

Both GitLab and Jenkins can then run:

~~~bash
./gradlew --no-daemon ciVerify
~~~

### 18.2. If JaCoCo Is Needed

Java module:

~~~groovy
plugins {
    id 'java'
    id 'jacoco'
}
~~~

then configure `jacocoTestReport`/`jacocoTestCoverageVerification` per coverage policy. `jacocoTestCoverageVerification` is not automatically invoked by `check` in all configurations; if you want a gate, wire `check.dependsOn` appropriately.

GitLab can ingest coverage XML/HTML and Jenkins can archive reports; JUnit XML alone does not measure line/branch coverage.

### 18.3. Static Analysis

Checkstyle/SpotBugs/PMD have their own tasks and reports. The pipeline simply invokes the common Gradle task/`check` lifecycle, without duplicating analysis parsing in YAML/`Jenkinsfile`.

### 18.4. Integration Tests

If `integrationTest` needs Docker/databases, CI must provision services/containers; the Gradle build needs a clear test suite and dependency graph. GitLab `services` and Jenkins Docker agent/Testcontainers infrastructure differ in orchestration, yet **the Gradle test task and expected behavior** must keep the same contract.

### 18.5. When `check` Does Not Exist

A root project applying only `base` may not have a test task of its own. Create a proper CI entrypoint or invoke fully qualified tasks; never be fooled by a task named `check` succeeding without running any tests. Logs must confirm the right `Test` tasks executed or were legitimately `UP-TO-DATE`/`FROM-CACHE` per policy.

---

## 19. Systematic CI Pipeline Debugging

### 19.1. Classifying Failures

1. **Executor failure**: container image fails to pull, Jenkins agent offline.
2. **Checkout failure**: SCM token, branch/commit, submodules.
3. **Environment failure**: JDK/Gradle Wrapper/certificates.
4. **Dependency resolution failure**: Maven registry, proxy, TLS, credentials.
5. **Build configuration failure**: plugin resolution, Groovy/Kotlin DSL syntax, project path.
6. **Compilation failure**: Java/Kotlin source or toolchain mismatch.
7. **Test failure**: JUnit assertion/application behavior.
8. **Reporting failure**: wrong XML/HTML/artifact path glob.
9. **Packaging failure**: `distZip`/`jar`/distribution task.
10. **Publishing failure**: credentials, authorization, repository endpoints/approvals.

Fix the right layer; never disable tests because of a cache miss, or add a global Gradle installation because of a wrong artifact path.

### 19.2. Low-Impact Triage Commands

~~~bash
java -version
./gradlew --version
./gradlew projects
./gradlew :app:tasks --all
./gradlew --no-daemon :core:test :app:test --stacktrace
~~~

`--stacktrace` helps reveal Gradle errors; `--info` increases detailed logging; `--debug` can print sensitive information, so use it only under control. Never dump all environment variables.

### 19.3. Checking JUnit XML Paths

Linux/POSIX command:

~~~bash
find core/build/test-results app/build/test-results \
    -type f -name 'TEST-*.xml'
~~~

If none exist, verify `Test` tasks ran and `reports.junitXml.required` is enabled. Never leave old XMLs undeleted and treat leftover XML files in a long-lived workspace as proof of a new test run.

### 19.4. Checking the Distribution

~~~bash
find app/build/distributions -maxdepth 1 \
    -type f -name '*.zip'
~~~

If missing, run `./gradlew :app:distZip` directly in the same CI environment and read the error. Never broaden the CI glob to match every ZIP in the repository at the risk of picking up the wrong product.

### 19.5. Checking the Commit

GitLab typically provides `CI_COMMIT_SHA`; Jenkins Multibranch checkouts provide `GIT_COMMIT` depending on plugin/SCM. Printing the commit ID contains no secrets and confirms checkout sits at the intended SHA. If a build runs on a tag/special merge commit, record the exact identity before publishing.

---

## 20. Hands-On Exercises and Answers

### Exercise 1 — Why Use `./gradlew` Instead of `gradle`?

**Answer:** The Wrapper pins the Gradle distribution per repository; it does not depend on whatever version is installed on the runner/Jenkins agent, reducing version drift.

### Exercise 2 — GitLab Uses Java 17 Image While Jenkins Uses JDK 21

**Answer:** CI environments are inconsistent. Even though a Java 17 toolchain can compile the same bytecode, the Gradle daemon/runtime and plugins may still behave differently. Pin/verify the JDK per policy before comparing results/timings.

### Exercise 3 — Tests Fail Yet GitLab Packaging Still Runs

**Answer:** Check the stage graph, `allow_failure`/`needs`/`rules`, and script exit codes. Quality gates must block packaging.

### Exercise 4 — What Happens When Jenkins `sh` Returns Non-Zero?

**Answer:** By default, the step fails and Declarative Pipeline halts subsequent stages normally; `post.always` can still collect JUnit reports.

### Exercise 5 — How Does JUnit XML Differ from an HTML Report?

**Answer:** XML provides machine-readable test results for CI integration; HTML is for human readers. Use `artifacts:reports:junit` on GitLab and the `junit` step on Jenkins.

### Exercise 6 — Should JUnit Reports Upload When Tests Fail?

**Answer:** Yes, using `artifacts.when: always` or `post.always`, without setting `ignoreFailures`/`allow_failure` to turn the build status green.

### Exercise 7 — Does GitLab Cache Replace Artifacts?

**Answer:** No. Caching is an unguaranteed optimization; artifacts are the mechanism for retaining/passing job outputs.

### Exercise 8 — Should a Later Jenkins Stage Use Stale `build/` Files from Another Machine?

**Answer:** Unsafe. Use `stash`/`unstash`/archive/artifact repository, or run Gradle tasks from source on the exact commit in the new stage.

### Exercise 9 — What Is `GRADLE_USER_HOME` Used For?

**Answer:** Gradle distributions, dependency cache, init scripts, logs, local build cache, and properties. GitLab can place it inside `CI_PROJECT_DIR` for valid cache paths; secrets must be protected.

### Exercise 10 — Should All of `.gradle` Be Cached by Default?

**Answer:** No. Consider size, cache I/O, runner backend, and secret risk; a wrapper-only cache is a clean baseline on shared runners.

### Exercise 11 — Is a `FROM-CACHE` Task a GitLab Cache Hit?

**Answer:** Not necessarily. `FROM-CACHE` is a Gradle task output cache status; GitLab cache only stores and restores directories.

### Exercise 12 — Does Thin `app.jar` Bundle `core.jar`?

**Answer:** No. Use the Application plugin `distZip` or an appropriate packaging configuration to distribute dependencies; never treat a thin JAR as a standalone artifact.

### Exercise 13 — A Module Has `project(':core')`; Must CI Build `core.jar` Manually First?

**Answer:** Not manually. Gradle understands project dependencies and selects the appropriate producer artifacts/classes. Do not add manual JAR-building commands to CI.

### Exercise 14 — Why Might the Lab Test Run Slowly the First Time?

**Answer:** The Wrapper distribution and JUnit dependencies must be downloaded, JDK/daemon/JIT are cold, and Gradle configuration cache is empty; that is separate from compile/test correctness.

### Exercise 15 — Does a GitLab Shell Executor Runner Use `image`?

**Answer:** The `image` directive does not spin up a container in Shell executor; JDK 17 must be on the host or you must switch to an appropriate runner executor.

### Exercise 16 — Jenkins `tools jdk 'jdk17'` Fails?

**Answer:** The Jenkins administrator has not configured a JDK tool named `jdk17`; create the tool or switch to container/agent provisioning.

### Exercise 17 — Windows Jenkins Agent Running `sh`?

**Answer:** Invalid. Use `bat` and `gradlew.bat` without `chmod`; you can build a cross-platform `Jenkinsfile` with separate OS branching if needed.

### Exercise 18 — What Does `Main.java` Print?

**Answer:** `CI_OK: 5` on exactly one line from Java `main` using `Calculator.add(2,3)`. Gradle logs appear in addition.

### Exercise 19 — Total Number of Tests in the Lab?

**Answer:** Three JUnit tests (two in core, one in app) when all source files exist and the test platform resolves/runs. Actual durations depend on the environment.

### Exercise 20 — No XML Found Yet Pipeline Is Green

**Answer:** Check test tasks, path globs, test discovery, and `allowEmptyResults`. Add a guard requiring reports/test counts per policy; never treat missing XML as passing.

### Exercise 21 — Can an MR from a Fork Run Release?

**Answer:** It must not. Releases require branch/tag protection, credential restrictions, and approvals outside script conditions.

### Exercise 22 — Is `withCredentials` Completely Foolproof?

**Answer:** No. It scopes env secrets to the block and enables Jenkins masking, yet malicious code can actively exfiltrate them; grant only on trusted jobs/agents.

### Exercise 23 — Same Commit Yet Different ZIP Hashes?

**Answer:** Check JDK/OS/Gradle/plugin versions, archive timestamps/file order/permissions/dependency resolution, and build script reproducibility before jumping to conclusions. Equivalent semantics do not guarantee byte-for-byte identity.

### Exercise 24 — Use Cache Instead of a Remote Artifact Repository for Releases?

**Answer:** No. Releases require artifact provenance, immutability, versioning/signatures/retention, and access policies; caches can be evicted and are not a release mechanism.

### Exercise 25 — When to Use `:core:check :app:check` Instead of `test`?

**Answer:** When Gradle has wired lint, unit tests, static analysis, and coverage gates into the `check` lifecycle. Both CIs must invoke the same tasks.

### Exercise 26 — Why Is `chmod` Not Needed on Windows?

**Answer:** `gradlew.bat` is a batch script; Unix executable permissions on `gradlew` do not apply in the same way on Windows.

### Exercise 27 — What Does Jenkins `checkout scm` Need?

**Answer:** Properly configured Jenkins job SCM context and credentials; it is not magic that finds a repository out of an empty workspace.

### Exercise 28 — How to Verify Pipeline Equivalence?

**Answer:** Same commit/Wrapper/JDK/toolchain, same Gradle task selectors, JUnit results/test counts, distribution artifacts, and failure gating; differences in runner speed/cache state do not necessarily mean different semantics.

### Exercise 29 — Is Enabling `--offline` by Default in Every CI Good?

**Answer:** No. Clean runners missing cached artifacts will fail; offline mode fits when the dependency closure is already prepared and policy requires it.

### Exercise 30 — Do GitLab's `package` and `test` Jobs Share One Workspace?

**Answer:** Do not assume so. Runners may check out the same commit onto different containers; `package` builds from source, and mandatory file transfers require `artifacts`/`needs`.

### Exercise 31 — Should a CI Pipeline Use `grep` to Detect `BUILD SUCCESSFUL`?

**Answer:** No. Rely on the process exit code of Gradle tasks and machine-readable reports rather than parsing console text with `grep`, which easily masks pipeline errors.

### Exercise 32 — Does CI Require Running `--no-daemon`?

**Answer:** Not mandatory. Ephemeral runners suit it, while long-lived Jenkins agents can benefit from daemon reuse. Measure performance and manage resources per environment.

### Exercise 33 — Is Build Cache a Guarantee of Correctness?

**Answer:** No. If a task models hidden inputs poorly, the cache can reuse stale/wrong artifacts; tests, Gradle input/output contracts, and trust controls remain essential.

### Exercise 34 — Does Jenkins `archiveArtifacts` Replace Publishing a Maven Module?

**Answer:** No. Archiving stores files under the Jenkins build record; publishing to a Maven repository requires coordinates, metadata, credentials, and Gradle `maven-publish` tasks.

### Exercise 35 — CI Verification Is Green; Can We Automatically Deploy?

**Answer:** You still need artifact provenance, approvals, protected credentials/branches, and target environment checks; never treat passing tests as full release authorization.

---

## 21. Pre-Merge Pipeline Deployment Checklist

- [ ] Repository has the full Gradle Wrapper with verified checksum?
- [ ] Gradle Wrapper version is pinned and compatible with the JDK runtime?
- [ ] Java toolchains/`options.release` are declared in Gradle?
- [ ] GitLab and Jenkins invoke the same Gradle task selectors?
- [ ] System `gradle` is never run instead of `./gradlew`?
- [ ] Lab/local build passed compile/test/package before CI?
- [ ] Gradle project dependencies use `project(':...')`, never hard-coded JAR paths?
- [ ] Test stage runs all critical modules/suites?
- [ ] Tests contain both positive and negative/edge-case assertions?
- [ ] Test failures keep CI exit code non-zero?
- [ ] Package/deploy stages do not run when tests fail?
- [ ] GitLab `artifacts:reports:junit` uses the exact XML path?
- [ ] GitLab `artifacts.when: always` is set for test reports?
- [ ] Jenkins `post.always` has the `junit` step with the right glob?
- [ ] Jenkins does not accidentally ignore non-zero `sh` returns?
- [ ] `allowEmptyResults` is not used as a passing quality policy when tests are missing?
- [ ] HTML reports are for human viewing, XML for the CI test UI?
- [ ] Distribution ZIP/JAR artifacts are picked from exact task outputs?
- [ ] Which job and commit produced each artifact is clearly recorded?
- [ ] Caching is never used in place of mandatory artifacts?
- [ ] `GRADLE_USER_HOME` has appropriate permissions/isolation?
- [ ] Cache keys have invalidation policies when Wrapper/dependencies change?
- [ ] Secrets, init scripts, or full Gradle User Home are never archived?
- [ ] GitLab runner executor supports `image` or JDK is installed on the host?
- [ ] Jenkins agent Linux/Windows matches `sh`/`bat` and the JDK tool?
- [ ] SCM checks out the exact branch/commit SHA?
- [ ] Plugin/JUnit dependencies use trusted repositories/mirrors?
- [ ] No-op/incremental/clean performance is measured separately?
- [ ] CI does not enable `--refresh-dependencies` or `clean` without reason?
- [ ] PR/MR code has no release permissions and cannot access production secrets?
- [ ] Protected branches/tags/environments and approvals are configured server-side?
- [ ] Publishing credentials use protected variables/Jenkins Credentials?
- [ ] Retention policies exist for reports/artifacts and disk cleanup?
- [ ] Mechanisms exist to track/read Gradle task outcomes: `UP-TO-DATE`/`FROM-CACHE`/`EXECUTED`?
- [ ] Quality gates and artifact promotion were tested with intentional failure cases?
- [ ] When CI runs multiple agents/jobs, workspaces/caches are not overwritten concurrently?
- [ ] Repository contains no tokens, absolute developer paths, or assumed environments?
- [ ] A process exists for updating Wrapper/JDK/plugins with pipeline regression tests?

## 22. Official Documentation and References

- [Gradle — Gradle on GitLab CI](https://docs.gradle.org/current/userguide/gitlab-ci.html): minimal `.gitlab-ci.yml`, Wrapper, JUnit artifacts, cache strategies, protected release pipelines.
- [Gradle — Gradle on Jenkins](https://docs.gradle.org/current/userguide/jenkins.html): `Jenkinsfile` examples, JUnit reports, archiving/caching, credentials.
- [Gradle — Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): `wrapper` task, scripts, Wrapper JAR validation, distribution checksums.
- [Gradle — Continuous Integration](https://docs.gradle.org/current/userguide/continuous_integration.html): Gradle and CI recommendations.
- [Gradle — The Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html): project dependencies, `api`/`implementation`.
- [Gradle — The Application Plugin](https://docs.gradle.org/current/userguide/application_plugin.html): `run`, `distZip`, distribution archives.
- [Gradle — Java Testing](https://docs.gradle.org/current/userguide/java_testing.html): JUnit Platform, `Test` task, XML/HTML reports.
- [Gradle — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html): cacheable task outputs, `FROM-CACHE`.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): configuration reuse, compatibility.
- [Gradle — Build Environment](https://docs.gradle.org/current/userguide/build_environment.html): `GRADLE_USER_HOME`, daemon and JVM options.
- [Gradle — Securing the Build Tool](https://docs.gradle.org/current/userguide/securing_build_tool.html): protected Gradle User Home, credentials/secrets.
- [Gradle — Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html): JDK/Gradle versions.
- [GitLab — Caching in CI/CD](https://docs.gitlab.com/ci/caching/): cache keys, scope, cache vs artifacts.
- [GitLab — Job Artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/): artifact paths, retention, dependency passing.
- [GitLab — Unit Test Reports](https://docs.gitlab.com/ci/testing/unit_test_reports/): `artifacts:reports:junit`, MR/Pipeline UI.
- [GitLab — CI/CD YAML Reference](https://docs.gitlab.com/ci/yaml/): `image`, `stages`, `jobs`, `rules`, `artifacts`, `cache`.
- [Jenkins — Pipeline Syntax](https://www.jenkins.io/doc/book/pipeline/syntax/): Declarative `agent`/`tools`/`stages`/`steps`/`post`/`when`.
- [Jenkins — Using a Jenkinsfile](https://www.jenkins.io/doc/book/pipeline/jenkinsfile/): SCM checkout, credentials, testing, pipelines as code.
- [Jenkins — Pipeline Steps for JUnit](https://www.jenkins.io/doc/pipeline/steps/junit/): `junit` step and test reporting.
- [Jenkins — Pipeline Basic Steps](https://www.jenkins.io/doc/pipeline/steps/workflow-basic-steps/): `archiveArtifacts`, `stash`/`unstash`.
- [Jenkins — Credentials Binding Plugin](https://www.jenkins.io/doc/pipeline/steps/credentials-binding/): `withCredentials` and secrets best practices.

**Conclusion:** **GitLab CI and Jenkins are two ways of orchestrating the same Gradle build, not two different build systems.** Standardize the Gradle Wrapper, JDK/toolchain, and Gradle tasks; use GitLab jobs/stages or Jenkins stages/steps to enforce the exact same contract; publish JUnit XML and artifacts using each platform's own mechanisms; use caching solely for optimization; ensure test failures remain pipeline failures; and restrict secrets and deployment along trust boundaries. Once a build succeeds from a clean checkout using the same Gradle tasks on both GitLab and Jenkins, you have a CI/CD foundation you can safely operate, measure, and scale.