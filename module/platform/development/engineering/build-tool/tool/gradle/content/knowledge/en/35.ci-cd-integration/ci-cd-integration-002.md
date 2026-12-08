# Designing Verification, Testing, Packaging, and Release Steps with Gradle in CI/CD

## 1. Expected Outcome of a Pipeline

A Gradle pipeline for Java must transform **an identified commit** into **a verified artifact**, and only publish it when quality and access control conditions are met. Four core stages must not be conflated:

1. **Verification:** the project configures/compiles properly, and Java style/static analysis/dependency policies pass requirements.
2. **Testing:** unit tests and integration/contract tests are selected and executed in the proper environment; reports are retained.
3. **Packaging:** generates a JAR, application distribution ZIP/TAR, or another artifact type, verifying contents and checksums.
4. **Publishing/Release:** publishes the exact artifact and metadata to a Maven repository or distribution server after approval.

~~~text
Git commit / pull request
       |
       v
checkout + Gradle Wrapper + JDK 17 + credentials policy
       |
       v
compile / static checks / dependency verification
       |
       v
unit tests :core:test :app:test
       |
       v
integration test :app:integrationTest
       |
       v
quality gate :core:check :app:check
       |
       v
package :core:jar :app:distZip
       |
       v
artifact inspection, hashes, Maven metadata
       |
       v
protected tag + approval + release secrets
       |
       v
publish :core:publishMavenJavaPublicationToReleaseRepository
       |
       v
verify published bytes/coordinates and record provenance
~~~

**Do not treat `./gradlew build` as the entire CD pipeline**: the Java/Base plugin defines the `build` lifecycle, which usually depends on `assemble` and `check`; `maven-publish` creates separate publication tasks. Any server deployment, release promotion, environment checks, release revocation, or health checks must be modeled via CI/CD or additional plugins/tasks.

This lesson provides a **Gradle Kotlin DSL + Java 17** lab featuring a Java library `:core`, a Java Application `:app`, JUnit unit tests, a JVM integration test suite, Maven publication staging, run/distribution commands, and a GitHub Actions workflow. Complete standalone example code blocks are provided; extensions that use a real repository are explicitly marked as optional.

## 2. Identifying Gradle Lifecycle Tasks Correctly

| Gradle Task | Scope and Function | What It Does NOT Automatically Guarantee |
| --- | --- | --- |
| `compileJava` | Compiles Java sources and required dependencies. | Does not run JUnit assertions. |
| `test` | Runs unit tests in the default test source set. | Does not automatically include other integration suites. |
| `check` | Verification lifecycle: usually includes `test` and declared verification tasks. | Does not include unapplied check plugins or unwired suites. |
| `jar` | Packages a JAR from the project's Java classes/resources. | Does not automatically become an executable/fat JAR with all runtime libraries. |
| `assemble` | Assembles all registered artifacts of the project. | Does not necessarily run tests. |
| `build` | Lifecycle usually requiring `assemble` and `check`. | Does not automatically publish artifacts. |
| `run` | Application plugin runs the main class from the runtime classpath. | Does not test the packaged distribution. |
| `installDist` | Application plugin creates an installation directory with scripts/libs. | Does not install onto a production server. |
| `distZip`/`distTar` | Application plugin creates a full distribution. | Does not automatically upload a release. |
| `publishToMavenLocal` | Publishes the publication to the local Maven repository. | Does not publish to a remote server. |
| `publish` | Aggregates Maven Publish tasks for all configured publishing repositories. | Does not know about CI approval/credentials policies. |
| `publish<Name>PublicationTo<Repo>Repository` | Publishes the exact publication→repository pair. | Does not inherently run every integration/security gate. |

From the root of a multi-project build, `./gradlew build` is a **task selector** that runs matching `build` tasks across root/subprojects; `./gradlew :build` selects the **root-only** task and runs its prerequisites. If you only want the app:

~~~bash
./gradlew :app:build
~~~

This command can pull in compile/artifact tasks of `:core` when the app has a project dependency on it, but it **does not automatically run `:core:test`** just because of `implementation(project(":core"))`. Release CI should select both `:core:check` and `:app:check`.

## 3. Defining Gates Before Writing YAML

| Stage | Task / Check | PASS Condition | Artifact / Evidence |
| --- | --- | --- | --- |
| Setup | Wrapper validation, JDK/toolchain, commit checkout | Valid versions and paths. | Git SHA, Gradle/JDK versions. |
| Fast checks | `compileJava`, static style if plugin present | Compiler/linter passes. | Compile logs/reports. |
| Unit tests | `:core:test :app:test` | JUnit assertions pass, none unintentionally skipped. | JUnit XML/HTML. |
| Integration tests | `:app:integrationTest` | Cross-module or service contract passes. | Separate reports/logs. |
| Quality gate | `:core:check :app:check` | Every task wired into `check` passes. | Job status, verification reports. |
| Package | `:core:jar :app:distZip` | JAR/ZIP actually exist and contents are valid. | JAR/ZIP, SHA-256. |
| Staging | Maven publication to file repo/isolated server | Valid GAV, POM/metadata/artifacts. | Staged Maven tree. |
| Release | Protected tag + approval + credentials + publish | Remote repository receives exact artifact/version. | URL, GAV, signing/provenance. |
| Post-publish | External consumer resolves artifact, verifies checksum | Actual bytes + contract are correct. | Downloaded hash/smoke results. |

