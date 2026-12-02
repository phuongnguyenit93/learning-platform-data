# Verifying a Project Can Use an Artifact Outside the Publisher's Machine

A JVM library may compile and run fine on the author's machine yet still be unusable on another machine. Common reasons are that the dependency exists only in the Maven local repository (`~/.m2/repository`), the artifact is not yet actually on Maven Central, the published POM is missing transitive dependencies, or the consuming project needs special configuration the publisher did not realize. Therefore, **an important post-publish verification step is having an independent project download and use the artifact from the public repository in a clean environment**.

This lesson belongs to the **Consuming with Maven** chapter of module `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL`. The goal is to verify a JVM library release that already has suitable GAV coordinates, namespace, POM, and distribution files, and then put that test into CI/CD to confirm external users can consume it.

## 1. Why Is a Successful Build on the Publisher's Machine Not Enough?

During development, the authoring team often runs:

```bash
mvn clean install
```

The `install` phase copies the project's artifact into **the local repository** of the person running Maven. Another project on that same machine can declare the dependency and resolve successfully even when that version **has not yet been uploaded to Maven Central**. A similar situation occurs when Maven finds the artifact from a private enterprise repository, an internal Maven mirror, or a module in the same reactor.

Hypothetical example: the team publishes the library `dev.example:invoice-client:1.4.0`. The author's machine ran `mvn install` and has the path:

```text
~/.m2/repository/dev/example/invoice-client/1.4.0/
    invoice-client-1.4.0.pom
    invoice-client-1.4.0.jar
```

That is only evidence the library resides in **the local cache/repository**. To prove external users can use it, you must confirm Maven in another environment can download that coordinate from the repository users will access.

| Check | What It Proves | What It Does Not Prove |
| --- | --- | --- |
| `mvn package` in library project | Source code builds and creates artifacts in `target/`. | Whether the artifact is published or downloadable externally. |
| `mvn install` on publisher machine | A local copy exists for other projects on the same machine. | That the public repository holds the release. |
| `mvn deploy` / publish task reports success | An action transferred the release to a configured target. | That the artifact is publicly released, POM is accurate, or users can download and use it. |
| Checking POM/JAR URLs in target repo | The specified files are accessible from that repo. | Whether transitive dependencies resolve completely or apps run. |
| Independent consumer project, empty Maven repo, build & test via Central | Coordinate, POM, download, compile, and some runtime behaviors work from the configured source. | That every Java environment, feature, or use case is compatible. |

A good test must therefore clearly state **the source repository**, **coordinate and version**, **consuming environment**, and **verification level** (downloadable, compilable, runnable).

## 2. Prerequisites Before Running the Test

Prepare information for a real release:

- GAV to test, e.g., `dev.example:invoice-client:1.4.0` (hypothetical name only).
- Repository URL users will use: when testing a Maven Central release, use `https://repo.maven.apache.org/maven2/` or the corresponding `mavenCentral()` configuration in the build tool.
- JDK and Maven versions compatible with the library; state the minimum supported Java level clearly.
- A small stable API of the library to write a test that actually calls it.
- POM/dependency conditions: runtime dependencies, published dependencies, and required classifiers and packaging.

If you just uploaded via the Central Portal or publishing workflow, distinguish the state **uploaded/accepted** from **available on Maven Central for public download**. Only draw conclusions about external users when there is evidence from the target publishing repository. When distribution latency exists, the test can be retried with limits; do not treat a successful upload log as proof distribution is complete.

For release `dev.example:invoice-client:1.4.0`, the expected paths under Maven Repository Layout are:

```text
dev/example/invoice-client/1.4.0/invoice-client-1.4.0.pom
dev/example/invoice-client/1.4.0/invoice-client-1.4.0.jar
```

The version directory may also contain `-sources.jar`, `-javadoc.jar`, `.asc` signatures, and checksums. However, if the artifact has `packaging=pom`, such as a BOM or parent POM, there is not necessarily a main JAR. Do not conclude an artifact is missing solely because `*.jar` is absent without checking packaging.

