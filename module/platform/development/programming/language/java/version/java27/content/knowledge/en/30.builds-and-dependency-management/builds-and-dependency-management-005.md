# Locking Versions, Verifying Artifacts, and Creating Reproducible Builds

In a **Java 27** project, the exact same source commit can sometimes produce two different JARs: a developer's machine uses a newer library than CI, a *transitive dependency* changes, a plugin auto-upgrades its version, or the JAR embeds different packaging timestamps. That makes bugs hard to reproduce, makes it difficult to confirm a released artifact truly came from approved sources, and complicates investigating *software supply chain* incidents.

Three foundational measures must be combined:

1. **Version pinning/locking**: pinpointing the exact versions of tools and resolved dependencies.
2. **Artifact verification**: checking that the bytes of a JAR, plugin, or tool distribution match trusted checksums/signatures.
3. **Reproducible builds**: given the same source, environment, and build instructions, producing artifacts with **identical bytes**, not just equivalent runtime behavior.

In Java 27, both **Gradle** and **Maven** provide mechanisms to work toward this goal, though they **do not share the same lockfile and verification model**. This lesson belongs to the **Builds and Dependency Management** chapter and focuses on current configurations, controlled upgrade workflows, and verification via concrete outputs. It does not rely on outdated practices such as selecting "latest" for releases or publishing modified contents under the same version.

## 1. Distinguishing Three Layers of Assurance

Suppose source code declares the library `example:codec:1.4.0`.

- **Pin version:** request release `1.4.0` instead of `1.+`.
- **Lock dependency graph:** record that during resolution, `codec` also uses `example:core:2.1.7` and other specific versions.
- **Verify checksum:** verify that the downloaded `codec-1.4.0.jar` has a SHA-256 matching an approved value.
- **Reproducible output:** two independent environments build `app.jar` with identical bytes using the same source and fixed inputs.

| Question | Pin/Lock Version | Verify Artifact | Reproducible Output |
|---|---|---|---|
| Today and next week choose the same module version? | Yes, if applied thoroughly | Not its primary purpose | Needed as a prerequisite |
| Same version yet altered JAR bytes detected? | **Not necessarily** | Yes, if checksums/signatures are trusted and cover the artifact | Can detect different output, though not pinpoint why |
| What if the build embeds current timestamps? | Not addressed | Can still verify dependencies | May not be reproducible |
| What if plugins and JDK versions differ? | Must lock **toolchains/plugins too** | Can verify plugins/distributions | Output may change |
| Do two identical JARs prove the code is safe? | No | No | **No** |

**Locking a version name does not lock bytes.** A repository can serve different content for the same `group:artifact:version` coordinates if an artifact is overwritten or distribution infrastructure is compromised.

**A checksum alone does not prove origin.** A SHA-256 hash fetched from the same compromised server as the JAR only proves the two values served by that server match. Expected hashes must come from an **independent trusted source**, or be vetted and stored in an internal repository.

**Bit-for-bit reproducibility does not prove safety.** It allows others to rebuild and cross-check results, yet malicious source code can also yield reproducible output.

## 2. Sources That Cause Builds to Change Over Time

A real build consumes far more inputs than source files alone:

```mermaid
flowchart TD
    A["Source commit + build configuration"] --> F["Gradle / Maven"]
    B["JDK compiler + toolchain"] --> F
    C["Build tool + plugins"] --> F
    D["Dependencies + transitive graph"] --> F
    E["Repository metadata / artifact bytes"] --> F
    G["OS, locale, timezone, filesystem"] --> F
    H["Generated source, env vars, timestamp"] --> F
    F --> I["Class files + resources"]
    I --> J["JAR / WAR / distribution"]
    J --> K["SHA-256 of final artifact"]
```

Examples of inputs causing drift:

| Source | Common Issue | Mitigation |
|---|---|---|
| JDK version | Different compiler/runtime | Pin JDK 27 toolchain and accepted distribution |
| Gradle/Maven version | Different plugin lifecycle and packaging | Use Wrapper with a specific version |
| Direct dependencies | `latest.release`, `1.+`, or dynamic version ranges | Fixed versions and/or dependency locking |
| Transitive dependencies | Conflicts or newer versions selected | Lock graph; Maven version management/BOMs and inspect tree |
| Plugins | Undeclared plugin versions | Pin plugin versions or use a controlled parent build |
| Artifacts | Same coordinates, changed bytes | SHA-256/signatures and immutable repositories |
| Archive entries | Timestamps, file order, file permissions | Reproducible archives |
| Code generation | Timestamps, random UUIDs, hash map iteration order | Controlled inputs; deterministic generation |
| Environment | Locale, timezone, machine paths, encoding | Normalize or strip from outputs |
| CI | Pipeline downloads fresh scripts/libraries at build time | Pin actions/tools/images/digests; minimize network inputs |

Treat build reproducibility as a **contract among source, build tool, dependency graph, input bytes, and output-creation environment**.

## 3. Dynamic Versions, Changing Modules, and Transitive Dependencies

### Dynamic Versions

Gradle example:

```kotlin
dependencies {
    // Do not use in release builds lacking a lock mechanism:
    implementation("org.example:client:2.+")
    implementation("org.example:codec:latest.release")
}
```

Every time Gradle resolves dependencies, results can change if a repository publishes a new release. Version ranges in Maven can similarly let the resolver pick different versions over time.

### Changing Modules: Same Coordinates, Changing Content

Example:

```text
org.example:client:2.0-SNAPSHOT
```

Maven SNAPSHOT is a common example of a **changing dependency**. Today and tomorrow the coordinates stay identical while the artifact can be republished. **Gradle dependency locking does not solve byte changes**: Gradle itself warns against using locking as a workaround for SNAPSHOT/changing modules.

For release builds, prefer immutable released dependency versions with a managed promotion workflow.

### Transitive Dependencies