Plugins such as Checkstyle, SpotBugs, JaCoCo, SCA, CycloneDX/SBOM, or signing **do not appear automatically** just because Gradle is installed. If the pipeline requires them, you must apply the plugin, pin its version, configure rules/thresholds, and wire tasks into gates. Meanwhile, `--dry-run` only prints the planned task graph and **does not** confirm passing checks.

Optimize gate order based on cost: fast checks should fail early, slow tests need isolated resources, and publishing must run with dedicated permissions. Do not use retries to mask consistently failing tests.

## 4. Full Lab: Java Library and Java Application

### 4.1. Structure

~~~text
pipeline-lab/
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
├── core/
│   ├── build.gradle.kts
│   └── src/
│       ├── main/java/demo/core/Messages.java
│       └── test/java/demo/core/MessagesTest.java
├── app/
│   ├── build.gradle.kts
│   └── src/
│       ├── main/java/demo/app/Main.java
│       ├── test/java/demo/app/MainTest.java
│       └── integrationTest/java/demo/app/AppIntegrationTest.java
└── .github/workflows/ci.yml
~~~

Requirements: a working Gradle Wrapper, a Gradle version compatible with the JVM Test Suite plugin, JDK 17 resolvable via local installation/toolchain, and access to Maven Central to download JUnit. The JVM Test Suite plugin is still marked **incubating** in Gradle documentation, so test compatibility when upgrading Gradle. `./gradlew` commands are for Unix; PowerShell uses `.\gradlew.bat`.

### 4.2. Root `settings.gradle.kts`

~~~kotlin
rootProject.name = "pipeline-lab"
include("core", "app")
~~~

The two subprojects `:core`/`:app` belong to the **same multi-project build**. Do not replace `include("core")` with `includeBuild("core")` in this lab, because `:app` will use the project dependency `project(":core")`.

### 4.3. Root `build.gradle.kts`

~~~kotlin
plugins {
    base
}

tasks.register("verifyAll") {
    group = "verification"
    description = "Run the defined verification gates"
    dependsOn(":core:check", ":app:check")
}
~~~

`verifyAll` is a custom root aggregator. The Base plugin's root `:build` does not automatically select the two child `:build` tasks without an explicit dependency; from the root, use the selector `./gradlew build` or this lesson's `:verifyAll` task.

### 4.4. Library `core/build.gradle.kts`

~~~kotlin
plugins {
    `java-library`
    `maven-publish`
}

group = "dev.example.pipeline"
version = providers.gradleProperty("releaseVersion")
    .orElse("1.0.0-SNAPSHOT")
    .get()

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
    withSourcesJar()
    withJavadocJar()
}

testing {
    suites {
        named<JvmTestSuite>("test") {
            useJUnitJupiter("5.11.4")
        }
    }
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            artifactId = "pipeline-core"
            from(components["java"])

            pom {
                name.set("Pipeline Core")
                description.set("Java library used by the CI/CD lab")
            }
        }
    }

    repositories {
        maven {
            name = "staging"
            url = uri(layout.buildDirectory.dir("staging-repository"))
        }
    }
}
~~~

**Explanation:**
- `java-library` creates compilations, JAR, Java component, and test lifecycle.
- `maven-publish` only creates the publishing model/tasks; it does not auto-publish when running `build`.
- `group` and `version` combined with `artifactId = "pipeline-core"` define the GAV `dev.example.pipeline:pipeline-core:1.0.0-SNAPSHOT` by default.
- `from(components["java"])` publishes the artifacts along with the Java component's dependencies/variants metadata.
- `withSourcesJar`/`withJavadocJar` request additional artifacts for the publication.
- `testing.suites.named<JvmTestSuite>("test")` configures the built-in unit test suite to run JUnit Jupiter. `useJUnitJupiter` supplies test framework dependencies for the suite instead of manually configuring `Test` task dependencies.
- The `staging` repo is a Maven-compatible directory under `core/build/`, requiring no credentials and **is not production**.
- `releaseVersion` is read from a Gradle project property, defaulting to snapshot. CI must pass the same value to verification and publishing if they run in separate jobs.

### 4.5. App `app/build.gradle.kts`

~~~kotlin
plugins {
    application
}

group = "dev.example.pipeline"
version = providers.gradleProperty("releaseVersion")
    .orElse("1.0.0-SNAPSHOT")
    .get()

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

application {
    mainClass.set("demo.app.Main")
}

dependencies {
    implementation(project(":core"))
}

testing {
    suites {
        val test = named<JvmTestSuite>("test") {
            useJUnitJupiter("5.11.4")
        }

        register<JvmTestSuite>("integrationTest") {
            useJUnitJupiter("5.11.4")

            // Additional suites do not implicitly depend on main outputs.
            dependencies {
                implementation(project())
            }

            targets {
                all {
                    testTask.configure {
                        shouldRunAfter(test)
                    }
                }
            }
        }
    }
}