## 3. Designing the Verification with an Independent Consumer Project

Create a **new Maven project outside the library's source tree/reactor**. This project must declare the release in the exact same way users declare it from release documentation. Do not use the library module in the reactor, `systemPath`, a manually installed JAR, or a prior `mvn install` to substitute for the dependency.

The following example uses a well-known coordinate in the Java ecosystem, `org.slf4j:slf4j-api:2.0.16`, as an illustrative dependency so learners can practice. **When testing a library you published yourself, replace the GAV and test with that library's real API.** The goal of the example is to illustrate testing from Maven Central, not to confirm real-time network status.

Minimal structure:

```text
consumer-smoke/
├── pom.xml
├── settings-clean.xml
└── src/
    └── test/
        └── java/
            └── demo/
                └── consumer/
                    └── DependencySmokeTest.java
```

Contents of `consumer-smoke/pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>

  <groupId>demo.consumer</groupId>
  <artifactId>central-consumption-smoke</artifactId>
  <version>1.0.0</version>

  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>

  <dependencies>
    <dependency>
      <groupId>org.slf4j</groupId>
      <artifactId>slf4j-api</artifactId>
      <version>2.0.16</version>
    </dependency>

    <dependency>
      <groupId>org.junit.jupiter</groupId>
      <artifactId>junit-jupiter</artifactId>
      <version>5.11.4</version>
      <scope>test</scope>
    </dependency>
  </dependencies>

  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.13.0</version>
      </plugin>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-surefire-plugin</artifactId>
        <version>3.5.2</version>
      </plugin>
    </plugins>
  </build>
</project>
```

Here Maven Compiler Plugin is configured to compile for Java 17, while Maven Surefire Plugin executes JUnit 5 tests. The consumer project declares only **external published dependencies**; it does not declare source paths or modules of the published library. When substituting the new library, choose an appropriate JDK and verify the real API with a meaningful test.

Contents of `src/test/java/demo/consumer/DependencySmokeTest.java`:

```java
package demo.consumer;

import org.junit.jupiter.api.Test;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertEquals;

class DependencySmokeTest {
    @Test
    void externalLibraryIsAvailableAtRuntime() {
        Logger logger = LoggerFactory.getLogger(DependencySmokeTest.class);

        assertNotNull(logger);
        assertEquals("org.slf4j.Logger", Logger.class.getName());
    }
}
```

The test forces the JVM to load and invoke classes from the resolved library. For example, SLF4J may warn that no logging provider is configured; that does not mean the API JAR is unusable, because the SLF4J API and logging provider are two separate components. For a real library, the test should instantiate an object or perform a typical verifiable operation, such as parsing a small input and comparing expected output.

**Limitation of the example:** a class-loading test does not test all library behavior, runtime configuration, or binary compatibility. Critical user APIs need additional tests and may need to run across multiple supported JDK versions.

## 4. Ensuring Maven Does Not Accidentally Use Caches or Internal Repositories

A fresh build can still read the default `~/.m2/repository` and `~/.m2/settings.xml`. To make the test accurately reflect an external environment, isolate both **the local repository** and **repository configuration**.

Minimal `consumer-smoke/settings-clean.xml` file:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.0.0"/>
```

The example project defines no extra `<repositories>` or `<pluginRepositories>`; Maven will use Maven Central under default configuration from the Super POM. By explicitly pointing both user settings (`-s`) and global settings (`-gs`) to a minimal file, we avoid inheriting mirrors/repositories declared in the two default settings files. Still ensure CI or the execution environment does not inject config via the Maven wrapper, `.mvn/`, external calls, or proxies performing repository substitution.

Run inside `consumer-smoke`:

```bash
mvn -B -ntp -U \
  -s settings-clean.xml \
  -gs settings-clean.xml \
  -Dmaven.repo.local=.m2-isolated \
  clean verify
