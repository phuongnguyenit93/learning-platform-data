# Declaring Maven or Gradle Dependencies and Pinning Versions

> **Chapter:** Java Client  
> **Scope:** Choose the right Java client for the InfluxDB generation, declare artifacts in Maven or Gradle, pin versions directly, and control the dependency graph for reproducible builds. This lesson focuses on Maven coordinates, JDK requirements, version properties/catalogs, dependency locking, conflict checks, and packaging considerations.
>
> **Expected outcomes:** Distinguish the three Java clients for InfluxDB 1.x, 2.x, and 3.x; avoid confusing artifact names across generations; pick a version compatible with the JDK; declare dependencies in Maven or Gradle; and verify the actual versions placed on the application classpath.

## 1. Start from the InfluxDB Version, Not the Library Name

InfluxData publishes different Java clients for each API generation. The artifact names look similar, but their packages, protocols, and compatibility differ.

| Target server | Maven artifact | Verified stable version | Minimum JDK per client docs | Primary scope |
| --- | --- | ---: | ---: | --- |
| InfluxDB 3 | **com.influxdb:influxdb3-java** | **1.11.0** | Java 17 | V3 client, writes and SQL/InfluxQL queries via Flight SQL |
| InfluxDB 2.x | **com.influxdb:influxdb-client-java** | **8.0.0** | Java 17 | Flux/InfluxQL queries, writes, buckets, and v2 management APIs |
| InfluxDB 1.x | **org.influxdb:influxdb-java** | **2.25** | Java 8 | REST API and InfluxQL; can also be used with InfluxDB 2's v1 compatibility API |

The versions above are the stable releases recorded in documentation and Maven Central as of 2026-12-07. The client version is the library's own version number, not the server version. For example, the InfluxDB 3 client currently has version 1.11.0; do not change it to 3.x just because the server is InfluxDB 3.

### 1.1. InfluxDB 3: Use influxdb3-java

Artifact:

~~~text
com.influxdb:influxdb3-java:1.11.0
~~~

The v3 client uses the **com.influxdb.v3.client** package. It supports writing data and querying SQL/InfluxQL; queries use Apache Arrow Flight over gRPC. Do not confuse this artifact with **influxdb-client-java**, which is the primary client for InfluxDB 2.x.

Current documentation lists 1.11.0 as the latest version of the v3 client as of 2026-08-27. The project README states a Java 17 requirement and compatibility up to Java 25.

### 1.2. InfluxDB 2.x: Use influxdb-client-java

Artifact:

~~~text
com.influxdb:influxdb-client-java:8.0.0
~~~

This client is for InfluxDB 2.x. It provides write APIs, Flux/InfluxQL queries, and several management APIs such as buckets, organizations, and authorizations.

Version 8.0.0 was released on 2026-04-23. From the 7.x client line onward, the project requires Java 17+. If the application still runs on an older JDK, the repository instructs using the compatible 6.x line; do not force the 8.x line onto a Java 8 or 11 runtime.

Special note for the Spring module: version 8.0.0 of the Spring integration artifact targets Spring Boot 4.x. Applications using only the core Java client do not automatically have to upgrade Spring Boot just because they add `influxdb-client-java`; the Boot 4 requirement applies to the corresponding Spring integration module.

### 1.3. InfluxDB 1.x: Use influxdb-java

Artifact:

~~~text
org.influxdb:influxdb-java:2.25
~~~

This is the legacy client for the InfluxDB 1.x REST API, using InfluxQL and supporting synchronous/asynchronous and batch writes. The repository also describes using it with InfluxDB 2.x via the v1 compatibility API.

If the application needs full InfluxDB 2.x-specific features such as Flux and bucket management, use `influxdb-client-java`. `influxdb-java` is not a complete replacement client for the v2 API.

The project README specifies Java 1.8+. Version 2.25 is available on Maven Central and is the latest verified stable release for this artifact.

---

## 2. Reading Maven Coordinates Correctly

A Maven dependency coordinate has three required components:

~~~text
groupId:artifactId:version
~~~

Example:

~~~text
com.influxdb:influxdb3-java:1.11.0
~~~

| Component | Value | Meaning |
| --- | --- | --- |
| groupId | com.influxdb | Publishing group |
| artifactId | influxdb3-java | Specific client module |
| version | 1.11.0 | Release to use |

Having the right `groupId` with the wrong `artifactId` still pulls the wrong client. For example, the following two artifacts are not equivalent:

~~~text
com.influxdb:influxdb3-java:1.11.0
com.influxdb:influxdb-client-java:8.0.0
~~~

The first artifact targets InfluxDB 3; the second targets InfluxDB 2.x. Choose according to the server's API and the query language the application actually uses.

### 2.1. Do Not Guess Artifact Names

Commonly confused names:

| Name | Used for |
| --- | --- |
| influxdb3-java | InfluxDB 3 client |
| influxdb-client-java | InfluxDB 2.x client |
| influxdb-java | InfluxDB 1.x client and v1 compatibility API |
| influxdb-client-flux | Separate Flux module in the v2 client family |
| influxdb-client-reactive | Reactive client in the v2 client family |

Do not add multiple artifacts just because they contain "InfluxDB". Only add the modules that the source code actually imports and uses.

### 2.2. Choosing the Right Module When Using Multiple APIs

If the application only writes and queries InfluxDB 3, the direct dependency is usually `influxdb3-java`.

If an InfluxDB 2 application uses the synchronous Java client, the primary dependency is `influxdb-client-java`. Only add reactive, Kotlin, Scala, or Flux DSL modules when the code uses those corresponding APIs.

If migrating from InfluxDB 1.x to 3.x, do not swap the version of the same artifact expecting packages and APIs to remain compatible. The two clients have different packages and API models; replace the dependency along with the adapter code, then verify the build.

---

## 3. Declaring Dependencies in Maven

### 3.1. Direct Declaration in pom.xml

Example for a Java application connecting to InfluxDB 3:

~~~xml
<project>
  <modelVersion>4.0.0</modelVersion>

  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <influxdb3-java.version>1.11.0</influxdb3-java.version>
  </properties>

  <dependencies>
    <dependency>
      <groupId>com.influxdb</groupId>
      <artifactId>influxdb3-java</artifactId>
      <version>${influxdb3-java.version}</version>
    </dependency>
  </dependencies>
</project>
~~~

Putting the version in a property allows upgrading in one place. `maven.compiler.release` specifies the Java APIs the source code is allowed to use; it does not install the JDK automatically and does not replace choosing the right JDK at runtime.

### 3.2. Declaring the InfluxDB 2.x Client

If the server is InfluxDB 2.x, replace the coordinates with the v2 artifact:

~~~xml
<properties>
  <maven.compiler.release>17</maven.compiler.release>
  <influxdb-client-java.version>8.0.0</influxdb-client-java.version>
</properties>

<dependencies>
  <dependency>
    <groupId>com.influxdb</groupId>
    <artifactId>influxdb-client-java</artifactId>
    <version>${influxdb-client-java.version}</version>
  </dependency>
</dependencies>
~~~

Do not keep both the v2 and v3 clients at the same time if the module does not need to call both API generations.

### 3.3. Declaring the InfluxDB 1.x Client

For InfluxDB 1.x or the v1 compatibility API:

~~~xml
<properties>
  <maven.compiler.release>8</maven.compiler.release>
  <influxdb-java.version>2.25</influxdb-java.version>
</properties>

<dependencies>
  <dependency>
    <groupId>org.influxdb</groupId>
    <artifactId>influxdb-java</artifactId>
    <version>${influxdb-java.version}</version>
  </dependency>
</dependencies>
~~~

This example illustrates an application that must retain Java 8 compatibility. If the actual project already uses a newer JDK, you can still set `release` to match the product's Java baseline; do not lower `release` just because the legacy client supports Java 8.

### 3.4. Using dependencyManagement in Multi-Module Projects