// Explicitly include integration tests in quality gate.
tasks.named("check") {
    dependsOn(testing.suites.named("integrationTest"))
}
~~~

The Gradle JVM Test Suite plugin is applied indirectly by `java`/`application`. An **additional suite** needs `implementation(project())` so test classes compile against the app's production outputs and dependencies; without it, integration tests may not see `demo.app.Main`. `shouldRunAfter(test)` is an **ordering** constraint and does not select the `test` task automatically. `dependsOn(testing.suites.named("integrationTest"))` adds the suite to `:app:check`.

A production integration suite might require Docker/Testcontainers, database/HTTP services, isolated ports, credentials, and data cleanup. The lab uses a simple **app → core** coordination test so it can run without external services.

### 4.6. `core/src/main/java/demo/core/Messages.java`

~~~java
package demo.core;

public final class Messages {
    private Messages() {
    }

    public static String greeting() {
        return "pipeline-core";
    }
}
~~~

### 4.7. `core/src/test/java/demo/core/MessagesTest.java`

~~~java
package demo.core;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class MessagesTest {
    @Test
    void greetingIsStable() {
        assertEquals("pipeline-core", Messages.greeting());
    }
}
~~~

### 4.8. `app/src/main/java/demo/app/Main.java`

~~~java
package demo.app;

import demo.core.Messages;

public final class Main {
    private Main() {
    }

    public static String result(String name) {
        return "PIPELINE_OK=" + Messages.greeting() + ":" + name;
    }

    public static void main(String[] args) {
        String name = args.length > 0 ? args[0] : "guest";
        System.out.println(result(name));
        System.out.println("ARG_COUNT=" + args.length);
    }
}
~~~

### 4.9. `app/src/test/java/demo/app/MainTest.java`

~~~java
package demo.app;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class MainTest {
    @Test
    void formatsMainMessage() {
        assertEquals(
            "PIPELINE_OK=pipeline-core:CI",
            Main.result("CI")
        );
    }
}
~~~

### 4.10. `app/src/integrationTest/java/demo/app/AppIntegrationTest.java`

~~~java
package demo.app;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class AppIntegrationTest {
    @Test
    void applicationAndLibraryWorkTogether() {
        assertEquals(
            "PIPELINE_OK=pipeline-core:IT",
            Main.result("IT")
        );
    }
}
~~~

This test verifies that the app calls the library API via the project dependency. It is a **minimal inter-module integration check**, not an end-to-end HTTP/database/production deployment test. The source folder `src/integrationTest/java` is used by the test suite named `integrationTest` by convention.

## 5. Running the Lab Locally: Checking Stdout and Stages

### 5.1. Running the Java Application

~~~bash
./gradlew :app:run --args="CI"
~~~

PowerShell:

~~~powershell
.\gradlew.bat :app:run --args="CI"
~~~

**Two lines printed by `Main.main`:**

~~~text
PIPELINE_OK=pipeline-core:CI
ARG_COUNT=1
~~~

Gradle may also print `> Task :app:run` and daemon/logging/warning lines. Those two lines are Java stdout, not a complete immutable terminal transcript.

### 5.2. Standalone `javac`/`java`

Unix:

~~~bash
mkdir -p build/manual/core build/manual/app

javac -encoding UTF-8 -d build/manual/core \
    core/src/main/java/demo/core/Messages.java

javac -encoding UTF-8 -cp build/manual/core \
    -d build/manual/app \
    app/src/main/java/demo/app/Main.java

java -cp build/manual/core:build/manual/app demo.app.Main CI
~~~

Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force build/manual/core | Out-Null
New-Item -ItemType Directory -Force build/manual/app | Out-Null

javac -encoding UTF-8 -d build/manual/core core/src/main/java/demo/core/Messages.java
javac -encoding UTF-8 -cp build/manual/core -d build/manual/app app/src/main/java/demo/app/Main.java

java -cp "build/manual/core;build/manual/app" demo.app.Main CI
~~~

Expected Java stdout remains:

~~~text
PIPELINE_OK=pipeline-core:CI
ARG_COUNT=1
~~~

This only tests the Java source and classpath; it **does not prove** Gradle Test Suite/publishing are correct. On Unix, `:` is the Java classpath separator; on Windows, `;` is used. That syntax does not share the same meaning as a Gradle task path.

### 5.3. Running Each Gate

~~~bash
# Discover actual projects/tasks.
./gradlew --version
./gradlew projects
./gradlew :app:tasks --all

# Fast compile.
./gradlew :core:compileJava :app:compileJava

# Unit tests.
./gradlew :core:test :app:test

# Dedicated integration test suite.
./gradlew :app:integrationTest

# Quality gate (includes integrationTest in app).
./gradlew :core:check :app:check
./gradlew :verifyAll
~~~

`:app:compileJava` can trigger producer tasks of `:core`, but **does not** automatically run `:core:test`. That is why CI explicitly selects core and app tests, followed by the overall quality gate.

When `:app:integrationTest` is missing: check `testing.suites.register<JvmTestSuite>("integrationTest")`, Gradle version, `src/integrationTest/java`, and `:app:tasks --all`. `--dry-run` inspects the graph without running assertions.

### 5.4. Test Reports