```text
app
 ├── library-A:1.0
 │    └── core:2.1
 └── library-B:3.0
      └── core:2.2
```

The application only declares A and B, yet the runtime classpath also depends on how Maven/Gradle selects the version of `core`.

- Gradle uses *conflict resolution* and version constraints.
- Maven uses dependency mediation, typically preferring **nearest definition** and breaking ties by declaration order.
- BOMs or dependency management help manage a coordinated version set, though how they apply must be understood.
- A `gradle.lockfile` records the **resolved versions** for locked configurations.

Do not conclude `implementation("group:lib:1.0")` has frozen the entire dependency tree merely because it specifies a concrete version.

## 4. Locking Both JDK 27 and Build Tools

Java 27 is both a **compilation target** and potentially the **JDK running the build tool**. These two roles are distinct:

- **JDK running Gradle/Maven:** the JVM launching the build process and plugins.
- **Compiler/toolchain JDK:** the actual `javac` creating class files.
- **Release target:** `--release 27` specifies Java 27 as the source/API/class-file target.

With Gradle, use **Java Toolchains**:

```kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(27))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(27)
    options.encoding = "UTF-8"
}
```

This is a `build.gradle.kts` snippet for a project using the Java plugin; `JavaCompile` is Gradle's task type. The toolchain tells Gradle to pick an appropriate JDK; `options.release` directs the compiler to target Java 27's API/class-file level.

**Version requirement:** per Gradle's current compatibility matrix, **Gradle 9.8.0 and later** support Java 27 for running Gradle; therefore pin an appropriate recent Gradle release (e.g., in the 9.8+ branch), rather than picking an old Gradle just because JDK 27 is installed locally.

A Java toolchain **does not guarantee identical vendor, patch level, and binary files** across machines. If strict byte-for-byte identity is required, also control the JDK distribution source, patch build, architecture, image digest, and compiler flags; vendor/implementation can be specified in toolchain configuration where appropriate.

In Maven 3, typically declare:

```xml
<properties>
  <maven.compiler.release>27</maven.compiler.release>
  <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
```

Maven must invoke a compiler supporting target `27` or have a matching toolchain configured. `--release 27` cannot make an older `javac` understand JDK 27 features.

## 5. Pinning the Gradle Wrapper and Verifying the Distribution

The **Gradle Wrapper** comprises the `gradlew`/`gradlew.bat` scripts, `gradle/wrapper/gradle-wrapper.jar`, and `gradle/wrapper/gradle-wrapper.properties`. Check them into version control so local and CI builds use the exact same Gradle distribution.

Example `gradle/wrapper/gradle-wrapper.properties`:

```properties
distributionUrl=https\://services.gradle.org/distributions/gradle-9.8.0-bin.zip
distributionSha256Sum=REPLACE_WITH_OFFICIAL_SHA256_OF_EXACT_ZIP
```

**This is a configuration template:** `REPLACE_WITH_OFFICIAL_SHA256_OF_EXACT_ZIP` must be replaced with the **real 64 hex characters** obtained from the official checksum page or a trusted source. Never copy placeholders into a real build. If using a different Gradle version, update both the URL and checksum together.

Important notes:

1. Use a **fixed version**, never `latest`, `nightly`, or floating aliases in release builds.
2. `distributionSha256Sum` verifies the **distribution ZIP** downloaded by the wrapper; this check primarily runs when the distribution is not yet cached/verified.
3. **The Wrapper JAR itself is executable bootstrap code**. Verify the checksum of `gradle-wrapper.jar` when upgrading the wrapper, not only the ZIP it downloads.
4. Review changes to `distributionUrl`, mirror URLs, scripts, and the wrapper JAR during code reviews.
5. Obtain checksums from a trusted source **independent of the artifact just downloaded**.

Example launching builds via the wrapper:

```shell
./gradlew --version
./gradlew clean build
```

On Windows PowerShell, typically invoke `.\gradlew.bat --version` and `.\gradlew.bat clean build`.

**Pinning a URL alone is not verification.** If download infrastructure serves an altered ZIP at the same URL, SHA-256 verification detects it provided the expected hash was properly established.

## 6. Gradle Dependency Locking: Locking the Entire Transitive Graph

Gradle provides current **dependency locking**. In `build.gradle.kts`:

```kotlin
dependencyLocking {
    lockAllConfigurations()
}
```

Then, from the project using the Gradle Wrapper:

```shell
./gradlew dependencies --write-locks
```

When **resolvable configurations** are resolved, Gradle writes the selected versions into the project's `gradle.lockfile`. This file should be **committed to version control** alongside the build scripts.

Partial illustrative lockfile structure (not a complete project-ready file):

```text
# Generated lock state, illustrative example.
org.slf4j:slf4j-api:2.0.17=compileClasspath,runtimeClasspath
empty=annotationProcessor
```

From that point on, Gradle checks the resolution state of locked configurations against the lockfile rather than silently accepting a new dependency graph without updating lock state.

### Locks Only Cover Configurations Actually Resolved

Running `./gradlew dependencies --write-locks` from the root of a multi-project build may only resolve configurations of the selected project. It **does not automatically guarantee** every configuration across all subprojects, plugin tasks, build logic, and included builds is locked.

For multi-module projects, make sure all configurations used by `compileJava`, `compileTestJava`, runtime, and annotation processing are covered; run the relevant build tasks with `--write-locks` or a dedicated resolve task designed per Gradle documentation.

`lockAllConfigurations()` is a project-level setting. It **does not imply** every plugin classpath or buildscript classpath is locked: configure those classpaths separately where supported by Gradle. **Dependency verification** in the next section also covers plugin artifacts managed by the resolution engine.

### Strict Lock Mode for CI

After generating and reviewing the lockfile, you can enable:

```kotlin
dependencyLocking {
    lockAllConfigurations()
    lockMode = LockMode.STRICT
}
```

