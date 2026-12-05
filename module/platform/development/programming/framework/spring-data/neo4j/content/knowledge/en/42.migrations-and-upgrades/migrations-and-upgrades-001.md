# Reading Release Notes and the Boot–SDN–Driver–Neo4j Compatibility Matrix

When upgrading a Spring Data Neo4j (SDN) application, you cannot simply pick the latest version of each library and combine them. The application is constrained across multiple layers: Spring Boot, Spring Framework, the Spring Data release train, Spring Data Neo4j, Neo4j Java Driver, and Neo4j Server. Each layer has its own release cycle and compatibility rules.

Spring Boot manages many dependencies through a BOM (Bill of Materials). SDN requires a compatible generation of Spring Framework and Spring Data Commons. The Neo4j Java Driver communicates with Neo4j Server over Bolt, while Cypher syntax and database features also depend on the server version. Therefore, a Driver–Server pair that can connect is not guaranteed to run every query in the application.

This lesson explains how to read release notes, build a compatibility matrix, identify the actual versions resolved by the build, and plan a layered upgrade. The versions in the matrix are examples cross-checked as of November 26, 2026; when implementing a project, always re-verify against the corresponding release pages.

## 1. Why Is a Compatibility Matrix Needed?

Suppose an application currently uses Spring Boot 3.5.x, Spring Data Neo4j 7.5.x, Neo4j Java Driver 5.28.x, and Neo4j Server 5.26 LTS. The development team wants to upgrade Neo4j Server to 2025.01 and simultaneously migrate the application to Spring Boot 4.2.0.

If you only change the Boot version, many underlying dependencies change as well: Spring Framework, Spring Data Commons, SDN, and Neo4j Java Driver.

Questions to answer before upgrading:

1. Which versions of Spring Framework and SDN does the target Spring Boot manage?
2. What is the minimum Spring Framework version required by the target SDN?
3. Is the Driver managed by Boot compatible with the target Neo4j Server?
4. Does the target server version still support the JVM running the database?
5. Have the Cypher queries, procedures, indexes, or transactions used by the application changed?
6. Does Neo4j Server require store format conversion, cluster discovery changes, or configuration updates before upgrading?

The matrix helps verify these constraints before modifying the build and before changing the production database.

## 2. Understanding the Role and Versioning Scheme of Each Component

| Component | Role | Common Versioning Scheme |
|---|---|---|
| Spring Boot | Application platform and dependency management | 3.5.x, 4.0.x, 4.2.x |
| Spring Framework | Container, DI, transactions, AOP, web, and foundational APIs | 6.2.x, 7.0.x, 7.1.x |
| Spring Data release train | Compatible version set of Spring Data modules | CalVer such as 2025.0.x, 2026.0.x, 2026.1.x |
| Spring Data Neo4j | Mapping, repositories, template, client, and transaction integration | 7.5.x, 8.0.x, 8.2.x |
| Neo4j Java Driver | Application communication with the database over Bolt | 5.28.x, 6.x |
| Neo4j Server | Database engine, Cypher, store format, and clustering | 4.4.x, 5.x, 2025.x, 2026.x |

Do not compare version numbers across rows as if they belonged to the same product. SDN 8.2 does not mean Neo4j Server 8.2; Spring Data train 2026.1 is not a Spring Boot version either.

### Spring Boot and the BOM

Spring Boot provides dependency management through a BOM. When using a starter, Spring libraries and drivers are selected from the version set tested and managed by that Boot release.