Test tasks typically save outputs to:
- `core/build/test-results/test/` and `core/build/reports/tests/test/`.
- `app/build/test-results/test/` and `app/build/reports/tests/test/`.
- `app/build/test-results/integrationTest/` and `app/build/reports/tests/integrationTest/`.

XML reports are for CI parsing; HTML is for debugging. Do not upload logs containing passwords/tokens or test fixtures with sensitive data. If a project reports `NO-SOURCE`, check test discovery and source folders; do not equate that with "all assertions passed".

### 5.5. Package

~~~bash
./gradlew :core:jar
./gradlew :app:distZip
./gradlew :app:distTar
./gradlew :app:installDist
~~~

- Plain `:app:jar` typically **does not bundle all runtime libraries** and is not automatically an executable `java -jar`.
- Application plugin `distZip`/`distTar` package the app JAR, runtime classpath dependencies, and launch scripts.
- `installDist` creates an install directory to smoke-test launch scripts.

With the default version, the ZIP is usually at `app/build/distributions/app-1.0.0-SNAPSHOT.zip`. If the project customizes `archiveFileName`/`destinationDirectory`, use the task output Provider rather than assuming a path.

Smoke test on Unix:

~~~bash
./gradlew :app:installDist
./app/build/install/app/bin/app CI
~~~

PowerShell:

~~~powershell
.\gradlew.bat :app:installDist
.\app\build\install\app\bin\app.bat CI
~~~

When the launcher and JDK are right, Java stdout consists of the two lines `PIPELINE_OK=pipeline-core:CI` and `ARG_COUNT=1`. This tests **distribution packaging**, unlike merely running `:app:run`.

## 6. Creating a Staging Maven Publication

`:core`'s Maven Publish plugin defines publication `mavenJava` and repository `staging`. Invoke:

~~~bash
./gradlew :core:publishMavenJavaPublicationToStagingRepository
~~~

Expected repository files generated in:

~~~text
core/build/staging-repository/
└── dev/example/pipeline/pipeline-core/
    └── 1.0.0-SNAPSHOT/
        ├── pipeline-core-1.0.0-SNAPSHOT.jar
        ├── pipeline-core-1.0.0-SNAPSHOT.pom
        ├── pipeline-core-1.0.0-SNAPSHOT.module
        └── source/javadoc artifacts, checksums, other metadata
~~~

Exact target filenames depend on snapshot policies/repository plugins, and some repository managers use timestamped snapshots. The lab's staging file repo does not touch Maven Central and needs no network credentials.

### Publication Flow

~~~text
core Java component
  ├── compiled classes + resources -> jar
  ├── sourcesJar (configured)
  ├── javadocJar (configured)
  ├── Maven POM
  └── Gradle Module Metadata
             |
             v
MavenPublication("mavenJava")
             |
             v
Maven repository "staging"
~~~

Diagnostic tasks:

~~~bash
./gradlew :core:generatePomFileForMavenJavaPublication
./gradlew :core:generateMetadataFileForMavenJavaPublication
./gradlew :core:publishMavenJavaPublicationToStagingRepository
~~~

**Filename note:** the normal JAR output of `:core:jar` is `core-1.0.0-SNAPSHOT.jar` based on the project name `core`; the Maven artifact after publishing is `pipeline-core-1.0.0-SNAPSHOT.jar` due to `artifactId="pipeline-core"`. Maven `artifactId` does not automatically change `jar.archiveBaseName`.

Do not run `./gradlew publish` on PRs when the build has remote repositories configured; the aggregate task can publish to **all** registered repositories. Use the specific publication→repository task to avoid unintended publishing.

### Checking POM and Variants

Maven POM `groupId/artifactId/version` must match release policy. Gradle Module Metadata carries richer variants/dependency information than POM in several cases. A build with a project dependency can pass while the **published artifact** still has an invalid POM; an external consumer test resolving the GAV from the staging/remote repository is needed to verify the real contract.

## 7. Safe Remote Maven Publishing: Enable Only on Release

To configure a remote repository, add this **optional snippet** after the `publishing` block in `core/build.gradle.kts`:

~~~kotlin
import org.gradle.api.credentials.PasswordCredentials

val releaseRepoUrl = providers.gradleProperty("releaseRepoUrl")

if (releaseRepoUrl.isPresent) {
    publishing {
        repositories {
            maven {
                name = "release"
                url = uri(releaseRepoUrl.get())
                credentials(PasswordCredentials::class)
            }
        }
    }
}
~~~

Place the `import` at the top of the Kotlin DSL file before `plugins` if applied. `if (releaseRepoUrl.isPresent)` ensures PRs do not need a remote URL; the build only registers the `release` repository when that property is supplied. When the repository named `release` is present, the corresponding publication-to-repository task is:

~~~bash
./gradlew :core:publishMavenJavaPublicationToReleaseRepository \
  -PreleaseVersion=2.3.0
~~~

**Run the real command only when** you have an actual Maven server, valid URL, credentials/approvals, and policy. The purely local lab uses `staging`.

With `credentials(PasswordCredentials::class)`, Gradle can automatically inject project properties named after the repository:

~~~text
releaseUsername
releasePassword
~~~