```

Meaning of the options:

| Component | Why Used |
| --- | --- |
| `-B` | Runs in batch mode, suitable for CI. |
| `-ntp` | Suppresses unnecessary download progress logs. |
| `-U` | Tells Maven to check for applicable metadata/snapshot updates; **does not mean every cached release JAR is re-downloaded**. |
| `-s settings-clean.xml` | Specifies user settings without custom mirrors or repositories. |
| `-gs settings-clean.xml` | Specifies global settings to avoid system default mirrors. |
| `-Dmaven.repo.local=.m2-isolated` | Uses an isolated local repository, which must be empty before the first run. |
| `clean verify` | Compiles consumer, runs tests, and completes lifecycle steps through `verify`. |

This is multi-line syntax for Unix/macOS/Linux shells; in PowerShell or `cmd.exe`, use **a single line**:

```text
mvn -B -ntp -U -s settings-clean.xml -gs settings-clean.xml -Dmaven.repo.local=.m2-isolated clean verify
```

Only run with an `.m2-isolated` **that has never held data**. If that directory was used in a previous run, create a fresh empty location for the next independent verification. `mvn clean` only cleans the project's build outputs; this command does not wipe the selected local Maven repository.

When using `settings-clean.xml` and a new project, Maven must download both missing plugins and dependencies into the selected local repository. After completion, inspect logs for download lines from `central` matching the library's POM/JAR and verify the actual version in the dependency tree. If a corporate environment forces traffic through a Maven mirror, record that fact: the test then proves usability through **that mirror**. To verify a release is directly accessible from Maven Central, an environment able to reach the public Central repository at the expected URL is needed.

## 5. Reading Results: Do Not Rely Only on the Words BUILD SUCCESS

The success of `mvn verify` is an important condition, yet you must verify **the right dependency was selected**. Run inside the consumer project itself with the same repository environment:

```bash
mvn -B -ntp \
  -s settings-clean.xml \
  -gs settings-clean.xml \
  -Dmaven.repo.local=.m2-isolated \
  dependency:tree -Dincludes=org.slf4j:slf4j-api
```

In an example without version conflicts, the dependency tree should display the corresponding line:

```text
org.slf4j:slf4j-api:jar:2.0.16:compile
```

When checking a real library, replace the `-Dincludes` value with the library's `groupId:artifactId`. If the dependency is adjusted by `dependencyManagement`, a BOM, or transitive dependencies, the resolved version may differ from what the learner expected. Inspect the dependency tree rather than looking only at the initial XML.

Gather additional technical evidence:

1. **POM accessible:** the repository returns the POM at the exact GAV; coordinate info and packaging in the POM are consistent with the artifact.
2. **Required artifacts downloadable:** for a `jar` library, the main JAR of the exact version exists; for `packaging=pom`, consumers may only need the POM.
3. **Transitive dependencies resolvable:** dependencies declared by the POM and needed for the library's operation can be downloaded from configured repositories.
4. **Compile/test succeed:** the consumer actually references the API and executes a small check; does not use `systemPath` or classes sitting in the original library reactor.
5. **Download source verified:** logs or config show Maven downloaded from the intended source, not an unexpected staging/private repository.
6. **Runtime/JDK valid:** runs with a Java version announced as supported; tests are meaningful under real user conditions.

If inspecting the POM file directly is needed, the illustrative release URL for the hypothetical library is:

```text
https://repo.maven.apache.org/maven2/dev/example/invoice-client/1.4.0/invoice-client-1.4.0.pom
```

This address illustrates only the URL construction rule; a hypothetical artifact will normally return `404`. For a real release, compute the URL from the real GAV and check in the official repository. HTTP `200` for the POM does not itself prove transitive dependencies or runtime APIs work; that is the job of the consumer smoke test.

## 6. Automating the Check on an Independent CI Runner

In a JVM library distribution workflow, place the consumer verification step **after the release is downloadable from the target repository**. Running on a fresh runner reduces the risk of local artifacts on the author's machine hiding publishing errors.

Example GitHub Actions workflow for the `consumer-smoke/` directory. This is an illustrative snippet; replace triggers, GAV, and tests according to the actual repository:

```yaml
name: Verify Maven Central consumption

