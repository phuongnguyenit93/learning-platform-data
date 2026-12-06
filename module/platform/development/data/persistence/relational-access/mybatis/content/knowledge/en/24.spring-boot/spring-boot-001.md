# Choosing a Starter Version Compatible with Spring Boot and JDK

Choosing the MyBatis Spring Boot Starter means choosing a set of libraries that work together, not just picking an individual version number. The starter must be compatible with the application's Spring Boot line; the underlying MyBatis-Spring libraries must be compatible with Spring Framework; and all components must run on the JDK used in the deployment environment.

A reliable selection approach is to determine the Spring Boot version and JDK first, check the compatibility matrix for that specific starter line, and then inspect the dependency graph and run an integration test. Do not infer compatibility just because the major version numbers match or because dependency resolution succeeds.

This lesson presents the selection and verification process. Values such as `BOOT_VERSION_DA_XAC_MINH` and `STARTER_VERSION_DA_XAC_MINH` in the examples are placeholders to be replaced with verified versions; they are not downloadable repository coordinates. This lesson does not label any version as the latest or treat an unverified matrix as current.

## 1. Version Layers in an Application

```mermaid
flowchart TD
    A[Spring Boot Application] --> B[Spring Boot and managed library suite]
    A --> C[MyBatis Spring Boot Starter]
    C --> D[MyBatis Spring Boot Autoconfigure]
    C --> E[MyBatis-Spring]
    C --> F[MyBatis core]
    B --> G[Spring Framework]
    E --> G
    B --> H[DataSource and JDBC infrastructure]
    H --> I[JDBC driver]
    G --> J[Build and runtime JDK]
    E --> J
    F --> J
    I --> J
```

Each layer has a different kind of requirement:

| Component | What to check |
|---|---|
| Spring Boot | Supported JDK, bundled Spring Framework, and auto-configuration mechanism |
| MyBatis Starter | Supported Spring Boot line, minimum JDK, and transitive dependencies |
| MyBatis-Spring | API and resource lifecycle compatibility with Spring Framework |
| MyBatis core | Mapper/executor APIs and behaviors used |
| JDBC driver | JDK, database version, and required JDBC features |
| Build plugins | JDK usable to run Maven/Gradle and the corresponding plugins |

A project may compile with a set of dependencies yet fail when Spring initializes the context, scans mappers, or executes SQL. Therefore, version selection must be verified at multiple levels.

## 2. Start from the Project's Foundation

For an existing project, record at least:

```text
Spring Boot in use:
JDK running the build:
Java level used to compile application code:
JDK in the deployment image or host:
Maven/Gradle and wrapper:
JDBC driver:
Existing Spring/MyBatis library overrides:
```

Do not just read `java.version` and conclude that the JDK is uniform. That value may affect compiler configuration, while the JVMs running the IDE, Maven, Gradle daemon, tests, and deployed application can still differ.

For a new project, choose the Spring Boot line and JDK based on deployment requirements and your organization's support policy, then select a starter within the compatibility range of that baseline. You do not need to pick the starter first and force everything else to follow it.

## 3. How to Use the Compatibility Matrix

For the starter line under consideration, look up compatibility information in the official documentation or release notes of that exact line. Record the following details:

1. Supported Spring Boot line and version range.
2. Minimum JDK and related requirements.
3. MyBatis-Spring line used.
4. Notable changes in configuration, auto-configuration, or dependencies.
5. Limitations or migration steps between major lines.

Do not treat a table for the current development line as proof for older releases. Conversely, an older example that once worked does not prove it fits the Spring Boot line you are upgrading to.

A decision table should look like this:

| Application constraint | Requirement for starter candidate |
|---|---|
| Uses a specific Boot version | That version is within the published support range |
| Runtime only provides a certain JDK level | Starter and all dependencies do not require a higher JDK |
| Has custom datasource, mapper scan, or plugin config | Auto-configuration and required APIs remain compatible |
| Has an existing integration test suite | The version set must pass those tests |
| Needs maintenance over a period of time | Support policy aligns with the maintenance plan |