On GitHub Actions, use environment variables:

~~~text
ORG_GRADLE_PROJECT_releaseRepoUrl
ORG_GRADLE_PROJECT_releaseUsername
ORG_GRADLE_PROJECT_releasePassword
~~~

Values are sourced from **CI Secrets/Variables**, never committed to the repo's `gradle.properties` and never printed in logs. The repository can be Nexus, Artifactory, GitHub Packages, or another Maven-compatible server with its own auth/version policies.

### Maven Central Is Not Like Every Maven Server

Current Maven Central uses the Central Portal workflow and no longer uses the legacy OSSRH deployment path as before; per Gradle docs, publishing to Maven Central requires the appropriate plugin/workflow. Do not simply swap `releaseRepoUrl` to a Maven Central URL and claim publishing is complete.

### When Publishing Fails Partially

A server might accept the JAR while the POM/metadata/signature fails afterward, or a response may time out even though the artifact already exists. Do not retry blindly, especially when release GAVs are immutable. Inspect server state, checksums, and release policy, then choose the appropriate retry/resume/rollback action. Never overwrite the same version with new bytes just for a "quick fix".

## 8. Versioning and Reproducibility Across Jobs

The lab uses:

~~~kotlin
version = providers.gradleProperty("releaseVersion")
    .orElse("1.0.0-SNAPSHOT")
    .get()
~~~

From the CLI:

~~~bash
./gradlew :core:jar :app:distZip -PreleaseVersion=2.3.0
~~~

Every project must receive the **same version value** if a release wants its artifacts bound to the same release. Passing `-PreleaseVersion` does not by itself prove that version was tested; CI needs the commit SHA, tag, build run ID, Java/Gradle/compiler versions, and hashes.

### Reproducible Bytes

Two builds from the same source **can produce JARs/ZIPs with different SHA-256 hashes** due to timestamps, file order, Gradle/plugin/JDK versions, locale, random seeds, generated build times, or absolute paths. Gradle 9.x includes defaults that aid archive reproducibility, though other code generators/plugins can still introduce differences.

When supporting older Gradle versions or wanting an explicit policy:

~~~kotlin
tasks.withType<AbstractArchiveTask>().configureEach {
    isPreserveFileTimestamps = false
    isReproducibleFileOrder = true
}
~~~

This is an **optional** configuration in a Gradle Kotlin DSL project script. SHA-256 verifies identical bytes; it does not replace signatures/provenance and does not prove an artifact is free of malware.

A release should record:
- `group:artifactId:version`.
- Git commit SHA and protected tag.
- Gradle Wrapper/JDK version.
- Artifact SHA-256, POM/Module Metadata.
- SBOM/signatures when policy requires.
- CI run ID and actor/approval.
- Remote repository URL/immutable release status.

## 9. GitHub Actions: Workflow with 4 Gate Steps and a Separate Release Job

Official Gradle documentation describes `gradle/actions/setup-gradle@v6`: managing Gradle User Home caching, analyzing builds, and validating the Wrapper. Combine with `actions/checkout@v4`, `actions/setup-java@v4`, `actions/upload-artifact@v4`; in high-security systems, pin reviewed action SHAs rather than major tags alone.

### 9.1. `.github/workflows/ci.yml`

~~~yaml
name: Gradle Java CI and Maven release

on:
  pull_request:
  push:
    branches: [main]
    tags: ["v*"]

permissions:
  contents: read

