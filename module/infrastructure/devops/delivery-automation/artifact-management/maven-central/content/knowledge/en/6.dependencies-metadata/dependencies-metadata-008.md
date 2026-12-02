# Verifying Metadata with Independent Maven and Gradle Projects

A JVM library can build successfully, produce a JAR, and be accepted for release by Maven Central, yet users still encounter errors: Maven fails to pull all transitive dependencies, Gradle selects the wrong variant, an API fails to appear on the compile classpath, or the program crashes with `NoClassDefFoundError`. The root cause often lies in **the published artifact's metadata** or in how the consuming tool interprets metadata, rather than in the library source code sitting in the author's workspace.

In the **Dependencies and Metadata** chapter of module **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL**, this lesson guides verifying a release through **two completely independent consuming projects**: one Maven project and one Gradle project. This practice connects GAV identification, POM, Gradle Module Metadata, signatures, and release verification with CI/CD, helping JVM libraries be distributed with clear provenance and resolution behavior.

The goal is to answer with evidence: *Can someone without the library's source code, knowing only the coordinate and publishing repository, declare the dependency, compile, and run on both Maven and Gradle? Does the metadata actually publish exactly what the publisher intended?*

## 1. Why Must We Test with Independent Consumers?

Inside the library's own repository, a test might accidentally use classes from another module or dependencies already configured in the build. Maven `reactor`, Gradle `project(...)`, `includeBuild(...)`, `mavenLocal()`, caches, or manually copied JAR files can all make tests pass without proving that the artifact in Maven Central is usable.

Independent consuming projects need the following characteristics:

- Sit **outside** the publisher's multi-module build; must not declare `project` dependencies, composite builds, or relative paths to the library's source/JAR.
- Know only **the release GAV**, the permitted repository, and the public API to test.
- Download the POM/metadata and artifacts from where real users will download them. For publicly released versions, use Maven Central; for unreleased versions, use a staging/test repository with appropriate access, then **repeat the test after appearing on Central**.
- Use a defined JDK, Maven/Gradle Wrapper, and operating system to record results.
- Run checks for **dependency resolution**, **compiling calls to the API**, and **executing at least one behavior** of the library.
- Do not rely on `mavenLocal()` or an artifact `install`ed from the publishing project's source.

**A green build in the publisher's repository only shows that the code in that state can build.** Independent consumers help verify what was actually **distributed** and the dependencies the tools genuinely find.

~~~mermaid
flowchart LR
    A["Library source code"] --> B["Build & publication"]
    B --> C["Publishing repository"]
    C --> D["Independent Maven consumer"]
    C --> E["Independent Gradle consumer"]
    D --> F["Compare graph, API, runtime, and metadata"]
    E --> F
    F --> G["Confirm or fix publication"]
~~~

## 2. Scope of Metadata to Verify

A library release typically comprises several related files; they do not share the same role:

| Component | What Is It Used For? | Key Verification |
| --- | --- | --- |
| `groupId:artifactId:version` | Module and version identification (GAV) | Coordinate matches POM, documentation, declared dependency, and repository path |
| `artifactId-version.pom` | Maven metadata, dependencies, project info | Dependencies, scope, optional, exclusions, `dependencyManagement`, parent, license, SCM |
| `artifactId-version.jar` | Main binary of the Java library (if present) | Expected classes/APIs, bytecode, execution capability |
| `artifactId-version.module` | Gradle Module Metadata, if published | Variants, attributes, capabilities, dependency constraints, and per-variant dependencies |
| `-sources.jar`, `-javadoc.jar` | Supplementary artifacts for source code and documentation | Matching GAV, classifier, and content consistent with binary |
| `.asc` files or checksums, if present | Signature/integrity checks for each file | Signature matches file, public key verified; checksum cross-checked against proper source |
| `maven-metadata.xml` | Repository-level version/metadata path information | Version is listed; does not replace each version's POM |

**The POM is the center of interaction with Maven**, while Gradle can use **Gradle Module Metadata** when the release provides it and that metadata is recognized. Therefore, the two consumers can see different dependency rules while both behave faithfully according to the metadata they receive. One must inspect whether that difference was intentionally designed.

