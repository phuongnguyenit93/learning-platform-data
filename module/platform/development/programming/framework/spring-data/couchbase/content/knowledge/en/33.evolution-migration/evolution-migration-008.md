# Upgrading Spring Boot, Spring Data Couchbase, and the Java SDK Using a Compatibility Matrix

## 1. Scenario: Upgrading One Dependency Breaks Couchbase at Runtime

A course-enrollment service uses **Spring Boot**, **Spring Data Couchbase**, and the **Couchbase Java SDK**. It stores enrollments through `CouchbaseRepository`, runs SQL++ queries via `CouchbaseTemplate`, calls the KV SDK when CAS is needed, and runs a reactive stream handling enrollment events.

The team discovers a critical patch in a newer Java SDK version. A pull request changes only:

```xml
<dependency>
    <groupId>com.couchbase.client</groupId>
    <artifactId>java-client</artifactId>
    <version>3.x.y</version>
</dependency>
```

The build passes, yet at runtime the service hits `NoSuchMethodError`, `ClassNotFoundException`, broken queries, or transaction/connection timeouts after deployment. Another team upgrades Spring Boot while pinning an older Spring Data Couchbase version, leaving the classpath with artifacts from different release trains.

The issue is not whether **one dependency has a newer version**. The issue is that the entire set of libraries, the Java runtime, and Couchbase Server must form **a verified compatible combination**.

This lesson in the **Evolution and Migration** chapter of `SPRING_DATA_COUCHBASE` focuses on building a long-lived, maintainable Couchbase access layer: document mapping, repositories, `CouchbaseTemplate`, SQL++, bucket/scope/collection design, indexes, TTL, CAS, transactions, reactive APIs, and observability.

> **Core principle:** start from your chosen Spring Boot version, let Boot's BOM manage the Spring Data release train and Couchbase Java SDK; override only with explicit justification after checking vendor matrices, the resolved dependency graph, and integration tests.

### 1.1. Learning Objectives

After this lesson, you will be able to:

1. Identify the dependency layers that make up a complete **compatibility matrix**.
2. Read Spring Boot managed dependency coordinates, Spring Data release trains, and Couchbase SDK/Server compatibility docs accurately.
3. Distinguish **declared**, **managed**, and **actually resolved** versions on `runtimeClasspath`.
4. Upgrade using Maven or Gradle without mixing incompatible library trains.
5. Classify patch/minor/major changes and their impact across Java, Boot, Spring Data, SDK, Reactor, Netty, and Jackson.
6. Test mapping, Repositories, Templates, SQL++, KV CAS, TTL, transactions, reactive flows, TLS, and query plans.
7. Execute canaries, non-destructive rollbacks, and archive release evidence.

## 2. Six Compatibility Axes to Treat as One System

A service can be described by the tuple:

```text
(JDK, Spring Boot, Spring Framework, Spring Data train,
 Spring Data Couchbase, Couchbase Java SDK, Couchbase Server)
```

In practice, it also includes Reactor, Netty, Jackson, Micrometer, TLS/native transports, build tools, JUnit/Testcontainers, and other integration libraries.

```mermaid
flowchart TD
    JDK["JDK / JVM runtime"] --> BOOT["Spring Boot + dependency BOM"]
    BOOT --> FW["Spring Framework"]
    BOOT --> DATA["Spring Data release train"]
    DATA --> SDC["Spring Data Couchbase"]
    BOOT --> SDK["Couchbase Java SDK 3.x"]
    SDC --> SDK
    SDK --> CORE["Couchbase core-io / Netty / Reactor"]
    SDK --> SERVER["Couchbase Server / Capella"]
    BOOT --> TEST["Testing / Actuator / Jackson / Micrometer"]
    SDC --> MAP["Mapping / Repository / Template / Reactive"]
    MAP --> SERVER
```

This diagram shows **responsibility and compatibility relationships**, not the exact Maven/Gradle dependency graph of every release.

| Axis | Question to answer | Where to verify |
| --- | --- | --- |
| JDK | Do Boot and the SDK support the same JVM/runtime version? | Spring Boot System Requirements; Couchbase SDK Compatibility |
| Spring Boot | Which starters, auto-configurations, and BOM apply? | Boot documentation; dependency coordinates |
| Spring Framework | Is the framework version aligned with the release train? | Boot BOM and Spring Data docs |
| Spring Data train | Are Commons, Couchbase, and sibling modules from the same generation? | Spring Data release train/BOM |
| Spring Data Couchbase | Are Repository, converter, Template, transaction, and reactive APIs compatible? | Spring Data Couchbase reference/migration notes |
| Couchbase Java SDK | Do the SDK version and transitives fit the stack? | Boot managed versions; SDK release notes |
| Couchbase Server | Does the server support the protocol and features the service uses? | Couchbase Server/SDK compatibility matrix |
| Reactor/Netty/Jackson | Are there dependency conflicts or API/transport changes? | Resolved dependency graph, release notes, tests |

### 2.1. Connecting Successfully Does Not Prove Full Feature Compatibility

A successful `Cluster.connect(...)` checks only part of bootstrap, TLS, and authentication. It does not prove:

- SQL++ runs cleanly on the target bucket/scope/collection.
- Indexes are online and query plans are healthy.
- Custom converters, `@TypeAlias`, and `@Version` preserve metadata.
- Transactions, CAS, and durability enforce the expected semantics.
- Reactive publishers preserve retry and backpressure behavior.
- New SDK features are supported by the deployed Couchbase Server.
- Commit-ambiguous timeouts are reconciled properly.

**Compatibility has multiple layers:** build, binary linkage, startup, protocol, features, and business correctness.

## 3. Reference Matrix: Spring Boot → Spring Data Couchbase → Java SDK

### 3.1. Examples of Combinations Managed by the Spring Boot BOM

The table below summarizes **versions documented in managed dependencies for the stated Boot branches**, not a promise that cells can be mixed arbitrarily. For every real release, check the exact BOM for the specific patch release you intend to adopt.

| Referenced Spring Boot release | Boot-managed Spring Data Couchbase | Boot-managed Couchbase Java SDK `java-client` | Notes |
| --- | --- | --- | --- |
| **3.4.13** | **5.4.x** | **3.7.9** | A combination from the Boot 3.4 line |
| **3.5.16** | **5.5.13** | **3.8.3** | A combination from the Boot 3.5 line |
| **4.0.10** | **6.0.9** | **3.9.3** | A combination from the Boot 4.0 line |
| **4.1.3** | **6.1.3** | **3.11.4** | A combination from the Boot 4.1 line |

Reference sources per branch:

- [Spring Boot 3.4 managed dependency coordinates](https://docs.spring.io/spring-boot/3.4/appendix/dependency-versions/coordinates.html).
- [Spring Boot 3.5 managed dependency coordinates](https://docs.spring.io/spring-boot/3.5/appendix/dependency-versions/coordinates.html).
- [Spring Boot 4.0 managed dependency coordinates](https://docs.spring.io/spring-boot/4.0/appendix/dependency-versions/coordinates.html).
- [Spring Boot 4.1 managed dependency coordinates](https://docs.spring.io/spring-boot/4.1/appendix/dependency-versions/coordinates.html).

**Note:** branch documentation pages update as Spring ships maintenance releases. Therefore these numbers are **point-in-time examples**, not a static eternal matrix; a `3.5.5` patch may manage a different SDK patch than `3.5.16`. Always inspect the BOM/coordinates for your **exact release** and record the resolved graph in your change log.

### 3.2. Older Lines to Illustrate Major/Minor Relationships

The Spring Data Couchbase compatibility docs list examples:

| Spring Boot | Spring Data Couchbase | Java SDK declared by Spring Data Couchbase in that branch |
| --- | --- | --- |
| 3.2.x | 5.2.x | 3.3.x per branch docs |
| 3.3.x | 5.3.x | 3.6.x |
| 3.4.x | 5.4.x | 3.7.x |

Source: [Spring Data Couchbase — Installation & Configuration](https://docs.spring.io/spring-data/couchbase/reference/couchbase/configuration.html).

**Never mix arbitrarily**—such as pairing Boot 3.2 with Spring Data Couchbase 6.1 merely because both exist on Maven Central. Release trains tie together Spring Framework, Data Commons, and matching APIs. A newer SDK may support newer Servers, yet that **does not prove** an older Spring Data version works with all new SDK methods or overridden transitives.

### 3.3. Distinguish Spring Data's “Compile Dependency” From Boot's “Managed Version”

At least three version sources exist:

1. **Spring Data Couchbase POM:** declares the SDK and dependencies that the module was built and tested against.
2. **Spring Boot dependency management/BOM:** can override/manage the SDK version chosen in a Boot application.
3. **Actual dependency resolution:** what Gradle/Maven ultimately resolves given direct dependencies, constraints, BOMs, exclusions, and overrides.

Consequently, the right question is not merely “Which SDK does Spring Data 5.5 require?” from one doc page; also ask **“Which `java-client` and `core-io` versions is the application actually running with?”**.

When upgrading via a Spring Boot starter without **explicitly overriding the SDK version**, Boot's BOM is normally the safest starting point.

## 4. The Matrix Includes More Than Three Libraries: Add JDK and Couchbase Server

### 4.1. The JVM Is a Shared Baseline Constraint

For example, Spring Boot 4.0 requires at least Java 17 per [Spring Boot 4.0 System Requirements](https://docs.spring.io/spring-boot/4.0/system-requirements.html). Couchbase Java SDK 3.x may still support older JDKs in some lines, yet **just because the SDK runs on Java 8 does not mean a Boot 4 app can run on Java 8**.

The production JVM must satisfy:

```text
JDK runtime
  ∈ (JDKs supported by Boot)
  ∩ (JDKs supported by Spring Framework/Data)
  ∩ (JDKs supported by Java SDK)
  ∩ (JDKs supported by containers/build plugins/agents)
```

An empty intersection means no valid combination exists.

**Caution:** “SDK runs on Java 8” is a property of the SDK alone, not a recommendation to run modern Spring Boot apps on Java 8.

### 4.2. Couchbase Server / Capella Is an Independent Axis

The Couchbase Java SDK compatibility matrix defines **supported**, **compatible**, and **unsupported** statuses for Server/SDK pairs. A feature may require:

- Both Couchbase Server and the SDK supporting scopes/collections.
- An SDK supporting a query feature that an older Server has not implemented yet.
- Server 7.6/8.0 supporting capabilities an older SDK does not know how to invoke.
- Capella differing in Server versions, permissions, or features from self-managed clusters.

Source: [Couchbase Java SDK — Compatibility](https://docs.couchbase.com/java-sdk/current/project-docs/compatibility.html).

Never make blanket statements like “SDK 3.x is compatible with every Server 7.x/8.x.” Verify the **actual version pair and features in use**. Server End-of-Life status also governs supportability, even if basic socket connections still succeed.

### 4.3. Features Have Their Own Version Thresholds

An SDK may connect to a Server while newer APIs require specific feature thresholds:

| Feature | Layer to check | Mandatory test |
| --- | --- | --- |
| KV CRUD/CAS | SDK API, Server KV protocol | Insert/Get/Replace with CAS |
| SQL++ queries | Query Service, SDK, indexes | Parameterized queries, consistency, `EXPLAIN` |
| Scopes/collections | Server/keyspace, Spring Data mapping | CRUD in exact scope/collection |
| Sub-document | SDK KV API, path rules | Multi-spec, CAS, type mismatches |
| TTL/expiry | SDK options, Server retention | Expiry preserved after mutations |
| Durability | Server capabilities, SDK API | Write durability per SLA |
| Distributed transactions | Server/SDK/Spring Data transaction support | Multi-document atomic updates, retries |
| Reactive APIs | Reactor, SDK reactive bridge, Spring Data reactive | Subscription/error/backpressure tests |
| Vector/search-specific features | Server feature, SDK release, service/index | Real feature integration test |

Never lump every feature under one word “compatible” and assume all semantics hold automatically.

## 5. Classifying Upgrade Types and Risk Levels

| Change | Example | Common risks |
| --- | --- | --- |
| Boot patch on same line | 3.5.a → 3.5.b | Transitives/auto-config shift; run regressions |
| Java SDK 3.x minor | 3.8.x → 3.9.x | API/behavior/feature, Netty, and `core-io` changes |
| Spring Data Couchbase minor | 5.4 → 5.5 | Converters, repository queries, Data Commons |
| Boot major | 3.x → 4.x | Spring Framework/Data train, auto-config, starters, Jakarta/Jackson/testing shifts |
| JDK LTS upgrade | 17 → 21/25 within support | JVM flags, TLS, native transports, toolchains |
| Couchbase Server upgrade | 7.x → 8.x when supported | Index/query plans, security, cluster features |
| SDK major migration | 2.x → 3.x | Major API/client config/semantics overhaul; dedicated plan |
| SDK override for security fix | Boot-managed 3.a → 3.b | Version skew in the runtime dependency graph |

Risk depends on **combination and workload**, not merely semantic version digits. A patch bumping Netty transport can affect TLS/networking; a major Boot upgrade may compile easily in small apps yet alter auto-configuration at runtime.

### 5.1. Do Not Jump JDK, Boot, SDK, and Server in One Pull Request

An all-at-once jump:

```text
JDK 17 -> JDK 25
Boot 3.4 -> Boot 4.1
Spring Data 5.4 -> 6.1
SDK 3.7 -> 3.11
Server 7.2 -> 8.0
```

may sound tidy in theory yet is painful to diagnose when anything breaks. Whenever possible, split into evidence-backed stages; at each stage measure the dependency graph, tests, latency, and rollback readiness.

Do not split upgrades in a way that creates **unsupported intermediate combinations**. Follow the matrix order: for example, when upgrading a Boot major version that shifts the Spring Data release train, upgrade them together in **one BOM-managed step**, then test thoroughly.

## 6. Matrix Verification Process Instead of Copying Static Version Lists

A repeatable cycle:

```mermaid
flowchart TD
    A["Inventory actual JDK/Boot/Data/SDK/Server versions"] --> B["Select supported target Boot release"]
    B --> C["Check Boot managed dependency coordinates"]
    C --> D["Read Spring Data release train + SDC migration notes"]
    D --> E["Read Java SDK release notes + Server compatibility"]
    E --> F{"Tuple supported with required features?"}
    F -->|No| G["Pick another target or split phases"]
    G --> B
    F -->|Yes| H["Resolve dependency graph from real build"]
    H --> I{"Runtime graph clean and as expected?"}
    I -->|No| J["Fix BOM/overrides/exclusions and re-resolve"]
    J --> H
    I -->|Yes| K["Integration + concurrency + performance tests"]
    K --> L["Canary, monitor, roll out"]
```

### 6.1. Per-Environment Matrix Record

Sample review worksheet:

| Component | Baseline | Target | Evidence |
| --- | --- | --- | --- |
| JDK runtime | 17 | 21 | Boot + SDK requirements |
| Spring Boot | 3.4.x | 3.5.x | Exact Boot BOM |
| Spring Framework | Managed by Boot | Managed by Boot | Effective dependency graph |
| Spring Data train | Boot-managed | Boot-managed | Boot/Spring Data docs |
| Spring Data Couchbase | 5.4.x | 5.5.x | Resolved dependency graph |
| Couchbase Java SDK | 3.7.x | 3.8.x | Resolved `java-client` |
| Couchbase Server | Running version | Unchanged in this step | SDK/Server compatibility |
| Reactor/Netty/Jackson | Baseline resolved | Target resolved | Dependency tree diff |
| Query indexes & data | Existing | Unchanged in library-only step | Query smoke/`EXPLAIN` |

**Versions with `.x` suffixes denote branch examples only.** Substitute exact patch releases and artifact versions. Never copy a worksheet into an approval record without verifying your project's BOM, Server, features, and resolved dependency graph.

## 7. Maven: Let Spring Boot Manage Versions

### 7.1. Spring Boot 3.5.x Project Example

Starter-based `pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="
           http://maven.apache.org/POM/4.0.0
           https://maven.apache.org/xsd/maven-4.0.0.xsd">

    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.5.16</version>
        <relativePath/>
    </parent>

    <groupId>com.acme.learning</groupId>
    <artifactId>enrollment-service</artifactId>
    <version>1.0.0</version>

    <properties>
        <java.version>21</java.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-data-couchbase</artifactId>
        </dependency>

        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-test</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
```

This layout uses **one Spring Boot parent** to align versions. SDK artifacts arrive transitively via the starter; if your code imports SDK classes directly, declare `com.couchbase.client:java-client` **without a `<version>`**, letting the BOM govern it.

Verify your target Boot release and supported JDK before adopting; the version in the snippet is illustrative, not a directive requiring 3.5.16.

### 7.2. Maven Without the Boot Parent

In projects using a corporate parent, import the BOM inside `dependencyManagement`:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-dependencies</artifactId>
            <version>3.5.16</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Plugin configurations, Java toolchains, and dependency overrides are not automatically inferred solely from importing the BOM. Follow corporate policy, Spring Boot docs, and inspect `effective-pom` to confirm dependency management took effect as intended.

**Never import multiple conflicting Spring Data/Boot BOMs without understanding Maven's precedence rules.**

### 7.3. Never Pin Three Independent Versions by Guesswork

Anti-pattern:

```xml
<!-- Intentionally wrong strategy example; do not copy. -->
<dependency>
    <groupId>org.springframework.data</groupId>
    <artifactId>spring-data-couchbase</artifactId>
    <version>5.3.0</version>
</dependency>
<dependency>
    <groupId>com.couchbase.client</groupId>
    <artifactId>java-client</artifactId>
    <version>3.11.4</version>
</dependency>
```

If a project runs Spring Boot 4.x, pinning Spring Data 5.3.0 breaks release-train alignment severely. SDK 3.11.4 is a valid Maven artifact, yet **does not make a mismatched stack combination valid**.

Depending on purpose (security hotfix, bug fix), overriding the SDK may be permitted per documentation, but requires a deliberate plan rather than picking the highest version number.

## 8. Gradle: Dependency Management and Resolved Graphs

Example Gradle Kotlin DSL configuration:

```kotlin
plugins {
    java
    id("org.springframework.boot") version "3.5.16"
    id("io.spring.dependency-management") version "1.1.7"
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-couchbase")

    // If application code calls Couchbase Java SDK APIs directly:
    implementation("com.couchbase.client:java-client")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
}

tasks.test {
    useJUnitPlatform()
}
```

This example fits a Boot 3.5 + dependency-management plugin setup; when crossing Boot major versions, verify plugin and Gradle compatibility rather than **copying plugin versions blindly**. Projects may use Gradle's native `platform(...)` with the Boot BOM instead of the plugin; what matters is having one clear BOM strategy with no silent version clashes.

### 8.1. Distinguish Declared, Managed, and Resolved

In Gradle:

```kotlin
implementation("com.couchbase.client:java-client")
```

declares no explicit version. The BOM supplies the preferred version during resolution. If another module introduces a stricter constraint or version, the resolved result can shift.

**Always verify `runtimeClasspath`**, not just the text of `build.gradle.kts`.

### 8.2. Inspect the Dependency Graph via CLI

The commands below are **examples to run inside a real project**, not executed while authoring this lesson:

```bash
./gradlew dependencies --configuration runtimeClasspath

./gradlew dependencyInsight \
  --dependency spring-data-couchbase \
  --configuration runtimeClasspath

./gradlew dependencyInsight \
  --dependency java-client \
  --configuration runtimeClasspath

./gradlew dependencyInsight \
  --dependency core-io \
  --configuration runtimeClasspath

./gradlew dependencyInsight \
  --dependency reactor-core \
  --configuration runtimeClasspath
```

On Windows, invoke `gradlew.bat` using PowerShell/cmd line-continuation syntax; the `\` continuations above follow POSIX shell formatting.

Goal: see the **resolved version**, why it won (BOM/constraint/conflict resolution), and which module pulled in any competing version.

### 8.3. Maven Equivalents

```bash
mvn help:effective-pom

mvn dependency:tree \
  -Dincludes=org.springframework.data:spring-data-couchbase

mvn dependency:tree \
  -Dincludes=com.couchbase.client:java-client

mvn dependency:tree \
  -Dincludes=com.couchbase.client:core-io

mvn dependency:tree \
  -Dincludes=io.projectreactor:reactor-core
```

Across `maven-dependency-plugin` versions, `-Dincludes` filtering or tree output formatting can vary; when needed, dump the full dependency tree and search for exact artifacts.

### 8.4. Do Not Check `compileClasspath` Alone

Classic failure:

```text
Compile: com.couchbase.client:java-client 3.A
Runtime: com.couchbase.client:java-client 3.B
```

produces linkage errors at runtime even when CI compiles cleanly. Inspect `runtimeClasspath`, `testRuntimeClasspath`, container builds, shaded/fat JARs, and the deployed artifact itself. In Maven, verify scopes, dependency mediation, and `effective-pom`.

## 9. Overriding the Java SDK: Conditional Exception, Not Default Strategy

Spring Data Couchbase documentation notes that upgrading SDK 3.x beyond the module's compile dependency is supported in certain bug-fix scenarios. Even so, adding an override:

```xml
<dependency>
    <groupId>com.couchbase.client</groupId>
    <artifactId>java-client</artifactId>
    <version>3.x.y</version>
</dependency>
```

**does not mean the combination is certified simply because Maven resolved it.**

### 9.1. Pre-Override Checklist

- Why override: CVE, bug fix, feature, or Server requirement?
- What do your running Spring Data Couchbase and Boot versions recommend?
- Do SDK release notes mention relevant breaking or deprecated APIs?
- Is the Java runtime jointly supported by both SDK and Boot?
- Which versions do `core-io`, Netty, Reactor, and other transitives resolve to?
- Does any dependency constraint pull an older `java-client` back onto the classpath?
- Does custom application code call SDK APIs directly?
- Do integration tests pass against the target Couchbase Server across TLS, KV, SQL++, transactions, and reactive flows?
- Are canary/rollback plans and CVE approvals documented?

### 9.2. Never Force `core-io` Independently to Patch an Unexplained Bug

Couchbase JVM artifacts are tightly coupled. Forcing `core-io` from a different release while leaving `java-client` older invites binary incompatibilities.

Never assume arbitrarily bumping Reactor or Netty is harmless. Only alter transitive versions per official guidance and after verifying dependency alignment.

### 9.3. When an SDK Override Is Insufficient: Upgrade Boot/SDC via BOM

If the newer SDK is only cleanly supported alongside a newer Spring Data train or required for new Server features, upgrading the whole **Boot + Spring Data release train** per matrix is often safer than maintaining fragile exclusions and overrides.

Conversely, a targeted SDK security patch can be applied selectively with thorough testing when vendor guidance confirms compatibility. **Base decisions on evidence, not the largest version number.**

## 10. Phased Upgrades With Explicit Quality Gates

Avoid upgrading JDK, Spring Boot, Spring Data, SDK, and Couchbase Server simultaneously if avoidable. Equally, **never** split a Spring Boot major upgrade into a temporary combination misaligned with its BOM. Make every milestone a tested, compatible version tuple.

```mermaid
flowchart TD
    A["Lock baseline: runtime graph + Server + fixtures"] --> B["Pick target Boot release and BOM"]
    B --> C["Verify JDK, SDK, Spring Data, feature support"]
    C --> D{"Matrix valid?"}
    D -->|No| E["Pick another branch/phase"]
    E --> B
    D -->|Yes| F["Update build, config, source code"]
    F --> G["Convergence + compile + unit tests"]
    G --> H["Integration KV, mapping, query, reactive, transaction"]
    H --> I{"SLAs and correctness pass?"}
    I -->|No| F
    I -->|Yes| J["Staging + canary + monitoring"]
```

### 10.1. Reproducible Baseline

Capture before editing anything:

- JDK vendor/patch/runtime image and CI Java toolchain.
- Spring Boot, Spring Framework, Spring Data train, Spring Data Couchbase.
- Resolved versions of `java-client`, `core-io`, Netty, Reactor, Jackson.
- Couchbase Server/Capella version, edition, scopes/collections, and feature needs.
- Connection string mode, TLS/certificates, RBAC, timeout/retry configs.
- Indexes, query plans, CAS conflict/timeout rates, P95/P99 latency.
- Direct SDK paths, Repositories, Templates, SQL++, reactive, transactions.
- Legacy JSON fixtures, `schemaVersion`, `@TypeAlias`, TTL, and auditing behavior.

A build file listing the right versions **does not prove** the fat JAR or container runs those versions. Record final artifact fingerprints and deployed image tags.

### 10.2. Pick a Managed Target

Prefer a supported Spring Boot release and inherit Spring Data and Couchbase Java SDK versions from its BOM. Check sibling libraries such as Spring Cloud, Security, or tracing if used. Override the SDK only with compatibility proof and regression suites.

### 10.3. Separate Library Upgrades From Data Schema Changes

If upgrading Spring Data Couchbase necessitates converter adjustments, verify reading legacy JSON before enabling new writers. Never change document keys, aliases, `schemaVersion`, collections, and TTLs at the same time without a dedicated expand–migrate–contract plan.

### 10.4. Reversible Deployments

Validate in staging against a production-like Server and keyspace, then canary against baseline metrics. If regressions appear, roll back binaries/feature flags first—never delete data or alter schemas reflexively.

## 11. Spring Boot Major Upgrades: Check JDK, Starters, and Auto-Configuration

Upgrading Boot 3.x → 4.x spans Spring Framework/Data generations, build tool minimums, auto-configuration, test modules, and transitives. Never treat it as editing one line in `pom.xml`.

Areas to audit:

- JDK and Maven/Gradle plugin versions.
- Spring Framework, Data Commons, Couchbase starters, and reactive starters.
- `spring.couchbase.*`, `spring.data.couchbase.*`, and property binding.
- Jackson, Reactor/Netty, Micrometer, and Actuator.
- Custom `Cluster`/`CouchbaseClientFactory`/template beans.
- Entity scanning, custom conversions, query macros, and transactions.
- Spring Cloud, Spring Security, and AOT/native images if used.

If you encounter `NoSuchMethodError`, `NoClassDefFoundError`, or `BeanCreationException`, inspect the **resolved runtime graph** before blindly adding extra dependencies.

### 11.1. CI Java vs. Container Runtime Java

Boot 4.0 requires at least Java 17, yet choose a JDK supported jointly by Boot, the SDK, build plugins, container images, and monitoring agents. A CI build toolchain does not guarantee the runtime container image ships the matching JVM; verify both.

### 11.2. Starters Are Not Equivalent to Standalone Java SDK

`spring-boot-starter-data-couchbase` pulls in Spring Data mapping, repositories, and auto-configuration. `com.couchbase.client:java-client` provides only the Java SDK API. Dropping the starter to “avoid conflicts” can make Repository/Template beans vanish. Confirm your architecture before altering dependencies.

## 12. Connectivity, TLS, and Client Lifecycle After Upgrading

Illustrative Boot config:

```yaml
spring:
  couchbase:
    connection-string: couchbases://cb.example.internal
    username: ${COUCHBASE_USERNAME}
    password: ${COUCHBASE_PASSWORD}
  data:
    couchbase:
      bucket-name: learning
```

These are placeholders, not real credentials. Check exact property names and trust-store config against your target Boot/SDK versions. Never commit secrets or log tokens/passwords.

Checks to run:

1. Auto-configured `Cluster` initializes cleanly.
2. Reads/writes hit the right bucket, scope, and collection—not `_default` by mistake.
3. Holds necessary KV/Query/transaction privileges without excessive DDL admin rights.
4. TLS chain and hostname verification pass on the container base image.
5. DNS SRV, firewall ports, and private endpoints match cluster topology.
6. Re-measure bootstrap, connection, KV, and query timeouts.
7. No duplicate SDK `Cluster.connect(...)` instances created alongside the auto-configured cluster.
8. Graceful shutdown closes client threads and connections.
9. Actuator health, tracing, and metrics are not duplicated.

A Spring context booting cleanly proves nothing about online indexes, query permissions, or working transactions.

## 13. Mapping Regressions With `@Document`, `@TypeAlias`, and `@Version`

Minimal entity:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.TypeAlias;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;

@Document
@TypeAlias("enrollment")
public class EnrollmentDocument {
    @Id
    private String id;

    @Version
    private Long casVersion;

    private Integer schemaVersion;
    private String tenantId;
    private String status;

    protected EnrollmentDocument() {}

    public EnrollmentDocument(
            String id, Integer schemaVersion,
            String tenantId, String status) {
        this.id = id;
        this.schemaVersion = schemaVersion;
        this.tenantId = tenantId;
        this.status = status;
    }

    public String getId() { return id; }
    public Long getCasVersion() { return casVersion; }
    public Integer getSchemaVersion() { return schemaVersion; }
    public String getStatus() { return status; }
    public void setStatus(String next) { status = next; }
}
```

- `@Id` is the document key.
- `@TypeAlias` sets stored type identity when supported by the converter/type mapper.
- `schemaVersion` is the application's JSON structure version.
- `@Version` holds Couchbase CAS metadata; it is **not** `schemaVersion`.

After upgrading, use legacy JSON fixtures to assert:

- Entities materialize exact ID, CAS, and root/nested type metadata.
- `@Version` is non-null on persisted entities loaded for updates.
- Custom reading/writing converters preserve `Instant`, enums, and nullable fields.
- Auditing callbacks and TTL policies remain unchanged unless intended.
- Unknown fields are preserved if re-saving entities during rolling deployments.
- `schemaVersion` and type keys do not change unexpectedly just from a library bump.
- Stale entities are rejected when another writer updates first.

If serializer/mapping behavior changed across versions, treat it as a storage-contract change needing a compatibility reader or migration—not a bug to “fix” by clearing CAS.

## 14. Repository Queries, `CouchbaseTemplate`, and SQL++ Need Dedicated Tests

`findById` can use KV by document key. Derived queries, custom `@Query` methods, and several Template operations depend on SQL++, the query planner, indexes, type filters, and converters.

```java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.couchbase.repository.Query;

public interface EnrollmentRepository
        extends CouchbaseRepository<EnrollmentDocument, String> {

    @Query(
        "#{#n1ql.selectEntity} WHERE #{#n1ql.filter} " +
        "AND tenantId = $1")
    List<EnrollmentDocument> findByTenant(String tenantId);
}
```

This illustrates SpEL usage in supporting versions; verify exact syntax, parameter binding, SQL++ output, and metadata projection on your target Spring Data Couchbase release.

Checklist:

- Test both `findById` and `findByTenantId`/custom queries.
- Check generated SQL++ and confirm `@TypeAlias`/type filters still match legacy documents.
- Check `@Id`/CAS on entities returned by custom queries.
- Confirm scope/collection, tenant predicates, and indexes—never drop authorization predicates.
- Check `EXPLAIN` to confirm expected index usage.
- Verify paging/count queries, sorting, and projections.
- Test `CouchbaseTemplate` and SDK `cluster.query(...)` per access pattern.
- Verify scan consistency matches read-after-write needs.

```sql
EXPLAIN
SELECT META(e).id AS documentId, e.status
FROM `learning`.`training`.`enrollments` AS e
WHERE e.tenantId = $tenantId
  AND e.status = "PENDING";
```

**A slow query after upgrading** may stem from indexes or planner changes rather than KV SDK latency. Never add a primary index to mask a missing secondary index or alter query filters in ways that leak tenant data.

## 15. SDK KV: CAS, Sub-Document, TTL, and Durability

After bumping the Java SDK, test critical KV paths with fixtures on real Couchbase:

```java
import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;

var observed = collection.get(key);
var body = observed.contentAsObject();

body.put("status", "CONFIRMED");

collection.replace(
    key, body,
    replaceOptions().cas(observed.cas()));
```

Assumes `collection` and `key` come from an integration test fixture.

Checks:

1. Key-based `get/insert/replace/remove` work properly.
2. Matching CAS writes succeed; stale CAS writes fail without losing updates.
3. `mutateIn/lookupIn` handle nested paths/types, multi-spec calls, and CAS cleanly.
4. Atomic counters never substitute for business invariants like “remainingSeats non-negative.”
5. TTL/expiry is preserved or updated per policy.
6. Durability options match Server capabilities and SLAs.
7. Deleted/expired documents never fall back to unconditional `upsert`.
8. Not-found, path mismatch, CAS mismatch, auth, and timeout errors classify cleanly.

**CAS is an opaque token** comparing document revisions—not an incrementing counter and not `schemaVersion`. An SDK upgrade will not prevent lost updates if writers still `upsert` stale bodies.

### 15.1. Never Blindly Retry Commit-Ambiguous Timeouts

When a write may have applied on the server yet the response dropped, the client does not know the outcome. Blindly retrying a business command that decrements capacity can double-decrement. Use stable operation IDs, idempotency, and reconciliation; never lump ambiguous timeouts into the CAS-mismatch retry loop.

### 15.2. SDK Writes Outside Repositories Must Share the Concurrency Contract

If a Repository relies on `@Version` while an SDK writer writes without CAS, that writer breaks optimistic locking. Test Repository, Template, and SDK mutating the same key together; verify final JSON, CAS, and preserved sibling fields.

### 15.3. Re-Verify SDK Exception Classification After Version Changes

Different errors carry distinct meanings: `CasMismatchException` signals a stale CAS, `DocumentNotFoundException` may mean deleted or TTL-expired, and a timeout may mean an ambiguous commit if the request reached the Server. When upgrading the SDK, verify the exact exception hierarchy and retry behavior via integration tests on the **target version**. Never catch everything under one generic handler and retry forever; on CAS mismatch, re-read the body and re-evaluate business rules before the next mutation.

## 16. Reactive APIs: Upgrading SDK/Boot Also Changes the Reactor Environment

Systems may use `ReactiveCouchbaseRepository`, `ReactiveCouchbaseTemplate`, `Collection.reactive()`, and Reactor.

```java
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import reactor.core.publisher.Mono;

public interface ReactiveEnrollmentRepository
        extends ReactiveCouchbaseRepository<EnrollmentDocument, String> {}

public final class ReactiveEnrollmentService {
    private final ReactiveEnrollmentRepository repository;

    public ReactiveEnrollmentService(
            ReactiveEnrollmentRepository repository) {
        this.repository = repository;
    }

    public Mono<EnrollmentDocument> findById(String id) {
        return repository.findById(id);
    }
}
```

Test subscription lifecycle, cancellation, timeouts/deadlines, Reactor context/tracing, bounded concurrency, backpressure, error signals, and connection cleanup. Never call blocking SDK GET on an event-loop thread inside `Mono.map`.

### 16.1. Full-Cycle Retries on the New Version

```java
import java.time.Duration;
import org.springframework.dao.OptimisticLockingFailureException;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

public Mono<EnrollmentDocument> retryFullCycle(String id) {
    return Mono.defer(() -> readValidateAndSave(id))
        .retryWhen(
            Retry.backoff(2, Duration.ofMillis(30))
                .filter(OptimisticLockingFailureException.class::isInstance));
}
```

`readValidateAndSave` represents a business workflow placeholder in the service. This retry wraps the full GET–validate–CAS save cycle, not just `save(staleEntity)`. Still enforce a retry budget/deadline, and never apply it to ambiguous commits or non-idempotent side effects.

### 16.2. Never Default All Errors via `onErrorResume`

If an SDK upgrade changes exception classes, catching all errors and returning empty results masks authorization, mapping, or Query Service faults. Test distinguishing not-found, optimistic conflicts, timeouts, rejected schemas, and authorization failures.

## 17. Transactions: Compatible Versions Are Only Step One

Couchbase transactions also depend on Server features, SDK transaction APIs, and Spring Data transaction managers/contexts. After upgrading, prove:

- Decrementing capacity and creating enrollment commit in **one transaction**.
- Failures roll back cleanly with zero partial commits.
- Two transactions racing for the last seat never cause overbooking.
- Callback retries never send emails or charge payments twice.
- Operations requiring atomicity use the transaction-aware context properly.
- Commit-ambiguous timeouts reconcile via operation IDs.
- Durability, RBAC, and transaction timeouts match SLAs.
- Reactive transaction context is preserved across subscriptions.

Illustrative SDK pseudocode:

```java
cluster.transactions().run(ctx -> {
    var current = ctx.get(collection, capacityKey);

    // Validate business rules.
    // Call ctx.replace(...) and ctx.insert(...) inside the transaction context.
    // Never call collection.upsert(...) outside ctx and
    // assume it rolls back with the transaction.
});
```

Never copy `@Transactional` or transaction-manager code from a different Spring Data version without checking target docs. A plain SDK KV call outside the transaction context does not join a Spring-managed transaction just by sitting in the same Java method.

## 18. Server Compatibility, TLS, Capella, and Topology

An SDK may talk KV to an older Server while lacking support for a newer SQL++, Search, or transaction feature. Check [Couchbase SDK Compatibility](https://docs.couchbase.com/java-sdk/current/project-docs/compatibility.html) to verify the exact Server–SDK pair and features.

Verify:

- Server version, edition, feature flags, and EOL/support status.
- Capella/private endpoints, connection strings, TLS certificates/trust stores.
- DNS SRV/bootstrap, IPv4/IPv6, network/firewall ports.
- Availability of Index/Query/Search services needed for your workload.
- SDK upgrade defaults haven't altered timeout/retry/network assumptions.
- Container base image, CA bundle, and JDK security providers.
- JVM CPU, heap/direct memory, Netty I/O threads, and backpressure.
- Health/readiness of KV/Query/transactions, not only `Cluster.connect`.

Staging on a local Couchbase container does not replicate production TLS or topology; canaries must exercise real production connectivity.

## 19. Data Contracts Must Not Silently Change During a Library Upgrade

Upgrading Spring Data Couchbase can shift converters, default mappings, or query generation. Avoid changing at the same time:

- `schemaVersion`, field names/order, or numeric/date formats.
- `@TypeAlias` and stored `_class`.
- Document key/prefix or scope/collection.
- TTL/expiry policies.
- Index definitions or query semantics.
- Transaction boundaries or side effects.

When storage schemas must change, follow expand–migrate–contract:

```mermaid
flowchart TD
    A["Readers support old/new JSON"] --> B["Library upgrade tested on legacy fixtures"]
    B --> C["Enable new-format writers behind feature flag"]
    C --> D["Backfill with CAS + TTL + checkpoints"]
    D --> E{"Remaining legacy docs or writers?"}
    E -->|Yes| D
    E -->|No| F["Contract after rollback window"]
```

Library binary compatibility differs from data compatibility. A new SDK may connect cleanly while a new converter drops fields. New readers understanding legacy JSON do not guarantee old apps understand JSON written by new writers.

## 20. Test Matrix From Dependency Graph to Business Correctness

| Layer | Test | Pass criteria |
| --- | --- | --- |
| Build | Clean compile/package | Zero compile/linkage errors |
| Runtime | Effective dependency graph | Exact versions match target BOM |
| Startup | Spring context and auto-config | Cluster/Repository/Template beans healthy |
| Network | TLS, DNS, RBAC | Connects to exact cluster/keyspace |
| KV | Insert/Get/Replace/Remove | Body, CAS, and errors accurate |
| Mapping | Legacy JSON → entity → JSON | Preserves ID, CAS, type metadata, fields |
| Repository | KV `findById`, derived/custom queries | Accurate tenant/type/rows |
| Template/SDK | Fluent/query/custom KV | Semantics verified per API |
| SQL++ | Parameterized queries, consistency, `EXPLAIN` | Proper index, results, and latency |
| Subdoc | `mutateIn`/`lookupIn`/counters | Accurate paths, CAS, invariants |
| TTL/Durability | Expiry after mutation | Matches retention and SLA |
| Transaction | Commit, abort, conflict, retry | Zero partial business operations |
| Reactive | `Mono`/`Flux`/errors/cancellation | No blocking, leaks, or duplicates |
| Security | CVE scan, TLS, authorization | Zero security regressions |
| Rollback | Old binary reads new data | Safe recovery path verified |

### 20.1. Test Failure Modes as Thoroughly as Happy Paths

A smoke test showing `repository.save` succeeded does not prove:

- Stale CAS writes are rejected.
- Post-commit timeouts reconcile properly.
- Unknown `@TypeAlias` and legacy JSON are handled safely.
- SQL++ queries never drop tenants or old `schemaVersion`s.
- Transaction retries never send duplicate emails.
- Reactive cancellations leave no leaked resources.

This is why integration tests against real Couchbase are mandatory; mocked Repositories never exercise Server/SDK semantics.

## 21. JUnit 5: Testing Optimistic Locking After an Upgrade

Tests must capture both snapshots **before** the first writer saves:

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.dao.OptimisticLockingFailureException;

@SpringBootTest
class EnrollmentUpgradeIT {

    @Autowired
    EnrollmentRepository repository;

    @Test
    void staleSaveMustNotOverrideFreshUpdate() {
        String id = "enrollment::test::upgrade-001";

        // Fixture must ensure a fresh key and isolated cleanup.
        repository.save(new EnrollmentDocument(
            id, 1, "test", "PENDING"));

        var first = repository.findById(id).orElseThrow();
        var second = repository.findById(id).orElseThrow();

        assertNotNull(first.getCasVersion());
        assertEquals(first.getCasVersion(),
                     second.getCasVersion());

        first.setStatus("APPROVED");
        repository.save(first);

        second.setStatus("REJECTED");
        assertThrows(
            OptimisticLockingFailureException.class,
            () -> repository.save(second));

        var latest = repository.findById(id).orElseThrow();
        assertEquals("APPROVED", latest.getStatus());
    }
}
```

This is an **integration test skeleton** requiring a test Couchbase instance, Spring Boot configured at the target version, and fixture setup/cleanup; never run it against production.

### 21.1. Testing Repository and SDK Writing Concurrently

1. Repository GETs K with CAS c0.
2. SDK GETs K and replaces with CAS c0 → c1.
3. Repository saving the stale entity must throw an optimistic conflict.
4. Read the final JSON and verify both the SDK's business update and metadata survived.
5. Run a control test with CAS-less SDK upsert to flag unsafe write paths (on test data only).

If a version bump causes a stale-CAS test to suddenly pass without throwing, investigate `@Version` mapping and write paths immediately—never disable the test.

## 22. Reactive, Query, and Transaction Tests

### 22.1. Testing Reactive Publishers

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import reactor.test.StepVerifier;

class ReactiveEnrollmentUpgradeIT {
    private ReactiveEnrollmentService service;

    @Test
    void reactiveGetKeepsCasMetadata() {
        String id = "enrollment::test::reactive-upgrade-001";
        // Fixture inserts document before test.

        StepVerifier.create(service.findById(id))
            .assertNext(doc -> {
                assertEquals(id, doc.getId());
                assertNotNull(doc.getCasVersion());
            })
            .verifyComplete();
    }
}
```

This skeleton requires injecting the service and fixture. Add tests for cancellation, timeouts, error signals, retry budgets, bounded concurrency, and zero duplicate side effects. Ensure `reactor-test` aligns with the managed dependency graph.

### 22.2. Queries and Indexes

Use fixtures spanning v1/v2, valid/wrong tenants, NULL/MISSING, and multiple type aliases. Run:

```sql
EXPLAIN
SELECT META(e).id AS documentId
FROM `learning`.`training`.`enrollments` AS e
WHERE e.tenantId = $tenantId
  AND e.status = "PENDING";
```

Verify both result sets and plans, not just syntax. An index can be online yet skipped because predicates or type filters shifted after upgrading Spring Data.

### 22.3. Transaction Tests

Race two requests for the last remaining seat and ensure only one enrollment commits; test aborts so capacity isn't partially deducted, callback retries so emails/payments don't fire twice, and commit-ambiguous timeouts for proper reconciliation. If transactional logic blends Spring Data and SDK calls, test every boundary with the exact API used.

## 23. Archiving Resolved Graph Evidence and SBOM

A release record template:

```text
releaseCandidate         = enrollment-service-2026-11
gitCommit                = <immutable commit>
containerImage           = <immutable digest>
runtimeJava              = <vendor, version, patch>
springBoot               = <exact version>
springDataCouchbase      = <exact resolved version>
couchbaseJavaClient      = <exact resolved version>
couchbaseCoreIO          = <exact resolved version>
reactorCore              = <exact resolved version>
netty                    = <exact resolved modules/versions>
serverVersion            = <cluster/edition version>
compatibilityEvidence    = <links to BOM / SDK matrix>
testEvidence             = <CI run and integration reports>
```

Archive dependency reports, Gradle lockfiles if used, SBOMs, and container image digests per organization policy. “Declared” versions do not guarantee “running” versions; containers, shaded JARs, and transitive constraints can differ.

### 23.1. CVEs Are Not License to Override Every Transitive Blindly

When security scanners flag Netty or Reactor vulnerabilities:

1. Verify whether the vulnerable version and code path are actually reachable.
2. Check whether a Spring Boot or SDK patch release already updated the dependency.
3. Prefer a BOM-aligned upgrade when supportable.
4. If overriding conditionally, validate the binary/runtime graph and TLS/network behavior.
5. Document rationale, risk, and sign-off if immediate upgrades aren't feasible.

Never force a newer SDK's `core-io` under an older `java-client` without vendor support guidance.

## 24. Post-Upgrade Symptom Diagnosis Table

| Symptom | Likely cause | Proper investigation |
| --- | --- | --- |
| `NoSuchMethodError` | Compile/runtime binary mismatch | Runtime graph, dependency mediation, shaded JAR |
| `NoClassDefFoundError` | Class moved/removed or missing JAR | Boot/Data migration guides, resolved artifacts |
| `BeanCreationException` | Auto-config, property, or factory changed | Condition evaluation report, bean definitions |
| Missing Repository/Template bean | Starter, package scan, or config | `@Document`/repository scanning, Boot config |
| SDK connects, Query fails | Index/Query Service/RBAC | `system:indexes`, `EXPLAIN`, scopes |
| `findById` works, `findByStatus` fails | KV differs from SQL++ | Query plan, type filter, index |
| DTO missing legacy fields | Converter/schema mismatch | Raw JSON, `schemaVersion`, custom converters |
| Entity lacks CAS after read | Broken metadata mapping/projection | `@Version` and entity selection |
| Stale write overwrites newer data | CAS-less SDK upsert or broken mapping | Mixed writers, CAS integration tests |
| TTL resets unexpectedly | SDK expiry or mapper path changed | Preserve-expiry / TTL tests |
| Transaction fails to roll back | Calls outside transaction context or misconfig | Transaction-aware API, contention tests |
| Reactive P99 spikes | Blocking on event-loop or I/O config | Traces, thread metrics, Netty/Reactor |
| TLS handshake error | JDK trust store, hostname, or CA | Image/certificates, connection string |
| Higher timeouts | Network, SDK retry config, or load | Latency + timeout policy, cluster health |
| Duplicate enrollments after retry | Missing idempotency | Stable operation IDs, reconciliation |
| Staging PASS, production FAIL | Server/topology/index/data differences | Per-environment matrix, canary |
| Spring Data release train skew | Explicit override or multiple BOMs | `effective-pom` / `dependencyInsight` |

### 24.1. Classify the Error Before Bumping More Versions

Linkage errors call for fixing the dependency graph. Mapping errors may need converters or compatibility reads. Slow queries call for checking indexes and plans. Network errors point to TLS, DNS, or timeouts. Never swap three random library versions “to try your luck”—that destroys root-cause clarity.

### 24.2. Never Turn Timeout Errors Into Empty Results

Wrong:

```java
return repository.findById(id)
    .onErrorResume(error -> Mono.empty());
```

This turns permission, mapping, and timeout failures into “not found.” When upgrading the SDK, re-check exception classification. Map errors to fallbacks only when semantically valid, and log/meter exact error classes accurately.

## 25. Canary Rollout, Quality Gates, and Rollback

A safe deployment flow:

1. Lock baseline build artifacts and container digests.
2. Confirm exact version tuples against the target cluster.
3. Deploy the new binary to staging with production-like Server, keyspace, and indexes.
4. Run smoke/integration tests and measure P95/P99, CAS conflicts, and transaction retries.
5. Canary a small, controlled subset of instances or traffic.
6. Monitor KV/SQL++/reactive/transaction errors and TLS/Netty resources.
7. Verify domain invariants, not only latency.
8. Ramp traffic incrementally as gates pass.
9. On anomalies, halt rollout and roll back binaries/features per runbook.
10. Keep legacy compatibility paths and old indexes intact until the rollback window closes.

### 25.1. Binary Rollback Does Not Roll Back Data

Once the new app writes altered JSON, `schemaVersion`, or type aliases, the old app might fail to read it. **Rollback targets** must be verified to read current data or run a bridge reader; automated data down-migrations risk losing information and should not run blindly.

Committed transactions do not undo when swapping container images. Never blindly upsert old snapshots to “restore” if users made subsequent updates.

### 25.2. Post-Upgrade KPIs to Watch

- P50/P95/P99 latencies for KV, SQL++, and transactions.
- Error rates by operation: auth, timeout, CAS mismatch, not-found, path failure.
- Retry attempts and exhausted retries.
- Query plans, index scans, and count query latencies.
- SDK connection bootstrap and TLS errors.
- JVM heap/direct memory, Netty I/O threads, event-loop blocking.
- Reactor subscribers, cancellations, and queue depths if reactive.
- Active SDK client and connection-pool counts.
- Durability timeouts and ambiguous-outcome reconciliations.
- Business invariants: zero overbooking, zero double enrollments.
- Reader `schemaVersion` and type-alias failure rates.
- Service health and rollback/feature flag states.

Never emit PII, raw JSON, or credentials into logs. Use correlation IDs and operation categories.

## 26. Practical Exercise: Upgrading the Course Enrollment Service

`enrollment-service` has:

```text
Baseline:
  Java 17
  Spring Boot 3.4.x
  Spring Data Couchbase 5.4.x
  Couchbase Java SDK 3.7.x
  Couchbase Server 7.x (verify patch/support)

Features:
  - @Document / @Version repository
  - CouchbaseTemplate custom queries
  - SDK collection.mutateIn(...)
  - ReactiveCouchbaseRepository
  - Transaction updating capacity + inserting enrollment
  - SQL++ on learning.training.enrollments
```

The team wants to upgrade to a Boot 3.5.x release via the BOM for security maintenance, while also evaluating Boot 4.x if support lifecycles and operations align.

### 26.1. Decision Worksheet to Complete

| Component | Baseline | Proposed target | Needs verification |
| --- | --- | --- | --- |
| JDK | 17 | 21 | Boot/SDK/toolchain/agent support |
| Boot | 3.4.x | 3.5.x | Exact supported patch |
| Spring Data Couchbase | 5.4.x | 5.5.x | Boot BOM + resolved graph |
| Java SDK | 3.7.x | 3.8.x | Boot BOM + Server matrix |
| Spring Framework | Boot-managed | Boot-managed | No off-train overrides |
| Reactor/Netty | Baseline resolved | Target resolved | Zero linkage conflicts |
| Couchbase Server | Actual 7.x | Unchanged in this phase | SDK/Server support, feature needs |
| JSON/indexes/TTL | Existing contract | Keep stable | Regression tests |
| Rollback target | Baseline | Binary reading persisted data | Canary/runbook |

These rows form an **example plan**, not certification that any arbitrary `7.x` line remains supported or that one target fits every project. Record exact patch versions, Server editions, lifecycle/support dates, and the resolved dependency graph before sign-off.

### 26.2. Practice Questions

1. If Boot's BOM manages a different SDK version than Spring Data's compile POM, which version should govern runtime evaluation?
2. Why can a Gradle build pass while a container throws `NoSuchMethodError`?
3. Why shouldn't `core-io` be upgraded independently from `java-client`?
4. Name the sources used to verify Java SDK support for a Server version and transaction features.
5. If `@Version` returns null after upgrading when querying entities, what should you inspect?
6. Why does Repository `findById` passing not prove custom `@Query` methods still work?
7. If v1 writers remain active while a new converter alters `@TypeAlias`, what strategy is needed?
8. Explain the difference between retrying a CAS mismatch and retrying a commit-ambiguous timeout.
9. Why might `Mono.defer` be needed when retrying a full read–validate–save cycle?
10. How must SQL++ query plans and indexes be verified before and after upgrading?
11. If a canary shows rising P99 latency with a 0% error rate, is it ready to promote?
12. If rolling back the Boot binary after the new app wrote a new schema, what are the risks?
13. Choose at least five mandatory integration tests for a service using Repository, Template, SDK, reactive, and transactions.
14. How do you prove production actually runs the exact SDK patch listed in the release ticket?
15. If an old Server reached EOL yet still accepts connections, should the matrix be marked PASS?

**Hints:** Boot's BOM is the managed starting point, the dependency graph is runtime proof, and the Server/SDK feature matrix is a separate verification step. Compatibility is complete only when build, runtime, protocol, queries, mapping, and domain correctness all pass testing.

## 27. Common Mistakes

**Mistake 1 — picking “latest” for every library.** Spring Boot, Spring Data release trains, and the SDK cannot be assembled piecemeal; start with the BOM and verify against the Server.

**Mistake 2 — trusting declared versions over resolved versions.** Transitive constraints, multiple BOMs, and shaded JARs can make runtime diverge from build files.

**Mistake 3 — thinking “Java SDK supports JDK 8” means Spring Boot 4 runs on JDK 8.** Take the intersection of requirements across all layers, not the lowest requirement of one library.

**Mistake 4 — treating compile pass as production pass.** Compilers never catch query plans, TLS, CAS, transactions, active readers, or TTLs.

**Mistake 5 — fixing mismatches by randomly forcing Netty/Reactor/`core-io`.** Follow BOM and release-note guidance rather than bumping to the highest version number.

**Mistake 6 — using `upsert` to bypass optimistic locking conflicts.** That introduces lost updates rather than fixing compatibility.

**Mistake 7 — changing data schemas and libraries together.** This complicates rollbacks and risks breaking legacy JSON reads.

**Mistake 8 — equating code rollback with data rollback.** Committed mutations remain on the Server; older binaries must still read current data.

**Mistake 9 — testing only SDK KV while skipping Repositories and queries.** Type filters, converters, and indexes behave very differently from raw KV.

**Mistake 10 — adding unbounded retries on timeouts.** That risks duplicate business effects and retry storms.

## 28. Compatibility-Matrix Release Checklist

1. Have exact current versions of JDK, Boot, SDC, SDK, and Server been identified?
2. Is the target Boot release actively supported under organizational policy?
3. Have you reviewed the target Boot release's System Requirements?
4. Are CI and container runtime JDKs aligned and appropriately patched?
5. Have Boot-managed Spring Data train and Spring Framework versions been verified?
6. Have Spring Data Couchbase configuration and migration notes been reviewed?
7. Did you check Boot managed dependency coordinates for the **exact release**?
8. Have Couchbase Java SDK release notes and the compatibility matrix been reviewed?
9. Is the Server/SDK pair verified for all features in active use?
10. Are Spring Data Commons modules free from mixed release-train versions?
11. Are there no unexplained overrides of `java-client` or `core-io`?
12. Have `runtimeClasspath`/`effective-pom` and transitives been inspected?
13. Are dependency lockfiles, SBOMs, and image digests archived if required?
14. Are CVEs addressed using verified compatible combinations?
15. Do Gradle/Maven plugins and toolchains meet target requirements?
16. Do Couchbase and reactive starters match the Boot branch?
17. Are duplicate `Cluster` beans and lifecycle leaks avoided?
18. Have connection settings, TLS, credentials, and timeouts been tested?
19. Are bucket, scope, collection, and RBAC accurate in production?
20. Are `@Document`, `@Id`, and `@TypeAlias` mappings stable?
21. Is `schemaVersion` kept separate from CAS/`@Version`?
22. Are legacy JSON documents and nested polymorphic fields deserialized accurately?
23. Do custom converters and auditing preserve all data?
24. Were both Repository KV reads and derived/custom SQL++ queries tested?
25. Were `CouchbaseTemplate`, SDK KV, and SDK Query operations tested separately?
26. Are indexes online with `EXPLAIN` and latency meeting targets?
27. Was stale-write CAS conflict protection tested with two snapshots?
28. Are there no SDK writers unintentionally bypassing optimistic locking?
29. Do TTL/`preserveExpiry` and durability match SLAs?
30. Were sub-document operations and counter constraints tested?
31. Were transaction commits, aborts, conflicts, retries, and ambiguous outcomes tested?
32. Were reactive publishers, retries, cancellations, and backpressure tested?
33. Are blocking SDK calls kept off event-loop threads?
34. Do idempotency and outboxes protect side effects outside Couchbase?
35. Do integration tests run against the target Server version and topology?
36. Do startup, TLS, auth, Query, and Index smoke tests pass on staging and canary?
37. Are baselines and thresholds set for P95/P99, error rates, and timeouts?
38. Are feature flags, canary steps, and rollout halts prepared?
39. Can the rollback binary read data written by the new app?
40. Are legacy data, indexes, and compatibility paths retained until the rollback window closes?
41. Is there an audit trail of versions, matrices, CI reports, and approvals?
42. Is there a runbook distinguishing binary mismatches from data, Server, or network faults?

## References

- [Spring Boot — Managed Dependency Coordinates 3.4](https://docs.spring.io/spring-boot/3.4/appendix/dependency-versions/coordinates.html): managed versions for Boot 3.4.
- [Spring Boot — Managed Dependency Coordinates 3.5](https://docs.spring.io/spring-boot/3.5/appendix/dependency-versions/coordinates.html): managed versions for Boot 3.5.
- [Spring Boot — Managed Dependency Coordinates 4.0](https://docs.spring.io/spring-boot/4.0/appendix/dependency-versions/coordinates.html): managed versions for Boot 4.0.
- [Spring Boot — Managed Dependency Coordinates 4.1](https://docs.spring.io/spring-boot/4.1/appendix/dependency-versions/coordinates.html): managed versions for Boot 4.1.
- [Spring Boot — System Requirements](https://docs.spring.io/spring-boot/4.0/system-requirements.html): minimum JDK and build tool requirements.
- [Spring Boot — Couchbase auto-configuration](https://docs.spring.io/spring-boot/reference/data/nosql.html): starters, configuration, Repositories, and Templates.
- [Spring Data Couchbase — Installation & Configuration](https://docs.spring.io/spring-data/couchbase/reference/couchbase/configuration.html): module versions, SDK compatibility, setup, and overrides.
- [Spring Data Couchbase Reference](https://docs.spring.io/spring-data/couchbase/reference/): mapping, Repositories, Templates, queries, transactions, and reactive support.
- [Spring Data — Dependencies & BOM](https://docs.spring.io/spring-data/couchbase/reference/data-commons/dependencies.html): Spring Data release trains/BOMs and Boot dependency management.
- [Couchbase Java SDK — Compatibility](https://docs.couchbase.com/java-sdk/current/project-docs/compatibility.html): JDK, SDK/Server, Capella, and feature matrix.
- [Couchbase Java SDK — Release Notes](https://docs.couchbase.com/java-sdk/current/project-docs/sdk-release-notes.html): changes, fixes, deprecations, and security releases.
- [Couchbase Java SDK — KV Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): `GET`/`REPLACE`/CAS/expiry.
- [Couchbase Java SDK — Transactions](https://docs.couchbase.com/java-sdk/current/howtos/distributed-acid-transactions-from-the-sdk.html): transaction contexts and error/retry semantics.
- [Couchbase SQL++ Documentation](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/index.html): queries, indexes, and scan consistency.
- [Project Reactor Reference](https://projectreactor.io/docs/core/release/reference/): reactive errors, retries, and backpressure.

## Conclusion

**Upgrading Spring Boot, Spring Data Couchbase, and the Couchbase Java SDK via a compatibility matrix means governing the entire runtime stack, not editing three version lines.** Start from the Boot BOM and the actually resolved versions, cross-check JDK and Server/SDK feature matrices, then test Repositories, Templates, SDK KV/SQL++, CAS, TTL, transactions, and reactive flows. Never mix release trains or force transitive dependencies just to clear build errors. Roll out in verifiable stages, evaluate with canaries and metrics, and keep rollback binaries capable of reading newly written data. **An upgrade is complete only when the library–JVM–Server tuple is supported, running artifacts carry the exact resolved versions, and business invariants continue holding in live production.**