Do not look only at JAR filenames. Some artifacts keep the same name across multiple framework lines while internal APIs have changed.

## 4. Major Version Numbers Are Not a Universal Mapping Rule

There may be starter lines released for a specific Spring Boot generation, but you should not establish a rule like:

```text
starter major must equal Spring Boot major
```

This is not a universal contract of Maven, Spring Boot, or MyBatis. Different projects have their own versioning cycles; even within a single major line, new minor requirements or JDK minimums can appear.

Likewise, do not infer that a starter running on Spring Boot minor A is automatically supported on every subsequent minor B. Check the published range and inspect the actually resolved dependencies.

## 5. Minimum JDK, Build JDK, and Bytecode Level

Three concepts are often conflated:

| Concept | Example meaning |
|---|---|
| JDK running the build tool | JVM used to execute Maven or Gradle |
| Application code `release`/target level | API level and bytecode generated by the compiler for application sources |
| JDK running the application | JVM that must load bytecode of the application and all dependencies |

Some class file major versions:

| Java level | Class file major version |
|---|---:|
| Java 8 | 52 |
| Java 11 | 55 |
| Java 17 | 61 |
| Java 21 | 65 |

If a dependency is compiled to Java 17 bytecode, setting application code compilation down to Java 11 does not turn that dependency JAR into Java 11. Running on an insufficient runtime can cause `UnsupportedClassVersionError`.

An example error with similar meaning:

```text
Dependency uses class file version 61
Runtime only supports up to class file version 55
```

This is a Java 17 vs. Java 11 runtime incompatibility, not an XML mapper or datasource configuration error.

Configuring `--release` helps control code compiled by the project itself. It does not replace checking the JDK requirements of external libraries.

## 6. Check the Actual JDK on Each Execution Path

Example commands on Windows PowerShell:

```powershell
java -version
javac -version
.\mvnw.cmd -version
```

With Gradle:

```powershell
.\gradlew.bat --version
```

Cross-check:

- Is `java` on PATH the JVM the application will use?
- Which Java home does Maven report?
- Which JDK are the Gradle daemon and Java toolchain using?
- Does the IDE run tests with the project JDK or a separate JDK in the run configuration?
- Does the container or deployment host have the same selected Java level?

A toolchain can use a different JDK for compilation while the JVM running the build is another version. That can be valid if configured intentionally, provided all levels meet tool and library requirements.

Use the Maven Wrapper or Gradle Wrapper to standardize the build tool, and configure the JDK consistently in CI. The wrapper alone does not guarantee identical JDKs across environments.

## 7. Declaring the Starter in Maven

An illustrative structure:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>BOOT_VERSION_DA_XAC_MINH</version>
        <relativePath/>
    </parent>

    <groupId>com.example</groupId>
    <artifactId>mybatis-demo</artifactId>
    <version>1.0.0-SNAPSHOT</version>

    <properties>
        <java.version>17</java.version>
        <mybatis-spring-boot.version>STARTER_VERSION_DA_XAC_MINH</mybatis-spring-boot.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.mybatis.spring.boot</groupId>
            <artifactId>mybatis-spring-boot-starter</artifactId>
            <version>${mybatis-spring-boot.version}</version>
        </dependency>

        <dependency>
            <groupId>org.postgresql</groupId>
            <artifactId>postgresql</artifactId>
            <scope>runtime</scope>
        </dependency>

        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-test</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