In multi-module Maven projects, manage versions in the parent POM so child modules use the same release:

~~~xml
<properties>
  <maven.compiler.release>17</maven.compiler.release>
  <influxdb3-java.version>1.11.0</influxdb3-java.version>
</properties>

<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>com.influxdb</groupId>
      <artifactId>influxdb3-java</artifactId>
      <version>${influxdb3-java.version}</version>
    </dependency>
  </dependencies>
</dependencyManagement>
~~~

Child modules only need to declare:

~~~xml
<dependencies>
  <dependency>
    <groupId>com.influxdb</groupId>
    <artifactId>influxdb3-java</artifactId>
  </dependency>
</dependencies>
~~~

When upgrading, change the property in the parent POM. Do not scatter different versions across individual modules if they share the same client.

### 3.5. Distinguishing Direct and Transitive Dependencies

A direct dependency is an artifact declared in the application's POM. A transitive dependency is a library pulled in by the client to operate.

The v3 client uses Apache Arrow Flight and gRPC for queries, so the dependency graph includes libraries such as Arrow, gRPC, and Netty. The v2 client has its corresponding HTTP, JSON, and supporting libraries.

Do not manually add a version of Arrow, gRPC, Netty, or OkHttp just because you see it in the dependency tree. Overriding underlying libraries can break binary compatibility even if Maven still builds successfully. Only override after checking the client's compatibility matrix and running integration tests.

---

## 4. Declaring Dependencies in Gradle

Gradle supports Groovy DSL and Kotlin DSL. Library coordinates are identical to Maven; syntax varies by DSL.

### 4.1. Direct Declaration in build.gradle

Groovy DSL:

~~~groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    implementation 'com.influxdb:influxdb3-java:1.11.0'
}
~~~

Kotlin DSL in `build.gradle.kts`:

~~~kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    implementation("com.influxdb:influxdb3-java:1.11.0")
}
~~~

The Java toolchain lets Gradle choose the compiler JDK matching project requirements. It does not guarantee the production host runs the same runtime; check the actual JRE/JDK in the execution environment.

### 4.2. Using a Gradle Version Catalog

When a project has multiple modules, declare versions in `gradle/libs.versions.toml`.

~~~toml
[versions]
influxdb3 = "1.11.0"

[libraries]
influxdb3-java = { module = "com.influxdb:influxdb3-java", version.ref = "influxdb3" }
~~~

Then use it in `build.gradle.kts`:

~~~kotlin
dependencies {
    implementation(libs.influxdb3.java)
}
~~~

Or Groovy DSL:

~~~groovy
dependencies {
    implementation libs.influxdb3.java
}
~~~

A Version Catalog centralizes dependency names and versions so modules use the same coordinates. It helps manage direct versions, but does not automatically lock all transitive dependencies.

### 4.3. Swapping Artifacts by Server Generation

If the project connects to InfluxDB 2.x, the version catalog can declare:

~~~toml
[versions]
influxdb2 = "8.0.0"

[libraries]
influxdb-client-java = { module = "com.influxdb:influxdb-client-java", version.ref = "influxdb2" }
~~~

If a legacy project needs InfluxDB 1.x:

~~~toml
[versions]
influxdb1 = "2.25"

[libraries]
influxdb-java = { module = "org.influxdb:influxdb-java", version.ref = "influxdb1" }
~~~

Within a module, declare only the clients actually needed. If a system runs two server generations in parallel during a migration, isolate each integration into its own module to control packages and transitive dependencies cleanly.

---

## 5. Pinning Versions for Reproducible Builds

### 5.1. Use a Specific Release Version

A good pinned dependency uses an explicit version number, for example:

~~~text
com.influxdb:influxdb3-java:1.11.0
~~~

Avoid dynamic dependency forms:

~~~text
com.influxdb:influxdb3-java:+
com.influxdb:influxdb3-java:latest.release
com.influxdb:influxdb3-java:1.+
com.influxdb:influxdb3-java:[1.10,2.0)
~~~

