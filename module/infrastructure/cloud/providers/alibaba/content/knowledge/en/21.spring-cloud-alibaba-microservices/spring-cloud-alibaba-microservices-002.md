# Checking Compatibility for JDK, Spring Boot, and Spring Cloud

## 1. Why Is Compatibility Checking the First Step for Microservices?

A team is developing an e-commerce application on **Alibaba Cloud**: Spring Boot serves the APIs, Spring Cloud provides service discovery/load balancing/gateway, and **Spring Cloud Alibaba** integrates **Nacos**, **Sentinel**, **RocketMQ**, and **Seata** as needed. The application runs on **Elastic Compute Service (ECS)** or **Container Service for Kubernetes (ACK)**, connecting to **ApsaraDB RDS**, **OSS**, and networking services over a **VPC**.

The team prepares to upgrade from Java 8, Spring Boot 2.x to Java 21, Spring Boot 3.5 or 4.0. If they only change `<java.version>`, they may run into errors:

- `UnsupportedClassVersionError` because the container runs an older JDK.
- `NoSuchMethodError` because a transitive dependency brings in an incompatible Spring Framework version.
- `ClassNotFoundException: javax.servlet...` due to the shift to Jakarta EE in Spring Boot 3+.
- `APPLICATION FAILED TO START` because the Spring Cloud release train does not support the actual Spring Boot version.
- Nacos fails to load config because newer apps no longer use the same `bootstrap.yml` path.
- Discovery service fails to register because the Nacos **client** was upgraded while the Nacos **server** in the environment is not ready.

Therefore, compatibility checking is not merely "Java version >= 17". You must pin **a published supported version tuple**, inspect resolved dependencies, verify runtime, and test real integration with Alibaba Cloud.

In the **CLOUD_PROVIDERS_ALIBABA** module, learners explore designing and operating applications on Alibaba Cloud from accounts, RAM, VPC, ECS, OSS, and RDS to containers/serverless and events, while controlling security, scaling, monitoring, and cost. This lesson sits in the **Microservices with Spring Cloud Alibaba** chapter, directly addressing **Checking Compatibility for JDK, Spring Boot, and Spring Cloud**.

### Learning Objectives

After completing this lesson, learners can:

1. Distinguish **JDK build**, **Java bytecode target**, **application runtime JRE**, **Spring Framework**, **Spring Boot**, **Spring Cloud release train**, and **Spring Cloud Alibaba release**.
2. Look up the **official version matrix** instead of pairing nearby version numbers.
3. Create `pom.xml`/`build.gradle.kts` using **Spring Boot dependency management + Spring Cloud BOM + Spring Cloud Alibaba BOM**.
4. Use Maven `help:effective-pom`/`dependency:tree` and Gradle `dependencies`/`dependencyInsight` to inspect **actual** resolved versions.
5. Diagnose JVM bytecode errors, `javax`/`jakarta` packages, dependency convergence, Jackson, Nacos bootstrap/config import, and cloud compatibility verifier issues.
6. Design CI/CD with **JDK toolchains, integration tests, SBOM, image runtime verification**, and upgrade/canary rollback procedures.
7. Explain why a build passes locally but fails on ECS/ACK, and create a safe deployment checklist for Alibaba Cloud.

> **Scope and Principles:** Java examples use Spring Cloud Alibaba **2025.0.0.0** (Spring Boot **3.5.0**) or **2025.1.0.0** (Spring Boot **4.0.0**) per the **2025.x** release table accessed on **2026-11-29**. These are **published compatibility points**, not recommendations to use old `.0` patch versions in production. In production, choose current security patch versions **within the same supported branch**, verify release notes, and re-test. All commands in this lesson are for guidance only; **do not run on real projects/resources** outside authorized labs.

## 2. Map of Version Layers in an Application

```mermaid
flowchart TB
    JDK["JDK / JVM runtime<br/>17, 21, 25..."]
    FW["Spring Framework<br/>6.2.x or 7.0.x"]
    BOOT["Spring Boot<br/>3.5.x or 4.0.x"]
    CLOUD["Spring Cloud Release Train<br/>2025.0.x or 2025.1.x"]
    SCA["Spring Cloud Alibaba<br/>2025.0.0.0 / 2025.1.0.0"]
    ST["Alibaba starters<br/>Nacos / Sentinel / RocketMQ / Seata"]
    SERVER["Managed services<br/>MSE Nacos / RocketMQ / RDS"]
    JDK --> FW --> BOOT --> CLOUD --> SCA --> ST
    ST -. "network + protocol + auth" .-> SERVER
```

**This is a compatibility dependency diagram, not the entire Maven dependency tree.** Spring Boot uses Spring Framework; Spring Cloud modules may use both Boot and Framework; Spring Cloud Alibaba starters bring additional client libraries. A `pom.xml` may **compile** even when the library set is **runtime-incompatible**.

| Layer | What Is Included? | How Version Is Pinned | Typical Error Symptoms |
|---|---|---|---|
**JDK build** | `javac`/toolchain, Maven/Gradle daemon | Toolchain, CI image, `JAVA_HOME` | Unsupported release, plugin fails to run |
**Java bytecode** | Class-file major version | `--release` / compiler options | Runtime JDK older than target |
**JVM runtime** | Java inside ECS/ACK image or host | Base image digest/JDK version | `UnsupportedClassVersionError` |
**Spring Framework** | Core/Beans/Web/Security integration | Boot BOM | `NoSuchMethodError`/`LinkageError` |
**Spring Boot** | Auto-config/starters/plugin | Parent/BOM | Starter/Actuator/Security API mismatch |
**Spring Cloud** | Gateway, LoadBalancer, OpenFeign, Commons | Release train BOM | Compatibility verification failure |
**Spring Cloud Alibaba** | Nacos/Sentinel/Seata/RocketMQ integrations | Alibaba BOM | Starter class/config/API mismatch |
**Middleware client** | Nacos Client, RocketMQ Client, Seata, etc. | SCA BOM by branch | Registry/protocol/serialization failure |
**Managed server** | MSE Nacos, ApsaraMQ, database | Alibaba Cloud service version/edition | Handshake/auth/port/namespace mismatch |

### 2.1. "JDK 21" Can Mean One of Three Different Things

- **JDK 21 to run Maven:** `mvn -v` reports Java 21.
- **Java bytecode 17:** compiler uses JDK 21 but sets `--release 17`.
- **Container runtime Java 17:** the app is released and runs on JRE/JDK 17.

This setup is valid if all libraries support 17. Conversely, if output class-file version is 65 (Java 21) while the container only has Java 17 (max 61), the application **cannot run**, even though the Maven build succeeded on a laptop.

### 2.2. "Using Spring Cloud Alibaba" Does Not Mean the Cloud Backend Matches Automatically

Spring Cloud Alibaba **client integration** runs with Spring Boot, whereas **MSE Nacos server**, **ApsaraMQ for RocketMQ**, or Seata server are **network endpoints** with their own versions, ports, ACLs, and security modes. A valid Maven BOM pair does not prove the client is compatible with the managed server, IAM, or network.

## 3. Official Spring Cloud Alibaba – Cloud – Boot – JDK Matrix

### 3.1. Version Triplets Published in 2025.x Documentation