`LockMode.STRICT` fails the build if any locking-enabled configuration **lacks lock state**, catching newly introduced unrecorded configurations. When initializing for the first time, proactively run `--write-locks` before requiring CI to enforce full locking.

### Intentional Updates

```shell
# Update and write lock state for configurations resolved during this run.
./gradlew dependencies --write-locks

# Allow updating specific selected modules:
./gradlew dependencies --update-locks org.slf4j:slf4j-api
```

`--update-locks` can also change additional modules due to dependency resolution rules, so **review the entire diff** of the lockfile. Never blindly accept every new version without running tests or checking security advisories.

**A lockfile is not a checksum file.** If an artifact at locked coordinates changes its bytes, use **dependency verification** to guard integrity.

## 7. Version Catalogs Differ from Dependency Lockfiles

Gradle lets you centralize versions via `gradle/libs.versions.toml`:

```toml
[versions]
slf4j = "2.0.17"

[libraries]
slf4j-api = { module = "org.slf4j:slf4j-api", version.ref = "slf4j" }
```

In `build.gradle.kts`:

```kotlin
dependencies {
    implementation(libs.slf4j.api)
}
```

Version catalogs improve **readability and reuse of version declarations**, yet are not an absolute version-enforcement mechanism. Gradle can still select a different version due to conflict resolution or constraints.

Comparison table:

| Gradle Mechanism | Role |
|---|---|
| `libs.versions.toml` | Centralized version references and dependency aliases |
| `version { strictly("...") }` | Constrains exact versions or strict ranges |
| `dependencyLocking` + `gradle.lockfile` | Records/enforces resolved graph versions |
| `gradle/verification-metadata.xml` | Verifies artifact checksums/PGP signatures |
| Gradle Wrapper + checksum | Pins and verifies the Gradle distribution ZIP |
| Java toolchain | Selects the appropriate compiler/JDK |

Do not treat a `version catalog` as a replacement for a lockfile, nor treat a lockfile as a replacement for verification metadata.

## 8. Gradle Dependency Verification: SHA-256 and PGP Signatures

Gradle supports **dependency verification** via `gradle/verification-metadata.xml`. This mechanism verifies checksums and signatures for dependencies and plugin artifacts resolved by Gradle.

Generate SHA-256 verification metadata from an environment with trusted, reviewable dependencies:

```shell
./gradlew --write-verification-metadata sha256 build
```

Or generate both checksums **and** PGP signatures when matching signatures exist:

```shell
./gradlew --write-verification-metadata sha256,pgp build
```

The generated metadata resides at:

```text
gradle/verification-metadata.xml
```

**Do not invent checksums manually.** Gradle can download artifacts and compute hashes during bootstrapping, though the generated values only reflect **the bytes downloaded**. Inspect where artifacts came from, verify releases, trusted keys/signatures, and review the diff before committing.

When verification metadata exists, Gradle checks artifacts on subsequent builds. In **strict** mode (default), a checksum mismatch or missing metadata fails the build.

### XML Structure Example — Not a Real Hash

```xml
<verification-metadata
    xmlns="https://schema.gradle.org/dependency-verification">
  <configuration>
    <verify-metadata>true</verify-metadata>
    <verify-signatures>false</verify-signatures>
  </configuration>
  <components>
    <component group="org.example" name="codec" version="1.4.0">
      <artifact name="codec-1.4.0.jar">
        <!-- Real value must be 64 verified hex characters. -->
        <sha256 value="REPLACE_WITH_TRUSTED_64_HEX_CHECKSUM"/>
      </artifact>
    </component>
  </components>
</verification-metadata>
```

This is a **structural explanation template**, not a usable file as-is. Let Gradle generate valid metadata and review it; never paste placeholders as real checksums.

### Checksums and PGP Answer Different Questions

- **SHA-256**: "Do the downloaded bytes match an approved hash?"
- **PGP signature**: "Does the artifact carry a valid signature from a **trusted key**?"

A signature confers no real trust if you simply download any public key from the same unverified source and trust it immediately. Verify key fingerprints and key origins according to organization policy.

When a dependency lacks a signature, checksums verified from a trusted source remain valuable. When both signatures and checksums exist, Gradle can use both per configuration, yet trusting **the right keys** remains a critical reviewer decision.

### Do Not Disable Verification to "Fix CI"

```shell
# Example command NOT to use as a long-term release workaround:
./gradlew build --dependency-verification=off
```

If verification fails, first identify the cause: a newly added dependency missing metadata, a repository serving altered artifacts, a mistyped hash, a new plugin version, or a supply-chain incident. Only update metadata after **inspecting the artifact origin** and getting review sign-off.

`SNAPSHOT` and changing dependencies can alter contents over time, causing checksums to fail even when versions stay constant. That does not mean verification is "wrong": it exposes non-immutable build inputs. Release builds should avoid changing bytes under identical coordinates.

## 9. Gradle Kotlin DSL Template for a Java 27 Project

Suppose a small project has one stable released dependency. Below is an illustrative configuration usable as a starting point once Gradle Wrapper 9.8+ and JDK 27 are present.

File `settings.gradle.kts`:

```kotlin
import org.gradle.api.initialization.resolve.RepositoriesMode

rootProject.name = "java27-reproducible-demo"

dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS
    repositories {
        mavenCentral()
    }
}
```

File `build.gradle.kts`:

```kotlin
plugins {
    java
}

group = "demo"
version = "1.0.0"

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(27))
    }
}

dependencies {
    implementation("org.slf4j:slf4j-api:2.0.17")
}

dependencyLocking {
    lockAllConfigurations()
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(27)
    options.encoding = "UTF-8"
}
```

Version `2.0.17` is merely an example of **pinning a concrete release**, not a recommendation for the latest SLF4J release or security update policy. Before real deployment, pick a project-appropriate version and check current advisories.