Dynamic expressions can resolve to a different version on a subsequent build with no changes in the repository. Today's CI build and tomorrow's production build could therefore end up with two different sets of libraries.

Do not use SNAPSHOT for production dependencies without a dedicated snapshot governance process. A snapshot's contents can change even though the version string remains the same.

### 5.2. Maven: Centralized Version Management

Recommended practices:

- Use properties or `dependencyManagement` for client versions.
- Manage Maven plugin versions in the parent POM or `pluginManagement`.
- Do not omit plugin versions hoping Maven picks a suitable one.
- Do not override transitive dependencies with arbitrary versions.
- Use Maven Enforcer with the `dependencyConvergence` rule to catch conflicting versions.
- Inspect the effective POM and dependency tree in CI.

Command to inspect the dependency tree:

~~~bash
mvn dependency:tree
~~~

Filter artifacts related to InfluxDB:

~~~bash
mvn dependency:tree -Dincludes=com.influxdb,org.influxdb
~~~

View the effective POM after merging parent, profiles, and dependency management:

~~~bash
mvn help:effective-pom
~~~

Maven does not generate a default lockfile per project equivalent to Gradle dependency locking. Therefore, pin direct dependencies, manage plugins, inspect the dependency tree, and use an internal repository or artifact promotion workflow if strict build reproducibility is required.

### 5.3. Gradle: Enable Dependency Locking

Gradle dependency locking records the exact resolved versions for configurations.

In `build.gradle`:

~~~groovy
dependencyLocking {
    lockAllConfigurations()
}
~~~

In `build.gradle.kts`:

~~~kotlin
dependencyLocking {
    lockAllConfigurations()
}
~~~

Resolve and write the lock state:

~~~bash
./gradlew build --write-locks
~~~

Gradle generates lockfiles for the project. Commit the lockfiles alongside dependency changes so subsequent builds use the same dependency graph.

When intentionally upgrading, update the version in the catalog, rerun the build with `--write-locks`, inspect the lockfile diff, and run tests before committing.

### 5.4. Dependency Verification

Gradle can verify artifact checksums or signatures using dependency verification metadata. This complements version locking:

- Version locking fixes which versions are resolved.
- Dependency verification verifies whether the artifact contents match trusted checksums/signatures.

When verification is enabled, review checksum changes just like source code. Do not blindly accept new checksums without verifying the artifact origin.

### 5.5. Version Pinning Does Not Lock Everything

A declaration like:

~~~text
com.influxdb:influxdb3-java:1.11.0
~~~

only pins the direct client version. The dependency graph also includes transitive libraries and build plugins.

For reproducible builds, combine:
- Specific client version.
- JDK/toolchain version.
- Maven or Gradle wrapper version.
- Build plugin versions.
- Dependency graph locking or inspection.
- Checksum verification when artifact provenance assurance is required.

---

## 6. Choosing the JDK and Runtime Configuration by Client

Do not pick a client first only to discover later that the production runtime fails the minimum JDK requirement.

| Client | JDK baseline | Key notes |
| --- | --- | --- |
| InfluxDB 3 Java client 1.11.0 | Java 17 to Java 25 per current README | Requires opening some JDK internals for Apache Arrow; Java 25 needs an extra unsafe-memory-access flag |
| InfluxDB 2 Java client 8.0.0 | Java 17+ | If using the 8.x Spring integration, Spring Boot 4.x is required |
| InfluxDB 1 Java client 2.25 | Java 8+ | Suitable for v1 API/InfluxQL; lacks full v2 client features |

### 6.1. JVM Configuration for the InfluxDB 3 Client

The v3 client uses Apache Arrow Flight. The current README requires opening the Java NIO package for Arrow classes.

Example running the application:

~~~bash
java \
  --add-opens=java.base/java.nio=ALL-UNNAMED \
  -jar target/application.jar
~~~

For JDK 25, the README also requires:

~~~bash
java \
  --add-opens=java.base/java.nio=ALL-UNNAMED \
  --sun-misc-unsafe-memory-access=allow \
  -jar target/application.jar