A POM with complete `name`, `description`, `url`, `licenses`, `developers`, and `scm` fields helps identify provenance, yet these fields are declared claims. Verify them by cross-checking repository paths/release tags and namespace verification policies; do not treat URLs or signatures present in the repository as absolute proof of quality.

## 3. Preparing a Runnable Verification Sample

### 3.1. Two Verification Levels

So learners can practice even before publishing their own library, we use a public artifact as a technical template:

~~~text
Sample GAV: org.apache.commons:commons-lang3:3.14.0
Sample API: org.apache.commons.lang3.StringUtils.isBlank(String)
Repository: Maven Central
Assumed JDK: 17
~~~

`3.14.0` is an **illustrative version for practice**, not advice choosing the newest or safest version. When verifying a self-published library, replace the GAV with the library's exact coordinate and replace the smoke test program with that library's actual API.

The workflow consists of two passes:

1. **Template pass:** run the Maven and Gradle projects with `commons-lang3` to confirm the consumer structure and tools work.
2. **Release pass:** swap in the GAV to verify, inspect the POM/`.module`, and invoke the promised public API. Form expectations about the dependency graph based on the publication design, then compare actual results.

The template running successfully does not certify another library will work; it merely rules out certain errors in the environment and verification project setup.

### 3.2. Directory Structure

Place the two test directories **outside the library's repository**; for example:

~~~text
verification-workspace/
├── verify-maven/
│   ├── pom.xml
│   └── src/main/java/verify/ConsumerSmoke.java
└── verify-gradle/
    ├── settings.gradle.kts
    ├── build.gradle.kts
    ├── gradlew                  # if Gradle Wrapper has been generated
    ├── gradlew.bat              # if Gradle Wrapper has been generated
    ├── gradle/wrapper/          # if Gradle Wrapper has been generated
    └── src/main/java/verify/ConsumerSmoke.java
~~~

Both consumers have their own build configurations. They can share the same smoke test code for a fairer comparison; do not share the publisher's build directory, local repository, or dependency substitution rules.

## 4. Independent Maven Project: Downloading Artifacts and Verifying the POM

### 4.1. File `verify-maven/pom.xml`

Create a small Maven project with default `jar` packaging. This project **consumes** the public library; the consumer's `groupId` does not need to match the library's `groupId`.

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>example.verification</groupId>
    <artifactId>verify-maven</artifactId>
    <version>1.0.0</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.14.0</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

This `dependency` declares no `scope`, so Maven uses `compile` by default. When verifying an actually published library, use the exact published version; do not use a version range or change versions while comparing results.

### 4.2. File `src/main/java/verify/ConsumerSmoke.java`

~~~java
package verify;

import org.apache.commons.lang3.StringUtils;

public final class ConsumerSmoke {
    public static void main(String[] args) {
        if (!StringUtils.isBlank("   ")) {
            throw new IllegalStateException("Unexpected behavior");
        }
        System.out.println("OK: resolved, compiled and executed");
    }
}
~~~

This snippet forces the compiler to resolve **the class supplied by the downloaded dependency**, then invokes an actual behavior at runtime. For a library under verification, update the `import`, method call, and output expectations to match the published API. Writing a test that only prints `OK` without calling the library misses the goal of API verification.

### 4.3. Running Maven and Reading Output

Execute inside `verify-maven/`:

~~~bash
mvn -version
mvn -B -ntp -Dmaven.repo.local=.m2-verification dependency:tree
mvn -B -ntp -Dmaven.repo.local=.m2-verification clean package dependency:copy-dependencies -DoutputDirectory=target/deps
~~~

`-B` enables batch mode, `-ntp` reduces progress output, and `-Dmaven.repo.local=.m2-verification` tells Maven to use a dedicated local repository inside the verification project. This limits the build from accidentally using an artifact already installed into the default local repository. It **does not completely disable** mirrors, proxies, or credentials from Maven's `settings.xml`; if you need to prove the download source URL, check effective settings and CI configuration as well.