```

In the example, `17` is an illustrative Java choice, used only when Boot, starter, driver, and deployment environment are all confirmed compatible. Do not treat this number as a requirement for every starter line or every application.

Both version placeholders must be replaced before building. The parent version is written directly in the example; do not rely on an arbitrary property in the POM's own properties section to resolve the parent before Maven fetches it.

The PostgreSQL driver is only an example. Applications using another database need the corresponding driver and its own compatibility check.

## 8. Spring Boot's BOM Does Not Solve Every Choice Automatically

Spring Boot manages versions of many dependencies via its parent/BOM. However, do not assume every third-party starter is already managed by the Boot BOM.

Inspect the effective POM or actual dependency management to see:

- Which dependencies already have managed versions.
- Which versions are declared directly by the project.
- Which versions are overridden by the parent, another BOM, or internal dependency management.

Declaring the starter version in one clear place keeps upgrades controllable. Also, avoid manually adding versions for MyBatis core or MyBatis-Spring if the starter already provides a compatible set and the project has no verified reason to change them.

An example requiring careful review:

```xml
<!-- Do not add overrides like this just to get a higher version number. -->
<dependency>
    <groupId>org.mybatis</groupId>
    <artifactId>mybatis-spring</artifactId>
    <version>VERSION_OVERRIDE_CHUA_KIEM_CHUNG</version>
</dependency>
```

An override can leave the right starter selected while runtime uses a Spring integration library different from the verified set.

If an override is strictly required to fix a specific issue, document the reason, compatibility scope, and test results. Do not treat a single version in the dependency tree as sufficient proof of API compatibility.

## 9. Inspecting the Maven Dependency Graph

Illustrative commands:

```powershell
.\mvnw.cmd dependency:tree "-Dincludes=org.mybatis:*,org.mybatis.spring.boot:*,org.springframework:*,org.springframework.boot:*"
```

```powershell
.\mvnw.cmd help:effective-pom
```

Check the **actually resolved** versions, not just the version written in the first POM file opened. Maven can omit a candidate due to conflicts or alter versions via dependency management.

Notable artifacts:

```text
org.mybatis.spring.boot:mybatis-spring-boot-starter
org.mybatis.spring.boot:mybatis-spring-boot-autoconfigure
org.mybatis:mybatis-spring
org.mybatis:mybatis
org.springframework:spring-core
org.springframework:spring-context
org.springframework:spring-jdbc
org.springframework:spring-tx
```

The Spring Framework suite must also be consistent under the chosen management mechanism. Do not patch a single Spring JAR just to make a linkage error temporarily disappear while ignoring the remaining JARs.

If using an internal parent/BOM, check for hidden overrides at that layer as well. The right starter version in a child module does not guarantee the right runtime set.

## 10. Configuring Gradle by the Same Principles

The following Kotlin DSL snippet illustrates dependencies; the project needs the Java plugin and appropriate Spring Boot dependency management:

```kotlin
val mybatisStarterVersion = "STARTER_VERSION_DA_XAC_MINH"

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    implementation(
        "org.mybatis.spring.boot:mybatis-spring-boot-starter:$mybatisStarterVersion"
    )
    runtimeOnly("org.postgresql:postgresql")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