~~~

Client documentation currently announces compatibility up through Java 25. Do not assume that adding JVM flags makes the client compatible with JDKs newer than the documented range.

Place JVM arguments in the container, service, or application launcher configuration. Do not confuse JVM arguments with compiler arguments in Maven/Gradle.

### 6.2. Packaging an Executable JAR with Arrow Flight

The v3 client uses gRPC and Apache Arrow Flight. When building a fat JAR with Maven Shade Plugin, you must merge service provider files in `META-INF/services`; if transformers overwrite instead of merging them, the application may work in the IDE but fail when launched with `java -jar`.

Required transformer configuration in Maven Shade Plugin:

~~~xml
<transformer implementation=
  "org.apache.maven.plugins.shade.resource.ServicesResourceTransformer"/>
~~~

Place this configuration in a plugin declaration with a pinned version in the parent POM or `pluginManagement`. After packaging, test the actual executable JAR in a production-like environment, not just via the Maven classpath.

---

## 7. Verifying Dependencies After Declaration

A successful build does not prove the application is using the right client. Verify the coordinates and runtime classpath.

### 7.1. Maven Verification

Inspect direct and transitive dependencies:

~~~bash
mvn dependency:tree -Dincludes=com.influxdb,org.influxdb
~~~

Check:
- Only the artifact matching the server generation is present.
- No older version is pulled in from another module.
- No multiple versions of key foundational libraries exist.
- Scope is `compile`/`runtime` as intended; do not set the runtime client to `provided` if the application must package it itself.

### 7.2. Gradle Verification

Inspect the dependency tree:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

Inspect why a dependency was selected:

~~~bash
./gradlew dependencyInsight \
  --dependency influxdb3-java \
  --configuration runtimeClasspath
~~~

If there is a version conflict, read why Gradle picked the current version instead of immediately forcing a version via resolution strategy.

### 7.3. Verifying the Java Runtime

In CI and production, record:

~~~bash
java -version
~~~

Cross-check:
- Build JDK.
- Test JDK.
- Container runtime JRE/JDK.
- Java toolchain used by Gradle/Maven.

A project compiled with JDK 21 but deployed on Java 11 can still fail even if dependencies are pinned accurately.

### 7.4. Connection Smoke Test

After building:
1. Initialize the client with endpoint and token read from secrets/environment.
2. Send a test point to a test database.
3. Query it back using the language supported by the client.
4. Close the client following its lifecycle.
5. Confirm there are no class-loading, gRPC/Arrow, or TLS errors.

Do not place real tokens in POM, `build.gradle`, version catalogs, or source control. Dependency declarations only describe libraries; credentials belong to runtime configuration.

---

## 8. Controlled Client Upgrades

Do not upgrade a client version just because Maven Central has a newer release. Treat an upgrade as a controlled dependency change.

### Step 1 — Record Current State

Record:
- InfluxDB server version and API type in use.
- Java client artifact and version.
- Build/runtime JDK.
- Dependency tree or Gradle lockfile.
- Spring Boot version if using Spring integration.

### Step 2 — Read Release Notes and Compatibility

Check:
- Whether the Java baseline increased.
- Whether packages or methods changed.
- Whether transitive dependencies such as Arrow, gRPC, Netty, or OkHttp bumped major versions.
- Whether Spring integration requires a newer Spring Boot.
- Whether the server API and query language remain compatible.

### Step 3 — Change One Version Intentionally

Update the property in the POM or version catalog. Avoid changing the server, JDK, client, and multiple underlying dependencies simultaneously if unnecessary; when errors occur, root cause isolation becomes difficult.

### Step 4 — Update Lock State and Inspect Diff

With Gradle, update the lockfile. With Maven, capture before/after dependency trees and check which transitive versions changed.

### Step 5 — Build and Test

Run:
- Compilation and unit tests.
- Integration tests against the matching server generation.
- Write/query smoke tests.
- Executable JAR packaging tests if applicable.
- Startup tests with the exact production JDK.