For example, the following dependency does not need an explicit version if the project has already imported Spring Boot dependency management:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-neo4j</artifactId>
</dependency>
```

The starter brings SDN and the required connection components into the dependency graph; Boot's BOM determines the resolved versions.

### Spring Data Release Train and SDN

Spring Data modules can carry different major/minor numbers because they are developed and released on their own cadence. Spring Data uses a release train BOM to group compatible versions together.

For example, release train 2025.0.13 manages SDN 7.5.13; release train 2026.1.0 manages SDN 8.2.0. Do not pick `spring-data-neo4j` individually while leaving other Spring Data modules on an incompatible train.

If you use Spring Boot, let Boot manage the Spring Data suite by default. Only override `spring-data-bom.version` when there is a clear requirement and you have confirmed that the new release train is compatible with the Spring Framework version used by Boot.

### Neo4j Java Driver and Neo4j Server

The driver and server communicate over Bolt. During the handshake, both sides negotiate the latest Bolt version that both support. This mechanism allows a single driver to communicate with multiple generations of servers.

However, the Bolt handshake only confirms the connection protocol. It does not make an older server understand new Cypher syntax, new procedures, new vector indexes, or schema changes introduced in a newer server.

## 3. Example Matrix Based on Official Dependency Management

The following table takes versions from Spring Boot's Managed Dependency Coordinates pages and Spring Data documentation. These are dependency sets managed by Boot, not a guarantee that every Neo4j Server version supports every feature of your application.

| Spring Boot | Spring Framework | Managed Spring Data Neo4j | Managed Neo4j Java Driver | Neo4j Server to Verify |
|---|---:|---:|---:|---|
| 3.5.16 | 6.2.19 | 7.5.13 | 5.28.13 | Driver 5.28 has forward compatibility with 2025.x and 2026.x; check the exact matrix for older servers |
| 4.0.10 | 7.0.11 | 8.0.9 | 6.1.0 | Driver 6.x supports 4.4.x, 5.x, 2025.x, and 2026.x |
| 4.2.0 | 7.1.0 | 8.2.0 | 6.3.0 | Driver 6.x supports 4.4.x, 5.x, 2025.x, and 2026.x |

These version sets were cross-checked from:

- Spring Boot 3.5.16 manages Spring Framework 6.2.19, Spring Data Neo4j 7.5.13, and Neo4j Java Driver 5.28.13.
- Spring Boot 4.0.10 manages Spring Framework 7.0.11, Spring Data Neo4j 8.0.9, and Neo4j Java Driver 6.1.0.
- Spring Boot 4.2.0 manages Spring Framework 7.1.0, Spring Data Neo4j 8.2.0, and Neo4j Java Driver 6.3.0.

The Boot, Framework, SDN, and Driver versions in the table are the values managed by the Boot BOM at the time of verification. If your build uses additional BOMs, a version catalog, dependency constraints, or explicit versions, the actual result may differ from the table.

### Reading the Neo4j Server Column

Neo4j Java Driver 6.x currently supports connecting to Neo4j Server 4.4.x, 5.x, 2025.x, and 2026.x. Driver 5.28 is announced as forward-compatible with Neo4j Server 2025.x and 2026.x.

When using Driver 5.28, read the compatibility documentation for that exact driver branch to confirm older servers currently running. When using Driver 6.x, you must still verify Cypher features, edition, store format, and server JVM requirements.

Do not infer that "Driver supports Server 2026" means "the application runs on Server 2026 without any changes." A query using syntax introduced only in Neo4j 2026 will still fail when executed against Neo4j 5.x.

## 4. Distinguishing the Application JVM from the Neo4j Server JVM

These are two independent runtime environments:

- The application JVM runs Spring Boot, SDN, and Neo4j Java Driver.
- The database JVM runs Neo4j Server.

Neo4j Java Driver 6.x requires Java 17 or higher. Meanwhile, Neo4j Server 2025.01 requires Java 21; Neo4j 2025.10 supports Java 21 and Java 25. Neo4j 5.26 LTS supports Java 17 and Java 21.

Therefore, the application can run on Java 17 while the database server must run on Java 21 when upgrading to Neo4j 2025.01. Do not use the Driver's Java requirement to conclude that the server's JVM already satisfies the requirement.

| Component | What to Verify |
|---|---|
| Spring Boot | Java baseline of the target Boot line |
| Neo4j Java Driver | Minimum Java runtime of the driver branch |
| Neo4j Server | Supported JVM for the exact server version |
| Build and CI | JDK used for compiling, testing, and packaging |
| Production | Actual JDK inside the image/container running the application and database |

For Neo4j 2025.01, you also need to check upgrade prerequisites from 5.26 LTS, such as migrating the cluster discovery service from v1 to v2 before upgrading. These requirements belong to database operations and cannot be resolved merely by updating Java dependencies.

## 5. Release Notes Sources to Read

An SDN upgrade should include reading documentation from both the Spring and Neo4j sides. Each source answers a different set of questions.

| Source | What Information to Look For |
|---|---|
| Spring Boot Release Notes | Dependency upgrades, Java baseline, auto-configuration, property changes, deprecations, and breaking changes |
| Spring Boot Managed Dependency Coordinates | Actual versions Boot manages for SDN, Driver, and Spring libraries |
| Spring Data Release Notes | Common changes across Commons and the release train |
| Spring Data Neo4j Reference / Changelog | Mapping, repository, template, transaction, query APIs, and dependency upgrades |
| Neo4j Java Driver Upgrade Guide / Changelog | Breaking changes between driver majors, Java baseline, Bolt, APIs, and behavior |
| Neo4j Server Upgrade & Migration Guide | Cypher changes, store format, clustering, authentication, configuration, Java runtime, and database upgrade procedure |
| Neo4j Cypher Compatibility | Syntax, functions, clauses, and behavior by Cypher/server version |

Do not read only the What's New page of the target version. When upgrading across multiple major/minor versions, read the notes from the current version to the target version, including intermediate steps.

### Order for Reading Release Notes

1. Record the current resolved versions in the build and the running server version.
2. Choose the target versions of Spring Boot and Neo4j Server.
3. Open Boot release notes from the current version through the target version.
4. Cross-check the dependencies managed by the target Boot version.
5. Read the corresponding Spring Data release train and SDN changelog.
6. Read the Neo4j Java Driver upgrade guide, especially when changing major versions from 5.x to 6.x.
7. Read the Neo4j Server upgrade guide for each server upgrade step.
8. Record breaking changes, deprecations, default changes, and operational requirements relevant to the application.
9. Create a test plan for each impactful change.

### Which Keywords to Search For in Release Notes?

- Breaking changes: APIs or behavior that are no longer compatible.
- Deprecated / Removed: old APIs that now emit warnings or have been deleted.
- Dependency upgrades: library versions changed by Boot or SDN.
- Java: new JDK requirements or changed Java APIs.
- Bolt / Protocol: communication protocol changes.
- Cypher: syntax, functions, clauses, or semantics.
- Transaction / Bookmark: transaction behavior and causal consistency.
- Mapping / Repository: changes in how SDN hydrates, persists, or generates queries.
- Store format / Cluster: changes affecting the database and operations.
- Configuration / Default: properties, default values, or configuration changes.

After finding a relevant entry, read the surrounding explanation and migration instructions. A dependency upgrade headline may transitively pull in a Java baseline change or API change.

## 6. Building a Matrix for a Specific Project

Do not record only version numbers. A good matrix needs a verification source and a check status:

| Component | Current | Target | Verification Source | Status |
|---|---|---|---|---|
| Spring Boot | 3.5.16 | 4.2.0 | Boot release notes and BOM | Not checked |
| Spring Framework | 6.2.19 | 7.1.0 | Boot BOM, Framework requirements | Not checked |
| Spring Data Neo4j | 7.5.13 | 8.2.0 | Spring Data BOM, SDN dependencies | Not checked |
| Neo4j Java Driver | 5.28.13 | 6.3.0 | Boot BOM, Driver upgrade guide | Not checked |
| Neo4j Server | 5.26 LTS | 2025.10 | Driver compatibility, Server upgrade guide | Not checked |
| Application Java | 17 | 17 or higher | Boot and Driver requirements | Not checked |
| Database Java | 17 | 21 or 25 | Neo4j Server requirements | Not checked |

Statuses you can use:

- PASS: confirmed by documentation and appropriate tests.
- REVIEW: supported, but requires reading further migration notes or verifying behavior.
- BLOCKED: incompatible version or requirement.
- NOT APPLICABLE: that component or feature is not used.

Do not mark PASS just because the application compiles. Connection tests and integration tests against the exact target Neo4j Server are required.

## 7. Identifying the Actual Versions Used by the Build

The version declared in a build file is not necessarily the final resolved version. A version may come from:

- A Spring Boot parent or dependency BOM.
- The Spring Data BOM.
- Another imported BOM.
- An explicit dependency version.
- A Gradle version catalog or dependency constraint.
- A transitive dependency of another library.

Therefore, inspect the dependency graph after the build tool finishes resolving it.

### Maven

View the dependency tree for the three key components:

```bash
./mvnw dependency:tree \
  -Dincludes=org.springframework.data:spring-data-neo4j,org.neo4j.driver:neo4j-java-driver,org.springframework:spring-core
