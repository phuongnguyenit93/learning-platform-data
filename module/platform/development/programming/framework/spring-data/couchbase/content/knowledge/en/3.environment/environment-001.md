# Choosing a Compatible Set of Java, Spring Boot, Spring Data, and Java SDK Versions

## Lesson Objectives

When building a Couchbase data access layer with **Spring Data Couchbase**, your application relies on multiple components with separate release lifecycles. A project can compile successfully yet fail at runtime if you manually combine incompatible versions. After this lesson, you will be able to:

- Distinguish between **JDK**, **Spring Boot**, **Spring Data Couchbase**, and **Couchbase Java SDK**, as well as the role of each layer.
- Choose a consistent version set for a new project or an existing maintained project.
- Let Spring Boot manage library versions through dependency management/BOM instead of manually specifying each library's version.
- Verify the **actually resolved versions** in Maven or Gradle, then confirm connectivity with Couchbase Server/Capella.
- Identify symptoms caused by version mismatches and plan verifiable upgrades.

> **Terminology clarification:** In this lesson, **Java/JDK** is the toolkit used to compile and run Java applications. **Java SDK** is the **Couchbase Java SDK**, the client library with Maven coordinates `com.couchbase.client:java-client`. These two components are different.

## 1. Understand the Four Layers Before Choosing Versions

| Component | Role in the Application | How to Determine the Version |
| --- | --- | --- |
| **JDK (Java)** | Compiler, JVM, and core libraries; determines the bytecode level that can run. | Choose a version that meets the minimum Java requirement of Spring Boot, Spring Data, the SDK, and the deployment environment. |
| **Spring Boot** | Bootstraps the application, auto-configures Couchbase connections, provides starters, and manages dependency versions. | Choose an appropriate release branch, prefer supported patch versions, and keep it consistent across environments. |
| **Spring Data Couchbase** | Document mapping, repositories, `CouchbaseTemplate`, query mechanisms, and Spring integration. | Typically use the version **managed by Spring Boot**. |
| **Couchbase Java SDK** | Client that communicates with the Couchbase Cluster, KV, SQL++, and sync/async/reactive APIs. | Typically use the version **managed by Spring Boot** via the starter; also check compatibility with Couchbase Server. |

High-level dependency diagram:

```mermaid
flowchart TD
    JDK["JDK: compiles and runs on JVM"]
    BOOT["Spring Boot: starter + dependency management"]
    DATA["Spring Data Couchbase: mapping, repository, template"]
    SDK["Couchbase Java SDK: java-client"]
    SERVER["Couchbase Server / Capella"]
    JDK --> BOOT
    BOOT --> DATA
    BOOT --> SDK
    DATA --> SDK
    SDK --> SERVER
```

Arrows represent roles and dependency relationships, **not** that every component must share the same version number. For example, Spring Boot 4.x does not imply Spring Data Couchbase 4.x or Couchbase Java SDK 4.x. Each project sets its version numbers according to its own release schedule.

The reason to select in the order **Spring Boot → Boot-managed libraries → verify JDK and Couchbase Server** is that Spring Boot provides a set of dependencies tested together. Manually pinning a newer Spring Data version in an older Boot project can skew Spring Framework, Spring Data Commons, or the SDK on the classpath.

## 2. Two Cross-Referenced Version Sets

The table below is an **official documentation snapshot as of November 25, 2026**, to illustrate how to read compatibility. It is not a guarantee that these version numbers will always remain the latest.

| Configuration | JDK Used for Learning/Deployment | Spring Boot | Boot-Managed Spring Data Couchbase | Boot-Managed Couchbase Java SDK |
| --- | --- | --- | --- | --- |
| Project continuing on Boot 3.5 | **Java 21** | **3.5.16** | **5.5.13** | **3.8.3** |
| Project starting on Boot 4.2 | **Java 21** | **4.2.0** | **6.2.0** | **3.13.1** |

**Why do both examples use JDK 21?** Spring Boot 3.5.16 requires **Java 17 or higher**, and this branch's documentation confirms compatibility up to Java 25. Spring Boot 4.2.0 also requires at least **Java 17**, with compatibility up to Java 27. Both Couchbase Java SDK 3.8 and 3.13 support Java 21 according to their respective compatibility docs. Choosing JDK 21 is a convenient intersection; a project can use a different JDK **if the entire toolchain and deployment environment support it**.

The Spring Data/SDK numbers in the table are taken from the **Managed Dependency Coordinates** page for the *exact Spring Boot branch*. They are not derived by comparing major/minor numbers and should not be copied across to another Boot branch.