In Gradle **9 and later**, standard archive tasks such as JAR/ZIP/TAR are **reproducible by default** with respect to file ordering and timestamps inside archives. To state intent explicitly in build logic or support a chosen compatible Gradle version, you can configure:

```kotlin
tasks.withType<org.gradle.api.tasks.bundling.AbstractArchiveTask>()
    .configureEach {
        isPreserveFileTimestamps = false
        isReproducibleFileOrder = true
    }
```

These flags do not eliminate every source of non-determinism: if a generated source embeds `Instant.now()`, two builds will still differ. Additionally, Gradle 9 fixes file permissions in archives by default; when releasing across OSes, inspect custom packaging tasks and generated metadata.

Initial setup workflow:

```shell
# 1. Verify actual Gradle/JDK (via Wrapper).
./gradlew --version

# 2. Generate lock state for resolved configurations.
./gradlew build --write-locks

# 3. Bootstrap verification metadata after vetting sources.
./gradlew --write-verification-metadata sha256 build

# 4. Review then commit: build scripts, Wrapper, lockfile, verification XML.
# 5. Normal CI runs do not pass --write-locks.
./gradlew clean build
```

If the project has subprojects, test configurations, or plugin-specific configurations not resolved in steps 2/3, add steps covering them. Do not call the workflow complete based on one small build command if actual release tasks exist.

## 10. Maven: dependencyManagement, BOMs, and Plugin Versions

Maven constructs the dependency graph from POMs, parent POMs, BOMs, transitive dependencies, and its mediation algorithm. To minimize drift:

- Declare **concrete versions** for release dependencies, avoiding dynamic version ranges when reproducibility is desired.
- Manage version sets via **`dependencyManagement`** or a version-pinned BOM.
- Pin **plugin versions** in `build/plugins` or a parent POM's `pluginManagement`, rather than relying on defaults that may vary across Maven versions.
- Use the Maven Wrapper to fix the Maven version launched locally and on CI.
- Inspect the resolved dependency tree and conflicting versions.

### dependencyManagement Does Not Add Dependencies Automatically

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>org.slf4j</groupId>
      <artifactId>slf4j-api</artifactId>
      <version>2.0.17</version>
    </dependency>
  </dependencies>
</dependencyManagement>

<dependencies>
  <dependency>
    <groupId>org.slf4j</groupId>
    <artifactId>slf4j-api</artifactId>
  </dependency>
</dependencies>
```

`dependencyManagement` supplies the managed version if the dependency appears in the graph. It **does not create a dependency** if no declaration or transitive path brings it into the graph.

### BOM

A BOM is a POM publishing a set of dependency versions that can be imported:

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>org.example</groupId>
      <artifactId>example-bom</artifactId>
      <version>4.2.0</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>
```

The coordinates `org.example:example-bom:4.2.0` **are only an architectural placeholder**, with no promise that this artifact exists. In real projects, use a released, vetted BOM.

Maven BOM/version management **is not itself a lockfile recording all resolved versions** like `gradle.lockfile`. When a snapshot of the entire resolved graph is needed in a Maven release pipeline, add steps to inspect/store the dependency tree or an organization-approved locking solution; do not assume importing a BOM has frozen every dependency and plugin.

## 11. Maven 3 POM Example: Pinning Compiler, Plugins, and Output Timestamp

The example below targets **current Maven 3** with a JDK 27 compiler. It focuses on essential plugins and one simple dependency, without claiming to list **every** lifecycle plugin in a large project.

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="
           http://maven.apache.org/POM/4.0.0
           https://maven.apache.org/xsd/maven-4.0.0.xsd">

  <modelVersion>4.0.0</modelVersion>
  <groupId>demo</groupId>
  <artifactId>java27-reproducible-demo</artifactId>
  <version>1.0.0</version>

  <properties>
    <maven.compiler.release>27</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    <project.reporting.outputEncoding>UTF-8</project.reporting.outputEncoding>

    <!-- Fixed timestamp; replace with the value agreed for the release. -->
    <project.build.outputTimestamp>2026-11-27T00:00:00Z</project.build.outputTimestamp>
  </properties>

  <dependencies>
    <dependency>
      <groupId>org.slf4j</groupId>
      <artifactId>slf4j-api</artifactId>
      <version>2.0.17</version>
    </dependency>
  </dependencies>

  <build>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.15.0</version>
      </plugin>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-resources-plugin</artifactId>
        <version>3.5.0</version>
      </plugin>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-jar-plugin</artifactId>
        <version>3.5.0</version>
      </plugin>
    </plugins>
  </build>
</project>
```

Plugin versions in the example are **specific released versions documented by Maven**; verify compatibility with your project's Maven version when applying. A production library POM also needs to consider test, source/javadoc, clean/install/deploy, assembly/shade, and profile plugins; their versions are also **build inputs**.

One current change to note: per Maven documentation, starting in **Maven 3.10.0** and **Maven 4.0.0-beta-5**, reproducible build mode is enabled by default where supported by Maven/plugins. Even so, declaring `project.build.outputTimestamp` remains useful to pin **a specific release timestamp**, and plugins lacking reproducible output support can still cause JARs to vary.

For a Maven 4 project using Compiler Plugin 4.x, the source/target configuration model differs from Maven 3/plugin 3.x. Do not copy Maven 3 configurations into every Maven 4 project without checking the documentation for the exact plugin version and POM model in use.

## 12. Maven Enforcer: Blocking SNAPSHOTs and Floating Plugin Versions

**Maven Enforcer Plugin** lets you enforce build consistency rules, such as:

- `requireReleaseDeps`: rejects SNAPSHOT dependencies within the configured scope.
- `requirePluginVersions`: requires plugin versions to be declared, with options to check lifecycle plugins.
- `dependencyConvergence`: detects multiple dependency paths requesting different versions of the same module.
- `requireJavaVersion` and `requireMavenVersion`: checks toolchain/runtime against project policy.

Example configuration of an execution running in the `validate` phase:

```xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-enforcer-plugin</artifactId>
  <version>3.6.3</version>
  <executions>
    <execution>
      <id>dependency-policy</id>
      <goals>
        <goal>enforce</goal>
      </goals>
      <configuration>
        <rules>
          <requireReleaseDeps>
            <onlyWhenRelease>true</onlyWhenRelease>
          </requireReleaseDeps>
          <dependencyConvergence/>
        </rules>
      </configuration>
    </execution>
  </executions>