on:
  workflow_dispatch:

jobs:
  external-consumer:
    runs-on: ubuntu-latest
    steps:
      - name: Check out consumer project
        uses: actions/checkout@v4

      - name: Install Java 17
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'

      - name: Resolve and test released artifact
        working-directory: consumer-smoke
        run: |
          mvn -B -ntp -U \
            -s settings-clean.xml \
            -gs settings-clean.xml \
            -Dmaven.repo.local=.m2-isolated \
            clean verify
```

This workflow uses an independent runner, configures no Maven cache, and uses an isolated local repository `.m2-isolated` inside the checkout. `actions/setup-java` installs the JDK per the example. If the organization adds Maven caching, proxies, corporate mirrors, or private settings, re-evaluate the test's independence conditions.

In real CI/CD, the following stages can be performed:

```mermaid
flowchart TD
    A[Build, test, and prepare release] --> B[Sign and publish artifact]
    B --> C[Target repository allows public download]
    C --> D[Initialize clean runner and consumer]
    D --> E[Download exact GAV from target repository]
    E --> F{Resolve POM, JAR, and dependencies succeeded?}
    F -- No --> G[Investigate release status, coordinates, POM, mirrors]
    F -- Yes --> H[Compile and run smoke test]
    H --> I{Tests pass?}
    I -- No --> J[Investigate API, runtime dependencies, and JDK]
    I -- Yes --> K[Record evidence and complete verification]