### Step 6 — Document the Decision

Record the reason for the upgrade, old and new artifacts/versions, JDK requirements, transitive changes, and test results. This helps other teams understand why the version is pinned and how to reproduce the build.

---

## 9. Common Dependency Errors

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Cannot resolve artifact | Wrong groupId/artifactId or version unavailable on repository | Cross-check coordinates with Maven Central and client docs |
| Build reports class does not exist | Imported package from another client generation | Check artifacts and packages for v1/v2/v3 |
| Unsupported class version | Runtime JDK is lower than the client's JDK baseline | Upgrade runtime or pick a compatible client line |
| NoSuchMethodError or ClassNotFoundException | Transitive dependency conflict or stripped from fat JAR | Inspect dependency tree, exclusions, and packaging |
| V3 client fails with Arrow/Flight at runtime | Missing JVM add-opens or overwritten service provider files | Add JVM flags and merge META-INF/services |
| Gradle build differs today from yesterday | Using dynamic versions or dependency locking not enabled | Pin version and commit lockfile |
| Maven resolves unexpected version | Parent POM, profile, or dependencyManagement overrides version | Check effective POM and dependency tree |
| V2 client incompatible with older JDK | Using 8.x client on JDK below 17 | Use compatible 6.x line if keeping older JDK, or upgrade JDK |
| Spring startup fails after upgrading 2.x client | Spring 8.x module requires Spring Boot 4.x | Align Spring integration and Spring Boot versions |
| App connects but queries fail | Wrong client/API or query language chosen | Confirm server generation, endpoint, and query language |

---

## 10. Hands-On Exercise: Pinning the InfluxDB 3 Client for a Java App

Suppose a Java 17 service writes CPU metrics to InfluxDB 3 Core. The team wants to use Maven and maintain a reproducible dependency graph on CI.

### Step 1 — Choose the Artifact

Select:

~~~text
com.influxdb:influxdb3-java:1.11.0
~~~

Explain why `influxdb-client-java` (InfluxDB 2.x) and `influxdb-java` (InfluxDB 1.x) are not selected.

### Step 2 — Declare in the Parent POM

~~~xml
<properties>
  <maven.compiler.release>17</maven.compiler.release>
  <influxdb3-java.version>1.11.0</influxdb3-java.version>
</properties>

<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>com.influxdb</groupId>
      <artifactId>influxdb3-java</artifactId>
      <version>${influxdb3-java.version}</version>
    </dependency>
  </dependencies>
</dependencyManagement>
~~~

Modules using the client declare the dependency without a version since the version is managed in the parent.

### Step 3 — Verify Runtime

Confirm CI and containers use Java 17 or a runtime declared compatible by the client. Prepare JVM flags for Apache Arrow per v3 client documentation.

### Step 4 — Inspect Dependency Graph

~~~bash
mvn dependency:tree -Dincludes=com.influxdb,org.influxdb
~~~

Inspect dependencies related to Arrow, gRPC, and Netty. Do not override them without evidence of conflict and compatibility.

### Step 5 — Test Executable JAR

If using Maven Shade Plugin:
- Pin the plugin version.
- Add `ServicesResourceTransformer`.
- Package the JAR.
- Run the JAR using the exact JDK and JVM arguments.
- Verify the application starts and can perform write/query calls.

### Step 6 — Record Version Decision

Document in the project's technical documentation:
- Artifact: `com.influxdb:influxdb3-java`.
- Version: `1.11.0`.
- Java baseline: `17`.
- Server: `InfluxDB 3 Core`.
- Query: `SQL` or `InfluxQL`.
- Required JVM arguments and packaging settings.

### Completion Criteria