</plugin>
```

The snippet above is a **plugin fragment**, placed inside `build/plugins` of an appropriate POM. `onlyWhenRelease=true` means the SNAPSHOT rule is checked only when the project has a release version not ending in `-SNAPSHOT`; if snapshots must be forbidden in **every** build, choose a different policy.

To enforce plugin versions strictly, add `requirePluginVersions` and pin lifecycle plugins per the rule's requirements. If enabling the rule reveals missing versions for `clean`, `test`, `deploy`, `site`, or other lifecycle plugins, the build can **fail intentionally**. That is an opportunity to complete version management, not a reason to disable the rule indiscriminately.

**Important:** `dependencyConvergence` checks **version convergence across the dependency graph**; it does not verify SHA-256 hashes or prove the absence of security vulnerabilities. A dependency tree with a single selected version does not guarantee behavioral compatibility across all libraries.

## 13. Maven Wrapper and Verifying the Downloaded Maven Distribution

Maven Wrapper provides `mvnw` and `mvnw.cmd` scripts to use a chosen Maven distribution rather than relying on a globally pre-installed `mvn` command.

File `.mvn/wrapper/maven-wrapper.properties` can contain:

```properties
distributionUrl=https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.10.2/apache-maven-3.10.2-bin.zip
distributionSha256Sum=REPLACE_WITH_TRUSTED_MAVEN_DISTRIBUTION_SHA256
```

The URL and version above **illustrate pinning configuration**; verify the existence and download source of the chosen Maven release before use. `distributionSha256Sum` is a placeholder that must be replaced with a real independently verified hash.

Depending on the wrapper type used, `maven-wrapper.jar` may exist. Maven Wrapper also supports the `wrapperSha256Sum` property to verify this bootstrap JAR when the wrapper mechanism uses it. `only-script` wrappers do not use `maven-wrapper.jar`; do not add JAR configuration if that wrapper type has no JAR.

Verify the actual version with:

```shell
./mvnw -version
./mvnw -B -ntp clean verify
```

On Windows use `mvnw.cmd` accordingly.

Still confirm Java in `./mvnw -version` output: **Maven Wrapper pins Maven, not the exact JDK**. Java version and the JDK compiler must be controlled via CI images/toolchains/processes.

## 14. Inspecting the Maven Dependency Tree After Resolution

In Maven, view the actual graph:

```shell
./mvnw dependency:tree
```

When a machine-readable record is needed, current Maven Dependency Plugin can output JSON:

```shell
./mvnw org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree \
  -DoutputType=json \
  -DoutputFile=target/dependency-tree.json
```

The command above specifies an **explicit plugin version for the goal** to avoid relying on Maven implicitly picking a plugin version for the `dependency:tree` prefix.

Inspect dependency trees across **compile**, **runtime**, and **test** scopes appropriately; in multi-module builds, each module's graph can differ. Never assume that listing 5 dependencies in `pom.xml` means runtime uses only 5 JARs.

### Conflict Example

```text
app
 ├── payment-client:1.2
 │    └── core-utils:2.1
 └── report-client:3.0
      └── core-utils:2.3
```

Maven may pick one version via dependency mediation; Enforcer `dependencyConvergence` flags the non-convergent graph even if the build could still produce class files.

The right fix is not blindly adding `exclusions` to "make the red go away"; find a version acceptable to both libraries, prefer `dependencyManagement`/BOM or upgrading dependencies, and run integration tests.

### Inspecting the Effective POM

```shell
./mvnw help:effective-pom
```

The effective POM reflects values after inheritance, `pluginManagement`, activated profiles, and part of Maven's configuration. When investigating "why did CI pick this plugin/version?", effective POM helps, though it does not replace the resolved artifact dependency tree.

## 15. Reproducible Archives: Timestamps, Ordering, and File Permissions

A JAR is a ZIP archive. Even when `.class` files are identical, JARs can differ in hash because of:

- Individual entry timestamps.
- Entry ordering inside the ZIP.
- OS file permissions/metadata.
- Contents of `MANIFEST.MF`.
- Build timestamps injected into `build-info.properties`.
- Generated resources containing current time or random UUIDs.
- Source JAR/Javadoc JARs built with different plugins.

### Gradle 9+

Per current Gradle documentation, `AbstractArchiveTask` implementations such as `Jar` and `Zip` create archives with stable ordering, fixed timestamps, and standardized file permissions **by default since Gradle 9**. For custom archive tasks, ensure filesystem timestamps/ordering/permissions are not re-enabled.

If an official release timestamp exists, `SOURCE_DATE_EPOCH` can be used as a **recorded input** instead of reading the clock at build time; applying it per task must match the Gradle version and archive format.

### Maven

Maven supports reproducible output according to each plugin's capabilities. For supporting plugins, this property is commonly a key input:

```xml
<properties>
  <project.build.outputTimestamp>2026-11-27T00:00:00Z</project.build.outputTimestamp>