Verification sources:

- [Spring Boot 3.5 — System Requirements](https://docs.spring.io/spring-boot/3.5/system-requirements.html) and [Managed Dependency Coordinates](https://docs.spring.io/spring-boot/3.5/appendix/dependency-versions/coordinates.html).
- [Spring Boot 4.2 — System Requirements](https://docs.spring.io/spring-boot/system-requirements.html) and [Managed Dependency Coordinates](https://docs.spring.io/spring-boot/appendix/dependency-versions/coordinates.html).
- [Couchbase Java SDK — JDK, Server, and SDK Matrix](https://docs.couchbase.com/java-sdk/current/project-docs/compatibility.html).

### Do Not Confuse "Compiles" with "Supported"

Compatibility consists of several independent questions:

1. **JDK ↔ Boot:** Does Boot run on the Java version and build tool you are using?
2. **Boot ↔ Spring Data:** Does Spring Data Couchbase belong to the same Spring Framework/Spring Data Commons generation managed by Boot?
3. **Spring Data ↔ Java SDK:** Is the resolved `java-client` version on the classpath from the integrated/tested dependency set?
4. **Java SDK ↔ Couchbase Server:** Is the server version supported by the SDK, and does it have the features the application needs (scopes, collections, SQL++, transactions, durability, etc.)?
5. **Build ↔ Runtime:** Do the JDKs on developer machines, CI, containers, and production hosts support the generated bytecode?

Even if the SDK can run on a very old JDK, **Spring Boot's minimum requirement must still be satisfied**. Likewise, successfully connecting to an older Couchbase Server release does not mean that combination is still within its product support window.

## 3. Process for Choosing Versions in a Real Project

### Step 1 — Choose the Spring Boot Branch Based on Project Lifecycle

- **Stable project on Boot 3.5:** First consider patch updates on the same branch; only upgrade major versions after reviewing the migration guide, running tests, and validating the runtime environment.
- **New project:** Consider a currently supported Boot branch, organizational integration requirements, and readiness of other libraries. For example, as of the writing date, Boot 4.2.
- **Project also using Spring Cloud, Security, or internal libraries:** Cross-check the compatibility matrices of those components as well; do not choose Boot in isolation from the rest of the ecosystem.

Record the decision as exact versions in `pom.xml`/`build.gradle` along with patch-upgrade rules, rather than vaguely writing "use the latest version".

### Step 2 — Choose a Consistent JDK Throughout

For both reference configurations, JDK 21 is a valid and convenient choice. Keep these aligned:

- The JDK running Maven/Gradle on developer machines and CI;
- The Java toolchain or `maven.compiler.release`/`java.version` used during compilation;
- The JVM in the image/container or deployment host.

For example: compiling to Java 21 bytecode and then running on JVM 17 can trigger `UnsupportedClassVersionError`, even when the Spring Data and Couchbase SDK versions are completely compatible.

### Step 3 — Choose the Starter and Let Boot Resolve Dependencies

For synchronous Spring Data Couchbase:

- Maven/Gradle dependency: `org.springframework.boot:spring-boot-starter-data-couchbase`.

For reactive repositories or templates:

- Maven/Gradle dependency: `org.springframework.boot:spring-boot-starter-data-couchbase-reactive`.

Choose based on your application's synchronous/reactive programming model. **The reactive starter is not a fix for version conflicts**. In most Spring Boot applications, there is no need to add `spring-data-couchbase` or `java-client` with an arbitrary version number; the starter and dependency management provide them.

### Step 4 — Cross-Check the SDK Against Couchbase Server or Capella

Once you know the exact SDK version from the dependency tree, open the **compatibility page for that exact SDK line**. Check the Couchbase Server version, its *supported/compatible/unsupported* status, and the requirements of the features you use.

For example, an application using scopes/collections and SQL++ queries must confirm SDK API support as well as configuration, permissions, indexes, and the Couchbase Server version. With Couchbase Capella, follow the Capella compatibility guide and TLS connections (`couchbases://`) per the service documentation.

Do not manually upgrade `java-client` solely because Couchbase Server was upgraded: check the compatibility matrix first, then verify whether your current Spring Data Couchbase version is compatible with the newer SDK.

### Step 5 — Verify Resolved Dependencies and Run a Smoke Test

Record the versions *actually downloaded* in the dependency tree, rather than stopping at what is written in the build file. Finally, start a small application, establish a connection, and perform a save/read document round trip in an appropriate test environment.

## 4. Maven Configuration Example: Spring Boot 4.2.0 + JDK 21

Create a small Maven project with the following `pom.xml`. The Spring Data Couchbase and Couchbase Java SDK versions are **intentionally not declared manually**:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>couchbase-version-lab</artifactId>
    <version>0.0.1-SNAPSHOT</version>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>4.2.0</version>
        <relativePath/>
    </parent>

    <properties>
        <java.version>21</java.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-data-couchbase</artifactId>
        </dependency>
    </dependencies>
</project>
```

Explanation:

1. The parent `spring-boot-starter-parent:4.2.0` imports the dependency management matching the chosen Boot branch.
2. `java.version` sets the Java level used for compilation; `mvn -version` still needs to confirm Maven is running on an appropriate JDK.
3. The starter brings in Spring Data Couchbase and the required SDK, avoiding manual version pairing.
4. According to the Boot **4.2.0** dependency list, we expect to see `spring-data-couchbase:6.2.0` and `java-client:3.13.1`.

In the directory containing `pom.xml`, verify:

```bash
java -version
mvn -version
mvn dependency:tree -Dincludes=org.springframework.data:spring-data-couchbase
mvn dependency:tree -Dincludes=com.couchbase.client:java-client
mvn -DskipTests package
```

The output of `dependency:tree` should show a single `spring-data-couchbase` version and a single `java-client` version matching the BOM. If the project has another dependency that also pulls in the SDK, check which dependency branch is enforcing the version; use `mvn help:effective-pom` when you need to inspect effective dependency management. These commands verify **build/classpath**, and do not yet prove a successful Couchbase connection.

### If You Are Using Gradle

Apply the Spring Boot Gradle plugin and dependency management appropriately, declare the starter **without a version**, and use the Java toolchain to keep the compilation version consistent. Equivalent configuration example for the Boot 3.5 branch:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '3.5.16'
    id 'io.spring.dependency-management' version '1.1.7'
}

group = 'com.example'
version = '0.0.1-SNAPSHOT'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-couchbase'
}
```

Check the actual resolved versions with:

```bash
./gradlew dependencyInsight --dependency spring-data-couchbase --configuration runtimeClasspath
./gradlew dependencyInsight --dependency java-client --configuration runtimeClasspath
./gradlew classes
```

On Windows, you can use `gradlew.bat` instead of `./gradlew`. For the **Boot 3.5** branch, the documentation specifies Gradle 7.6.4+ in the 7.x line or Gradle 8.4+ in the 8.x line. For **Boot 4.2**, Gradle 8.14+ in the 8.x line or Gradle 9.x is required. Therefore, a Boot major upgrade may also require upgrading the Gradle wrapper, not just changing the plugin version number.

> Both Maven and Gradle examples only demonstrate **version management** and do not yet include a Java class with `main`. When adding a complete `@SpringBootApplication`, you can enable `spring-boot-maven-plugin` and run the application package/build workflow. To run against a real Couchbase instance, you still need to configure the connection string, credentials, bucket, network/TLS, and permissions. Do not store real passwords in source code or build files.

## 5. How to Read Errors Caused by Version Mismatches

| Symptom | First Possibility to Check | How to Verify |
| --- | --- | --- |
| `UnsupportedClassVersionError` at startup | Runtime JDK is lower than the bytecode level of the application/library. | `java -version`, `mvn -version`, toolchain, and container JDK. |
| `NoSuchMethodError`, `NoClassDefFoundError` related to Spring Data/Spring Framework/SDK | Classpath has a jar forced to an incompatible version or a missing dependency. | `dependency:tree`/`dependencyInsight`, parent/BOM, dependency exclusions. |
| Repository/CouchbaseTemplate fails to initialize | Missing starter, auto-configuration, or Couchbase configuration. | Check the starter and root-cause logs; do not jump to assuming an SDK mismatch. |
| Error when using a new Server feature | SDK/Server does not yet support that feature, or API usage differs across versions. | Feature availability tables, release notes, migration guides. |
| Timeout/connection failure | Usually check DNS, TLS, firewall, credentials, and cluster/bucket first. | Connection logs, endpoints, permissions, and Couchbase Server status. |

**Key distinction:** compilation errors, class-loading errors, and connection errors are separate failure categories. A `CouchbaseTimeoutException` by itself does not prove that Spring Data has the wrong version.

## 6. When Should You Override Default Versions?

Spring Boot dependency management is a **starting point**, not a rule forbidding any change. An override may be needed for a security patch, an SDK bug that already has a fix, a mandatory new feature, or a system upgrade requirement. Safe process:

1. Document the **specific issue** and the currently resolved versions of `java-client`/Spring Data.
2. Check release notes and compatibility matrices for the **SDK**, **Spring Data Couchbase**, **Boot**, and **Server** for the intended pair.
3. Prefer updating the **Spring Boot patch** within the same branch if that version already manages the fixed dependency set.
4. If overriding the SDK alone is unavoidable, check transitive dependencies (for example Reactor/Netty) and run integration tests covering reads, writes, queries, timeouts, and transactions/reactive flows if used by the system.
5. Record the reason for the override, test results, and the condition for removing the override in the next upgrade.

Avoid:

- Putting `spring-data-couchbase:6.x` directly into Boot 3.x just because 6.x is newer; major changes usually tie to a different generation of Spring Framework/Spring Data Commons.
- Declaring multiple `java-client` versions indirectly through different dependencies and only checking direct declarations.
- Trying to manually align major version numbers across Boot, Spring Data, and the SDK; they do not share a common numbering scheme.
- Picking a JDK solely based on the SDK's minimum requirement while ignoring Spring Boot and CI/runtime requirements.
- Running an out-of-support SDK/Server version in production just because internal tests happen to pass.

## 7. Version Decision Exercises

**Scenario A.** A team is using JDK 11 and wants to deploy Spring Boot 3.5.16 with Spring Data Couchbase. Should they keep JDK 11?

**Answer:** No. Boot 3.5.16 requires at least Java 17. Upgrade the build/CI/runtime JDK to a supported version (such as Java 21) before configuring the application.

**Scenario B.** A Boot 4.2.0 project already uses the Couchbase starter, but a developer explicitly added `spring-data-couchbase:5.5.13` because it worked well in a Boot 3.5.16 project. What should be done?

**Answer:** Remove the version override, let Boot 4.2.0 manage Spring Data Couchbase 6.2.0, and then inspect the dependency tree and API/migration notes if upgrading from Boot 3.5. Do not treat passing behavior on one Boot branch as proof of compatibility with another major branch.

**Scenario C.** A Boot 3.5.16 + JDK 21 + Couchbase starter application builds successfully but cannot connect to Couchbase Server. Is that sufficient reason to upgrade the SDK to the latest version?

**Answer:** Not yet. Check the actually resolved `java-client` (3.8.3 per the Boot 3.5.16 BOM), verify the server version against the compatibility table, and then check endpoints, TLS, network, credentials, and permissions. Only consider changing the SDK when there is concrete evidence of a bug or a specific feature requirement.

## 8. Checklist Before Finalizing the Version Set

- [ ] Selected the Spring Boot branch and patch version, and checked its support lifecycle.
- [ ] Confirmed the JDK on developer machines, CI, and production runtime environments.
- [ ] Used the Couchbase starter matching the access model and let Boot manage dependencies by default.
- [ ] Inspected the dependency tree to confirm **one** expected version of Spring Data Couchbase and Couchbase Java SDK.
- [ ] Verified Couchbase Server/Capella compatibility with the SDK and required features.
- [ ] Checked that Maven/Gradle wrapper versions match the Boot version.
- [ ] Built and ran a smoke test for connecting/saving/reading against a test environment.
- [ ] Recorded the build versions, test results, and rationale if any override was applied.

### Official Documentation to Cross-Check During Upgrades

1. [Spring Boot — System Requirements](https://docs.spring.io/spring-boot/system-requirements.html).
2. [Spring Boot — Managed Dependency Coordinates](https://docs.spring.io/spring-boot/appendix/dependency-versions/coordinates.html) (adjust the path for your project's Boot branch).
3. [Spring Boot — Working with NoSQL Technologies / Couchbase](https://docs.spring.io/spring-boot/reference/data/nosql.html).
4. [Spring Data Couchbase — Installation & Configuration](https://docs.spring.io/spring-data/couchbase/reference/couchbase/configuration.html).
5. [Spring Data — Dependency Management and Release Train BOM](https://docs.spring.io/spring-data/couchbase/reference/data-commons/dependencies.html).
6. [Couchbase Java SDK — Compatibility](https://docs.couchbase.com/java-sdk/current/project-docs/compatibility.html) and [Java SDK Release Notes](https://docs.couchbase.com/java-sdk/current/project-docs/sdk-release-notes.html).

**Principle to carry into the next lessons:** choose Spring Boot as the central coordinator for dependency management, verify the *resolved* versions, then cross-check Couchbase Server/Capella and test a real data flow. Only after the version set is stable should you move on to document mapping, repositories, `CouchbaseTemplate`, SQL++, TTL/CAS, transactions, and reactive APIs.