After the package/copy step finishes, run the program on Linux/macOS:

~~~bash
java -cp "target/classes:target/deps/*" verify.ConsumerSmoke
~~~

On Windows PowerShell or CMD, separate the two classpath entries with a semicolon:

~~~powershell
java -cp "target/classes;target/deps/*" verify.ConsumerSmoke
~~~

Expected output:

~~~text
OK: resolved, compiled and executed
~~~

**Meaning of the steps:** `dependency:tree` shows the dependencies Maven resolved; `package` verifies classes compile; `dependency:copy-dependencies` collects resolved JARs so the smoke test can run; the `OK` result indicates the sample API works on the active runtime. If an error occurs, preserve the message and graph to identify the root-cause layer.

For libraries with important transitive dependencies, you can filter the dependency path:

~~~bash
mvn -B -ntp -Dmaven.repo.local=.m2-verification dependency:tree -Dincludes=org.apache.commons:commons-lang3
~~~

When analyzing conflict errors, always also run an **unfiltered** `dependency:tree` to see the full picture; a graph containing only the selected dependency can hide context about versions and scopes.

## 5. Independent Gradle Project: Verifying Both POM and Variants When Present

### 5.1. File `verify-gradle/settings.gradle.kts`

~~~kotlin
import org.gradle.api.initialization.resolve.RepositoriesMode

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        mavenCentral()
    }
}

rootProject.name = "verify-gradle"
~~~

This configuration sets Maven Central as the repository for project dependencies. `FAIL_ON_PROJECT_REPOS` makes the build fail if a build script or plugin attempts to add a project-level repository; thus the consumer cannot silently fetch artifacts from another source. This is a modern Gradle repository management rule; the project needs a Wrapper supporting the corresponding syntax.

The `pluginManagement.repositories` scope for the Plugin DSL is a separate scope. The example below uses Gradle's core `application` plugin so no external plugin needs to be downloaded; for third-party plugins, configure plugin repositories separately as needed.

### 5.2. File `verify-gradle/build.gradle.kts`

~~~kotlin
plugins {
    application
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")
}