</properties>
```

Do not use:

```java
String buildStamp = java.time.Instant.now().toString();
```

to generate packaged file contents on every build when targeting byte-for-byte reproducibility. When a build identifier is needed, use a deterministic value from pinned commit/release metadata, or separate runtime metadata from the artifact.

### Difference Between Reproducibility and Caching

A **build cache** reuses precomputed outputs matching cached task inputs. **Reproducibility** requires two independent builds with identical inputs to produce **identical bytes**. A cache hit does not prove a generator is deterministic; it may simply return a previous output. When verifying reproducibility, perform two **genuinely clean builds**, controlling/disabling cache effects as appropriate.

## 16. Artifact Integrity and Trust: Checksums, Signatures, Provenance

### SHA-256

SHA-256 maps file contents to a 256-bit hash string. If any byte of the file changes, the hash will almost certainly change.

Example on Linux/macOS:

```shell
sha256sum build/libs/app.jar
```

On Windows PowerShell:

```powershell
Get-FileHash -Algorithm SHA256 -Path .\build\libs\app.jar
```

Two builds share the same hash when computed over all bytes of matching files. Distinguish:

- **Comparing two artifacts:** tests reproducibility/divergence.
- **Comparing against an approved expected hash:** verifies integrity against a trusted source.
- **Confirming who published it:** requires signatures/trusted provenance, not just a hash.

### Digital Signatures

If a maintainer signs an artifact with a private key, consumers can verify the signature using a trusted public key. However, there must be a process for **verifying key fingerprints/origins**, revocation rules, and key rotation governance. Trusting an unverified key undermines verification.

### Provenance and SBOM

- **Provenance / attestation:** describes which build system produced an artifact, from which source commit, and with which policies and inputs; when properly signed/identity-bound, improves auditability.
- **SBOM** (e.g., SPDX or CycloneDX): lists declared software components/dependencies, useful for vulnerability and license analysis.

An SBOM is not a dependency lockfile, and a complete SBOM does not guarantee JAR bytes were not tampered with. Combine protective layers according to your organization's supply-chain requirements.

## 17. Java 27 Example: Verifying a JAR with SHA-256

This Java program uses **standard APIs** to stream bytes of an artifact and compare its SHA-256 against an approved hash from a trusted source. It **does not replace** Gradle/Maven dependency verification, yet clarifies exactly what "artifact verification" does.

Save as `ArtifactSha256Verifier.java`:

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.Locale;

public final class ArtifactSha256Verifier {

    private ArtifactSha256Verifier() {}

    static byte[] sha256(Path file)
            throws IOException, NoSuchAlgorithmException {

        MessageDigest digest = MessageDigest.getInstance("SHA-256");

        try (InputStream input = Files.newInputStream(file)) {
            byte[] buffer = new byte[8192];
            int count;

            while ((count = input.read(buffer)) != -1) {
                if (count > 0) {
                    digest.update(buffer, 0, count);
                }
            }
        }

        return digest.digest();
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                "Usage: java ArtifactSha256Verifier "
                    + "<artifact-path> <trusted-sha256-hex>"
            );
        }

        Path artifact = Path.of(args[0]);
        String expectedHex = args[1].toLowerCase(Locale.ROOT);

        if (!expectedHex.matches("[0-9a-f]{64}")) {
            throw new IllegalArgumentException(
                "SHA-256 must consist of exactly 64 hex characters"
            );
        }

        byte[] actualDigest = sha256(artifact);
        byte[] expectedDigest = HexFormat.of().parseHex(expectedHex);

        if (!MessageDigest.isEqual(actualDigest, expectedDigest)) {
            System.err.println(
                "FAIL: SHA-256 mismatch for " + artifact
            );
            System.err.println(
                "Actual: " + HexFormat.of().formatHex(actualDigest)
            );
            System.exit(2);
        }

        System.out.println("PASS: artifact matches approved SHA-256");
    }
}
```

Compile and run:

```shell
javac --release 27 ArtifactSha256Verifier.java

# TRUSTED_SHA256_HEX is a 64-character hash from an approved independent source.
java ArtifactSha256Verifier path/to/library.jar TRUSTED_SHA256_HEX
```

Replace `TRUSTED_SHA256_HEX` with a real hash; leaving the placeholder will fail format validation. Never put a fake hash in documentation as if a real artifact were successfully verified.

The example uses `Files.newInputStream` for streaming, `MessageDigest` for SHA-256 computation, `HexFormat` for hex conversion, and `MessageDigest.isEqual` for digest comparison. In CI, a verification failure must **fail the job**, not merely print a warning and continue publishing.

## 18. Recommended CI/CD Workflow: Gradle

A Gradle pipeline for Java 27 can follow these steps:

```mermaid
flowchart TD
    A["Checkout fixed commit/tag"] --> B["Start JDK 27 + verified Gradle Wrapper"]
    B --> C["Resolve versions via gradle.lockfile"]
    C --> D["Verify dependency/plugin checksums and signatures"]
    D --> E["Compile, test, package"]
    E --> F["Independent clean rebuild"]
    F --> G{"Artifact SHA-256 matches?"}
    G -- "No" --> H["FAIL, investigate differing output"]
    G -- "Yes" --> I["Store artifact + SBOM/provenance"]
    I --> J["Approve and publish"]
```

### When Updating Dependencies

1. Create a dedicated branch/PR for version bumps.
2. Update dependency, plugin, or Gradle Wrapper declarations **intentionally**.
3. Run `--update-locks`/`--write-locks` to generate the new lock state.
4. Generate/adjust `verification-metadata.xml` after **vetting the new artifacts**.
5. Review diffs for version catalogs, lockfiles, verification metadata, and wrapper.
6. Run tests, compatibility checks, and vulnerability/license checks per policy.
7. Merge upon approval, then release via CI from the fixed commit.

### During Normal Release Builds

```shell
./gradlew --version
./gradlew clean build
```

**Do not** pass `--write-locks` or `--write-verification-metadata` in normal release CI paths. These write flags are for **deliberately updating controlled state**, not for making every build pass verification automatically.

To strictly verify reproducibility, run **two clean builds** in recorded environments without letting one build reuse outputs from the other, then compare hashes. For independent two-party verification, add a second distinct environment/builder with identical inputs and toolchain.