```

Dependencies without a version in this snippet must be managed by a platform/BOM or configured dependency management mechanism. The snippet does not provide the complete build configuration by itself.

Inspect the runtime graph:

```powershell
.\gradlew.bat dependencies --configuration runtimeClasspath
```

```powershell
.\gradlew.bat dependencyInsight --dependency mybatis-spring --configuration runtimeClasspath
```

`dependencyInsight` helps identify why a version was selected or replaced. If the project uses version catalogs, dependency constraints, or a resolution strategy, inspect those sources alongside direct declarations.

A library present only on the test classpath can allow tests to pass while the deployable artifact lacks the required class. Always inspect the runtime classpath, not just the test or IDE classpath.

## 11. Common Signs of Incompatibility

| Error or symptom | What to check |
|---|---|
| `UnsupportedClassVersionError` | Runtime JDK is lower than a component's bytecode |
| `NoSuchMethodError` | Runtime has the class, but binary API differs from compile time; often mixed versions |
| `NoClassDefFoundError` or `ClassNotFoundException` | Missing dependency, wrong scope, excluded artifact, or framework line incompatibility |
| Error registering mapper/bean factory | Compatibility between MyBatis-Spring, Spring Framework, and bean registration |
| Cannot create `SqlSessionFactory` | Could be datasource/XML configuration; do not automatically blame versions |
| Errors involving `javax.*` and `jakarta.*` | Check API/framework generation and dependencies in use; do not fix via bulk package renaming |
| Works in IDE but fails in container | Different JDK, classpath, packaged artifact, or environment config |

Do not start by adding JARs in bulk or changing versions at random. Read the root cause, identify the missing class or mismatched method, and trace the dependency graph of the actual deployable artifact.

Also, do not attribute every startup failure to the starter. Incorrect XML mappers, namespaces, drivers, or datasource URLs can still occur with a completely compatible version set.

## 12. Compatibility Testing Must Go Beyond Compilation

After selecting the version set, run a meaningful verification sequence:

1. **Dependency resolution:** no unexpected overrides or missing artifacts.
2. **Compilation:** application code and plugins run on the chosen build JDK.
3. **Context startup:** datasource, factory, template, and mapper beans are created.
4. **Mapper execution:** run a real parameterized query with result mapping.
5. **Transactions:** verify multiple operations along with rollback on error.
6. **Packaging and execution:** the deployable artifact runs on the target runtime JDK.

If the application uses specific features, test those features as well:

- Generated keys.
- Custom TypeHandlers.
- Dynamic SQL and association/collection mappings.
- `BATCH` executor.
- Second-level cache.
- Multiple datasources or factories.

An empty `contextLoads` test may not execute any mapper and may miss linkage errors on the data access path. Conversely, unit-testing services with mocked mappers does not test the integration library suite.

You do not need to expand into every conceivable test for a small change. Prioritize the MyBatis paths the application actually uses and the changes highlighted in release notes.

## 13. Upgrading in Evaluable Steps

A controllable sequence:

```text
Snapshot the currently running version set
    -> choose target Boot/JDK
    -> choose starter within compatibility range
    -> remove overrides no longer needed
    -> inspect dependency graph
    -> run relevant tests
    -> run artifact on target runtime
```

Do not upgrade Boot, JDK, driver, SQL plugins, mapper structure, and business logic simultaneously if avoidable. When many factors change at once, isolating root causes or evaluating rollback becomes very hard.

When upgrading across a major framework generation, treat it as a foundational change: read the relevant migration guides, review API changes, and inspect integration components around MyBatis. Changing a single starter version line is not always enough.

A newer patch release in a line is a candidate for evaluation, not proof that every existing override or plugin remains compatible. Support status and security advisories must be checked at upgrade time, not copied verbatim from a static lesson.

## 14. Record Version Decisions So You Do Not Have to Guess Next Time

Keep a short decision record alongside the build configuration or maintenance docs:

```text
Selected Spring Boot:
Selected MyBatis starter:
Actual MyBatis-Spring in runtime graph:
Actual MyBatis core in runtime graph:
Build and runtime JDK:
Driver:
Compatibility source checked and check date:
Intentional overrides:
Tests executed:
```

These values describe the verified dependency set, not merely intentions in the POM. Whenever CI or the deployment environment changes the JDK, the decision should be reviewed even if the starter has not changed.

Build checks can be added to enforce the appropriate Java level, detect out-of-range dependencies, or lock resolved versions. Those mechanisms reduce environment drift, though they still do not replace integration testing and checking official support.

## 15. Selection Rules to Keep

Choose a Spring Boot, starter, JDK, and driver set with a clear compatibility range, then verify the exact runtime libraries resolved by the build tool. Keep versions in a manageable place, limit per-library overrides of core libraries, and exercise at least one real mapper path and one real transaction path.

A compatible configuration should be able to explain why the starter version fits Boot, why every dependency runs on the deployment JDK, and what evidence shows the application works with that set. Picking a version number is only the first step; locking and verifying the version set is the goal.