```

If a release was just accepted yet does not yet appear on Central, some workflows may retry with a **bounded number of attempts and intervals**, then clearly report the unpropagated status. Do not re-run the `deploy` step of the same release to fix a temporary access issue; a release version published to Central is expected to be immutable. If a content bug is found post-release, you normally need to fix source and prepare a new version per current release workflow.

## 7. Classifying Errors When External Environments Cannot Consume

| Symptom | Common Possibility | How to Verify or Fix |
| --- | --- | --- |
| Author's machine consumer succeeds, CI reports `Could not find artifact` | Dependency exists only after `mvn install`; release hasn't reached Central; wrong GAV. | Check POM/JAR at official URL, test empty local repository, and verify GAV match. |
| POM/JAR URL returns `404` after publish | Not yet synced/public, wrong path, or version not released to intended target. | Cross-check release status and Maven Repository Layout; retry with bounds. |
| POM downloads yet main JAR fails to download | Wrong `packaging`, missing main artifact, or artifact type is not JAR. | Read `<packaging>`, distinguish BOM/parent POM from JAR libraries. |
| Maven downloads JAR yet consumer fails to compile | Incompatible API, wrong import, or dependency absent from compile classpath. | Inspect real API, resolved version, and scope/transitive dependencies. |
| Compilation passes yet runtime throws `NoClassDefFoundError` | Runtime dependency undeclared or present only on publisher's machine. | Run tests on clean runner; inspect runtime dependencies, optional/exclusion, and packaging. |
| `UnsupportedClassVersionError` | Library compiled for a higher Java version than consumer's JDK. | Check JDK, library's release target, and supported Java range. |
| `NoSuchMethodError` / `NoSuchFieldError` | Runtime uses a dependency version incompatible with compile time. | Inspect dependency tree, dependencyManagement/BOM, and classpath paths. |
| Consumer downloads snapshot or wrong build | Wrong version, repository mirror, cache, or dependency management. | Check resolved version, repositories config, and download source. |
| Artifact exists on Central yet CI machine hits `401`, `403`, TLS/proxy | Incompatible network environment, auth, or mirror. | Read HTTP status/logs in CI; compare proxy/mirror configs and public repo. |
| `Failed to execute goal` error when downloading Maven plugin | Build plugin not yet downloaded; not necessarily due to library. | Separate plugin repository from dependency repository; retry from working network environment. |

When diagnosing, distinguish **artifact download errors**, **POM/dependency errors**, **compile errors**, and **runtime errors**. Each type requires different evidence. Avoid arbitrarily changing dependency versions when the actual issue is CI using a private mirror or fetching an unpublished JAR.

### Misconceptions to Avoid

- **`mvn clean` does not delete `~/.m2/repository`**: it cleans project output, not guaranteeing external consumption.
- **`mvn -U` does not mean bypassing every cached artifact**: use an empty repository when needing to prove first-time download.
- **`dependency:get -Dtransitive=false` only partially verifies**: it may fetch the main artifact without proving required transitive dependencies resolve and work.
- **Seeing `BUILD SUCCESS` is not enough**: if the consumer project does not actually reference the library's API, the build can still succeed while runtime paths remain insufficiently tested.
- **Having an `.asc` file is not equivalent to verified provenance**: signatures must be verified with a trusted key and matching file contents when the release workflow requires signature verification.
- **Reading an artifact from a staging/private repository differs from public Maven Central**: conclusions must record the exact repository that was tested.

## 8. Practice Exercise: Investigating a Release That Works on Author's Machine Yet Fails on CI

Suppose Team A develops `com.acme.payments:payment-sdk:2.1.0`. The publisher machine ran `mvn install` and another consumer project on the same machine passed tests. Later, a new deployment job running in independent CI fails:

```text
Could not find artifact
com.acme.payments:payment-sdk:jar:2.1.0
in central (https://repo.maven.apache.org/maven2)
```

The team checks and sees the public repository has directory `com/acme/payments/payment-sdk/2.0.9/`, yet does not yet see `2.1.0/`.

**Questions:**

1. Why could the consumer on the author's machine succeed even though Maven Central does not yet have `2.1.0`?
2. In this case, should the first check be fixing the Java API or checking publish status and GAV path?
3. After confirming `2.1.0` is publicly distributed, which tests must be run to be sure external users can download and use it?
4. If `2.1.0`'s POM references a private dependency that users do not have permission to access, what might happen?

**Solution Guide:**

1. `mvn install` placed `2.1.0` into the Maven local repository, so the same machine could resolve it without Central.
2. Check release status, GAV, and POM/JAR URLs of `2.1.0` on the target repository. The current error lies in the resolution step from Central; there is no basis yet to conclude the API is wrong.
3. Initialize an independent consumer project on a clean runner, using only Central and an empty local repository, then run `mvn verify`; the test must invoke the real API and inspect the dependency tree to confirm the selected version is `2.1.0`.
4. The POM may download yet transitive dependency resolution fails or runtime lacks needed classes. You must fix the published dependency configuration or distribution method per actual access scope; you cannot require users to have a private repository if the library is advertised for public consumption from Central.

## 9. Acceptance Criteria for the Consumption Verification Step

A short verification report can record:

| Item | Example Recorded Content |
| --- | --- |
| Release coordinate | `com.acme.payments:payment-sdk:2.1.0` (hypothetical scenario). |
| Source repository | Official Maven Central release URL. |
| Environment | Clean Linux runner, JDK 17, Maven version recorded in logs. |
| Local repository | Dedicated directory, empty before running. |
| Repository configuration | Explicitly controlled settings, not taken from publisher's machine. |
| Resolution result | POM and artifact downloaded successfully, dependency tree shows exact version. |
| Usage result | Consumer compiled, smoke test called API, and `mvn verify` succeeded. |
| Evidence | CI logs, consumer test commit, GAV, repository URL, and verification timestamp. |

If an item fails, report clearly which part has not been verified; avoid lumping distribution errors and compatibility errors into one vague message. When tests pass, the result proves **the tested version works in the recorded environment and scenario**. To support multiple JDKs, operating systems, or integration modes, expand the test matrix accordingly.

The key to this lesson is **separating the artifact-producing machine from the artifact-consuming machine**: a JVM release is trustworthy when an independent project can fetch the exact version from the intended repository, read its POM/dependencies, and execute the real API in a clean environment. That verification should be a step with clear evidence in the Maven Central publishing and CI/CD workflow.