- [ ] Select the right artifact for InfluxDB 1.x, 2.x, or 3.x.
- [ ] Read `groupId`, `artifactId`, and `version` accurately.
- [ ] Know the JDK baseline of the chosen client.
- [ ] Declare dependencies in a Maven POM.
- [ ] Declare dependencies in Gradle DSL or Version Catalog.
- [ ] Use explicit versions instead of dynamic versions or SNAPSHOT.
- [ ] Know how to manage direct and transitive dependencies.
- [ ] Know how to enable Gradle dependency locking or inspect the Maven dependency tree.
- [ ] Know the JVM and packaging configuration specific to the v3 client.
- [ ] Verify the runtime classpath and run a connection smoke test.

---

## 11. Production Checklist

### Artifact Selection

- [ ] Confirmed server generation and API in use.
- [ ] Correct artifact: `influxdb3-java`, `influxdb-client-java`, or `influxdb-java`.
- [ ] Did not confuse client version with server version.
- [ ] Added only the required Java/Reactive/Flux modules.

### Version Pinning

- [ ] Version is an explicit release.
- [ ] No `+`, `latest.release`, version ranges, or `SNAPSHOT` in production.
- [ ] Maven uses properties/`dependencyManagement`.
- [ ] Gradle uses a Version Catalog or centralized declaration.
- [ ] Build plugins and wrappers are also pinned.
- [ ] Dependency graph is inspected and locked/verified per project policy.

### JDK and Packaging

- [ ] Build and runtime JDKs meet client requirements.
- [ ] V3 client includes required Arrow JVM flags.
- [ ] If using JDK 25, includes the unsafe-memory-access flag per README.
- [ ] Executable JAR properly merges service provider files.
- [ ] Tested the packaged JAR, not only the IDE classpath.

### CI and Operations

- [ ] Dependency tree contains no wrong-generation client.
- [ ] No unexplained transitive conflicts exist.
- [ ] Write/query smoke tests run against the matching server generation.
- [ ] Tokens and endpoints come from secrets/runtime config.
- [ ] An upgrade process with lockfile/effective POM review is in place.

**Remember:** Select the Java client based on the InfluxDB API generation before declaring dependencies. Pinning a specific version stabilizes the direct dependency; locking or inspecting the dependency graph catches changes in transitive libraries. For the InfluxDB 3 client, also verify the JDK, Arrow Flight, and executable JAR packaging. A build is only considered ready once the artifact, runtime, and server have been verified together.

## Official References

1. [InfluxDB 3 Core — Java client library](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/java/) — v3 artifact, version, Maven/Gradle, API, and Java packages.
2. [InfluxDB 3 Java Client — README](https://github.com/InfluxCommunity/influxdb3-java) — Java 17–25, JVM flags, Maven/Gradle coordinates, and executable JAR service transformer.
3. [InfluxDB 2 Java Client — README](https://github.com/influxdata/influxdb-client-java) — v2 artifact, version 8.0.0, capabilities, and Java 17+ requirements.
4. [InfluxDB 2 Java Client — Releases](https://github.com/influxdata/influxdb-client-java/releases) — release history and version changes.
5. [InfluxDB 1 Java Client — README](https://github.com/influxdata/influxdb-java) — v1 artifact, compatibility API, and Java 8+.
6. [Maven Central — influxdb3-java](https://central.sonatype.com/artifact/com.influxdb/influxdb3-java) — published coordinates and versions.
7. [Maven Central — influxdb-client-java](https://central.sonatype.com/artifact/com.influxdb/influxdb-client-java) — published v2 coordinates and versions.
8. [Maven Central — influxdb-java](https://central.sonatype.com/artifact/org.influxdb/influxdb-java) — published v1 coordinates and versions.
9. [Gradle User Manual — Dependency locking](https://docs.gradle.org/current/userguide/dependency_locking.html) — locking resolved dependency versions.
10. [Gradle User Manual — Version catalogs](https://docs.gradle.org/current/userguide/version_catalogs.html) — centralized version and alias management.
11. [Maven Enforcer Plugin — Dependency convergence](https://maven.apache.org/enforcer/enforcer-rules/dependencyConvergence.html) — detecting conflicting versions in the dependency graph.
12. [Apache Arrow — Java installation](https://arrow.apache.org/docs/java/install.html) — JDK internals access requirements and runtime configuration.