Sources: [Spring Cloud Alibaba Release Notes – 2025.x](https://sca.aliyun.com/en/docs/2025.x/overview/version-explain/) and [Spring Cloud Alibaba GitHub releases](https://github.com/alibaba/spring-cloud-alibaba/releases).

| Spring Cloud Alibaba BOM | Spring Cloud train | Published Aligned Spring Boot | Minimum JDK | Notes |
|---|---|---|---|---|
**`2025.1.0.0`** | **`2025.1.0`** | **`4.0.0`**, `4.0.x` branch | **17+** | Spring Framework 7, Nacos 3.1.1 |
**`2025.0.0.0`** | **`2025.0.0`** | **`3.5.0`**, `3.5.x` branch | **17+** | Spring Framework 6.2, Nacos 3.0.3 |
**`2023.x` branch** | `2023.x` | `3.2.x` per SCA branch table | **17+** | Legacy line; check specific release/patch |
**`2022.x` branch** | `2022.x` | `3.0.x` per SCA branch table | **17+** | Legacy line; do not assume 3.5 support |
**`2021.x` branch** | `2021.x` | `2.6.x` per SCA branch table | **8+** | Spring Boot 2 javax-era; check security support |

**Key takeaways from the table:**

1. `2025.1.0.0` (Alibaba) does **not** mean Spring Cloud `2025.1.0.0`; the Spring Cloud train is `2025.1.0`.
2. JDK `17+` is the published **minimum baseline**; it does not guarantee every **JDK 25/26/27** and every native plugin/driver has been tested.
3. Spring Cloud Alibaba `2025.1` does not imply arbitrary compatibility with **Spring Boot 4.1/4.2**.
4. `3.5.0` and `4.0.0` are the **initial alignment versions** in the Release Notes; patch updates require checking Spring Cloud support tables, Boot release notes, Alibaba release notes, and running integration regression tests.
5. With Boot 2.x/JDK 8, **do not use BOM 2025.x** and disable the Compatibility Verifier to "force it to run."

### 3.2. Why Must the Spring Cloud Train Match Boot?

The Spring Cloud team publishes release trains by **Spring Boot generation**, not arbitrary minor versions:

| Spring Cloud train | Spring Boot generation | Evidence |
|---|---|---|
`2025.0.x` – Northfields | `3.5.x` | [Spring Cloud project](https://spring.io/projects/spring-cloud/) table |
`2025.1.x` – Oakwood | `4.0.x`; `4.1.x` starting from **Spring Cloud 2025.1.2** | Spring Cloud project table by release |
`2026.0.x` | Next Spring Boot generation per release train | **Do not manually pair with SCA 2025.1.0.0** before Alibaba publishes compatibility |

**SCA and Spring Cloud have different release cadences.** For instance, Spring Cloud `2025.1.2` may support Boot `4.1.x`, but **that alone does not prove** SCA `2025.1.0.0` has integrated all Spring Boot 4.1 APIs. Each Spring Cloud Alibaba starter, CI/release notes, and tests must be checked.

### 3.3. Boot Compatibility Matrix Does Not Equal Support Lifecycle

A version triplet that compiles may already be past **OSS support/security patches**. Check simultaneously:

- Is it on a **supported release train** at the deployment date?
- Are security fixes available for Spring Framework/Boot/Cloud/Netty/Jackson/Log4j?
- Can the team upgrade patches without breaking major APIs?
- Do Alibaba Cloud MSE/Nacos/RocketMQ and JDBC drivers still support that client?
- Does the JDK vendor/distribution/version still receive security patches and match the container image?

**Picking the right version at the time of writing does not replace monthly/quarterly update strategies.**

## 4. Reading Version Rules: BOM, Train, Major, Minor, Patch

### 4.1. Spring Boot: Framework Runtime Version

For example `3.5.0`: 3 is major, 5 is minor, 0 is patch. However, Spring Boot `4.0.0` is not merely changing "3 → 4": it updates Spring Framework 7, Jakarta/Servlet generation, Jackson 3, and modularization; you must read the migration guide.

### 4.2. Spring Cloud: Release Train

The name `2025.0.0` is a **release train** grouping versions of **Spring Cloud Commons, Gateway, OpenFeign, LoadBalancer, Stream, CircuitBreaker**. Do not add `spring-cloud-openfeign-core:randomVersion` to get something "newer" and expect the BOM to fix every binary mismatch.

### 4.3. Spring Cloud Alibaba: Aligned with Spring Cloud Train, Not Identical Numbers

For example, `2025.0.0.0` has **four numeric segments**. This is the BOM artifact from **com.alibaba.cloud**, managing versions of Alibaba starters and certain middleware clients along a tested line. If you copy a `2023.x` Nacos starter version into an app using BOM `2025.0.x`, the BOM will not necessarily override an explicit version you wrote on the dependency.

### 4.4. Never Guess a "Newer Version" by Single Version Numbers

When upgrading **one component** (e.g., `nacos-client 3.0.3 → 3.1.1`), check:

- Does the newer release's SCA BOM upgrade the client?
- Does the Nacos server/managed MSE endpoint support the new protocol and auth?
- Do Java/Jackson/Netty/gRPC transitive dependencies change APIs?
- Do network policies/ports/server TLS options change?
- How do client startup/readiness/graceful shutdown behaviors differ?

Therefore, upgrading **a tested version tuple** is usually safer than forcing individual low-layer jars.

## 5. JDK and Build Tool Requirements for Boot 3.5 and 4.0

According to [Spring Boot 3.5 System Requirements](https://docs.spring.io/spring-boot/3.5/system-requirements.html) and [Spring Boot 4.0 System Requirements](https://docs.spring.io/spring-boot/4.0/system-requirements.html):

| Attribute | Boot 3.5.x | Boot 4.0.x |
|---|---|---|
Minimum JDK | **Java 17** | **Java 17** |
Spring Framework | **6.2.x** | **7.0.x** |
Servlet generation | Jakarta Servlet **6.0** (e.g., Tomcat 10.1) | Jakarta Servlet **6.1** (e.g., Tomcat 11) |
Maven | **3.6.3+** | **3.6.3+** |
Gradle (branch docs range) | 7.6.4+ or 8.4+ | 8.14+ or 9.x per branch docs |
An SCA alignment point | SCA `2025.0.0.0` | SCA `2025.1.0.0` |

**Do not confuse "JDK 17 minimum" with "every build tool runs on 17":** Some Gradle plugins, annotation processors, Maven extensions, or source builds may require a newer build JDK. If the app runs Java 17 while a build tool plugin requires Java 21, those are two separate constraints. For example, the SCA 2025.1.x source branch itself may run Maven builds on a newer JDK even though **released artifacts** declare Java target 17.

### 5.1. LTS JDKs and Practical Choices

JDK **17**, **21**, and **25** are all common LTS lines in the 2026 timeframe. For new projects, prioritize a JDK with lifecycle/patching suited to your organization and confirmed by **all** Spring Boot/Cloud/Alibaba starters, JDBC drivers, monitoring agents, and base images. You can choose **Java 21** for production if the entire stack is verified; do not adopt JDK 25 solely because it is "the latest LTS" if tooling does not yet support it.

### 5.2. Class-File Major Version Table

| Java target | Class-file major | Result if run on older JVM |
|---|---|---|
Java 8 | **52** | Java 8+ can read target 8 if APIs are compatible |
Java 11 | **55** | Java 8 cannot read it |
Java 17 | **61** | Java 11 cannot read it |
Java 21 | **65** | Java 17 cannot read it |
Java 25 | **69** | Java 21 cannot read it |

For example, `Unsupported class file major version 65` indicates a library/class was built for Java 21 while the analysis tool or runtime does not support it yet. Do not assume the error always comes from the app JVM runtime: an older Gradle/ASM/ByteBuddy version can also fail to read newer class files.

### 5.3. `sourceCompatibility` Differs from `--release`

If building with JDK 21 using `sourceCompatibility=17`/`targetCompatibility=17`, the compiler may still allow calling JDK 21 APIs that do not exist in 17 unless bootclasspath is properly configured. `--release 17` restricts both syntax/bytecode and **Java SE APIs to the target**. Use proper compiler release and toolchains rather than just changing the IDE SDK.

## 6. Spring Boot 2 → 3 and 3 → 4 Are Two Different Upgrades

### 6.1. From Spring Boot 2.x to 3.x

Major changes:

- Java 8/11 → minimum Java 17.
- Spring Framework 5.x → 6.x.
- Many `javax.*` APIs → **`jakarta.*`** (Servlet, Validation, Persistence...) per Jakarta EE generation.
- Spring Security 5 → 6, with different filter chain/authorization configuration.
- Hibernate 5 → 6 in the JPA stack, changing SQL/type/identifier semantics.
- Spring Boot configuration properties/Actuator/metrics changes.
- Spring Cloud train/Spring Cloud Alibaba starters must be **upgraded synchronously**, not just bumping Boot.

**Do not mechanically replace every occurrence of `javax` with `jakarta`**: `javax.sql.DataSource`, `javax.crypto`, or `javax.net` remain part of Java SE and do not change. Only migrate APIs belonging to the Jakarta EE migration based on actual dependencies/imports.

### 6.2. From Spring Boot 3.5 to 4.0

Beyond Spring Framework 7/Servlet 6.1, Boot 4 changes **modular starters and Jackson 3.x**. Some libraries/serializers, Security/custom filters, Spring MVC handlers, Actuator customizations, and Nacos/Sentinel/RocketMQ client glue may be affected; starters require the **SCA 2025.1.x** branch instead of SCA `2025.0.x`.

According to [GitHub release 2025.1.0.0](https://github.com/alibaba/spring-cloud-alibaba/releases), SCA:

- Adds support for **Boot 4.0 + Spring Cloud 2025.1.0**.
- Moves Nacos Config to **`spring.config.import`**, dropping legacy bootstrap support in the 2025.1 branch.
- Updates Nacos Client to **3.1.1**.
- Adapts Sentinel to work with **Jackson 3**.
- Updates RocketMQ integration and Seata/WebFlux compatibility.

**Patch differences can still matter.** Do not assume every Boot 3.5 + Alibaba 2025.0 app can upgrade to 4.0 in a single commit: updates to imports, generated code, security, tests, and observability SDKs may be needed.

### 6.3. Check Duplicate Transitive Libraries at Upgrade Time

An old dependency can pull in:

- `spring-core` or `spring-web` with a different major version from the Boot BOM.
- `spring-cloud-commons` or `spring-cloud-gateway-server` from a different train.
- `jackson-databind` (Jackson 2) and Jackson 3 coexisting with conflicting expectations.
- Legacy `javax.servlet-api`/`javax.validation-api`.
- `grpc-`, `netty-`, `protobuf-java`, `nacos-client` at wrong versions.

Therefore, inspect the **resolved dependency graph, BOM conflicts, bytecode, and runtime**, not just version lines in build files.

## 7. Middleware Version Table Managed by Spring Cloud Alibaba

Source: [Spring Cloud Alibaba 2025.x Component Version Relationship](https://sca.aliyun.com/en/docs/2025.x/overview/version-explain/).

| SCA Release | Nacos Client | Sentinel | RocketMQ | Seata | SchedulerX |
|---|---|---|---|---|---|
**`2025.0.0.0`** | **`3.0.3`** | `1.8.9` | `5.3.1` | `2.5.0` | `1.13.1` |
**`2025.1.0.0`** | **`3.1.1`** | `1.8.9` | `5.3.1` | `2.5.0` | `1.13.3` |

These are **component compatibility versions published by SCA**, **not** server versions of **MSE Nacos**, **ApsaraMQ RocketMQ instances**, or **Seata Server** on Alibaba Cloud. Having a BOM manage RocketMQ Client `5.3.1` does not automatically guarantee 4.x tutorials or all managed RocketMQ editions are fully compatible.

### 7.1. Two-Sided Client/Server Checklist

| System | Client side | Server/Managed side |
|---|---|---|
Nacos | `nacos-client` via SCA starter | MSE Nacos server edition/version, auth, port, TLS |
RocketMQ | SCA integration + RocketMQ Java client/SDK | ApsaraMQ for RocketMQ instance version/protocol/topic type |
Sentinel | Sentinel core/starter/datasource | Sentinel dashboard/rules source, version/API support |
Seata | Seata client/starter | Seata Server cluster/transaction mode and DB schema |
Spring Cloud Gateway | Gateway artifact per Cloud train | Managed API Gateway (if used) is a **separate product**; libraries do not auto-align |

On Alibaba Cloud, use **MSE Nacos/Sentinel-related managed integrations** per service documentation and configure **VPC, RAM/ACL, TLS, endpoints, namespaces/data IDs** properly. Maven dependency versions are necessary, not sufficient.

## 8. Version Selection Workflow for New Projects and Legacy Systems

```mermaid
flowchart TD
    START["Project needs Spring Cloud Alibaba"]
    Q{"Existing legacy Spring Boot/JDK?"}
    E["Inventory current state: Boot, Cloud, Alibaba, Java, dependencies"]
    N["Define requirements: JDK, support, middleware, SDK"]
    B{"Need Spring Boot 4-specific features?"}
    V35["Candidate: Boot 3.5.x<br/>Cloud 2025.0.x<br/>Alibaba 2025.0.x"]
    V40["Candidate: Boot 4.0.x<br/>Cloud 2025.1.x<br/>Alibaba 2025.1.x"]
    CHECK["Check release matrix, current patches,<br/>JDK runtime, managed services"]
    TEST["Build, integration, runtime, security scan"]
    GO{"All checks PASS?"}
    PROD["Release with canary / rollback"]
    REWORK["Re-select tested tuple / fix dependencies"]
    START --> Q
    Q -- "Yes" --> E --> N
    Q -- "No" --> N
    N --> B
    B -- "No" --> V35 --> CHECK
    B -- "Yes" --> V40 --> CHECK
    CHECK --> TEST --> GO
    GO -- "Yes" --> PROD
    GO -- "No" --> REWORK --> CHECK
```

### 8.1. New Projects Without Boot 4 Requirements

If the system relies on many third-party starters not yet confirmed on Spring Framework 7/Jackson 3, **Spring Boot 3.5 + Spring Cloud 2025.0 + SCA 2025.0** is a suitable candidate per the matrix. Still, pick supported patch versions, apply CVE updates, and verify MSE Nacos/Seata/RocketMQ integrations; do not stay locked on Boot `3.5.0` forever.

### 8.2. Projects Targeting Boot 4

Select **Spring Cloud Alibaba 2025.1.x** published as aligned with Boot 4.0, while migrating Spring Framework 7, Jackson 3, Servlet 6.1, and changed starter artifacts/observability configs. If planning to use **Boot 4.1.x**, Spring Cloud 2025.1.2+ provides support per Spring Cloud's table, but **you must separately verify Alibaba 2025.1 release/client support**.

### 8.3. JDK 8 and Boot 2.6 Projects

Do not "jump directly" across all dependencies skipping Jakarta migration:

1. Build a dependency inventory/vulnerability report.
2. Write integration tests for APIs/databases/Nacos/queues.
3. Upgrade JDK in build and CI environments on a planned schedule.
4. Migrate `javax` code to Jakarta where required.
5. Pick **Boot 3.5 + Cloud 2025.0 + Alibaba 2025.0** if following the published path.
6. Only consider Boot 4 after 3.5 runs stably and component compatibility is verified.

An intermediate upgrade path via Spring Boot 2.7 → 3.x may apply depending on the system; **not every project must step through every minor version**. Choose a migration plan based on architecture, official documentation, and test evidence.

## 9. Gathering Project Version Inventory Before Editing

### 9.1. Inventory Checklist

| Category | What to Record | Where to Obtain |
|---|---|---|
Terminal JDK | `java -version` | Shell in the build environment |
Maven JDK | `mvn -version` | Maven output/JAVA_HOME |
Gradle JDK | `./gradlew --version` | Gradle daemon/JVM |
Java compiler target | `<maven.compiler.release>` or Gradle toolchain | Build config/effective pom |
Spring Boot | Parent/Plugin/BOM and runtime `SpringBootVersion` | POM/Gradle + application log |
Spring Cloud | `spring-cloud-dependencies` BOM/train | POM/Gradle resolved graph |
Spring Cloud Alibaba | `spring-cloud-alibaba-dependencies` BOM | POM/Gradle resolved graph |
Nacos/Sentinel/Seata/RocketMQ | Resolved jar versions | Dependency tree |
Framework/Jackson/Netty | Transitive resolved artifacts | Dependency tree/lockfile |
Runtime container JDK | `java -version` inside **image/Pod** | Image digest/deployment/runtime |
Alibaba Cloud endpoints | MSE Nacos server version/region, TLS, auth | Cloud console/resource spec |
Support/security | Release notes, security advisories, SBOM | Official docs/security scan |

### 9.2. Read-Only Observation Commands in Authorized Workspaces

```bash
# Commands for LEARNERS to run in their own LAB/project copy.
java -version
javac -version
mvn -version

# If the project uses Maven Wrapper:
./mvnw --version

# If the project uses Gradle Wrapper:
./gradlew --version
```

On Windows PowerShell use `.\mvnw.cmd --version` / `.\gradlew.bat --version`; on Linux/macOS use the corresponding scripts. Check `JAVA_HOME` and PATH; a machine with multiple JDKs may run Maven using a different JDK from the `java` command depending on shell/path settings.

### 9.3. Do Not Look Only at the Root `pom.xml`

A POM may include corporate parents, BOM imports, Maven profiles, environment overrides, and child modules. A dependency without an explicit version may not have the version you assume; a dependency with a direct version can break BOM management. Read the **effective POM** and **dependency tree** after resolution.

## 10. Maven: Aligning Dependencies with BOMs

### 10.1. Example `pom.xml` for 2025.0 Branch / Spring Boot 3.5

This is a **learning template** following the official triplet **Boot 3.5.0 / Cloud 2025.0.0 / Alibaba 2025.0.0.0**. Before production, substitute confirmed patch versions within the same branch; **update the whole set and run tests** rather than bumping single numbers by guesswork.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.5.0</version>
        <relativePath/>
    </parent>

    <groupId>example.commerce</groupId>
    <artifactId>orders-service</artifactId>
    <version>1.0.0</version>

    <properties>
        <java.version>17</java.version>
        <maven.compiler.release>17</maven.compiler.release>
        <spring-cloud.version>2025.0.0</spring-cloud.version>
        <spring-cloud-alibaba.version>2025.0.0.0</spring-cloud-alibaba.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.springframework.cloud</groupId>
                <artifactId>spring-cloud-dependencies</artifactId>
                <version>${spring-cloud.version}</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
            <dependency>
                <groupId>com.alibaba.cloud</groupId>
                <artifactId>spring-cloud-alibaba-dependencies</artifactId>
                <version>${spring-cloud-alibaba.version}</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-web</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-actuator</artifactId>
        </dependency>
        <dependency>
            <groupId>com.alibaba.cloud</groupId>
            <artifactId>spring-cloud-starter-alibaba-nacos-discovery</artifactId>
        </dependency>
        <dependency>
            <groupId>com.alibaba.cloud</groupId>
            <artifactId>spring-cloud-starter-alibaba-nacos-config</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-starter-loadbalancer</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-test</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
```

Nacos features in this POM **require a test Nacos server for integration runs**, though Maven can still build/test non-Nacos components when configured appropriately. If you only want to verify the Spring Boot/Cloud matrix, you can **omit Nacos starters** for a baseline test and add each starter during the integration phase.

### 10.2. Why Import Two BOMs?

- **Spring Boot parent/BOM:** manages Spring Framework, starters, Jackson, Logback, Tomcat, and common dependencies.
- **Spring Cloud BOM:** manages `spring-cloud-*` modules for the corresponding train.
- **SCA BOM:** manages `spring-cloud-starter-alibaba-*` and client dependencies for the release.

Maven `dependencyManagement` import does not mean "dependencies packaged into the app": it is a **version selection rule**. Modules not declared in `<dependencies>` are not added to the classpath automatically.

### 10.3. When Using a Corporate Parent

If the project must inherit from `company-parent` instead of `spring-boot-starter-parent`, you can import the **Spring Boot BOM** alongside the Cloud/Alibaba BOMs in `dependencyManagement`, while explicitly declaring versions for **spring-boot-maven-plugin**, compiler, surefire/failsafe, etc. The Boot parent provides many plugin management defaults; **importing the BOM alone does not give the same Maven plugin behavior as the Boot parent**.

### 10.4. Do Not Pin Versions Directly on Individual Starters

Avoid:

```xml
<!-- Avoid: easily pulls a starter from a different release. -->
<dependency>
    <groupId>com.alibaba.cloud</groupId>
    <artifactId>spring-cloud-starter-alibaba-nacos-discovery</artifactId>
    <version>2023.0.1.3</version>
</dependency>
```

When using SCA BOM `2025.0.0.0`, let the BOM manage starter versions. If an override is forced due to a CVE, document an ADR, inspect transitives, and set an **expiry to return to the BOM-aligned version** after the patch.

## 11. Gradle Kotlin DSL: BOMs via Native Platform

With Gradle, native **platform dependencies** can manage BOMs; the `io.spring.dependency-management` plugin is not required when choosing native dependency constraints. The template below follows the `3.5.0 / 2025.0.0 / 2025.0.0.0` triplet.

```kotlin
plugins {
    java
    id("org.springframework.boot") version "3.5.0"
}

group = "example.commerce"
version = "1.0.0"

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    implementation(platform("org.springframework.boot:spring-boot-dependencies:3.5.0"))
    implementation(platform("org.springframework.cloud:spring-cloud-dependencies:2025.0.0"))
    implementation(platform("com.alibaba.cloud:spring-cloud-alibaba-dependencies:2025.0.0.0"))

    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    implementation("com.alibaba.cloud:spring-cloud-starter-alibaba-nacos-discovery")
    implementation("com.alibaba.cloud:spring-cloud-starter-alibaba-nacos-config")
    implementation("org.springframework.cloud:spring-cloud-starter-loadbalancer")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
}

tasks.withType<Test> {
    useJUnitPlatform()
}
```

Notes:

- Gradle **native platform** applies dependency constraints and version conflict resolution rules differently from Maven BOM imports; use `dependencyInsight` to inspect actual versions.
- The `org.springframework.boot` plugin version should match the Boot runtime version. Do not apply plugin 4.x while importing BOM 3.5 without a tested migration goal.
- Gradle Wrapper must be a version **supported by the Spring Boot plugin and build JDK**; do not infer from global `gradle --version`, use `./gradlew --version`.
- If using the `io.spring.dependency-management` plugin, pick **one clear BOM strategy** and avoid duplicate/hard-to-trace overrides.

## 12. BOM Precedence and Transitive Dependency Conflicts

### 12.1. A Direct Version Can Override the BOM

Maven `dependencyManagement` supplies defaults when no version is written directly. If the project declares:

```xml
<dependency>
    <groupId>org.springframework</groupId>
    <artifactId>spring-core</artifactId>
    <version>6.0.0</version>
</dependency>
```

in Spring Boot 3.5 (Spring Framework 6.2.x), you can end up with **spring-core 6.0** alongside spring-web/spring-context **6.2** on the classpath, causing binary linkage errors. Never force an individual Spring Framework module like this; let the Boot BOM manage the entire set or apply an officially published patch.

### 12.2. Look Beyond "omitted for conflict"

A Maven tree might show:

```text
com.alibaba.cloud:spring-cloud-starter-alibaba-nacos-discovery:...
  com.alibaba.nacos:nacos-client:3.0.3
    io.grpc:grpc-netty-shaded:...

org.springframework.cloud:spring-cloud-commons:...
  org.springframework:spring-core:6.2.x
```

Illustrative example, **not actual output from a resolved POM**. Whenever `omitted for conflict` appears, trace **which version was selected** and why. Two versions appearing in the dependency tree are not necessarily both packaged; Maven normally picks one version via dependency mediation/management.

### 12.3. Maven BOM Import Order Is Not "Newer Wins"

When two imported BOMs manage the same artifact, **declaration order and inheritance/overrides** affect the effective version in Maven. Many projects also define `dependencyManagement` in parent or child modules. The rule is not "highest version always wins." **The Effective POM is the evidence**, not guesses based on textual order.

### 12.4. Gradle Constraints May Pick Versions Different from Maven

Gradle native BOM platforms create constraints in the dependency graph; Gradle can select versions satisfying constraints and perform **conflict resolution** differently from Maven. A Maven build and a Gradle build with the exact same three BOMs are **not guaranteed** 100% identical transitives if dependency overrides exist. Compare `resolved graphs` or SBOMs across CI builds.

## 13. Maven: Using Effective POM and Dependency Tree as Proof

The following commands should only be run in an **authorized/lab project**, not against this lesson module.

```bash
# View the Java actually running Maven and the Maven version.
./mvnw --version

# View dependency management after parent, profiles, and BOMs.
./mvnw -q help:effective-pom -Doutput=effective-pom.xml

# View the full resolved graph, including transitives.
./mvnw dependency:tree

# Filter to Spring Framework/Cloud and Alibaba starters.
./mvnw dependency:tree -Dincludes=org.springframework,org.springframework.cloud,com.alibaba.cloud

# Focus on Nacos/Netty/gRPC/Jackson when troubleshooting errors.
./mvnw dependency:tree -Dincludes=com.alibaba.nacos,io.netty,io.grpc,com.fasterxml.jackson.core
```

**Maven dependency plugin `-Dincludes` filters group/artifact by pattern** depending on plugin version; if output is too narrow, run the full tree and filter afterward. `help:effective-pom` can write a file **into the lab project**, not into Markdown targets; in this STEP 4 authoring workflow we **only present the commands**, without executing them.

### 13.1. Retaining Evidence

| Evidence | What Must Be Observed |
|---|---|
`mvnw --version` | Maven runs on the right build JDK |
Effective POM | Boot parent, Cloud/Alibaba BOM imports, compiler release |
Dependency tree | No framework/Cloud core module outside the accepted train |
Jar manifest/build info | App build version/commit/Java target |
Runtime boot logs | Actual Spring Boot version, Cloud starters initialized |
Integration logs | Nacos registration/config and auth/network succeeded |

### 13.2. Maven `dependency:tree` Does Not Replace Runtime Tests

A graph that looks clean can still fail when auto-configuration runs with a JDBC driver, a Nacos server with new ACLs, or an incompatible Spring Boot 4 Jackson module. Use the graph to **prove resolved versions**, then run **runtime/integration tests** to verify semantics.

## 14. Gradle: dependencyInsight, Build Environment, and Constraints

```bash
# Inside the Gradle LAB repo.
./gradlew --version

# Inspect dependencies of runtimeClasspath.
./gradlew dependencies --configuration runtimeClasspath

# Why was this spring-core version selected?
./gradlew dependencyInsight --dependency spring-core --configuration runtimeClasspath

# Why was this Nacos client version selected?
./gradlew dependencyInsight --dependency nacos-client --configuration runtimeClasspath

# Inspect Gradle toolchains.
./gradlew -q javaToolchains
```

### 14.1. Interpreting DependencyInsight

`dependencyInsight` displays the **dependency path, constraints, requested version, selected version, and conflict resolution reason**. It reveals if a plugin/library requests a different Spring Framework version from the Boot BOM. When a large multi-module build uses a new BOM while one subproject forgets to import it, that **subproject's own runtimeClasspath** can drift.

### 14.2. Locking Dependencies for Reproducibility

Gradle **dependency locking** and Maven reproducibility practices (wrapper, repository mirror, checksums/allowlists) keep CI/builds consistent. **A lockfile does not make an incompatible set of versions compatible**; it only freezes the currently resolved set. For security updates, update the lockfile with review and run the integration suite.

## 15. Locking Java Build/Runtime with Toolchains and Compiler Release

### 15.1. Maven Compiler Release and Java Toolchains

With the Spring Boot parent, `<java.version>17</java.version>` is typically used to configure the target; also add `<maven.compiler.release>17</maven.compiler.release>` or inspect effective compiler options in CI.

```xml
<properties>
    <java.version>17</java.version>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
```

If the team runs Maven with **JDK 21** while the app is designed to run on Java 17, compiler `--release 17` prevents calling Java 21 APIs in source code. However, **dependencies** used must also have class-file target ≤ Java 17; `--release` does not down-compile bytecode inside third-party JARs.

### 15.2. Maven Enforcer in a Lab Project

```xml
<!-- Plugin for lab illustration only: align version with parent/build policy. -->
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-enforcer-plugin</artifactId>
    <version>3.6.2</version>
    <executions>
        <execution>
            <id>guard-build-environment</id>
            <goals>
                <goal>enforce</goal>
            </goals>
            <configuration>
                <rules>
                    <requireJavaVersion>
                        <version>[17,)</version>
                    </requireJavaVersion>
                    <requireMavenVersion>
                        <version>[3.6.3,)</version>
                    </requireMavenVersion>
                </rules>
            </configuration>
        </execution>
    </executions>
</plugin>
```

`requireJavaVersion` in Enforcer checks **the Java running Maven**, not the Runtime Java inside the final container. To enforce vendor/JDK 21 in CI, add Maven Toolchains/CI image pinning and check container startup. `dependencyConvergence`/`requireUpperBoundDeps` can be added depending on dependency management policy, though they may flag valid transitive conflicts needing review; do not silence all violations with `skip`.

### 15.3. Gradle Toolchain + Release

```kotlin
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release = 17
}
```

This snippet configures Gradle to use a JDK 21 toolchain while compiling class files targeting 17. It **does not prove every dependency supports Java 17**; run integration tests in a real Java 17 runtime/image. Gradle toolchains also involve the **Gradle daemon JVM**, **test launcher JVM**, and IDE Gradle JVM, which can differ; when seeing `unsupported class-file major` in a Gradle plugin, check the Gradle version/daemon JDK, not just `options.release`.

### 15.4. Do Not Install New Plugins While Leaving CI Java Too Old

A newer Maven/Gradle plugin release may be compiled for a higher Java version than the application target. When builds fail:

1. Check `mvn -v` or `gradlew --version`.
2. Determine whether the error comes from the **build process** or from running the **app artifact**.
3. Inspect plugin version, plugin minimum bytecode, and JDK runner.
4. Keep compiler release/application runtime per policy while upgrading the **build JDK** when required.

## 16. Three Java Environments Must Match: Laptop, CI, and ECS/ACK

### 16.1. Common Mismatch

```text
Developer laptop:
  JAVA_HOME -> JDK 21
  ./mvnw test -> PASS

CI:
  Maven runs on JDK 21
  compiler target release 17
  package -> PASS

ACK container image:
  java -version -> Java 11
  startup -> UnsupportedClassVersionError, class file 61
```

This is a **packaging/deployment runtime error**, not a Nacos service registry issue. Run tests on **the same Java major version as the production base image** and verify image digests.

### 16.2. Docker Multi-Stage Build (Boot 3.5, Java 17 Template)

```dockerfile
# LEARNING SAMPLE. For production, pin image digest and check CVE/vendor.
FROM eclipse-temurin:17-jdk AS build
WORKDIR /workspace
COPY . .
RUN ./mvnw -B -DskipTests package

FROM eclipse-temurin:17-jre
WORKDIR /app
COPY --from=build /workspace/target/orders-service-1.0.0.jar /app/app.jar
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

**This is not a fully hardened Dockerfile.** It needs `.dockerignore`, a non-root user, pinned digests, SBOM, container scanning, immutable tags, limits, secrets via workload identity, and in-image tests. `-DskipTests` in the sample is only for packaging illustration when tests have already passed in **a separate gated CI step**—never skip tests in a release pipeline.

### 16.3. What to Verify on ECS and ACK?

| Environment | Evidence |
|---|---|
ECS VM process | `java -version` of the actual user/process; systemd unit `ExecStart`/PATH |
ACK Pod | `kubectl describe pod`, image digest, `java -version` from an authorized test container |
CI build agent | JDK version, Maven/Gradle Wrapper version, effective POM |
Docker base image | Java runtime major, OS/architecture, image digest |
Spring Boot runtime | Started Boot version, access-restricted Actuator build-info/info |
Metrics/agents | ARMS/OTel/javaagent compatible with Spring/JDK version |

Do not use unpinned `latest` tags for releases; a tag can silently swap the runtime JDK and cause production failures on the next restart. If ECS and ACK run different base images, **the exact same JAR** can behave differently due to locale, OS, TLS provider, or CPU architecture.

### 16.4. ARM/x86 Architecture and Native Dependencies

Alibaba Cloud ECS/ACK offer CPU architecture choices. Java bytecode is generally portable between AMD64/ARM64, but libraries with JNI/native code (Netty tcnative, OpenSSL, compression, native database driver modules) may not be. Check **multi-arch images**, OS libc/musl, SSL, and native library binary compatibility. Having the right `java -version` is only one step.

## 17. Spring Cloud Compatibility Verifier: Read It, Do Not Disable It

Spring Cloud Commons checks the Spring Boot version and may report:

```text
APPLICATION FAILED TO START

Description:
Your project setup is incompatible with our requirements...
Spring Boot [x.y.z] is not compatible with this
Spring Cloud release train.
```

### 17.1. Proper Resolution

1. Find the **actual Spring Boot version** in the resolved graph/runtime.
2. Find the imported **Spring Cloud release train** and selected `spring-cloud-commons` version.
3. Consult the [Spring Cloud compatibility table](https://spring.io/projects/spring-cloud/) and [SCA release notes](https://sca.aliyun.com/en/docs/2025.x/overview/version-explain/).
4. Switch to a **tested tuple** and rebuild.
5. Check for overridden Alibaba starters/transitives.

### 17.2. Why You Should Not Set `enabled=false` to Bypass the Error?

```properties
# ILLUSTRATIVE ONLY, NOT A COMPATIBILITY FIX.
spring.cloud.compatibility-verifier.enabled=false
```

Disabling the verifier **does not make mismatched binary APIs compatible**; the app can still crash at runtime with `NoSuchMethodError`/`ClassNotFoundException` or silently misbehave. Conversely, the verifier **does not validate all middleware clients**, and default enabled/disabled settings can vary across release trains. Check [Spring Cloud Commons compatibility verification](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/common-abstractions.html) for your **exact version**, rather than assuming defaults from the latest release.

### 17.3. CI Gates Are Better Than Startup-Only Warnings

In CI, validate the version matrix at build time and run a startup smoke test under a test profile. If the app uses the verifier and CI policy requires it to run, configure it explicitly in the test profile alongside **resolved graph, Nacos integration, and runtime image checks**. Never flip a property just to hide errors when trying to combine Boot 4.1 with an untested SCA 2025.1 jar.

## 18. Nacos Config from `bootstrap.yml` to `spring.config.import`

This is the **most common upgrade trap** when migrating legacy Spring Cloud Alibaba to the 2025.x branch.

### 18.1. Key Changes Published by SCA

According to [SCA Nacos Quick Start](https://sca.aliyun.com/en/docs/2025.x/user-guide/nacos/quick-start/) and [Advanced Guide](https://sca.aliyun.com/en/docs/2025.x/user-guide/nacos/advanced-guide/):

- Since **SCA 2023.0.1.3**, legacy `shared-configs`, `extension-configs`, and implicit `application.name` loading were deprecated in favor of `spring.config.import`.
- Since **SCA 2025.1.x**, **Nacos no longer supports Spring Cloud Bootstrap `bootstrap.yml`/`bootstrap.properties`**; configure via `application.yml` and the Spring Config Data API.
- Since **SCA 2025.0.x**, when using Nacos **`public` namespace/empty namespace ID**, documentation requires upgrading **Nacos Server to 3.x**.
- Since **SCA 2025.0.x**, Nacos config/discovery **HealthIndicators are disabled by default** per the quick-start; enable via the appropriate property if needed.

**Note:** `bootstrap.yml` and `bootstrap` in older versions are not removed from every Spring Cloud module; the above change specifically applies to **SCA 2025.1 Nacos integration**. Before migrating, check whether other starters still require bootstrap separately.

### 18.2. application.yml for Nacos Config + Discovery

```yaml
spring:
  application:
    name: orders-service
  cloud:
    nacos:
      config:
        server-addr: ${NACOS_SERVER_ADDR}
        namespace: ${NACOS_NAMESPACE_ID}
        group: DEFAULT_GROUP
      discovery:
        server-addr: ${NACOS_SERVER_ADDR}
        namespace: ${NACOS_NAMESPACE_ID}
        group: DEFAULT_GROUP
  config:
    import:
      - nacos:orders-service.yaml?group=DEFAULT_GROUP

server:
  port: 8080
```

**Important:** `NACOS_SERVER_ADDR` and `NACOS_NAMESPACE_ID` are supplied by the lab's **environment/secret management**; this file intentionally **omits localhost defaults** so production apps do not silently connect to the wrong target. Use the namespace **ID**, not the display name; verify the MSE Nacos endpoint format and auth in the console. Before running, Nacos Config must contain Data ID `orders-service.yaml` in the target namespace/group; otherwise, **non-optional import can fail startup**, which is intentional "fail fast" behavior.

### 18.3. Optional Import Should Only Be Used When Fallback Is Acceptable

```yaml
spring:
  config:
    import:
      - optional:nacos:orders-service.yaml?group=DEFAULT_GROUP
```

`optional:` permits a missing config resource per import semantics, but **does not guarantee** Nacos Discovery/Authentication will work if the server is down. If a secret/feature flag must come from Nacos, use **fail fast**—never use optional just to let an API start with missing config while reporting healthy.

### 18.4. Error `spring.config.import property is missing a nacos: entry`

When `spring-cloud-starter-alibaba-nacos-config` is present without importing `nacos:`, SCA may refuse startup. Do not prioritize fixing it with:

```properties
# NOT recommended to mask missing Nacos import.
spring.cloud.nacos.config.import-check.enabled=false
```

Instead:

1. If the app **needs the config center**, add `spring.config.import=nacos:...` to `application.yml` with the right Data ID/group/namespace.
2. If the app **only needs discovery**, remove the unnecessary **nacos-config starter** and keep only the discovery starter.
3. Check profile activation/ordering and PropertySource imports.
4. Check network, DNS, TLS/ACL credentials to the MSE Nacos endpoint.

### 18.5. Dynamic Refresh Is Not Free and Does Not Replace Restarting Every Bean

Nacos config import supports refresh for supported keys/states and `refreshEnabled` in supported versions. However, not every singleton/connection pool/Security filter chain refreshes cleanly on its own; write tests for `@RefreshScope`, Spring Cloud Refresh, and business behavior. Do not store secrets expecting refresh to rotate them safely instantaneously if existing connections retain old credentials.

## 19. Compatible Nacos Client Does Not Mean MSE Nacos Server Is Ready

### 19.1. Client/Server Condition Checklist

| Condition | What to Verify |
|---|---|
Client version | Matches SCA BOM (`3.0.3` or `3.1.1` in the release table) |
Server version | MSE Nacos edition/version, upgrade window |
Namespace | Valid ID and group, public namespace compatibility |
Network | ECS/ACK in same VPC or private connectivity; DNS/port/firewall |
Auth | Username/password/ACL/token/TLS per MSE service |
Service registration | Heartbeat/ephemeral instance policy, correct IP/port |
Configuration | Data ID/group/content type, proper `spring.config.import` |
Health | Startup/readiness, optional HealthIndicator explicitly enabled |
Shutdown | Graceful deregistration, configuration listeners closed |

### 19.2. Localhost Nacos Server Is Lab-Only

Quick-start guides may use `127.0.0.1:8848` to illustrate a local Nacos server. In **ACK/ECS production**, `localhost` points to **the app's own Pod/host**, **not the MSE Nacos endpoint**. When a deployment only runs the app container without a local Nacos sidecar, `127.0.0.1:8848` results in `Connection refused`.

### 19.3. Nacos SDK Auth/TLS Errors Are Distinct from BOM Errors

When `nacos-client 3.1.1` gets `401/403` or `UNAVAILABLE` connecting to managed Nacos, check first:

- **VPC/region endpoint**, DNS resolution, port, and network policy.
- Server auth mode/credentials, token/STS, and supported TLS options.
- Namespace/group/tenant IDs.
- MSE Nacos server version/features.
- Client/server release matrix and gRPC behavior.

Do not override `spring-core` or disable SSL just because the Maven graph looks fine while connections are blocked.

## 20. Sentinel, RocketMQ, Seata, and Dependencies Outside Nacos

### 20.1. Sentinel + Spring Cloud Gateway

The Sentinel starter can interact with Spring Cloud Gateway, WebFlux, Jackson, and metrics. SCA **2025.0.0.0** added support for **Spring Cloud Gateway 2025**; SCA **2025.1.0.0** updated Sentinel/Jackson 3. When using Boot 4, check:

- Gateway artifact names and dependencies for train 2025.1.
- Filter chain API, Spring WebFlux vs. MVC, Jackson modules.
- Sentinel rules/datasource vs. dashboard/server versions.
- Rate limiting/flow control/fallback behavior under load.

**Spring Cloud Gateway running inside an application** differs from **Alibaba Cloud managed API Gateway**; the two products do not automatically share BOMs, configs, or SDK semantics.

### 20.2. RocketMQ SDK and Alibaba Cloud Managed Instances

The SCA BOM lists specific RocketMQ client versions, whereas ApsaraMQ for RocketMQ has **4.x/5.x managed editions**, TCP/gRPC SDKs, and distinct message types. Spring Boot 4 support in SCA 2025.1 does **not** mean every older `RocketMQTemplate` tutorial works with every RocketMQ 5.x feature.

Check separately: broker endpoint, TLS/auth, topic message type, transaction/FIFO/delay, consumer group policies, retry/DLQ, and SDK protocol. In CI, use a **test instance matching the product edition** or an adapter/mock with an integration contract.

### 20.3. Seata Is a Distributed Transaction Protocol, Not a Replacement for RDS Transactions

Seata client/starter, server cluster, DB schema/transaction group, and TM/RM compatibility must be cross-checked. Do not merely align the `seata-all` version and assume transactions spanning RDS, Kafka, and external HTTP services are ACID. For microservices, also evaluate **transactional outbox, Saga, idempotency, and compensation**.

### 20.4. Starters Outside SCA Also Need Their Own Matrix

For example:

- Spring Security, Spring Data JPA, Hibernate, MyBatis.
- OpenFeign and LoadBalancer.
- Observability/ARMS/OTel/OpenTelemetry javaagent.
- Spring Cloud Gateway/Stream/CircuitBreaker.
- Database drivers (MySQL/PostgreSQL), Jackson JSON serializers.
- Alibaba Cloud OSS/RAM/KMS SDKs.

A third-party starter declaring support for Boot 3.x is not automatically suitable for Boot 4; vendor release notes are the authoritative source, not SCA alone.

## 21. Integrating with Alibaba Cloud ECS/ACK/VPC Environments

### 21.1. Deployment Architecture

```mermaid
flowchart LR
    CLIENT["Web/API Client"]
    GW["API Gateway / Ingress"]
    ORD["Spring Boot Orders<br/>ACK Pods / ECS"]
    NAC["MSE Nacos private endpoint"]
    DB["RDS MySQL private"]
    RMQ["ApsaraMQ RocketMQ"]
    OBS["ARMS/SLS/CloudMonitor"]
    CLIENT --> GW --> ORD
    ORD -->|"Config + discovery"| NAC
    ORD --> DB
    ORD --> RMQ
    ORD -. "Metrics/traces/logs" .-> OBS
```

Having the right **Nacos client JAR version** does not automatically make networking work. Ensure:

- ACK/ECS has routes to MSE Nacos/RDS/RocketMQ private endpoints.
- Security groups/ACLs permit only the exact destination ports, never wide-open `0.0.0.0/0`.
- RAM role/KMS Secrets Manager/STS credentials are configured via workload identity.
- Kubernetes `ServiceAccount`, Pod readiness/liveness, rollout, and Java memory limits are tuned properly.
- TLS/service authentication connections match requirements and the correct namespace.
- Each environment (dev/test/prod) has isolated namespaces/registries/credentials.

### 21.2. Java Container Startup Affects Resource Usage

On ACK, Java 17/21 is container-aware, yet heap/thread defaults, GC, CPU quotas, direct memory, and gRPC channels still need measurement. When upgrading Java major versions, p95/p99 latency and GC behavior of Nacos clients/Netty/serialization can shift even though the app compiles. Measure **RSS, heap, direct memory, startup time, readiness duration, GC pauses, and connection counts** before and after.

### 21.3. Spring Cloud Versions and Cloud Resource Billing Are Not Directly Coupled

A new BOM does not incur Alibaba Cloud fees by itself, but **spinning up test MSE Nacos, RDS, RocketMQ, ECS/ACK, ARMS/SLS** for migration does generate charges. Use lab accounts, tags, budget alerts, and TTL cleanup. If a version upgrade triggers a retry storm against Nacos or a message broker, **network/CPU/logging costs** also rise.

### 21.4. Canary and Rollback Are Not Just Swapping Docker Image Tags

Rolling back an application JAR to a prior release may **not roll back Nacos schemas/configs or DB migrations**. Maintain:

- Config Data ID and namespace versioning, knowing refresh states.
- Backward-compatible database schemas via expand-contract.
- Backward-compatible message/event schemas.
- Health/readiness and gateway route weights.
- Immutable image digests and SBOM/provenance.
- A plan for when consumers run two API versions in parallel during rollout.

## 22. Startup Smoke Test: Identifying Actual Versions in the Application

### 22.1. A Simple Endpoint Cannot Verify the Entire Stack

In a test Spring Boot project, create an API returning only non-sensitive metadata:

```java
package example.commerce;

import java.util.Map;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.SpringBootVersion;
import org.springframework.context.annotation.Bean;
import org.springframework.boot.CommandLineRunner;
import org.springframework.core.SpringVersion;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

@SpringBootApplication
public class OrdersApplication {
    private static final Logger log =
        LoggerFactory.getLogger(OrdersApplication.class);

    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }

    @Bean
    CommandLineRunner logCompatibilityVersions() {
        return args -> {
            log.info("Runtime Java={}, Boot={}, Spring Framework={}",
                Runtime.version(),
                SpringBootVersion.getVersion(),
                SpringVersion.getVersion());
        };
    }
}
```

This code fits Spring Boot 3.x APIs in the lab; re-verify imports/autoconfiguration for Boot 4. **The Spring Cloud Alibaba BOM version is not guaranteed to have a direct runtime query API.** For release traceability, use **build-info** (generated by the plugin), an SBOM, or a signed CI version manifest instead of printing assumed versions.

### 22.2. Controller for Smoke Test

```java
package example.commerce;

import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class CompatibilityController {
    @GetMapping("/compatibility/ping")
    public Map<String, String> ping() {
        return Map.of(
            "status", "ok",
            "service", "orders-service");
    }
}
```

A 200 response from this route only proves Spring Web initialized. It **does not prove** Nacos config import/discovery, load balancing, Seata transactions, RocketMQ broker, RDS, or Actuator endpoints behave properly. Add **dedicated integration tests** for each starter.

### 22.3. Three Verification Levels

| Level | How to Test | What Can Be Concluded |
|---|---|---|
**Build/static** | Compiler release, BOM, dependency graph, unit tests | Code compiles against resolved artifacts |
**Runtime smoke** | Run JAR in exact JRE/container, ping + Actuator | Basic Spring context/JVM startup compatibility |
**Integration contract** | Connect to MSE Nacos, RDS, RocketMQ/Seata in lab | Client/protocol/auth/network/behavior actually work |

**Do not use a 200 health endpoint to declare the entire dependency tree safe.** The Nacos 2025.0 HealthIndicator may be disabled by default, so a green `/actuator/health` does not prove registry connectivity is healthy.

### 22.4. Proving Container Runtime Instead of Trusting Image Tags

```bash
# Only on authorized lab Docker/container environments.
docker image inspect <IMAGE_TAG_OR_DIGEST> --format '{{.Id}}'
docker run --rm --entrypoint java <IMAGE_TAG_OR_DIGEST> -version

# On test ACK namespace, only when RBAC permits:
kubectl get pods -n commerce-test
kubectl describe pod -n commerce-test <POD_NAME>
```

**No need to exec into production Pods** if unauthorized; runtime versions can be verified via build provenance, image registry scanning, deployment manifests, and startup logs. Image tags can point to different digests at different times, so evidence must record the digest.

## 23. Version Errors and Root-Cause Localization

### 23.1. Diagnostic Table

| Error | Suspected Layer | How to Verify | Proper Fix |
|---|---|---|---|
`invalid target release: 21` | Build JDK too old | `mvn -v`, `javac -version`, compiler config | Upgrade build JDK/toolchain or use a supported release |
`UnsupportedClassVersionError` | Runtime Java too old | Class-file major, container `java -version` | Use a sufficiently new runtime or build compatible bytecode target |
`Unsupported class file major version` in Gradle | Old Gradle/Groovy/ASM/plugin | Gradle version/daemon JDK | Upgrade Gradle/plugins per support matrix |
Spring Cloud compatibility failed | Boot and Cloud train mismatch | BOM effective POM + Boot version | Select a tested tuple; do not disable verifier |
`NoSuchMethodError` in Spring core | Spring Framework transitive mismatch | dependency tree, effective POM | Remove overrides; let Boot BOM align |
`NoClassDefFoundError: javax/servlet/...` | Boot 3+ with legacy starter/JAR | `javax.servlet` dependencies/imports | Upgrade to Jakarta-compatible starters and code |
`NoClassDefFoundError: jakarta/servlet/...` | Boot 2 stack with Jakarta library | Resolved servlet API/versions | Align Boot/Framework/servlet |
`ClassNotFoundException` Spring Cloud Gateway | Artifact/version changed across trains | Dependencies/BOM + migration notes | Use Gateway starter matching generation |
Jackson `NoSuchMethodError`/serialization fail | Jackson 2/3 mismatch | Dependency tree + DTO serialization tests | Align Boot 4/Sentinel/custom modules |
`spring.config.import property is missing a nacos: entry` | Missing Nacos config import | POM and `application.yml` | Add `nacos:...` or remove config starter |
Nacos config not loaded, no error | `optional:`, wrong namespace/Data ID, import order | Nacos console, config debug logs | Fix Data ID/group/namespace; fail fast on critical config |
Nacos `UNAVAILABLE`/connection refused | Network/DNS/port/TLS/server | Private endpoint/SG/registry | Fix connectivity or auth, do not alter Spring core |
Nacos instance missing | Discovery disabled, namespace mismatch, wrong advertised IP | Registry records/discovery logs | Check discovery config and Pod IP |
`No qualifying bean` LoadBalancer | Missing starter or failed auto-config | `spring-cloud-starter-loadbalancer` + conditions | Add the right starter for the train |
HTTP 503 via service name | No instances discovered, route/health/ACL | Nacos registry/LoadBalancer traces | Fix service naming/namespace/health |
Sentinel config fails on Boot 4 upgrade | Jackson/Gateway API mismatch | Sentinel version/resolved graph | SCA 2025.1 tested line and regression tests |
RocketMQ client handshake fail | Managed broker protocol/endpoint mismatch | RocketMQ instance edition + SDK docs | Use proper SDK, TLS/auth/topic |
Seata rollback behaves abnormally | Client/server/DB schema/config mismatch | Seata service docs, transaction logs | Align client/server/group/mode, contract tests |
Local green, ACK CrashLoopBackOff | Java image/env/Nacos network/readiness | Pod events/logs/image digest | Fix the exact JDK/config/network layer |
Native `UnsatisfiedLinkError` | CPU arch/OS/JNI mismatch | Image platform/native binaries | Multi-arch compatible base image/libs |
Actuator health green yet discovery fails | HealthIndicator off/partial health | Nacos client logs + registry | Add bounded readiness/integration checks |
CI `Could not resolve artifact` | Wrong repository/BOM artifact version | Maven Central/Artifactory credentials | Use published releases, standard mirrors/repos |
`BeanDefinitionOverrideException` | Multiple auto-configs/starters conflict | Conditions report/beans | Remove legacy starter; do not enable overrides blindly |

### 23.2. When `NoSuchMethodError` Appears

`NoSuchMethodError` usually means code compiled against one library version's API, while the runtime class loaded lacks that method. Steps:

1. Identify which artifact owns the **class/method in the stack trace**.
2. Run Maven/Gradle resolved dependency graph for that artifact.
3. Find **direct version overrides**, exclusions, or parent/BOM conflicts.
4. Check classloaders/shaded jars, container classpath, duplicate JARs.
5. Align using a tested BOM and perform a clean rebuild.
6. Run an integration test reproducing the failure.

Do not add "the latest version of the library" to the POM to fix every `NoSuchMethodError`; it can break another method elsewhere.

### 23.3. Migrating `javax.*` to `jakarta.*`

Legacy source code example:

```java
// Spring Boot 2.x / javax era (legacy example)
import javax.validation.constraints.NotNull;
import javax.servlet.http.HttpServletRequest;
```

Updated code:

```java
// Spring Boot 3.x/4.x Jakarta EE APIs
import jakarta.validation.constraints.NotNull;
import jakarta.servlet.http.HttpServletRequest;
```

Update imports **together** with Jakarta-compatible dependencies, Spring Security/Hibernate integration tests, and the runtime Servlet container. Do **not** alter Java SE imports such as `javax.sql.DataSource` or `javax.crypto.Cipher`.

### 23.4. When Nacos Config Still Uses `bootstrap.yml`

In SCA 2025.1, migrate required settings from `bootstrap.yml` to `application.yml` / `spring.config.import`. Do not merely rename the file without checking:

- Property loading precedence/phases and profile activation.
- `nacos:DataId?group=...` syntax and optional semantics.
- Namespace ID and Nacos Server 3.x compatibility.
- Encrypted credentials/secret injection.
- Dynamic refresh of config-dependent beans.

### 23.5. When SCA BOM Version Is Wrong Even Though Spring Cloud Is Right

For example, an app picks **Boot 4.0 + Cloud 2025.1**, but imports **SCA 2025.0.0.0**. The Spring Cloud verifier may only check **Boot/Cloud** and therefore **fail to catch the Alibaba mismatch**. This can fail in Nacos, Jackson 3, or classpath resolution. Use the **full three-way matrix**—never rely solely on compatibility verifier passing.

## 24. CI/CD: A Pipeline Blocking Version Errors Before Deployment

### 24.1. Gates a Pipeline Should Include

```mermaid
flowchart TB
    SRC["Commit + Dependency BOM changes"]
    MATRIX["Version matrix policy check"]
    BUILD["Pinned JDK + Wrapper clean build"]
    GRAPH["Resolved graph / SBOM / CVE scan"]
    UNIT["Unit + ApplicationContext tests"]
    IT["Integration tests: MSE Nacos + DB + broker"]
    IMAGE["Build pinned JRE image / scan"]
    SMOKE["Run image / readiness / version evidence"]
    CANARY["ACK/ECS canary + metrics / rollback"]
    SRC --> MATRIX --> BUILD --> GRAPH --> UNIT --> IT --> IMAGE --> SMOKE --> CANARY
```

### 24.2. Reference Command-Line Steps

```bash
# Lab Maven project with Maven Wrapper and configured JDK toolchain.
java -version
./mvnw --version
./mvnw -B -ntp clean verify
./mvnw -B -ntp dependency:tree

# Optional quality gates / plugins if configured in the project:
# ./mvnw -B -ntp org.cyclonedx:cyclonedx-maven-plugin:makeAggregateBom
# ./mvnw -B -ntp org.owasp:dependency-check-maven:check
```

**Do not assume every plugin/capability is pre-installed** or run commands against the worker's workspace during STEP 4 authoring. In real CI, pin plugin versions, update vulnerability DBs, use scoped repository credentials, and review false positives/time-boxed waivers.

### 24.3. Unit Tests and Integration Tests Do Not Replace Each Other

- **Unit tests:** controller/service logic; no real MSE/RDS required.
- **Context smoke:** Spring Boot startup with real SCA starters under a test profile.
- **Nacos integration:** connect to MSE Nacos **test instance**, read Data ID/group, register/deregister service.
- **Gateway/LoadBalancer integration:** two service instances, invoke via logical service ID, verify failover.
- **Database integration:** test RDS or matching Testcontainers DB version, SQL/JPA contract.
- **RocketMQ/Seata integration:** test instance matching edition/protocol, transaction/retry handling.
- **Runtime-image test:** run Java at **exact major runtime**, private DNS/endpoint/STS/security.

If unit tests all pass but no test verifies Nacos config import after removing bootstrap, a production startup failure can still slip through.

### 24.4. CI Matrix Does Not Need Every JDK in Every Combination

For instance, a project specifies support for **runtime JDK 17 and 21** with SCA `2025.0.0.0`:

| Stage | JDK | Stack | Expectation |
|---|---|---|---|
Compile/build | JDK 21, `--release 17` | Boot 3.5/Cloud 2025.0/SCA 2025.0 | Build succeeds |
Unit test | JDK 21 | Same graph | Tests pass |
Runtime smoke | JRE 17 | Above JAR | Starts up cleanly |
Runtime smoke | JRE 21 | Same JAR | Starts up cleanly |
MSE integration | JRE 17 or 21 | Real test Nacos server version | Config + discovery pass |
Canary | Production JRE pinned digest | Test ACK/ECS region | Metrics/latency/health pass |

If the organization operates only JDK 21, there is no need to claim Java 17 support merely because bytecode target is 17. At minimum, always test on **the runtime image intended for production**.

### 24.5. Artifact Security and Dependency Source Verification

When downloading BOMs/starters via Maven Central/repository mirrors:

- Never use snapshot versions from uncontrolled sources in production.
- Verify checksums/signatures/SBOMs where policy requires.
- Pin plugin versions and Maven/Gradle Wrappers.
- Scan CVEs across transitive dependencies, especially Framework/Netty/Jackson/gRPC.
- Verify base image digests and SBOMs; apply JDK security patches.
- Never embed **AccessKeys**, Nacos passwords, or registry credentials inside `application.yml` committed to Git.

### 24.6. Runtime Readiness to Detect Post-Deploy Errors

A Pod may be `Running` while service registration has not completed; or a service registers successfully while downstream is broken. Readiness tests should verify:

- Context initialization completed.
- Required Config Data loaded at expected version.
- MSE Nacos discovery registration succeeded if mandatory.
- DB/queue dependencies are within capacity, without making readiness blindly fail on transient remote calls and trigger restart storms.
- p95/p99 latency, error rate, retry storms, auth failures, memory/GC.

## 25. Controlled Migration Across the Three Version Clusters

### 25.1. Suggested Roadmap: Boot 2.x/JDK 8 → Boot 3.5/JDK 17+

| Phase | Action | Gate |
|---|---|---|
Inventory | Record versions, transitive graph, JDK, Nacos servers | Know baseline and EOL risks |
Prepare | Add tests, outbox/DB contracts, versioned APIs | Baseline runs cleanly |
Java/Jakarta | Upgrade build/runtime JDK and fix APIs | Compiler/tests pass |
Spring framework | Select Boot 3.5.x and Cloud 2025.0.x | BOM/compat checks pass |
Alibaba starters | Select SCA 2025.0.0.0 line, Nacos 3.x requirements | Nacos config/discovery pass |
Deploy | Test MSE/RDS, pin ACK images | Smoke/canary pass |
Closeout | Remove legacy bootstrap/JARs/configs/credentials | Security scan/observability pass |

### 25.2. Suggested Roadmap: Boot 3.5 → Boot 4.0

1. Lock onto a **stable, supported Boot 3.5 patch**.
2. Read the [Spring Boot 4 upgrading guide](https://docs.spring.io/spring-boot/4.0/upgrading.html) and [SCA 2025.1 release notes](https://github.com/alibaba/spring-cloud-alibaba/releases).
3. Apply **Boot 4.0.x + Cloud 2025.1.x + SCA 2025.1.x** together in a reviewed migration PR.
4. Adapt to Boot 4 starter modularization and Spring Framework 7/Jackson 3 integrations.
5. Move Nacos Config to `spring.config.import`, removing the old bootstrap strategy.
6. Verify Nacos Client 3.1.1 with MSE Nacos server version/namespace.
7. Run Gateway/LoadBalancer/Seata/RocketMQ and custom filter tests.
8. Build the image with the chosen runtime JDK and run smoke/canary/rollback checks.

If a module/service is not yet confirmed on Boot 4, keep it on a **security-patched 3.5 line** during migration; services communicating over HTTP/events can run on **two different Boot major versions** provided **API/schema/protocol contracts** are preserved. Never force all microservices to upgrade overnight.

### 25.3. Scheduling Managed Middleware Changes Independently

MSE Nacos server upgrades and application client upgrades should have **backward/forward compatibility documentation**. Avoid performing in the same window:

- Upgrading Nacos server version/enabling auth.
- Changing Boot/Cloud/SCA BOM.
- Changing discovery namespace.
- Modifying gateway routes, RDS schemas, or broker topic types.

Change one layer at a time whenever feasible, with fallbacks/versioned configuration and log correlation; if simultaneous changes are unavoidable, use production-like staging tests and a rollback playbook.

## 26. Version Governance as an Engineering Policy

### 26.1. Version Bill of Materials

```yaml
# EXAMPLE FILE ONLY for learning material; no extra file creation required.
service: orders-service
runtime:
  java_major: 17
  image_digest: "<approved-immutable-digest>"
build:
  java_major: 21
  compiler_release: 17
  maven_wrapper: "<approved-wrapper-version>"
spring:
  boot: "3.5.x-tested-patch"
  cloud: "2025.0.x-tested-patch"
  cloud_alibaba: "2025.0.0.0"
components:
  nacos_client: "3.0.3"
  nacos_server: "<verified-MSE-server-version>"
verification:
  effective_pom: PASS
  dependency_tree: PASS
  java_17_runtime: PASS
  nacos_contract: PASS
  security_scan: PASS
```

Values like `x-tested-patch` are **policy placeholders**, not resolvable Maven/Gradle versions. Real builds must record the **exact patch** used and support release evidence. Do not put this snippet into a POM or expect `3.5.x-tested-patch` to exist on Maven Central.

### 26.2. Owner Responsibilities

| Component | Responsible Owner | When to Review |
|---|---|---|
JDK build/runtime base images | Platform/SRE + Security | JDK security updates, image rebuilds |
Boot/Cloud/SCA BOM | App architect + platform | Every patch/minor/major update |
Nacos/RocketMQ client → managed server | Middleware owner | Before/after managed service upgrades |
RDS/JDBC driver | DB team + app owner | DB upgrades/driver CVEs |
Observability agents | SRE | Framework/JDK major upgrades |
API/event schemas | Service owners | Before canary rollouts |
SBOM/CVE waivers | Security | Per vulnerability SLA policy |

### 26.3. Cost Multiplier of Version Mismatches

A mismatch can cause **autoscaling Pods to crash/restart continuously**, inflating SLS log ingestion and ARMS traces; Nacos reconnect storms raise network/CPU usage, circuit breaker retries overload RDS, and rollbacks burn engineering hours. Lower **TCO** with **a tested version tuple, pinned images, and regression gates**, rather than trying to save a few minutes skipping BOM verification.

### 26.4. Avoid Excessive Parallel Version Matrices

A company with 80 microservices should define **platform-supported stack lines** (e.g., "3.5.x-approved" and "4.0.x-preview/approved") instead of letting each team pick ad-hoc combinations:

```text
Team A: Boot 3.5 + Cloud 2025.1 + SCA 2023.x
Team B: Boot 4.0 + Cloud 2025.0 + SCA 2025.1
Team C: Boot 3.2 + Cloud 2025.1 + random Nacos 3 client
```

These combinations are **not published supported matrices**. Standardize parent/platform BOM catalogs, CI policies, and canary upgrades. Not every service must stay on the exact same patch if supported and tested, but every service must stay within a **supported train** and be documented.

## 27. Lab: Verifying a Spring Cloud Alibaba Stack on Alibaba Cloud

### 27.1. Lab Context

An `orders-service` application consisting of:

- Spring Boot HTTP service: `GET /compatibility/ping`.
- Nacos Discovery: registers `orders-service` into **test MSE Nacos**.
- Nacos Config: reads Data ID `orders-service.yaml` from the test namespace/group.
- Spring Cloud LoadBalancer: tests a consumer locating the provider via service ID.
- ECS/ACK image using JRE 17 or JRE 21 per matrix.

**Objective:** gather proof that **JDK, Boot, Cloud, SCA BOM, and Nacos Client/server** work together, not just that `mvn package` passes. Do not deploy to production or use real production MSE/RDS; take secrets and endpoints from **sandbox**.

### 27.2. Choose Between Two Tracks

| Track | Baseline Triplet from Docs | JDK | Goal |
|---|---|---|---|
**A – Baseline Boot 3.5** | Boot `3.5.0`, Cloud `2025.0.0`, SCA `2025.0.0.0` | Java 17 build/runtime (optionally also test 21) | App startup and MSE Nacos config/discovery |
**B – Migration Boot 4.0** | Boot `4.0.0`, Cloud `2025.1.0`, SCA `2025.1.0.0` | Java 17+ | Test Spring Framework 7/Jackson 3 and mandatory config import |

**Completing Track A alone is sufficient** to demonstrate the workflow; Track B is an extension after verifying Boot 4 dependency/starter changes and having a test environment. Both baselines use `.0` releases for **compatibility illustration** and do not replace **patch-security review** before production.

### 27.3. Step 1 – Set Up the Test Environment

Prepare:

| Resource | Requirement | Reason |
|---|---|---|
Maven Wrapper or Gradle Wrapper | Version compatible with Boot/JDK | Reproducibility |
JDK 17 (and optionally JDK 21) | Explicit toolchain set | Bytecode/runtime checks |
Lab Git branch/repo copy | Do not edit shared branch | Isolated migration |
MSE Nacos sandbox | Right region/VPC and Nacos edition supporting client | Integration contract |
MSE namespace/group | Namespace ID, Group `DEFAULT_GROUP`, Data ID `orders-service.yaml` | Config import |
ECS/ACK test resource | No public secret exposure | Image runtime test |
RAM/ACL credentials | Dedicated lab principal, least privilege | Auth/security |
CloudMonitor/ARMS/SLS (if available) | Bounded log volume/cost | Troubleshooting |
Budget/cleanup | Owner tags, TTL review, release test resources | Cost control |

If the account lacks MSE Nacos, complete the **Maven/Gradle/JDK + Spring Context exercise** and note the **missing integration test**; never report "MSE compatibility PASS" without testing real connectivity.

### 27.4. Step 2 – Use Maven POM with the Correct Triplet

1. Create a Spring Boot 3.5 project per **Section 10**, selecting the corresponding parent/BOMs.
2. Add `spring-cloud-starter-alibaba-nacos-discovery` and `spring-cloud-starter-alibaba-nacos-config` without explicit versions.
3. Add `spring-cloud-starter-loadbalancer` as needed.
4. Set `java.version=17`, `maven.compiler.release=17`.
5. Run Maven Wrapper inside the lab project:

```bash
./mvnw --version
./mvnw -B -ntp validate
./mvnw -B -ntp clean verify
./mvnw -B -ntp help:effective-pom -Doutput=effective-pom.xml
./mvnw -B -ntp dependency:tree
```

Record the Boot parent, Cloud BOM, SCA BOM, and resolved versions of Nacos/Sentinel/Jackson/Framework. Do not delete failing tests just to turn the build green.

### 27.5. Step 3 – Configure Nacos Properly

In **test MSE Nacos**, create:

```text
Namespace ID: <lab-namespace-id>
Group: DEFAULT_GROUP
Data ID: orders-service.yaml
Content type: YAML
Content:
  commerce:
    feature:
      label: "compat-test-2026"
```

In test `application.yml`:

```yaml
spring:
  application:
    name: orders-service
  cloud:
    nacos:
      config:
        server-addr: ${NACOS_SERVER_ADDR}
        namespace: ${NACOS_NAMESPACE_ID}
      discovery:
        server-addr: ${NACOS_SERVER_ADDR}
        namespace: ${NACOS_NAMESPACE_ID}
  config:
    import:
      - nacos:orders-service.yaml?group=DEFAULT_GROUP
```

Before startup, set environment variables securely in the lab—**never commit passwords/AccessKeys**. If MSE uses authentication, configure SDK/extension/credentials URI per [MSE Nacos authentication docs](https://www.alibabacloud.com/help/en/mse/user-guide/access-authentication-by-nacos) and your exact release; do not assume every MSE instance allows anonymous Nacos login.

### 27.6. Step 4 – Verify Runtime Behavior

```bash
# In the authorized lab project, after configuring test Nacos.
./mvnw -B -ntp spring-boot:run

# From another terminal on the authorized LAB machine.
curl -i http://127.0.0.1:8080/compatibility/ping
```

Cross-check further:

1. Runtime logs show the expected Java and Boot/Framework versions.
2. MSE Console shows service `orders-service` in the right **namespace/group** with the right endpoint/port.
3. Another lab consumer resolves the provider via Nacos Discovery and succeeds on requests.
4. The app reads `commerce.feature.label` accurately from the test Data ID.
5. Modify config in test Nacos and verify refresh behavior if used.
6. Restart test Pod/ECS and check graceful deregistration and re-registration.
7. Logs contain no secrets or raw auth tokens.

**Do not infer from green/red Nacos HealthIndicator** without checking health configuration, since SCA 2025.0 disables it by default.

### 27.7. Step 5 – Controlled Negative Tests

| Test | Action in Lab Copy | Expected Result |
|---|---|---|
Lower JDK than target | Attempt to run target-17 classes on test JRE 11 | Clear `UnsupportedClassVersionError` |
Cloud train mismatch | Use Boot 3.5 with Spring Cloud 2025.1 in a side branch | Compatibility or runtime/build failure detected |
SCA mismatch | Boot 4.0/Cloud 2025.1 with SCA 2025.0 in a side branch | Do not treat compile pass as compatible; integration gate fails |
Nacos Config missing import | Config starter present without `nacos:` | Startup fails while import-check is active |
Wrong Nacos namespace | In test namespace only, point to a namespace lacking the Data ID | Fail-fast/non-optional import or configured failure |
Nacos server unreachable | Block path **in sandbox** or use non-existent test endpoint | Connection failure; do not disable auth/TLS recklessly |
Gradle/Maven resolved override | Put an older direct Spring core version in lab branch | DependencyInsight/tree flags graph skew |
Container image JDK mismatch | Build target 17, run on test Java 11 image | Caught before reaching ACK prod |
Missing secret | Omit test env variable | Startup does not proceed with dummy credentials |

**Never run SG-blocking tests against production or shared MSE instances**, and do not spin up multiple paid instances solely to prove a negative test. Intentionally broken BOMs belong in an **isolated branch** and must be reverted immediately after testing; never push broken combinations to user environments.

### 27.8. Step 6 – Testing Upgrade to Spring Boot 4 (Extension Track)

1. Clone the Track A test branch and commit the baseline.
2. Select **Boot 4.0.x, Cloud 2025.1.x, SCA 2025.1.x** per release compatibility.
3. Update Boot parent/plugin and both BOMs **in the same pull request**.
4. Check POM/Gradle starters for **Boot 4 modularization** and Jackson 3.
5. Confirm Nacos Config **no longer uses the bootstrap strategy**.
6. Run full build, dependency graph, config import, Nacos discovery, endpoint contracts, and runtime image smoke tests.
7. Compare JSON APIs, HTTP 4xx/5xx, startup time, heap/GC, and Nacos connection health.
8. Save evidence and decide whether to proceed to canary or stay on the Boot 3.5 line.

### 27.9. Sample Results Report to Submit

```text
LAB: SCA Compatibility Verification
Date:
Owner:
Environment: local/CI/ECS/ACK sandbox

JDK build:
Java compiler --release:
JRE runtime image + digest:
Maven/Gradle Wrapper version:
Spring Boot parent/plugin:
Spring Cloud BOM:
Spring Cloud Alibaba BOM:
Resolved Spring Framework:
Resolved Nacos client:
Resolved Jackson:
Resolved RocketMQ/Seata (if used):

MSE Nacos server version/edition:
MSE namespace ID, group, Data ID (non-sensitive):
Connectivity/auth method:

effective-pom/dependency-tree evidence:
Unit tests:
ApplicationContext smoke:
Nacos Config import:
Nacos registration:
Nacos service-to-service lookup:
Container runtime smoke:
Negative compatibility test:
Security/SBOM scan:
Cost/budget/cleanup:
Go/No-Go:
```

### 27.10. Passing Criteria

The lab passes when:

- The Boot/Cloud/SCA triplet is taken from the **release matrix** without arbitrary version overrides.
- Evidence covers **JDK build/bytecode/runtime** and **resolved dependency graph**.
- The application runs on the **intended JRE version** with verified Spring Context startup.
- Where MSE is used, **Config import + Discovery** actually work in the right namespace.
- **Negative tests** identify the root cause of mismatches rather than merely screenshotting error logs.
- A **security/patch/version owner** and rollback/canary plan are defined.

Seeing `BUILD SUCCESS` alone without runtime/container/MSE Nacos checks **does not prove end-to-end compatibility**.

## 28. Go/No-Go Decision Checklist for an Upgrade

| Item | **GO** when | **NO-GO** when |
|---|---|---|
Support matrix | Boot/Cloud/SCA triplet is within a tested line | Mixing Boot/Cloud trains without evidence |
JDK | Build/toolchain/runtime image aligned per policy | JRE runtime lower than bytecode target |
Build | Maven/Gradle Wrapper + reproducible graph/lock | Dynamic/arbitrary JAR versions |
Jakarta/Jackson | Imports/serializers/gateway tests pass | Runtime `javax`/Jackson API failures |
Nacos Config | `spring.config.import`/Data ID/namespace correct | Legacy bootstrap or missing import |
MSE Nacos | Client/server/protocol/auth/network tests PASS | Unverified server version/ACL |
Dependencies | Graph has no core framework mismatches | `spring-core` overridden away from Boot BOM |
Functional tests | API/DB/queue/contract tests pass | Unanalyzed breaking behaviors |
Observability | Metrics/logs/traces/alerts ready | No evidence separating build/runtime/network failures |
Security | CVE scan/credentials/roles/region PASS | Root AccessKey or unpatched image |
Canary | Error/latency/registration stable | Throttling, crash loops, retry storms |
Rollback | Planned rollback for jar/image + config/data/schema | Only "redeploy old image" despite breaking DB/Nacos changes |
Cost | Lab resources tagged with budget/cleanup | Paid test MSE/ACK/RDS left orphaned |

**Architectural conclusion for releases:** Go/No-Go must rest on **stack version evidence and integration behavior**, not merely "newer" version numbers or a green Actuator `UP` dashboard.

## 29. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
"JDK 17+ means every latest JDK always works." | It is only a minimum; tooling/JDBC/native agents/runtime require support and testing. |
"The Java running Maven is always the Java inside the ACK container." | Build JDK, compiler release, and container JVM can all differ. |
"Setting `java.version=17` turns every dependency into Java 17 bytecode." | Java release only controls compiled source code, not third-party JARs. |
"Building on JDK 21 and running on JRE 17 always fails." | Valid when compiler `--release 17` and dependencies/runtime align. |
"`sourceCompatibility=17` always blocks calling JDK 21 APIs." | Use `--release 17` to restrict standard Java SE APIs. |
"Java version errors in Gradle are always caused by the app runtime." | Gradle/ASM/Groovy/plugins may fail to read newer bytecode. |
"Boot 3.5 and Cloud 2025.1 differ only by minor, so they mix fine." | Cloud 2025.1 mainly targets the Boot 4 generation; follow the matrix. |
"Spring Cloud 2025.0.0 works automatically with Boot 4.0." | Spring Cloud 2025.0 is aligned with Boot 3.5.x. |
"Spring Cloud Alibaba 2025.1.0.0 requires Cloud 2025.1.0.0." | The published Cloud train is **2025.1.0**. |
"If Boot 4.1 runs Cloud 2025.1, Alibaba 2025.1 works without testing." | Spring Cloud/SCA release independently; verify support and starters. |
"If Boot 4.2 is released, SCA 2025.1 supports it automatically." | No guarantee without SCA release matrix/CI evidence. |
"Spring Boot BOM manages all Spring Cloud Alibaba starters." | A separate SCA BOM is required. |
"Importing the SCA BOM puts every Alibaba module onto the classpath." | A BOM only manages versions; dependencies must still be declared. |
"Maven and Gradle pick identical transitive versions from the same BOM." | Resolution rules can differ; inspect resolved graphs. |
"Reading the un-resolved POM tells you the runtime versions." | Parents/profiles/BOMs/overrides alter the graph; inspect effective POM. |
"Highest version always wins in Maven dependency conflicts." | Maven dependency mediation/management works differently. |
"Two versions in dependency tree means both are loaded." | One may be omitted; check the selected artifact. |
"BOM makes direct dependency version overrides get ignored." | Direct dependency versions usually win over BOM defaults. |
"A green Cloud compatibility verifier proves SCA is compatible too." | The verifier has limited scope, often checking Boot vs. Cloud only; check Alibaba separately. |
"Disabling `spring.cloud.compatibility-verifier.enabled` fixes mismatches." | It only turns off the check; binary APIs remain broken. |
"The verifier is enabled by default in every Spring Cloud release." | Defaults vary; check the reference for your exact train. |
"BUILD SUCCESS means the app will run on ACK." | The container image may have an older Java or lack native libraries. |
"`NoSuchMethodError` is fixed by bumping every dependency to latest." | Locate the classpath mismatch and align via the BOM. |
"Boot 3 still uses javax Servlet APIs per older tutorials." | Jakarta migration applies in Spring 6/Boot 3+, except Java SE `javax`. |
"Replacing every `javax` string with `jakarta` is standard." | `javax.sql`/`javax.crypto` belong to Java SE and stay unchanged. |
"Boot 4 is just a version bump; Jackson is unchanged." | Boot 4 prioritizes Jackson 3 with starter/runtime changes. |
"With Jackson 2 and 3 on classpath, all plugins work automatically." | APIs/custom modules differ; test serializers and error handling. |
"SCA 2025.1 Nacos still reads `bootstrap.yml` normally." | 2025.1 drops legacy bootstrap integration; use Config Data import. |
"Adding Nacos Config starter auto-loads `application.name` the old way." | Changed/deprecated since SCA 2023.0.1.3; use explicit import. |
"Missing `spring.config.import` is only a warning." | It can fail startup when import-check is active. |
"Using `optional:nacos:` is always safe for every service." | Apps can start missing critical config and misbehave. |
"Nacos namespace name equals namespace ID." | Namespace ID is the key clients use; do not confuse with display name. |
"`127.0.0.1:8848` inside a Pod points to MSE Nacos." | Localhost is that Pod/container itself unless an intentional sidecar/proxy exists. |
"SCA Nacos Client 3.x works with every MSE server edition/version." | Server, auth, namespace, protocol, and endpoints must be verified. |
"Nacos HealthIndicator UP proves registry/discovery works." | SCA 2025.0 may disable HealthIndicator by default; run integration tests. |
"Adding `@EnableDiscoveryClient` fixes any Nacos registration issue." | Config/network/namespace/auth/service state also matter. |
"MSE Nacos Console guides with legacy Greenwich show the latest POM." | Some MSE docs show legacy stacks; use the current SCA 2025.x matrix. |
"RocketMQ Client BOM version equals the managed broker version." | Client/server/SDK protocols are separate constraints. |
"Sentinel 1.8.9 in SCA 2025.1 needs no Jackson 3 testing." | SCA adjusted integration, yet custom code/plugins still need testing. |
"New Seata client makes RDS–HTTP–MQ transactions automatically atomic." | Requires matching server/protocol and domain saga/outbox/compensation. |
"Spring Cloud Gateway is Alibaba Cloud API Gateway." | Embedded Spring app library differs from managed gateway. |
"Maven Enforcer `requireJavaVersion` checks Java on ECS." | It checks the JVM running Maven, not deployed runtime. |
"Pinning Docker tag `latest` is enough for reproducible builds." | Image digests, SBOMs, and patch plans are required. |
"ARM64 and AMD64 share one image without checking native libs." | JNI/Netty/OpenSSL/platform binaries may differ. |
"Green Spring Actuator health proves all middleware works." | Health indicators may be disabled/absent; contract tests are needed. |
"All microservices must upgrade major versions simultaneously." | Mixed Boot majors can coexist if API/event/data contracts stay compatible. |
"Rolling back an old image always suffices when an upgrade fails." | DB/Nacos config/message schemas may have breaking changes. |
"Staying on old JDK/BOM versions guarantees stability." | EOL/CVEs/agents/managed services evolve; maintain a patch plan. |
"You can skip integration tests to save MSE fees and still report PASS." | Report accurately **integration not tested**, never fabricate a pass. |

## 30. Review Questions

1. Why check compatibility before adding Nacos/Sentinel/RocketMQ starters to Spring Boot?
2. Distinguish build JDK, compiler bytecode target, and runtime JVM using a concrete example.
3. Under what circumstances do `mvn -version` and `java -version` report different JDKs?
4. Why can a JAR built on JDK 21 run on JRE 17?
5. Which Java versions correspond to class-file major versions 61, 65, and 69?
6. How does `UnsupportedClassVersionError` differ from an ASM/Gradle failure to read bytecode?
7. Which dependency groups are managed by the Spring Boot BOM, Spring Cloud BOM, and SCA BOM?
8. Write the official aligned release triplet for Spring Cloud Alibaba `2025.0.0.0`.
9. Write the official aligned release triplet for Spring Cloud Alibaba `2025.1.0.0`.
10. Which Boot generation does Spring Cloud `2025.0.x` target?
11. Which Boot generation does Spring Cloud `2025.1.x` target?
12. Why is Boot 4.1 support in a Spring Cloud patch insufficient to conclude SCA supports Boot 4.1?
13. Why should you not pair SCA 2025.1 with Spring Cloud 2026.0 without a release matrix?
14. Distinguish **minimum JDK** from **tested JDK** and **organizationally security-patched JDK**.
15. Does `java.version=17` guarantee every transitive dependency uses Java 17 bytecode?
16. How does `--release 17` differ from `sourceCompatibility=17`?
17. When should you use Maven Toolchains vs. Enforcer?
18. How do the Gradle daemon JVM and Java toolchain serve different purposes?
19. What are the minimum Maven/Gradle/JDK requirements for Spring Boot 3.5 and Boot 4.0?
20. Why does Spring Boot 2 → 3 require checking `javax.servlet`/`jakarta.servlet`?
21. Which `javax.*` packages do **not** move to `jakarta.*`?
22. How can Jackson 3 in Boot 4 affect custom serializers/filters?
23. Why can updating the parent version while forgetting Cloud/Alibaba BOMs cause startup failures?
24. In Maven, how does an explicit dependency version interact with a BOM?
25. What does `help:effective-pom` reveal that the source `pom.xml` does not show directly?
26. Why should you inspect both selected and omitted artifacts in `dependency:tree`?
27. In what scenario is `dependencyInsight` more useful than `gradlew dependencies`?
28. Why might a Gradle native platform and a Maven BOM resolve transitives differently?
29. What does Spring Cloud Compatibility Verifier check, and what does it **not** check?
30. Why is disabling the verifier not a solution for a Boot/Cloud mismatch?
31. If `NoSuchMethodError` occurs in `spring-core`, in what sequence should you investigate?
32. If `ClassNotFoundException: javax.servlet.http.HttpServletRequest` appears after upgrading to Boot 3, what are the likely causes?
33. Which SCA version ended support for Nacos `bootstrap.yml`?
34. Why is `spring.config.import` important for Nacos Config since SCA 2023.0.1.3?
35. Write an `application.yml` containing `nacos:orders-service.yaml`, server address, and namespace ID.
36. Distinguish `nacos:` from `optional:nacos:`; which should be used for critical config?
37. When should `spring-cloud-starter-alibaba-nacos-config` be removed from the POM?
38. Why does SCA 2025.0 require Nacos Server 3.x in certain public namespace scenarios?
39. Why might Nacos HealthIndicator not appear in Actuator under SCA 2025.0?
40. Beyond jar versions, what compatibilities must be checked between MSE Nacos client and managed server?
41. How does MSE Nacos in a VPC differ from `localhost:8848` inside an ACK Pod?
42. When Nacos reports `UNAVAILABLE`, why should you check VPC/DNS/auth before changing the BOM?
43. Which versions of Nacos, Sentinel, RocketMQ, and Seata does the SCA 2025.1 BOM manage per release notes?
44. Why must RocketMQ SDK, ApsaraMQ broker edition, and message types be verified separately?
45. When Boot 4 changes Jackson, what must be tested in Sentinel custom integrations?
46. A Boot 3.5 app runs locally yet hits `CrashLoopBackOff` on ACK: list the layers to inspect.
47. Why is a passing dependency tree insufficient if Nacos server auth/namespace has not been tested?
48. Propose CI jobs to prove a target-17 JAR runs properly on both JRE 17 and JRE 21.
49. Why can service registration into MSE Nacos succeed while service-to-service calls fail?
50. When upgrading Boot 3.5 → 4.0, list five groups of breaking changes/clients to verify.
51. Why implement expand-contract DB schemas when multiple service versions coexist?
52. Can Microservice A on Boot 3.5 and Service B on Boot 4.0 communicate over HTTP? Under what conditions?
53. What is the risk if an image rolls back while new Nacos config has already changed semantics?
54. Why can some MSE docs still showing Spring Cloud Greenwich not be used as a 2025.x matrix?
55. What criteria guide choosing JDK 17, 21, or 25 when running on ECS/ACK?
56. Why scan SBOMs for third-party starters and JNI/Netty libraries?
57. A team adds a direct version `spring-core 6.0` into Boot 3.5: what can break?
58. Why enforce budget tags/cleanup on MSE Nacos, ECS/ACK, and test RDS during version upgrades?
59. Design a negative test for "Boot 4 + Cloud 2025.1 + SCA 2025.0" in a sandbox.
60. Write a Go/No-Go upgrade checklist covering version matrix, Java runtime, dependency graph, MSE integration, CVEs, canary, and rollback.

## 31. Official References

The pages below are primary sources for verifying version matrices; details were cross-referenced on **2026-11-29**. Data **published for a specific release** does not mean every patch version or newer train is confirmed by SCA. When new releases arrive, consult **current release notes and support lifecycles** rather than static lesson notes.

### Spring Cloud Alibaba

- [Spring Cloud Alibaba 2025.x – Release Notes and version compatibility](https://sca.aliyun.com/en/docs/2025.x/overview/version-explain/)
- [Spring Cloud Alibaba – Branch FAQs](https://sca.aliyun.com/en/docs/2025.x/overview/faq/)
- [Spring Cloud Alibaba GitHub – Releases](https://github.com/alibaba/spring-cloud-alibaba/releases)
- [Spring Cloud Alibaba GitHub – README and BOM setup](https://github.com/alibaba/spring-cloud-alibaba/blob/2025.1.x/README.md)
- [Spring Cloud Alibaba – Nacos Quick Start](https://sca.aliyun.com/en/docs/2025.x/user-guide/nacos/quick-start/)
- [Spring Cloud Alibaba – Nacos Advanced Guide / spring.config.import](https://sca.aliyun.com/en/docs/2025.x/user-guide/nacos/advanced-guide/)
- [Spring Cloud Alibaba – Mono Spring Boot to microservices best practice](https://sca.aliyun.com/en/docs/2025.x/best-practice/spring-boot-to-spring-cloud/)

### Spring Boot, Spring Cloud, and Java

- [Spring Cloud – Release trains and Spring Boot compatibility](https://spring.io/projects/spring-cloud/)
- [Spring Cloud Release – Spring projects/versions](https://docs.spring.io/spring-cloud-release/reference/spring-projects.html)
- [Spring Cloud – Release train support history](https://github.com/spring-cloud/spring-cloud-release/wiki/Supported-Versions)
- [Spring Boot 3.5 – System Requirements](https://docs.spring.io/spring-boot/3.5/system-requirements.html)
- [Spring Boot 4.0 – System Requirements](https://docs.spring.io/spring-boot/4.0/system-requirements.html)
- [Spring Boot 4.0 – Upgrading](https://docs.spring.io/spring-boot/4.0/upgrading.html)
- [Spring Boot 4.0 – JSON and Jackson 3 migration](https://docs.spring.io/spring-boot/4.0/reference/features/json.html)
- [Spring Cloud Commons – Compatibility Verifier](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/common-abstractions.html)
- [Spring Cloud Commons – Configuration properties](https://docs.spring.io/spring-cloud-commons/reference/configprops.html)
- [Java 21 javac – compiler --release documentation](https://docs.oracle.com/en/java/javase/21/docs/specs/man/javac.html)

### Maven, Gradle, and Dependency Inspection

- [Apache Maven Compiler Plugin – Setting --release](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html)
- [Apache Maven Help Plugin – effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html)
- [Apache Maven Dependency Plugin – dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html)
- [Apache Maven Enforcer Plugin](https://maven.apache.org/enforcer/maven-enforcer-plugin/)
- [Gradle – Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html)
- [Gradle – Viewing and debugging dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html)
- [Spring Boot – Maven Plugin documentation](https://docs.spring.io/spring-boot/maven-plugin/)

### Alibaba Cloud Runtime and MSE Nacos

- [MSE – Register Spring Cloud applications with MSE Nacos](https://www.alibabacloud.com/help/en/mse/getting-started/create-a-service-registry-on-mse-for-spring-cloud-applications)
- [MSE – VPC/region and usage requirements](https://www.alibabacloud.com/help/en/mse/getting-started/usage-notes)
- [MSE – Supported Nacos editions and capabilities](https://www.alibabacloud.com/help/en/mse/product-overview/select-an-edition)
- [MSE – Access authentication for Nacos](https://www.alibabacloud.com/help/en/mse/user-guide/access-authentication-by-nacos)
- [MSE – Nacos server version upgrade](https://www.alibabacloud.com/help/en/mse/user-guide/update-a-nacos-version)
- [ECS – Official product documentation](https://www.alibabacloud.com/help/en/ecs/)
- [ACK – Official product documentation](https://www.alibabacloud.com/help/en/ack/)
- [Alibaba Cloud Container Registry – ACR documentation](https://www.alibabacloud.com/help/en/acr/)

### Principles for Reading Sources When Legacy Docs Exist

Some MSE documents updated in **2026** still include **Spring Cloud Greenwich/Finchley examples** to illustrate legacy client compatibility. **Do not use them as a new release triplet.** Separate:

1. **SCA Version Release Document** for official Boot/Cloud/Alibaba BOMs.
2. **Spring Cloud project table** for release trains and Boot generations.
3. **Spring Boot System Requirements** for branch minimum JDK/Framework/Maven/Gradle.
4. **MSE/Nacos documents** for server editions, client/server protocols, VPC, and authentication.
5. **Resolved dependency tree + runtime tests** to prove the selected combination works in the real application.

**Conclusion:** For microservices on Alibaba Cloud, **version compatibility** must be proven across **five layers**: **JDK build/bytecode/runtime**, **Spring Boot/Spring Framework**, **Spring Cloud release train**, **Spring Cloud Alibaba BOM/starters**, and **managed middleware such as MSE Nacos/RocketMQ**. In the SCA 2025.x matrix, two representative alignments are **Boot 3.5.0 ↔ Cloud 2025.0.0 ↔ SCA 2025.0.0.0** and **Boot 4.0.0 ↔ Cloud 2025.1.0 ↔ SCA 2025.1.0.0**, both starting from **Java 17**. In production, use **supported patch versions**, lock BOMs/toolchains/images, inspect effective dependencies, test real Nacos Config/Discovery, monitor, and maintain rollbacks. An application is only ready when it **initializes and operates properly on the actual JDK/container/Alibaba Cloud services**, not merely when `BUILD SUCCESS` appears.