## 19. Recommended CI/CD Workflow: Maven

With Maven:

1. Pin Maven Wrapper, JDK 27, and all critical release plugins.
2. Manage dependency versions in POM/BOM, avoiding SNAPSHOT/changing artifacts for releases.
3. Check the actual dependency tree and Enforcer rules.
4. Use packaging plugins supporting reproducible output; configure a deterministic timestamp.
5. Build/test; inspect output JARs and secondary artifacts.
6. Compare independent builds; store hashes and environment metadata.
7. Publish artifacts only through an approved channel after all steps PASS.

Illustrative commands:

```shell
./mvnw -version
./mvnw -B -ntp clean verify
./mvnw -B -ntp dependency:tree
```

Per Maven Reproducible Builds documentation, for a quick local check you can run:

```shell
./mvnw clean install
./mvnw clean verify \
  org.apache.maven.plugins:maven-artifact-plugin:3.7.0:compare
```

This is a **smoke test** comparing against the artifact already installed in the current environment; it **does not prove** a third party can reproduce the exact same artifact on another machine. For strong release evidence, verify with an independent builder and pinned toolchains/sources.

Note: if choosing a different Maven Compiler Plugin or Maven Artifact Plugin version, verify that version exists and is compatible with your environment's Maven/JDK. In official builds, put repeatedly used plugins in `pluginManagement` or pinned configurations so local and CI builds use the same versions.

## 20. Handling Real-World Scenarios

### Scenario A — Same Version, Different Dependency Checksum

Verification reports:

```text
Expected SHA-256 != actual SHA-256
```

Do not immediately update the XML to match "to make the build green." Check:

- Are you downloading the right artifact, classifier, and repository?
- Was the repository artifact overwritten, or is a mirror returning different bytes?
- Is the version a SNAPSHOT/changing module?
- Was the expected hash truly vetted from a trusted source?
- Was there a security incident, republish, or cache corruption?

If the difference cannot be explained and verified, **do not release** that artifact.

### Scenario B — Lockfile Changes After Updating One Library

Transitive versions may have changed due to conflict resolution. Review the **entire diff**, run tests, and check licenses/vulnerabilities; do not look only at the direct dependency you just bumped.

### Scenario C — Different JAR Hash Despite Identical Bytecode

Check ZIP entry timestamps, file ordering, permissions, manifest, and generated resources. Use archive diff tools or `diffoscope` if needed. Configure deterministic archives and fixed timestamps, then verify by rebuilding.

### Scenario D — Local PASS, CI FAIL Due to Compiler

Check `java -version`, `./gradlew --version` or `./mvnw -version`, selected JDK toolchain, repositories, and environment. `--release 27` does not install JDK 27 or fix plugins that lack release 27 support.

### Scenario E — Flaky Test Failures Despite Matching JAR Hash

Artifact reproducibility does not equal deterministic tests. Investigate race conditions, system clock, network dependencies, test data, random seeds, and test execution order. Stabilize **both testing and packaging** in the pipeline.

### Scenario F — Wrapper Modified in a PR

Inspect `gradle-wrapper.jar`, scripts, distribution URL, checksum, or `.mvn/wrapper` according to wrapper type. This is **bootstrap code capable of executing before the project's dependency verification runs**, so review it as a supply-chain-sensitive change.

## 21. Checklist for a Trustworthy Release Build

| Item | Desired Condition |
|---|---|
| Source | Fixed tag/commit; release jobs do not pull floating branches |
| Java | JDK 27 controlled by version, vendor/build when needed |
| Build tool | Gradle/Maven Wrapper with a fixed distribution version |
| Wrapper trust | Distribution ZIP/Wrapper JAR checksums verified per appropriate mechanism |
| Plugins | Plugin versions pinned; no `latest` or unapproved snapshot plugins |
| Direct dependencies | Concrete, reviewed release versions |
| Transitive dependencies | Lock state/graph reviewed; appropriate BOM/constraints/Enforcer |
| Artifact bytes | SHA-256/signatures verified from trusted sources |
| Repositories | Controlled URLs/mirrors; release artifacts cannot be overwritten |
| Generated code | No uncontrolled timestamps/randomness/machine paths embedded |
| Archives | Stable entry ordering, timestamps, permissions, and manifest |
| Encoding/locale | UTF-8 and environment fixed or excluded from outputs |
| Tests | Automated, time-bounded, controlled test data |
| CI | Clean build from fixed commit; never auto-updates locks/verification |
| Reproducibility | Hashes compared across independent builds and logs retained |
| Release evidence | Source revision, JDK, tool versions, lockfile, checksums, SBOM/provenance saved as needed |
| Review | Approval required for all changes to dependencies/plugins/Wrapper |

This checklist is a starting point. Applications in tightly regulated environments may also require policies for dependency vulnerabilities, code signing, signed provenance, image digests, and release approvals.

## 22. Practice Exercises

### Exercise 1 — Lock vs. Verification

Explain why `gradle.lockfile` recording `example:codec:1.4.0` is not enough to detect a JAR whose bytes were altered. What additional mechanism is needed?

### Exercise 2 — Version Catalog

A project uses `libs.versions.toml` with `slf4j = "2.0.17"`. Can you conclude Gradle is guaranteed to resolve `slf4j-api:2.0.17` in every configuration? Why?

### Exercise 3 — Gradle CI

Write the steps to initialize `gradle.lockfile` and `gradle/verification-metadata.xml`. In regular release CI runs, should you run with or without `--write-locks`?

### Exercise 4 — Maven BOM

A `dependencyManagement` block declares `core:3.2.0`, yet no dependency references `core`. Will `core` automatically be downloaded into the application? Does a BOM lock all transitive versions?

### Exercise 5 — Wrapper

A Wrapper configures a fixed Gradle version without `distributionSha256Sum`. What risk remains? Where must the checksum be obtained?