jobs:
  verify-and-package:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout source
        uses: actions/checkout@v4

      - name: Set up Java 17
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "17"

      - name: Set up Gradle
        uses: gradle/actions/setup-gradle@v6

      - name: Set release version consistently
        shell: bash
        run: |
          if [[ "$GITHUB_REF_TYPE" == "tag" && "$GITHUB_REF_NAME" == v* ]]; then
            echo "ORG_GRADLE_PROJECT_releaseVersion=${GITHUB_REF_NAME#v}" >> "$GITHUB_ENV"
          else
            echo "ORG_GRADLE_PROJECT_releaseVersion=1.0.0-SNAPSHOT" >> "$GITHUB_ENV"
          fi

      - name: Compile and validate basic configuration
        run: ./gradlew :core:compileJava :app:compileJava --stacktrace --console=plain

      - name: Unit tests
        run: ./gradlew :core:test :app:test --stacktrace --console=plain

      - name: Integration tests
        run: ./gradlew :app:integrationTest --stacktrace --console=plain

      - name: Quality gate
        run: ./gradlew :core:check :app:check --stacktrace --console=plain

      - name: Package and stage Maven publication
        run: ./gradlew :core:jar :app:distZip :core:publishMavenJavaPublicationToStagingRepository --stacktrace --console=plain

      - name: Upload verified artifacts
        uses: actions/upload-artifact@v4
        with:
          name: verified-artifacts
          path: |
            core/build/libs/*.jar
            app/build/distributions/*.zip
            core/build/staging-repository/**
          if-no-files-found: error

      - name: Upload failing test reports
        if: failure()
        uses: actions/upload-artifact@v4
        with:
          name: failed-test-reports
          path: |
            core/build/reports/tests/**
            app/build/reports/tests/**
            core/build/test-results/**
            app/build/test-results/**
          if-no-files-found: ignore

  release:
    if: github.event_name == 'push' && startsWith(github.ref, 'refs/tags/v')
    needs: verify-and-package
    runs-on: ubuntu-latest
    environment: production-release
    permissions:
      contents: read
    steps:
      - name: Checkout approved commit
        uses: actions/checkout@v4

      - name: Set up JDK
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "17"

      - name: Set up Gradle
        uses: gradle/actions/setup-gradle@v6

      - name: Publish Maven library
        shell: bash
        env:
          ORG_GRADLE_PROJECT_releaseRepoUrl: ${{ vars.RELEASE_REPO_URL }}
          ORG_GRADLE_PROJECT_releaseUsername: ${{ secrets.RELEASE_REPO_USERNAME }}
          ORG_GRADLE_PROJECT_releasePassword: ${{ secrets.RELEASE_REPO_PASSWORD }}
        run: |
          VERSION="${GITHUB_REF_NAME#v}"
          ./gradlew :core:publishMavenJavaPublicationToReleaseRepository -PreleaseVersion="$VERSION" --stacktrace --console=plain
~~~

**Prerequisites outside the YAML file:**
- Create a GitHub Environment named `production-release` with appropriate approvals/tag protection.
- Supply `RELEASE_REPO_URL`, `RELEASE_REPO_USERNAME`, `RELEASE_REPO_PASSWORD` to the release environment.
- Have the remote Maven repo snippet from section 7 added to `core/build.gradle.kts`.
- Tag `v2.3.0` must point to a reviewed commit; protect tag creation permissions.
- Maven server exists and credentials have the right scope; the pipeline does not provision the server.
- Pin action SHAs if supply-chain policy requires; protect default branch/workflow edits.

### 9.2. Why Separate the Release Job?

`pull_request` is not granted publishing secrets. Only a valid tag push with `needs: verify-and-package` can run `release`; a GitHub protected environment can require approval. However, **a tag named `v...` does not by itself prove the tag is safe** if the repository does not protect tag creation permissions.

### 9.3. Warning: Two Runners Have Two Separate Filesystems

The verify job creates the staging JAR/POM and uploads `verified-artifacts`. The release job checks out the commit again and runs a new Gradle publish; it **may rebuild artifacts**. Using the same commit/version does not guarantee **identical bytes** if outputs depend on timestamps/host/JDK/plugin state.

If **publishing the exact tested artifact** is required, production design should:
1. Build canonical release artifacts once.
2. Compute SHA-256/provenance and archive them into protected artifact storage.
3. Have the release job download those exact bytes and verify hashes/signatures.
4. Promote/upload **those bytes** using a repository-specific promotion workflow, without rebuilding.
5. After publishing, download from the repository and compare SHA-256.

The workflow in this lesson clearly models the stages and suffices for practicing when a server is available; it **does not** implement artifact promotion logic itself or guarantee bit-for-bit release provenance. A production system needs to add these steps if policy requires.

### 9.4. Do Not Duplicate Caches

`gradle/actions/setup-gradle` manages the Gradle User Home cache; avoid adding another `actions/cache` caching the whole `~/.gradle` on top of it, which causes conflicts. Caching improves performance and does not bypass quality gates. A `BUILD SUCCESSFUL` job only confirms the **selected** tasks succeeded.

## 10. Testing Packaging and Checksums Before Publishing

Unix:

~~~bash
./gradlew :core:jar :app:distZip :core:publishMavenJavaPublicationToStagingRepository

jar tf core/build/libs/core-1.0.0-SNAPSHOT.jar
unzip -l app/build/distributions/app-1.0.0-SNAPSHOT.zip
sha256sum app/build/distributions/app-1.0.0-SNAPSHOT.zip
~~~

PowerShell:

~~~powershell
.\gradlew.bat :core:jar :app:distZip :core:publishMavenJavaPublicationToStagingRepository
jar tf core/build/libs/core-1.0.0-SNAPSHOT.jar
Get-FileHash -Algorithm SHA256 app/build/distributions/app-1.0.0-SNAPSHOT.zip
~~~

Uses the lab's default version; if `-PreleaseVersion=...` is passed, filenames change accordingly. Do not hard-code versioned artifact paths in reusable CI if projects customize archives.

Inspect:
- The JAR contains expected `demo/core/Messages.class` and contains no secrets.
- The ZIP contains app launcher scripts and runtime library JARs.
- The POM has the right GAV and required dependencies.
- Gradle Module Metadata retains the variants needed by Gradle consumers.
- SHA-256/provenance are stored and comparable against the published binary.
- The `installDist` smoke test launcher succeeds with expected Java stdout.

**Why isn't a plain app JAR enough?** The Gradle Application plugin produces `distZip`/`distTar` to package runtime dependencies and scripts. If you want an executable fat JAR, a dedicated plugin/packaging strategy is needed rather than changing the meaning of the default `jar` by naming a file "app-all.jar".

## 11. Supply-Chain Security for Gradle Pipelines

### Wrapper Validation

Commit `gradlew`, `gradlew.bat`, `gradle/wrapper/gradle-wrapper.properties`, and a valid `gradle-wrapper.jar`; pin the Gradle distribution/version. GitHub `setup-gradle` supports Wrapper validation; if not using that action, you can run `gradle/actions/wrapper-validation@v6` separately.

### Dependency Locking and Verification

To control resolution:
- Pin versions/version catalogs and use dependency locking per policy when needed.
- Configure `gradle/verification-metadata.xml` with reviewed checksums/signatures.
- Separate **dependency integrity verification** from **vulnerability scanning**. A JAR with a valid SHA-256 can still contain a CVE.

Bootstrap command for metadata, run once when setting up/changing dependencies:

~~~bash
./gradlew --write-verification-metadata sha256
~~~

**Do not run this bootstrap command by default in every CI job**. It trusts the artifact bytes currently coming from the repository and generates metadata; hashes must be reviewed independently before committing. When metadata is kept in VCS, strict verification helps detect if an artifact checksum differs from expected.

### Signatures, SBOM, and Provenance

The Maven Publish plugin does not automatically digitally sign releases unless the Signing plugin or a server-specific process is configured. If required:
- Pass signing keys/credentials through secret management; never commit private keys.
- Generate SBOMs using dedicated CycloneDX/SPDX plugins/tools; they are not included automatically with the Java plugin.
- Record release provenance via CI attestations/build run/commit, and before-and-after checksums.
- Choose least-privilege registry/token scopes and identify approved publishing principals.
- Consider OIDC/short-lived tokens if the Maven repository supports them.

### Trust Boundary

- PR code must not run with production secrets.
- Protected tag/release environments require authorized approvers.
- CI actions should pin SHAs to reduce tag-mutation risk.
- Logs/artifacts/test reports may contain sensitive data; review retention and access policies.
- Remote Build Cache should only allow pushes from trusted CI with governance; do not treat cache outputs as signed/released artifacts.

## 12. Common CI Errors

| Symptom | Reason | Fix |
| --- | --- | --- |
| `./gradlew :build` from root does not run app tests | Root-only path. | Use task selector `build` or `:core:check :app:check`. |
| `:app:build` passes but core tests do not run | App only needs core artifact producers. | Explicitly select `:core:test`/`:core:check`. |
| `integrationTest` does not exist | JVM Test Suite not declared. | `register<JvmTestSuite>("integrationTest")`, inspect `:app:tasks --all`. |
| Integration code cannot see `Main` | Additional suite missing project dependency. | Add `implementation(project())` in the suite. |
| Integration tests run but are not part of `check` | Not wired into lifecycle. | `tasks.named("check") { dependsOn(testing.suites.named("integrationTest")) }`. |
| `shouldRunAfter` does not run unit tests | Ordering rule does not select tasks. | Invoke tasks/suite or wire into `check`. |
| Java 17 toolchain fails to resolve | Runner missing JDK/toolchain config. | Use `setup-java@v4` or a valid toolchain resolver. |
| Plain app JAR fails to run | Missing runtime libs/start script. | Use `distZip`/`installDist`. |
| `publishToMavenLocal` passes but remote is empty | Local Maven is on the runner's filesystem. | Invoke the exact remote publication task. |
| GHA tag job missing publish task | `releaseRepoUrl` not provided, repo not registered. | Provide the property and verify `settings`/`build.gradle.kts`. |
| 401/403 during publish | Wrong token/permissions/URL. | Use least privilege, check secrets mapping, validate endpoint. |
| Maven version already exists | Server enforces immutable artifacts. | Check hashes/state; do not overwrite blindly. |
| Publish passes but consumer cannot resolve | Misconfigured POM/module metadata/GAV/repo. | Test from a clean external consumer. |
| Test reports upload step fails on compile error | No reports yet. | Use `if: failure()` and `if-no-files-found: ignore`. |
| Artifact upload cannot find ZIP | `distZip` did not run/wrong path. | Inspect tasks/output directories, keep `if-no-files-found: error`. |
| CI build passes very quickly with `NO-SOURCE` | Tests were not discovered. | Check source folder/test discovery. |
| `FROM-CACHE` yet wrong artifact | Missing task input/output contract or nondeterminism. | Compare no-cache execution and SHA; fix task model. |
| Integration test flaky in parallel CI | Shared DB/port/files, non-isolated data. | Isolate test fixtures/namespaces, limit concurrency appropriately. |
| Tag release version differs from tested version | Jobs derive versions differently. | Apply the same `releaseVersion`, record commit SHA. |
| Secret in logs/test report | Config accidentally prints raw credentials. | Redact, revoke/rotate token, fix logging. |

### Troubleshooting Commands

~~~bash
./gradlew --version
./gradlew :app:tasks --all
./gradlew :core:check :app:check --stacktrace --info --console=plain
./gradlew :app:integrationTest --dry-run
./gradlew :app:distZip --info
./gradlew :core:publishMavenJavaPublicationToStagingRepository --info
~~~

`--dry-run` only shows the graph. `--stacktrace`/`--info` aid debugging but can contain paths/environment details, so review before sharing. Do not use `--refresh-dependencies` or delete `~/.gradle/caches` as a blanket fix for every CI failure.

## 13. Review Checklist Before Merging Workflow

- [ ] Root project paths are correct; `build` and `:build` are not confused.
- [ ] Gradle Wrapper is committed and Gradle/JDK versions are pinned.
- [ ] All critical modules have unit tests selected.
- [ ] Integration suite has dependencies, ordering, `check` wiring, and isolation.
- [ ] Static analyzers are genuinely applied/configured, not imaginary tasks.
- [ ] `check` gate runs and report upload/retention are sensible.
- [ ] Package stage produces the expected JAR/distribution and runs a runtime smoke test.
- [ ] Maven publication sets accurate group/artifact/version + metadata.
- [ ] Staging stage has no production credentials.
- [ ] Release job runs only on trusted tags/approvals and is guarded by `needs`.
- [ ] Gradle project properties for repo URL/credentials are injected securely.
- [ ] Aggregate `publish` is not accidentally invoked across multiple repos.
- [ ] Version and git SHA are consistent across jobs.
- [ ] Canonical artifact/exact bytes promotion policy exists when needed.
- [ ] SHA-256, provenance, and signing/SBOM follow release policy.
- [ ] External consumer verifies published artifact, not just project dependency.
- [ ] Registry version immutability/partial failure/retry are handled.
- [ ] No secrets are exposed to untrusted PR code.
- [ ] Unnecessary caching/cache clearing is avoided; Build Cache is distinguished from passing gates.
- [ ] Runbook exists for compile/test/packaging/publishing failures.
- [ ] Releases are not confused with successful deployments.

## 14. Self-Check Questions

1. Does `assemble` run unit tests by default? No, it handles packaging; `check` is the verification lifecycle.
2. Does `build` automatically call Maven publish? No.
3. Does `:app:build` implicitly run `:core:test` when app depends on core? No.
4. Why is `implementation(project())` needed for an additional JVM test suite? To see production code/dependencies.
5. Does `shouldRunAfter(test)` automatically run `test`? No, it only applies ordering when tasks are selected.
6. How do you wire the integration suite into the `check` gate? `dependsOn(testing.suites.named("integrationTest"))`.
7. How does a plain JAR differ from an application distribution? A distribution includes runtime dependencies and launch scripts.
8. Does `publishToMavenLocal` upload to a remote Maven repository? No.
9. Why call `publishMavenJavaPublicationToReleaseRepository` instead of `publish`? To restrict to the exact publication and repository.
10. Why should PRs not have production publishing credentials? PR code may be untrusted, risking secret exfiltration.
11. Do two jobs on the same commit/version guarantee the same artifact SHA-256? No, builds can be nondeterministic.
12. What is needed to publish the exact tested bytes? Canonical artifacts stored, downloaded/promoted using those exact bytes, and checksum verification.
13. How does dependency verification differ from vulnerability scanning? Checksums/signatures verify identity/integrity; CVE scanning finds known vulnerabilities.
14. Does `--dry-run` cause the Maven server to receive the JAR? No.
15. Why must tags be protected? So release events can only be triggered by authorized actors on approved commits.
16. On a publish HTTP timeout, should you retry immediately? Check remote state and immutable version policy first.
17. Does `NO-SOURCE` mean tests passed? No, it reports there are no sources for the task.
18. Does a CI artifact ZIP prove production deployment succeeded? No.
19. Does changing Maven `artifactId` automatically change `jar.archiveFileName`? Not necessarily.
20. What is the core goal of the pipeline? A correct, tested artifact with provenance, released only under controlled permissions and conditions.

## 15. Official Documentation

- [Gradle — Building Java Projects](https://docs.gradle.org/current/userguide/building_java_projects.html): compile, test, assemble.
- [Gradle — Java Testing](https://docs.gradle.org/current/userguide/java_testing.html): Test tasks, reports, integration testing.
- [Gradle — JVM Test Suite Plugin](https://docs.gradle.org/current/userguide/jvm_test_suite_plugin.html): `integrationTest`, `implementation(project())`, and check wiring.
- [Gradle — Application Plugin](https://docs.gradle.org/current/userguide/application_plugin.html): `run`, `installDist`, `distZip`, `distTar`.
- [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html): MavenPublication, publish repositories, metadata.
- [Gradle — Publishing Setup](https://docs.gradle.org/current/userguide/publishing_setup.html): publication configuration.
- [Gradle — Repository Credentials](https://docs.gradle.org/current/userguide/supported_repository_protocols.html): PasswordCredentials, Gradle property auto-lookup.
- [Gradle — Gradle on GitHub Actions](https://docs.gradle.org/current/userguide/github-actions.html): `gradle/actions/setup-gradle`, wrapper validation/caching.
- [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html): checksums/signatures, verification metadata.
- [Gradle — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html): output cache reuse and correctness.
- [Gradle — Security Best Practices](https://docs.gradle.org/current/userguide/best_practices_security.html): reproducible archives, dependency policies.
- [Gradle — Base Plugin](https://docs.gradle.org/current/userguide/base_plugin.html): build/check/assemble lifecycle.
- [GitHub Actions — Workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax): jobs, needs, if, permissions, environments.
- [GitHub Actions — Security hardening](https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions): secret handling, least privilege, pinned actions.