application {
    mainClass.set("verify.ConsumerSmoke")
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
~~~

The Gradle project uses **the same GAV** as Maven. `implementation` supplies the dependency for compiling and running this module; the verification program does not depend on the library's source.

If the verification project does not yet have a Gradle Wrapper, you can generate the Wrapper using an organization-approved Gradle version and commit the scripts and `gradle-wrapper.properties` in the project. Using the Wrapper helps team members/CI pin the Gradle version during comparisons. The Java toolchain requires a discoverable JDK 17 or a configured provisioning mechanism; simply writing `toolchain` does not mean Gradle automatically downloads a JDK on every machine.

Copy the same `ConsumerSmoke.java` content from section 4.2 into `verify-gradle/src/main/java/verify/`.

### 5.3. Running and Reading the Dependency Graph

On Linux/macOS:

~~~bash
./gradlew --version
./gradlew --no-daemon --gradle-user-home .gradle-verification dependencies --configuration compileClasspath
./gradlew --no-daemon --gradle-user-home .gradle-verification dependencies --configuration runtimeClasspath
./gradlew --no-daemon --gradle-user-home .gradle-verification dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
./gradlew --no-daemon --gradle-user-home .gradle-verification clean run
~~~

On Windows, replace `./gradlew` with `.\gradlew.bat`. `--gradle-user-home .gradle-verification` creates an isolated Gradle cache/config area for the consumer, helping limit the influence of the default cache. It remains subject to environment variables, networking, init scripts, or host machine policies if those mechanisms apply; record the environment when investigating download sources.

`compileClasspath` shows what Gradle exposes to the compiler; `runtimeClasspath` shows dependencies serving application execution; `dependencyInsight` reveals the dependency path and why a version was selected. The `application` plugin's `run` task should print:

~~~text
OK: resolved, compiled and executed
~~~

If the Maven test succeeds yet Gradle fails, **there is not enough evidence to conclude Maven Central or Gradle has a bug**. Check whether Gradle selected Gradle Module Metadata or the POM, which variant was selected, the configuration name, and the runtime version. Conversely, green Gradle with red Maven can occur because the POM lacks a dependency that only Gradle-specific metadata declared.

## 6. Fetching and Reading Published Metadata

### 6.1. Retrieving the POM via Maven Path

With Maven Central and the `commons-lang3` sample, the path follows the rule:

~~~text
https://repo.maven.apache.org/maven2/
  org/apache/commons/commons-lang3/3.14.0/
    commons-lang3-3.14.0.pom
    commons-lang3-3.14.0.jar
~~~

The actual path is a continuous URL string. You can fetch the POM with:

~~~bash
curl -fLsS -o published.pom https://repo.maven.apache.org/maven2/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom
~~~

When checking your own release, replace the group with a `/`-separated path and replace artifact/version with the exact GAV. Inspect the content of **the POM downloaded from the repository**, because the POM generated at publish time can differ from the POM file in source or the Gradle build script.

In the POM, locate and understand these components:

| Field | Verification Question |
| --- | --- |
| `groupId`, `artifactId`, `version` | Does it match the published GAV and avoid unexpected overrides by parent values? |
| `packaging` | Is the main artifact type right: `jar`, `pom`, `war`, ...? |
| `dependencies` | Are dependencies intended as mandatory published with appropriate `version`/`scope`? |
| `optional` | Do dependencies needed only for optional features avoid being forcibly pulled into consumers? |
| `exclusions` | Are excluded dependencies accurately reflected during consumption? |
| `dependencyManagement` | Are managed dependencies/versions in the right role? Are there BOMs/parents to resolve? |
| `licenses`, `developers`, `scm`, `url` | Are identity, license, and source code information consistent with the release? |

To compare against how Maven actually understands the **consumer's** configuration, you can generate the effective POM:

~~~bash
mvn -B -ntp -Dmaven.repo.local=.m2-verification help:effective-pom -Doutput=effective-pom.xml
~~~

**The consumer's effective POM is not a copy of the library's POM.** It combines the consumer's own configuration, parent, dependency management, profiles, and relevant defaults. Read the *published POM* to evaluate what the publisher supplied, then read the *dependency tree/effective POM* to see the consumption outcome.

### 6.2. Gradle Module Metadata (`.module`)

A publication created with Gradle can provide a `.module` file containing richer semantic information than a Maven POM, such as:

- `apiElements` and `runtimeElements` **variants** (exact names and attributes depend on component/plugin).
- **Attributes** for usage, library type, target JVM version, or custom attributes.
- **Capabilities**, dependency constraints, and dependencies corresponding to each variant.
- Variant selection information for different scenarios; a multi-platform publication may need multiple variants.

**Not every module on Maven Central has a `.module`.** Many libraries published with Maven have only POM/JAR; Gradle can still consume them via the Maven POM model. When `.module` exists and is recognized by Gradle for use, Gradle's dependency graph can differ from Maven's graph because Maven does not fully express variant/capability attributes.

A POM published by Gradle may contain a marker indicating Gradle Module Metadata exists. Check **the actual files and how the tools resolve them**, rather than assuming that simply seeing a `.module` URL means Gradle used that exact data in every scenario.

### 6.3. Checking Sources, Javadoc, Signatures, and Checksums

If release policy requires sources/Javadoc, check:

~~~text
library-1.0.0.jar
library-1.0.0.pom
library-1.0.0-sources.jar
library-1.0.0-javadoc.jar
library-1.0.0.jar.asc       # example separate signature for the binary
library-1.0.0.pom.asc       # example separate signature for the POM
~~~

`sources` and `javadoc` are **classifiers** of supplementary artifacts; the `.asc` extension is **the signature of the corresponding file**, not a classifier to use as a dependency.

If OpenPGP signature verification is needed, you must have the signature file, original file, and public key **verified to belong to the right publisher**, for example syntax:

~~~bash
gpg --verify library-1.0.0.jar.asc library-1.0.0.jar
~~~

A valid signature message only confirms the relationship between the file and the key used; it does not prove the content has no vulnerabilities or that the key belongs to the right person unless key ownership has been verified. If the release uses another attestation or signing system, apply the exact tools and trust roots of that publishing workflow. Checking checksums detects files that do not match reference values, yet checksums fetched from the same untrusted source are not sufficient to prove provenance.

## 7. Comparing What Maven and Gradle Actually See

Once both consumers have downloaded the right version, compile a reproducible comparison table. This is a **template**; values must come from actual runs:

| Question | Maven Evidence | Gradle Evidence |
| --- | --- | --- |
| Did it resolve the right GAV? | `dependency:tree` output, isolated local repository | `dependencies`, `dependencyInsight` |
| Which dependencies are present at compile time? | `compile` classpath, `package` failure/success | `compileClasspath`, `classes`/`run` results |
| Which dependencies are needed at runtime? | `runtime` dependencies, smoke test result | `runtimeClasspath`, `run` result |
| How were conflicting versions chosen? | Dependency tree and dependency management | `dependencyInsight`, constraints/platforms/selection rules |
| Are POM/variants accurate? | Published POM and dependency tree | Published POM/`.module`, graph, and selected attributes |
| Are License/SCM/sources/signatures right? | Inspect files in repository and trust source | Same published file set; independent verification |
| Does the build work in a clean environment? | Maven with isolated local repository, CI logs | Gradle with isolated user home, CI logs |

### 7.1. Differences Due to Conflict Resolution Algorithms

Maven and Gradle do not use the same version selection rules in every case. For instance, Maven typically uses the **nearest definition** principle to arbitrate transitive dependencies with matching coordinates (along with tie-break rules and related `dependencyManagement`), whereas Gradle by default usually picks **the higher version** on version conflicts, unless constraints, platforms, forces, or other rules apply.

Therefore, if both consumers download different versions of the same transitive dependency, you need to:

1. Inspect the actual library release and the POM/`.module` each tool used.
2. Check whether either consumer has BOMs, constraints, exclusions, version catalogs, dependency management, or other rules.
3. Check whether the selected version meets API/runtime expectations.
4. Adjust the publication or consumption policy intentionally; do not merely patch the result by copying JARs onto the classpath.

**A discrepancy in dependency graphs is a signal to explain**, not automatic proof that metadata is wrong. However, if the library only runs when the consumer manually adds a dependency not mentioned in documentation, the publication may be missing crucial information or using an unsuitable declaration scope.

### 7.2. Maven `scope` and Gradle `api`/`implementation`

Some differences to understand before drawing conclusions:

| Concept | Role When Consumed |
| --- | --- |
| Maven `compile` | Default dependency used during compilation and usually carried along to consumers transitively |
| Maven `runtime` | Needed at runtime, normally does not appear on the compile classpath as a direct dependency |
| Maven `provided` | For dependencies supplied by the environment; does not travel along as a normal transitive runtime dependency |
| Maven `test` | Serves tests of the declaring module; does not propagate automatically to consumers |
| Maven `optional=true` | Prevents the dependency from being automatically carried along via standard Maven transitive paths |
| Gradle `api` of `java-library` | For dependencies appearing in the public API; can affect the consumer's compile classpath |
| Gradle `implementation` of `java-library` | For internal implementation; does not have the same requirement to expose on the compile API variant |
| Gradle `runtimeOnly` | Present at runtime, not used to compile consumer source code |

Mapping mechanisms from Gradle configurations to Maven POMs have limitations because POMs do not fully describe variants. If a library has a public API returning a class from another dependency, verify that consumers actually see that class at compile time **with both Maven and Gradle**. If the library only uses the dependency internally, ensure runtime still receives the needed dependency.

## 8. Cases Requiring Separate Testing

### 8.1. BOM and `dependencyManagement`

A Maven BOM has `packaging=pom`; it normally manages versions rather than supplying a JAR containing classes.

A Maven consumer can import the BOM:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.acme</groupId>
            <artifactId>platform-bom</artifactId>
            <version>1.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
<dependencies>
    <dependency>
        <groupId>com.acme</groupId>
        <artifactId>demo-library</artifactId>
    </dependency>
</dependencies>
~~~

A Gradle consumer can use:

~~~kotlin
dependencies {
    implementation(platform("com.acme:platform-bom:1.0.0"))
    implementation("com.acme:demo-library")
}
~~~

The `com.acme` coordinates in both examples are **hypothetical**; only run after a real BOM/library has been published with proper version management content. Inspect the BOM's POM and the version each tool resolves for `demo-library`. If users declare the BOM yet still must manually specify every version, verify whether the BOM actually manages the intended modules.

### 8.2. Optional Dependencies, Exclusions, and Optional Features

For example, a data-parsing library integrates `sql-driver` as an optional feature. If the consumer itself does not use the SQL integration, it should not be forced to download an unwanted driver. If the consumer enables that feature, it must additionally declare the mandatory artifacts per documentation.

Test two consumers: one using only the core API, one using the extended API. Inspect the dependency graph for each case and check for missing-class errors if only the documented required dependency is absent. Do not automatically judge `optional` as a bug; what matters is that metadata and documentation accurately describe how to use it.

`exclusions` can appear in a POM or consumer configuration to omit transitive dependencies. Every dependency exclusion needs justification and runtime testing; compilation passing does not guarantee the library never calls the excluded class on a rare branch.

### 8.3. Classifier, Packaging, and Variants

A publication can supply `-sources.jar`, `-javadoc.jar`, `-tests.jar`, or platform-specific JARs. When supplementary artifacts must be resolved, declare the right classifier and type/extension; do not infer that simply because a filename appears on Central, consumers will pick it automatically.

Similarly, a multi-variant module can use Gradle attributes/capabilities to select different artifacts. Maven does not read all Gradle-specific rules. For multi-platform or native libraries, verify behavior separately on each supported environment, rather than testing only a typical Java/JVM consumer.

### 8.4. Is the Published Artifact a POM or a JAR?

If a GAV points to a parent POM/BOM with `packaging=pom`, having no main `.jar` can be completely by design. If the publisher announced it as a directly usable Java library, an appropriate binary must exist and class imports must be tested. Read the **module role** before judging a filename as missing.

## 9. Avoiding False Conclusions from Caches and Repositories

Two configuration-independent consumers can still be affected by the host machine. Common sources of noise:

- Maven already has the artifact in `~/.m2/repository`; Gradle has the artifact in its default cache.
- Maven `settings.xml` configures an internal mirror; Gradle has init scripts, proxies, repository substitutions, or enterprise policies.
- Using `mavenLocal()`, `flatDir`, `files(...)`, or `includeBuild(...)` causes consumers to receive binaries different from those in Maven Central.
- Snapshot versions can change; version ranges/dynamic versions cause results to vary over time.
- Gradle and Maven use different JDKs, or each run happens on a different OS/CPU.
- CI has a warm cache and therefore fails to detect a removed artifact, missing metadata, or a temporarily unreachable repository.

Using an isolated local repository and Gradle user home as in the examples helps reduce part of cache impact, yet **does not guarantee isolating every source of influence**. When required to prove "artifact downloaded from Central," inspect actual repository configs and logs at an appropriate level while ensuring credentials are not leaked. If using an organization-approved mirror, record the mirror and sync policy; that is CI's actual distribution path.

An `--offline` run only proves the cache had enough data to run at that moment. In Gradle, `--refresh-dependencies` requests re-checking dependencies per cache/resolution mechanisms; it is not proof that Gradle always re-downloads every binary from scratch. To test actual downloadability, prefer a clean test environment with network access and approved repositories.

## 10. Reading Errors and Isolating Root Causes

| Symptom in Consumer | Possibility to Investigate | Next Check |
| --- | --- | --- |
| Maven reports POM/JAR not found | Wrong GAV, unreleased version, wrong repo URL, access rights, or mirror error | Cross-check files on repository, `settings.xml`, credentials, and GAV |
| Gradle reports `No matching variant` | Variant metadata/attributes do not satisfy consumer requirements | Inspect `.module`, variant attributes, JDK/platform, and Gradle version |
| Maven compiles, Gradle cannot find API class | Metadata for Gradle does not properly publish API dependency/variant | Compare compile classpath with POM and `.module`; check `api`/`implementation` |
| Gradle runs, Maven throws `NoClassDefFoundError` | POM missing runtime dependency or unsuitable scope/mapping | Read published POM and Maven dependency tree; test Maven consumer runtime |
| Both tools pick different dependency versions | Different conflict resolution, BOM/constraints, or metadata | Compare `dependency:tree`, `dependencyInsight`, and original metadata |
| Main JAR present yet imports fail | Missing class, wrong classifier, unexpected binary, or incompatible bytecode/JDK | Inspect API, JAR contents, and JDK used |
| Sources/Javadoc download yet don't match JAR | Build attached wrong classifier or version | Cross-check packages, API, commit/tag, and artifact build process |
| `.asc` signature invalid | File altered, wrong signature, or wrong key used | Verify each file/signature pair and signing key identity |
| Local succeeds yet CI fails | Different caches, proxies, secrets, JDK, OS, mirrors, namespace rights | Capture environment and retry on clean CI |

To avoid fixing the wrong place, start from **the specific symptom**: resolution errors belong to repository/GAV; compile errors belong to API/compile classpath; runtime errors usually belong to runtime dependencies or library behavior; Gradle-specific metadata errors require inspecting variants and attributes. For an error appearing after a version bump, compare both the previous version and the new version in the same consumer.

## 11. Automating Verification in CI/CD

A release verification pipeline should have clear inputs:

~~~text
RELEASE_GAV         = groupId:artifactId:version
EXPECTED_REPOSITORY = Maven Central or authorized test repository
MAVEN_VERSION       = Maven version used in the job
GRADLE_VERSION      = version from Gradle Wrapper
JAVA_VERSION        = target JDK, e.g., 17
EXPECTED_API        = minimum class/behavior required to work
~~~

Suggested workflow:

1. **After creating a test release:** if a test repository accessible to consumers exists, run both independent projects to detect missing POM dependencies or wrong variants early. Use only valid URLs/credentials for the active workflow; do not assume a public staging endpoint exists.
2. **After releasing to Maven Central:** re-run against the public repository, confirming exact GAV/version and published files; do not rely solely on pre-publish test results.
3. **Run from a clean environment or isolated cache:** record Maven/Gradle/JDK, repository, and OS; do not place credentials in source or logs.
4. **Retain evidence:** Maven graph, Gradle compile/runtime graphs, compile/run outputs, inspected POM/`.module`, and checksums/signatures if policy requires.
5. **Block or flag the release:** if independent consumers fail to resolve critical dependencies, fail to compile the API, or encounter runtime errors, log a blocker before announcing the release is ready for users.

Example verification command sequence on Linux/macOS when both consumers and Gradle Wrapper already exist:

~~~bash
cd verify-maven
mvn -B -ntp -Dmaven.repo.local=.m2-verification clean package dependency:copy-dependencies -DoutputDirectory=target/deps
java -cp "target/classes:target/deps/*" verify.ConsumerSmoke

cd ../verify-gradle
./gradlew --no-daemon --gradle-user-home .gradle-verification clean run
./gradlew --no-daemon --gradle-user-home .gradle-verification dependencies --configuration runtimeClasspath
~~~

This example is a **smoke test step**; a real pipeline should add archiving dependency graphs, testing key public APIs, checking licenses and security per organizational policy, verifying signatures/provenance, and covering the supported JDK/platform matrix.

Important note: in many publishing systems, release artifacts published to Central are considered immutable. If incorrect metadata is discovered after release, the solution is usually to **fix the publishing configuration and release a new version**, rather than assuming old artifacts can be directly overwritten. Follow the policies of Maven Central and the publishing tool in use.

## 12. Practice Exercise with Clear Acceptance Criteria

**Prompt:** A team releases a JVM library `com.acme:demo-library:1.0.0` (**hypothetical** coordinate) and claims users can use it with Java 17, Maven, and Gradle; the library uses a dependency at runtime yet does not want consumers to declare that dependency manually.

Execution:

1. Create **two projects outside the library repository** as in section 3, first running the `commons-lang3` smoke test to verify the environment.
2. Replace the sample GAV with the real release GAV and update `ConsumerSmoke.java` to call the public API per library documentation. Record versions, JDK, OS, repository, and test timestamp.
3. Fetch the published POM; inspect GAV, `packaging`, `dependencies`, `scope`, `optional`, exclusions, and license/SCM info.
4. If `.module` exists, inspect variants and dependencies for compile/runtime. Compare differences against the POM.
5. Run Maven `dependency:tree`, package, and runtime smoke test; run Gradle `dependencies`, `dependencyInsight`, and `run`.
6. Prove the runtime dependency actually enters the classpath via metadata, without copying JARs or re-declaring a dependency missing due to a publication bug.
7. If results differ, write a hypothesis and test exactly one configuration change at a time; record the cause and fix at publication or consumer.
8. Summarize the results table and decide whether the release can be announced as promised.

Results template:

| Check | Maven | Gradle | Evidence |
| --- | --- | --- | --- |
| Resolves exact GAV and repository | PASS/FAIL | PASS/FAIL | GAV, verified source URL, logs |
| Metadata expresses dependencies accurately | PASS/FAIL | PASS/FAIL | POM, `.module`, graphs |
| Public API compiles | PASS/FAIL | PASS/FAIL | Compiler output |
| Smoke test behavior executes | PASS/FAIL | PASS/FAIL | Exit code and output |
| Runtime dependency automatically pulled in | PASS/FAIL | PASS/FAIL | Runtime classpath |
| License/SCM/signatures per requirements | PASS/FAIL/N/A | PASS/FAIL/N/A | Files and trust-source cross-check |

**Acceptance criteria:** Both consumers download from an authorized repository, use the same version, compile and run the published API; metadata is consistent with how real users consume it; Maven/Gradle differences are explained and cause no failures within the committed support scope.

## 13. Self-Check Questions

**Question 1.** Why is testing with `project(":library")` inside the same Gradle multi-project build insufficient to verify a release to Central?

**Answer:** Because the build directly uses workspace module outputs, potentially bypassing the published version's POM, artifacts, repository, and metadata. An independent consumer declaring the release GAV is needed.

**Question 2.** The Maven consumer runs successfully yet the Gradle consumer reports `No matching variant`. What should be inspected first?

**Answer:** Compare the library version, Gradle Module Metadata if present, attributes/variants, and the consumer's configuration along with Gradle/JDK versions. This case can happen when Gradle metadata provides constraints that a Maven POM cannot express.

**Question 3.** `dependency:tree` shows a transitive JAR is absent, yet the program still compiles. Can we confirm the release is valid?

**Answer:** Not yet. You must determine whether that JAR is needed at runtime or on another functional branch, then run a smoke test exercising that exact branch. The compiler does not necessarily load every dependency used only at execution time.

**Question 4.** Does `--refresh-dependencies` prove Gradle freshly downloaded every JAR from Maven Central?

**Answer:** No. It requests re-checking dependencies according to cache/resolution mechanisms and can reuse unchanged artifacts. A clean environment or isolated cache, real repository inspection, and logs are needed for proper evidence.

**Question 5.** A library uses `packaging=pom` and has no `artifactId-version.jar`. Is it a broken release?

**Answer:** Not necessarily. It could be a BOM or parent POM. Cross-check the artifact's role and how consumers are instructed to declare it, rather than assuming every GAV provides a JAR.

**Question 6.** If a POM declares license info and has valid signatures, can runtime and transitive dependency checks be skipped?

**Answer:** No. Metadata and signatures serve identification, resolution, and integrity/signer verification; they do not confirm API behavior, runtime compatibility, or safety of the entire dependency graph.

---

**Operating principle:** Verifying a JVM publication must start from **the exact artifact consumers receive**. One independent Maven project and one independent Gradle project, sharing the same GAV, API expectations, and recorded environment, will expose discrepancies in the POM, Gradle Module Metadata, dependencies, and runtime that the library's internal tests may miss.