### Exercise 6 — Reproducibility

Same commit/JDK/dependencies, yet the JAR hash differs on every build; inside the archive is `build.properties` recording `builtAt=Instant.now()`. How should this change?

### Exercise 7 — Java Toolchain

An older Gradle version does not support running on Java 27. Is merely adding `options.release = 27` sufficient? Which version layers must be checked?

### Exercise 8 — Maven Enforcer

Distinguish `requireReleaseDeps`, `requirePluginVersions`, and `dependencyConvergence`. Which of these rules verifies cryptographic SHA-256 hashes of JARs?

### Exercise 9 — Two Builds

Two builders produce `app.jar` with the same SHA-256. What does this prove? Which conclusions can **not** yet be drawn?

### Exercise 10 — Triaging CI

After upgrading a dependency, dependency verification reports a checksum mismatch. The team suggests adding `--dependency-verification=off` for the release. Describe a safer approach.

### Suggested Answers

1. Locks retain the **resolved module version**, not bytes. Use Gradle verification metadata with SHA-256/signatures or an equivalent mechanism.
2. No. A catalog declares requested versions; conflict resolution/constraints may select another version; strict constraints or lock state are needed.
3. Create locks via `--write-locks`; generate verification metadata via `--write-verification-metadata sha256` after inspecting sources; commit and review. Normal release CI **does not** rewrite locks/verification.
4. No. `dependencyManagement` governs versions when dependencies appear; a BOM does not create artifacts on its own and is not a whole-graph lockfile.
5. The downloaded ZIP's bytes could be altered even at the same URL. Expected hashes must be verified from an official/independent trusted source.
6. Remove the clock from outputs or replace with a **fixed** release/commit timestamp; then run clean rebuilds and compare bytes.
7. No. Check Gradle Wrapper, the JDK running Gradle, compiler toolchain, and plugin compatibility; Java 27 requires a supporting Gradle release.
8. SNAPSHOTs, plugin versions, and conflict graphs respectively. **None** of those three rules replaces checksum/signature verification.
9. Proves the bytes of the two compared artifacts match (assuming trustworthy hashing on the right files). Does not prove code safety, trusted sources, or proper release signing.
10. Halt the release, inspect the artifact source, version, mirror, and hash/signature; review verification metadata changes if the upgrade is legitimate; never disable protections to get past the pipeline.

## 23. Summary

A **trustworthy Java 27 build** must control **versions**, **input bytes**, and **how output bytes are produced**. Gradle offers dependency locking and dependency verification; Maven uses version pinning, `dependencyManagement`/BOMs, plugin management, Enforcer, and matching reproducible-build mechanisms. Both should use verified Wrappers and a managed JDK 27 compiler.

Easy rules to remember:

- **Pin/lock versions** to keep builds on the intended dependency graph.
- **Verify checksums/signatures** to detect altered artifacts or trust-policy violations.
- **Reproducible packaging** enables independent binary verification from source.
- **CI and reviews** ensure pipelines do not overwrite approved inputs on every run.
- **Metrics and empirical verification** are required to claim a build is reproducible, not merely that a POM or Gradle script looks right.

Do not pick just one of the three measures and consider it sufficient. When designed together, teams can investigate build discrepancies, upgrade dependencies under control, and strengthen software supply-chain transparency.

## References

- [Gradle — Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html): Java 27 support starting in Gradle 9.8.0.
- [Gradle — Locking Versions](https://docs.gradle.org/current/userguide/dependency_locking.html): `lockAllConfigurations`, `gradle.lockfile`, `--write-locks`, `--update-locks`, strict mode.
- [Gradle — Securing Dependencies / Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html): SHA-256, PGP, verification metadata, bootstrapping, and trust.
- [Gradle — Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): pinning Gradle distribution and `distributionSha256Sum`.
- [Gradle — Security Best Practices](https://docs.gradle.org/current/userguide/best_practices_security.html): reviewing Wrapper JARs, distribution checksums, and securing builds.
- [Gradle — Working With Files / Reproducible Archives](https://docs.gradle.org/current/userguide/working_with_files.html#sec:reproducible_archives): deterministic archives by default since Gradle 9.
- [Gradle — Version Catalogs](https://docs.gradle.org/current/userguide/version_catalogs.html): why version catalogs are not lockfiles.
- [Gradle — Declaring Versions](https://docs.gradle.org/current/userguide/dependency_versions.html): `strictly`, `require`, `prefer`, and dynamic versions.
- [Maven — Configuring for Reproducible Builds](https://maven.apache.org/guides/mini/guide-reproducible-builds.html): `project.build.outputTimestamp`, comparing artifacts, and plugin guidance.
- [Maven — Introduction to Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): transitive dependencies, mediation, `dependencyManagement`, and BOMs.
- [Maven — Enforcer / Require Release Dependencies](https://maven.apache.org/enforcer/enforcer-rules/requireReleaseDeps.html): detecting snapshot dependencies.
- [Maven — Enforcer / Require Plugin Versions](https://maven.apache.org/enforcer/enforcer-rules/requirePluginVersions.html): requiring pinned plugin versions.
- [Maven — Enforcer / Dependency Convergence](https://maven.apache.org/enforcer/enforcer-rules/dependencyConvergence.html): detecting conflicting versions in the dependency graph.
- [Maven — Maven Wrapper](https://maven.apache.org/tools/wrapper/): controlling Maven distribution, `distributionSha256Sum`, and `wrapperSha256Sum`.
- [Maven — Dependency Plugin / dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html): resolved graphs and output formats.
- [Maven Compiler Plugin — Setting --release](https://maven.apache.org/plugins/maven-compiler-plugin-4.x/examples/set-compiler-release.html): Maven 3/4 differences for target release.
- [Reproducible Builds](https://reproducible-builds.org/): definitions, principles, and binary reproducibility techniques.