```

View the effective POM to check version management:

```bash
./mvnw help:effective-pom
```

In Windows PowerShell, use `mvnw.cmd` instead of `./mvnw` if your project's wrapper is a batch file.

### Gradle

View the runtime dependency tree:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

View why a specific version was selected:

```bash
./gradlew dependencyInsight --dependency spring-data-neo4j --configuration runtimeClasspath
./gradlew dependencyInsight --dependency neo4j-java-driver --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-core --configuration runtimeClasspath
```

If the result differs from the version in the Boot BOM, find which dependency forced the version or brought another BOM into the build.

## 8. Managing Dependencies Properly with Spring Boot

When using Spring Boot, declare the starter and let the BOM manage versions:

```xml
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>4.2.0</version>
    <relativePath/>
</parent>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-neo4j</artifactId>
    </dependency>
</dependencies>
```

You do not need to declare separate versions for `spring-data-neo4j` or `neo4j-java-driver` if Boot's dependency management already manages them.

If using Gradle with the Spring Boot plugin:

```kotlin
plugins {
    id("org.springframework.boot") version "4.2.0"
    id("io.spring.dependency-management") version "1.1.7"
}

dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-neo4j")
}
```

If not using Spring Boot, you can import the Spring Data BOM directly:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.data</groupId>
            <artifactId>spring-data-bom</artifactId>
            <version>2026.1.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

When using the standalone Spring Data BOM, you must ensure Spring Framework and other foundational dependencies are compatible with the release train. The Spring Data BOM does not replace the Spring Boot BOM.

### When You Need to Override the Spring Data BOM in Boot

Spring Boot allows using the `spring-data-bom.version` property to select a Spring Data release train different from the default managed by Boot. Use this only with a specific reason, such as needing a released SDN bug fix that is not yet included in the current Boot BOM.

Before overriding:

1. Check the minimum Spring Framework version required by the target SDN version.
2. Check Spring Data Commons in the same train.
3. Check the Neo4j Java Driver used by that SDN version.
4. Check whether Boot auto-configuration remains compatible.
5. Run the dependency tree check and integration tests.

Do not use this property to pull a newer SDN into an older Boot if SDN requires a newer Spring Framework major version. Overriding the BOM does not automatically upgrade Spring Framework to the matching generation.

## 9. Reading Driver–Server Compatibility Correctly

Neo4j Java Driver uses Bolt to communicate with Neo4j Server. Driver documentation publishes compatibility by major line:

| Driver Line | Server Compatibility Stated in Current Documentation |
|---|---|
| 5.28 | Forward-compatible with Neo4j 2025.x and 2026.x |
| 6.x | Neo4j 4.4.x, 5.x, 2025.x, and 2026.x |

This is connection and protocol compatibility. You still need to check the specific server version, especially when using new features or older server versions.

For example:

- Driver 6.x can connect to Neo4j 5.x, but a query using `SEARCH` or syntax available only in Neo4j 2026 will still not run on a 5.x server.
- Driver 5.28 is forward-compatible with 2025/2026 servers, but that does not mean new Java APIs introduced only in Driver 6.x will appear in Driver 5.28.
- A server may accept a Bolt connection yet reject procedures, functions, or syntax not yet supported by that server version.

When upgrading the server, read the Cypher deprecations/additions/removals section and inspect every custom query in `@Query`, `Neo4jClient`, and `Neo4jTemplate`.

## 10. Example of Reading Release Notes When Upgrading from Boot 3.5 to Boot 4.2

Suppose the application is on the following version set:

```text
Spring Boot             3.5.16
Spring Framework        6.2.19
Spring Data Neo4j       7.5.13
Neo4j Java Driver       5.28.13
Neo4j Server            5.26 LTS
```

The target is:

```text
Spring Boot             4.2.0
Spring Framework        7.1.0
Spring Data Neo4j       8.2.0
Neo4j Java Driver       6.3.0
Neo4j Server            2025.10
```

Do not replace all versions at once and just run a compile. Divide them into change groups:

### Group 1: Spring Boot and Spring Framework

Boot 4.2.0 moves to Spring Framework 7.1.0 and Spring Data 2026.1.0. Read Boot 4.0, 4.1, and 4.2 release notes so you do not miss changes from intermediate versions.

Cross-check:

- Java baseline and build plugins.
- Deprecated or removed Spring Framework APIs.
- Auto-configuration and configuration properties.
- Package/module or starter changes.
- Test infrastructure, transactions, and observability.

### Group 2: SDN 7.5 to 8.2

SDN 8.2 belongs to Spring Data 2026.1 and requires Spring Framework 7.1.0. Read the SDN changelog and upgrade notes to identify changes in mapping, repositories, template, client, and transactions.

Do not look only for annotation changes. A change in Spring Data Commons can affect repository behavior even if SDN does not rename an API.

### Group 3: Driver 5.28 to 6.3

This is a major change. Read the Driver 5.28-to-6.x upgrade guide and changelog. Check:

- Java baseline.
- Deprecated or removed APIs.
- Handling of values, records, and type mapping.
- Authentication, encryption, and TLS.
- Metrics, logging, tracing, and observation.
- Reactive APIs and session/transaction behavior.

If the application uses the Driver directly outside SDN, inspect every place that creates a `Driver`, `Session`, `Transaction`, or calls driver APIs. Even if you only use SDN abstractions, you still need to test behavior because the driver is SDN's underlying dependency.

### Group 4: Neo4j Server 5.26 to 2025.10

Read the guide for upgrading from Neo4j 5.26 LTS to 2025.01 and subsequent 2025.x releases.

Examples of conditions to verify:

- Neo4j 2025.01 requires Java 21 for the database JVM; 2025.10 supports Java 21 and Java 25.
- Cluster discovery service v1 is removed starting in 2025.01; migrating to v2 must be completed before upgrading.
- Store format needs to be reviewed, especially for older databases and Enterprise environments.
- Cypher queries, procedures, and configurations may need updates.

A new driver only addresses the connection layer. It does not automatically convert store formats, change cluster discovery, or fix Cypher queries.

### Output of Reading Release Notes

After reading, create a change list with owners and evidence:

| Change | Impact | Action Required |
|---|---|---|
| Spring Framework 7.1 | May affect APIs or integration | Compile, test context, test transactions |
| SDN 8.2 | May affect mapping/repositories | Integration test entities, relationships, custom queries |
| Driver 6.3 | Major API and runtime changes | Check direct API calls, test Bolt/TLS/auth |
| Neo4j 2025.10 | Server JVM and feature changes | Prepare Java 21/25, cluster, store, Cypher |

## 11. Upgrade Order and Risk-Reduction Strategy

Neo4j recommends upgrading the Driver before upgrading the Server when possible, because rolling back an application is usually easier than rolling back a database. Driver 5.28 is also forward-compatible with Neo4j 2025/2026, enabling some systems to roll out in stages.

For SDN applications, add one constraint: the Driver is a dependency used by SDN. Do not arbitrarily override the Driver major version while keeping SDN unchanged if that pair has not been confirmed compatible.

A plan can be divided into phases:

1. **Preparation:** capture the dependency tree, back up the database, verify restore, build the matrix, and run baseline tests.
2. **Application upgrade:** upgrade Boot/SDN/Driver together using a compatible BOM set, keeping the server on its current version if the target driver supports that server.
3. **Application testing:** run integration tests against the exact current server version, verifying mapping, transactions, queries, clustering, and authentication.
4. **Database preparation:** check the server Java runtime, cluster discovery, store format, plugins, extensions, and Cypher migrations.
5. **Server upgrade:** follow the Neo4j upgrade guide, monitoring logs and cluster status.
6. **Post-upgrade testing:** run smoke tests, repository integration tests, query regression tests, and performance checks.

If the application is on SDN 7.x and needs to move to SDN 8.x, do not force Driver 6.x alone into SDN 7.x to go first. Use the version set confirmed compatible by the Boot BOM or SDN release train, then test the entire application.

## 12. Tests Needed Before and After Upgrading

### Dependency and Startup Tests

- The build resolves the expected Boot, Framework, SDN, and Driver versions.
- The application context starts with a production-like Neo4j configuration.
- The driver connects to the exact target server version.
- Authentication, TLS, and routing work.

### SDN Mapping and Persistence Tests

- Create, read, update, and delete nodes.
- Save simple relationships and relationships with properties.
- Verify identity, version, and optimistic locking.
- Verify projections and custom repository queries.
- Verify custom Cypher and DTO mapping.

### Transaction and Cluster Tests

- Commit and rollback.
- Read-your-writes and bookmarks.
- Read-only transactions, routing to replicas.
- Retries on transient failures.
- Transaction timeouts and connection errors.

### Neo4j Feature Tests

- Indexes and constraints.
- Cypher functions/procedures in use.
- Vector/full-text/spatial search if applicable.
- APOC or external plugins.
- Store format and cluster behavior.

### Operational Tests

- Health checks and readiness.
- Metrics, logging, and tracing.
- Connection pool and session lifecycle.
- Backup/restore.
- Latency and query plans of critical queries.

Mock repositories are not sufficient to verify an SDN or Driver upgrade. Integration tests against a real Neo4j Server are required, typically using Testcontainers or a staging environment whose version matches production.

## 13. Common Mistakes When Reading a Compatibility Matrix

| Mistake | Why It Is Wrong | How to Handle It |
|---|---|---|
| Picking the latest SDN without checking Boot | SDN may require a newer Spring Framework major version | Cross-check Boot BOM, Framework, and SDN dependencies |
| Upgrading only `spring-data-neo4j` without upgrading Commons | Spring Data modules are released as a release train | Use the Boot BOM or Spring Data BOM |
| Overriding the Driver major version independently of SDN | SDN may be built/tested against a different driver line | Use compatible dependency management and check the dependency tree |
| Assuming all Cypher queries will run just because the Driver connects | Bolt compatibility differs from Cypher feature compatibility | Read Cypher compatibility notes and test queries |
| Reading release notes only for the target version | You may miss migration steps in intermediate versions | Read all release notes between source and target |
| Using milestone or RC releases in production like GA | APIs and dependencies may still change | Choose GA/service releases unless a specific policy applies |
| Inferring server JDK from application JDK | The two JVMs have independent requirements | Check Boot/Driver and Neo4j Server separately |
| Upgrading the database without reading the migration guide | You may miss store format or cluster prerequisites | Follow a server upgrade checklist |
| Running only a compile check | Compiling does not verify Bolt, Cypher, mapping, or transactions | Run integration and regression tests |
| Not inspecting resolved dependencies | Transitive dependencies can override expected versions | Use Maven dependency tree or Gradle `dependencyInsight` |

## 14. Checklist Before Locking a Version Set

1. Have you recorded the actual versions of Boot, Framework, SDN, Driver, Server, and JDK?
2. Does the Boot BOM manage the exact SDN and Driver resolved by the build?
3. Is SDN compatible with Spring Framework and Spring Data Commons in the same release train?
4. Does the Driver support the exact Neo4j Server version?
5. Are the Cypher queries and procedures supported by the target server?
6. Do the application JVM and Neo4j Server JVM meet their respective requirements?
7. Have you read the release notes for all intermediate versions?
8. Have you reviewed breaking changes, deprecations, removals, and default changes?
9. If upgrading the server, have you checked store format, clustering, plugins, and backup/restore?
10. Has the dependency tree been saved for review?
11. Do integration tests run against the exact target Neo4j Server version?
12. Do you have an application rollback plan and a database recovery plan?

## 15. Self-Check

1. Why can't you simply pick the latest versions of Boot, SDN, Driver, and Neo4j Server independently?
2. Which dependencies does the Spring Boot BOM manage in an SDN application?
3. What problem does the Spring Data release train BOM solve when modules have different version numbers?
4. Why must SDN 8.2 be paired with the appropriate Spring Framework generation?
5. Which Neo4j Server lines does Driver 6.x currently support?
6. Does Driver–Server Bolt compatibility guarantee that all Cypher queries in the application will run? Why?
7. Why must the application JVM and the Neo4j Server JVM be checked separately?
8. When upgrading from SDN 7.5 to 8.2, which release notes sources should you read?
9. Why is it necessary to inspect the dependency tree after the build resolves dependencies?
10. Why shouldn't you override the major version of the Neo4j Java Driver independently of SDN?
11. When upgrading Neo4j 5.26 to 2025.01, what server-side requirements must be considered?
12. Why is a successful compile not enough to conclude an upgrade is safe?

By reading release notes layer by layer and confirming constraints via the dependency graph, learners can build an evidence-based Boot–SDN–Driver–Neo4j matrix, detect version conflicts early, and organize upgrades in testable, rollback-safe stages.

## References

- [Spring Boot — Managed Dependency Coordinates](https://docs.spring.io/spring-boot/appendix/dependency-versions/coordinates.html)
- [Spring Boot 4.2.0 — Release Notes](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.2-Release-Notes)
- [Spring Data Neo4j — Dependencies](https://docs.spring.io/spring-data/neo4j/reference/dependencies.html)
- [Spring Data Neo4j 7.5 — Dependencies](https://docs.spring.io/spring-data/neo4j/reference/7.5/dependencies.html)
- [Spring Data 2026.1.0 — Generally Available](https://spring.io/blog/2026/11/19/spring-data-2026-1-0-generally-available/)
- [Spring Data Neo4j — Releases and Changelog](https://github.com/spring-projects/spring-data-neo4j/releases)
- [Neo4j Java Driver — Installation and Server Compatibility](https://neo4j.com/docs/java-manual/current/install/)
- [Neo4j Java Driver — Upgrade from Older Versions](https://neo4j.com/docs/java-manual/current/upgrade/)
- [Neo4j Java Driver — Releases](https://github.com/neo4j/neo4j-java-driver/releases)
- [Neo4j Operations Manual — System Requirements](https://neo4j.com/docs/operations-manual/current/installation/requirements/)
- [Neo4j Upgrade and Migration Guide — From 5.26 LTS to 2025.01 and later](https://neo4j.com/docs/upgrade-migration-guide/current/version-2025-2026/upgrade/)
- [Neo4j Cypher Manual — Deprecations, Additions, Removals and Compatibility](https://neo4j.com/docs/cypher-manual/current/deprecations-additions-removals-compatibility/)
